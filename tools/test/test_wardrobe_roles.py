"""B5 crossbow roles and A2 wardrobe rows (tools/streams/wardrobe.py, rules/streams/wardrobe.json) on the real merged data:
guard and soldier roles of factions that already carry crossbows get some more; the five new wealth rows resolve to real factions
and sit above the default window. python -I -X utf8 tools/test/test_wardrobe_roles.py  (needs the merged game data, like the build)"""
import json
import os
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
ctx = kmm_build.Ctx()
names = {ctx.find(*r["faction"]).name: r for r in rules["factions"]}
want = ["Rusty Raiders", "Guild of Surgeons", "Clownsteaders", "Cyber Punks", "Skeleton Sultans"]
assert all(n in names for n in want), [n for n in want if n not in names]
assert all(names[n]["base"] in ("T1", "T2") for n in want)
assert rules["weapons"]["crossbow"]["roles"]["enabled"]
s = kmm_build.Stream("wardrobe", "KMM_Wardrobe", ctx)
wardrobe.build(ctx, s, rules)
rep = dict(s.report)
nf, nc = rep.get("crossbow_role_factions", 0), rep.get("stat:crossbow_role_candidates", 0)
assert nf > 0 and nc > 0, (nf, nc)
assert nc < rep.get("stat:crossbow_chars", 0), (nc, rep.get("stat:crossbow_chars"))   # candidates are a part of all crossbow chars
print("ok: crossbow role factions", nf, "role candidates", nc, "crossbow chars", rep.get("stat:crossbow_chars"), "rows", len(rules["factions"]))
