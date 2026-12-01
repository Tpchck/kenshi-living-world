"""Rows `mob` and `rank` of rules/living.json (docs/ideas/law-and-rank.md; playtest word 30.11, ADR 0016).

mob: United Cities poor-town residents (the "(malnourished)" squad copies of __world reactions Slavers.mod that are civilians, shop
and bar staff, storehouse and farm, and have no dialogue squad of their own) get one own dialogue package "witness of a theft":
the vanilla vigilante thief dialogue 16200 on event 43 (crime alarm and arrest of the thief caught stealing). No Holy Nation, no
Shek, no thieves, nobody who already has a package.

rank: a build mechanic, not a lore fact. The shared hand-in reply lines of the United Cities police and of the Holy Nation
inquisitors (every line that holds DA_PAY_BOUNTY and is reached from the listed roots) get DA_INCREASE_FACTION_RANK +1 from one
own effect record. Nothing lowers rank, nothing reads it. The faction's `num ranks` cap is the engine's [?]: data has no cap field.
Fixed sids (`sid_base` + offset) in the stream's own mod; no registry numbers taken."""
import re
from kmod import Ref

EV_THEFT_WITNESS, DA_INCREASE_FACTION_RANK = 43, 35
OFF_PACKAGE, OFF_ACTION = 0, 140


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
