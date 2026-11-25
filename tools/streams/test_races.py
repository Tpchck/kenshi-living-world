"""Race rules (T-012): children out, vanilla race by first loader, bases, slot lists, monsters. Stubs, no game, no files written.
python -I -X utf8 tools/streams/test_races.py"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import fix  # noqa: E402
import races  # noqa: E402
import _shared  # noqa: E402
from kmod import Ref  # noqa: E402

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


class W(C):
    """World stub: races with origins, characters that use them."""

    def __init__(self, rs, origin, chars=()):
        super().__init__(rs)
        self.origin = origin
        self.van = [("gamedata.base", None, None), ("rebirth.mod", None, None)]
        self.M.update({c.sid: c for c in chars})

    def in_game(self, sid):
        return True


class Ch:
    def __init__(self, sid, race):
        self.sid, self.name, self.type_name, self.values = sid, sid, "CHARACTER", {}
        self.refs = {"race": [Ref(race, 0, 0, 0)]}


def _world():
    rs = [R("17-gamedata.quack", "Greenlander", male_mesh=1), R("5276-chareditor.mod", "Shek"), R("5346-stick_people.mod", "Hive Prince"),
          R("57770-Newwworld.mod", "Hive Prince South Hive"), R("9-Dark.mod", "Dark Hive Prince"), R("8-Mod.mod", "Astartes Fan"),
          R("43675-rebirth.mod", "Whistler")]
    for r in rs:
        r.values["male mesh"] = {"Greenlander": "a/human.mesh", "Astartes Fan": "A/Human.mesh", "Shek": "a/bone.mesh"}.get(r.name, "a/hive.mesh")
    origin = {"17-gamedata.quack": "gamedata.base", "5276-chareditor.mod": "gamedata.base", "5346-stick_people.mod": "gamedata.base",
              "57770-Newwworld.mod": "gamedata.base", "9-Dark.mod": "Dark.mod", "8-Mod.mod": "Mod.mod", "43675-rebirth.mod": "Pack.mod"}
    chars = [Ch("c1", "9-Dark.mod"), Ch("c2", "8-Mod.mod"), Ch("c3", "43675-rebirth.mod")]
    return W(rs, origin, chars)


def test_vanilla_by_first_loader_not_suffix():
    w = _world()
    assert _shared.is_vanilla(w, "17-gamedata.quack")        # suffix says mod, the first loader is gamedata.base
    assert _shared.is_vanilla(w, "5276-chareditor.mod")
    assert not _shared.is_vanilla(w, "43675-rebirth.mod")    # suffix says rebirth, a mod pack made it
    assert not _shared.is_vanilla(w, "9-Dark.mod")


def test_bases_for_odd_suffix_races():
    w = _world()
    RL = {"exclude_rx": "zzz", "base_by_name": []}
    base = races.link_bases(w, RL)
    assert base["8-Mod.mod"] == "17-gamedata.quack"          # human mesh -> Greenlander (suffix .quack)
    assert base["9-Dark.mod"] == "5346-stick_people.mod"     # not the South Hive variant: fewest extra words
    assert "17-gamedata.quack" not in base and "5346-stick_people.mod" not in base


def test_pick_base_prefers_close_name():
    cs = [R("2-x", "Hive Prince South Hive", playable=False), R("1-x", "Hive Prince", playable=True)]
    assert races.pick_base("Dark Hive Prince", cs).sid == "1-x"
    assert races.pick_base("Greenlander Soul", [R("1-a", "Shek"), R("2-a", "Greenlander")]).sid == "2-a"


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
