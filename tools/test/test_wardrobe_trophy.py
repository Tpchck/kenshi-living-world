"""T-016 step 2: Bar Thugs wore the clothes of HN, UC, Shek and Ninja (without a loot group a faction takes its enemies' trophies);
they now have their own profile and a loot group that loots nobody. Emptying the trophy of every group-less faction was tried
and dropped: characters are shared across factions, and the profiled factions left their tier corridors."""
import json
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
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

# the real rules: Bar Thugs own a group made of selfmade gear and loot nothing
real = LG.table()
cid = LG.culture_of("Bar Thugs", real)
if cid is None:
    bad.append("Bar Thugs have no loot group")
else:
    g = real["groups"][cid]
    if g["loot"] or "selfmade" not in g["lore_groups"]:
        bad.append("Bar Thugs group: loot=%s lore=%s" % (sorted(g["loot"]), sorted(g["lore_groups"])))
    for o in ("culture:The Holy Nation", "culture:Shek Kingdom", "culture:United Cities"):
        if LG.gear_ok({"origin": o}, cid, "trophy", real):
            bad.append("Bar Thugs trophy admits " + o)

if bad:
    print("FAIL", bad)
    sys.exit(1)
print("OK test_wardrobe_trophy")
