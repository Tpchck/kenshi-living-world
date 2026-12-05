import os as _os
import sys as _sys

_HERE = _os.path.dirname(_os.path.abspath(__file__))
_sys.path[:0] = [_HERE, _os.path.join(_HERE, "..")]   # run as a script by verify_all: streams and tools importable
from types import SimpleNamespace

import elite_trophy


def _shop(weapons):
    return {"stock": {"stripped": {"weapons": [SimpleNamespace(target=x) for x in weapons]}}}


def test_shop_ceiling_rejects_tiers_above_each_place_limit():
    tiers = {"t2": "T2", "t3": "T3", "t4": "T4", "relic": "RELIC"}
    for cap, allowed, rejected in ((2, "t2", "t3"), (3, "t3", "t4"), (4, "t4", "relic")):
        assert not elite_trophy.shop_cap_violations(
            SimpleNamespace(M={}), _shop([allowed]), tiers, {"stock": cap})
        assert elite_trophy.shop_cap_violations(
            SimpleNamespace(M={}), _shop([rejected]), tiers, {"stock": cap})


def test_relic_is_rejected_even_in_a_capital():
    errors = elite_trophy.shop_cap_violations(
        SimpleNamespace(M={}), _shop(["relic"]), {"relic": "RELIC"}, {"stock": 4})
    assert len(errors) == 1
    assert "RELIC, cap T4" in errors[0]


def test_min_left_does_not_restore_relic_above_shop_ceiling(monkeypatch):
    import gear_reach

    def record(sid, type_name, refs=None, **values):
        return SimpleNamespace(sid=sid, type_name=type_name, refs=refs or {}, values=values, name=sid)

    relic = "relic"
    shop = record("shop", "VENDOR_LIST", {"weapons": [SimpleNamespace(target=relic, v0=1, v1=0, v2=0)]})
    trader = record("trader", "SQUAD_TEMPLATE", {"vendors": [SimpleNamespace(target="shop", v0=1, v1=0, v2=0)]},
                    **{"is trader": True})

    class Context:
        M = {"shop": shop, "trader": trader}

        def all(self, type_name):
            return {"SQUAD_TEMPLATE": [trader], "CHARACTER": [], "TOWN": []}[type_name]

        def in_game(self, sid):
            return True

    monkeypatch.setattr(elite_trophy, "_item_tiers", lambda: {relic: "RELIC"})
    monkeypatch.setattr(elite_trophy, "_shop_caps", lambda ctx, cfg, s: {"shop": 2})
    monkeypatch.setattr(gear_reach, "reach", lambda ctx: {})
    ctx = Context()
    out, _ = elite_trophy.plan(ctx, {"tiers": ["T5", "RELIC"], "min_left": 1})
    assert out["shop"]["drop"] == {"weapons": [relic]}
    assert out["shop"]["refs"] is None
    assert ctx._shop_stranded == {relic: "weapons"}   # no other source: handed to the remote carriers


def test_low_tier_item_without_other_source_stays_in_the_highest_ceiling_shop(monkeypatch):
    import gear_reach

    def record(sid, type_name, refs=None, **values):
        return SimpleNamespace(sid=sid, type_name=type_name, refs=refs or {}, values=values, name=sid)

    def ref(t):
        return SimpleNamespace(target=t, v0=1, v1=0, v2=0)

    small = record("small", "VENDOR_LIST", {"clothing": [ref("t3")]})
    big = record("big", "VENDOR_LIST", {"clothing": [ref("t3")]})
    traders = [record("q1", "SQUAD_TEMPLATE", {"vendors": [ref("small")]}, **{"is trader": True}),
               record("q2", "SQUAD_TEMPLATE", {"vendors": [ref("big")]}, **{"is trader": True})]

    class Context:
        M = {"small": small, "big": big, "q1": traders[0], "q2": traders[1]}

        def all(self, type_name):
            return {"SQUAD_TEMPLATE": traders, "CHARACTER": [], "TOWN": []}[type_name]

        def in_game(self, sid):
            return True

    monkeypatch.setattr(elite_trophy, "_item_tiers", lambda: {"t3": "T3"})
    monkeypatch.setattr(elite_trophy, "_shop_caps", lambda ctx, cfg, s: {"small": 2, "big": 3})
    monkeypatch.setattr(gear_reach, "reach", lambda ctx: {})
    ctx = Context()
    out, rep = elite_trophy.plan(ctx, {"tiers": ["T5", "RELIC"], "min_left": 0})
    assert "big" not in out   # the T3 item stays where the ceiling allows it
    assert out["small"]["drop"] == {"clothing": ["t3"]}
    assert ctx._shop_stranded == {}
    assert rep["items_removed"] == 1


