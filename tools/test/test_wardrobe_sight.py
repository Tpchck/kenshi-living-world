"""T7 signature pieces (rules context.sight): each row's item_rx finds items of that faction's own culture in the catalog,
and the stream run on the real merged data gives each row's faction extra variants (counter ctx:sight_<faction>).
python -I -X utf8 tools/test/test_wardrobe_sight.py  (needs the merged game data, like the build)"""
import json
import os
import re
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
SG = rules["context"]["sight"]
assert SG["enabled"] and SG["rows"]
cat = json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]
for row in SG["rows"]:
    own = [x for x in cat if x["group"] == row["group"] and re.search(row["item_rx"], x["name"], re.I)
           and x["origin"] == "culture:" + row["faction"]]
    assert own, ("no own-culture item for", row)
ctx = kmm_build.Ctx()
s = kmm_build.Stream("wardrobe", "KMM_Wardrobe", ctx)
wardrobe.build(ctx, s, rules)
rep = dict(s.report)
got = {f: sum(v for k, v in rep.items() if k.startswith("ctx:sight_" + f)) for f in {r["faction"] for r in SG["rows"]}}
print("sight counters", got)
assert all(v > 0 for v in got.values()), got
print("ok")
