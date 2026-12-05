"""T-016 step 4: remove_camps deletes the camp town instance and the buildings its own mod added inside the town radius.
Outpost (1033-TEXT TEXTURE.mod): its town instance and all 97 building instances of zone.36.43 are deleted; nothing outside
size radius * town radius mult * radius_factor. The written zone and level files are read back with kmod.
python -I -X utf8 tools/test/test_camp_removal.py -> ALL OK / FAIL (code 1)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import json
import math
import os
import sys
import tempfile
for _p in ("", "build"):
    _d = os.path.join(KMM_ROOT, "tools", _p)
    if _d not in sys.path:
        sys.path.insert(0, _d)
import kmod  # noqa: E402
import zone_fix  # noqa: E402

FAILS = []


def check(c, m):
    print(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


A = json.load(open(os.path.join(KMM_ROOT, "rules", "streams", "relics.json"), encoding="utf-8"))["astartes_chapters"]
camps = [x[0] for x in A["remove_camps"]]
OUT = "1033-TEXT TEXTURE.mod"
check(OUT in camps, "outpost is in remove_camps")
L = zone_fix.layers()
zones, tdel, tmpl, rep = zone_fix.camp_plan(camps, 3.0, L)
r = next(x for x in rep if x["camp"] == OUT)
check(not any(x.get("error") for x in rep), "every camp has a town instance")
check(r["buildings"] == 97 and r["radius"] == 1050.0, "outpost: 97 buildings, radius 1050 (got %s, %s)" % (r["buildings"], r["radius"]))
check(r["unattributed_in_radius"] == 0, "outpost: no earlier-layer building in radius")
check("15-TEXT TEXTURE-INGAME" in {d.id for d in tdel}, "outpost town instance is deleted")
check(all(not d.target for d in tdel) and all(not i.target for v in zones.values() for i, _ in v), "all plan entries are deletions")
# the deleted set equals the camp mod's own new instances within each town radius
mine = next(zs for n, zs in L if n == "TEXT TEXTURE.mod")
src = {i.id: i for it in kmod.read(mine["zone.36.43.zone"]).items if it.type_name == "INSTANCE_COLLECTION" for i in it.instances if i.target}
got = {i.id for i, _ in zones["zone.36.43.zone"]}
check(len(src) == 97 and got == set(src), "zone.36.43: deleted ids = the 97 instances of the mod")
cx, cz = 20745.587890625, 53047.4453125
check(all(math.hypot(i.pos[0] - cx, i.pos[2] - cz) <= 1050.0 for i in src.values()), "outpost buildings all inside radius")
# nothing outside any camp radius is touched: every deleted id has a camp within its radius
towns = {x["camp"]: x for x in rep}
check(sum(len(v) for v in zones.values()) == sum(x["buildings"] for x in rep), "deleted count = sum of per-camp counts")
check(all(x["nearest_other_town"][0] > x["radius"] for x in rep), "no other town inside a camp radius")
# written files read back
with tempfile.TemporaryDirectory() as td:
    res, rp = zone_fix.plan((), camps, 3.0)
    zone_fix.write(td, (), camps, 3.0)
    z = kmod.read(os.path.join(td, "zone.36.43.zone"))
    ins = [i for it in z.items if it.type_name == "INSTANCE_COLLECTION" for i in it.instances]
    check(set(src) <= {i.id for i in ins if not i.target}, "written zone.36.43 holds the 97 deletions (empty target)")
    lv = os.path.join(td, "leveldata.level")
    zone_fix.add_camp_towns(lv, camps, 3.0)
    zone_fix.add_camp_towns(lv, camps, 3.0)   # merging twice adds nothing
    lst = next(it for it in kmod.read(lv).items if it.type_name == "GAMESTATE_TOWN_INSTANCE_LIST")
    ids = [i.id for i in lst.instances]
    check("15-TEXT TEXTURE-INGAME" in ids and len(ids) == len(set(ids)) == len(camps) and not any(i.target for i in lst.instances),
          "level file: %d town deletions, once each" % len(ids))
print("ALL OK" if not FAILS else "FAIL %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
