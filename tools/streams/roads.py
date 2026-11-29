"""Roads and the wild (docs/ideas/synthesis.md wave A: E3, H1, K2, E5). Row `roads` of rules/living.json, run by living.py.
Data only; the engine spawns and moves these records like vanilla ones. Each part has its own switch and counters
`liv_roads_<part>_*`.

  masters  (E3) travelling trader squads (town roaming or biome spawns) without any world state get the alive-condition of
           the boss the data already names for their faction.
  holds    (H1) camps and forts without roaming squads send out a patrol or carrier squad their faction already roams from
           another town (never one that walks only after someone's fall); one new place per region, a total cap, places with no
           residents stay empty.
  herds    (K2) prey herds regain part of their vanilla weight in the regions where the vanilla list puts them, never above
           the vanilla share; beast faction relations are audited (counters only, nothing written).
  taxes    (E5) a travelling copy of the City Tax Collectors whose prefect carries a money item. It takes no tax dialogue
           package: the original one charges whoever talks to the collector anywhere.
New records have fixed sids (`sid_base`, 800000-800999) in the stream's own mod; the sequential registry is not used."""
import collections

import kmod
from kmod import F32, Ref

import synergy as SY

SID_SPAN = 1000
PARTS = ("masters", "holds", "herds", "taxes")
MEMBERS = ("leader", "squad", "squad2")
ANIMALS = ("animals", "animals2")


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def _rec(s, sid):
    """A record as it will be after this stream."""
    return s.mb.resolve(sid)


def _refs(s, sid, cat):
    it = _rec(s, sid)
    return _live(it.refs.get(cat, [])) if it is not None else []


def _faction(s, sid):
    f = _refs(s, sid, "faction")
    return f[0].target if f else None


def _signals(s, squad):
    out = set()
    for r in _refs(s, squad, "AI packages"):
        p = _rec(s, r.target)
        if p is not None:
            out.add(p.values.get("signal func", 0))
    return out


def _members(s, squad, cats=MEMBERS):
    return [_rec(s, m.target) for c in cats for m in _refs(s, squad, c)]


def _travelling(L):
    """Squad sids on a roaming path: TOWN "roaming squads" and BIOME_GROUP "homeless spawns" (pending records included)."""
    s, out = L.s, set()
    for sid in set(L.M) | set(s.mb.items):
        it = _rec(s, sid)
        if it is None or not L.ctx.in_game(sid):
            continue
        cat = "roaming squads" if it.type_name == "TOWN" else "homeless spawns" if it.type_name == "BIOME_GROUP" else None
        if cat:
            out.update(r.target for r in _live(it.refs.get(cat, [])))
    return sorted((q for q in out if _rec(s, q) is not None and _rec(s, q).type_name == "SQUAD_TEMPLATE" and L.ctx.in_game(q)),
                  key=SY._numkey)


def _alive_state(L, sid):
    """A state that only says "this character is alive" (one NPC-is-1 condition)."""
    w = L.M.get(sid)
    if w is None or w.type_name != "WORLD_EVENT_STATE":
        return False
    rs = [(k, r) for k, v in w.refs.items() for r in _live(v)]
    return len(rs) == 1 and rs[0][0] == "NPC is" and rs[0][1].v0 == 1


def _masters(L, R, rep):
    s = L.s
    table = {}
    for e in R["bosses"]:
        fid = L.faction(e["faction"])
        if fid is None or not _alive_state(L, e["state"]):
            rep("boss_missing")
            continue
        table[fid] = e["state"]
    for q in _travelling(L):
        if not _rec(s, q).values.get("is trader") or _refs(s, q, "world state"):
            continue
        state = table.get(_faction(s, q))
        if state is None:
            rep("no_boss_named")
            continue
        s.add_refs(q, "world state", [Ref(state, 1, 0, 0)])
        L.roads_plan["masters"].append((q, state))
        rep("squads")


