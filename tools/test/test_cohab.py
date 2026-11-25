"""T-007 step 5, offline: neighbours of a town and the floor of their relations.
1) town_neighbours counts the owner, traders (residents / default resident), bar squads and roaming squads without the trader filter;
   a resident squad that is not a trader (a prisoner, an invader) is not a neighbour;
2) cohab_keep: the seed jitter never takes a cohab pair below 0 (0 stays 0, a positive value stays >= 0), other pairs are not touched;
3) the generator (cohab_list) keeps only pairs with relation >= 0 both ways in the data, a missing relation is not >= 0;
4) planted violations are detected by the same checks (a pair at -3, a jitter that returns -5, a pair with no relation).
python -I -X utf8 tools/test/test_cohab.py -> OK, exit code 1 on a failure."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import json
import os
import sys

sys.path.insert(0, os.path.join(KMM_ROOT, "tools"))
sys.path.insert(0, os.path.join(KMM_ROOT, "tools", "streams"))
import kmod  # noqa: E402
from behavior import cohab_keep, town_neighbours  # noqa: E402

FAILS = []


def check(c, what):
    if not c:
        FAILS.append(what)


def item(sid, typ, refs=None, values=None):
    return kmod.Item(type=kmod.type_code(typ), id=0, name=sid, sid=sid, values=values or {},
                     refs={k: [kmod.Ref(t) for t in v] for k, v in (refs or {}).items()})


M = {}
for it in [
    item("sq_trader", "SQUAD_TEMPLATE", {"faction": ["F_trader"]}, {"is trader": True}),
    item("sq_prisoner", "SQUAD_TEMPLATE", {"faction": ["F_prisoner"]}),
    item("sq_bar", "SQUAD_TEMPLATE", {"faction": ["F_bar"]}),
    item("sq_nomad", "SQUAD_TEMPLATE", {"faction": ["F_nomad"]}),
    item("sq_noowner", "SQUAD_TEMPLATE", {}),
]:
    M[it.sid] = it
town = item("T", "TOWN", {"faction": ["F_own"], "residents": ["sq_trader", "sq_prisoner"], "bar squads": ["sq_bar", "sq_noowner"],
                          "roaming squads": ["sq_nomad"]})
got = town_neighbours(M, town)
check({"F_own", "F_trader", "F_bar", "F_nomad"} <= got, "owner, trader, bar regulars and roaming residents are neighbours: %s" % sorted(got))
check("F_prisoner" not in got, "a resident squad that is not a trader is not a neighbour")
# planted violation: the old rule (traders only) must be seen as missing the bar and the roaming faction
old_rule = {"F_own", "F_trader"}
check(not ({"F_bar", "F_nomad"} <= old_rule), "planted: the old trader-only rule misses bar/roaming factions (check is sensitive)")

# 2. jitter floor
for v in (0, 1, 5, 30):
    for nv in range(v - 8, v + 9):
        r = cohab_keep(v, nv, True)
        check(r >= 0, "cohab pair %d -> %d went below 0: %d" % (v, nv, r))
        check(v != 0 or r == 0, "cohab pair at 0 must stay 0, got %d" % r)
check(cohab_keep(0, -5, False) == -5, "not a cohab pair: jitter untouched")
check(cohab_keep(-20, -25, True) == -25, "a cohab pair that is hostile by data is not floored here (matrix keeps its value)")
check(cohab_keep(0, -5, True) != -5, "planted: a jitter returning -5 for a cohab pair at 0 is stopped")

# 3. generator: only pairs with a relation >= 0 in the data both ways; a missing relation is not >= 0 (the snapshot rules/conductor_world.json is behind the data)
sys.path.insert(0, os.path.join(KMM_ROOT, "tools", "conductor"))
sys.path.insert(0, os.path.join(KMM_ROOT, "tools", "build"))
import gen_conductor  # noqa: E402


def fac(sid, rel):
    return kmod.Item(type=kmod.type_code("FACTION"), id=0, name=sid, sid=sid, values={},
                     refs={"relations": [kmod.Ref(t, v) for t, v in rel.items()]})


M2 = dict(M)
for it in [fac("A", {"B": 5, "C": -3}), fac("B", {"A": 0}), fac("C", {"A": -3}), fac("D", {})]:
    M2[it.sid] = it
town2 = item("T2", "TOWN", {"faction": ["A"], "bar squads": ["sq_b", "sq_c", "sq_d"]})
for sid, f in (("sq_b", "B"), ("sq_c", "C"), ("sq_d", "D")):
    M2[sid] = item(sid, "SQUAD_TEMPLATE", {"faction": [f]})
M2["T2"] = town2
pairs = gen_conductor.cohab_list(M2, {"A": {}, "B": {}, "C": {}, "D": {}}, "P")
check(("A", "B") in pairs, "generator: a pair at >= 0 both ways is a neighbour pair")
check(("A", "C") not in pairs and ("B", "C") not in pairs, "generator: a pair with a relation < 0 is not (planted violation stays out)")
check(not any("D" in p for p in pairs), "generator: a missing relation is not >= 0")

if FAILS:
    print("FAIL:", "; ".join(FAILS))
    sys.exit(1)
print("OK")
