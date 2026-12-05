r"""Town shops have place-based arms ceilings; RELIC stock stays out of shops while loot keeps its source lists.

Rules: rules/elite_trophy.json (enabled=false by default). Runs last in the fix stream (tools/streams/fix.py).

Vanilla reuses one VENDOR_LIST for a shop and for lair or ruin containers ("armour king" fills the Armour King's shelves
and the Fort Armory). So the source list is never edited. For every list a trader squad (SQUAD_TEMPLATE "is trader") sells
from and that holds top-tier items, a copy "<name> (shop)" is made without them, and the trader squads are pointed at the
copy. A list on a trader character (CHARACTER vendors) is handled the same way. Lair, ruin and loot containers keep the full list.
Tiers come from `arms` in data/catalog.json (tools/catalog.py, T-006). Town capitals allow T4, ordinary towns T3 and
outposts/small settlements T2. A list shared by shops inherits the strictest linked-town ceiling. Unmapped traders use
the T4 ceiling, so no shop sells T5 or RELIC.
An item leaves the shops only while the world itself still holds it (tools/gear_reach.py): worn by a character of a squad
the world spawns, in a lair, ruin or storage list, or placed as a vanilla artifact. Craft alone does not count. `min_left`
may restore an item removed by the world-source rule, but never one above the shop's place ceiling. Blueprint categories
are copied unchanged.
An item cut from every shop that no world source holds does not leave the world: a top-tier one (cfg tiers) is handed to
bar_caps.relocate through ctx._shop_stranded (remote carriers by lore, T-006 step 4); a lower one stays on the shelf of its
highest-ceiling shop (report kept_over_cap_no_source).
Save: a trader already in the save keeps the stock it rolled; the new list applies from its next restock (not checked in game).

python -I -X utf8 tools\streams\elite_trophy.py      dry run on the current build (reads build/KMM_*.mod, writes nothing)
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
from paths import write_json  # noqa: E402  (T-015: whole-file JSON writes)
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
# a manufacturer category only modifies the goods of its stock category; it is not stock itself. A copy whose stock
# category is gone loses the manufacturers too: the engine rolled shop goods from "weapon manufacturers" with an empty
# "weapons" and hung the new game when the town loaded (playtest 2026-11-17, Scraphouse / shop heavy weapons).
MODIFIERS = {"weapon manufacturers": "weapons", "crossbow manufacturers": "crossbows"}
CATS = ("clothing", "weapons", "crossbows")
TIER_RANK = {"T0": 0, "T1": 1, "T2": 2, "T3": 3, "T4": 4, "T5": 5, "RELIC": 6}
sys.path.insert(0, os.path.join(ROOT, "tools"))
import kmod  # noqa: E402
from kmod import Ref  # noqa: E402


def load_rules():
    return json.load(open(RULES, encoding="utf-8"))


def _item_tiers():
    return {x["sid"]: x.get("arms") for x in
            json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]}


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


def _keep(cfg):
    """Legendary exemption (playtest 30.11): squads whose own lists keep the T5/RELIC pieces that are not of the WH layer
    (catalog origin not in legendary.wh_origins), and the relic cache lists kept whole."""
    L = cfg.get("legendary") or {}
    if not L.get("enabled"):
        return set(), set()
    return set(L.get("keep_squads", ())), {x["list"] for x in L.get("relic_stock", ())}


def _origins():
    p = os.path.join(ROOT, "data", "catalog.json")
    return {i["sid"]: i.get("origin", "") for i in json.load(open(p, encoding="utf-8"))["items"]} if os.path.exists(p) else {}


def legend_lists(ctx, s, cfg):
    """Legendary relic stock: one new VENDOR_LIST per row of cfg legendary.relic_stock (fixed sid), pointed at by the named squads,
    kept out of the strip by _keep. Items are existing catalog items; the row is checked: every item exists. Counters
    legendary_relic_lists, legendary_relic_refs."""
    L = cfg.get("legendary") or {}
    if not L.get("enabled"):
        return
    for row in L.get("relic_stock", ()):
        items = [i for i in row["items"] if i in ctx.M]
        if len(items) != len(row["items"]):
            raise RuntimeError("legendary relic_stock: unknown item in " + row["list"])
        vl = s.new("VENDOR_LIST", row["name"], refs={"clothing": [Ref(i, int(row["chance"]), 0, 0) for i in items]}, sid=row["list"])
        for q in row["squads"]:
            s.add_refs(q, "vendors", [Ref(vl.sid, 100, 0, 0)])
        s.report["legendary_relic_lists"] += 1
        s.report["legendary_relic_refs"] += len(items)


def _shop_caps(ctx, cfg, s=None):
    """Return each trader list's strictest ceiling among the towns that use it."""
    spec = cfg.get("shop_caps") or {}
    type_caps = spec.get("town_types", {})
    default = TIER_RANK[spec.get("default", "T4")]
    conductor = json.load(open(os.path.join(ROOT, "rules", "conductor_world.json"), encoding="utf-8"))
    capitals = {f.get("capital") for f in conductor.get("factions", {}).values() if f.get("capital")}
    caps = {}
    for t in ctx.all("TOWN"):
        cap = TIER_RANK[spec["capital"]] if t.sid in capitals else TIER_RANK.get(type_caps.get(str(t.values.get("type"))))
        if cap is not None:
            caps[t.sid] = cap
    for t in ctx.all("TOWN"):
        if t.sid in caps:
            for r in t.refs.get("override town", []):
                if r.target in ctx.M:
                    caps[r.target] = min(caps.get(r.target, caps[t.sid]), caps[t.sid])

    owner_caps = collections.defaultdict(list)
    for t in ctx.all("TOWN"):
        cap = caps.get(t.sid)
        if cap is None:
            continue
        for cat in ("residents", "bar squads", "roaming squads", "default resident"):
            for r in cur_refs(ctx, s, t.sid, cat):
                q = ctx.M.get(r.target)
                if q is None or q.type_name != "SQUAD_TEMPLATE" or not q.values.get("is trader"):
                    continue
                owner_caps[q.sid].append(cap)
                for member_cat in ("leader", "squad", "squad2", "choosefrom list"):
                    for member in cur_refs(ctx, s, q.sid, member_cat):
                        ch = ctx.M.get(member.target)
                        if ch is not None and ch.type_name == "CHARACTER":
                            owner_caps[ch.sid].append(cap)

    list_caps = collections.defaultdict(list)
    _, keep_vl = _keep(cfg)
    for q in ctx.all("SQUAD_TEMPLATE"):
        if q.values.get("is trader"):
            cap = min(owner_caps.get(q.sid, [default]))
            for r in cur_refs(ctx, s, q.sid, "vendors"):
                if r.target not in keep_vl:
                    list_caps[r.target].append(cap)
    for ch in ctx.all("CHARACTER"):
        if ch.sid in owner_caps:
            cap = min(owner_caps[ch.sid])
            for r in cur_refs(ctx, s, ch.sid, "vendors"):
                list_caps[r.target].append(cap)
    return {sid: min(values) for sid, values in list_caps.items()}


