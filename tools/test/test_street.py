"""ADR 0013 stage 7 (tools/streams/street.py, rules/living.json row street): the street check dialogues have fixed sids in the stream's
own range, every tier band passes for one bounty only, the gate conditions keep allies, enemies and fallen targets out, the vanilla
search lines are reused unchanged, the NPC dialogue has no search tree, the frequency is low and the switch is the row's own.
Synthetic world: no game files needed."""
import collections
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import kmod  # noqa: E402
import street  # noqa: E402
from kmod import DELETED_REF, Ref  # noqa: E402

LIV = json.load(open(os.path.join(ROOT, "rules", "living.json"), encoding="utf-8"))
RULES, SEARCHES = LIV["street"], LIV["law"]["searches"]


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
            self.add("DIALOGUE", sr["dialogue"], "search", refs={"lines": [Ref(f"top{sr['dialogue']}a", 0, 0, 0), Ref(f"top{sr['dialogue']}b", 0, 0, 0)]})
            self.add("DIALOGUE_PACKAGE", sr["package"], f"package {i}", refs={"dialogs": [Ref("other", 3, 0, 0)]})

    def add(self, tname, sid, name, values=None, refs=None):
        self.M[sid] = kmod.Item(kmod.type_code(tname), 0, name, sid, kmod.CHANGE_NEW | (1 << 4), dict(values or {}), refs or {})


def _run(rules=RULES):
    w = _World()
    s = _Stream(w)
    street.apply(w, s, rules, SEARCHES)
    return w, s


def _conds(items, rec):
    return [(items[r.target].values["condition name"], items[r.target].values["compare by"], items[r.target].values["who"], r.v0)
            for r in rec.refs.get("conditions", [])]


def test_fixed_sids_and_counts():
    w, s = _run()
    items = s.mb.items
    base = RULES["sid_base"]
    assert all(base <= int(i.sid.split("-")[0]) <= base + 999 and i.sid.endswith("-KMM_Fix.mod") for i in items.values() if i.change == kmod.CHANGE_NEW)
    assert s.mb.last_id == 0, "fixed sids must not move the sequential ones"
    n = len({sr["package"] for sr in SEARCHES})
    ranked = sum(1 for sr in SEARCHES if sr["package"] in RULES["rank_pass"])
    assert s.report["liv_street_dialogues"] == 2 * len(SEARCHES) + ranked and n == len(SEARCHES)
    assert s.report["liv_street_ranked"] == ranked and ranked >= 1


def test_tier_bands_are_disjoint_and_arrest():
    w, s = _run()
    items = s.mb.items
    dlg = next(i for i in items.values() if i.name.startswith("KMM street check: "))
    faces = [items[r.target] for r in dlg.refs["lines"] if r.target in items and items[r.target].name.startswith("KMM face check")]
    assert len(faces) == len(RULES["tiers"]) == 3
    for bounty in (0, 500, 501, 4000, 4001, 25000, 25001, 100000):
        passing = []
        for ln in faces:
            ok = True
            for cname, cmp, who, v in _conds(items, ln):
                assert cname == 40 and who == 1, "R5: the tiers read the perceived bounty only"
                ok = ok and (bounty > v if cmp == 2 else bounty < v)
            if ok:
                passing.append(ln)
        assert len(passing) == (1 if bounty > 500 else 0), bounty
    acts = [[items[r.target].values["action name"] for r in ln.refs["effects"]] for ln in faces]
    assert all(a[0] == 29 for a in acts) and [33 in a for a in acts] == [False, True, True]
    chances = [float(ln.values["chance temporary"]) for ln in faces]
    assert chances == sorted(chances) and chances[0] <= 10 and chances[-1] >= 80
    assert all(ln.values["score bonus"] > 0 for ln in faces)


