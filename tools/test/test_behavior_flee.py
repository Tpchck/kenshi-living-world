"""Flee tiers (rules/streams/behavior.json): professionals break on losses, fanatics and unnamed states keep their values.
python -I -X utf8 tools/test/test_behavior_flee.py"""
import json
import os
import sys
import tempfile
from collections import Counter
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "streams"))
sys.path.insert(0, os.path.join(HERE, ".."))
import behavior  # noqa: E402


def _faction(sid, name, kind, squad=0.0, enemy=0.0, not_real=False):
    return SimpleNamespace(sid=sid, name=name, values={"fundamental type": kind, "run away ratio of squad size": squad,
                                                       "run away ratio relative to enemy": enemy, "not real": not_real})


def test_professionals_break_on_losses_and_fanatics_do_not():
    path = os.path.join(HERE, "..", "..", "rules", "streams", "behavior.json")
    with open(path, encoding="utf-8") as fh:
        rules = json.load(fh)
    named = [(n, t) for t, spec in rules["tiers"].items() for n in spec["factions"]]
    factions = [_faction("%d-x" % i, n, 0 if rules["tiers"][t].get("not_real") else 2 if rules["tiers"][t].get("any_type") else 8,
                         not_real=bool(rules["tiers"][t].get("not_real"))) for i, (n, t) in enumerate(named)]
    factions += [_faction("s-x", "Tech Hunters", 2), _faction("g-x", "Unnamed Gang", 8),
                 _faction("b-x", "Deathclaws", 0, not_real=True)]
    raised = {}

    def raise_values(sid, vals):
        raised[sid] = {k: float(v) for k, v in vals.items()}
        return True

    ctx = SimpleNamespace(all=lambda _t: factions, in_game=lambda _sid: True)
    s = SimpleNamespace(report=Counter(), raise_values=raise_values)
    tier_of = behavior.apply_tiers(ctx, s, rules)
    by_name = {f.name: raised.get(f.sid) for f in factions}
    assert round(by_name["Mercenary Guild"]["run away ratio of squad size"], 2) == 0.4
    assert round(by_name["Slave Traders"]["run away ratio relative to enemy"], 2) == 0.6
    assert by_name["Skeleton Bandits"] is None and by_name["Shek Kingdom"] is None and by_name["The Holy Nation"] is None
    assert by_name["Tech Hunters"] is None
    # the beast tier raises the animal records by name; a monstrous beast is not named
    assert round(by_name["Wolves"]["run away ratio of squad size"], 2) == 0.7
    assert round(by_name["Dire Hyaenidae"]["run away ratio relative to enemy"], 2) == 1.2
    assert by_name["Deathclaws"] is None
    assert by_name["Unnamed Gang"] is not None
    keep = behavior.FLEE_OUT
    with tempfile.TemporaryDirectory() as tmp:
        behavior.FLEE_OUT = os.path.join(tmp, "flee.json")
        try:
            behavior.export_flee(ctx, s, tier_of, rules)
            with open(behavior.FLEE_OUT, encoding="utf-8") as fh:
                flee = json.load(fh)["factions"]
        finally:
            behavior.FLEE_OUT = keep
    sid = {f.name: f.sid for f in factions}
    # the fake raise_values does not write the record, so the export shows the tier value itself
    assert flee[sid["Bounty Hunters"]] == {"squad": 0.4, "enemy": 0.6}
    assert flee[sid["Skeleton Bandits"]]["never"] and flee[sid["Shek Kingdom"]]["never"]
    assert sid["Tech Hunters"] not in flee   # no ratio, no tier: absent, Self holds


if __name__ == "__main__":
    test_professionals_break_on_losses_and_fanatics_do_not()
    print("ok")
