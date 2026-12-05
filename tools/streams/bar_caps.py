"""Bars and town staff carry no relics (T-006 step 3, ADR 0004; playtest 24.11 "no relics in bars"). Step of the fix stream,
after living, castaway and pa_zone (every bar squad and its gear exist by then) and before race_unlink.

Capped squads (the same tests as the gear map, tools/gear_map.py squad_kind):
  bar    a squad in a TOWN or FACTION "bar squads" list, or in a town list with AI package 14499-gamedata.base (hang out in
         a bar): its capped lists are the bar lists, with the bar AI package every town list
  staff  a squad in a TOWN list (residents, default resident, roaming squads, bar squads), a FACTION "residents" list or
         the housemates/slaves/prisoners/choose-from list of such a squad, with a shop AI package or a staff name
  resident  the other town squads (not unique, elite, guard or soldier): their members except the leader wear no RELIC
Caps (rules/streams/wardrobe.json place_caps.bar / town_staff / town_resident): worn gear at most `max_arms` on the arms scale
(data/catalog.json arms), no RELIC, no power armour (rules/living.json power_rx or an arms set of pa_zone pa_sets), no
uncatalogued item of `block_mods`, "weapon level" makers at most `max_maker` (rules/streams/wardrobe.json
weapon_level_order); a character that loses every maker gets the cap maker instead.

The lever: a member that is held only by capped squads is edited in place (its refs above the cap deleted, base mod refs
included). A member also held elsewhere (guards, residents, campaigns, homeless spawns) is cloned (stable sid, key
"bar:<character sid>") and the clone takes its place in the capped squad; a capped squad also held elsewhere is cloned
(key "bar:<squad sid>") and the clone replaces it in the capped lists only. Guards and travellers keep their gear.
The build check is the gear map (tools/gear_map.py check): no bar or staff membership above the cap.
"""
import collections
import json
import os
import re

import kmod
import weapon_share
from kmod import Ref

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys as _kp_sys  # noqa: E402
_kp_sys.path.insert(0, os.path.join(ROOT, "tools"))
import paths as _kp  # noqa: E402
MEMBERS = ("leader", "squad", "squad2", "squad3", "choosefrom list")
GEAR = ("clothing", "weapons", "crossbows")
SQ_TYPES = ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE")
TOWN_LISTS = ("residents", "default resident", "roaming squads", "bar squads")
SQUAD_NEXT = ("housemates", "slaves", "prisoners", "choosefrom list")
FACTION_TOWN_LISTS = ("residents", "bar squads", "default resident", "roaming squads")
BUILDING_LISTS = ("spawns", "squad")


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def _power_rx():
    return re.compile(json.load(open(os.path.join(ROOT, "rules", "living.json"), encoding="utf-8"))["bars"]["survivors"]["power_rx"], re.I)


POWER_RX = _power_rx()


def rules():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8"))["place_caps"]


def over_items(ctx, cap, get=None):
    """Item sids above a place cap among every ARMOUR, WEAPON and CROSSBOW of the view: arms tier over cap["max_arms"]
    (RELIC included), power armour by name or arms set, or an uncatalogued item of cap["block_mods"]. get: record lookup
    (default ctx.M.get)."""
    import _shared
    import arms_audit
    get = get or ctx.M.get
    L = json.load(open(os.path.join(ROOT, "rules", "living.json"), encoding="utf-8"))
    PZ = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["pa_zone"]
    power = re.compile(L["bars"]["survivors"]["power_rx"], re.I)
    pa_sets = set(PZ["pa_sets"])
    sets = getattr(ctx, "_cap_sets", None)
    if sets is None:
        sets = ctx._cap_sets = {sid: (p.get("info") or {}).get("set") for sid, p in arms_audit.plan(ctx)["plan"].items()}
    top = _shared.arms_rank(cap["max_arms"])
    block = tuple("-" + m for m in cap.get("block_mods", []))
    out = set()
    for tname in ("ARMOUR", "WEAPON", "CROSSBOW"):
        for it in ctx.all(tname):
            sid = it.sid
            t = _shared.arms_tier(sid)
            if t is not None and _shared.arms_rank(t) > top:
                out.add(sid)
            elif t is None and sid.endswith(block):
                out.add(sid)
            elif not cap.get("allow_power") and (power.search((get(sid) or it).name or "")
                                                 or (tname == "ARMOUR" and sets.get(sid) in pa_sets)):
                out.add(sid)
    return out


def maker_over(cap):
    """WEAPON_MANUFACTURER sids ranked above cap["max_maker"] (none without the key)."""
    import _shared
    if not cap.get("max_maker"):
        return set()
    top = _shared.maker_rank(cap["max_maker"])
    rows = json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8"))["weapon_level_order"]
    return {r["sid"] for k, r in enumerate(rows) if k > top}


