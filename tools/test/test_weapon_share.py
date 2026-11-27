"""weapon_share: the engine's one roll per weapon slot (cumulative list), the added variants come out, nobody goes unarmed
more often than with the variants appended, the switch, equal bytes of two runs, protected and unique slots untouched."""
import collections
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import kmod  # noqa: E402
import weapon_share as WS  # noqa: E402
from kmod import Ref  # noqa: E402

bad = []


def check(ok, what):
    if not ok:
        bad.append(what)


check(WS.spans([20, 25, 25, 25, 20, 15]) == [20, 25, 25, 25, 5, 0], "spans: cumulative roll")
for prior in ([100], [100, 0, 20, 40], [20, 25, 25, 25, 20, 15], [5], [30, 20], [1, 99, 50], [40, 40, 40]):
    for added in ([30, 30], [30, 30, 30], [30]):
        now = WS.spans(prior + added)
        was, ours = WS.deal(prior, added, 35)
        got = WS.spans(was + ours)
        check(sum(got) == sum(now), "armed chance changed: %s %s" % (prior, added))
        check(got == was + ours, "a part is cut off: %s %s" % (prior, added))
        check(sum(ours) >= (sum(now) * 35 + 50) // 100 and all(ours), "variants below their share: %s %s" % (prior, added))
        for old, new, before in zip(prior, was, WS.spans(prior)):
            check(bool(new) == bool(before), "old ref came alive or died: %s -> %s" % (prior, was))
        check(sum(was) <= sum(WS.spans(prior)), "old refs grew: %s -> %s" % (prior, was))
check(WS.deal([100], [30, 30], 35) == ([65], [18, 17]), "full slot 65/35")
check(WS.deal([0], [30, 30], 35) == ([0], [30, 30]), "a slot with nothing armed stays")


def run(enabled):
    chars = {
        "plain": kmod.Item(0, 0, "Plain", "plain", 0, {}, {"weapons": [Ref("a", 1, 0, 100), Ref("b", 1, 0, 40), Ref("s", 1, 1, 80)]}),
        "relic": kmod.Item(0, 0, "Leader", "relic", 0, {}, {"weapons": [Ref("relic", 1, 0, 100)]}),
        "uniq": kmod.Item(0, 0, "Named", "uniq", 0, {"unique": True}, {"weapons": [Ref("a", 1, 0, 100)]}),
    }
    pending = [{"sid": sid, "refs": {"weapons": [Ref("x", 1, 0, 30), Ref("y", 1, 0, 30)]}, "dels": {}} for sid in chars]
    dealt = WS.apply(pending, chars, lambda t: True, lambda t: t == "relic", {"enabled": enabled, "added_share": 35},
                     collections.Counter())
    rows = {r["sid"]: ([(x.target, x.v0, x.v1, x.v2) for x in r.get("wrew", [])],
                       [(x.target, x.v0, x.v1, x.v2) for x in r["refs"]["weapons"]]) for r in pending}
    return dealt, rows


added_ = [("x", 1, 0, 30), ("y", 1, 0, 30)]
dealt, rows = run(True)
check(dealt == {"plain"}, "dealt: %s" % dealt)
check(rows["plain"] == ([("a", 1, 0, 65), ("b", 1, 0, 0)], [("x", 1, 0, 18), ("y", 1, 0, 17)]), "plain: %s" % (rows["plain"],))
check(rows["relic"] == ([], added_) and rows["uniq"] == ([], added_), "protected and unique slots changed")
off_dealt, off = run(False)
check(not off_dealt and all(v == ([], added_) for v in off.values()), "the switch off changes nothing")
check(json.dumps(run(True)[1], sort_keys=True).encode() == json.dumps(rows, sort_keys=True).encode(), "two runs differ")

# a later cut keeps the slot armed; with no live ref left the first zeroed one comes back, as an old dead ref did
before = [Ref("a", 1, 0, 65), Ref("b", 1, 0, 0), Ref("x", 1, 0, 18), Ref("y", 1, 0, 17)]
for cut in (("a",), ("x",), ("a", "x", "y")):
    left = [r for r in before if r.target not in cut]
    new = WS.refill(before, left)
    check(sum(WS.spans([new.get(r.target, r).v2 for r in left])) == 100, "refill after cut %s" % (cut,))

cfg = json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8"))["weapons"]["share"]
check("enabled" in cfg and 0 < cfg["added_share"] < 100, "rules: weapons.share")
for b in bad:
    print("FAIL", b)
print("test_weapon_share:", "FAIL" if bad else "OK")
sys.exit(1 if bad else 0)
