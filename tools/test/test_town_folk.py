"""Offline test of town.townsfolk (townsfolk stratum): merged data, no files written.
python -I -X utf8 tools/test/test_town_folk.py -> OK"""
import os as _o, sys as _s  # noqa: E401
ROOT = _o.path.normpath(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), "..", ".."))
_s.path[:0] = [ROOT + r"\tools", ROOT + r"\tools\build", ROOT + r"\tools\streams"]
import json  # noqa: E402
import kmm_build  # noqa: E402
import town  # noqa: E402

cfg = json.load(open(_o.path.join(ROOT, "rules", "streams", "town.json"), encoding="utf-8"))["townsfolk"]
ctx = kmm_build.Ctx()
s = kmm_build.Stream("town", "KMM_Town", ctx)
assert town.townsfolk(ctx, s, {"enabled": False}) == set() and not s.report, "switch off must change nothing"
used = town.townsfolk(ctx, s, cfg)
R = s.report
for k in sorted(R):
    print(k, R[k])
assert R["town_folk_towns"] > 0 and R["town_folk_links"] >= R["town_folk_towns"]
assert R["town_folk_people"] <= cfg["total_cap"]
assert used and used <= {t for o in cfg["owners"].values() for t in o["templates"]}, "only the listed vanilla templates"
roles = set()
for sid, it in s.mb.items.items():
    assert it.type_name == "TOWN", "only towns change"
    t = ctx.M[sid]
    assert t.values.get("type") in cfg["types"]
    assert "Holy Mines" not in t.name
    fac = t.refs["faction"][0].target
    assert fac in cfg["owners"]
    new = {r.target: r for r in it.refs.get("residents", [])}
    assert new and set(new) <= set(cfg["owners"][fac]["templates"]), (t.name, "template of another owner")
    assert sum(r.v0 for r in new.values()) <= cfg["cap"] + 1
# a second run is deterministic
s2 = kmm_build.Stream("town", "KMM_Town", ctx)
assert town.townsfolk(ctx, s2, cfg) == used and dict(s2.report) == dict(R)
# the added templates already carry roles / regen in the full stream order
for sid in used:
    assert ctx.M[sid].type_name == "SQUAD_TEMPLATE"
for sid, it in sorted(s.mb.items.items()):
    print(ctx.M[sid].name, [(r.target, r.v0) for r in it.refs.get("residents", [])])
print("OK")
