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
from kmod import Ref

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MEMBERS = ("leader", "squad", "squad2", "squad3", "choosefrom list")
GEAR = ("clothing", "weapons", "crossbows")
SQ_TYPES = ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE")
TOWN_LISTS = ("residents", "default resident", "roaming squads", "bar squads")
SQUAD_NEXT = ("housemates", "slaves", "prisoners", "choosefrom list")


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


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
    def town_hold(h, c):
        return (typ(h) == "TOWN" and c in TOWN_LISTS) or (typ(h) == "FACTION" and c in ("residents", "bar squads"))
    in_town = {q for q in held if typ(q) in SQ_TYPES and any(town_hold(h, c) for h, c in held[q])}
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
        town_l = {(h, c) for h, c in hs if town_hold(h, c) or (h in in_town and c in SQUAD_NEXT)}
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
        return out

    def fixed_refs(src_refs, cat, bad, kind):
        """The category after the cut; weapon level falls back to the cap maker when nothing is left."""
        keep = [Ref(r.target, r.v0, r.v1, r.v2) for r in _live(src_refs) if r.target not in bad]
        if cat == "weapon level" and not keep:
            v0 = max([r.v0 for r in _live(src_refs)] or [30])
            keep = [Ref(caps[kind]["max_maker"], v0, 0, 0)]
            rep["maker_fallback"] += 1
        return keep

    def cut_in_place(ch, bad, kind):
        it = W.get(ch)
        for cat, targets in bad.items():
            put = []
            if cat == "weapon level" and not [r for r in _live(it.refs.get(cat, [])) if r.target not in targets]:
                put = fixed_refs(it.refs.get(cat, []), cat, targets, kind)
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
        c = s.new("CHARACTER", src.name, template=ch, sid=reg.sid(key(kind) + ch)) if ch in ctx.M else None
        if c is None:   # a record only this stream or the late mods hold: copy it by hand
            c = s.new("CHARACTER", src.name, sid=reg.sid(key(kind) + ch))
            c.values = dict(src.values)
            c.refs = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in _live(v)] for k, v in src.refs.items()}
        for cat, targets in bad.items():
            note_cut(src, cat, targets)
            c.refs[cat] = fixed_refs(src.refs.get(cat, []), cat, targets, kind)
            rep["refs_cut_" + cat.replace(" ", "_")] += len(targets)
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
            nq = s.new(sq.type_name, sq.name, template=q, sid=reg.sid(key(kind) + q)) if q in ctx.M else None
            if nq is None:
                nq = s.new(sq.type_name, sq.name, sid=reg.sid(key(kind) + q))
                nq.values = dict(sq.values)
                nq.refs = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in _live(v)] for k, v in sq.refs.items()}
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
    rep["models_removed"] = len(removed)
    relocate(ctx, s, W, held, capped, removed, R.get("move") or {}, rep, reg)
    ctx._bar_caps_removed = {k: removed[k] for k in sorted(removed)}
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
    """T-006 step 4: relics move, they do not leave the world. Every model cut from bars and town staff is added back, one
    outfit entry per cut entry, to carriers in remote biomes (pa_zone remote: no civilized town) whose worn gear has the same
    origin family (data/catalog.json origin: imperial, chaos, or the Kenshi cultures). Power armour goes only to squads that
    already wear it (pa_zone budgets stay as they are). The weight gives the model a worn share of MV["share"][tier] in its
    slot; a carrier takes at most MV["per_carrier"] models, MV["per_group"] per slot group (variants of one slot).
    A carrier is a member of a squad that a remote biome spawns. When the squad or the member also spawns elsewhere, the
    relic goes to a copy (stable sid by key "move:<sid>"): the member copy takes the member's place in the squad (the squad
    is edited in place when only remote biomes spawn it, else a squad copy replaces it in the remote biomes' lists only)."""
    if not MV.get("enabled") or not removed:
        return
    import hashlib
    import math
    import pa_zone
    cat = {x["sid"]: x for x in json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]}
    _, _, remote, _ = W.zones()
    remote = set(remote)

    def typ(sid):
        it = W.get(sid)
        return it.type_name if it is not None else None

    def far(h, c):
        return h in remote and c == "homeless spawns"

    rsq = sorted(q for q, hs in held.items() if typ(q) == "SQUAD_TEMPLATE" and q not in capped and ctx.in_game(q)
                 and hs and all(far(h, c) for h, c in hs))
    only = set(rsq)

    def excl(ch):
        """The character is held only as a member of squads that only remote biomes spawn."""
        return all(h in only and c in MEMBERS for h, c in held.get(ch, ()))

    def late_refs(sid):
        """A copy of this record would carry refs to records only the late world mods have (build check: not found)."""
        return any(r.target not in ctx.M and r.target not in s.mb.items for rs in W.get(sid).refs.values() for r in _live(rs))

    slots = []   # (squad, character, family, power armour squad)
    seen = set()
    for q in rsq:
        if q not in only and late_refs(q):
            continue
        sq = W.get(q)
        pa = W.pa_squad(q)
        for c in MEMBERS:
            for r in _live(sq.refs.get(c, [])):
                ch = r.target
                if typ(ch) != "CHARACTER" or ch in seen or not ctx.in_game(ch) or W.get(ch).values.get("unique") is True:
                    continue
                if not (q in only and excl(ch)) and late_refs(ch):
                    continue
                seen.add(ch)
                fam = collections.Counter(_family(cat[g.target]["origin"]) for gc in GEAR for g in _live(W.get(ch).refs.get(gc, []))
                                          if g.target in cat)
                f = "imperial" if fam["imperial"] >= max(1, fam["chaos"]) else "chaos" if fam["chaos"] else "kenshi"
                slots.append((q, ch, f, pa))
    rep["move_carrier_slots"] = len(slots)
    got = collections.Counter()
    groups = collections.defaultdict(collections.Counter)
    plan = collections.defaultdict(list)   # (squad, character) -> [(category, Ref)]
    per = int(MV.get("per_carrier", 3))
    per_g = int(MV.get("per_group", 1))
    share = MV.get("share") or {}
    lock = json.load(open(os.path.join(ROOT, "rules", "gear_world_lock.json"), encoding="utf-8"))["models"]
    # locked models first (they must stay in the world), then RELIC, then the rest: a carrier slot goes to what has no other way
    for sid, cuts in sorted(removed.items(), key=lambda kv: (kv[0] not in lock, cat.get(kv[0], {}).get("arms") != "RELIC", kv[0])):
        it = W.get(sid)
        if it is None:
            continue
        info = cat.get(sid, {})
        fam = _family(info.get("origin"))
        grp = info.get("group") or it.type_name
        pa = bool(W.pa_item(sid))
        sh = float(share.get(info.get("arms") or "other", share.get("other", 0.25)))
        cc, ref0 = cuts[0]

        def pool(fams, limit=True):
            out = [(q, ch) for q, ch, f, p in slots if f in fams and (p or not pa) and (not limit or got[ch] < per and groups[ch][grp] < per_g)
                   and not any(r.target == sid for r in _live(W.get(ch).refs.get(cc, [])))]
            # carriers needing no copy first, then a stable spread
            return sorted(out, key=lambda x: (not (x[0] in only and excl(x[1])), hashlib.sha1((sid + "|" + x[1]).encode()).hexdigest()))
        cand = pool({fam}) or (pool({"imperial", "chaos"}) if fam != "kenshi" else []) or pool({"imperial", "chaos", "kenshi"})
        if not cand:   # every fitting carrier is full: the model still takes one place (it must not leave the world)
            cand = sorted(pool({"imperial", "chaos", "kenshi"}, False), key=lambda x: got[x[1]])[:1]
            rep["move_over_limit"] += len(cand)
        n = min(len(cuts), len(cand))
        rep["move_short_entries"] += len(cuts) - n
        for q, ch in cand[:n]:
            refs = _live(W.get(ch).refs.get(cc, [])) + [r for c2, r in plan[(q, ch)] if c2 == cc]
            if cc == "clothing":
                slot = it.values.get("slot")
                S = sum(r.v1 for r in refs if W.get(r.target) is not None and W.get(r.target).values.get("slot") == slot)
                w = max(ref0.v1, int(math.ceil(sh * 100)), int(math.ceil(sh * S / (1 - sh))))
                put = Ref(sid, max(1, ref0.v0), w, ref0.v2)
            else:
                S = sum(r.v2 for r in refs if r.v1 == ref0.v1)
                w = max(ref0.v2, int(math.ceil(sh * 100)), int(math.ceil(sh * S / (1 - sh))))
                put = Ref(sid, max(1, ref0.v0), ref0.v1, w)
            plan[(q, ch)].append((cc, put))
            got[ch] += 1
            groups[ch][grp] += 1
            rep["move_entries"] += 1
            rep["move_entries_" + fam] += 1
        rep["move_models" if n else "move_models_lost"] += 1

    # apply: member in place, member copy; squad in place or squad copy in the remote lists
    sq_swap = collections.defaultdict(dict)   # squad -> {member: copy}
    copies = {}
    for (q, ch), puts in sorted(plan.items()):
        if q in only and excl(ch):
            for cc, r in puts:
                s.overrides.add((ch, "r:%s>%s" % (cc, r.target)))
                pa_zone._edit(ctx, s, W, ch, cc, put=[r])
            rep["move_chars_edited"] += 1
            continue
        src = W.get(ch)
        nsid = reg.sid("move:" + ch)
        c = s.new("CHARACTER", src.name, template=ch, sid=nsid) if ch in ctx.M else None
        if c is None:
            c = s.new("CHARACTER", src.name, sid=nsid)
            c.values = dict(src.values)
            c.refs = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in _live(v)] for k, v in src.refs.items()}
        for cc, r in puts:
            c.refs[cc] = [x for x in c.refs.get(cc, []) if x.target != r.target] + [r]
        copies[ch] = nsid
        sq_swap[q][ch] = nsid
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
        nsid = reg.sid("move:" + q)
        nq = s.new(sq.type_name, sq.name, template=q, sid=nsid) if q in ctx.M else None
        if nq is None:
            nq = s.new(sq.type_name, sq.name, sid=nsid)
            nq.values = dict(sq.values)
            nq.refs = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in _live(v)] for k, v in sq.refs.items()}
        for cm in MEMBERS:
            if cm in nq.refs:
                nq.refs[cm] = [Ref(swap.get(r.target, r.target), r.v0, r.v1, r.v2) for r in _live(nq.refs[cm])]
        for h, c in sorted(x for x in held[q] if far(*x)):
            old = [r for r in _live(W.get(h).refs.get(c, [])) if r.target == q]
            for tg in (q, nsid):
                s.overrides.add((h, "r:%s>%s" % (c, tg)))
            pa_zone._edit(ctx, s, W, h, c, put=[Ref(nsid, r.v0, r.v1, r.v2) for r in old[:1]], drop=[q])
            rep["move_list_swaps"] += 1
        rep["move_squads_cloned"] += 1
