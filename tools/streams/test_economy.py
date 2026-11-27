import os as _os
import sys as _sys

_HERE = _os.path.dirname(_os.path.abspath(__file__))
_sys.path[:0] = [_HERE, _os.path.join(_HERE, "..")]   # run as a script by verify_all: streams and tools importable
import collections
import json
from types import SimpleNamespace

import economy
from kmod import Ref


def _run_relic_buyers(tmp_path, hq_refs, monkeypatch, relic_type="ITEM", extra_rules=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "data").mkdir()
    (tmp_path / "rules").mkdir()
    (tmp_path / "data" / "catalog.json").write_text(
        json.dumps({"items": [{"sid": "relic-item", "arms": "RELIC"}]}), encoding="utf-8")
    (tmp_path / "rules" / "conductor_world.json").write_text(json.dumps({
        "factions": {
            "wh": {"name": "WH Faction", "relic": "hunt_chaos", "capital": "hq-town"},
            "hunters": {"name": "Tech Hunters", "relic": None, "capital": "hq-town"},
        }
    }), encoding="utf-8")
    monkeypatch.setattr(economy, "KMM_ROOT", str(tmp_path))
    cultures = {
        "wh-culture": SimpleNamespace(sid="wh-culture", type_name="ITEMS_CULTURE",
                                       refs={"trade prices": [Ref("relic-item", 100, 0, 0)]}),
        "hq-culture": SimpleNamespace(sid="hq-culture", type_name="ITEMS_CULTURE", refs={}),
        "fallback-culture": SimpleNamespace(sid="fallback-culture", type_name="ITEMS_CULTURE", refs={}),
    }
    factions = [
        SimpleNamespace(name="WH Faction", refs={"trade culture": [Ref("wh-culture")]}),
        SimpleNamespace(name="Tech Hunters", refs={"trade culture": [Ref("fallback-culture")]}),
    ]
    hq_town = SimpleNamespace(sid="hq-town", type_name="TOWN", refs={"trade culture": hq_refs})
    relic = SimpleNamespace(sid="relic-item", type_name=relic_type, refs={})
    lawless = SimpleNamespace(sid="lawless-culture", name="lawless", type_name="ITEMS_CULTURE", refs={})
    rare = SimpleNamespace(sid="rare-item", type_name="ITEM", refs={})
    ctx = SimpleNamespace(M={**cultures, "lawless-culture": lawless, "hq-town": hq_town, "relic-item": relic, "rare-item": rare},
                          all=lambda type_name: factions if type_name == "FACTION" else [lawless] if type_name == "ITEMS_CULTURE" else [],
                          in_game=lambda sid: True)

    class Stream:
        def __init__(self):
            self.report = collections.Counter()
            self.changes = {}

        def change(self, sid, **kwargs):
            self.changes[sid] = kwargs

    stream = Stream()
    economy._relic_buyers(ctx, stream, {"relic_buyers": {
        "enabled": True,
        "premium_pct": 200,
        "conductor_relic_tags": ["hunt_chaos"],
        "hq_faction": "Tech Hunters",
        **(extra_rules or {}),
    }})
    return stream.changes


def test_relic_buyers_update_wh_and_hq_cultures_only(tmp_path, monkeypatch):
    changes = _run_relic_buyers(tmp_path, [Ref("hq-culture")], monkeypatch)
    assert set(changes) == {"wh-culture", "hq-culture"}
    assert changes["wh-culture"]["del_refs"] == {"trade prices": ["relic-item"]}
    assert changes["wh-culture"]["set_refs"]["trade prices"][0].v0 == 200
    assert changes["hq-culture"]["set_refs"]["trade prices"][0].target == "relic-item"


def test_relic_buyers_fall_back_to_hq_faction_culture(tmp_path, monkeypatch):
    changes = _run_relic_buyers(tmp_path, [], monkeypatch)
    assert "fallback-culture" in changes
    assert "hq-culture" not in changes


def test_relic_buyers_skip_armour_and_weapon_records(tmp_path, monkeypatch):
    # fcs.def allows only ITEM targets in ITEMS_CULTURE trade prices
    for kind in ("ARMOUR", "WEAPON"):
        assert _run_relic_buyers(tmp_path / kind.lower(), [Ref("hq-culture")], monkeypatch, kind) == {}


def test_relic_buyers_price_rare_items_for_named_cultures(tmp_path, monkeypatch):
    # an ARMOUR-only RELIC catalog still gets prices through rare_items, in the named culture too
    changes = _run_relic_buyers(tmp_path, [Ref("hq-culture")], monkeypatch, "ARMOUR",
                                {"rare_items": {"rare-item": "Rare"}, "extra_cultures": ["lawless"]})
    assert set(changes) == {"wh-culture", "hq-culture", "lawless-culture"}
    for change in changes.values():
        assert [(r.target, r.v0) for r in change["set_refs"]["trade prices"]] == [("rare-item", 200)]


def test_caravans_reach_other_regions_once():
    with open(_os.path.join(_HERE, "..", "..", "rules", "streams", "economy.json"), encoding="utf-8") as f:
        guild = json.load(f)["caravans"]["roaming"][0]
    assert {"Flats Lagoon", "Catun", "Settled Nomads", "Shark", "Heng", "Black Scratch"} <= set(guild["towns"])
    assert len(guild["towns"]) == len(set(guild["towns"]))


def _run_farm_pace(rules_over=None):
    cfg = {"enabled": True, "growth_mult": 5, "harvest_mult": 2, "touched_by_rx": "^MEGA - ",
           "skip_name_rx": "^(Wood Farm|SC crystal Farm|Pasture)"}
    cfg.update(rules_over or {})

    def farm(sid, name, g, h):
        return SimpleNamespace(sid=sid, name=name, type_name="FARM_DATA", values={"growth time": g, "harvest time": h})

    farms = [farm("1-A.mod", "FM Wheat Farm 25", 22.0, 48.0), farm("2-B.mod", "Wheat Farm 25", 110.0, 96.0),
             farm("3-C.mod", "Wood Farm", 120.0, 4800.0), farm("4-D.mod", "SC crystal Farm", 96.0, 48.0),
             farm("5-E.mod", "Pasture 10", 22.0, 96.0), farm("6-KMM_X.mod", "New", 10.0, 10.0)]
    mega = SimpleNamespace(items=[SimpleNamespace(sid="2-B.mod", type_name="FARM_DATA")])
    ctx = SimpleNamespace(layers=[("MEGA - Item Integration Patch.mod", mega, None), ("Other.mod", None, None)],
                          all=lambda t: farms if t == "FARM_DATA" else [])

    class Stream:
        def __init__(self):
            self.report = collections.Counter()
            self.changes = {}

        def change(self, sid, **kwargs):
            self.changes[sid] = kwargs

    st = Stream()
    economy._farm_pace(ctx, st, {"farm_pace": cfg})
    return st


def test_farm_pace_slows_only_untouched_farms():
    st = _run_farm_pace()
    assert set(st.changes) == {"1-A.mod"}
    assert st.changes["1-A.mod"]["values"] == {"growth time": 110.0, "harvest time": 96.0}
    assert st.report["farm_pace:mega_kept"] == 1 and st.report["farm_pace:skipped"] == 3


def test_farm_pace_switch_off():
    assert _run_farm_pace({"enabled": False}).changes == {}


if __name__ == "__main__":   # verify_all runs test files as scripts: hand the test_ functions to pytest
    import sys as _sys
    import pytest as _pytest
    _sys.exit(_pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