def test_gates_and_frequency():
    w, s = _run()
    items = s.mb.items
    mine = [i for i in items.values() if i.name.startswith("KMM street check: ")]
    npcs = [i for i in items.values() if i.name.startswith("KMM street check (NPC)")]
    assert len(mine) == len(npcs) == len(SEARCHES)
    for d in mine + npcs:
        c = _conds(items, d)
        for want in ((31, 0, 0, 1), (19, 0, 0, 1), (16, 0, 1, 1), (25, 0, 1, 0), (24, 0, 1, 0), (41, 0, 1, 0), (14, 0, 1, 0), (56, 0, 0, 0)):
            assert want in c, (d.name, want)
        assert not any(x[0] == 69 for x in c), "the innocent are searched too: no illegal-item condition"
        assert d.values["one at a time"] and d.values["repetition limit"] == 4
        assert float(d.values["chance temporary"]) <= 5
    assert all((36, 0, 1, 1) in _conds(items, d) and not d.values["monologue"] for d in mine)
    assert all((36, 0, 1, 0) in _conds(items, d) and d.values["monologue"] for d in npcs)


def test_rank_pass_splits_search_from_face():
    """W14: a rank below the floor gets face check plus search; at or above it only the face check (a wanted man is still known)."""
    w, s = _run()
    items = s.mb.items
    for sr in SEARCHES:
        name = w.M[sr["package"]].name
        floor = RULES["rank_pass"].get(sr["package"])
        low = next(d for d in items.values() if d.name == f"KMM street check: {name}")
        hi = next((d for d in items.values() if d.name == f"KMM street check (ranked): {name}"), None)
        if not floor:
            assert hi is None and not any(x[0] == 10 for x in _conds(items, low))
            continue
        assert (10, 1, 1, floor) in _conds(items, low) and (10, 2, 1, floor - 1) in _conds(items, hi)
        assert not [r for r in hi.refs["lines"] if r.target.startswith("top")], "the ranked twin has no search lines"
        assert [r for r in low.refs["lines"] if r.target.startswith("top")]
    npc = next(d for d in items.values() if d.name.startswith("KMM street check (NPC)"))
    assert not any(x[0] == 10 for x in _conds(items, npc)), "NPC targets carry no rank"


def test_perceived_gate_off_reads_actual():
    rules = dict(RULES, perceived_gate=False)
    w, s = _run(rules)
    items = s.mb.items
    faces = [i for i in items.values() if i.name.startswith("KMM face check")]
    assert faces and all(c[0] == 47 for ln in faces for c in _conds(items, ln))


def test_search_lines_reused_and_npc_has_no_tree():
    w, s = _run()
    items = s.mb.items
    for i, sr in enumerate(SEARCHES):
        pk = w.M[sr["package"]]
        name = pk.name
        mine = next(d for d in items.values() if d.name == f"KMM street check: {name}")
        npc = next(d for d in items.values() if d.name == f"KMM street check (NPC): {name}")
        assert [r.target for r in mine.refs["lines"]][-2:] == [f"top{sr['dialogue']}a", f"top{sr['dialogue']}b"]
        assert not [r for r in npc.refs["lines"] if r.target.startswith("top")]
        assert any(r.target in items and items[r.target].name == "KMM street check flavour" for r in npc.refs["lines"])


def test_packages_get_both_dialogues():
    w, s = _run()
    kmod.apply(w.M, s.mb.build())
    for sr in SEARCHES:
        refs = [r.target for r in w.M[sr["package"]].refs["dialogs"] if (r.v0, r.v1, r.v2) != DELETED_REF]
        want = 1 + 2 + (1 if sr["package"] in RULES["rank_pass"] else 0)
        assert refs[0] == "other" and len(refs) == want and all(x.endswith("-KMM_Fix.mod") for x in refs[1:])


def test_missing_source_is_counted_not_fatal():
    w = _World()
    s = _Stream(w)
    del w.M[SEARCHES[0]["dialogue"]]
    street.apply(w, s, RULES, SEARCHES)
    assert s.report["liv_street_missing"] == 1 and s.report["liv_street_dialogues"] == 2 * (len(SEARCHES) - 1) + sum(1 for sr in SEARCHES[1:] if sr["package"] in RULES["rank_pass"])


def test_texts_english_and_no_tool_words():
    blob = json.dumps(RULES["tiers"] + [RULES["flavour_texts"]])
    assert blob.isascii()
    assert "assistant" not in blob.lower()   # texts carry no tool names (the repo hook checks the rest)
