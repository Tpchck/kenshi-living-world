"""GRIMDARK floors (tools/streams/grimdark.py, rules/streams/grimdark.json): chance of listed-event dialogues is raised to the floor, never
lowered, KMM layer records and other events stay as they are, the switch turns the pass off, counters are reported. Synthetic world."""
import collections
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import kmod  # noqa: E402
import grimdark  # noqa: E402


class _Ctx:
    def __init__(self):
        self.M = {}


class _Stream:
    def __init__(self, ctx):
        self.ctx, self.report = ctx, collections.Counter()
        self.mb = kmod.ModBuilder("KMM_Fix.mod", ctx.M)

    def change(self, *a, **k):
        return self.mb.change(*a, **k)


def _world():
    c = _Ctx()

    def dia(sid, name, ct, cp):
        c.M[sid] = kmod.Item(kmod.type_code("DIALOGUE"), 0, name, sid, kmod.CHANGE_NEW | (1 << 4),
                             {"chance temporary": kmod.F32(ct), "chance permanent": kmod.F32(cp), "repetition limit": 2}, {})
    dia("1-a.mod", "low victory", 12.0, 50.0)
    dia("2-a.mod", "high victory", 90.0, 100.0)
    dia("3-a.mod", "other event", 10.0, 50.0)
    dia("4-KMM_Fix.mod", "ours", 10.0, 50.0)
    dia("5-a.mod", "loot", 20.0, 100.0)
    refs = [kmod.Ref("1-a.mod", 15, 0, 0), kmod.Ref("2-a.mod", 15, 0, 0), kmod.Ref("3-a.mod", 3, 0, 0),
            kmod.Ref("4-KMM_Fix.mod", 15, 0, 0), kmod.Ref("5-a.mod", 33, 0, 0)]
    c.M["9-a.mod"] = kmod.Item(kmod.type_code("DIALOGUE_PACKAGE"), 0, "pk", "9-a.mod", kmod.CHANGE_NEW | (1 << 4), {}, {"dialogs": refs})
    return c


def _run(enabled=True):
    c = _world()
    s = _Stream(c)
    R = {"enabled": enabled, "events": {"15": {"ct_min": 60, "cp_min": 100}, "33": {"ct_min": 60, "cp_min": 100}}}
    n = grimdark.build(c, s, R)
    return c, s, n


def _val(s, sid, key):
    it = s.mb.items.get(sid)
    return None if it is None else it.values.get(key)


def main():
    c, s, n = _run()
    assert n == 2, n
    assert _val(s, "1-a.mod", "chance temporary") == 60 and _val(s, "1-a.mod", "chance permanent") == 100
    assert isinstance(_val(s, "1-a.mod", "chance temporary"), kmod.F32)
    assert _val(s, "5-a.mod", "chance temporary") == 60 and _val(s, "5-a.mod", "chance permanent") is None
    for sid in ("2-a.mod", "3-a.mod", "4-KMM_Fix.mod"):
        assert sid not in s.mb.items, sid
    assert s.report["grimdark_dialogues"] == 2 and s.report["grimdark_ct_raised"] == 2 and s.report["grimdark_cp_raised"] == 1
    assert s.report["grimdark_seen_15"] == 2 and s.report["grimdark_seen_33"] == 1, dict(s.report)
    c2, s2, n2 = _run(False)
    assert n2 == 0 and not s2.mb.items and not s2.report
    pk_main()
    print("ok test_grimdark")


class _PCtx(_Ctx):
    ghost = ()

    def __init__(self):
        super().__init__()
        self.origin = {}

    def in_game(self, sid):
        return True


def _it(t, sid, name, values=None, refs=None):
    return kmod.Item(kmod.type_code(t), 0, name, sid, kmod.CHANGE_NEW | (1 << 4), dict(values or {}), {k: [kmod.Ref(*x) for x in v] for k, v in (refs or {}).items()})


def _pworld():
    c = _PCtx()
    for it in (
        _it("FACTION", "f1", "Slave Traders"), _it("FACTION", "f2", "Other"),
        _it("AI_PACKAGE", "deliver", "Slaver deliver to work camp", {"signal func": 11}),
        _it("AI_PACKAGE", "wander", "Slaver Wandering", {"signal func": 0}),
        _it("AI_PACKAGE", "grab", "Slaver grab all the local prisoners", {"signal func": 10}),
        _it("AI_PACKAGE", "patrol", "Cannibal patrol map (short range)", {"signal func": 4}),
        _it("AI_PACKAGE", "retreat", "Cannibal Raid Retreat", {"signal func": 1}),
        _it("AI_PACKAGE", "home", "Cannibals at home", {"signal func": 5}),
        _it("AI_PACKAGE", "eat", "wander nests eat prisoners", {"signal func": 0}, {"inherits from": [("patrol", 0, 0, 0)]}),
        # squads: slaver (gets grab at 3), slaver with grab already, other faction with deliver, cannibals without / with home package
        _it("SQUAD_TEMPLATE", "sq1", "slavers", {}, {"faction": [("f1", 0, 0, 0)], "AI packages": [("deliver", 2, 0, 0), ("wander", 1, 0, 0)]}),
        _it("SQUAD_TEMPLATE", "sq2", "slavers with grab", {}, {"faction": [("f1", 0, 0, 0)], "AI packages": [("deliver", 2, 0, 0), ("grab", 3, 0, 0)]}),
        _it("SQUAD_TEMPLATE", "sq3", "other", {}, {"faction": [("f2", 0, 0, 0)], "AI packages": [("deliver", 2, 0, 0)]}),
        _it("SQUAD_TEMPLATE", "sq4", "nest wanderers", {}, {"AI packages": [("retreat", 2, 0, 0), ("patrol", 1, 0, 0)]}),
        _it("SQUAD_TEMPLATE", "sq5", "nest with home", {}, {"AI packages": [("retreat", 2, 0, 0), ("home", 0, 0, 0), ("patrol", 1, 0, 0)]}),
    ):
        c.M[it.sid] = it
    return c


