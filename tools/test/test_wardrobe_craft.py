"""T-009 step 6: craft-only pieces reach wearers of their culture (rules context.craft_only) and top-weapon monotony
(rules clashes.weapon_monotony_max) does not grow. Runs the stream on the real merged data (like the build).
python -I -X utf8 tools/test/test_wardrobe_craft.py"""
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys as _kp_sys  # noqa: E402
_kp_sys.path.insert(0, os.path.join(ROOT, "tools"))
import paths as _kp  # noqa: E402
for p in ("tools", "tools/build", "tools/streams"):
    sys.path.insert(0, os.path.join(ROOT, p))
import kmm_build  # noqa: E402
import wardrobe  # noqa: E402

rules = _kp.expand_root(json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8")))
CO = rules["context"]["craft_only"]
assert CO["enabled"] and CO["rows"]
ctx = kmm_build.Ctx()
s = kmm_build.Stream("wardrobe", "KMM_Wardrobe", ctx)
wardrobe.build(ctx, s, rules)
rep = dict(s.report)
for k in sorted(rep):
    if k.startswith(("craft_", "ctx:craft_", "weapon_mono", "staff_cap")):
        print(k, rep[k])
bad = [k for k in rep if k.startswith(("craft_only_row_empty", "craft_only_faction_missing"))]
assert not bad, bad
assert rep["craft_only_rows"] == len(CO["rows"]), rep["craft_only_rows"]
clo = {r["faction"] for r in CO["rows"] if r.get("kind") != "weapon"}
wea = {r["faction"] for r in CO["rows"] if r.get("kind") == "weapon"}
for f in clo:
    assert rep.get("ctx:craft_" + f, 0) > 0, ("no clothing pick", f)
for f in wea:
    assert rep.get("craft_weapon_" + f, 0) > 0, ("no weapon pick", f)
assert rep["weapon_mono_cells_over_after"] <= rep["weapon_mono_cells_over_before"], rep["weapon_mono_cells_over_after"]
print("staff_cap_cut", rep.get("staff_cap_cut", 0), "(0 = no T5 or RELIC reached the named staff this run; the cap is a guard)")
print("ok")
