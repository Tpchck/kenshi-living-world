"""fix.race_part_health and fix.race_editor: part health, hidden races lose `playable` and nothing else, start races, switches,
determinism. Stubs, no game, no files written.
python -I -X utf8 tools/test/test_race_rules.py"""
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

RULES = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
HEALTH, EDITOR = RULES["race_part_health"], RULES["race_editor"]
ELITE = "401-TEXT TEXTURE.mod"
CAT = "combat anatomy"
KEPT = {"17-gamedata.quack": "Greenlander", "18019-gamedata.base": "Scorchlander", "5276-chareditor.mod": "Shek",
        "5346-stick_people.mod": "Hive Prince", "18961-gamedata.base": "Hive Soldier Drone", "18960-gamedata.base": "Hive Worker Drone",
        "17946-stick_people.mod": "Skeleton", ELITE: "Astartes (Elite)", "139-TEXT TEXTURE.mod": "Astartes (The Lost)",
        "39-Leviathan Ronin (Reloaded).mod": "Enforcer", "2758672-Skeleton KLR-M.mod": "Skeleton KLR-M MKIII"}


def item(tname, sid, name, values=None, refs=None):
    return Item(kmod.type_code(tname), 0, name, sid, kmod.CHANGE_NEW, dict(values or {}), refs or {})


class Ctx:
    def __init__(self, starts=()):
        items = [item("RACE", x["sid"], x["name"], {"playable": True}) for x in EDITOR["hide"]]
        for sid, name in KEPT.items():
            refs = {CAT: [Ref("head", 70, 200, 0), Ref("chest", 90, 250, 0)]} if sid in (ELITE, "139-TEXT TEXTURE.mod") else None
            items.append(item("RACE", sid, name, {"playable": True}, refs))
        for sid, values, race in starts:
            items.append(item("NEW_GAME_STARTOFF", sid, sid, values, {"force race": [Ref(race, 0, 0, 0)]}))
        self.M = {}
        kmod.apply(self.M, ModFile(items=items))
        self.ghost, self.removed = {"ghost-start"}, set()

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


def run(health=HEALTH, editor=EDITOR, starts=()):
    ctx = Ctx(starts)
    s = Stream(ctx)
    fix.race_part_health(ctx, s, health)
    fix.race_editor(ctx, s, editor)
    return ctx, s


def playable(s, sid):
    return s.mb.resolve(sid).values["playable"]


def dump(s):
    return repr([(i.sid, sorted(i.values.items()), sorted((c, [(r.target, r.v0, r.v1, r.v2) for r in v]) for c, v in i.refs.items()))
                 for i in s.mb.items.values()])


def fails(**k):
    try:
        run(**k)
    except RuntimeError:
        return True
    return False


def test_elite_part_health_only():
    ctx, s = run()
    assert HEALTH["enabled"] and list(HEALTH["races"]) == [ELITE] and HEALTH["races"][ELITE]["factor"] == 1.5
    assert {r.target: (r.v0, r.v1) for r in s.mb.resolve(ELITE).refs[CAT]} == {"head": (70, 300), "chest": (90, 375)}
    assert CAT not in s.mb.items.get("139-TEXT TEXTURE.mod", item("RACE", "x", "x")).refs
    assert ctx.M[ELITE].refs[CAT][0].v1 == 200   # the view is not edited in place


def test_hidden_lose_playable_and_nothing_else():
    ctx, s = run()
    hidden = {x["sid"] for x in EDITOR["hide"]}
    assert EDITOR["enabled"] and len(hidden) == len(EDITOR["hide"]) and all(x["why"] for x in EDITOR["hide"])
    assert not hidden & set(KEPT)
    assert all(playable(s, sid) is False for sid in hidden)
    assert all(playable(s, sid) is True for sid in KEPT)
    for sid in hidden:
        it = s.mb.items[sid]
        assert it.change != kmod.CHANGE_NEW and it.values == {"playable": False} and not it.refs
    assert set(s.mb.items) == hidden | {ELITE}


def test_start_races():
    gone = EDITOR["hide"][0]["sid"]
    assert fails(starts=[("shown", {}, gone)])
    _, s = run(starts=[("old", {"REMOVED": True}, gone), ("ghost-start", {}, gone), ("shown", {}, "17-gamedata.quack")])
    assert playable(s, gone) is False and playable(s, "17-gamedata.quack") is True


def test_switches():
    off = dict(EDITOR, enabled=False)
    _, s = run(editor=off)
    assert set(s.mb.items) == {ELITE}
    _, s = run(health=dict(HEALTH, enabled=False))
    assert ELITE not in s.mb.items and s.mb.items
    _, s = run(health=dict(HEALTH, enabled=False), editor=off)
    assert not s.mb.items


def test_deterministic_and_wrong_name_fails():
    assert dump(run()[1]) == dump(run()[1])
    bad = copy.deepcopy(EDITOR)
    bad["hide"][0]["name"] = "Someone else"
    assert fails(editor=bad)


if __name__ == "__main__":
    for name, f in sorted(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
