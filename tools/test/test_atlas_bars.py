"""Atlas bar counters: bars over or under the cap after the thinning, rows Fix adds later are counted (no files written).
python -I -X utf8 tools/test/test_atlas_bars.py -> OK"""
import json
import os as _o
import sys as _s
ROOT = _o.path.normpath(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), "..", ".."))
_s.path[:0] = [ROOT + r"\tools", ROOT + r"\tools\build", ROOT + r"\tools\streams"]
import kmm_build  # noqa: E402
import atlas  # noqa: E402

ctx = kmm_build.Ctx()
rules = json.load(open(_o.path.join(ROOT, "rules", "streams", "atlas.json"), encoding="utf-8"))
s = kmm_build.Stream("atlas", "KMM_Atlas", ctx, write=False)
atlas.townlife(ctx, s, rules["townlife"])
R = s.report
print({k: v for k, v in R.items() if k.startswith("bar_")})
assert R["bar_towns_checked"] > 100, "bar towns were read"
assert R["bar_rows_pending_from_fix"] == 1, "the Fix bar row is counted"
assert R["bar_rows_over_cap"] == 0, "no visitor row stays over its cap after the thinning"
assert R["bar_towns_over_types_max"] == 0, "no bar holds more visitor types than the maximum"
print("OK")
