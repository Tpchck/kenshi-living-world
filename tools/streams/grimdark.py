"""GRIMDARK volume (docs/ideas/grimdark.md, final.md F5): the merged mods already carry victory taunts over the downed and looting
barks, but most of them sit at a low `chance temporary` (5-30 %) and half at `chance permanent` 50 (remembered forever: half of the
speakers never say the line). Here the listed events get a floor on both. Numbers only: no new text, no new record, no new package.
Runs inside the fix stream (fix.build) after lorefit; rules/streams/grimdark.json (switch `enabled`).

Selection: every DIALOGUE that a DIALOGUE_PACKAGE lists with an event of rules `events` (the ref's v0 = EventTriggerEnum). Records of
KMM layers (sid holding -KMM_) keep their own, deliberate values. A value is only raised, never lowered.
Counters (s.report): grimdark_dialogues (touched), grimdark_ct_raised, grimdark_cp_raised, grimdark_seen_<event> (listed per event).

Second pass (docs/ideas/grimdark.md "Unused cruel packages"): packages the mods carry that no squad or character holds, handed to the
owners the records name. Own switches in rules `packages` (`ai`, `dialogue`); no new record, deltas on existing SQUAD_TEMPLATE and
CHARACTER records only. Engine rule used: several AI packages per squad, the higher v0 wins and a signal package runs when its signal
fires (docs/engine/data-fcs.md 3.2; vanilla "Holy Prisoner Caravan" holds the Holy twin of the slaver one at v0 3 above deliver 2,
wander 1, bar 0); several `dialogue package` refs per character are common (356 characters hold two).
  ai: `add_above` = a slaver package added at max(v0)+1 to squads of a faction that hold the `when` package; `replace_only` = a package
  that inherits the patrol it replaces, swapped in only on squads whose other packages are retreat packages (a squad with an at-home
  or other main package keeps its own).
  dialogue: a DIALOGUE_PACKAGE added to the characters of the squads of the factions the package names (rules `factions`), unless the
  character already holds it, has no package at all, or holds a package of the `skip_pkg_rx`; `gap_events` = only characters whose
  own packages (with inheritsFrom) have none of these events. A package with a missing line text (not interjection) is skipped as broken.
Counters: grimdark_pkg_ai_<key> (squads touched), grimdark_pkg_ai_skip_<why>, grimdark_pkg_dlg_<key> (characters),
grimdark_pkg_dlg_skip_<why>, grimdark_pkg_broken (packages skipped as broken)."""
import json
import os
import re

import kmod

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def rules():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "grimdark.json"), encoding="utf-8"))


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def build(ctx, s, R=None):
    R = R if R is not None else rules()
    return _floors(ctx, s, R) + packages(ctx, s, R)


def _floors(ctx, s, R):
    if not R.get("enabled"):
        return 0
    floors = {int(k): v for k, v in R.get("events", {}).items() if not k.startswith("_")}
    want = {}   # dialogue sid -> event of the listed floor
    for it in ctx.M.values():
        if it.type_name != "DIALOGUE_PACKAGE":
            continue
        for r in _live(it.refs.get("dialogs", [])):
            if r.v0 in floors and r.target in ctx.M and ctx.M[r.target].type_name == "DIALOGUE":
                want.setdefault(r.target, set()).add(r.v0)
    done = 0
    for sid in sorted(want):
        if "-KMM_" in sid:
            continue
        d = ctx.M[sid]
        new = {}
        for ev in sorted(want[sid]):
            f = floors[ev]
            for key, fkey, ctr in (("chance temporary", "ct_min", "grimdark_ct_raised"),
                                   ("chance permanent", "cp_min", "grimdark_cp_raised")):
                cur = float(d.values.get(key, 100.0))
                if fkey in f and cur < f[fkey] and f[fkey] > float(new.get(key, cur)):
                    new[key] = kmod.F32(float(f[fkey])) if isinstance(d.values.get(key), kmod.F32) else float(f[fkey])
        for ev in want[sid]:
            s.report[f"grimdark_seen_{ev}"] += 1
        if new:
            s.change(sid, values=new)
            for key, ctr in (("chance temporary", "grimdark_ct_raised"), ("chance permanent", "grimdark_cp_raised")):
                if key in new:
                    s.report[ctr] += 1
            done += 1
    s.report["grimdark_dialogues"] += done
    return done


def _by_name(ctx, tname, name, origin=None):
    out = [i for i in ctx.M.values() if i.type_name == tname and i.name == name]
    if origin:
        out = [i for i in out if ctx.origin.get(i.sid) == origin] or out
    return out[0] if out else None


def _events(M, pk, seen=None):
    """EventTriggerEnum set of a dialogue package with its inheritsFrom chain."""
    seen = seen if seen is not None else set()
    if pk in seen or pk not in M:
        return set()
    seen.add(pk)
    ev = {r.v0 for r in _live(M[pk].refs.get("dialogs", []))}
    for r in _live(M[pk].refs.get("inheritsFrom", [])):
        ev |= _events(M, r.target, seen)
    return ev


