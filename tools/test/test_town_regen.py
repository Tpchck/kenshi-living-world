"""Offline test of town.regen_residents (world cycle L1): merged data, no files written.
python -I -X utf8 tools/test/test_town_regen.py -> OK"""
import os as _o, sys as _s  # noqa: E401
ROOT = _o.path.normpath(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), "..", ".."))
_s.path[:0] = [ROOT + r"\tools", ROOT + r"\tools\build", ROOT + r"\tools\streams"]
import collections  # noqa: E402
import kmm_build  # noqa: E402
import town  # noqa: E402

ctx = kmm_build.Ctx()
s = kmm_build.Stream("town", "KMM_Town", ctx)
town.regen_residents(ctx, s, {"enabled": False}, set())
assert not s.report, "switch off must change nothing"
roaming = set(r.target for it in ctx.all("TOWN") + ctx.all("FACTION") for r in it.refs.get("roaming squads", []))
town.regen_residents(ctx, s, {"enabled": True, "skip_town_types": [0, 4, 9, 10]}, roaming)
R = s.report
print(dict(R))
assert R["regen_set_vanilla"] + R["regen_set_mod"] > 0
for sid, it in s.mb.items.items():
    q = ctx.M[sid]
    assert it.values.get("regenerates") is True and not q.values.get("regenerates")
    assert not any(ctx.M[r.target].values.get("unique") for r in q.refs.get("leader", []) if r.target in ctx.M)
    assert sid not in roaming
tot = R["regen_templates"]
assert tot == (R["regen_had_vanilla"] + R["regen_had_mod"] + R["regen_set_vanilla"] + R["regen_set_mod"] + R["regen_skip_kmm"]
               + R["regen_skip_roaming"] + R["regen_skip_ruin_only"] + R["regen_skip_unique"]), "counters add up"
print("OK")
