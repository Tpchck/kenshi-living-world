"""Offline test of town.night_addon (N1): merged data, no files written.
python -I -X utf8 tools/test/test_town_night.py -> OK"""
import os as _o, sys as _s  # noqa: E401
ROOT = _o.path.normpath(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), "..", ".."))
_s.path[:0] = [ROOT + r"\tools", ROOT + r"\tools\build", ROOT + r"\tools\streams"]
import json  # noqa: E402
import kmm_build  # noqa: E402
import town  # noqa: E402

ctx = kmm_build.Ctx()
rules = json.load(open(_o.path.join(ROOT, "rules", "streams", "town.json"), encoding="utf-8"))
cfg = rules["night_addon"]
TE = town.task_enum()
residents, roaming = set(), set()
for it in ctx.all("TOWN") + ctx.all("FACTION"):
    for c in ("residents", "bar squads"):
        residents.update(r.target for r in it.refs.get(c, []))
    roaming.update(r.target for r in it.refs.get("roaming squads", []))
s = kmm_build.Stream("town", "KMM_Town", ctx)
town.night_addon(ctx, s, {"enabled": False}, TE, residents, roaming, set())
assert not s.report, "switch off must change nothing"
town.night_addon(ctx, s, cfg, TE, residents, roaming, set())
R = s.report
print(dict(R))
assert R["night_squads"] > 0 and R["night_packages_new"] > 0, "the addon reached no squad"
# every new package inherits the addon, and none is a guard / sleeper package
src_names = []
for sid, it in s.mb.items.items():
    if it.type_name == "AI_PACKAGE":
        assert any(r.target == cfg["addon"] for r in it.refs.get("inherits from", [])), sid
        src_names.append(it.name)
assert len(src_names) == R["night_packages_new"]
bad = [n for n in src_names if any(w in n.lower() for w in ("guard", "gate", "patrol", "turret", "shop-24", "throne"))]
print(bad)
assert not bad, bad
print(sorted(src_names))
print("OK")