def _broken(M, pk):
    """Reasons a dialogue package is not usable: a missing dialogue or line, a dialogue with no line, a spoken line with no text."""
    bad = []

    def acts(o):
        for cat in ("conditions", "effects"):
            for r in _live(o.refs.get(cat, [])):
                a = M.get(r.target)
                if a is None:
                    bad.append("missing %s of %s" % (cat, o.sid))
                elif not a.refs and not any(a.values.values()):
                    bad.append("empty %s record %s" % (cat, a.sid))

    def walk(d):
        acts(d)
        for r in _live(d.refs.get("lines", [])):
            ln = M.get(r.target)
            if ln is None:
                bad.append("missing line")
                continue
            if not ln.values.get("interjection") and not any(str(ln.values.get("text%d" % i, "")).strip() for i in range(10)):
                bad.append("empty line " + ln.sid)
            walk(ln)
    seen_pk, todo = set(), [pk]
    while todo:   # the package and its inheritsFrom chain: every inherited package must resolve too
        q_ = todo.pop()
        if q_ in seen_pk:
            continue
        seen_pk.add(q_)
        if q_ not in M:
            bad.append("missing package " + q_)
            continue
        todo += [r.target for r in _live(M[q_].refs.get("inheritsFrom", []))]
    for r in _live(M[pk].refs.get("dialogs", [])):
        d = M.get(r.target)
        if d is None:
            bad.append("missing dialogue")
            continue
        if not d.refs.get("lines"):
            bad.append("dialogue without lines " + d.sid)
        walk(d)
    return bad


def _faction_sids(ctx, names):
    return {i.sid for i in ctx.M.values() if i.type_name == "FACTION" and i.name in names}


def _squads(ctx, fsids):
    for q in ctx.M.values():
        if q.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(q.sid) or q.sid in getattr(ctx, "ghost", ()):
            continue
        if any(r.target in fsids for r in _live(q.refs.get("faction", []))):
            yield q


def packages(ctx, s, R=None):
    R = R if R is not None else rules()
    P = R.get("packages") or {}
    M = ctx.M
    n = 0
    A = P.get("ai") or {}
    if A.get("enabled"):
        for key, spec in A.get("add_above", {}).items():
            pk, when = _by_name(ctx, "AI_PACKAGE", spec["package"], spec.get("origin")), _by_name(ctx, "AI_PACKAGE", spec["when"])
            if pk is None or when is None:
                s.report["grimdark_pkg_ai_skip_no_package"] += 1
                continue
            for q in _squads(ctx, _faction_sids(ctx, spec["factions"])):
                pks = _live(q.refs.get("AI packages", []))
                if not any(r.target == when.sid for r in pks):
                    continue
                if any(M[r.target].values.get("signal func") in spec["has_signals"] for r in pks if r.target in M):
                    s.report["grimdark_pkg_ai_skip_has_signal"] += 1   # already carries its own grab package (or its twin)
                    continue
                s.change(q.sid, set_refs={"AI packages": [kmod.Ref(pk.sid, max(r.v0 for r in pks) + 1, 0, 0)]})
                s.report[f"grimdark_pkg_ai_{key}"] += 1
                n += 1
        for key, spec in A.get("replace_only", {}).items():
            pk, old = _by_name(ctx, "AI_PACKAGE", spec["package"], spec.get("origin")), _by_name(ctx, "AI_PACKAGE", spec["replaces"])
            if pk is None or old is None or not any(r.target == old.sid for r in _live(pk.refs.get("inherits from", []))):
                s.report["grimdark_pkg_ai_skip_no_package"] += 1   # the swap is only a superset when the package inherits the patrol
                continue
            allowed = set(spec["other_signals"])
            for q in M.values():
                if q.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(q.sid) or q.sid in getattr(ctx, "ghost", ()):
                    continue
                pks = _live(q.refs.get("AI packages", []))
                at = [r for r in pks if r.target == old.sid]
                if not at:
                    continue
                others = [M[r.target] for r in pks if r.target != old.sid and r.target in M]
                if any(o.values.get("signal func", 0) not in allowed for o in others):
                    s.report["grimdark_pkg_ai_skip_has_main"] += 1
                    continue
                s.change(q.sid, set_refs={"AI packages": [kmod.Ref(pk.sid, at[0].v0, 0, 0)]}, del_refs={"AI packages": [old.sid]})
                s.report[f"grimdark_pkg_ai_{key}"] += 1
                n += 1
    D = P.get("dialogue") or {}
    if D.get("enabled"):
        skip = re.compile(D["skip_pkg_rx"], re.I) if D.get("skip_pkg_rx") else None
        for key, spec in D.get("add", {}).items():
            pk = _by_name(ctx, "DIALOGUE_PACKAGE", spec["package"], spec.get("origin"))
            if pk is None:
                s.report["grimdark_pkg_dlg_skip_no_package"] += 1
                continue
            bad = _broken(M, pk.sid)
            if bad:
                s.report["grimdark_pkg_broken"] += 1
                continue
            gap = set(spec.get("gap_events", []))
            done = set()
            for q in _squads(ctx, _faction_sids(ctx, spec["factions"])):
                for cat in ("leader", "squad", "squad2"):
                    for r in _live(q.refs.get(cat, [])):
                        ch = M.get(r.target)
                        if ch is None or ch.type_name != "CHARACTER" or ch.sid in done or not ctx.in_game(ch.sid):
                            continue
                        done.add(ch.sid)
                        own = _live(ch.refs.get("dialogue package", []))
                        if any(x.target == pk.sid for x in own):
                            continue
                        if not own:
                            s.report["grimdark_pkg_dlg_skip_no_package"] += 1
                            continue
                        names = [M[x.target].name or "" for x in own if x.target in M]
                        if skip and any(skip.search(x) for x in names):
                            s.report["grimdark_pkg_dlg_skip_role"] += 1
                            continue
                        if gap and any(gap & _events(M, x.target) for x in own):
                            s.report["grimdark_pkg_dlg_skip_covered"] += 1
                            continue
                        s.change(ch.sid, set_refs={"dialogue package": [kmod.Ref(pk.sid, 0, 0, 0)]})
                        s.report[f"grimdark_pkg_dlg_{key}"] += 1
                        n += 1
    return n
