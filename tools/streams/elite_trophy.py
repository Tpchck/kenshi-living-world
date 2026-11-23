r"""Top-tier gear leaves the shops: the best armour and weapon models stay on strong squads, in lairs, ruins and the craft tree.

Rules: rules/elite_trophy.json (enabled=false by default). Runs last in the fix stream (tools/streams/fix.py).

Vanilla reuses one VENDOR_LIST for a shop and for lair or ruin containers ("armour king" fills the Armour King's shelves
and the Fort Armory). So the source list is never edited. For every list a trader squad (SQUAD_TEMPLATE "is trader") sells
from and that holds top-tier items, a copy "<name> (shop)" is made without them, and the trader squads are pointed at the
copy. A list on a trader character (CHARACTER vendors) is handled the same way. Lair, ruin and loot containers keep the full list.
An item is top-tier when its tier after the ARMS normalisation (tools/arms_audit.py plan) is in "tiers".
An item leaves the shops only while the world itself still holds it (tools/gear_reach.py): worn by a character of a squad
the world spawns, in a lair, ruin or storage list, or placed as a vanilla artifact. Craft alone does not count, such
items stay on sale. "min_left" is counted per trader, not per list: a trader keeps the weakest top-tier
items when a shop category would go empty. Blueprint categories are copied unchanged.
Save: a trader already in the save keeps the stock it rolled; the new list applies from its next restock (not checked in game).

python -I -X utf8 tools\streams\elite_trophy.py      dry run on the current build (reads build/KMM_*.mod, writes nothing)
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import json
import os
import sys

ROOT = KMM_ROOT
RULES = os.path.join(ROOT, "rules", "elite_trophy.json")
DROPS = os.path.join(ROOT, "build", "elite_trophy_drops.json")
REG = os.path.join(ROOT, "rules", "elite_trophy_sids.json")   # source list sid -> sid of its shop copy, kept forever
REG_BASE = 700000   # copy sids start here, far above the stream's own sequential numbers
TOP = os.path.join(ROOT, "build", "elite_trophy_top.json")   # all top-tier sids of this build (stock table, guard)
CATS = ("clothing", "weapons")
# a manufacturer category only modifies the goods of its stock category; it is not stock itself. A copy whose stock
# category is gone loses the manufacturers too: the engine rolled shop goods from "weapon manufacturers" with an empty
# "weapons" and hung the new game when the town loaded (playtest 2026-11-17, Scraphouse / shop heavy weapons).
MODIFIERS = {"weapon manufacturers": "weapons", "crossbow manufacturers": "crossbows"}
sys.path.insert(0, os.path.join(ROOT, "tools"))
import kmod  # noqa: E402
from kmod import Ref  # noqa: E402


def load_rules():
    return json.load(open(RULES, encoding="utf-8"))


def cur_refs(ctx, s, sid, cat):
    """Refs of a record as they will be after this stream: context plus the stream's pending delta."""
    lst = {r.target: r for r in ctx.M[sid].refs.get(cat, [])}
    d = s.mb.items.get(sid) if s is not None else None
    if d is not None:
        for r in d.refs.get(cat, []):
            if (r.v0, r.v1, r.v2) == kmod.DELETED_REF:
                lst.pop(r.target, None)
            else:
                lst[r.target] = r
    return list(lst.values())


