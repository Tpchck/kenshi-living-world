"""Street checks in towns (docs/decisions/0013 stage 7 part 2, playtest word 28.11): rare random searches by law patrols, the
innocent are searched too, a face check can recognise a wanted person, and NPCs check NPCs.

Row `street` of rules/living.json (run by living.py after `law`). Our own DIALOGUEs on EV_I_SEE_NEUTRAL_SQUAD of the four patrol
packages the `law` row already uses (Holy Nation Paladin, Empire City Guard, police, Shek Hundred Guardian: law factions, not hired
or player squads). Per package two dialogues:
- player target: conditions speaker in a non-player town, speaker is leader, target in talking range, not enemy, not ally, not
  knocked out or imprisoned, speaker not in combat. Lines: the face check tiers (by DC_BOUNTY_AMOUNT_ACTUAL, the looker's own
  faction: below 4000 rarely, 4000-25000 sometimes, above 25000 usually; "I know that face" -> arrest, crime alarm) with a higher
  score, and the top lines of the vanilla gate search of that culture (the same law as the `law` row: contraband is whatever the
  engine reads from ITEMS_CULTURE "illegal goods", item by item). The search lines carry no illegal-item condition: a clean
  traveller is searched and passes, the vanilla tree decides inside.
- NPC target: the same conditions with the target not the player, monologue: the face check tiers and one flavour line. The vanilla
  search tree is not given to NPC targets (its replies are the player's choices; whether the engine answers them for an NPC is [?]).
A faction rank at or above `rank_pass` (per package, W14) swaps the player dialogue for a face-check-only twin: the search is skipped.
Frequency: a low chance temporary of the dialogue and a repetition limit of one week; one at a time.
Records have fixed sids (`sid_base` + offset) in the stream's own mod, so the sequential sids do not move."""
from kmod import DELETED_REF, F32, Ref

T_ME, T_TARGET = 0, 1                  # TalkerEnum
CE_EQUALS, CE_LESS_THAN, CE_MORE_THAN = 0, 1, 2
DC_IS_IMPRISONED, DC_TARGET_IN_TALKING_RANGE, DC_IS_LEADER = 14, 16, 19    # DialogConditionEnum
DC_IS_ALLY, DC_IS_ENEMY, DC_IN_A_NON_PLAYER_TOWN, DC_IS_PLAYER = 24, 25, 31, 36
DC_IS_KO, DC_BOUNTY_AMOUNT_ACTUAL, DC_IN_COMBAT = 41, 47, 56
DC_BOUNTY_AMOUNT_PERCEIVED, DC_FACTION_RANK = 40, 10
DA_ARREST_TARGET, DA_CRIME_ALARM = 29, 33                                  # DialogActionEnum
EV_SEE_NEUTRAL = 3
OFF_COND, OFF_EFFECT, OFF_LINE, OFF_DIALOGUE, SID_SPAN = 1, 100, 200, 300, 1000
LIMIT = {"cond": OFF_EFFECT, "effect": OFF_LINE, "line": OFF_DIALOGUE, "dialogue": SID_SPAN}
START = {"cond": OFF_COND, "effect": OFF_EFFECT, "line": OFF_LINE, "dialogue": OFF_DIALOGUE}


def _live(it, cat):
    return [r for r in it.refs.get(cat, []) if (r.v0, r.v1, r.v2) != DELETED_REF]


