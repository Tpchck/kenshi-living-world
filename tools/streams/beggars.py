"""Hunger on the roads: begging and demanding food (docs/ideas/hunger-world.md 3.3, playtest course 29.11: hunger is a necessity for
NPCs too, the land presses indirectly).

Row `beggars` of rules/living.json (run by living.py after `carriers`). Facts [data]: DC_STARVING (71) is read per talker (`who`: 0 the
speaker, 1 the target); the vanilla Starving Bandits' talk reads it only in "Starver begs for food" (target NOT starving, target the
player, in a player town); the rest of their talk assumes the faction is starving. The engine has no "give food" dialogue action: peace
is bought with DA_TAKE_MONEY (as the vanilla "civ beggar talk to") and a recruit joins by DA_JOIN_SQUAD_FAST.
Here, on EV_I_SEE_NEUTRAL_SQUAD of the packages the rules name:
- `beg`: a speaker who is itself starving (DC_STARVING who 0 = 1, Tempo drains NPCs) and a target who is not, neither in combat, not
  slaves, not imprisoned, not an enemy or ally. Player target: a plea with three player replies: pay cats (relations up), take a lone
  speaker along (JOIN_SQUAD_FAST), refuse (the speaker sulks or, when not outnumbered, takes it by force: ATTACK_CHASE_FOREVER). NPC
  target: a monologue plea; a desperate speaker may then attack (no reply tree: whether the engine answers for an NPC is [?]).
- `demand`: starving bandit mobs (package "starving bandits") face the player: pay cats and walk on, or refuse and be attacked.
Records have fixed sids (`sid_base` + offset) in the stream's own mod, so the sequential sids do not move."""
from kmod import F32, Ref

import payscript

T_ME, T_TARGET = 0, 1                  # TalkerEnum
CE_EQUALS, CE_LESS_THAN, CE_MORE_THAN = 0, 1, 2
DC_RELATIONS, DC_PLAYERMONEY, DC_IS_IMPRISONED, DC_TARGET_IN_TALKING_RANGE, DC_IS_LEADER = 1, 2, 14, 16, 19   # DialogConditionEnum
DC_IS_ALLY, DC_IS_ENEMY, DC_SQUAD_SIZE, DC_IS_PLAYER, DC_SQUAD_ONLY_ANIMALS = 24, 25, 35, 36, 38
DC_IS_OUTNUMBERED, DC_IS_KO, DC_SQUAD_IS_DOWN, DC_IN_COMBAT, DC_IS_SLAVE, DC_STARVING = 39, 41, 43, 56, 59, 71
DA_ATTACK_CHASE_FOREVER, DA_GO_HOME, DA_TAKE_MONEY, DA_AFFECT_RELATIONS = 6, 7, 8, 4                          # DialogActionEnum
DA_FOLLOW_WHILE_TALKING, DA_JOIN_SQUAD_FAST = 16, 18
EV_SEE_NEUTRAL = 3
OFF_COND, OFF_EFFECT, OFF_LINE, OFF_DIALOGUE, SID_SPAN = 1, 100, 200, 300, 1000
LIMIT = {"cond": OFF_EFFECT, "effect": OFF_LINE, "line": OFF_DIALOGUE, "dialogue": SID_SPAN}
START = {"cond": OFF_COND, "effect": OFF_EFFECT, "line": OFF_LINE, "dialogue": OFF_DIALOGUE}


def _vanilla_pay(M, pk, pay):
    """True when a dialogue of the package already has a DA_TAKE_MONEY effect of exactly `pay` cats (any depth of its lines)."""
    seen, todo = set(), [r.target for r in M[pk].refs.get("dialogs", [])]
    while todo:
        sid = todo.pop()
        it = M.get(sid)
        if it is None or sid in seen or it.type_name not in ("DIALOGUE", "DIALOGUE_LINE"):
            continue
        seen.add(sid)
        for x in it.refs.get("effects", []):
            e = M.get(x.target)
            if e is not None and e.values.get("action name") == DA_TAKE_MONEY and x.v0 == pay:
                return True
        todo += [x.target for c, v in it.refs.items() if c not in ("effects", "conditions") for x in v]
    return False