def copy_record(ctx, s, W, src_sid, sid):
    """A new record that copies `src_sid` as the game sees it (base + late world mods + this stream so far): live refs only,
    refs to records that exist only in the late mods dropped (the build cannot write them)."""
    src = W.get(src_sid)
    n = s.new(src.type_name, src.name, sid=sid)
    n.values = dict(src.values)
    n.refs = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in _live(v) if r.target in ctx.M or r.target in s.mb.items]
              for k, v in src.refs.items()}
    return n


def apply(ctx, s, syn):
    """-> report dict. Edits refs of capped squads' members; clones shared members and shared squads."""
    import gear_map
    import pa_zone
    R = rules()
    if not R.get("enabled"):
        return {}
    W = pa_zone.World(ctx, s, pa_zone.load_rules())
    import synergy
    reg = syn["reg"] if syn else synergy._Reg(s.mb.filename)
    rep = collections.Counter()
    caps = {"bar": R["bar"], "staff": R["town_staff"], "resident": R["town_resident"]}
    over = {k: over_items(ctx, c, W.get) for k, c in caps.items()}
    mk_over = {k: maker_over(c) for k, c in caps.items()}
    GM = gear_map.rules()

    # every live ref of the view: target -> {(holder, category)}
    held = collections.defaultdict(set)
    sids = set(W.F) | set(s.mb.items)
    for sid in sids:
        it = W.get(sid)
        if it is None:
            continue
        for c, rs in it.refs.items():
            for r in _live(rs):
                held[r.target].add((sid, c))

    def typ(sid):
        it = W.get(sid)
        return it.type_name if it is not None else None

    # squads placed in a town: TOWN lists and FACTION residents/bar squads, and (as the gear map does) the housemates, slaves,
    # prisoners and choose-from lists of such a squad
    staff_sq = lambda q: bool(gear_map.squad_kind(W.get, W.get(q), False, True, GM))  # noqa: E731

    def town_hold(h, c, q=None):
        """TOWN lists, FACTION residents/bar squads/default resident/roaming squads; a BUILDING (sign, shop) spawn list holding a
        shop or staff squad: the building stands in a town (vanilla shops and bars are placed this way)."""
        return ((typ(h) == "TOWN" and c in TOWN_LISTS) or (typ(h) == "FACTION" and c in FACTION_TOWN_LISTS)
                or (typ(h) == "BUILDING" and c in BUILDING_LISTS and q is not None and staff_sq(q)))
    in_town = {q for q in held if typ(q) in SQ_TYPES and any(town_hold(h, c, q) for h, c in held[q])}
    todo = list(in_town)
    while todo:
        it = W.get(todo.pop())
        for c in SQUAD_NEXT:
            for r in _live(it.refs.get(c, [])):
                if typ(r.target) in SQ_TYPES and r.target not in in_town:
                    in_town.add(r.target)
                    todo.append(r.target)

    # capped squads and the lists that make them capped
    rest = {}   # bar squad -> town lists that are not its bar lists (it stays a resident there)
    capped = {}   # squad -> kind ("bar" wins over "staff")
    lists = collections.defaultdict(set)   # squad -> {(holder, category)} of capped lists
    for q in sorted(held):
        if typ(q) not in SQ_TYPES or not ctx.in_game(q):
            continue
        sq = W.get(q)
        hs = held[q]
        bar_l = {(h, c) for h, c in hs if c == "bar squads" and typ(h) in ("TOWN", "FACTION")}
        town_l = {(h, c) for h, c in hs if town_hold(h, c, q) or (h in in_town and c in SQUAD_NEXT)}
        kind = gear_map.squad_kind(W.get, sq, bool(bar_l), bool(town_l), GM)
        if kind is None:
            if not (town_l and resident_squad(ctx, W, q, sq, GM)):
                continue
            capped[q], lists[q] = "resident", town_l
            continue
        capped[q] = "bar" if kind == "bar" else "staff"
        bar_ai = any(r.target == gear_map.BAR_AI for r in _live(sq.refs.get("AI packages", [])))
        lists[q] = bar_l | town_l if (kind != "bar" or bar_ai) else bar_l
        if town_l - lists[q] and resident_squad(ctx, W, q, sq, GM):
            rest[q] = town_l - lists[q]
    rep["squads_capped"] = len(capped)

    clones_ch = {}
    removed = collections.defaultdict(list)   # gear sid -> [(category, the cut Ref)]: step 4 moves them to remote carriers

    def note_cut(it, cat, targets):
        if cat in GEAR:
            for r in _live(it.refs.get(cat, [])):
                if r.target in targets:
                    removed[r.target].append((cat, Ref(r.target, r.v0, r.v1, r.v2)))

    def bad_refs(ch, kind):
        it = W.get(ch)
        out = {}
        for cat in GEAR:
            b = [r.target for r in _live(it.refs.get(cat, [])) if r.target in over[kind]]
            if b:
                out[cat] = b
        wl = [r for r in _live(it.refs.get("weapon level", []))]
        b = [r.target for r in wl if r.target in mk_over[kind]]
        if b:
            out["weapon level"] = b
        # pockets and the backpack: a quest relic priced like a fortune (the Terminator blueprint of the Strange Merchant) and a
        # power backpack are not a bar's goods (T-018 step 1; the vendor lists carry the same cut)
        vmax = caps[kind].get("vendor_item_max")
        b = []
        for r in _live(it.refs.get("inventory", [])):
            g = W.get(r.target)
            if vmax and g is not None and g.type_name in ("ITEM", "MAP_ITEM") and (g.values.get("value") or 0) > vmax:
                b.append(r.target)
        if b:
            out["inventory"] = b
        if not caps[kind].get("allow_power"):
            b = [r.target for r in _live(it.refs.get("backpack", []))
                 if W.get(r.target) is not None and W.get(r.target).type_name == "CONTAINER" and POWER_RX.search(W.get(r.target).name or "")]
            if b:
                out["backpack"] = b
        return out

    def fixed_refs(src_refs, cat, bad, kind):
        """The category after the cut; weapon level falls back to the cap maker when nothing is left."""
        keep = [Ref(r.target, r.v0, r.v1, r.v2) for r in _live(src_refs) if r.target not in bad]
        if cat == "weapon level" and not keep:
            v0 = max([r.v0 for r in _live(src_refs)] or [30])
            keep = [Ref(caps[kind]["max_maker"], v0, 0, 0)]
            rep["maker_fallback"] += 1
        return keep

    def refilled(sid, src_refs, bad):
        """{target: ref} that restores the armed chance of a character whose weapon chances stream wardrobe dealt."""
        if sid not in getattr(ctx, "weapon_dealt", ()):
            return {}
        return weapon_share.refill(_live(src_refs), [r for r in _live(src_refs) if r.target not in bad])

    def cut_in_place(ch, bad, kind):
        it = W.get(ch)
        for cat, targets in bad.items():
            put = []
            if cat == "weapon level" and not [r for r in _live(it.refs.get(cat, [])) if r.target not in targets]:
                put = fixed_refs(it.refs.get(cat, []), cat, targets, kind)
            if cat == "weapons":
                put = list(refilled(ch, it.refs.get(cat, []), targets).values())
            for t in targets + [r.target for r in put]:
                s.overrides.add((ch, "r:%s>%s" % (cat, t)))
            note_cut(it, cat, targets)
            pa_zone._edit(ctx, s, W, ch, cat, put=put, drop=targets)
            rep["refs_cut_" + cat.replace(" ", "_")] += len(targets)
        if bad.get("weapons") and not [r for r in _live(W.get(ch).refs.get("weapons", [])) if r.target not in bad["weapons"]]:
            rep["left_unarmed"] += 1
        rep["chars_edited"] += 1

    def key(kind):   # bar and staff caps are one class; resident copies keep their own sid
        return "res:" if kind == "resident" else "bar:"

    def clone_char(ch, bad, kind):
        if (key(kind), ch) in clones_ch:
            return clones_ch[(key(kind), ch)]
        src = W.get(ch)
        c = copy_record(ctx, s, W, ch, reg.sid(key(kind) + ch))
        for cat, targets in bad.items():
            note_cut(src, cat, targets)
            c.refs[cat] = fixed_refs(src.refs.get(cat, []), cat, targets, kind)
            if cat == "weapons":
                new_ = refilled(ch, src.refs.get(cat, []), targets)
                c.refs[cat] = [new_.get(r.target, r) for r in c.refs[cat]]
            rep["refs_cut_" + cat.replace(" ", "_")] += len(targets)
        if ch in getattr(ctx, "weapon_dealt", ()):
            ctx.weapon_dealt.add(c.sid)
        if bad.get("weapons") and not c.refs.get("weapons"):
            rep["left_unarmed"] += 1
        clones_ch[(key(kind), ch)] = c.sid
        rep["chars_cloned"] += 1
        return c.sid

    def outside_of(q):
        """Holders of a capped squad outside its capped lists."""
        return {(h, c) for h, c in held[q] if (h, c) not in lists[q]}

    def capped_only(ch, kind):
        """The character is held only as a member of capped squads of this kind that spawn nowhere else."""
        return all(h in capped and capped[h] == kind and c in member_cats(kind) and not outside_of(h) for h, c in held.get(ch, ()))

    sq_copy = {}   # capped squad -> its capped copy (the vendor lists of the copy are cut, the original keeps its own)
    # second pass: a bar squad that is also in other town lists is a resident there once its bar copy has left the bar lists
    done = set()
    for q in sorted(capped) + sorted(rest):
        if q in rest and q in done:
            capped[q], lists[q] = "resident", rest[q]
        done.add(q)
        kind = capped[q]
        sq = W.get(q)
        members = [(cat, r.target) for cat in member_cats(kind) for r in _live(sq.refs.get(cat, []))
                   if typ(r.target) == "CHARACTER" and (kind != "resident" or resident_char(ctx, W, r.target, GM))]
        todo = {}
        for cat, ch in members:
            if ch in todo:
                continue
            b = bad_refs(ch, kind)
            if b:
                todo[ch] = b
        if not todo:
            continue
        swap = {}   # member -> clone sid
        for ch, b in sorted(todo.items()):
            if capped_only(ch, kind):
                cut_in_place(ch, b, kind)
            else:
                swap[ch] = clone_char(ch, b, kind)
        if not swap:
            continue
        if outside_of(q):   # the squad also spawns elsewhere: a capped copy takes its place in the capped lists only
            nq = copy_record(ctx, s, W, q, reg.sid(key(kind) + q))
            for cat in member_cats(kind):
                if cat in nq.refs:
                    nq.refs[cat] = [Ref(swap.get(r.target, r.target), r.v0, r.v1, r.v2) for r in _live(nq.refs[cat])]
            for h, c in sorted(lists[q]):
                old = [r for r in _live(W.get(h).refs.get(c, [])) if r.target == q]
                put = [Ref(nq.sid, r.v0, r.v1, r.v2) for r in old[:1]]
                for t in (q, nq.sid):
                    s.overrides.add((h, "r:%s>%s" % (c, t)))
                pa_zone._edit(ctx, s, W, h, c, put=put, drop=[q])
                rep["list_swaps"] += 1
            rep["squads_cloned"] += 1
            sq_copy[q] = nq.sid
        else:   # held only by capped lists: the squad takes the capped members itself
            for cat in member_cats(kind):
                old = [r for r in _live(sq.refs.get(cat, [])) if r.target in swap]
                if not old:
                    continue
                put = [Ref(swap[r.target], r.v0, r.v1, r.v2) for r in old]
                for r in old:
                    s.overrides.add((q, "r:%s>%s" % (cat, r.target)))
                    s.overrides.add((q, "r:%s>%s" % (cat, swap[r.target])))
                pa_zone._edit(ctx, s, W, q, cat, put=put, drop=[r.target for r in old])
            rep["squads_edited"] += 1
    vendor_lists(ctx, s, W, held, capped, sq_copy, over, rep, reg, removed)
    rep["models_removed"] = len(removed)
    ctx._bar_caps_removed = {k: removed[k] for k in sorted(removed)}
    moving = collections.defaultdict(list, removed)
    for sid, gcat in sorted((getattr(ctx, "_shop_stranded", None) or {}).items()):   # cut from every shop, no other source
        if sid not in moving and W.get(sid) is not None:
            moving[sid].append((gcat, shop_cut_ref(ctx, sid, gcat)))
            rep["models_from_shops"] += 1
    for sid, gcat in sorted(lost_locked(ctx, s, moving).items()):   # locked, no world source left: placed like a cut model
        if W.get(sid) is not None:
            moving[sid].append((gcat, shop_cut_ref(ctx, sid, gcat)))
            rep["locked_unsourced"] += 1
    relocate(ctx, s, W, held, capped, moving, R.get("move") or {}, rep, reg)
    import _shared
    W_ = W.get
    json.dump({"_doc": "T-006 step 3: gear cut from bar and town staff characters (tools/streams/bar_caps.py); step 4 moves the "
                       "RELIC, T5 and power armour models to remote carriers", "report": dict(rep),
               "models": [{"sid": k, "name": (W_(k).name if W_(k) is not None else k), "arms": _shared.arms_tier(k),
                           "refs": len(v)} for k, v in sorted(removed.items())]},
              open(os.path.join(ROOT, "build", "bar_caps.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    reg.save()
    for k, v in rep.items():
        s.report["bar_caps_" + k] = v
    return dict(rep)


VENDOR_CATS = ("clothing", "weapons", "crossbows", "armour blueprints", "weapon blueprints", "crossbow blueprints", "backpack blueprints",
               "backpacks", "items")


def vendor_lists(ctx, s, W, held, capped, sq_copy, over, rep, reg, removed):
    """T-015 D1: the stock of a bar or staff squad ("vendors" lists, a trader sitting in a bar) is for sale in the bar: no RELIC, T5 or
    power armour, the same cap as the worn gear (the Strange Merchant squad of Flats Lagoon sold Ultramarines blueprints). A list held
    only by capped squads of the same kind is cut in place; a list also held elsewhere gets a capped copy (key "barv:<list sid>")
    that replaces it in the capped squads only. The cut refs go to the remote carriers with the cut worn gear (`removed`)."""
    power = re.compile(json.load(open(os.path.join(ROOT, "rules", "living.json"), encoding="utf-8"))["bars"]["survivors"]["power_rx"], re.I)

    caps_rules = rules()
    vmax = {"bar": caps_rules["bar"].get("vendor_item_max"), "staff": caps_rules["town_staff"].get("vendor_item_max")}

    def bad(vl, kind):
        out = {}
        for cat, rs in vl.refs.items():
            b = []
            for r in _live(rs):
                it = W.get(r.target)
                if r.target in over[kind] or (it is not None and it.type_name == "CONTAINER" and power.search(it.name or "")):
                    b.append(r.target)
                elif (it is not None and it.type_name in ("ITEM", "MAP_ITEM") and vmax.get(kind)
                      and (it.values.get("value") or 0) > vmax[kind]):   # a quest relic priced like a fortune is not a bar's stock
                    b.append(r.target)
            if b:
                out[cat] = b
        return out
    copies = {}
    for q in sorted(capped):
        kind = capped[q]
        if kind == "resident":
            continue
        tgt = sq_copy.get(q, q)
        sq = W.get(tgt)
        for r in _live(sq.refs.get("vendors", [])):
            vl = W.get(r.target)
            if vl is None or vl.type_name != "VENDOR_LIST":
                continue
            b = bad(vl, kind)
            if not b:
                continue
            users = {h for h, c in held.get(r.target, ()) if c == "vendors"}
            alone = users <= {tgt} if tgt != q else users <= {q}
            if alone:
                lst = r.target
            else:
                if (kind, r.target) not in copies:
                    c = copy_record(ctx, s, W, r.target, reg.sid("barv:" + kind + ":" + r.target))
                    copies[(kind, r.target)] = c.sid
                    rep["vendor_lists_cloned"] += 1
                lst = copies[(kind, r.target)]
                put = [Ref(lst, r.v0, r.v1, r.v2)]
                s.overrides.add((tgt, "r:vendors>" + r.target))
                s.overrides.add((tgt, "r:vendors>" + lst))
                pa_zone_edit(ctx, s, W, tgt, "vendors", put=put, drop=[r.target])
            for cat, targets in b.items():
                if lst in s.mb.items and s.mb.items[lst].change == kmod.CHANGE_NEW:
                    s.mb.items[lst].refs[cat] = [x for x in s.mb.items[lst].refs.get(cat, []) if x.target not in targets]
                else:
                    for t_ in targets:
                        s.overrides.add((lst, "r:%s>%s" % (cat, t_)))
                    pa_zone_edit(ctx, s, W, lst, cat, drop=targets)
                rep["vendor_refs_cut"] += len(targets)
    return rep


def pa_zone_edit(ctx, s, W, sid, cat, put=None, drop=None):
    import pa_zone
    return pa_zone._edit(ctx, s, W, sid, cat, put=put, drop=drop)


def lost_locked(ctx, s, skip=(), lock=None):
    """Models of rules/gear_world_lock.json that no world source holds in the view the build guard will see (the stream view
    plus this stream's own edits so far; tools/gear_reach.py guard): sid -> outfit category ("clothing", "weapons"). The lock
    is a promise that the world keeps holding the model; a catalog refresh moves the other streams' pools, so a model can be
    left with no carrier although nothing cut it. relocate() puts it on a lore-fitting remote carrier. skip: sids already
    moving. lock: {sid: [tier, name]} (default: the lock file)."""
    import types
    import gear_reach
    if lock is None:
        cfg = json.load(open(gear_reach.GUARD, encoding="utf-8"))
        lock_p = os.path.join(ROOT, cfg.get("lock_file", "rules/gear_world_lock.json"))
        if not cfg.get("enabled") or not cfg.get("lock_tiers") or not os.path.exists(lock_p):
            return {}
        lock = json.load(open(lock_p, encoding="utf-8"))["models"]
    M = dict(ctx.M)
    for sid, own in s.mb.items.items():
        if own.change == kmod.CHANGE_NEW:
            M[sid] = own
        elif sid in ctx.M:
            m = {sid: kmod._copy(ctx.M[sid])}
            kmod.apply(m, kmod.ModFile(items=[own]), removed=False)
            if sid in m:
                M[sid] = m[sid]
    by_type = collections.defaultdict(list)
    for it in M.values():
        by_type[it.type_name].append(it)
    view = types.SimpleNamespace(M=M, in_game=ctx.in_game, lo=ctx.lo, _placed_towns=gear_reach.placed_towns(ctx),
                                 all=lambda t: [i for i in by_type.get(t, ()) if ctx.in_game(i.sid)])
    R = gear_reach.reach(view)
    cat_of = {"ARMOUR": "clothing", "WEAPON": "weapons", "CROSSBOW": "crossbows"}
    out = {}
    for sid in sorted(lock):
        it = M.get(sid)
        if sid in skip or it is None or not ctx.in_game(sid) or it.type_name not in cat_of:
            continue
        if not gear_reach.in_world(R.get(sid, {})):
            out[sid] = cat_of[it.type_name]
    return out


def shop_cut_ref(ctx, sid, gcat):
    """An outfit entry for a model cut from every shop (the shape of a character's entry: clothing (qty, chance, 0), weapons
    (qty, slot, chance), crossbows (qty, chance)); two-handed weapons go on the back slot."""
    if gcat == "weapons":
        back = (_catalog_group(sid) or "") in ("weapon:heavy", "weapon:polearm")
        return Ref(sid, 1, 1 if back else 0, 100)
    return Ref(sid, 1, 100, 0)


def _catalog_group(sid):
    global _CAT_GROUP
    if _CAT_GROUP is None:
        _CAT_GROUP = {x["sid"]: x.get("group") for x in
                      json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]}
    return _CAT_GROUP.get(sid)


_CAT_GROUP = None


def member_cats(kind):
    """Member categories a cap covers: a resident squad's leader keeps their gear (gear map role "leader")."""
    return tuple(c for c in MEMBERS if c != "leader") if kind == "resident" else MEMBERS


def resident_squad(ctx, W, q, sq, GM):
    """A town squad whose members are gear map "resident": not unique, elite, guard or soldier."""
    import _shared
    soldier = re.compile(GM["soldier_ai_rx"], re.I)
    ais = [(W.get(r.target).name or "") for r in _live(sq.refs.get("AI packages", [])) if W.get(r.target) is not None]
    elite = GM.get("elite_mod", "KMM_Elite.mod")
    return not (sq.type_name == "UNIQUE_SQUAD_TEMPLATE" or ctx.origin.get(q, "") == elite or q.endswith("-" + elite)
                or _shared.is_guard(ctx, sq) or any(soldier.search(a) for a in ais))


def resident_char(ctx, W, ch, GM):
    elite = GM.get("elite_mod", "KMM_Elite.mod")
    return W.get(ch).values.get("unique") is not True and not ch.endswith("-" + elite) and ctx.in_game(ch)


def _family(origin):
    o = (origin or "").split(":")[0]
    return o if o in ("imperial", "chaos") else "kenshi"


def relocate(ctx, s, W, held, capped, removed, MV, rep, reg):
    """T-006 step 4: relics move, they do not leave the world. Every model cut from bars and town staff (and every locked model
    that no world source holds, lost_locked) is added back, one
    outfit entry per cut entry, to a carrier that fits its lore:
      - Imperial and Chaos models (catalog origin `imperial`, `chaos`) go to members of squads of the relic factions
        (rules/streams/relics.json arms relic_faction_extra, wardrobe context lore_hard power_armor, conductor relic factions)
        and of KMM_Relics squads (Astartes chapters, expeditions), of the same family first;
      - the other models go to human-bodied members (MV["carrier_race_rx"]) of squads that remote biomes spawn, not to slaves,
        prisoners, children, robots or monsters, and not to squads whose AI packages send them to town bars (MV["carrier_town_rx"]).
    Only squads that a remote biome (pa_zone remote: no civilized town) spawns carry. Power armour goes only to squads that
    already wear it (pa_zone budgets stay as they are). Weights: a moved model takes MV["model_share"] of its slot group
    (above the 5 % that the gear check counts); the moved models of one slot group together stay within MV["share"][tier].
    A carrier takes at most MV["per_carrier"] models. When the squad or the member also spawns elsewhere, the relic goes to a
    copy (stable sid by key "move:<sid>"): the member copy takes the member's place in the squad (the squad is edited in place when
    only remote biomes spawn it, else a squad copy replaces it in the remote biomes' lists only). Locked models
    (rules/gear_world_lock.json) go first; a model with no room anywhere takes one place over the group share: no model leaves
    the world (report move_over_limit)."""
    if not MV.get("enabled") or not removed:
        return
    import hashlib
    import math
    import pa_zone
    cat = {x["sid"]: x for x in json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]}
    lock = json.load(open(os.path.join(ROOT, "rules", "gear_world_lock.json"), encoding="utf-8"))["models"]
    _, _, remote, _ = W.zones()
    remote = set(remote)
    race_ok = re.compile(MV["carrier_race_rx"], re.I)
    skip_rx = re.compile(MV["carrier_skip_rx"], re.I)
    town_rx = re.compile(MV["carrier_town_rx"], re.I) if MV.get("carrier_town_rx") else None   # AI packages that send a squad to town bars

    def typ(sid):
        it = W.get(sid)
        return it.type_name if it is not None else None

    def far(h, c):
        return h in remote and c == "homeless spawns"

    def name_of(sid):
        it = W.get(sid)
        return (it.name or "") if it is not None else ""

    # relic factions as relics.py defines them
    wd = _kp.expand_root(json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8")))
    rl = json.load(open(os.path.join(ROOT, "rules", "streams", "relics.json"), encoding="utf-8"))
    rnames = set(wd["context"]["lore_hard"]["power_armor"]["factions"]) | set(rl["arms"].get("relic_faction_extra", []))
    try:
        rnames |= {f_["name"] for f_ in __import__("conductor_data").load()["factions"].values() if f_.get("relic")}
    except Exception:   # noqa: BLE001 - the conductor data are optional here
        pass
    rfac = {sid for sid in W.sids("FACTION") if name_of(sid) in rnames}

    # squads held as slaves or prisoners are not carriers
    sub = {r.target for it in W.F.values() if it.type_name in SQ_TYPES for c in ("slaves", "prisoners") for r in _live(it.refs.get(c, []))}

    def squad_ok(q):
        sq = W.get(q)
        if typ(q) != "SQUAD_TEMPLATE" or q in capped or q in sub or not ctx.in_game(q) or not held.get(q):
            return False
        if not any(far(h, c) for h, c in held[q]):
            return False
        ais = " ".join(name_of(r.target) for r in _live(sq.refs.get("AI packages", [])))
        return not skip_rx.search(sq.name or "") and not skip_rx.search(ais) and not (town_rx and town_rx.search(ais))

    only = {q for q in W.sids("SQUAD_TEMPLATE") if squad_ok(q) and all(far(h, c) for h, c in held[q])}

    def excl(ch):
        """The character is held only as a member of squads that only remote biomes spawn."""
        return all(h in only and c in MEMBERS for h, c in held.get(ch, ()))

    def late_refs(sid):
        """A copy of this record would carry refs to records only the late world mods have (the build cannot write them)."""
        return any(r.target not in ctx.M and r.target not in s.mb.items for rs in W.get(sid).refs.values() for r in _live(rs))

    slots = []   # (squad, character, family, relic squad, power armour squad)
    seen = set()
    skipped = collections.Counter()
    for q in sorted(W.sids("SQUAD_TEMPLATE")):
        if not squad_ok(q):
            continue
        sq = W.get(q)
        fr = [r.target for r in _live(sq.refs.get("faction", []))]
        own = ctx.origin.get(q, "") == MV.get("relic_mod", "KMM_Relics.mod")
        if own and q not in only:
            continue   # KMM_Relics squads keep their spawn entries (chapter and expedition tests); they carry only in place
        relic_sq = bool(fr and fr[0] in rfac) or own
        pa = W.pa_squad(q)
        for c in MEMBERS:
            for r in _live(sq.refs.get(c, [])):
                ch = r.target
                if typ(ch) != "CHARACTER" or ch in seen or not ctx.in_game(ch) or W.get(ch).values.get("unique") is True:
                    continue
                rn = " ".join(name_of(x.target) for x in _live(W.get(ch).refs.get("race", [])))
                if (rn.strip() and not race_ok.search(rn)) or skip_rx.search(rn) or skip_rx.search(name_of(ch)):   # no race ref = the default human
                    skipped[rn.strip() or "?"] += 1
                    continue
                if not (q in only and excl(ch)) and (late_refs(ch) or (q not in only and late_refs(q))):
                    skipped["late refs"] += 1
                    continue
                seen.add(ch)
                fam = collections.Counter(_family(cat[g.target]["origin"]) for gc in GEAR for g in _live(W.get(ch).refs.get(gc, []))
                                          if g.target in cat)
                f = "imperial" if fam["imperial"] >= max(1, fam["chaos"]) else "chaos" if fam["chaos"] else "kenshi"
                slots.append((q, ch, f, relic_sq, pa))
    rep["move_carrier_slots"] = len(slots)
    rep["move_carrier_skipped"] = sum(skipped.values())
    if os.environ.get("KMM_DBG_MOVE"):
        print("MOVEDBG slots", collections.Counter((f, r, p) for _, _, f, r, p in slots), "skipped", skipped.most_common(14))

    got = collections.Counter()
    used = collections.defaultdict(int)   # (character, category, group key) -> moved models
    base = {}   # (character, category, group key) -> live weight sum of the group before any move
    plan = collections.defaultdict(list)   # (squad, character) -> [(category, Ref)]
    per = int(MV.get("per_carrier", 8))
    ms = float(MV.get("model_share", 0.07))
    share = MV.get("share") or {}

    def gkey(it, cc, ref0):
        return it.values.get("slot") if cc == "clothing" else ref0.v1

    def gsum(ch, cc, key):
        k = (ch, cc, key)
        if k not in base:
            tot = 0
            for r in _live(W.get(ch).refs.get(cc, [])):
                if cc == "clothing":
                    g = W.get(r.target)
                    if g is not None and g.values.get("slot") == key:
                        tot += r.v1
                elif cc == "crossbows":
                    tot += r.v1
                elif r.v1 == key:
                    tot += r.v2
            base[k] = max(100, tot)
        return base[k]

    order = sorted(removed.items(), key=lambda kv: (kv[0] not in lock, cat.get(kv[0], {}).get("arms") != "RELIC", kv[0]))
    for sid, cuts in order:
        it = W.get(sid)
        if it is None:
            continue
        info = cat.get(sid, {})
        fam = _family(info.get("origin"))
        pa = bool(W.pa_item(sid))
        sh = float(share.get(info.get("arms") or "other", share.get("other", 0.25)))
        room = max(1, int(sh // ms))
        cc, ref0 = cuts[0]
        key = gkey(it, cc, ref0)

        def pool(fams, relic_only, limit=True):
            out = []
            for q, ch, f, rsq, p in slots:
                if f not in fams or (pa and not p) or (relic_only and not rsq) or (limit and (got[ch] >= per or used[(ch, cc, key)] >= room)):
                    continue
                if any(r.target == sid for r in _live(W.get(ch).refs.get(cc, []))):
                    continue
                out.append((q, ch))
            return sorted(out, key=lambda x: (not (x[0] in only and excl(x[1])), hashlib.sha1((sid + "|" + x[1]).encode()).hexdigest()))
        if fam == "kenshi":
            cand = pool({"kenshi"}, False) or pool({"kenshi", "imperial", "chaos"}, False)
        else:
            cand = pool({fam}, True) or pool({"imperial", "chaos"}, True) or pool({"imperial", "chaos", "kenshi"}, False)
        if not cand:   # every model stays in the world: one place over the group share when no carrier has room
            # the least loaded carrier of the slot group: piled on one body the moved weights dilute each other below
            # the 5 % worn chance the gear check counts
            cand = sorted(pool({"imperial", "chaos", "kenshi"}, False, False), key=lambda x: used[(x[1], cc, key)])[:1]
            rep["move_over_limit"] += len(cand)
        n = min(len(cuts), len(cand))
        rep["move_short_entries"] += len(cuts) - n
        for q, ch in cand[:n]:
            S = gsum(ch, cc, key)
            w = max(1, int(math.ceil(ms * S / (1 - ms))))
            put = Ref(sid, max(1, ref0.v0), w, ref0.v2) if cc == "clothing" else Ref(sid, max(1, ref0.v0), w, 0) if cc == "crossbows" else Ref(sid, max(1, ref0.v0), ref0.v1, w)
            plan[(q, ch)].append((cc, put))
            got[ch] += 1
            used[(ch, cc, key)] += 1
            rep["move_entries"] += 1
            rep["move_entries_" + fam] += 1
        rep["move_models" if n else "move_models_lost"] += 1

    # apply: member in place, member copy; squad in place or squad copy in the remote lists
    sq_swap = collections.defaultdict(dict)   # squad -> {member: copy}
    for (q, ch), puts in sorted(plan.items()):
        if q in only and excl(ch):
            for cc, r in puts:
                s.overrides.add((ch, "r:%s>%s" % (cc, r.target)))
                pa_zone._edit(ctx, s, W, ch, cc, put=[r])
            rep["move_chars_edited"] += 1
            continue
        c = copy_record(ctx, s, W, ch, reg.sid("move:" + ch))
        for cc, r in puts:
            c.refs[cc] = [x for x in c.refs.get(cc, []) if x.target != r.target] + [r]
        sq_swap[q][ch] = c.sid
        rep["move_chars_cloned"] += 1
    for q, swap in sorted(sq_swap.items()):
        sq = W.get(q)
        if q in only:
            for cm in MEMBERS:
                old = [r for r in _live(sq.refs.get(cm, [])) if r.target in swap]
                if not old:
                    continue
                for r in old:
                    s.overrides.add((q, "r:%s>%s" % (cm, r.target)))
                    s.overrides.add((q, "r:%s>%s" % (cm, swap[r.target])))
                pa_zone._edit(ctx, s, W, q, cm, put=[Ref(swap[r.target], r.v0, r.v1, r.v2) for r in old], drop=[r.target for r in old])
            rep["move_squads_edited"] += 1
            continue
        nq = copy_record(ctx, s, W, q, reg.sid("move:" + q))
        for cm in MEMBERS:
            if cm in nq.refs:
                nq.refs[cm] = [Ref(swap.get(r.target, r.target), r.v0, r.v1, r.v2) for r in _live(nq.refs[cm])]
        for h, c in sorted(x for x in held[q] if far(*x)):
            old = [r for r in _live(W.get(h).refs.get(c, [])) if r.target == q]
            for tg in (q, nq.sid):
                s.overrides.add((h, "r:%s>%s" % (c, tg)))
            pa_zone._edit(ctx, s, W, h, c, put=[Ref(nq.sid, r.v0, r.v1, r.v2) for r in old[:1]], drop=[q])
            rep["move_list_swaps"] += 1
        rep["move_squads_cloned"] += 1
