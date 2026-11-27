"""Brains (rules/streams/behavior.json): existing tasks are referenced by guard, roaming and trader packages; switches hold,
the player's packages stay untouched, two runs give the same bytes.
python -I -X utf8 tools/test/test_behavior_brains.py"""
import copy
import json
import os
import sys
from collections import Counter
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "streams"))
sys.path.insert(0, os.path.join(HERE, ".."))
import behavior  # noqa: E402
import kmod  # noqa: E402
from kmod import Ref  # noqa: E402

PLAYER = "204-gamedata.base"


def _rules():
    with open(os.path.join(HERE, "..", "..", "rules", "streams", "behavior.json"), encoding="utf-8") as fh:
        return json.load(fh)["brains"]


def _world(rules):
    """Every listed package with a fight goal (weight 4) and a Medic goal (weight 9), used by one squad with a skeleton."""
    M = {}

    def add(kind, sid, values=None, refs=None):
        M[sid] = kmod.Item(kmod.type_code(kind), 0, sid, sid, 0, dict(values or {}), refs or {})

    engine = {"5025162": 105, "5025161": 148, "5025163": 74, "4999586": 57}
    add("AI_TASK", "medic", {"enum": 58})
    add("AI_TASK", "fight", {"enum": 16})
    for spec in rules["items"].values():
        for g in spec["grants"]:
            add("AI_TASK", g["task"], {"enum": engine[g["task"].split("-")[0]]})
            for sid, _ in g["packages"]:
                add("AI_PACKAGE", sid, refs={c: [Ref("fight", 0, 24, 4), Ref("medic", 0, 24, 9)]
                                             for c in ("Leader AI Goals", "Squad AI Goals")})
    add("RACE", "bot", {"is robot": True, "playable": True})
    add("FACTION", "town")
    add("FACTION", PLAYER)
    add("CHARACTER", "man", refs={"race": [Ref("bot")]})
    for i, sid in enumerate(sorted(s for s, it in M.items() if it.type_name == "AI_PACKAGE")):
        add("SQUAD_TEMPLATE", "q%d" % i, refs={"AI packages": [Ref(sid)], "faction": [Ref("town")], "squad": [Ref("man", 1)]})
    return M


def _run(M, rules):
    def find(tname, _name, sid):
        assert M[sid].type_name == tname
        return M[sid]

    ctx = SimpleNamespace(M=M, find=find, all=lambda t: [i for i in M.values() if i.type_name == t])
    mb = kmod.ModBuilder("KMM_Behavior.mod", M)
    s = SimpleNamespace(mb=mb, report=Counter(), change=mb.change)
    behavior.brains(ctx, s, rules)
    return kmod.ModFile(kmod.FILE_MOD17, mb.header, 0, list(mb.items.values()))


def _added(m):
    return {(it.sid, cat, r.target): (r.v0, r.v1, r.v2) for it in m.items for cat, rs in it.refs.items() for r in rs}


def test_tasks_are_referenced_below_the_fight_goals():
    rules = _rules()
    assert isinstance(rules["enabled"], bool)
    m = _run(_world(rules), rules)
    got = _added(m)
    assert all(it.change != kmod.CHANGE_NEW for it in m.items)
    for spec in rules["items"].values():
        for g in spec["grants"]:
            cat = "Leader AI Goals" if "Leader AI Goals" in g["categories"] else "Squad AI Goals"
            for sid, _name in g["packages"]:
                assert got[(sid, cat, g["task"])] == (0, 24, 3)
    assert not [k for k in got if k[1] in ("Squad2 AI Goals", "Slave AI Goals")]
    assert kmod.write(m) == kmod.write(_run(_world(rules), rules))


def test_switches_player_robots_and_inheritance():
    rules = _rules()
    off = copy.deepcopy(rules)
    for spec in off["items"].values():
        spec["enabled"] = False
    assert not _run(_world(rules), off).items
    for name in rules["items"]:
        one = copy.deepcopy(off)
        one["items"][name]["enabled"] = True
        tasks = {g["task"] for g in rules["items"][name]["grants"]}
        assert {k[2] for k in _added(_run(_world(rules), one))} == tasks
    M = _world(rules)
    for q in [i for i in M.values() if i.type_name == "SQUAD_TEMPLATE"]:
        q.refs["faction"] = [Ref(PLAYER)]
    assert not _run(M, rules).items
    M = _world(rules)
    M["bot"].values["is robot"] = False
    repair = {g["task"] for g in rules["items"]["skeleton_repair"]["grants"]}
    assert not repair & {k[2] for k in _added(_run(M, rules))}
    M = _world(rules)
    g = rules["items"]["downed_pickup"]["grants"][0]
    parent, child = g["packages"][0][0], g["packages"][1][0]
    M[child].refs["inherits from"] = [Ref(parent)]
    got = _added(_run(M, rules))
    assert (parent, "Squad AI Goals", g["task"]) in got and (child, "Squad AI Goals", g["task"]) not in got


if __name__ == "__main__":
    test_tasks_are_referenced_below_the_fight_goals()
    test_switches_player_robots_and_inheritance()
    print("ok")