def apply(ctx, s, R):
    M = ctx.M
    base = int(R["sid_base"])
    T = R["texts"]
    counts = {k: 0 for k in START}
    acts = {}

    def new(kind, tname, name, **kw):
        offset = START[kind] + counts[kind]
        if offset >= LIMIT[kind]:
            raise RuntimeError(f"beggars: too many {kind} records")
        counts[kind] += 1
        sid = f"{base + offset}-{s.mb.filename}"
        if sid in M or sid in s.mb.items:
            raise RuntimeError(f"beggars: sid {sid} is taken")
        return s.new(tname, name, sid=sid, **kw)

    def cond(cname, cmp, who, value):
        key = (cname, cmp, who)
        if key not in acts:
            acts[key] = new("cond", "DIALOG_ACTION", "DIALOG_ACTION", values={"compare by": cmp, "condition name": cname, "tag": 0, "who": who})
        return Ref(acts[key].sid, value, 0, 0)

    def effect(action, value=0):
        key = ("e", action)
        if key not in acts:
            acts[key] = new("effect", "DIALOG_ACTION", "DIALOG_ACTION", values={"action name": action})
        return Ref(acts[key].sid, value, 0, 0)

    def script(faction, cats):   # the paying line credits the taker's faction (payscript.py; economy-map 3): a fixed sid of the effect range
        offset = START["effect"] + counts["effect"]
        if offset >= LIMIT["effect"]:
            raise RuntimeError("beggars: too many effect records")
        counts["effect"] += 1
        sid = f"{base + offset}-{s.mb.filename}"
        if sid in M or sid in s.mb.items:
            raise RuntimeError(f"beggars: sid {sid} is taken")
        return payscript.item(s, sid, "faction", faction, cats)

    def line(name, speaker, texts, chance=100, score=0, conds=(), effs=(), kids=(), scripts=()):
        v = {"chance permanent": F32(100.0), "chance temporary": F32(float(chance)), "repetition limit": 0, "score bonus": score,
             "speaker": speaker, "target is type": 0}
        v.update({f"text{i}": t for i, t in enumerate(texts)})
        refs = {}
        if conds:
            refs["conditions"] = list(conds)
        if effs:
            refs["effects"] = list(effs)
        if kids:
            refs["lines"] = [Ref(k.sid, 0, 0, 0) for k in kids]
        if scripts:
            refs["run lua script"] = [Ref(x, 0, 0, 0) for x in scripts]
        return new("line", "DIALOGUE_LINE", name, values=v, refs=refs)

    def dialogue(name, chance, conds, lines):
        return new("dialogue", "DIALOGUE", name, values={
            "for enemies": False, "locked": False, "monologue": True, "one at a time": True,
            "chance permanent": F32(100.0), "chance temporary": F32(float(chance)), "repetition limit": int(R["repetition_limit"]),
            "score bonus": int(R["score_bonus"]), "target is type": 0, "tag": "KMM_Beggar"},
            refs={"conditions": conds, "lines": [Ref(k.sid, 0, 0, 0) for k in lines]})

    def common(starving_speaker):
        c = [cond(DC_IS_LEADER, CE_EQUALS, T_ME, 1), cond(DC_TARGET_IN_TALKING_RANGE, CE_EQUALS, T_TARGET, 1),
             cond(DC_IN_COMBAT, CE_EQUALS, T_ME, 0), cond(DC_IN_COMBAT, CE_EQUALS, T_TARGET, 0),
             cond(DC_IS_SLAVE, CE_EQUALS, T_ME, 0), cond(DC_IS_IMPRISONED, CE_EQUALS, T_ME, 0),
             cond(DC_IS_IMPRISONED, CE_EQUALS, T_TARGET, 0), cond(DC_IS_KO, CE_EQUALS, T_TARGET, 0),
             cond(DC_SQUAD_IS_DOWN, CE_EQUALS, T_ME, 0), cond(DC_SQUAD_ONLY_ANIMALS, CE_EQUALS, T_TARGET, 0)]
        if starving_speaker:
            c += [cond(DC_STARVING, CE_EQUALS, T_ME, 1), cond(DC_STARVING, CE_EQUALS, T_TARGET, 0),
                  cond(DC_IS_ENEMY, CE_EQUALS, T_TARGET, 0), cond(DC_IS_ALLY, CE_EQUALS, T_TARGET, 0)]
        return c

    pay, demand_pay = int(R["beg_pay"]), int(R["demand_pay"])

    def calm():   # a hungry squad that is outnumbered does not start a fight
        return cond(DC_IS_OUTNUMBERED, CE_EQUALS, T_ME, 0)

    # --- beg, player target ---
    thanks = line("KMM beg thanks", T_ME, T["thanks"])
    gave = line("KMM beg: pay", T_TARGET, [T["pay"].format(n=pay)], conds=[cond(DC_PLAYERMONEY, CE_MORE_THAN, T_ME, pay - 1)],
                effs=[effect(DA_TAKE_MONEY, pay), effect(DA_AFFECT_RELATIONS, int(R["relations_paid"]))], kids=[thanks])
    joined = line("KMM beg joins", T_ME, T["joined"], effs=[effect(DA_JOIN_SQUAD_FAST)])
    take = line("KMM beg: take along", T_TARGET, T["take"], conds=[cond(DC_SQUAD_SIZE, CE_EQUALS, T_ME, 1)], kids=[joined])
    curse = line("KMM beg refused", T_ME, T["refused"], effs=[effect(DA_GO_HOME)])
    grab = line("KMM beg grab", T_ME, T["grab"], chance=R["refusal_fight_chance"], score=10, conds=[calm()],
                effs=[effect(DA_ATTACK_CHASE_FOREVER), effect(DA_AFFECT_RELATIONS, -int(R["relations_fought"]))])
    no = line("KMM beg: refuse", T_TARGET, T["refuse"], kids=[grab, curse])
    plea = line("KMM beg plea", T_ME, T["plea"], effs=[effect(DA_FOLLOW_WHILE_TALKING)], kids=[gave, take, no])
    # --- beg, NPC target ---
    npc_grab = line("KMM beg NPC grab", T_ME, T["grab"], chance=R["npc_fight_chance"], conds=[calm()],
                    effs=[effect(DA_ATTACK_CHASE_FOREVER), effect(DA_AFFECT_RELATIONS, -int(R["relations_fought"]))])
    npc_plea = line("KMM beg NPC plea", T_ME, T["npc_plea"], kids=[npc_grab])
    # --- demand (starving bandit mobs, player target) ---
    d_ack = line("KMM demand ack", T_ME, T["demand_ack"])
    # the demand grows with the purse (economy-map 2): the base sum for a small purse, then demand_share of each band in demand_bands
    dtiers = [(demand_pay, demand_pay)] + [(int(b), int(round(b * float(R["demand_share"])))) for b in sorted(R["demand_bands"])
                                           if int(round(b * float(R["demand_share"]))) > demand_pay]
    d_pays = []
    for i, (lo, cost) in enumerate(dtiers):
        cs = [cond(DC_PLAYERMONEY, CE_MORE_THAN, T_ME, lo - 1)]
        if i + 1 < len(dtiers):
            cs.append(cond(DC_PLAYERMONEY, CE_LESS_THAN, T_ME, dtiers[i + 1][0]))
        d_pays.append(line("KMM demand: pay", T_TARGET, [T["pay"].format(n=cost)], conds=cs,
                           effs=[effect(DA_TAKE_MONEY, cost), effect(DA_AFFECT_RELATIONS, int(R["relations_paid"]))], kids=[d_ack],
                           scripts=[script(R["demand_faction"], cost)] if R.get("demand_faction") else ()))
    d_war = line("KMM demand attack", T_ME, T["demand_attack"], effs=[effect(DA_ATTACK_CHASE_FOREVER)])
    d_no = line("KMM demand: refuse", T_TARGET, T["refuse"], kids=[d_war])
    d_ask = line("KMM demand ask", T_ME, T["demand"], kids=d_pays + [d_no])

    for pk in R["beg_packages"]:
        if pk not in M or M[pk].type_name != "DIALOGUE_PACKAGE":
            s.report["liv_beg_missing"] += 1
            continue
        if _vanilla_pay(M, pk, pay):   # the package already holds an equal pay line (vanilla civilian beggar): not doubled
            s.report["liv_beg_vanilla_pay"] += 1
            continue
        nm = M[pk].name
        mine = dialogue(f"KMM beg: {nm}", R["chance_player"], common(True) + [cond(DC_IS_PLAYER, CE_EQUALS, T_TARGET, 1)], [plea])
        npc = dialogue(f"KMM beg (NPC): {nm}", R["chance_npc"], common(True) + [cond(DC_IS_PLAYER, CE_EQUALS, T_TARGET, 0)], [npc_plea])
        s.add_refs(pk, "dialogs", [Ref(mine.sid, EV_SEE_NEUTRAL, 0, 0), Ref(npc.sid, EV_SEE_NEUTRAL, 0, 0)])
        s.report["liv_beg_dialogues"] += 2
    for pk in R["demand_packages"]:
        if pk not in M or M[pk].type_name != "DIALOGUE_PACKAGE":
            s.report["liv_beg_missing"] += 1
            continue
        c = common(False) + [cond(DC_IS_PLAYER, CE_EQUALS, T_TARGET, 1), cond(DC_SQUAD_SIZE, CE_MORE_THAN, T_ME, 1), calm(),
                             cond(DC_RELATIONS, CE_LESS_THAN, T_TARGET, 15)]
        dem = dialogue(f"KMM demand: {M[pk].name}", R["chance_demand"], c, [d_ask])
        s.add_refs(pk, "dialogs", [Ref(dem.sid, EV_SEE_NEUTRAL, 0, 0)])
        s.report["liv_beg_dialogues"] += 1
    s.report["liv_beg_records"] += sum(counts.values())
