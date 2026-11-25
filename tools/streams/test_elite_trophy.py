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
    out, _ = elite_trophy.plan(Context(), {"tiers": ["T5", "RELIC"], "min_left": 1})
    assert out["shop"]["drop"] == {"weapons": [relic]}
    assert out["shop"]["refs"] is None