def _over_cap(tier, cap):
    rank = TIER_RANK.get(tier)
    return rank is not None and rank > cap


def plan(ctx, cfg=None, s=None, skip_squads=()):
    """-> ({list sid: {"refs": {cat: [Ref]}, "drop": {cat: [sid]}, "squads": [(squad sid, Ref)]}}, report). Read only."""
    cfg = cfg or load_rules()
    tiers = set(cfg.get("tiers", ("T5", "RELIC")))
    item_tiers = _item_tiers()
    top = {sid: TIER_RANK[tier] for sid, tier in item_tiers.items() if tier in tiers}
    shop_caps = _shop_caps(ctx, cfg, s)
    M = ctx.M
    rep = collections.Counter()
    use, loot = collections.defaultdict(list), set()
    keep_sq, keep_vl = _keep(cfg)
    legend_vl = set()   # lists of a legendary shop: its non-WH T5/RELIC pieces stay
    wh = set((cfg.get("legendary") or {}).get("wh_origins", ()))
    origin = _origins() if keep_sq else {}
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
                if r.target not in keep_vl:
                    use[r.target].append((sq.sid, r))
                if sq.sid in keep_sq:
                    legend_vl.add(r.target)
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
    forbidden = collections.defaultdict(set)
    for v in sorted(use):
        vl = M.get(v)
        if vl is None or vl.type_name != "VENDOR_LIST" or not ctx.in_game(v):
            continue
        drop = {}
        cap = shop_caps.get(v, TIER_RANK["T4"])
        for cat in CATS:
            hit = [r.target for r in cur_refs(ctx, s, v, cat)
                   if (_over_cap(item_tiers.get(r.target), cap) or (r.target in top and r.target in src))
                   and not (v in legend_vl and r.target in top and origin.get(r.target, "") not in wh)]
            d = sorted(set(hit))
            for sid in d:
                if _over_cap(item_tiers.get(sid), cap):
                    forbidden[v].add(sid)
                elif sid not in src:
                    rep["kept_no_other_source"] += 1
            if d:
                drop[cat] = d
        if drop:
            cand[v] = drop

    # An item cut from every shop that no world source holds must not leave the world (T-006 step 4: relics move).
    # Top-tier models (cfg tiers) are handed to bar_caps.relocate (ctx._shop_stranded, remote carriers); lower models
    # stay in the shop lists of their highest ceiling (exempt from the ceiling check, report kept_over_cap_no_source).
    cut = collections.defaultdict(list)   # item -> [(list, cat)] it is cut from
    for v, drop in cand.items():
        for cat, ts in drop.items():
            for t in ts:
                cut[t].append((v, cat))
    still = set()   # items that stay on some shelf
    for v in keep_vl:
        if v in M:
            for cat in CATS:
                still.update(x.target for x in cur_refs(ctx, s, v, cat))
    for v in use:
        if v in legend_vl:   # a legendary shelf is not counted as the world's source: other streams may still take a piece off it
            continue
        if v in M and M[v].type_name == "VENDOR_LIST":
            for cat in CATS:
                gone = set(cand.get(v, {}).get(cat, ()))
                still.update(r.target for r in cur_refs(ctx, s, v, cat) if r.target not in gone)
    exempt = collections.defaultdict(set)
    ctx._shop_stranded = {}
    for t in sorted(cut):
        if t in src or t in still or t not in item_tiers:
            continue
        if t in top:
            ctx._shop_stranded[t] = cut[t][0][1]
            rep["stranded_to_carriers"] += 1
            continue
        best = max(shop_caps.get(v, TIER_RANK["T4"]) for v, _ in cut[t])
        for v, cat in cut[t]:
            if shop_caps.get(v, TIER_RANK["T4"]) == best:
                cand[v][cat].remove(t)
                forbidden[v].discard(t)
                exempt[v].add(t)
        rep["kept_over_cap_no_source"] += 1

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
            opts = [(top[t], t, v, cat) for v in owners[q] for cat, ts in cand.get(v, {}).items()
                    for t in ts if t not in forbidden[v]]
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
    for v in legend_vl:
        for cat in CATS:
            for r in cur_refs(ctx, s, v, cat):
                if r.target in top and origin.get(r.target, "") not in wh and not (out.get(v) and r.target in out[v]["drop"].get(cat, ())):
                    exempt[v].add(r.target)
                    rep["legendary_pieces_kept"] += 1
    errors = shop_cap_violations(ctx, out, item_tiers, shop_caps, s, exempt)
    if errors:
        raise RuntimeError("shop tier ceiling violation: " + "; ".join(errors[:8]))
    return out, rep