def test_low_tier_item_with_no_other_shop_is_kept_not_lost(monkeypatch):
    import gear_reach

    def record(sid, type_name, refs=None, **values):
        return SimpleNamespace(sid=sid, type_name=type_name, refs=refs or {}, values=values, name=sid)

    def ref(t):
        return SimpleNamespace(target=t, v0=1, v1=0, v2=0)

    small = record("small", "VENDOR_LIST", {"clothing": [ref("t3"), ref("t1")]})
    trader = record("q1", "SQUAD_TEMPLATE", {"vendors": [ref("small")]}, **{"is trader": True})

    class Context:
        M = {"small": small, "q1": trader}

        def all(self, type_name):
            return {"SQUAD_TEMPLATE": [trader], "CHARACTER": [], "TOWN": []}[type_name]

        def in_game(self, sid):
            return True

    monkeypatch.setattr(elite_trophy, "_item_tiers", lambda: {"t3": "T3", "t1": "T1"})
    monkeypatch.setattr(elite_trophy, "_shop_caps", lambda ctx, cfg, s: {"small": 2})
    monkeypatch.setattr(gear_reach, "reach", lambda ctx: {})
    out, rep = elite_trophy.plan(Context(), {"tiers": ["T5", "RELIC"], "min_left": 0})
    assert out == {}   # nothing cut: the only copy of the T3 item stays on the shelf
    assert rep["kept_over_cap_no_source"] == 1


def test_locked_model_without_a_source_is_handed_to_the_remote_carriers(monkeypatch):
    import collections
    import gear_reach
    import bar_caps
    import kmod

    def item(sid, type_name):
        return SimpleNamespace(sid=sid, type_name=type_name, refs={}, values={}, name=sid, change=kmod.CHANGE_NEW)

    items = {x.sid: x for x in (item("lost", "WEAPON"), item("held", "ARMOUR"), item("moving", "WEAPON"),
                                item("other", "WEAPON"), item("gone", "WEAPON"))}

    class Context:
        M = items
        lo = None
        rejected = {"gone"}

        def in_game(self, sid):
            return sid not in self.rejected

    seen = {}

    def reach(view):
        seen["sids"] = sorted(view.M)
        seen["weapons"] = sorted(i.sid for i in view.all("WEAPON"))
        return {"held": collections.Counter(worn=1), "other": collections.Counter(craft=1)}

    monkeypatch.setattr(gear_reach, "reach", reach)
    monkeypatch.setattr(gear_reach, "placed_towns", lambda ctx: set())
    lock = {k: ["RELIC", k] for k in ("lost", "held", "moving", "other", "gone", "absent")}
    s = SimpleNamespace(mb=SimpleNamespace(items={"fresh": item("fresh", "WEAPON")}))
    got = bar_caps.lost_locked(Context(), s, skip={"moving"}, lock=lock)
    # no source: placed (weapon -> weapons); held: stays; moving: already handled; craft only is not a world source;
    # rejected and absent models are not ours
    assert got == {"lost": "weapons", "other": "weapons"}
    assert "fresh" in seen["sids"] and "gone" not in seen["weapons"]   # the stream's own new records are in the view
    assert bar_caps.lost_locked(Context(), s, lock={}) == {}


if __name__ == "__main__":   # verify_all runs test files as scripts: hand the test_ functions to pytest
    import sys as _sys
    import pytest as _pytest
    _sys.exit(_pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