def _positions(L):
    import gear_reach
    placed = gear_reach.placed_towns(L.ctx)   # puts tools/conductor on the path
    pos = getattr(L, "_pos", None)
    if pos is None:
        import gen_conductor
        pos = L._pos = gen_conductor.town_positions(L.ctx.lo)
    return placed, pos


def _carriers(L, R, towns):
    """faction -> squads it already roams from a placed town that travel on their own (patrol or town to town), people only;
    squads that camp, raid or occupy towns are left out. Patrols before traders."""
    s, out = L.s, collections.defaultdict(set)
    travel, stay = set(R["travel_signals"]), set(R["skip_signals"])
    for t in towns:
        for r in _refs(s, t, "roaming squads"):
            q = r.target
            it = _rec(s, q)
            if it is None or it.type_name != "SQUAD_TEMPLATE" or not L.ctx.in_game(q):
                continue
            sig, mem = _signals(s, q), _members(s, q)
            if not sig & travel or sig & stay or not mem or any(m is None or m.type_name != "CHARACTER" or m.values.get("unique")
                                                                 for m in mem):
                continue
            if any(w.v0 == 0 for w in _refs(s, q, "world state")):   # walks only after someone's fall
                continue
            out[_faction(s, q)].add(q)
    return {f: sorted(qs, key=lambda q: (bool(_rec(s, q).values.get("is trader")), SY._numkey(q))) for f, qs in out.items() if f}


