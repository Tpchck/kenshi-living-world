"""Castaway start squad and bounties (rules/streams/fix.json survival_start, playtest 28.11)."""
import collections
import json
import os
import sys
import types

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import kmod  # noqa: E402


NAMES = ["Mortarion", "Fulgrim", "Konrad Curze", "Perturabo", "Angron", "Horus"]
WANTED_BY = ["defaultEmpireFactionSID", "1083-gamedata.base"]
ELITE = "401-TEXT TEXTURE.mod"


def _start():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["survival_start"]


def test_castaway_bounty_rules():
    """Playtest 28.11: six primarchs, Astartes (Elite), a fixed bounty of 15000-30000 each, wanted by UC and Holy Nation."""
    st = _start()
    assert st.get("enabled") is True
    assert "bounty" not in st
    members = st["members"]
    assert [m["char_name"] for m in members] == NAMES and all(m["count"] == 1 for m in members)
    assert members[-1]["char_name"] == "Horus"   # the last template leads
    amounts = [m["bounty"]["amount"] for m in members]
    assert all(15000 <= a <= 30000 for a in amounts) and len(set(amounts)) == 6
    assert all(m["bounty"]["fuzz"] == 0 and m["bounty"]["chance"] == 100 for m in members)
    assert members[-1]["bounty"]["amount"] == max(amounts)
    assert st["race"][2] == ELITE and st["force_race"] is True and st["named"] is False and st["female_chance"] == 0
    assert [f[2] for f in st["bounty_factions"]] == WANTED_BY
    for m in members:
        assert 45 <= m["combat_value"] <= 55 and 45 <= m["stat_value"] <= 55 and m["stats_randomise"] == 5
    assert st["posters"]["who"] and st["posters"]["last_seen"]


def test_castaway_member_sids_fixed_and_unique():
    sids = [x for m in _start()["members"] for x in (m.get("sids") or {}).values()]
    assert len(sids) == len(set(sids)) == 10   # five templates with fixed sids, the first sequential


def test_castaway_bounty_built_mod():
    mod_path = os.path.join(ROOT, "build", "KMM_Fix", "KMM_Fix.mod")
    if not os.path.isfile(mod_path):
        return
    m = kmod.read(mod_path, strict=False)
    by_name = {it.name: it for it in m.items if it.type_name == "CHARACTER"}
    if "Horus" not in by_name:
        return   # build/ from before this start (verify runs before the build is written)
    for mem in _start()["members"]:
        c = by_name[mem["char_name"]]
        assert c.values["bounty amount"] == mem["bounty"]["amount"] and c.values["named"] is False
        assert [r.target for r in c.refs["race"]] == [ELITE]
        assert [r.target for r in c.refs["bounty factions"]] == WANTED_BY
        assert any(it.type_name == "ITEM" and it.name == "WANTED: " + mem["char_name"] for it in m.items)


if __name__ == "__main__":   # verify_all runs test files as scripts: hand the test_ functions to pytest
    import sys as _sys
    import pytest as _pytest
    _sys.exit(_pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
