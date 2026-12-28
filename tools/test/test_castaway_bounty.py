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


NAMES = ["Perturabo", "Angron", "Horus"]
WANTED_BY = ["defaultEmpireFactionSID", "1083-gamedata.base"]
ELITE = "401-TEXT TEXTURE.mod"


CIVIL = ["stealth", "assassin", "lockpicking", "thievery", "medic", "engineer", "robotics", "science", "armour smith", "weapon smith",
         "bow smith", "cooking", "farming", "labouring", "swimming"]


import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
import paths as _kp  # noqa: E402
def _stats_fields():
    """Float fields of [STATS] in the game's fcs.def (the STATS template's fields)."""
    path = os.path.join(os.environ.get("KENSHI_DIR", _kp.GAME), "fcs.def")
    out, on = set(), False
    for ln in open(path, encoding="utf-8", errors="replace"):
        if ln.startswith("["):
            on = ln.strip() == "[STATS]"
            continue
        k, sep, v = ln.partition(":")
        if on and sep and v.strip()[:1].isdigit() and "." in v.split()[0]:
            out.add(k.strip())
    return out


def _start():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["survival_start"]


def test_castaway_bounty_rules():
    """Playtest 29.11: three primarchs, Astartes (Elite), a fixed bounty of 30000-50000 each, wanted by UC and Holy Nation.
    When survival_start is intentionally disabled (v3.0 sole human start), verify one visible player start exists instead."""
    fx = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
    st = fx["survival_start"]
    if not st.get("enabled"):
        vis = [e for e in (fx.get("extra_starts") or []) if e.get("enabled") and not e.get("hidden")]
        assert len(vis) == 1 and vis[0]["name"] == "Wasteland Drifter" and vis[0]["force_race"] is False
        wd = vis[0]
        assert wd["town"][2] == "44424-rebirth.mod" and wd["money"] == 300
        assert (wd.get("inventory") or {}).get("enabled") is True
        m0 = wd["members"][0]
        assert m0["stats"]["athletics"] == 5
        inv_sids = {item[2] for item in m0["inventory"]}
        assert {"515-gamedata.base", "42334-changes_otto.mod"}.issubset(inv_sids)
        return
    assert "bounty" not in st
    members = st["members"]
    assert [m["char_name"] for m in members] == NAMES and all(m["count"] == 1 for m in members)
    assert members[-1]["char_name"] == "Horus"   # the last template leads
    amounts = [m["bounty"]["amount"] for m in members]
    assert all(30000 <= a <= 50000 for a in amounts) and len(set(amounts)) == 3
    assert all(m["bounty"]["fuzz"] == 0 and m["bounty"]["chance"] == 100 for m in members)
    assert members[-1]["bounty"]["amount"] == max(amounts)
    assert st["race"][2] == ELITE and st["force_race"] is True and st["named"] is False and st["female_chance"] == 0
    assert [f[2] for f in st["bounty_factions"]] == WANTED_BY
    lo, hi = st["stats_limits"]
    assert (lo, hi) == (35, 55)
    fields = _stats_fields()
    for m in members:
        per, rnd = m["stats"], m["stats_randomise"]
        assert set(per) == fields, sorted(fields ^ set(per))   # every field set by hand
        assert all(lo <= v - rnd and v + rnd <= hi for v in per.values())
        combat = [per[k] for k in st["combat_fields"]]
        civil = [per[k] for k in CIVIL]
        assert sum(combat) / len(combat) > sum(civil) / len(civil) + 5   # combat high, civilian low
    totals = [sum(m["stats"].values()) for m in members]
    assert max(totals) - min(totals) <= 0.05 * max(totals)   # brothers in balance
    assert st["posters"]["who"] and st["posters"]["last_seen"]


def test_castaway_member_sids_fixed_and_unique():
    sids = [x for m in _start()["members"] for x in (m.get("sids") or {}).values()]
    assert len(sids) == len(set(sids)) == 6   # every brother keeps his fixed sids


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
