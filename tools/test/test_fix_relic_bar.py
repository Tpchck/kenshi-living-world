"""Fix stream: lair relics and the RelicRace prize are disjoint sets; a merged twin's bar squads are repointed to the main faction."""
import collections
import json
import os
import sys
import types

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
from kmod import Ref  # noqa: E402
import fix  # noqa: E402

EL = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["treasure"]["edge_lairs"]
lair = {i for g in EL["groups"] for i in g["items"]}
prize = {i for g in EL["groups"] for i in g.get("prize", [])}
assert prize and lair and not (lair & prize), lair & prize


def rec(sid, name, refs=None):
    return types.SimpleNamespace(sid=sid, name=name, type_name="FACTION", values={}, refs=refs or {})


canon = rec("1-Main.mod", "Reavers", {"bar squads": [Ref("sq-a")]})
twin = rec("2-Twin.mod", "Reavers", {"bar squads": [Ref("sq-a"), Ref("sq-b", 1, 50, 0), Ref("sq-gone")]})
M = {r.sid: r for r in (canon, twin)}
M["sq-a"] = rec("sq-a", "a"); M["sq-b"] = rec("sq-b", "b")


class S:
    def __init__(self):
        self.report = collections.Counter(); self.added = []

    def add_refs(self, sid, cat, refs):
        self.added.append((sid, cat, [(r.target, r.v0, r.v1) for r in refs]))

    def change(self, *a, **k):
        return object()


ctx = types.SimpleNamespace(M=M, van=[("1-Main.mod", 0, 0)], all=lambda t: [canon, twin] if t == "FACTION" else [], in_game=lambda sid: True)
s = S()
fix.faction_merge(ctx, s, {"faction_merge": {"enabled": True}})
assert s.added == [("1-Main.mod", "bar squads", [("sq-b", 1, 50)])], s.added
assert s.report["faction_merge_bar_repointed"] == 1 and s.report["faction_merge_bar_dropped"] == 2, dict(s.report)
print("ok")
