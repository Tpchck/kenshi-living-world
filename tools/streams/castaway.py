"""The Castaway start's own world (rules/streams/fix.json castaway_world), behind a world flag only this start sets, so a
running campaign stays as it is.

Flag: a FACTION with no members and default relation 0 (marker) and a WORLD_EVENT_STATE "player ally: marker". The Castaway
NEW_GAME_STARTOFF sets the marker's relation to 100 (faction relations), no other start and no event touches it, so the state
is true only in a game begun as Castaway. Under it:
  - strongbox (T-014 step 3): the start's cats are split: survival_start.money stays money, the rest is the ITEM "Magistrate's
    Strongbox" in the old hand's pack, contraband in the listed cultures (ITEMS_CULTURE illegal goods);
  - recovery: a small United Cities party (the guards who walked away) with a territorial campaign at the player's characters.
26.11: the Dust Bandit nest in Border Zone, the Dust Bandit raid, its camp and the rival recruits in The Hub's bar are gone:
they were made for the 21.11 start in The Hub and stayed after the start moved to Flats Lagoon (22.11), out of place there.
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

    strongbox(ctx, s, R.get("strongbox") or {}, st, sid)
    recovery(ctx, s, R.get("recovery") or {}, gate, sid)
    reg.save()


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
    """The guards who walked away: a small United Cities party with a territorial campaign at the player's characters (the
    Castaway world state). Lowered stats, 3-4 men, range from the cities' towns, one party in effect."""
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
