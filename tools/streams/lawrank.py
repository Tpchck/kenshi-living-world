"""Rows `mob` and `rank` of rules/living.json (docs/ideas/law-and-rank.md; playtest word 30.11, ADR 0016).

mob: United Cities poor-town residents (the "(malnourished)" squad copies of __world reactions Slavers.mod that are civilians, shop
and bar staff, storehouse and farm, and have no dialogue squad of their own) get one own dialogue package "witness of a theft":
the vanilla vigilante thief dialogue 16200 on event 43 (crime alarm and arrest of the thief caught stealing). No Holy Nation, no
Shek, no thieves, nobody who already has a package.

rank: a build mechanic, not a lore fact. The shared hand-in reply lines of the United Cities police and of the Holy Nation
inquisitors (every line that holds DA_PAY_BOUNTY and is reached from the listed roots) get DA_INCREASE_FACTION_RANK +1 from one
own effect record. The faction's `num ranks` cap is the engine's [?]: data has no cap field.
  lower (W14): the lines that hold DA_ASSIGN_BOUNTY in the vanilla gate search trees of the Holy Nation and the United Cities (a
  crime found and booked by that law) get the same action with a negative step from one own record: -1 [?, no vanilla line uses a
  negative step].
  pass (W14): the two gate search dialogues take the condition "target rank in the speaker's faction < min": a ranked traveller is
  waved through (the face check of `street` stays; a wanted man is still known).
bribe (L13, docs/ideas/law-crime.md idea 11): the vanilla intruder bribe dialogue "Bribe guard intruder shoo --DISCARD--" (no holder)
is copied to one own dialogue on event 9 (shoo from my building) of one own package, put on the guard squads of the poor United
Cities town copies and the swamp gate guards. Only a speaker who is not honourable (DC_PERSONALITY_TAG 1, read per character by the
engine) takes it; the Holy refusal reply of the tree needs an honourable speaker, so it can never be drawn. Paid: TAKE_MONEY 1000,
no bounty. A chance and a repeat limit bound it. Squads whose leader's PERSONALITY record lists HONORABLE in `always` are skipped.
Fixed sids (`sid_base` + offset) in the stream's own mod; no registry numbers taken."""
import re
from kmod import F32, Ref

EV_THEFT_WITNESS, EV_SHOO, DA_INCREASE_FACTION_RANK, DA_ASSIGN_BOUNTY = 43, 9, 35, 32
OFF_PACKAGE, OFF_ACTION = 0, 140
DC_PERSONALITY_TAG, DC_FACTION_RANK, DC_IS_PLAYER = 26, 10, 36
CE_EQUALS, CE_LESS_THAN = 0, 1
T_ME, T_TARGET = 0, 1
TAG_HONORABLE = 1


def _live(it, cat):
    return [r for r in it.refs.get(cat, []) if not _deleted(r)]


def _deleted(r):
    from kmod import DELETED_REF
    return (r.v0, r.v1, r.v2) == DELETED_REF


def mob(L, R):
    s, M, rep = L.s, L.M, L.rep
    src = R["dialogue"]
    if src not in M or M[src].type_name != "DIALOGUE":
        rep("mob", "missing")
        return
    sid = f"{int(R['sid_base']) + OFF_PACKAGE}-{s.mb.filename}"
    pkg = s.new("DIALOGUE_PACKAGE", R["name"], sid=sid, values={"tag": ""}, refs={"dialogs": [Ref(src, EV_THEFT_WITNESS, 0, 0)]})
    rx = re.compile(R["name_rx"])
    skip = {f.sid for f in L.ctx.all("FACTION") if f.name in R["skip_factions"]}
    for q in sorted(L.ctx.all("SQUAD_TEMPLATE"), key=lambda i: i.sid):
        if q.values.get("REMOVED") or not q.sid.endswith("-" + R["mod"]) or not (q.name or "").endswith(R["name_suffix"]):
            continue
        if not rx.search(q.name):
            rep("mob", "skip_name")
            continue
        if _live(q, "dialog squad") or any(r.target in skip for r in _live(q, "faction")):
            rep("mob", "skip_has_package")
            continue
        s.add_refs(q.sid, "dialog squad", [Ref(pkg.sid, 0, 0, 0)])
        if not _live(q, "dialog leader"):
            s.add_refs(q.sid, "dialog leader", [Ref(pkg.sid, 0, 0, 0)])
        rep("mob", "squads")


