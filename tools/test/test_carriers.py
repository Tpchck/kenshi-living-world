"""Criminal-paths item 6 (tools/streams/carriers.py, rules/living.json row carriers): the NPC carrier search has fixed sids in 815000-815999,
one monologue per patrol package, fires outside towns only, never on the player, needs the illegal-item condition, and its line assigns
a bounty and arrests. Synthetic world."""
import collections
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import kmod  # noqa: E402
import carriers  # noqa: E402
from kmod import Ref  # noqa: E402

LIV = json.load(open(os.path.join(ROOT, "rules", "living.json"), encoding="utf-8"))
RULES, SEARCHES = LIV["carriers"], LIV["law"]["searches"]


class _Stream:
    def __init__(self, ctx):
        self.ctx, self.report = ctx, collections.Counter()
        self.mb = kmod.ModBuilder("KMM_Fix.mod", ctx.M)

    def new(self, *a, **k):
        return self.mb.new(*a, **k)

    def add_refs(self, sid, cat, refs):
        self.mb.change(sid, set_refs={cat: refs})


class _World:
    def __init__(self):
        self.M = {}
        for i, sr in enumerate(SEARCHES):
            self.M[sr["package"]] = kmod.Item(kmod.type_code("DIALOGUE_PACKAGE"), 0, f"package {i}", sr["package"], kmod.CHANGE_NEW | (1 << 4), {}, {"dialogs": []})


def test_carriers():
    w = _World()
    s = _Stream(w)
    carriers.apply(w, s, RULES, SEARCHES)
    items = s.mb.items
    base = RULES["sid_base"]
    assert all(base <= int(i.sid.split("-")[0]) <= base + 999 for i in items.values() if i.change == kmod.CHANGE_NEW)
    assert s.mb.last_id == 0
    n = len({sr["package"] for sr in SEARCHES})
    assert s.report["liv_carrier_dialogues"] == n and s.report["liv_carrier_records"] > 0
    ds = [i for i in items.values() if i.name.startswith("KMM carrier search")]
    assert len(ds) == n
    for d in ds:
        c = {(items[r.target].values["condition name"], items[r.target].values["who"]): r.v0 for r in d.refs["conditions"]}
        assert c[(31, 0)] == 0 and c[(36, 1)] == 0 and c[(69, 1)] == 1 and c[(25, 1)] == 0 and c[(24, 1)] == 0
        assert d.values["monologue"] and d.values["repetition limit"] == 4 and float(d.values["chance temporary"]) <= 15
        ln = items[d.refs["lines"][0].target]
        acts = [(items[r.target].values["action name"], r.v0) for r in ln.refs["effects"]]
        assert (32, RULES["bounty"]) in acts and (29, 0) in acts


if __name__ == "__main__":
    test_carriers()
    print("ok")
