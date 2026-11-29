"""Fronts and aftermaths by data only (rules/living.json row `frontline`; run by living.py, ADR 0011).

Groups of biome "homeless spawns", all gated by vanilla or third-party world states, nothing in the runtime:
  antislaver  patrol copies in the biomes where a master's slave caravan walks, while Tinfist and that caravan's masters live.
  wars        patrol copies of both sides of a standing vanilla war in shared border biomes, while both leaders live.
  fall        after a leader falls: freed slaves where a master's caravans walked, a starving column in the Great Desert
              (Tinfist's own words after Longen; a famine itself is design).
  inquisitors more biome entries for the two roaming inquisitor templates under their own states (no new records).
Key `liberate` (its own switch): what the patrols do when they meet a carrier. One DIALOGUE on EV_I_SEE_NEUTRAL_SQUAD in the
personal package of the Anti-Slaver ninjas (all road patrols and the copies above speak from it; a squad "dialog leader"
would override that package, so none is set): the target "is carrying someone to enslave" (DialogConditionEnum 46, the
condition vanilla slave shops use) -> attack. The player and NPCs fall under the same dialogue. Slaver columns need nothing:
their factions are already hostile, and the patrol package already holds the goal that frees prisoners. The data offers no
condition for leading a slave on foot.

An entry with `n` makes one squad copy with the fixed sid `sid_base` + n and the entry's `states` as its only world states;
an entry without `n` adds the source squad itself. The weight a group adds to a biome stays under `cap` of the biome's spawn
weight (squads listed in `counts` count against it), and all groups together under `total_cap`."""
import collections

from kmod import F32, Ref

import synergy as SY

PEOPLE = ("housemates", "slaves", "prisoners")
SPAN = 1000
T_ME, T_TARGET = 0, 1                  # TalkerEnum
CE_EQUALS = 0
DC_IS_IMPRISONED, DC_TARGET_IN_TALKING_RANGE, DC_IS_LEADER = 14, 16, 19    # DialogConditionEnum
DC_IS_ALLY, DC_IS_ENEMY, DC_IN_A_NON_PLAYER_TOWN, DC_IS_KO = 24, 25, 31, 41
DC_CARRYING_SOMEONE_TO_ENSLAVE, DC_I_LOVE_THIS_GUY, DC_IN_COMBAT, DC_IS_SLAVE, DC_IN_A_PLAYER_TOWN = 46, 52, 56, 59, 75
DA_ATTACK_CHASE_FOREVER, EV_SEE_NEUTRAL = 6, 3
OFF_COND, OFF_EFFECT, OFF_LINE, OFF_DIALOGUE = 1, 100, 200, 300


def liberate(L, R):
    s, M = L.s, L.M
    base, pk, fid = int(R["sid_base"]), R["package"], L.faction(R["faction"])
    if not _ok(L, pk, "DIALOGUE_PACKAGE") or fid is None:
        L.rep("frontline", "liberate_missing")
        return
    made = []

    def new(offset, tname, name, **kw):
        sid = f"{base + offset}-{s.mb.filename}"
        if sid in M or sid in s.mb.items:
            raise RuntimeError(f"frontline: sid {sid} is taken")
        made.append(sid)
        return s.new(tname, name, sid=sid, **kw)

    conds = []
    for i, (cname, who, val) in enumerate((
            (DC_CARRYING_SOMEONE_TO_ENSLAVE, T_TARGET, 1), (DC_IS_LEADER, T_ME, 1), (DC_TARGET_IN_TALKING_RANGE, T_TARGET, 1),
            (DC_IN_A_NON_PLAYER_TOWN, T_ME, 0), (DC_IN_A_PLAYER_TOWN, T_ME, 0), (DC_IN_COMBAT, T_ME, 0),
            (DC_IS_ALLY, T_TARGET, 0), (DC_IS_ENEMY, T_TARGET, 0), (DC_I_LOVE_THIS_GUY, T_TARGET, 0),
            (DC_IS_KO, T_TARGET, 0), (DC_IS_IMPRISONED, T_TARGET, 0), (DC_IS_SLAVE, T_TARGET, 0))):
        a = new(OFF_COND + i, "DIALOG_ACTION", "DIALOG_ACTION",
                values={"compare by": CE_EQUALS, "condition name": cname, "tag": 0, "who": who})
        conds.append(Ref(a.sid, val, 0, 0))
    attack = new(OFF_EFFECT, "DIALOG_ACTION", "DIALOG_ACTION", values={"action name": DA_ATTACK_CHASE_FOREVER})
    v = {"chance permanent": F32(100.0), "chance temporary": F32(100.0), "repetition limit": 0, "score bonus": 0,
         "speaker": T_ME, "target is type": 0}
    v.update({f"text{i}": t for i, t in enumerate(R["texts"])})
    line = new(OFF_LINE, "DIALOGUE_LINE", "KMM liberators: captive carrier", values=v,
               refs={"effects": [Ref(attack.sid, 0, 0, 0)]})
    d = new(OFF_DIALOGUE, "DIALOGUE", "KMM liberators stop a captive carrier", values={
        "for enemies": False, "locked": False, "monologue": True, "one at a time": True, "chance permanent": F32(100.0),
        "chance temporary": F32(float(R["chance"])), "repetition limit": int(R["repetition_limit"]),
        "score bonus": int(R["score_bonus"]), "target is type": 0, "tag": "KMM_Liberate"},
        refs={"conditions": conds, "lines": [Ref(line.sid, 0, 0, 0)], "my faction": [Ref(fid, 0, 0, 0)]})
    s.add_refs(pk, "dialogs", [Ref(d.sid, EV_SEE_NEUTRAL, 0, 0)])
    L.rep("frontline", "liberate_dialogues")
    L.rep("frontline", "liberate_records", len(made))