def rank(L, R):
    s, M, rep = L.s, L.M, L.rep
    pay = [k for k, i in M.items() if i.type_name == "DIALOG_ACTION" and i.values.get("action name") == 10 and L.ctx.in_game(k)]
    if not pay:
        rep("rank", "missing")
        return
    pay = set(pay)
    parent = {}
    for k, i in M.items():
        if i.type_name in ("DIALOGUE_LINE", "DIALOGUE", "DIALOGUE_PACKAGE"):
            for cat in ("lines", "dialogs"):
                for r in i.refs.get(cat, []):
                    parent.setdefault(r.target, []).append(k)
        elif i.type_name in ("CHARACTER", "SQUAD_TEMPLATE") and i.name in R["roots"]:
            for cat in ("dialogue", "dialogue package", "dialog leader", "dialog squad"):
                for r in i.refs.get(cat, []):
                    parent.setdefault(r.target, []).append(k)
    roots = set(R["roots"])
    sid = f"{int(R['sid_base']) + OFF_ACTION}-{s.mb.filename}"
    act = s.new("DIALOG_ACTION", "DIALOG_ACTION", sid=sid, values={"action name": DA_INCREASE_FACTION_RANK})
    for k, i in sorted(M.items()):
        if i.type_name != "DIALOGUE_LINE" or not L.ctx.in_game(k) or not any(r.target in pay for r in i.refs.get("effects", [])):
            continue
        seen, todo, hit = {k}, [k], False
        while todo and not hit:
            for p in parent.get(todo.pop(), ()):
                if M[p].type_name in ("CHARACTER", "SQUAD_TEMPLATE"):
                    hit = hit or M[p].name in roots
                elif p not in seen:
                    seen.add(p)
                    todo.append(p)
        if hit:
            s.add_refs(k, "effects", [Ref(act.sid, int(R["step"]), 0, 0)])
            rep("rank", "lines")

    if R.get("lower"):
        _lower(L, R["lower"])
    if R.get("pass"):
        _pass(L, R["pass"])


def _fixed(s, M, base, off, tname, name, **kw):
    sid = f"{base + off}-{s.mb.filename}"
    if sid in M or sid in s.mb.items:
        raise RuntimeError(f"lawrank: sid {sid} is taken")
    return s.new(tname, name, sid=sid, **kw)


def _lower(L, lw):
    """The rank falls where a gate search ends in a booked crime (DA_ASSIGN_BOUNTY on a line of the search tree)."""
    s, M, rep = L.s, L.M, L.rep
    act = _fixed(s, M, int(lw["sid_base"]), 0, "DIALOG_ACTION", "DIALOG_ACTION", values={"action name": DA_INCREASE_FACTION_RANK})
    bounty = {k for k, i in M.items() if i.type_name == "DIALOG_ACTION" and i.values.get("action name") == DA_ASSIGN_BOUNTY and L.ctx.in_game(k)}
    seen, todo = set(), [d for d in lw["dialogues"] if d in M and M[d].type_name == "DIALOGUE"]
    if len(todo) != len(lw["dialogues"]):
        rep("rank", "lower_missing")
    while todo:
        x = todo.pop()
        if x in seen:
            continue
        seen.add(x)
        i = M[x]
        if i.type_name == "DIALOGUE_LINE" and any(r.target in bounty for r in _live(i, "effects")):
            s.add_refs(x, "effects", [Ref(act.sid, int(lw["step"]), 0, 0)])
            rep("rank", "lowered")
        todo.extend(r.target for r in _live(i, "lines") if r.target in M)


