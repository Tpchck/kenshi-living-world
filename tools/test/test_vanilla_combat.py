"""fix.vanilla_combat: constants and hit chances return, part health stays, switches, determinism. Stubs, no game, no files written.
python -I -X utf8 tools/test/test_vanilla_combat.py"""
import collections
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import fix  # noqa: E402
import kmod  # noqa: E402
from kmod import Item, ModFile, Ref  # noqa: E402

SHIPPED = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["vanilla_combat"]
RULES = dict(SHIPPED, enabled=True)   # the mechanics are tested switched on; the shipped switch is checked on its own
CAT = "combat anatomy"
INTS = {"max num attack slots"}
MODDED = {"max num attack slots": 5, "damage resistance max": 0.85, "damage resistance min": -0.85, "carry person weight": 80.0,
          "medkit drain 1": 36.0, "XP rate medic 1": 20.0}


def item(tname, sid, name, change, values=None, refs=None):
    return Item(kmod.type_code(tname), 0, name, sid, change, dict(values or {}),
                {CAT: [Ref(*r) for r in refs]} if refs else {})


class Ctx:
    def __init__(self):
        vanilla = {k: (int(v) if k in INTS else float(v)) for k, v in RULES["constants"]["values"].items()}
        van = [item("CONSTANTS", "c", "GLOBAL CONSTANTS", kmod.CHANGE_NEW, dict(vanilla, **{"bleed rate": 0.01}))]
        base = [item("CONSTANTS", "c", "GLOBAL CONSTANTS", kmod.CHANGE_CHANGED, MODDED),
                item("RACE", "r", "Man", kmod.CHANGE_NEW, refs=[("head", 100, 100, 0), ("chest", 100, 100, 0), ("arm", 40, 100, 0)])]
        for sid, spec in RULES["astartes"]["races"].items():
            base.append(item("RACE", sid, spec["name"], kmod.CHANGE_NEW,
                             {"max blood": 650.0, "min blood": 350.0, "heal rate": 3.0, "bleed rate": 0.15, "strength": 1.5}))
        own = [item("RACE", "r", "Man", kmod.CHANGE_CHANGED, refs=[("head", 80, 100, 0), ("chest", 140, 100, 0)])]   # an earlier mod
        mega = [item("RACE", "r", "Man", kmod.CHANGE_CHANGED, refs=[("head", 60, 200, 0), ("chest", 60, 100, 0), ("arm", 40, 100, 0)])]
        self.van = [("gamedata.base", ModFile(items=van), None)]
        self.layers = self.van + [("a.mod", ModFile(items=base), None), ("b.mod", ModFile(items=own), None),
                                  (RULES["hit_chances"]["mod"], ModFile(items=mega), None)]
        self.ghost_mods = []
        self.M = {}
        for _, m, _ in self.layers:
            kmod.apply(self.M, m)

    def all(self, tname):
        return [i for i in self.M.values() if i.type_name == tname]

    def find(self, tname, name, sid):
        it = self.M[sid]
        assert it.type_name == tname and it.name == name
        return it


class Stream:
    def __init__(self, ctx):
        self.mb = kmod.ModBuilder("KMM_Fix.mod", ctx.M)
        self.report = collections.Counter()

    def change(self, sid, **k):
        return self.mb.change(sid, **k)


def run(rules):
    ctx = Ctx()
    s = Stream(ctx)
    fix.vanilla_combat(ctx, s, rules)
    return ctx, s


def anatomy(s, sid="r"):
    return {r.target: (r.v0, r.v1) for r in s.mb.resolve(sid).refs[CAT]}


def dump(s):
    return repr([(i.sid, sorted(i.values.items()), sorted((c, [(r.target, r.v0, r.v1, r.v2) for r in v]) for c, v in i.refs.items()))
                 for i in s.mb.items.values()])


def test_values_return_and_part_health_stays():
    ctx, s = run(RULES)
    c = s.mb.resolve("c").values
    for k, v in RULES["constants"]["values"].items():
        assert abs(c[k] - v) < 1e-6, k
    assert "max num attack slots" not in s.mb.items["c"].values and c["max num attack slots"] == 5   # the player's setting stays
    assert "bleed rate" not in s.mb.items["c"].values
    assert anatomy(s) == {"head": (80, 200), "chest": (140, 100), "arm": (40, 100)}   # val0 of right before the layer, val1 final
    assert sorted(r.target for r in s.mb.items["r"].refs[CAT]) == ["chest", "head"]
    assert ctx.M["r"].refs[CAT][0].v0 == 60   # the view and the mods' records are not edited in place
    for sid, spec in RULES["astartes"]["races"].items():
        v = s.mb.resolve(sid).values
        assert (v["max blood"], v["min blood"], v["heal rate"]) == (300, 150, 1.5) and v["strength"] == 1.5
        assert abs(v["bleed rate"] - spec["values"]["bleed rate"]) < 1e-6


def test_shipped_off():
    assert SHIPPED["enabled"] is False   # withdrawn: ADR 0008 amendment 2
    assert not run(SHIPPED)[1].mb.items


def test_switches():
    _, s = run(dict(RULES, enabled=False))
    assert not s.mb.items
    races = set(RULES["astartes"]["races"])
    for part, mine in (("constants", {"c"}), ("hit_chances", {"r"}), ("astartes", races)):
        R = copy.deepcopy(RULES)
        R[part]["enabled"] = False
        _, s = run(R)
        assert set(s.mb.items) == ({"c", "r"} | races) - mine, part


def test_deterministic_and_wrong_vanilla_value_fails():
    assert dump(run(RULES)[1]) == dump(run(RULES)[1])
    R = copy.deepcopy(RULES)
    R["constants"]["values"]["carry person weight"] = 40
    try:
        run(R)
    except RuntimeError:
        return
    raise AssertionError("a value that is not vanilla passed")


if __name__ == "__main__":
    for name, f in sorted(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
