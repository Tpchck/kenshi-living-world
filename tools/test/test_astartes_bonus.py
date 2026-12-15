"""fix.astartes_bonus on the real merged data: the weapons with a Greenlander damage bonus get it for the three Astartes races too
(same percent, additions only); the equipment-only link (fit_as) leaves no ARMOUR list closed to its body (race_slots report, not written).
python -I -X utf8 tools/test/test_astartes_bonus.py   (needs the merged game data, like the build)"""
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
for p in ("tools", "tools/build", "tools/streams"):
    sys.path.insert(0, os.path.join(ROOT, p))
import kmm_build  # noqa: E402
import fix  # noqa: E402
import races  # noqa: E402

rules = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
ctx = kmm_build.Ctx()
s = kmm_build.Stream("fix", "KMM_Fix", ctx)
st = fix.race_link(ctx, s, rules)
races.fit_lists(ctx, s, st["fit"])
n = races.astartes_bonus(ctx, s, rules["astartes_bonus"])
rep = dict(s.report)
astartes = sorted(r.sid for r in ctx.all("RACE") if (r.name or "").lower().startswith("astartes"))
green = ctx.find("RACE", "Greenlander", "17-gamedata.quack").sid
want = {it.sid: {x.target: x.v0 for x in it.refs["race damage"]} for t in ("WEAPON", "CROSSBOW") for it in ctx.all(t)
        if green in {x.target for x in it.refs.get("race damage", [])}}
assert len(astartes) == 3 and len(want) >= 8, (astartes, len(want))   # 8 on 05.12, 9 after the Workshop updates of 11.12
need = [w for w in want if not set(astartes) <= set(want[w])]   # a mod may carry the Astartes rows itself (TEXT TEXTURE 4342, 11.12)
assert n == len(need) == 8 and rep.get("astartes_bonus_refs:WEAPON") == 3 * n and "astartes_bonus_refs:CROSSBOW" not in rep, rep
got = {}
for sid in need:
    ch = s.mb.items[sid]
    got[sid] = {x.target: x.v0 for x in ch.refs["race damage"] if x.target in astartes}
    assert set(got[sid]) == set(astartes) and set(got[sid].values()) == {want[sid][green]}, (sid, got[sid])
out = races.report(ctx, s, st, {}, write=False)
fit = [r for r in out["races"] if r["base_by"] == "fit"]
assert fit and all(r["missing"] == 0 for r in fit), [(r["name"], r["missing"]) for r in fit if r["missing"]]
print("ok: weapons", n, "refs", rep["astartes_bonus_refs:WEAPON"], "fit rows", len(fit), "fit refs", rep.get("race_fit_refs:ARMOUR"), "missing 0")
