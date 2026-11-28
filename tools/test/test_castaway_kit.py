"""Castaway start: a modest healing stock on two members (rules/streams/fix.json survival_start, playtest 27.11)."""
import collections
import copy
import json
import os
import sys
import types

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import fix  # noqa: E402

BASIC, SPLINT = "209-gamedata.base", "1435-gamedata.base"


def _start():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["survival_start"]


def _give(st):
    get = lambda spec: types.SimpleNamespace(sid=spec[2])
    return [(P["char_name"], int(P["count"]), [(r.target, r.v0, r.v1, r.v2) for r in fix.start_inventory(st, P, get)])
            for P in st["members"]]


def test_squad_gets_two_kits_and_one_splint():
    total = collections.Counter()
    for _, count, refs in _give(_start()):
        for sid, qty, v1, v2 in refs:
            assert (v1, v2) == (0, 0)
            total[sid] += qty * count
    assert total == {BASIC: 2, SPLINT: 1}


def test_switch_off():
    st = copy.deepcopy(_start())
    st["inventory"]["enabled"] = False
    assert all(not refs for _, _, refs in _give(st))
    del st["inventory"]
    assert all(not refs for _, _, refs in _give(st))


def test_deterministic_and_member_sids_kept():
    st = _start()
    assert _give(st) == _give(copy.deepcopy(st))
    kit = [(P.get("sids") or {}).get("char") for P in st["members"] if P.get("inventory")]
    assert kit == ["790006-KMM_Fix.mod", "790008-KMM_Fix.mod"]


def test_make_start_uses_inventory():
    src = open(os.path.join(ROOT, "tools", "streams", "fix.py"), encoding="utf-8").read()
    assert "inv = start_inventory(T, P1, get)" in src
    assert 'r1["inventory"] = inv' in src


if __name__ == "__main__":   # verify_all runs test files as scripts: hand the test_ functions to pytest
    import sys as _sys
    import pytest as _pytest
    _sys.exit(_pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
