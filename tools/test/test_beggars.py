"""Hunger on the roads (tools/streams/beggars.py, rules/living.json row beggars): fixed sids in 817000-817999, a player and an NPC dialogue
per beg package, the speaker must be starving and the target not, the player tree has pay / take along / refuse, a refusal can turn
into an attack only for a calm speaker, the demand fires on the bandit package against the player only, a missing package is counted.
Synthetic world: no game files needed."""
import collections
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import kmod  # noqa: E402
import beggars  # noqa: E402

RULES = json.load(open(os.path.join(ROOT, "rules", "living.json"), encoding="utf-8"))["beggars"]


class _Stream:
    def __init__(self, ctx):
        self.ctx, self.report = ctx, collections.Counter()
        self.mb = kmod.ModBuilder("KMM_Fix.mod", ctx.M)

    def new(self, *a, **k):
        return self.mb.new(*a, **k)

    def add_refs(self, sid, cat, refs):
        self.mb.change(sid, set_refs={cat: refs})


class _World:
    def __init__(self, drop=None):
        self.M = {}
        for i, sid in enumerate(RULES["beg_packages"] + RULES["demand_packages"]):
            if sid != drop:
                self.M[sid] = kmod.Item(kmod.type_code("DIALOGUE_PACKAGE"), 0, f"package {i}", sid, kmod.CHANGE_NEW | (1 << 4), {}, {"dialogs": []})


def _run(drop=None):
    w = _World(drop)
    s = _Stream(w)
    beggars.apply(w, s, RULES)
    return s


def test_beggars():
    s = _run()
    items = s.mb.items
    base = RULES["sid_base"]
    assert all(base <= int(i.sid.split("-")[0]) <= base + 999 for i in items.values() if i.change == kmod.CHANGE_NEW)
    assert s.mb.last_id == 0
    nb, nd = len(RULES["beg_packages"]), len(RULES["demand_packages"])
    assert s.report["liv_beg_dialogues"] == 2 * nb + nd and s.report["liv_beg_records"] > 0 and not s.report["liv_beg_missing"]

    def conds(d):
        return {(items[r.target].values["condition name"], items[r.target].values["who"]): r.v0 for r in d.refs["conditions"]}

    def acts(ln):
        return [(items[r.target].values["action name"], r.v0) for r in ln.refs.get("effects", [])]

    beg = [i for i in items.values() if i.type_name == "DIALOGUE" and i.name.startswith("KMM beg: ")]
    npc = [i for i in items.values() if i.type_name == "DIALOGUE" and i.name.startswith("KMM beg (NPC): ")]
    assert len(beg) == len(npc) == nb
    for d in beg + npc:
        c = conds(d)
        assert c[(71, 0)] == 1 and c[(71, 1)] == 0 and c[(25, 1)] == 0 and c[(24, 1)] == 0 and c[(56, 0)] == 0 and c[(59, 0)] == 0
        assert d.values["monologue"] and d.values["repetition limit"] == RULES["repetition_limit"]
    assert all(conds(d)[(36, 1)] == 1 for d in beg) and all(conds(d)[(36, 1)] == 0 for d in npc)
    plea = items[beg[0].refs["lines"][0].target]
    pay, take, no = (items[r.target] for r in plea.refs["lines"])
    assert (8, RULES["beg_pay"]) in acts(pay) and any(a == 4 and v > 0 for a, v in acts(pay))
    assert any(a == 18 for ln in (items[r.target] for r in take.refs["lines"]) for a, v in acts(ln))
    grab = items[no.refs["lines"][0].target]
    assert (6, 0) in acts(grab) and conds_of(items, grab)[(39, 0)] == 0
    dem = [i for i in items.values() if i.type_name == "DIALOGUE" and i.name.startswith("KMM demand: ")]
    assert len(dem) == nd and conds(dem[0])[(36, 1)] == 1 and (35, 0) in conds(dem[0])
    # a missing package is counted, nothing else changes
    s2 = _run(drop=RULES["beg_packages"][0])
    assert s2.report["liv_beg_missing"] == 1 and s2.report["liv_beg_dialogues"] == 2 * (nb - 1) + nd
    # a package that already holds a vanilla pay line of equal size is skipped (counted), the others stay
    w = _World()
    pk = RULES["beg_packages"][0]
    act = kmod.Item(kmod.type_code("DIALOG_ACTION"), 0, "act", "act1", kmod.CHANGE_NEW, {"action name": 8}, {})
    ln = kmod.Item(kmod.type_code("DIALOGUE_LINE"), 0, "ln", "ln1", kmod.CHANGE_NEW, {}, {"effects": [kmod.Ref("act1", RULES["beg_pay"], 0, 0)]})
    dl = kmod.Item(kmod.type_code("DIALOGUE"), 0, "dl", "dl1", kmod.CHANGE_NEW, {}, {"lines": [kmod.Ref("ln1", 0, 0, 0)]})
    w.M.update({"act1": act, "ln1": ln, "dl1": dl})
    w.M[pk].refs["dialogs"] = [kmod.Ref("dl1", 0, 0, 0)]
    s3 = _Stream(w)
    beggars.apply(w, s3, RULES)
    assert s3.report["liv_beg_vanilla_pay"] == 1 and s3.report["liv_beg_dialogues"] == 2 * (nb - 1) + nd
    # two runs agree
    assert sorted(items) == sorted(_run().mb.items)


def conds_of(items, ln):
    return {(items[r.target].values["condition name"], items[r.target].values["who"]): r.v0 for r in ln.refs.get("conditions", [])}


if __name__ == "__main__":
    test_beggars()
    print("ok")
