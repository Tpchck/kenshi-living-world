"""gear_balance: heavy elite armour on ordinary guards stays within the share under both pick models, the slot stays full,
the item stays on the list; the crown caps; the switches; equal results of two runs."""
import json
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys as _kp_sys  # noqa: E402
_kp_sys.path.insert(0, os.path.join(ROOT, "tools"))
import paths as _kp  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import gear_balance as GB  # noqa: E402

bad = []


def check(ok, what):
    if not ok:
        bad.append(what)


R = _kp.expand_root(json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8")))
G = R["guard_heavy"]
heavy = {"h", "i", "j"}
for slots in ([[("h", 60), ("a", 60), ("b", 17)]], [[("h", 60), ("a", 1)], [("i", 60), ("c", 100)], [("k", 1), ("j", 100)]]):
    new = GB.rare_heavy(slots, heavy, G["max_share"])
    got = [[(t, new.get(t, w)) for t, w in sl] for sl in slots]
    weighted = sum(w / max(100, sum(x for _, x in sl)) for sl in got for t, w in sl if t in heavy)
    rolled = sum(w / 100 for sl in got for t, w in sl if t in heavy)
    check(max(weighted, rolled) <= G["max_share"] / 100 + 1e-9, "share %s %s" % (weighted, rolled))
    check(all(w > 0 for sl in got for _, w in sl), "an item left the list: %s" % got)
    for old, sl in zip(slots, got):
        check(sum(w for _, w in sl) >= min(100, sum(w for _, w in old)), "the slot lost weight: %s" % sl)
    check(GB.rare_heavy(slots, heavy, G["max_share"]) == new, "two runs differ")
check(GB.rare_heavy([[("a", 60)]], heavy, 3) == {}, "no heavy item: no change")
check(re.search(G["name_rx"], "Caravan guard", re.I) and not re.search(G["name_rx"], "Samurai Captain", re.I), "name_rx")
C = json.load(open(os.path.join(ROOT, "rules", "streams", "relics.json"), encoding="utf-8"))["arms"]["item_scale"]
caps = C["1032-TEXT TEXTURE.mod"]["caps"]
check("enabled" in G and "enabled" in caps, "switches")
check(all(v <= (1.35 if k.endswith(" mult") else 25) for k, v in caps["max"].items()), "caps: %s" % caps["max"])
GB.apply(None, None, {"guard_heavy": {"enabled": False}}, None)   # off: touches nothing
for b in bad:
    print("FAIL", b)
print("test_gear_balance:", "FAIL" if bad else "OK")
sys.exit(1 if bad else 0)
