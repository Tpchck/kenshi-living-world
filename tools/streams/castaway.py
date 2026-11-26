"""The Castaway start's own world (playtest 21.11, rules/streams/fix.json castaway_world): The Hub under Dust Bandit pressure
and a first rival in its bar, all behind a world flag only this start sets, so a running campaign stays as it is.

Flag: a FACTION with no members and default relation 0 (marker) and a WORLD_EVENT_STATE "player ally: marker". The Castaway
NEW_GAME_STARTOFF sets the marker's relation to 100 (faction relations), no other start and no event touches it, so the state
is true only in a game begun as Castaway. Everything below carries it in its "world state" (AND condition):
  - nest: a copy of the vanilla Dust Bandit Camp in the nests of the biome with The Hub (Border Zone), weight nest.weight;
    no override town and no takeover: The Hub, its faction and its leaders are not touched;
  - raid: a Dust Bandits FACTION_CAMPAIGN with target characters (fcs.def: a campaign targets player bases or characters, an
    NPC town cannot be its target) and territorial triggers in range of the faction's towns, listed in FACTION campaigns
    (a territorial campaign triggers only from there): the bandits come for the castaway at The Hub and fight its guards;
  - rival: a copy of the living bar recruits of a Hub gang (living.json survivors: bounty 0, gear below power armour, no
    RELIC, Drifters with the vanilla mercenary package) with 2-3 members in The Hub's bar squads.
  - strongbox (T-014 step 3): the start's cats are split: survival_start.money stays money, the rest is the ITEM "Magistrate's
    Strongbox" in the old hand's pack, contraband in the United Cities cultures (ITEMS_CULTURE illegal goods);
  - recovery: a small United Cities party (the guards who walked away) with a territorial campaign at the player's characters
    under the same state: fewer and weaker than the raid, triggered only near the cities' towns, one party in effect.
A record keeps its sid (synergy registry, key "cast:")."""
import kmod
from kmod import Ref, F32


def _one(ctx, s, tname, name):
    hits = [it for it in list(ctx.M.values()) + [x for x in s.mb.items.values() if x.change == kmod.CHANGE_NEW]
            if it.type_name == tname and (it.name or "").strip() == name and (it.sid in s.mb.items or ctx.in_game(it.sid))]
    sids = sorted({it.sid for it in hits})
    if len(sids) > 1:   # our capped clones (T-013 step 1 town variants) carry the source name: the source record is meant
        own = [x for x in sids if not ctx.origin.get(x, "").startswith("KMM_")]
        if len(own) == 1:
            sids = own
    if len(sids) != 1:
        raise RuntimeError(f"castaway_world: {tname} '{name}': {len(sids)} records (need 1)")
    return sids[0]


