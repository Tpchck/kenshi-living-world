"""Road search of contraband carriers by the patrols of the law powers (docs/ideas/criminal-paths.md item 6, playtest word 29.11).

Row `carriers` of rules/living.json (run by living.py after `street`). The player is already searched on roads by the `law` row
(vanilla gate search, bounty by the engine). Here the NPC carrier gets the same law: our own monologue on EV_I_SEE_NEUTRAL_SQUAD of
the four patrol packages the `law` row uses, outside towns, target not the player, target carries an item illegal for the
speaker's culture (DC_HAS_ILLEGAL_ITEM, engine reads ITEMS_CULTURE "illegal goods", item by item): the line assigns a bounty
(DA_ASSIGN_BOUNTY) and arrests. Runners of the swamp gangs and smuggler squads that cross UC, Shek and Holy land meet these patrols.
Records have fixed sids (`sid_base` + offset) in the stream's own mod, so the sequential sids do not move."""
from kmod import F32, Ref

T_ME, T_TARGET = 0, 1                  # TalkerEnum
CE_EQUALS = 0
DC_IS_IMPRISONED, DC_TARGET_IN_TALKING_RANGE, DC_IS_LEADER = 14, 16, 19    # DialogConditionEnum
DC_IS_ALLY, DC_IS_ENEMY, DC_IN_A_NON_PLAYER_TOWN, DC_IS_PLAYER = 24, 25, 31, 36
DC_IS_KO, DC_IN_COMBAT, DC_HAS_ILLEGAL_ITEM, DC_HAS_AI_CONTRACT = 41, 56, 69, 78
DA_ARREST_TARGET, DA_ASSIGN_BOUNTY = 29, 32                                # DialogActionEnum
EV_SEE_NEUTRAL = 3
OFF_COND, OFF_EFFECT, OFF_LINE, OFF_DIALOGUE, SID_SPAN = 1, 100, 200, 300, 1000
LIMIT = {"cond": OFF_EFFECT, "effect": OFF_LINE, "line": OFF_DIALOGUE, "dialogue": SID_SPAN}
START = {"cond": OFF_COND, "effect": OFF_EFFECT, "line": OFF_LINE, "dialogue": OFF_DIALOGUE}


def apply(ctx, s, R, searches):
    M = ctx.M
    base = int(R["sid_base"])
    counts = {k: 0 for k in START}
    acts = {}

    def new(kind, tname, name, **kw):
        offset = START[kind] + counts[kind]
        if offset >= LIMIT[kind]:
            raise RuntimeError(f"carriers: too many {kind} records")
        counts[kind] += 1
        sid = f"{base + offset}-{s.mb.filename}"
        if sid in M or sid in s.mb.items:
            raise RuntimeError(f"carriers: sid {sid} is taken")
        return s.new(tname, name, sid=sid, **kw)

    def cond(cname, who, value):
        key = (cname, who)
        if key not in acts:
            acts[key] = new("cond", "DIALOG_ACTION", "DIALOG_ACTION", values={"compare by": CE_EQUALS, "condition name": cname, "tag": 0, "who": who})
        return Ref(acts[key].sid, value, 0, 0)

    def effect(action, value=0):
        key = ("e", action, value)
        if key not in acts:
            acts[key] = new("effect", "DIALOG_ACTION", "DIALOG_ACTION", values={"action name": action})
        return Ref(acts[key].sid, value, 0, 0)

    ln = new("line", "DIALOGUE_LINE", "KMM carrier found", values={
        "chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0,
        "speaker": T_ME, "target is type": 0, **{f"text{i}": t for i, t in enumerate(R["texts"])}},
        refs={"effects": [effect(DA_ASSIGN_BOUNTY, int(R["bounty"])), effect(DA_ARREST_TARGET)]})
    conds = [cond(DC_IN_A_NON_PLAYER_TOWN, T_ME, 0), cond(DC_IS_LEADER, T_ME, 1), cond(DC_HAS_AI_CONTRACT, T_ME, 0),
             cond(DC_IN_COMBAT, T_ME, 0), cond(DC_TARGET_IN_TALKING_RANGE, T_TARGET, 1), cond(DC_IS_PLAYER, T_TARGET, 0),
             cond(DC_IS_ENEMY, T_TARGET, 0), cond(DC_IS_ALLY, T_TARGET, 0), cond(DC_IS_KO, T_TARGET, 0),
             cond(DC_IS_IMPRISONED, T_TARGET, 0), cond(DC_HAS_ILLEGAL_ITEM, T_TARGET, 1)]
    for sr in searches:
        pk = sr["package"]
        if pk not in M or M[pk].type_name != "DIALOGUE_PACKAGE":
            s.report["liv_carrier_missing"] += 1
            continue
        d = new("dialogue", "DIALOGUE", f"KMM carrier search (NPC): {M[pk].name}", values={
            "for enemies": False, "locked": False, "monologue": True, "one at a time": True,
            "chance permanent": F32(100.0), "chance temporary": F32(float(R["chance"])), "repetition limit": int(R["repetition_limit"]),
            "score bonus": int(R["score_bonus"]), "target is type": 0, "tag": "KMM_Carrier"},
            refs={"conditions": list(conds), "lines": [Ref(ln.sid, 0, 0, 0)]})
        s.add_refs(pk, "dialogs", [Ref(d.sid, EV_SEE_NEUTRAL, 0, 0)])
        s.report["liv_carrier_dialogues"] += 1
    s.report["liv_carrier_records"] += sum(counts.values())
