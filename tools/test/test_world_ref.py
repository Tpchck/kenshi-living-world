"""tools/world_ref.py: the reference keeps its shape and its cards say who owns and roams where.
A stub world checks build() and query(); the built data/world_ref.json, when present, must hold the known facts of the start."""
import json
import os
import sys
import types

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import kmod  # noqa: E402
from kmod import Ref  # noqa: E402
import world_ref  # noqa: E402


def _it(t, sid, name, values=None, refs=None):
    it = kmod.Item(kmod.type_code(t), 0, name, sid, 0, dict(values or {}), dict(refs or {}), [])
    return it


def _world():
    M = {}
    for it in (
        _it("FACTION", "1-a.mod", "Diggers", refs={"relations": [Ref("2-a.mod", 80, 0, 0), Ref("3-a.mod", -90, 0, 0)],
                                                   "campaigns": [Ref("9-a.mod", 0, 0, 0)]}),
        _it("FACTION", "2-a.mod", "Traders"),
        _it("FACTION", "3-a.mod", "Raiders"),
        _it("FACTION_CAMPAIGN", "9-a.mod", "Dig raid"),
        _it("SQUAD_TEMPLATE", "5-a.mod", "Raider band", refs={"faction": [Ref("3-a.mod", 0, 0, 0)]}),
        _it("SQUAD_TEMPLATE", "6-a.mod", "Bar folk"),
        _it("TOWN", "10-a.mod", "Hole", {"type": 2}, {"faction": [Ref("1-a.mod", 0, 0, 0)], "bar squads": [Ref("6-a.mod", 1, 100, 0)]}),
        _it("TOWN", "11-a.mod", "Market", {"type": 2}, {"faction": [Ref("2-a.mod", 0, 0, 0)]}),
        _it("TOWN", "12-a.mod", "Gone town", {"type": 2, "REMOVED": True}),
        _it("BIOME_GROUP", "20-a.mod", "Dust", refs={"homeless spawns": [Ref("5-a.mod", 30, 0, 0)]}),
        _it("NEW_GAME_STARTOFF", "30-a.mod", "Start", {"force start pos": True, "start pos X": 100, "start pos Z": 0,
                                                       "money": 5, "description": "Go."}),
    ):
        M[it.sid] = it
    ctx = types.SimpleNamespace(M=M, in_game=lambda sid: True, ghost=set(), removed=set(),
                                all=lambda t: [x for x in M.values() if x.type_name == t])
    rm = types.SimpleNamespace(at=lambda x, z: M["20-a.mod"])
    regions = {"Dust": {"sid": "20-a.mod", "owners": ["Diggers"], "present": [{"faction": "Raiders", "share": 1.0}], "nests": [],
                        "towns": [{"name": "Hole"}, {"name": "Market"}]}}
    pos = {"10-a.mod": (0, 0), "11-a.mod": (3000, 4000), "12-a.mod": (1, 1)}
    return world_ref.build(ctx, pos, rm, regions)


def test_build_and_cards():
    ref = _world()
    assert set(ref) >= {"towns", "factions", "regions", "starts"}
    assert "12-a.mod" not in ref["towns"], "a REMOVED town is not in the world"
    hole = ref["towns"]["10-a.mod"]
    assert hole["owner"] == "Diggers" and hole["region"] == "Dust" and hole["bar"] == ["Bar folk"]
    d = ref["factions"]["Diggers"]
    assert d["allies"] == ["Traders"] and d["enemies"] == ["Raiders"] and d["campaigns"] == ["Dig raid"] and d["towns"] == ["Hole"]
    assert ref["factions"]["Raiders"]["roams"] == [["Dust", 1.0]]
    assert ref["regions"]["Dust"]["spawns"][0]["squad"] == "Raider band" and ref["regions"]["Dust"]["spawns"][0]["faction"] == "Raiders"
    assert ref["starts"]["Start"]["region"] == "Dust"
    card = "\n".join(world_ref.query(ref, "hole"))
    assert "owner Diggers" in card and "Market (Traders, 5.0 km)" in card and "Raider band [Raiders]" in card
    assert world_ref.query(ref, "nowhere") == ["nothing named like 'nowhere'"]


def test_built_reference_knows_the_start():
    if not os.path.isfile(world_ref.OUT):
        return
    ref = json.load(open(world_ref.OUT, encoding="utf-8"))
    lagoon = ref["towns"].get("1082-gamedata.base")
    assert lagoon and lagoon["owner"] == "Tech Hunters" and lagoon["region"] == "Flats Lagoon"
    assert ref["factions"]["Tech Hunters"]["capital"] in (None, "Flats Lagoon")
    if "Castaway" in ref["starts"]:
        assert ref["starts"]["Castaway"]["region"] == "Stobe's Gamble"


if __name__ == "__main__":
    test_build_and_cards()
    test_built_reference_knows_the_start()
    print("test_world_ref: OK")
