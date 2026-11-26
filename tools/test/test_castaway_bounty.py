"""T-013 step 5: Castaway start bounty fitted to castaway lore (one leader wanted high, others small)."""
import collections
import json
import os
import sys
import types

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import kmod  # noqa: E402


def test_castaway_bounty_rules():
    fix = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
    st = fix["survival_start"]
    assert st.get("enabled") is True
    assert "bounty" not in st, "top-level uniform bounty should not override per-member lore bounties"
    members = st["members"]
    assert len(members) == 3
    leader = members[-1]
    others = members[:-1]
    assert leader["count"] == 1
    lb = leader["bounty"]
    assert lb["chance"] == 100
    assert lb["amount"] >= 15000
    leader_min = lb["amount"] - lb["fuzz"]
    for m in others:
        b = m["bounty"]
        assert b["chance"] == 100
        assert b["amount"] + b["fuzz"] <= 5000, f"{m['char_name']} bounty too high: {b}"
        assert b["amount"] + b["fuzz"] < leader_min, f"{m['char_name']} max bounty overlaps leader min"


def test_castaway_bounty_make_start():
    """Verify fix.py per-member bounty logic builds leader high and others low on CHARACTER records."""
    fix = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
    st = fix["survival_start"]
    src = open(os.path.join(ROOT, "tools", "streams", "fix.py"), encoding="utf-8").read()
    assert 'B = P1.get("bounty") if "bounty" in P1 else T.get("bounty")' in src

    # Exercise the exact per-member bounty loop with an in-memory stub
    built = {}
    for P1 in st["members"]:
        vals = {}
        B = P1.get("bounty") if "bounty" in P1 else st.get("bounty")
        if B:
            vals.update({"bounty amount": int(B["amount"]), "bounty amount fuzz": int(B["fuzz"]), "bounty chance": int(B["chance"])})
        built[P1["char_name"]] = vals

    assert built["Castaway old hand"] == {"bounty amount": 20000, "bounty amount fuzz": 5000, "bounty chance": 100}
    assert built["Castaway veteran"] == {"bounty amount": 3000, "bounty amount fuzz": 1000, "bounty chance": 100}
    assert built["Castaway"] == {"bounty amount": 1500, "bounty amount fuzz": 500, "bounty chance": 100}


def test_castaway_bounty_built_mod():
    mod_path = os.path.join(ROOT, "build", "KMM_Fix", "KMM_Fix.mod")
    if not os.path.isfile(mod_path):
        return
    m = kmod.read(mod_path, strict=False)
    by_name = {it.name: it for it in m.items if it.type_name == "CHARACTER"}
    lead = by_name["Castaway old hand"]
    vet = by_name["Castaway veteran"]
    cast = by_name["Castaway"]
    assert lead.values["bounty amount"] == 20000
    assert lead.values["bounty amount fuzz"] == 5000
    assert lead.values["bounty chance"] == 100
    assert vet.values["bounty amount"] == 3000
    assert vet.values["bounty amount fuzz"] == 1000
    assert vet.values["bounty chance"] == 100
    assert cast.values["bounty amount"] == 1500
    assert cast.values["bounty amount fuzz"] == 500
    assert cast.values["bounty chance"] == 100


if __name__ == "__main__":   # verify_all runs test files as scripts: hand the test_ functions to pytest
    import sys as _sys
    import pytest as _pytest
    _sys.exit(_pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
