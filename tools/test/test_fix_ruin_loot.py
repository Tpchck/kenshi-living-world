"""Fix stream: ruin loot factor (rules fix.json treasure.ruins.loot) raises the picks of a ruin's own loot spawn rows."""
import collections
import json
import os
import sys
import types

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import fix  # noqa: E402

RU = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["treasure"]["ruins"]
assert RU["loot"]["enabled"] and RU["loot"]["mult"] > 1


def rec(sid, name, tname, values=None, refs=None):
    return types.SimpleNamespace(sid=sid, name=name, type_name=tname, values=values or {}, refs=refs or {})


items = {}
for lst in RU["lists"].values():
    for n, _ in lst["items"]:
        items[n] = rec("i-" + n, n, "ITEM", {"value": 100})
town = rec("t1", "Old Lab Ruins", "TOWN", {"type": 4})


class Ctx:
    M = {}
    idx = {("ITEM", n): [i] for n, i in items.items()}
    origin = {}

    def in_game(self, sid):
        return True

    def all(self, t):
        return [town] if t == "TOWN" else []


class S:
    def __init__(self):
        self.report = collections.Counter(); self.added = []; self.n = 0

    def new(self, t, name, values=None, refs=None):
        self.n += 1
        return rec("new%d" % self.n, name, t, values, refs)

    def add_refs(self, sid, cat, refs):
        self.added.append((sid, cat, [(r.v0, r.v1) for r in refs]))


def run(on):
    ru = json.loads(json.dumps(RU)); ru["loot"]["enabled"] = on
    s = S(); fix.ruins_fill(Ctx(), s, ru, set()); return s


a, b = run(False), run(True)
assert a.added and b.added, "no ruin loot written"
pa, pb = a.added[0][2][0], b.added[0][2][0]
assert pb[0] >= RU["loot"]["min_floor"] and pb[1] > pa[1] and pb[0] >= pa[0], (pa, pb)
assert b.report["ruin_loot_raised"] == 1 and b.report["ruin_loot_picks_after"] > b.report["ruin_loot_picks_before"]
assert not a.report["ruin_loot_raised"]
print("ok", pa, "->", pb, dict(b.report))
