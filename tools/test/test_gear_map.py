"""T-006 step 2: gear map. check() fails the build on a vanilla model above T4 (scale calibration); the staff names pick the
right kind (surgeon before barman); _shared.is_guard keeps the atlas rule (guard AI package, exclusions by package and name)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import re
import sys
import types

sys.path.insert(0, KMM_ROOT + r"\tools")
sys.path.insert(0, KMM_ROOT + r"\tools\streams")
import _shared  # noqa: E402
import gear_map  # noqa: E402

bad = []
# calibration: planted vanilla model above T4 fails, a clean map passes
gm = {"calibration": {"armour:boots": {"T4": 2}, "_above_t4": []}}
if gear_map.check(gm):
    bad.append("clean calibration gave an error")
gm["calibration"]["_above_t4"] = ["Samurai Boots (armour:boots T5)"]
e = gear_map.check(gm)
if not (e and "Samurai Boots" in e[0]):
    bad.append("vanilla model above T4 did not fail: %s" % e)
# staff kinds
R = gear_map.rules()
sur, bar, ai = re.compile(R["surgeon_rx"], re.I), re.compile(R["barman_rx"], re.I), re.compile(R["staff_ai_rx"], re.I)


def kind(nm):
    return "surgeon" if sur.search(nm) else "barman" if bar.search(nm) else "shopkeeper"


for nm, want in (("Bar indie", "barman"), ("UC big bar", "barman"), ("bar plastic surgeon", "surgeon"), ("Adventure shop", "shopkeeper"),
                 ("Tech Hunter Merc barflies", "shopkeeper")):
    if kind(nm) != want:
        bad.append("staff kind of %r = %s, want %s" % (nm, kind(nm), want))
for a, want in (("(LB) Shop-24hr", True), ("Shop", True), ("Guard building, residents", False), ("hang out in a bar", False)):
    if bool(ai.search(a)) != want:
        bad.append("staff AI package %r: %s" % (a, not want))
# is_guard: the atlas rule
pk = {"g": "Gate guard -no turrets", "b": "Guard building 24hr service", "t": "patrol town 24hr"}
ctx = types.SimpleNamespace(M={k: types.SimpleNamespace(name=v) for k, v in pk.items()})


def squad(name, *ais):
    return types.SimpleNamespace(name=name, refs={"AI packages": [types.SimpleNamespace(target=a) for a in ais]})


for q, want in ((squad("UC gate", "g"), True), (squad("shop guards", "b"), False), (squad("town patrol", "t", "b"), True),
                (squad("Daniel", "g"), False), (squad("vagrant", "t"), False)):
    if _shared.is_guard(ctx, q) != want:
        bad.append("is_guard(%s) != %s" % (q.name, want))
print("OK" if not bad else "FAIL " + " | ".join(bad))
sys.exit(1 if bad else 0)