def apply(ctx, s, R, start_sid, syn):
    if not R.get("enabled") or not start_sid:
        return
    reg = syn["reg"]
    sid = lambda k: reg.sid("cast:" + k)   # noqa: E731
    mk = s.new("FACTION", R["marker"]["name"], sid=sid("marker"),
               values={"default relation": 0, "not real": True, "offers bounties": False})
    wes = s.new("WORLD_EVENT_STATE", R["marker"]["state"], sid=sid("state"),
                values={"notes": "true only in a game begun with the Castaway start (its faction relations)", "player involvement": False},
                refs={"player ally": [Ref(mk.sid, 1, 0, 0)]})
    st = s.mb.items[start_sid]
    st.refs["faction relations"] = [Ref(mk.sid, 100, 0, 0)]
    gate = Ref(wes.sid, 1, 0, 0)

    N = R["nest"]
    tpl = ctx.M[N["template"]]
    nest = s.new("TOWN", tpl.name, template=tpl.sid, sid=sid("nest"))
    nest.refs["world state"] = [Ref(r.target, r.v0, r.v1, r.v2) for r in tpl.refs.get("world state", [])
                                if (r.v0, r.v1, r.v2) != kmod.DELETED_REF] + [gate]
    biome = _one(ctx, s, "BIOME_GROUP", N["biome"])
    s.add_refs(biome, "nests", [Ref(nest.sid, int(N["weight"]), 0, 0)])
    s.report["cast_nest"] += 1

    C = R["raid"]
    fac = C["faction"]
    refs = {"world state": [gate] + [Ref(_one(ctx, s, "WORLD_EVENT_STATE", n), int(v), 0, 0) for n, v in C.get("world_state", [])],
            "inherits from": [Ref(_one(ctx, s, "FACTION_CAMPAIGN", C["inherits"]), 0, 0, 0)],
            "squads to use": [Ref(_one(ctx, s, "SQUAD_TEMPLATE", n), int(w), 0, 0) for n, w in C["squads"]]}
    if C.get("announce"):   # T-015 D1: its own announcement with a line (the hunt one of this gang is empty: no hunt for Dust Bandits)
        import synergy
        ann = synergy._announce(s, reg, "cast:raid", C["announce"], "Dust Bandits", "KMM Castaway announce")
        refs["dialog announcement"] = [Ref(ann.sid, 0, 0, 0)]
    camp = s.new("FACTION_CAMPAIGN", C["name"], sid=sid("raid"), refs=refs, values={
        "display name": C["display"], "is hostile": True, "target characters": True, "territorial triggers": True,
        "chance per day": F32(C["chance_per_day"]), "range near": F32(C["range"][0]), "range far": F32(C["range"][1]),
        "repeat limit": F32(C["repeat_days"]), "num forces": int(C["num_forces"]), "ignores nogo zones": False,
        "ignores chance mults": False, "can talk before arrival": False, "target population min": 0, "target tech level >=": 0,
        "travel speed loaded": 4, "travel speed unloaded": 1, "key": 0})
    s.add_refs(fac, "campaigns", [Ref(camp.sid, 0, 0, 0)])
    s.report["cast_raid"] += 1
    camp_town(ctx, s, R.get("camp") or {}, gate, sid, fac)

    V = R["rival"]
    src = s.mb.items.get(_one(ctx, s, "SQUAD_TEMPLATE", V["from"]))
    mem = [r for r in (src.refs.get("squad", []) if src is not None else [])]
    if src is None or not mem:
        raise RuntimeError(f"castaway_world: rival source '{V['from']}' has no members (living bars variant off?)")
    q = s.new("SQUAD_TEMPLATE", V["name"], sid=sid("rival"), values=dict(src.values),
              refs={k: [Ref(r.target, r.v0, r.v1, r.v2) for r in v] for k, v in src.refs.items() if k not in ("world state", "squad")})
    q.refs["world state"] = [gate]
    q.refs["squad"] = [Ref(mem[0].target, int(V["members"][0]), int(V["members"][1]), 0)]
    town = V["town"]
    s.add_refs(town, "bar squads", [Ref(q.sid, 1, int(V["bar_chance"]), 0)])
    s.report["cast_rival"] += 1

    strongbox(ctx, s, R.get("strongbox") or {}, st, sid)
    recovery(ctx, s, R.get("recovery") or {}, gate, sid)
    reg.save()


def camp_town(ctx, s, T, gate, sid, fac):
    """T-015 D1: the raid's source. A territorial campaign starts only within range of a town of its faction, and the only placed
    Dust Bandit town stood 73 km from the start. A Dust Bandit camp (a copy of the vanilla camp: debris, cold fire, loot, roaming
    raiders) is placed by one instance in the KMM_Fix level file 8-20 km from the start shore (the way the barge wreck is placed).
    The base record is the bare wreckage; its "override town" variant carries the Castaway world state, the faction and the
    squads, so only a Castaway game has a bandit town there."""
    if not T:
        return
    import castaway_wreck as W
    tpl = ctx.M[T["template"]]
    vals = {"distant mesh": False, "is public": False, "is secret": False, "residents override": False, "spawn in town centre": False,
            "no-foliage range": F32(T["no_foliage_range"]), "size radius": F32(T["size_radius"]), "num centrepoints": int(T["centrepoints"]),
            "gear artifacts max value": 0, "gear artifacts min value": 0, "item artifacts max value": 0, "item artifacts min value": 0,
            "type": int(T["type"]), "unexplored name": T["unexplored_name"]}
    keep = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in tpl.refs.get(k, []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]
            for k in ("debris", "debris building")}
    base = s.new("TOWN", T["name"], template=tpl.sid, sid=sid("camp"), values=vals)
    base.refs = {k: list(v) for k, v in keep.items()}
    var = s.new("TOWN", T["variant_name"], template=tpl.sid, sid=sid("camp:var"), values=vals)
    var.refs = {k: list(v) for k, v in keep.items()}
    for k in ("loot spawn", "roaming squads", "faction"):
        var.refs[k] = [Ref(r.target, r.v0, r.v1, r.v2) for r in tpl.refs.get(k, [])]
    var.refs["world state"] = [gate]
    base.refs["override town"] = [Ref(var.sid, 0, 0, 0)]
    W._place(T, base.sid)
    s.report["cast_camp"] += 1