def apply(ctx, s, R, searches):
    """Makes the dialogues and hangs them on the patrol packages; `searches` = rules/living.json law.searches."""
    M = ctx.M
    base = int(R["sid_base"])
    counts = {k: 0 for k in START}
    acts = {}

    def new(kind, tname, name, **kw):
        offset = START[kind] + counts[kind]
        if offset >= LIMIT[kind]:
            raise RuntimeError(f"street: too many {kind} records")
        counts[kind] += 1
        sid = f"{base + offset}-{s.mb.filename}"
        if sid in M or sid in s.mb.items:
            raise RuntimeError(f"street: sid {sid} is taken")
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

    def line(name, speaker, texts, chance=100, score=0, **refs):
        v = {"chance permanent": F32(100.0), "chance temporary": F32(float(chance)), "repetition limit": 0, "score bonus": score,
             "speaker": speaker, "target is type": 0}
        v.update({f"text{i}": t for i, t in enumerate(texts)})
        return new("line", "DIALOGUE_LINE", name, values=v, refs={k: x for k, x in refs.items() if x})

    # R5: the bounty the looker perceives (engine getPercievedBounty) alone sets the tiers, so what vanilla disguise and a covered
    # face hide from the looker is hidden from this check too; the true bounty (47) is read only when `perceived_gate` is off.
    seen = DC_BOUNTY_AMOUNT_PERCEIVED if R.get("perceived_gate", True) else DC_BOUNTY_AMOUNT_ACTUAL
    tiers = []
    for i, t in enumerate(R["tiers"]):
        band = [cond(seen, CE_MORE_THAN, T_TARGET, int(t["min"]))]
        if t.get("max"):
            band.append(cond(seen, CE_LESS_THAN, T_TARGET, int(t["max"]) + 1))
        eff = [effect(DA_ARREST_TARGET)] + ([effect(DA_CRIME_ALARM)] if t.get("alarm") else [])
        ln = line(f"KMM face check {i}", T_ME, t["texts"], chance=t["chance"], score=int(R["face_score"]), conditions=band, effects=eff)
        tiers.append(Ref(ln.sid, 0, 0, 0))
    flavour = line("KMM street check flavour", T_ME, R["flavour_texts"])

    def dialogue(name, monologue, chance, conds, lines):
        return new("dialogue", "DIALOGUE", name, values={
            "for enemies": False, "locked": False, "monologue": monologue, "one at a time": True,
            "chance permanent": F32(100.0), "chance temporary": F32(float(chance)), "repetition limit": int(R["repetition_limit"]),
            "score bonus": int(R["score_bonus"]), "target is type": 0, "tag": "KMM_Street"},
            refs={"conditions": conds, "lines": lines})

    def common():
        return [cond(DC_IN_A_NON_PLAYER_TOWN, CE_EQUALS, T_ME, 1), cond(DC_IS_LEADER, CE_EQUALS, T_ME, 1),
                cond(DC_TARGET_IN_TALKING_RANGE, CE_EQUALS, T_TARGET, 1), cond(DC_IS_ENEMY, CE_EQUALS, T_TARGET, 0),
                cond(DC_IS_ALLY, CE_EQUALS, T_TARGET, 0), cond(DC_IS_KO, CE_EQUALS, T_TARGET, 0),
                cond(DC_IS_IMPRISONED, CE_EQUALS, T_TARGET, 0), cond(DC_IN_COMBAT, CE_EQUALS, T_ME, 0)]

    for sr in searches:
        src, pk = sr["dialogue"], sr["package"]
        if src not in M or pk not in M or M[src].type_name != "DIALOGUE" or M[pk].type_name != "DIALOGUE_PACKAGE":
            s.report["liv_street_missing"] += 1
            continue
        top = [Ref(r.target, r.v0, r.v1, r.v2) for r in _live(M[src], "lines")]
        if not top:
            s.report["liv_street_missing"] += 1
            continue
        nm = M[pk].name
        floor = (R.get("rank_pass") or {}).get(pk)   # W14: from this faction rank on a traveller is not searched, only known by the face
        me_conds = common() + [cond(DC_IS_PLAYER, CE_EQUALS, T_TARGET, 1)]
        found = [dialogue(f"KMM street check: {nm}", False, R["chance_player"],
                          me_conds + ([cond(DC_FACTION_RANK, CE_LESS_THAN, T_TARGET, int(floor))] if floor else []), list(tiers) + top)]
        if floor:
            found.append(dialogue(f"KMM street check (ranked): {nm}", False, R["chance_player"],
                                  me_conds + [cond(DC_FACTION_RANK, CE_MORE_THAN, T_TARGET, int(floor) - 1)], list(tiers)))
        npc = dialogue(f"KMM street check (NPC): {nm}", True, R["chance_npc"],
                       common() + [cond(DC_IS_PLAYER, CE_EQUALS, T_TARGET, 0)], list(tiers) + [Ref(flavour.sid, 0, 0, 0)])
        s.add_refs(pk, "dialogs", [Ref(d.sid, EV_SEE_NEUTRAL, 0, 0) for d in found + [npc]])
        s.report["liv_street_dialogues"] += len(found) + 1
        s.report["liv_street_ranked"] += 1 if floor else 0
    s.report["liv_street_records"] += sum(counts.values())
