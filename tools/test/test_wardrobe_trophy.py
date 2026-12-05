"""T-016 step 2: Bar Thugs wore the clothes of HN, UC, Shek and Ninja (without a loot group a faction takes its enemies' trophies);
they are listed in wardrobe.json relations.no_trophy. Emptying the trophy of every group-less faction, and a Bar Thugs profile,
were tried and dropped: both moved the tier shaping of profiled factions out of their corridors."""
import json
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys as _kp_sys  # noqa: E402
_kp_sys.path.insert(0, os.path.join(ROOT, "tools"))
import paths as _kp  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "tools"))
import loot_groups as LG  # noqa: E402

bad = []
src = open(os.path.join(ROOT, "tools", "streams", "wardrobe.py"), encoding="utf-8").read()
m = re.search(r"def pools\(fname\):(.*?)P_ = \{", src, re.S)
body = m.group(1) if m else ""
if "trophy = [y for y in trophy if LG.gear_ok(y, LG.culture_of(fname), \"trophy\")]" not in body:
    bad.append("pools(): the trophy of a faction with a loot group is filtered by its group")

# the pool rule on stub rows: culture-less faction -> no enemy culture items; a faction with a group keeps what the group loots
t = LG.build({"always_origins": ["generic", "selfmade"], "groups": {}},
             {"cultures": {"c1": {"factions": ["Alpha"], "makes": ["culture:Alpha"], "loots": ["culture:Beta"]}}}, {"faction_culture_map": {}})
enemy = [{"origin": "culture:Beta"}, {"origin": "culture:Gamma"}, {"origin": "selfmade"}]
none_ = [y for y in enemy if LG.culture_of("Nobody", t)] if LG.culture_of("Nobody", t) else []
if none_:
    bad.append("stub: culture-less faction kept trophy rows")
kept = [y["origin"] for y in enemy if LG.gear_ok(y, LG.culture_of("Alpha", t), "trophy", t)]
if kept != ["culture:Beta", "selfmade"]:
    bad.append("stub: group trophy %s" % kept)

# the real rules: Bar Thugs are listed with no trophy pool, and the pool rule reads that list first
W = _kp.expand_root(json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8")))
if "Bar Thugs" not in (W["relations"].get("no_trophy") or []):
    bad.append("wardrobe.json relations.no_trophy lacks Bar Thugs")
if 'if fname in (tr.get("no_trophy") or ()):' not in body:
    bad.append("pools(): relations.no_trophy is not read")

if bad:
    print("FAIL", bad)
    sys.exit(1)
print("OK test_wardrobe_trophy")