def _pass(L, P):
    """A ranked traveller is not searched at the gate: DC_FACTION_RANK (target) < min on the gate search dialogue."""
    s, M, rep = L.s, L.M, L.rep
    cond = _fixed(s, M, int(P["sid_base"]), 0, "DIALOG_ACTION", "DIALOG_ACTION",
                  values={"compare by": CE_LESS_THAN, "condition name": DC_FACTION_RANK, "tag": -1, "who": T_TARGET})
    for r in P["rows"]:
        if r["dialogue"] not in M or M[r["dialogue"]].type_name != "DIALOGUE":
            rep("rank", "pass_missing")
            continue
        s.add_refs(r["dialogue"], "conditions", [Ref(cond.sid, int(r["min"]), 0, 0)])
        rep("rank", "pass")


def _always(M, leader):
    """Tag numbers a character's PERSONALITY records list under `always` (data only; nothing when it has none)."""
    out = set()
    for r in _live(leader, "personality"):
        p = M.get(r.target)
        if p is not None:
            out.update(v for k, v in p.values.items() if k.startswith("tags always") and v)
    return out


def bribe(L, R):
    s, M, rep = L.s, L.M, L.rep
    src = R["dialogue"]
    if src not in M or M[src].type_name != "DIALOGUE" or R["refusal"] not in M:
        rep("bribe", "missing")
        return
    base = int(R["sid_base"])
    honest = lambda off, v: _fixed(s, M, base, off, "DIALOG_ACTION", "DIALOG_ACTION", values={   # noqa: E731
        "compare by": CE_EQUALS, "condition name": DC_PERSONALITY_TAG, "tag": TAG_HONORABLE, "who": T_ME})
    c_not, c_is = honest(2, 0), honest(3, 1)
    c_player = _fixed(s, M, base, 4, "DIALOG_ACTION", "DIALOG_ACTION", values={"compare by": CE_EQUALS, "condition name": DC_IS_PLAYER, "tag": -1, "who": T_TARGET})
    dlg = _fixed(s, M, base, 1, "DIALOGUE", R["dialogue_name"], values={
        "for enemies": False, "locked": False, "monologue": True, "one at a time": True,
        "chance permanent": F32(100.0), "chance temporary": F32(float(R["chance"])), "repetition limit": int(R["repetition_limit"]),
        "score bonus": int(R["score_bonus"]), "target is type": 0, "tag": "KMM_Bribe"},
        refs={"lines": [Ref(r.target, r.v0, r.v1, r.v2) for r in _live(M[src], "lines")],
              "conditions": [Ref(c_not.sid, 0, 0, 0), Ref(c_player.sid, 1, 0, 0)]})
    # the Holy refusal reply of the tree (attack, alarm, bounty) needs an honourable speaker: never drawn by this dialogue
    s.add_refs(R["refusal"], "conditions", [Ref(c_is.sid, 1, 0, 0)])
    pkg = _fixed(s, M, base, 0, "DIALOGUE_PACKAGE", R["name"], values={"tag": ""}, refs={"dialogs": [Ref(dlg.sid, EV_SHOO, 0, 0)]})
    sids = set(R.get("sids", []))
    for q in sorted(L.ctx.all("SQUAD_TEMPLATE"), key=lambda i: i.sid):
        if q.values.get("REMOVED") or not L.ctx.in_game(q.sid):
            continue
        if not (q.sid in sids or (q.sid.endswith("-" + R["mod"]) and q.name in R["names"])):
            continue
        lead = M.get(next((r.target for r in _live(q, "leader")), None))
        if lead is not None and TAG_HONORABLE in _always(M, lead):
            rep("bribe", "skip_honourable")
            continue
        rep("bribe", "personality_read" if lead is not None and _live(lead, "personality") else "personality_unread")
        s.add_refs(q.sid, "dialog squad", [Ref(pkg.sid, 0, 0, 0)])
        rep("bribe", "squads")
