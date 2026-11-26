import os as _os
import sys as _sys

_HERE = _os.path.dirname(_os.path.abspath(__file__))
_sys.path[:0] = [_HERE, _os.path.join(_HERE, "..")]   # run as a script by verify_all: streams and tools importable
import collections
import json
from types import SimpleNamespace

import economy
from kmod import Ref


def _run_relic_buyers(tmp_path, hq_refs, monkeypatch, relic_type="ITEM"):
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
    ctx = SimpleNamespace(M={**cultures, "hq-town": hq_town, "relic-item": relic},
                          all=lambda type_name: factions if type_name == "FACTION" else [],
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


if __name__ == "__main__":   # verify_all runs test files as scripts: hand the test_ functions to pytest
    import sys as _sys
    import pytest as _pytest
    _sys.exit(_pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
