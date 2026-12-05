"""T-006 step 1: one tier scale. scale_check (tools/streams/_shared.py) fails the build on a weapon maker missing from
rules/streams/wardrobe.json weapon_level_order, on a listed maker gone from the build and on a catalog item without an arms
tier; maker_rank keeps the vanilla quality order the wardrobe uses (T0 -Expired- < T1 Catun < T2 Edgewalkers < T3 Cross)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import json
import sys
import types

sys.path.insert(0, KMM_ROOT + r"\tools\streams")
import _shared  # noqa: E402

bad = []
W = _kp.expand_root(json.load(open(KMM_ROOT + r"\rules\streams\wardrobe.json", encoding="utf-8")))
order = W["weapon_level_order"]


def rec(sid, name, models=()):
    refs = {"weapon models": [types.SimpleNamespace(target=m, v0=lv, v1=ch) for m, lv, ch in models]}
    return types.SimpleNamespace(sid=sid, name=name, type_name="WEAPON_MANUFACTURER", refs=refs, values={})


def fake_ctx(recs):
    M = {r.sid: r for r in recs}
    M["m1"] = types.SimpleNamespace(sid="m1", name="Edge Type 9", type_name="MATERIAL_SPECS_WEAPON", refs={}, values={})
    return types.SimpleNamespace(M=M, origin={r.sid: "test.mod" for r in recs})


# the list is the build's list: every listed maker present -> no maker error
full = fake_ctx([rec(r["sid"], r["name"]) for r in order])
errs = [e for e in _shared.scale_check(full) if "weapon maker" in e or "weapon_level_order lists" in e]
if errs:
    bad.append("clean list gave errors: %s" % errs[:2])
# planted: a new maker of the build not in the list
planted = fake_ctx([rec(r["sid"], r["name"]) for r in order] + [rec("999-test.mod", "Planted Smiths", [("m1", 85, 100)])])
errs = _shared.scale_check(planted)
hit = [e for e in errs if "999-test.mod" in e and "not in rules/streams/wardrobe.json weapon_level_order" in e]
if not hit:
    bad.append("unlisted maker did not fail: %s" % errs[:2])
elif '"level": 85.0' not in hit[0]:
    bad.append("unlisted maker error does not print its entry: %s" % hit[0][:200])
# planted: a listed maker gone from the build
gone = fake_ctx([rec(r["sid"], r["name"]) for r in order[1:]])
if not any(order[0]["sid"] in e and "not in the build" in e for e in _shared.scale_check(gone)):
    bad.append("listed maker gone from the build did not fail")
# order: sorted by level, then max; vanilla quality ladder kept
keys = [_shared.maker_key(r) for r in order]
if keys != sorted(keys):
    bad.append("weapon_level_order not sorted by level, max")
ql = [W["quality_levels"][t]["weapon level"][2] for t in ("T0", "T1", "T2", "T3")]
ranks = [_shared.maker_rank(s) for s in ql]
if ranks != sorted(ranks) or len(set(ranks)) != 4:
    bad.append("quality_levels makers out of order: %s" % list(zip(ql, ranks)))
try:
    _shared.maker_rank("0-not-a-maker.mod")
    bad.append("maker_rank of an unlisted maker did not raise")
except KeyError:
    pass
# catalog: every item on the arms scale; relics graded RELIC by the plan
cat = json.load(open(KMM_ROOT + r"\data\catalog.json", encoding="utf-8"))["items"]
off = [x["sid"] for x in cat if x.get("arms") not in _shared.ARMS]
if off:
    bad.append("%d catalog items without an arms tier: %s" % (len(off), off[:3]))
if any(x.get("arms") == "RELIC" and x.get("arms_by") != "plan" for x in cat):
    bad.append("RELIC given by percentile (only the arms plan may grade RELIC)")
if cat and _shared.arms_tier(cat[0]["sid"]) != cat[0].get("arms"):
    bad.append("arms_tier does not read the catalog")
if _shared.arms_rank("T4") != 4 or _shared.arms_rank("RELIC") != 6 or _shared.arms_rank(None) is not None:
    bad.append("arms_rank wrong")
print("OK" if not bad else "FAIL " + " | ".join(bad))
sys.exit(1 if bad else 0)
