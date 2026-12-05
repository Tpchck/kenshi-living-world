"""T-007 steps 4 and 6 on synthetic worlds: the build check visitor_strength fails on a planted violation (foreign squad stronger than
the town guards) and passes on own faction, allies, weak visitors; guard_stats scales skills inside 1.10-1.15 and caps; the economy
world seed never lowers a guard resident entry (and still lowers others)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import sys
import types

sys.path.insert(0, KMM_ROOT + r"\tools")
sys.path.insert(0, KMM_ROOT + r"\tools\streams")
import guard_stats  # noqa: E402
import visitor_strength as vs  # noqa: E402
from kmod import Ref  # noqa: E402

bad = []


def rec(typ, name, values=None, **refs):
    return types.SimpleNamespace(type_name=typ, name=name, values=values or {}, refs={k: [Ref(*x) if isinstance(x, tuple) else x for x in v] for k, v in refs.items()})


class V(dict):
    """dict world with the View interface (M = itself)."""
    @property
    def M(self):
        return self


def world(visitor_level=90, visitor_n=5, visitor_faction="F2", rel=0):
    w = V()
    w["pkg"] = rec("AI_PACKAGE", "gate guard town")
    w["gc"] = rec("CHARACTER", "Guard", {"combat stats": 50})
    w["vc"] = rec("CHARACTER", "Visitor", {"combat stats": visitor_level})
    w["G"] = rec("SQUAD_TEMPLATE", "Gate squad", **{"leader": [("gc", 1, 0, 0)], "squad": [("gc", 2, 2, 0)], "AI packages": [("pkg", 1, 0, 0)]})
    w["B"] = rec("SQUAD_TEMPLATE", "Visitors", **{"leader": [("vc", 1, 0, 0)], "squad": [("vc", visitor_n, visitor_n, 0)]})
    w["F1"] = rec("FACTION", "Home", **{"relations": [("F2", rel, 0, 0)]})
    w["F2"] = rec("FACTION", "Foreign", **{"relations": [("F1", rel, 0, 0)]})
    w["T"] = rec("TOWN", "Town", {"type": 2, "residents override": True}, **{"faction": [("F1", 0, 0, 0)], "residents": [("G", 1, 0, 0)], "bar squads": [("B", 1, 100, 0)]})
    return w


R = {"margin": 1.0, "gear_span": 1.0, "ally_min": 50}
fac = lambda f: (lambda sid: f)  # noqa: E731


def run(w, f="F2"):
    return vs.violations(w, R, ["T"], fac(f))[0]


if not run(world()):
    bad.append("planted violation (5 strong foreign visitors vs 3 guards) did not fail")
if run(world(visitor_level=20, visitor_n=1)):
    bad.append("weak visitor flagged")
if run(world(), f="F1"):
    bad.append("own faction squad flagged")
if run(world(rel=60)):
    bad.append("ally squad flagged")
if run(world(), f=None):
    bad.append("squad with no faction flagged")
w = world()
w["G"].refs["AI packages"] = []
if vs.violations(w, R, ["T"], fac("F2"))[1]["towns_no_guard"] != 1:
    bad.append("town without a guard squad was checked")
# guard() raises with the list
s = types.SimpleNamespace(report=collections.Counter())
try:
    bl, st = vs.violations(world(), R, ["T"], fac("F2"))
    if "Visitors" not in str(bl[0]):
        bad.append("violation list lacks the squad name")
except Exception as e:  # noqa: BLE001
    bad.append("violations raised %r" % e)

# guard_stats.scaled: x mult, cap, never lowered, floats keep type
sc = guard_stats.scaled({"attack": 50.0, "defence": 95.0, "katana": 120.0, "dodge": 1.0, "strength": 40}, ("attack", "defence", "katana", "dodge", "strength", "bow"), 1.12, 100)
if abs(float(sc["attack"]) - 56.0) > 1e-6 or sc["defence"] != 100.0 or sc["katana"] != 120.0 or "dodge" in sc or "bow" in sc or sc["strength"] != 45:
    bad.append("scaled wrong: %s" % sc)

# economy seed: a guard entry is not lowered, a plain one can be
import economy  # noqa: E402

pk = rec("AI_PACKAGE", "gate guard town")
M = {"pkg": pk, "g": rec("SQUAD_TEMPLATE", "Gate", **{"AI packages": [("pkg", 1, 0, 0)]}), "p": rec("SQUAD_TEMPLATE", "Plain")}
lowered = collections.Counter()
for seed in range(200):
    town = rec("TOWN", "T", {"type": 2}, **{"residents": [("g", 6, 0, 0), ("p", 6, 0, 0)]})
    town.sid = "t"
    ctx = types.SimpleNamespace(M=M, world_seed=seed, world_seed_rules={"towns": {"min_residents": 1, "share": 1.0, "residents_jitter": 3}},
                                all=lambda tn, town=town: [town], in_game=lambda sid: True)
    got = {}
    s = types.SimpleNamespace(report=collections.Counter(), change=lambda sid, set_refs=None, got=got, **k: got.update({r.target: r.v0 for r in (set_refs or {}).get("residents", [])}))
    economy.seed_towns(ctx, s)
    if "g" in got and got["g"] < 6:
        bad.append("guard resident entry lowered to %s (seed %d)" % (got["g"], seed))
        break
    if "p" in got and got["p"] < 6:
        lowered["p"] += 1
if not lowered["p"]:
    bad.append("plain resident entry is never lowered: the seed does nothing")

print("test_visitor_strength: %s" % ("FAIL " + "; ".join(bad) if bad else "ok"))
sys.exit(1 if bad else 0)
