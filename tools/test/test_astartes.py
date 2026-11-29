"""tools/streams/astartes.py (rules/streams/fix.json astartes): the human race conditions admit the Astartes (a sibling line of
their own and an opposite condition keep a race out), the wary barks never come from a player's or hired character, the street
checks get an Astartes copy, fixed sids, determinism, switch. Synthetic world, no game files.
python -I -X utf8 tools/test/test_astartes.py"""
import collections
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import astartes  # noqa: E402
import kmod  # noqa: E402
from kmod import Ref  # noqa: E402

R = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["astartes"]
H, (ELITE, LOST, SPECIAL) = R["human"], R["races"]
ALL = {ELITE, LOST, SPECIAL}
GUARD = R["wary"]["roles"]["guard"]["packages"][0]
CHECK = "795300-KMM_Fix.mod"


class World:
    def __init__(self):
        self.M, self.late, self.origin, self.late_items = {}, [], {}, {}
        for sid in [H] + R["races"]:
            self.add("RACE", sid)
        for spec in R["wary"]["roles"].values():
            for p in spec["packages"]:
                self.add("DIALOGUE_PACKAGE", p)
        self.add("DIALOGUE", "talk", {"lines": ["plain", "own", "shop", "away"]})
        self.add("DIALOGUE_LINE", "plain", {"my race": [H]})
        self.add("DIALOGUE_LINE", "own", {"my subrace": [ELITE]})
        self.add("DIALOGUE_LINE", "shop", {"target race": [H], "lines": ["not"]})
        self.add("DIALOGUE_LINE", "away", {"no target race": [H]})
        self.add("DIALOGUE_LINE", "not", {"target race": [H], "no target race": [LOST]})

    def add(self, tname, sid, refs=None):
        self.M[sid] = kmod.Item(kmod.type_code(tname), 0, sid, sid, kmod.CHANGE_NEW | (1 << 4), {},
                                {c: [Ref(t, 0, 0, 0) for t in v] for c, v in (refs or {}).items()})

    def in_game(self, sid):
        return True


class Stream:
    def __init__(self, ctx):
        self.ctx, self.report, self.late_sids = ctx, collections.Counter(), set()
        self.mb = kmod.ModBuilder("KMM_Fix.mod", ctx.M)

    def new(self, *a, **k):
        return self.mb.new(*a, **k)

    def add_refs(self, sid, cat, refs):
        self.mb.change(sid, set_refs={cat: refs})


def run(rules=R):
    w = World()
    s = Stream(w)
    s.new("DIALOGUE", "KMM street check: guard", sid=CHECK, values={"tag": "KMM_Street", "chance temporary": 5.0},
          refs={"lines": [Ref("plain", 0, 0, 0)]})
    s.add_refs(GUARD, "dialogs", [Ref(CHECK, 3, 0, 0)])
    astartes.apply(w, s, rules)
    return w, s


def targets(s, sid, cat):
    it = s.mb.items.get(sid)
    return {r.target for r in it.refs.get(cat, [])} if it else set()


def test_union_sibling_and_opposite():
    w, s = run()
    assert targets(s, "plain", "my race") == {LOST, SPECIAL}, "the sibling's own Elite line keeps Elite out"
    assert targets(s, "shop", "target race") == ALL and targets(s, "away", "no target race") == ALL
    assert targets(s, "not", "target race") == {ELITE, SPECIAL}
    assert not targets(s, "own", "my subrace")
    assert s.report["astartes_union_skip_sibling"] == 1 and s.report["astartes_union_skip_opposite"] > 0


def test_wary_street_sids():
    w, s = run()
    items = s.mb.items
    new = [i for i in items.values() if i.change == kmod.CHANGE_NEW and i.sid != CHECK]
    assert new and all(796000 <= int(i.sid.split("-")[0]) <= 796999 for i in new) and s.mb.last_id == 0
    barks = [i for i in new if i.name.startswith("KMM wary") and i.type_name == "DIALOGUE"]
    assert len(barks) == len(R["wary"]["roles"])
    for d in barks:
        conds = {(items[r.target].values["condition name"], items[r.target].values["who"], r.v0) for r in d.refs["conditions"]}
        assert {(36, 0, 0), (78, 0, 0)} <= conds and {r.target for r in d.refs["target race"]} == ALL
        assert all(not items[r.target].refs.get("effects") for r in d.refs["lines"])
    extra = [i for i in new if i.name.startswith("KMM street check, Astartes")]
    assert len(extra) == 1 and extra[0].sid in targets(s, GUARD, "dialogs")
    assert extra[0].values["chance temporary"] == R["street"]["chance"] and extra[0].refs["lines"][0].target == "plain"


def test_deterministic_and_switch():
    def dump(s):
        return repr([(i.sid, sorted(i.values.items()), sorted((c, [r.target for r in v]) for c, v in i.refs.items()))
                     for i in s.mb.items.values()])
    assert dump(run()[1]) == dump(run()[1])
    assert run(dict(R, enabled=False))[1].report == {"astartes_off": 1}


if __name__ == "__main__":
    for name, f in sorted(globals().items()):
        if name.startswith("test_"):
            f()
    print("OK test_astartes")
