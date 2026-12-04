"""Start content stream: a start squad becomes a resident of its start town; the member who stands elsewhere is dropped; a row
with a missing record is skipped. Stubs, no game, no files written.
python -I -X utf8 tools/streams/test_start_content.py"""
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import start_content  # noqa: E402
from kmod import Ref  # noqa: E402


class It:
    def __init__(self, sid, tname, name, **refs):
        self.sid, self.type_name, self.name, self.refs, self.values = sid, tname, name, refs, {}


class Ctx:
    def __init__(self, items):
        self.M = {i.sid: i for i in items}


class S:
    def __init__(self):
        self.report = collections.Counter()
        self.calls = []
        self.mb = type("MB", (), {"items": {}})()

    def change(self, sid, set_refs=None, del_refs=None):
        self.calls.append((sid, set_refs, del_refs))
        return object()


def world():
    return Ctx([It("t", "TOWN", "Town", residents=[Ref("old", 1, 1, 0)]),
                It("q", "SQUAD_TEMPLATE", "Sq", leader=[Ref("a", 1, 0, 0)], squad=[Ref("b", 1, 0, 0), Ref("c", 1, 0, 0)]),
                It("a", "CHARACTER", "Lead"), It("b", "CHARACTER", "Queen"), It("c", "CHARACTER", "Mate")])


def test_adds_resident_and_drops_member():
    c, s = world(), S()
    start_content.apply(c, s, {"enabled": True, "rows": [{"town": "t", "squad": "q", "drop": ["Queen"]}]})
    assert s.report["startc_added"] == 1 and s.report["startc_dropped"] == 1, s.report
    town = [x for x in s.calls if x[0] == "t"][0]
    assert [r.target for r in town[1]["residents"]] == ["q"]
    sq = [x for x in s.calls if x[0] == "q"][0]
    assert sq[2]["squad"] == ["b"]


def test_missing_and_off():
    s = S()
    start_content.apply(world(), s, {"enabled": True, "rows": [{"town": "t", "squad": "nope", "drop": []}]})
    assert s.report["startc_skip"] == 1 and not s.calls
    s = S()
    start_content.apply(world(), s, {"enabled": False, "rows": []})
    assert s.report["startc_off"] == 1


def test_rules_rows_have_both_sids():
    R = start_content.load_rules()
    assert R["enabled"] and len(R["rows"]) == 2
    for r in R["rows"]:
        assert r["town"] and r["squad"]


if __name__ == "__main__":
    fails = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            try:
                f()
                print("ok  ", k)
            except AssertionError as e:
                fails += 1
                print("FAIL", k, e)
    sys.exit(1 if fails else 0)