def shop_cap_violations(ctx, out, item_tiers, shop_caps, s=None, exempt=None):
    errors = []
    exempt = exempt or {}
    for sid, cap in sorted(shop_caps.items()):
        d = out.get(sid)
        for cat in CATS:
            refs = d["stripped"].get(cat, []) if d else cur_refs(ctx, s, sid, cat)
            for r in refs:
                tier = item_tiers.get(r.target)
                if _over_cap(tier, cap) and r.target not in exempt.get(sid, ()):
                    errors.append(f"{sid} {cat} -> {r.target} ({tier}, cap T{cap})")
    return errors


def write_top(ctx):
    """Called by the build after all data streams: every top-tier sid by catalog arms -> build/elite_trophy_top.json
    (read by tools/streams/stock.py and the build guard in tools/gear_reach.py)."""
    cfg = load_rules()
    top = []
    if cfg.get("enabled"):
        tiers = set(cfg.get("tiers", ("T5", "RELIC")))
        top = sorted(sid for sid, tier in _item_tiers().items() if tier in tiers)
    write_json(TOP, {"enabled": bool(cfg.get("enabled")), "tiers": cfg.get("tiers"), "sids": top}, indent=0)
    return top


def apply(ctx, s, off_shelf=()):
    """Last step of the fix stream. Does nothing unless rules/elite_trophy.json has enabled=true.
    off_shelf: item sids that never go into a shop copy (rules fix.json junk_unlink, "shop_copies": true). The source list
    is changed by other streams too, so the item is taken out here, in the copy the fix stream owns.
    Writes build/elite_trophy_drops.json ({item sid: [list names]}) for the build guard (tools/gear_reach.py)."""
    cfg = load_rules()
    drops = collections.defaultdict(list)
    if cfg.get("enabled"):
        legend_lists(ctx, s, cfg)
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
                s.overrides.add((q, "r:vendors>" + v))   # the shop copy is the last word on a list an earlier stream set (economy ancient_stock)
                if clone is not None:
                    s.overrides.add((q, "r:vendors>" + clone.sid))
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
        write_json(REG, reg, ensure_ascii=False, indent=0, sort_keys=True)
    write_json(DROPS, drops, ensure_ascii=False, indent=0, sort_keys=True)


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
