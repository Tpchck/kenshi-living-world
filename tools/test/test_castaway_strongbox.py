"""T-014 step 3: the Castaway strongbox (money split, contraband of the United Cities) and the recovery party (small, later)."""
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import kmod  # noqa: E402


def _fix():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))


def test_strongbox_rules_keep_the_total():
    fix = _fix()
    st, B = fix["survival_start"], fix["castaway_world"]["strongbox"]
    assert 45000 <= st["money"] + B["value"] <= 55000
    assert 10000 <= st["money"] < 50000, "part of the cats stays money"
    assert B["carrier"] in [m["char_name"] for m in st["members"]]
    assert B["weight_kg"] >= 10, "the weight must be felt"
    assert len(B["cultures"]) >= 2


def test_recovery_party_is_small_weaker_and_far():
    fix = _fix()
    C, R = fix["castaway_world"]["recovery"], fix["castaway_world"]["raid"]
    top = 1 + C["members"][1]
    assert top <= 4 and C["num_forces"] <= 4
    assert top < R["num_forces"], "smaller than the Dust Bandit raid"
    assert C["guard"]["combat"] <= 30 and C["sergeant"]["combat"] <= 40, "below the Samurai Police 50"
    assert C["guard"]["armour_grade"] <= 1 and C["sergeant"]["armour_grade"] <= 2
    assert C["range"][0] >= 3000, "the trigger is away from the start shore (nearest UC town ~35 km)"
    assert C["repeat_days"] >= 999, "one party in effect, no loop"
    assert C["chance_per_day"] <= R["chance_per_day"] * 2


def test_strongbox_built_records():
    mod_path = os.path.join(ROOT, "build", "KMM_Fix", "KMM_Fix.mod")
    if not os.path.isfile(mod_path):
        return
    m = kmod.read(mod_path, strict=False)
    items = {it.sid: it for it in m.items}
    box = next((it for it in m.items if it.type_name == "ITEM" and it.name == "Magistrate's Strongbox"), None)
    if box is None:
        return   # a build made before this step
    fix = _fix()
    assert box.values["value"] == fix["castaway_world"]["strongbox"]["value"]
    hand = next(it for it in m.items if it.type_name == "CHARACTER" and it.name == "Castaway old hand")
    assert any(r.target == box.sid for r in hand.refs.get("inventory", []))
    cult = [it for it in m.items if it.type_name == "ITEMS_CULTURE" and any(r.target == box.sid for r in it.refs.get("illegal goods", []))]
    assert len(cult) >= 2
    camp = next(it for it in m.items if it.type_name == "FACTION_CAMPAIGN" and it.name == fix["castaway_world"]["recovery"]["name"])
    assert camp.values["target characters"] is True and camp.values["territorial triggers"] is True
    assert any(r.target in items for r in camp.refs["world state"]), "same Castaway world state as the raid"


if __name__ == "__main__":   # verify_all runs test files as scripts: hand the test_ functions to pytest
    import sys as _sys
    import pytest as _pytest
    _sys.exit(_pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