def strongbox(ctx, s, B, st, sid):
    """The rest of the 50 000 cats is an ITEM in the old hand's pack and contraband of the United Cities (fcs.def ITEMS_CULTURE
    "illegal goods"; the money of the start is lowered by survival_start.money, the item carries the difference as its value)."""
    if not B:
        return
    box = s.new("ITEM", B["name"], template=B["template"], sid=sid("strongbox"),
                values={"value": int(B["value"]), "weight kg": F32(B["weight_kg"]), "stackable": 1, "trade item": True,
                        "description": B["description"]})
    squad = s.mb.items[st.refs["squad"][0].target]
    hands = [s.mb.items[r.target] for r in squad.refs.get("leader", []) if r.target in s.mb.items]
    hands = [c for c in hands if c.name == B["carrier"]]
    if len(hands) != 1:
        raise RuntimeError(f"castaway_world strongbox: carrier '{B['carrier']}' is not the squad leader of the start")
    hands[0].refs["inventory"] = list(hands[0].refs.get("inventory", [])) + [Ref(box.sid, 1, 0, 0)]
    for cul in B["cultures"]:   # faction culture (guards of the cities) and the town culture of the cities' towns
        s.add_refs(cul, "illegal goods", [Ref(box.sid, 0, 0, 0)])
    s.report["cast_strongbox"] += 1


def recovery(ctx, s, C, gate, sid):
    """The guards who walked away: a small United Cities party with a territorial campaign at the player's characters (same
    Castaway world state as the Dust Bandit raid). Lowered stats, 3-4 men, range from the cities' towns, one party in effect."""
    if not C:
        return
    fac = C["faction"]
    guards = {}
    for key in ("guard", "sergeant"):
        G = C[key]
        # T-015 D1: the template's STATS record (KMM_Wardrobe points the Samurai Police at "KMM patrol 50 ...") wins over the
        # "combat stats" fields (fcs.def: they apply only "if no stats data assigned"), so the guards get their own STATS
        tn, nm, ssid = C["stats_template"]
        st_t = ctx.M[ssid] if ssid and ssid in ctx.M else ctx.find(tn, nm)
        fields = set(C["combat_fields"])
        stats = s.new("STATS", G["name"] + " stats", sid=sid(key + ":stats"),
                      values={k: F32(G["combat"] if k in fields else C["stat_value"]) for k, v in st_t.values.items() if isinstance(v, float)})
        guards[key] = s.new("CHARACTER", G["name"], template=C["template"], sid=sid(key), values={
            "combat stats": int(G["combat"]), "ranged stats": int(G["ranged"]), "unarmed stats": int(G["unarmed"]),
            "armour grade": int(G["armour_grade"]), "bounty amount": 0, "bounty amount fuzz": 0, "bounty chance": 0})
        guards[key].refs["stats"] = [Ref(stats.sid, 0, 0, 0)]
    src = ctx.M[C["squad_from"]]
    uc = [Ref(fac, 0, 100, 0)]
    q = s.new("SQUAD_TEMPLATE", C["squad_name"], sid=sid("recovery_squad"),
              values=dict(src.values, **{"building designation": 0}),
              refs={"faction": uc, "leader": [Ref(guards["sergeant"].sid, 1, 0, 0)],
                    "squad": [Ref(guards["guard"].sid, int(C["members"][0]), int(C["members"][1]), 0)]})
    camp = s.new("FACTION_CAMPAIGN", C["name"], sid=sid("recovery"), refs={
        "world state": [gate, Ref(C["ally_state"], 0, 0, 0)],
        "inherits from": [Ref(C["inherits"], 0, 0, 0)],
        "squads to use": [Ref(q.sid, 100, 0, 0)]}, values={
        "display name": C["display"], "is hostile": True, "target characters": True, "territorial triggers": True,
        "chance per day": F32(C["chance_per_day"]), "range near": F32(C["range"][0]), "range far": F32(C["range"][1]),
        "repeat limit": F32(C["repeat_days"]), "num forces": int(C["num_forces"]), "ignores nogo zones": False,
        "ignores chance mults": False, "can talk before arrival": False, "target population min": 0, "target tech level >=": 0,
        "travel speed loaded": 4, "travel speed unloaded": 1, "key": 0})
    s.add_refs(fac, "campaigns", [Ref(camp.sid, 0, 0, 0)])
    s.report["cast_recovery"] += 1
