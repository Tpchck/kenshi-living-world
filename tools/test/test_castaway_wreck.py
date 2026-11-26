"""Castaway: the barge wreck (placed town, override variant gated by the Castaway state) and the talk of the convicts."""
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import kmod  # noqa: E402


def _rules():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["castaway_wreck"]


def test_rules_shape():
    R = _rules()
    T, K = R["town"], R["talk"]
    assert T["type"] == 9 and T["template"] == "Dust King Tower"
    dx, dz = T["pos"][0] - 19462, T["pos"][2] - 47373   # the Castaway start point (docs/LORE_CASTAWAY.md)
    assert (dx * dx + dz * dz) ** 0.5 < 150, "the wreck stands near the start"
    assert T["instance_id"].endswith("-KMM_Fix-INGAME")
    assert T["loot"]["pick"][0] <= T["loot"]["pick"][1] <= 6, "a little cargo"
    for role in K["packages"]:
        assert K[role]
    for text in K["trade"] + K["guard"] + K["nomad"]:
        assert text.isascii() and "{" not in text and len(text) < 260, text


def test_place_adds_one_instance(tmp_path, monkeypatch):
    import castaway_wreck as W
    if not os.path.isfile(W.GAME_LEVEL):
        return
    monkeypatch.setattr(W, "LEVEL_OUT", str(tmp_path / "leveldata.level"))
    T = _rules()["town"]
    W._place(T, "711999-KMM_Fix.mod")
    W._place(T, "711999-KMM_Fix.mod")   # a second run replaces, never doubles
    lst = next(it for it in kmod.read(W.LEVEL_OUT).items if it.type_name == "GAMESTATE_TOWN_INSTANCE_LIST")
    mine = [x for x in lst.instances if x.id == T["instance_id"]]
    assert len(mine) == 1 and mine[0].target == "711999-KMM_Fix.mod"
    assert abs(mine[0].pos[0] - T["pos"][0]) < 1e-3 and not mine[0].states


def test_built_mod_wreck():
    p = os.path.join(ROOT, "build", "KMM_Fix", "KMM_Fix.mod")
    if not os.path.isfile(p):
        return
    reg = json.load(open(os.path.join(ROOT, "rules", "synergy_sids.json"), encoding="utf-8"))["sids"]
    if "cast:wreck" not in reg:
        return
    m = kmod.read(p, strict=False)
    items = {it.sid: it for it in m.items}
    base, var = items.get(reg["cast:wreck"]), items.get(reg["cast:wreck:var"])
    if base is None or var is None:
        return
    assert base.refs["override town"][0].target == var.sid
    assert [r.target for r in var.refs["world state"]] == [reg["cast:state"]]
    assert var.refs["loot spawn"] and "loot spawn" not in base.refs
    assert not base.refs.get("faction") and not base.refs.get("residents")


if __name__ == "__main__":   # verify_all runs test files as scripts: hand the test_ functions to pytest
    import sys as _sys
    import pytest as _pytest
    _sys.exit(_pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
