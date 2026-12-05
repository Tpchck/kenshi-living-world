"""ADR 0013 stage 3 (tools/streams/robbery.py): the fine ladder leaves under a quarter of the wallet, the money items match each
sum, our dialogue takes the third-party line's place in the listed packages, loot-less bandit patrols get the looting patrol, and
the records have fixed sids. Synthetic world: no game files needed."""
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import kmod  # noqa: E402
import robbery  # noqa: E402
from kmod import DELETED_REF, Ref  # noqa: E402

RULES = json.load(open(os.path.join(ROOT, "rules", "streams", "behavior.json"), encoding="utf-8"))["robbery"]
AMOUNTS = robbery.ladder(RULES["first"], RULES["ratio"], RULES["top"])
VALUES = dict(map(tuple, RULES["money_items"]))


def test_ladder_leaves_under_a_quarter():
    assert AMOUNTS[0] == RULES["first"] == 50 and AMOUNTS[-1] >= 3_000_000
    for a, b in zip(AMOUNTS, AMOUNTS[1:]):
        assert a < b <= a * RULES["ratio"] + 1e-9, (a, b)
        assert (b - 1 - a) < (b - 1) / 4, (a, b)   # the richest wallet of the band keeps less than a quarter
    for a in AMOUNTS:
        got = robbery.coins(a, RULES["money_items"])
        assert sum(VALUES[sid] * n for sid, n in got) == a
        assert sum(n for _, n in got) <= 100


class _World:
    def __init__(self):
        self.M = {}
        for sid, value in RULES["money_items"]:
            self.add("ITEM", sid, sid, {"item function": 14, "value": value})
        for sid, (name, event) in RULES["packages"].items():
            self.add("DIALOGUE_PACKAGE", sid, name, refs={"dialogs": [Ref(RULES["replaces"], event, 0, 0), Ref("other", 33, 0, 0)]})
        L = RULES["looters"]
        self.add("AI_PACKAGE", L["from"][0], L["from"][1])
        self.add("AI_PACKAGE", L["to"][0], L["to"][1], refs={"Leader AI Goals": [Ref(L["loot_tasks"][0], 0, 24, 100)]})
        self.add("FACTION", "bandits", L["factions"][0])
        self.add("FACTION", "law", "United Cities")
        for sid, name, fac, pk, extra in (
                ("patrol", "patrol", "bandits", [L["from"][0]], {}),
                ("looter", "looter already", "bandits", [L["from"][0], L["to"][0]], {}),
                ("arena", "Crab tournament 1", "bandits", [L["from"][0]], {}),
                ("beasts", "patrol with beasts", "bandits", [L["from"][0]], {"squad2": [Ref("patrol", 1, 1, 0)]}),
                ("guard", "city patrol", "law", [L["from"][0]], {})):
            self.add("SQUAD_TEMPLATE", sid, name, refs=dict({"faction": [Ref(fac, 0, 0, 0)], "AI packages": [Ref(p, 0, 0, 0) for p in pk]}, **extra))

    def add(self, tname, sid, name, values=None, refs=None):
        self.M[sid] = kmod.Item(kmod.type_code(tname), 0, name, sid, kmod.CHANGE_NEW | (1 << 4), dict(values or {}), refs or {})

    def all(self, tname):
        return [i for i in self.M.values() if i.type_name == tname]


def _run(rules=RULES):
    import collections
    import kmm_build_stub
    w = _World()
    s = kmm_build_stub.Stream(w, collections.Counter())
    robbery.apply(w, s, rules)
    return w, s


def _stub():
    """The parts of kmm_build.Stream the module uses, over a real kmod.ModBuilder."""
    import types
    mod = types.ModuleType("kmm_build_stub")

    class Stream:
        def __init__(self, ctx, report):
            self.ctx, self.report = ctx, report
            self.mb = kmod.ModBuilder("KMM_Behavior.mod", ctx.M)

        def new(self, *a, **k):
            return self.mb.new(*a, **k)

        def change(self, sid, **k):
            return self.mb.change(sid, **k)

        def add_refs(self, sid, cat, refs):
            self.mb.change(sid, set_refs={cat: refs})

    mod.Stream = Stream
    sys.modules["kmm_build_stub"] = mod


_stub()


def test_dialogue_bands_and_money():
    w, s = _run()
    items = s.mb.items
    new = [i for i in items.values() if i.change == kmod.CHANGE_NEW]
    assert all(791000 <= int(i.sid.split("-")[0]) <= 791999 and i.sid.endswith("-KMM_Behavior.mod") for i in new)
    assert s.mb.last_id == 0, "fixed sids must not move the sequential ones"
    dlg = items["791000-KMM_Behavior.mod"]
    cond = lambda r: (items[r.target].values["condition name"], items[r.target].values["compare by"], items[r.target].values["who"], r.v0)  # noqa: E731
    assert sorted(map(cond, dlg.refs["conditions"])) == sorted([(36, 0, 1, 1), (16, 0, 1, 1), (2, 2, 0, 50), (41, 0, 1, 1)])
    takes = [items[r.target] for r in items[dlg.refs["lines"][0].target].refs["lines"]]
    assert len(takes) == len(AMOUNTS) == s.report["robbery_tiers"]
    for wallet in (51, 61, 62, 999, 1000, 20000, 1_000_000, 4_999_999, 9_000_000):
        passing = []
        for ln in takes:
            money = [(items[r.target].values["compare by"], r.v0) for r in ln.refs["conditions"] if items[r.target].values["condition name"] == 2]
            if all(wallet > v if cmp == 2 else wallet < v for cmp, v in money):
                passing.append(ln)
        assert len(passing) == 1, wallet
        taken = passing[0].refs["effects"][0].v0
        assert taken <= wallet and (wallet > AMOUNTS[-1] * RULES["ratio"] or wallet - taken < wallet / 4), (wallet, taken)
    for ln in takes:
        amount = ln.refs["effects"][0].v0
        assert items[ln.refs["effects"][0].target].values["action name"] == 8
        give = items[ln.refs["lines"][0].target]
        assert give.values["speaker"] == 1 and sum(VALUES[r.target] * r.v0 for r in give.refs["give item"]) == amount


def test_packages_and_looters():
    w, s = _run()
    kmod.apply(w.M, s.mb.build())
    for sid, (_, event) in RULES["packages"].items():
        refs = {r.target: r.v0 for r in w.M[sid].refs["dialogs"] if (r.v0, r.v1, r.v2) != DELETED_REF}
        assert refs == {"other": 33, "791000-KMM_Behavior.mod": event}
    loot, plain = RULES["looters"]["to"][0], RULES["looters"]["from"][0]
    pk = lambda sid: [r.target for r in w.M[sid].refs["AI packages"]]  # noqa: E731
    assert pk("patrol") == [loot]
    assert pk("guard") == pk("arena") == pk("beasts") == [plain]
    assert s.report["robbery_looting_squads"] == 1 and s.report["robbery_packages"] == len(RULES["packages"])


def test_switch_off():
    w, s = _run(dict(RULES, enabled=False))
    assert not s.mb.items


def test_no_law_shop_civilian_package():
    names = " ".join(n for n, _ in RULES["packages"].values()).lower()
    assert not [x for x in ("civilian", "shopguard", "military", "guard", "noble", "player", "tk base") if x in names]


if __name__ == "__main__":   # verify_all runs test files as scripts: hand the test_ functions to pytest
    import pytest as _pytest
    sys.exit(_pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
