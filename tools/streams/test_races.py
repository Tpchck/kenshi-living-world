"""Race rules (T-012): children out, vanilla race by first loader, bases, slot lists, monsters. Stubs, no game, no files written.
python -I -X utf8 tools/streams/test_races.py"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import fix  # noqa: E402

FIX = json.load(open(os.path.join(HERE, "..", "..", "rules", "streams", "fix.json"), encoding="utf-8"))


class R:
    def __init__(self, sid, name, **values):
        self.sid, self.name, self.type_name = sid, name, "RACE"
        self.values = dict(values)
        self.refs = {}


class C:
    def __init__(self, races):
        self.M = {r.sid: r for r in races}
        self._r = list(races)

    def all(self, tname):
        return [r for r in self._r if r.type_name == tname]


def test_children_names_and_sid():
    names = ["Young Shek", "Shek (Teen)", "Greenlander (Teen)", "Hive Prince Juvenille", "Hive Worker Juvenile", "Shek Child", "Fishman Hatchling",
             "Cannibal Child", "Luna Child"]
    adults = ["Shek", "Greenlander", "Hive Prince", "Cannibal", "Shek (Younger Sister)", "Skeleton", "Tweenie Guard"]
    rs = [R("%d-x.mod" % i, n) for i, n in enumerate(names + adults)]
    rs.append(R("10-Young_Shek.mod", "Shek of the Hub"))   # named by sid, the name alone would pass
    rs.append(R("1535659-Add More Animals.mod", "Land Bat (Shokunin's Kid)"))   # race_keep
    rs += [R(x, "Soul " + x) for g in FIX["race_unlink"]["groups"].values() for x in g.get("races", []) if x != "10-Young_Shek.mod"]
    got = fix.forbidden_races(C(rs), FIX["race_unlink"])
    for i, n in enumerate(names):
        assert ("%d-x.mod" % i) in got, n
    for i, n in enumerate(adults):
        assert ("%d-x.mod" % (len(names) + i)) not in got, n
    assert got["10-Young_Shek.mod"] == "children"
    assert "1535659-Add More Animals.mod" not in got


def test_rules_name_young_shek():
    G = FIX["race_unlink"]["groups"]["children"]
    assert "10-Young_Shek.mod" in G["races"]


def test_playable_left_fails_on_planted_race():
    young = R("10-Young_Shek.mod", "Young Shek", playable=True)
    other = R("2-x.mod", "Other", playable=True)
    M = {young.sid: young, other.sid: other}
    assert fix.playable_left(M, {}, {young.sid}) == ["10-Young_Shek.mod Young Shek"]   # nobody switched it off
    off = R("10-Young_Shek.mod", "Young Shek", playable=False)
    assert fix.playable_left(M, {young.sid: off}, {young.sid}) == []                      # this stream switched it off
    assert fix.playable_left(M, {}, set()) == []


if __name__ == "__main__":
    fails = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            try:
                f()
                print("ok  ", k)
            except AssertionError as e:
                fails += 1
                print("FAIL", k, e)
    sys.exit(1 if fails else 0)