def plan(ctx, cfg=None, s=None, skip_squads=()):
    """-> ({list sid: {"refs": {cat: [Ref]}, "drop": {cat: [sid]}, "squads": [(squad sid, Ref)]}}, report). Read only."""
    import arms_audit
    cfg = cfg or load_rules()
    tiers = set(cfg.get("tiers", ("T5", "RELIC")))
    top = {sid: p["x1"] for sid, p in arms_audit.plan(ctx)["plan"].items() if p["t1"] in tiers}
    M = ctx.M
    rep = collections.Counter()
    use, loot = collections.defaultdict(list), set()
    in_trader, in_other = set(), set()   # characters by the kind of squad they serve in
    for sq in sorted(ctx.all("SQUAD_TEMPLATE"), key=lambda q: q.sid):
        refs = cur_refs(ctx, s, sq.sid, "vendors")
        mem = {r.target for c in ("leader", "squad", "squad2", "choosefrom list") for r in cur_refs(ctx, s, sq.sid, c)
               if r.target in M and M[r.target].type_name == "CHARACTER"}
        if sq.values.get("is trader"):
            in_trader |= mem
            if sq.sid in skip_squads:
                rep["squads_skipped_other_stream"] += 1
                continue
            for r in refs:
                use[r.target].append((sq.sid, r))
        else:
            in_other |= mem
            loot.update(r.target for r in refs)
    for c in sorted(in_trader | in_other):   # a stock list can sit on the trader character instead of the squad
        refs = cur_refs(ctx, s, c, "vendors")
        if c in in_trader and ctx.in_game(c):   # a trader stays a trader in every squad it is listed in
            for r in refs:
                use[r.target].append((c, r))
            rep["trader_characters_with_list"] += 1 if refs else 0
        else:
            loot.update(r.target for r in refs)
    for t in ctx.all("TOWN"):
        loot.update(r.target for r in t.refs.get("loot spawn", []))
    import gear_reach   # an item leaves the shops only while the world itself still holds it
    src = {sid for sid, k in gear_reach.reach(ctx).items() if gear_reach.in_world(k)}
    min_left = int(cfg.get("min_left", 1))
    rep["shop_lists"] = len(use)
    cand = {}   # list -> {cat: [top-tier sids that may leave the shelf]}
    for v in sorted(use):
        vl = M.get(v)
        if vl is None or vl.type_name != "VENDOR_LIST" or "-KMM_" in v or not ctx.in_game(v):
            continue
        drop = {}
        for cat in CATS:
            hit = [r.target for r in cur_refs(ctx, s, v, cat) if r.target in top]
            d = sorted(t for t in hit if t in src)
            rep["kept_no_other_source"] += len(hit) - len(d)
            if d:
                drop[cat] = d
        if drop:
            cand[v] = drop

    def cats_of(v):
        cs = set(M[v].refs)
        d0 = s.mb.items.get(v) if s is not None else None
        return cs | (set(d0.refs) if d0 is not None else set())

    def left(v):   # entries of every category that stay in the list
        if v not in M or M[v].type_name != "VENDOR_LIST":
            return 0
        return sum(len(cur_refs(ctx, s, v, c)) for c in cats_of(v) if c not in MODIFIERS) - sum(len(x) for x in cand.get(v, {}).values())

    owners = collections.defaultdict(list)
    for v, us in use.items():
        for q, _ in us:
            owners[q].append(v)
    for q in sorted(owners):   # a trader is never left with empty shelves: the weakest top-tier items come back
        while sum(left(v) for v in owners[q]) < min_left:
            opts = [(top[t], t, v, cat) for v in owners[q] for cat, ts in cand.get(v, {}).items() for t in ts]
            if not opts:
                break
            _, t, v, cat = min(opts)
            cand[v][cat].remove(t)
            rep["kept_min_left"] += 1
    out = {}
    for v in sorted(cand):
        drop = {cat: ts for cat, ts in cand[v].items() if ts}
        if not drop:
            continue
        refs = {}
        for cat in sorted(cats_of(v) | set(drop)):
            gone = set(drop.get(cat, ()))
            refs[cat] = [Ref(r.target, r.v0, r.v1, r.v2) for r in cur_refs(ctx, s, v, cat) if r.target not in gone]
        for cat, ts in drop.items():
            rep["refs_removed:" + cat] += len(ts)
        for mod_cat, stock in MODIFIERS.items():
            if refs.get(mod_cat) and not any(r.v0 > 0 for r in refs.get(stock, [])):
                refs[mod_cat] = []
                rep["modifiers_dropped"] += 1
        empty = not any(r.v0 > 0 for c, rs in refs.items() if c not in MODIFIERS for r in rs)
        out[v] = {"refs": None if empty else refs, "drop": drop, "squads": use[v], "stripped": refs}
        rep["lists_emptied" if empty else "lists_copied"] += 1
        rep["lists_shared_with_loot" if v in loot else "lists_shop_only"] += 1
    rep["squads_repointed"] = len({q for d in out.values() for q, _ in d["squads"] if M[q].type_name == "SQUAD_TEMPLATE"})
    rep["characters_repointed"] = len({q for d in out.values() for q, _ in d["squads"] if M[q].type_name == "CHARACTER"})
    rep["items_removed"] = len({t for d in out.values() for ts in d["drop"].values() for t in ts})
    return out, rep


def write_top(ctx):
    """Called by the build after all data streams: every top-tier sid by the final ARMS tiers -> build/elite_trophy_top.json
    (read by tools/streams/stock.py and the build guard in tools/gear_reach.py)."""
    import arms_audit
    cfg = load_rules()
    top = []
    if cfg.get("enabled"):
        tiers = set(cfg.get("tiers", ("T5", "RELIC")))
        plan = arms_audit.plan(ctx)["plan"]
        # values written by a stream are exact here but float32 in the game: an item scored on the T5 boundary flips
        # between contexts, so anything within 1e-4 of the lowest T5 score of its type counts as top tier too
        low = {}
        for p in plan.values():
            if p["t1"] == "T5":
                ty = p["info"]["type"]
                low[ty] = min(low.get(ty, 9e9), p["x1"])
        top = sorted(sid for sid, p in plan.items() if p["t1"] in tiers
                     or ("T5" in tiers and p["x1"] >= low.get(p["info"]["type"], 9e9) - 1e-4))
    json.dump({"enabled": bool(cfg.get("enabled")), "tiers": cfg.get("tiers"), "sids": top}, open(TOP, "w", encoding="utf-8"), indent=0)
    return top


