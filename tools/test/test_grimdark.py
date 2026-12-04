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
    print("ok test_grimdark")


if __name__ == "__main__":
    main()
