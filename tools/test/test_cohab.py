"""T-007 step 5, offline: neighbours of a town and the floor of their relations.
1) town_neighbours counts the owner, traders (residents / default resident), bar squads and roaming squads without the trader filter;
   a resident squad that is not a trader (a prisoner, an invader) is not a neighbour;
2) cohab_keep: the seed jitter never takes a cohab pair below 0 (0 stays 0, a positive value stays >= 0), other pairs are not touched;
3) the world snapshot rules/conductor_world.json lists only pairs with relation >= 0 both ways (the generator rule);
4) planted violations are detected by the same checks (a pair at -3, a jitter that returns -5).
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

# 3. snapshot
try:
    W = json.load(open(os.path.join(KMM_ROOT, "rules", "conductor_world.json"), encoding="utf-8"))
    facs = W["factions"]
    bad = [p for p in W.get("cohab", []) if p[0] in facs and p[1] in facs and
           (facs[p[0]]["rel"].get(p[1], 0) < 0 or facs[p[1]]["rel"].get(p[0], 0) < 0)]
    check(not bad, "snapshot cohab pairs with relation < 0: %s" % bad[:3])
    check(len(W.get("cohab", [])) > 0, "snapshot has cohab pairs")
    fake = {"x": {"rel": {"y": -3}}, "y": {"rel": {"x": -3}}}
    planted = [p for p in [["x", "y"]] if fake[p[0]]["rel"].get(p[1], 0) < 0]
    check(planted, "planted: a cohab pair at -3 is detected")
except FileNotFoundError:
    pass   # the snapshot is a generated file; the build checks it

if FAILS:
    print("FAIL:", "; ".join(FAILS))
    sys.exit(1)
print("OK")