def apply(ctx, s, off_shelf=()):
    """Last step of the fix stream. Does nothing unless rules/elite_trophy.json has enabled=true.
    off_shelf: item sids that never go into a shop copy (rules fix.json junk_unlink, "shop_copies": true). The source list
    is changed by other streams too, so the item is taken out here, in the copy the fix stream owns.
    Writes build/elite_trophy_drops.json ({item sid: [list names]}) for the build guard (tools/gear_reach.py)."""
    cfg = load_rules()
    drops = collections.defaultdict(list)
    if cfg.get("enabled"):
        out, rep = plan(ctx, cfg, s)
        reg = json.load(open(REG, encoding="utf-8")) if os.path.exists(REG) else {"_doc": "", "sids": {}}
        reg["_doc"] = ("Shop copies of vendor lists (tools/streams/elite_trophy.py): source list sid -> copy sid in KMM_Fix.mod. "
                       "A copy keeps its sid for good, so a list leaving or joining the plan never renumbers the others "
                       "(the campaign save stays valid). Append only; do not edit by hand.")
        nums = [int(x.split("-", 1)[0]) for x in reg["sids"].values()]
        for v, d in sorted(out.items()):
            name = ctx.M[v].name or "list"
            clone = None
            if d["refs"] is not None:
                if v not in reg["sids"]:
                    n = max(nums + [REG_BASE]) + 1
                    nums.append(n)
                    reg["sids"][v] = f"{n}-KMM_Fix.mod"
                refs = {c: [r for r in rs if r.target not in off_shelf] for c, rs in d["refs"].items()}
                s.report["elite_trophy:off_shelf_refs"] += sum(len(rs) for rs in d["refs"].values()) - sum(len(rs) for rs in refs.values())
                clone = s.new("VENDOR_LIST", name + " (shop)", refs=refs, template=v, sid=reg["sids"][v])
            elif v in reg["sids"]:   # a registered copy that came out empty stays as a record (sid kept for the save), unused
                s.new("VENDOR_LIST", name + " (shop)", refs=d["stripped"], template=v, sid=reg["sids"][v])
            for q, r in d["squads"]:   # an emptied list is simply taken away from the trader, no empty copy
                s.change(q, del_refs={"vendors": [v]},
                         set_refs={"vendors": [Ref(clone.sid, r.v0, r.v1, r.v2)]} if clone is not None else None)
            for ts in d["drop"].values():
                for t in ts:
                    drops[t].append(name)
        for v, sid in sorted(reg["sids"].items()):   # a registered copy whose list left the plan (nothing to strip any more)
            if v not in out and v in ctx.M:            # stays as a full copy of its source (sid kept for the save), unused
                s.new("VENDOR_LIST", (ctx.M[v].name or "list") + " (shop)", template=v, sid=sid)
                s.report["elite_trophy:kept_unused"] += 1
        for k, n in rep.items():
            s.report["elite_trophy:" + k] = n
        json.dump(reg, open(REG, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=0, sort_keys=True)
    json.dump(drops, open(DROPS, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)


def main():
    sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
    import kmm_build
    ctx = kmm_build.Ctx()
    touched = set()   # trader squads whose "vendors" another stream already changes: one field, one stream
    for name, mod in kmm_build.DATA_STREAMS:
        p = os.path.join(ROOT, "build", mod, mod + ".mod")
        if name == "fix":   # the plan is made before the fix stream: its own output already points traders at the copies
            continue
        if os.path.exists(p):
            m = kmod.read(p)
            touched |= {it.sid for it in m.items if it.type_name == "SQUAD_TEMPLATE" and it.change != kmod.CHANGE_NEW and "vendors" in it.refs}
            kmod.apply(ctx.M, m)
    ctx._reindex()
    cfg = load_rules()
    out, rep = plan(ctx, cfg, skip_squads=touched)
    print("elite_trophy dry run: enabled =", bool(cfg.get("enabled")), "| tiers", cfg.get("tiers"))
    for k, v in sorted(rep.items()):
        print(f"  {k}: {v}")
    rows = sorted(((sum(len(x) for x in d["drop"].values()), ctx.M[v].name) for v, d in out.items()), reverse=True)
    print("  most affected lists:", rows[:10])


if __name__ == "__main__":
    main()