def _region(rm, areas, p):
    x, y = int((p[0] + areas.ORIGIN) // areas.PX), int((p[1] + areas.ORIGIN) // areas.PX)
    c = rm.cell[x][y] if 0 <= x < rm.W and 0 <= y < rm.H else None
    return c.sid if c is not None else None


def _holds(L, R, rep):
    import areas
    s = L.s
    placed, pos = _positions(L)
    towns = sorted((t for t in placed if _rec(s, t) is not None and L.ctx.in_game(t)), key=SY._numkey)
    carriers = _carriers(L, R, towns)
    rm = areas.RegionMap(L.M)
    used, added = collections.Counter(), 0
    for t in towns:
        town = _rec(s, t)
        if town.values.get("type") not in R["types"] or t not in pos or _refs(s, t, "roaming squads"):
            continue
        if town.name in R["skip_places"] or town.values.get("is secret") or not _refs(s, t, "residents"):
            rep("empty_on_purpose")
            continue
        own = carriers.get(_faction(s, t))
        if not own:
            rep("no_squad")
            continue
        region = _region(rm, areas, pos[t])
        if region is None or used[region] >= int(R["per_region"]):
            rep("region_full")
            continue
        if added >= int(R["max_places"]):
            rep("over_cap")
            continue
        s.add_refs(t, "roaming squads", [Ref(own[0], int(R["count"]), 0, 0)])
        L.roads_plan["holds"].append((t, own[0], region))
        used[region] += 1
        added += 1
        rep("places")


def _herds(L, R, rep):
    s = L.s
    van = {}
    for _, m, _ in L.ctx.van:
        kmod.apply(van, m)
    herds = [q for q in R["squads"] if q in van and _rec(s, q) is not None and L.ctx.in_game(q)]
    if len(herds) < len(R["squads"]):
        rep("squad_missing", len(R["squads"]) - len(herds))
    for b in sorted((b for b, it in van.items() if it.type_name == "BIOME_GROUP" and b in L.M and L.ctx.in_game(b)), key=SY._numkey):
        vrefs = _live(van[b].refs.get("homeless spawns", []))
        vtotal = sum(max(0, r.v0) for r in vrefs)
        cur = {r.target: r for r in _refs(s, b, "homeless spawns")}
        total = sum(max(0, r.v0) for r in cur.values())
        if not vtotal or not total:
            continue
        room = int(total * float(R["biome_cap"]))
        for r in vrefs:
            if r.target not in herds or r.v0 <= 0:
                continue
            old = cur.get(r.target)
            have = old.v0 if old else 0
            add = min(int(total * float(R["share_of_vanilla"]) * r.v0 / vtotal) - have, room)
            if add <= 0:
                rep("kept")
                continue
            new = Ref(r.target, have + add, old.v1 if old else r.v1, old.v2 if old else r.v2)
            lst = s.change(b).refs.setdefault("homeless spawns", [])
            lst[:] = [x for x in lst if x.target != r.target] + [new]
            s.overrides.add((b, "r:homeless spawns>" + r.target))   # on purpose over the relic budget's rescaled weight
            L.roads_plan["herds"].append((b, r.target, have, have + add, total))
            room -= add
            rep("weights")
    # relation audit: a prey faction with a hostile relation would hunt; a beast faction with an empty table is only counted
    prey = {_faction(s, q) for q in herds}
    beasts = set()
    for q in _travelling(L):
        mem = _members(s, q, MEMBERS + ANIMALS)
        if mem and all(m is not None and m.type_name == "ANIMAL_CHARACTER" for m in mem):
            beasts.add(_faction(s, q))
    for f in sorted((f for f in beasts if f), key=SY._numkey):
        rel = _refs(s, f, "relations")
        rep("beast_factions")
        if not rel:
            rep("beast_no_relations")
        if f in prey and (any(r.v0 <= -30 for r in rel) or _rec(s, f).values.get("default relation", 0) <= -30):
            rep("prey_hostile")


def _taxes(L, R, rep):
    s = L.s
    src, drop = R["squad"], set(R["drop_packages"])
    need = [src, R["leader"], R["state"]] + R["ai"] + R["dialog"]
    placed, _ = _positions(L)
    towns = [t.sid for n in R["towns"] for t in sorted(L.ctx.all("TOWN"), key=SY._key)
             if t.name == n and t.sid in placed and _faction(s, t.sid) == _faction(s, src)]
    if any(_rec(s, x) is None for x in need) or drop & set(R["dialog"]) or not towns:
        rep("template_missing")
        return
    base = int(R["sid_base"])
    qsid, bsid = (f"{base + n}-{s.mb.filename}" for n in (0, 1))
    if any(x in L.M or x in s.mb.items for x in (qsid, bsid)):
        raise RuntimeError(f"roads: sid {qsid} or {bsid} is taken")
    boss = s.new("CHARACTER", _rec(s, R["leader"]).name, template=R["leader"], sid=bsid,
                 values={"money item prob": F32(100.0), "money item min": int(R["money_min"]), "money item max": int(R["money_max"])})
    for cat in ("dialogue package", "dialogue package player"):
        if cat in boss.refs:
            boss.refs[cat] = [r for r in boss.refs[cat] if r.target not in drop]
    q = s.new("SQUAD_TEMPLATE", R["name"], template=src, sid=qsid)
    q.refs["leader"] = [Ref(bsid, 1, 1, 0)]
    q.refs["AI packages"] = [Ref(p, 0, 0, 0) for p in R["ai"]]
    q.refs["dialog leader"] = [Ref(p, 0, 0, 0) for p in R["dialog"]]
    q.refs["dialog squad"] = [Ref(p, 0, 0, 0) for p in R["dialog"]]
    q.refs["world state"] = [Ref(R["state"], 1, 0, 0)]
    rep("squads")
    for t in towns:
        s.add_refs(t, "roaming squads", [Ref(qsid, 1, 0, 0)])
        rep("towns")


def apply(L, R):
    L.roads_plan = {"masters": [], "holds": [], "herds": []}
    for part, fn in zip(PARTS, (_masters, _holds, _herds, _taxes)):
        P = R.get(part) or {}
        if not P.get("enabled"):
            continue
        fn(L, P, lambda key, n=1, part=part: L.rep("roads", f"{part}_{key}", n))
        L.s.report[f"liv_roads_{part}_on"] = 1
