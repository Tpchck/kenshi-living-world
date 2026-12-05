"""Brains (rules/streams/behavior.json): existing tasks are referenced by guard, roaming and trader packages; civilians react to
an assault, listed factions march, the shelter package picks up the fallen; switches hold,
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
sys.path.insert(0, os.path.join(HERE, "..", "build"))
import behavior  # noqa: E402
import kmm_build  # noqa: E402
import kmod  # noqa: E402
from kmod import Ref  # noqa: E402

PLAYER = "204-gamedata.base"
SHELTER = "shelterpkg"


def _grants(rules):
    return [spec for spec in rules["items"].values() if "grants" in spec]


def _rules():
    with open(os.path.join(HERE, "..", "..", "rules", "streams", "behavior.json"), encoding="utf-8") as fh:
        b = json.load(fh)["brains"]
    for item in b["items"].values():   # the items are tested switched on; the shipped switches are a rollout choice
        item["enabled"] = True
    return b


def _world(rules):
    """Every listed package with a fight goal (weight 4) and a Medic goal (weight 9), used by one squad with a skeleton."""
    M = {}

    def add(kind, sid, values=None, refs=None):
        M[sid] = kmod.Item(kmod.type_code(kind), 0, sid, sid, 0, dict(values or {}), refs or {})

    engine = {"5025162": 105, "5025161": 148, "5025163": 74, "4999586": 57, "5006": 176}
    add("AI_TASK", "medic", {"enum": 58})
    add("AI_TASK", "fight", {"enum": 16})
    for spec in _grants(rules):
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
    witness, march = rules["items"]["civil_witness"], rules["items"]["formation"]
    add("DIALOGUE_PACKAGE", witness["base_package"][0])
    for p in witness["packages"]:
        add("DIALOGUE", p["dialog"][0])
        for sid, _ in p["characters"]:
            add("CHARACTER", sid)
            add("SQUAD_TEMPLATE", "w:" + sid, refs={"leader": [Ref(sid, 1)], "faction": [Ref("town")]})
    add("TOWN", "place", refs={"residents": [Ref(s) for s in M if s.startswith("w:")]})
    for sid, _ in march["factions"]:
        add("FACTION", sid, {"squad formation": 0})
    return M


def _run(M, rules, shelter=True):
    def find(tname, _name, sid):
        assert M[sid].type_name == tname
        return M[sid]

    ctx = SimpleNamespace(M=M, find=find, all=lambda t: [i for i in M.values() if i.type_name == t])
    mb = kmod.ModBuilder("KMM_Behavior.mod", M)
    s = kmm_build.Stream.__new__(kmm_build.Stream)
    s.ctx, s.mb, s.report, s.new, s.change = ctx, mb, Counter(), mb.new, mb.change
    if shelter:   # as in the build: the shelter package is a new record of this stream, not yet in ctx.M
        mb.new("AI_PACKAGE", "shelter", sid=SHELTER, refs={"Squad AI Goals": [Ref("medic", 0, 24, 0)]})
        s.report["shelter_package"] = SHELTER
    behavior.brains(ctx, s, rules)
    return kmod.ModFile(kmod.FILE_MOD17, mb.header, 0, list(mb.items.values()))


def _added(m):
    return {(it.sid, cat, r.target): (r.v0, r.v1, r.v2) for it in m.items for cat, rs in it.refs.items() for r in rs}


def test_tasks_are_referenced_below_the_fight_goals():
    rules = _rules()
    assert isinstance(rules["enabled"], bool)
    m = _run(_world(rules), rules)
    got = {k: v for k, v in _added(m).items() if k[0] != SHELTER}
    new = [it for it in m.items if it.change == kmod.CHANGE_NEW and it.sid != SHELTER]
    assert [it.type_name for it in new] == ["DIALOGUE_PACKAGE"] * len(rules["items"]["civil_witness"]["packages"])
    for spec in _grants(rules):
        for g in spec["grants"]:
            cat = "Leader AI Goals" if "Leader AI Goals" in g["categories"] else "Squad AI Goals"
            for sid, _name in g["packages"]:
                assert got[(sid, cat, g["task"])] == ((0, 23, 3) if g.get("value") else (0, 24, 3))   # the mock fight goal weighs 4
    assert not [k for k in got if k[1] in ("Squad2 AI Goals", "Slave AI Goals")]
    assert kmod.write(m) == kmod.write(_run(_world(rules), rules))


def test_switches_player_robots_and_inheritance():
    rules = _rules()
    off = copy.deepcopy(rules)
    for spec in off["items"].values():
        spec["enabled"] = False
    assert not _run(_world(rules), off, shelter=False).items
    for name in [n for n, spec in rules["items"].items() if "grants" in spec]:
        one = copy.deepcopy(off)
        one["items"][name]["enabled"] = True
        tasks = {g["task"] for g in rules["items"][name]["grants"]}
        assert {k[2] for k in _added(_run(_world(rules), one, shelter=False))} == tasks
    M = _world(rules)
    for q in [i for i in M.values() if i.type_name == "SQUAD_TEMPLATE"]:
        q.refs["faction"] = [Ref(PLAYER)]
    grants = copy.deepcopy(rules)
    grants["items"] = {n: spec for n, spec in grants["items"].items() if "grants" in spec}
    assert not _run(M, grants, shelter=False).items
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


def test_witness_formation_and_shelter_pickup():
    rules = _rules()
    witness, march, pickup = (rules["items"][n] for n in ("civil_witness", "formation", "retreat_pickup"))
    m = _run(_world(rules), rules)
    items = {it.sid: it for it in m.items}
    for p in witness["packages"]:
        (pkg,) = [it for it in m.items if it.name == p["name"]]
        assert [(r.target, r.v0) for r in pkg.refs["dialogs"]] == [(p["dialog"][0], 41)]
        assert [r.target for r in pkg.refs["inheritsFrom"]] == [witness["base_package"][0]]
        for sid, _ in p["characters"]:
            assert [r.target for r in items[sid].refs["dialogue package"]] == [pkg.sid]
    for sid, _ in march["factions"]:
        assert items[sid].values["squad formation"] == 2
    assert [(r.target, r.v0, r.v1, r.v2) for r in items[SHELTER].refs["Squad AI Goals"]] == [("medic", 0, 24, 0), (pickup["task"], 0, 24, 0)]
    assert "Leads to" not in items[SHELTER].refs
    assert SHELTER not in {it.sid for it in _run(_world(rules), rules, shelter=False).items}
    M = _world(rules)
    first = [sid for sid, _ in witness["packages"][0]["characters"]]
    M[first[0]].values["unique"] = True
    M["w:" + first[1]].refs["faction"] = [Ref(PLAYER)]
    M["w:" + first[2]].refs["dialog leader"] = [Ref(witness["base_package"][0])]
    M["reacting"] = kmod.Item(kmod.type_code("DIALOGUE_PACKAGE"), 0, "reacting", "reacting", 0, {},
                              {"dialogs": [Ref(witness["packages"][0]["dialog"][0], 41)]})
    M[first[3]].refs["dialogue package"] = [Ref("reacting")]
    got = {it.sid for it in _run(M, rules).items}
    assert not got & set(first[:4]) and first[4] in got


if __name__ == "__main__":
    test_tasks_are_referenced_below_the_fight_goals()
    test_switches_player_robots_and_inheritance()
    test_witness_formation_and_shelter_pickup()
    print("ok")
