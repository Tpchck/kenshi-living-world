"""T-016 step 3: no vendor list holds an item of rules/excluded_mods.json (except where the item stays in its own mod's lists),
and no shop of a civilized town sells a RELIC or power armour item.
1) unit: economy._excluded_shops removes the refs from every list, keeps an item that stays in its own mod's list.
2) built world (build/KMM_*.mod): checks 1 and 3; skipped with a note while build/KMM_Economy.mod is older than tools/streams/economy.py
   (the check reads the data the next build writes). RELIC/PA in civilized shops: rules/streams/economy.json "shop_relic_accept"
   (list of "list sid|item sid") is the owner's accept list; anything else fails."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT  # noqa: E402
import collections
import json
import os
import sys
import types

sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "streams"), os.path.join(ROOT, "tools", "build")]
import economy  # noqa: E402
import kmod  # noqa: E402
from kmod import Ref  # noqa: E402

bad = []
notes = []


def unit():
    ex = economy.excluded_items()
    gone = next(k for k, v in ex.items() if not v)
    stay = next((k for k, v in ex.items() if v), None)
    mod_of = economy._list_mod
    own_list = "9-" + mod_of(stay) if stay else None
    vls = [types.SimpleNamespace(sid="1-x.mod", type_name="VENDOR_LIST", refs={"items": [Ref(gone, 100, 0, 0), Ref("ok", 100, 0, 0)]})]
    if stay:
        vls += [types.SimpleNamespace(sid=own_list, type_name="VENDOR_LIST", refs={"weapons": [Ref(stay, 100, 0, 0)]}),
                types.SimpleNamespace(sid="2-y.mod", type_name="VENDOR_LIST", refs={"weapons": [Ref(stay, 100, 0, 0)]})]
    ctx = types.SimpleNamespace(all=lambda t: vls if t == "VENDOR_LIST" else [])
    ch = {}

    class S:
        report = collections.Counter()

        def change(self, sid, **k):
            ch[sid] = k
    economy._excluded_shops(ctx, S(), {})
    if ch.get("1-x.mod", {}).get("del_refs") != {"items": [gone]}:
        bad.append("excluded item not removed from a list: %s" % ch)
    if stay and own_list in ch:
        bad.append("item that stays in its mod was removed from the mod's own list")
    if stay and "2-y.mod" not in ch:
        bad.append("item that stays in its mod was kept in a foreign list")


def world():
    src = os.path.join(ROOT, "build", "KMM_Economy", "KMM_Economy.mod")
    if not os.path.exists(src) or os.path.getmtime(src) < os.path.getmtime(os.path.join(ROOT, "tools", "streams", "economy.py")):
        notes.append("world check skipped: build/KMM_Economy.mod older than economy.py")
        return
    import gear_reach
    import gear_map
    ctx = gear_reach.build_ctx()
    M = ctx.M
    ex = economy.excluded_items()
    live = lambda refs: [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]  # noqa: E731
    for vl in ctx.all("VENDOR_LIST"):
        for cat, refs in vl.refs.items():
            for r in live(refs):
                if r.target in ex and not (ex[r.target] and economy._list_mod(r.target) == economy._list_mod(vl.sid)):
                    bad.append("excluded item %s (%s) in list %s [%s]" % (r.target, M[r.target].name if r.target in M else "?", vl.name, vl.sid))
    # shops of civilized towns
    fix = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["pa_zone"]
    civ, types_ = set(fix["civilized_factions"]), set(fix["town_types"])
    W = gear_map._world(ctx)
    accept = set(json.load(open(os.path.join(ROOT, "rules", "streams", "economy.json"), encoding="utf-8")).get("shop_relic_accept", []))
    towns = gear_reach.placed_towns(ctx)
    found = collections.defaultdict(set)
    for t in ctx.all("TOWN"):
        if t.sid not in towns or t.values.get("REMOVED") is True or t.values.get("type") not in types_:
            continue
        fac = next((M[r.target].name for r in live(t.refs.get("faction", [])) if r.target in M), None)
        if fac not in civ:
            continue
        todo = [r.target for c in gear_reach.SQUAD_FROM["TOWN"] for r in live(t.refs.get(c, []))]
        seen = set()
        while todo:
            q = todo.pop()
            sq = M.get(q)
            if q in seen or sq is None or sq.type_name != "SQUAD_TEMPLATE":
                continue
            seen.add(q)
            for c in gear_reach.SQUAD_NEXT:
                todo += [r.target for r in live(sq.refs.get(c, []))]
            if not sq.values.get("is trader"):
                continue
            own = {r.target for r in live(sq.refs.get("vendors", []))}
            for c in gear_reach.MEMBERS:
                for r in live(sq.refs.get(c, [])):
                    if r.target in M and M[r.target].type_name == "CHARACTER":
                        own |= {x.target for x in live(M[r.target].refs.get("vendors", []))}
            for v in own:
                if v in M and M[v].type_name == "VENDOR_LIST":
                    for cat, refs in M[v].refs.items():
                        for r in live(refs):
                            if r.target in M and M[r.target].type_name in gear_reach.GEAR and W.pa_item(r.target, relic=True):
                                found[(v, r.target)].add(t.name)
    for (v, it), towns_ in sorted(found.items()):
        if "%s|%s" % (v, it) not in accept:
            bad.append("RELIC/PA %s in civilized shop list %s (%s): towns %s" % (M[it].name, M[v].name, v, sorted(towns_)[:5]))


unit()
world()
for n in notes:
    print("note:", n)
print("OK" if not bad else "FAIL " + " | ".join(bad))
sys.exit(1 if bad else 0)