def biomes(L):
    """Biome name -> (sid, total spawn weight); of records sharing a name the heaviest one."""
    out = {}
    for b in sorted(L.ctx.all("BIOME_GROUP"), key=SY._key):
        if not L.ctx.in_game(b.sid):
            continue
        total = sum(max(0, r.v0) for r in SY._live(b.refs.get("homeless spawns", [])))
        if total > out.get(b.name, ("", 0))[1]:
            out[b.name] = (b.sid, total)
    return out


def _ok(L, sid, tname):
    return sid in L.M and L.M[sid].type_name == tname and L.ctx.in_game(sid)


def apply(L, R):
    s, M = L.s, L.M
    if R.get("liberate", {}).get("enabled"):
        liberate(L, R["liberate"])
    where = biomes(L)
    base = int(R["sid_base"])
    used, every = set(), collections.Counter()
    for group, G in R["groups"].items():
        if not G.get("enabled"):
            continue
        added = collections.Counter()

        def rep(key, n=1):
            L.rep("frontline", f"{group}_{key}", n)

        for e in G["entries"]:
            src, states = e["squad"], e.get("states", [])
            if not _ok(L, src, "SQUAD_TEMPLATE") or any(not _ok(L, w, "WORLD_EVENT_STATE") for w, _ in states):
                rep("missing")
                continue
            plan = []
            for name, want in e["biomes"].items():
                if name not in where:
                    rep("biome_missing")
                    continue
                sid, total = where[name]
                spawns = SY._live(M[sid].refs.get("homeless spawns", []))
                if "n" not in e and any(r.target == src for r in spawns):
                    rep("kept")
                    continue
                held = sum(max(0, r.v0) for r in spawns if r.target in G.get("counts", []))
                room = min(int(total * float(G["cap"])) - held - added[sid], int(total * float(R["total_cap"])) - every[sid])
                weight = min(int(want), room)
                if weight < 1:
                    rep("skip_cap")
                    continue
                if weight < int(want):
                    rep("capped")
                plan.append((sid, weight))
            if not plan:
                continue
            target = src
            if "n" in e:
                n = int(e["n"])
                target = f"{base + n}-{s.mb.filename}"
                if n in used or not 0 <= n < SPAN:
                    raise RuntimeError(f"frontline: bad or repeated entry number {n}")
                if target in M or target in s.mb.items:
                    raise RuntimeError(f"frontline: sid {target} is taken")
                used.add(n)
                q = s.new("SQUAD_TEMPLATE", e["name"], template=src, sid=target)
                q.refs["world state"] = [Ref(w, int(v), 0, 0) for w, v in states]
                for cat in PEOPLE:
                    q.refs.pop(cat, None)
                rep("squads")
            for sid, weight in plan:
                s.add_refs(sid, "homeless spawns", [Ref(target, weight, 0, 0)])
                added[sid] += weight
                every[sid] += weight
                rep("biome_spawns")
