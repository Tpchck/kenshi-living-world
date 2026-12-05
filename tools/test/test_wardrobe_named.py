"""Named relic picks (rules unique_relics.named_picks): Tinfist (Skeleton) wears salvaged Imperial plate, Bo a Talon MkIV, Jaegar
swaps Nodachi for Samidare Tachi; Tinfist's inventory is not touched. python -I -X utf8 tools/test/test_wardrobe_named.py (merged game data)"""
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
s = kmm_build.Stream("wardrobe", "KMM_Wardrobe", ctx)
changes = {}
orig = s.change
def cap(sid, values=None, set_refs=None, del_refs=None, **k):
    changes.setdefault(sid, []).append((set_refs or {}, del_refs or {}))
    return orig(sid, values=values, set_refs=set_refs, del_refs=del_refs, **k)
s.change = cap
wardrobe.build(ctx, s, rules)
rep = dict(s.report)
T, B, J = "59030-Dialogue.mod", "7994-D-Dialogue.mod", "56890-Dialogue.mod"
for sid in (T, B, J):
    cs_ = [c for c in changes.get(sid, []) if c[0].get('clothing') or c[0].get('weapons')]
    assert len(cs_) == 1, (sid, changes.get(sid))
    changes[sid] = cs_[0]
    assert sid in changes, ("no change for", sid, {k: v for k, v in rep.items() if k.startswith("named_pick")})
t_set, t_del = changes[T]
assert [r.target for r in t_set["clothing"]] == ["1846-TEXT TEXTURE.mod", "1850-TEXT TEXTURE.mod", "483-wh40k_imperial_forces.mod"], t_set
assert all(r.v1 == 100 for r in t_set["clothing"])
assert set(t_del["clothing"]) == {"3061-gamedata.base", "1532813-Newwworld.mod"}, t_del
assert "inventory" not in t_set and "inventory" not in t_del and "weapons" not in t_set
assert "464-Expanded Vanilla Armor.mod" in [r.target for r in changes[B][0]["clothing"] if r.v1 == 100]
j_set, j_del = changes[J]
assert "5007432-Samidare.mod" in [r.target for r in j_set["weapons"]] and j_del["weapons"] == ["922-gamedata.base"], (j_set, j_del)   # Samidare takes the Nodachi share of the slot
# the Skeleton skip still holds for the others
assert rep.get("unique_skip:race", 0) > 0
print("ok: named picks", {k: v for k, v in rep.items() if k.startswith("named_pick")})