def _dworld(broken=False):
    c = _pworld()
    ln = _it("DIALOGUE_LINE", "ln", "l", {"text0": "" if broken else "Bad slave!"})
    dg = _it("DIALOGUE", "dg", "d", {}, {"lines": [("ln", 0, 0, 0)]})
    c.M["ln"], c.M["dg"] = ln, dg
    ev = {36}
    for sid, name, evs, refs in (
            ("pk_pro", "Pro Slave Asshole Npc", [36], {}), ("pk_base", "slaver guard MAIN", [], {}),
            ("pk_mean", "Npc MEAN tough - Base", [36], {})):
        c.M[sid] = _it("DIALOGUE_PACKAGE", sid, name, {}, {"dialogs": [("dg", e, 0, 0) for e in evs], **refs})
    c.M["pk_pro"].refs["dialogs"] = [kmod.Ref("dg", 36, 0, 0)]
    for sid, name, pks in (("c_a", "gap", ["pk_base"]), ("c_b", "covered", ["pk_mean"]), ("c_c", "none", []), ("c_d", "shop", ["pk_shop"])):
        c.M[sid] = _it("CHARACTER", sid, name, {}, {"dialogue package": [(p, 0, 0, 0) for p in pks]})
    c.M["pk_shop"] = _it("DIALOGUE_PACKAGE", "pk_shop", "shopkeep", {}, {})
    c.M["sqd"] = _it("SQUAD_TEMPLATE", "sqd", "slaver crew", {}, {"faction": [("f1", 0, 0, 0)],
                                                               "leader": [("c_a", 1, 0, 0)], "squad": [("c_b", 1, 0, 0), ("c_c", 1, 0, 0), ("c_d", 1, 0, 0)]})
    return c


def pk_main():
    P = {"ai": {"enabled": True,
                "add_above": {"slaver_grab": {"package": "Slaver grab all the local prisoners", "when": "Slaver deliver to work camp",
                                              "factions": ["Slave Traders"], "has_signals": [10, 24]}},
                "replace_only": {"nest_eat": {"package": "wander nests eat prisoners", "replaces": "Cannibal patrol map (short range)", "other_signals": [1]}}},
         "dialogue": {"enabled": True, "skip_pkg_rx": "shop", "add": {"pro": {"package": "Pro Slave Asshole Npc", "factions": ["Slave Traders"], "gap_events": [36]}}}}
    c = _pworld()
    s = _Stream(c)
    c.M["pk_pro"] = _it("DIALOGUE_PACKAGE", "pk_pro", "Pro Slave Asshole Npc", {}, {})
    grimdark.packages(c, s, {"packages": {"ai": P["ai"]}})
    it = s.mb.items["sq1"]
    assert [(r.target, r.v0) for r in it.refs["AI packages"]] == [("grab", 3)], it.refs
    assert "sq2" not in s.mb.items and "sq3" not in s.mb.items
    e = s.mb.items["sq4"].refs["AI packages"]
    assert [(r.target, r.v0) for r in e if r.v0 != 0x7fffffff][:1] == [("eat", 1)] and any(r.target == "patrol" and (r.v0, r.v1, r.v2) == kmod.DELETED_REF for r in e), e
    assert "sq5" not in s.mb.items
    assert s.report["grimdark_pkg_ai_slaver_grab"] == 1 and s.report["grimdark_pkg_ai_skip_has_signal"] == 1
    assert s.report["grimdark_pkg_ai_nest_eat"] == 1 and s.report["grimdark_pkg_ai_skip_has_main"] == 1, dict(s.report)
    # switch off
    s0 = _Stream(_pworld())
    P0 = {"ai": dict(P["ai"], enabled=False), "dialogue": dict(P["dialogue"], enabled=False)}
    assert grimdark.packages(s0.ctx, s0, {"packages": P0}) == 0 and not s0.mb.items
    # dialogue: gap character gets it, covered / none / shop skipped
    cd = _dworld()
    sd = _Stream(cd)
    grimdark.packages(cd, sd, {"packages": {"dialogue": P["dialogue"]}})
    assert set(sd.mb.items) == {"c_a"} and sd.mb.items["c_a"].refs["dialogue package"][0].target == "pk_pro", set(sd.mb.items)
    assert sd.report["grimdark_pkg_dlg_pro"] == 1 and sd.report["grimdark_pkg_dlg_skip_covered"] == 1
    assert sd.report["grimdark_pkg_dlg_skip_no_package"] == 1 and sd.report["grimdark_pkg_dlg_skip_role"] == 1, dict(sd.report)
    # a package with a spoken line without text is skipped as broken
    cb = _dworld(broken=True)
    sb = _Stream(cb)
    grimdark.packages(cb, sb, {"packages": {"dialogue": P["dialogue"]}})
    assert not sb.mb.items and sb.report["grimdark_pkg_broken"] == 1, dict(sb.report)


if __name__ == "__main__":
    main()
