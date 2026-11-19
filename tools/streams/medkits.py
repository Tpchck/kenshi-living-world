"""Playtest 19.11: patrols and guards of the big factions cannot heal after the first fight (few kits, low first aid).
Part of the WARDROBE stream (rules/streams/wardrobe.json "medkits"), data only:
- who: CHARACTER templates in squads (leader/squad/squad2) of the listed factions; the faction is the squad's, else the
  character's own. A squad is a patrol when its name matches patrol_rx or a town of these factions lists it as residents
  or roaming squads.
- what (CHARACTER «inventory»: ITEM, quantity, chance %, 0): patrol member Basic x1 at 100 %; patrol leader Standard x2-3;
  elite (combat stats >= elite) Advanced x1, top (>= top) Advanced x1-2; other fighters Basic x1 at ~70 %, their
  leaders and elite Standard x1-2, top Advanced. Hives get the Beeswax kit of their hive in place of Basic/Standard.
  A template that already carries a kit of the same or a better grade gets nothing (no duplicate, no downgrade).
- first aid: the STATS record of a patrol character gets medic raised to medic_min (leaders and elite medic_min_lead);
  only upward, and only in a STATS record no character outside these factions uses. Templates without a STATS record
  keep the engine's own derivation (no per-character skill field).
Deterministic: sorted, rng seeded by the stream seed and the character sid. Saved NPCs keep their inventory.
"""
import collections
import random
import re
import zlib

from kmod import F32, Ref


def apply(ctx, s, rules):
    R = rules.get("medkits") or {}
    if not R.get("enabled"):
        return
    M = ctx.M
    frx = re.compile(R["faction_rx"], re.I)
    prx = re.compile(R["patrol_rx"], re.I)
    facs = {f.sid: f.name for f in ctx.all("FACTION") if frx.search(f.name or "")}
    kit = {k: v for k, v in R["kits"].items() if v in M and ctx.in_game(v)}
    grade = {M[v].sid: g for k, v in kit.items() for g in [R["grade"][k]]}
    for v in R.get("other_kits", {}):
        if v in M:
            grade.setdefault(v, R["other_kits"][v])
    hive = {name: k for name, k in R["hive_kit"].items() if k in kit}

    town_sq = set()
    for t in sorted(ctx.all("TOWN"), key=lambda i: i.sid):
        fr = t.refs.get("faction", [])
        if fr and fr[0].target in facs:
            for c in ("residents", "roaming squads"):
                town_sq.update(r.target for r in t.refs.get(c, []))
    role = {}   # sid -> {"fac": name, "patrol": bool, "lead": bool}
    for q in sorted(ctx.all("SQUAD_TEMPLATE"), key=lambda i: i.sid):
        fr = q.refs.get("faction", [])
        qf = fr[0].target if fr else None
        patrol = bool(prx.search(q.name or "")) or q.sid in town_sq
        for c in ("leader", "squad", "squad2"):
            for r in q.refs.get(c, []):
                ch = M.get(r.target)
                if ch is None or ch.type_name != "CHARACTER" or not ctx.in_game(ch.sid):
                    continue
                cf = ch.refs.get("faction", [])
                fid = qf if qf in facs else (cf[0].target if cf and cf[0].target in facs else None)
                if fid is None:
                    continue
                x = role.setdefault(ch.sid, {"fac": facs[fid], "patrol": False, "lead": False})
                x["patrol"] |= patrol
                x["lead"] |= c == "leader"

    def inv(sid):
        out = [r.target for r in M[sid].refs.get("inventory", [])]
        own = s.mb.items.get(sid)
        if own is not None:
            gone = {r.target for r in own.refs.get("inventory", []) if r.v0 == 2147483647}
            out = [t for t in out if t not in gone] + [r.target for r in own.refs.get("inventory", []) if r.target not in gone]
        return out

    def stat(ch):
        v = int(ch.values.get("combat stats", 0) or 0)
        for r in ch.refs.get("stats", []):
            st = M.get(r.target)
            if st is not None:
                v = max(v, int(st.values.get("attack", 0) or 0))
        return v

    before = collections.Counter()
    after = collections.Counter()
    total = collections.Counter()
    medic = {}
    for sid in sorted(role):
        x, ch = role[sid], M[sid]
        fac = x["fac"]
        total[fac] += 1
        have = max([grade.get(t, 0) for t in inv(sid)] or [0])
        before[fac] += have > 0
        cs = stat(ch)
        rng = random.Random(rules["seed"] + zlib.crc32(("medkit:" + sid).encode()))
        top, elite = cs >= R["top"], cs >= R["elite"]
        if top:
            key, qty, chance = "advanced", rng.randint(1, 2), 100
        elif elite and x["patrol"]:
            key, qty, chance = "advanced", 1, 100
        elif x["lead"] and x["patrol"]:
            key, qty, chance = "standard", rng.randint(2, 3), 100
        elif x["lead"] or elite:
            key, qty, chance = "standard", rng.randint(1, 2), 100
        elif x["patrol"]:
            key, qty, chance = "basic", 1, 100
        else:
            key, qty, chance = "basic", 1, R["rank_chance"]
        if key in ("basic", "standard") and fac in hive:
            key = hive[fac]
        if key not in kit:
            continue
        if have >= grade[kit[key]]:
            after[fac] += 1
            s.report["medkit_kept"] += 1
        else:
            s.change(sid, set_refs={"inventory": [Ref(kit[key], qty, chance, 0)]})
            s.report["medkit_given:" + key] += 1
            s.report["medkit_fac:" + fac] += 1
            after[fac] += 1
        if x["patrol"]:
            want = R["medic_min_lead"] if (x["lead"] or elite or top) else R["medic_min"]
            sts = ch.refs.get("stats", [])
            if sts:
                for r in sts:
                    if r.target in M and ctx.in_game(r.target):
                        medic[r.target] = max(medic.get(r.target, 0.0), float(want))
            else:
                s.report["medic_no_stats_record"] += 1
    users = collections.defaultdict(set)   # a STATS record shared with characters outside these factions (bandits too) stays as is
    for c in ctx.all("CHARACTER"):
        for r in c.refs.get("stats", []):
            users[r.target].add(c.sid)
    for st in sorted(medic):
        if not users[st] <= set(role):
            s.report["medic_shared_stats_skipped"] += 1
            continue
        if s.raise_values(st, {"medic": F32(medic[st])}):
            s.report["medic_raised_stats"] += 1
    s.report["medkit_templates"] = sum(total.values())
    s.report["medkit_share_before"] = round(sum(before.values()) / max(1, sum(total.values())), 3)
    s.report["medkit_share_after"] = round(sum(after.values()) / max(1, sum(total.values())), 3)
