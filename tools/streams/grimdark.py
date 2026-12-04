"""GRIMDARK volume (docs/ideas/grimdark.md, final.md F5): the merged mods already carry victory taunts over the downed and looting
barks, but most of them sit at a low `chance temporary` (5-30 %) and half at `chance permanent` 50 (remembered forever: half of the
speakers never say the line). Here the listed events get a floor on both. Numbers only: no new text, no new record, no new package.
Runs inside the fix stream (fix.build) after lorefit; rules/streams/grimdark.json (switch `enabled`).

Selection: every DIALOGUE that a DIALOGUE_PACKAGE lists with an event of rules `events` (the ref's v0 = EventTriggerEnum). Records of
KMM layers (sid holding -KMM_) keep their own, deliberate values. A value is only raised, never lowered.
Counters (s.report): grimdark_dialogues (touched), grimdark_ct_raised, grimdark_cp_raised, grimdark_seen_<event> (listed per event)."""
import json
import os

import kmod

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def rules():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "grimdark.json"), encoding="utf-8"))


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def build(ctx, s, R=None):
    R = R if R is not None else rules()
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
