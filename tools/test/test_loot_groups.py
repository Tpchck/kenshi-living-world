"""T-009 step 3: faction loot groups (tools/loot_groups.py). A group is built from a profile, its trophy and trade origins and its
pocket lore groups follow the profile, a planted unknown lore group fails the check, and the real rules pass."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import sys

sys.path.insert(0, KMM_ROOT + r"\tools")
import loot_groups as LG  # noqa: E402

bad = []
prof = {"cultures": {"c1": {"factions": ["Alpha"], "makes": ["culture:Alpha"], "loots": ["culture:Beta"]}}}
lore = {"faction_culture_map": {"Alpha": {"lore_group": "culture:Alpha"}}}
loot = {"always_lore_groups": ["civilian"], "always_origins": ["generic", "selfmade"],
        "groups": {"c1": {"lore_groups": ["savage"], "dead_lore_groups": ["tech"], "tech": True}}}
t = LG.build(loot, prof, lore)
if LG.culture_of("Alpha", t) != "c1" or LG.culture_of("Nobody", t) is not None:
    bad.append("culture_of")
for o, kind, want in (("culture:Alpha", "make", True), ("culture:Beta", "make", False), ("culture:Beta", "loot", True),
                      ("culture:Beta", "trophy", True), ("culture:Gamma", "trophy", False), ("generic", "trophy", True),
                      ("selfmade", "make", True), ("imperial", "trade", False), ("culture:Beta", "trade", True)):
    if LG.gear_ok({"origin": o}, "c1", kind, t) != want:
        bad.append("gear_ok(%s, %s) != %s" % (o, kind, want))
if LG.gear_ok({"origin": "imperial"}, "no_such_culture", "trade", t) is not True:
    bad.append("a faction without a group must not be filtered")
for lg, kind, want in (("culture:Alpha", "dead", True), ("savage", "lair", True), ("tech", "dead", True), ("tech", "lair", False),
                       ("civilian", "dead", True), ("imperial", "dead", False)):
    if LG.lore_ok(lg, "c1", kind, t) != want:
        bad.append("lore_ok(%s, %s) != %s" % (lg, kind, want))
# a planted unknown lore group in a group fails the build check; a group without factions fails too
loot_bad = dict(loot, groups={"c1": {"lore_groups": ["no_such_group"]}})
e = LG.check(LG.build(loot_bad, prof, lore))
if not any("no_such_group" in x for x in e):
    bad.append("planted unknown lore group did not fail: %s" % e)
e = LG.check(LG.build(loot, {"cultures": {"c2": {"factions": [], "makes": []}}}, lore))
if not any("no factions" in x for x in e):
    bad.append("planted empty group did not fail: %s" % e)
# the real rules: every profile culture has a group with a reason, no error
real = LG.table()
if LG.check(real):
    bad.append("real loot rules: %s" % LG.check(real))
for cid, g in LG.rules()["groups"].items():
    if not g.get("_why"):
        bad.append("group %s without _why" % cid)
if set(real["groups"]) != set(LG._load("wardrobe")["profiles"]["cultures"]):
    bad.append("groups and profile cultures differ")
# lair treasure: a lair of a faction with a group gets its own list in the place of the common one; a tier with too few items keeps it
import types  # noqa: E402
sys.path.insert(0, KMM_ROOT + r"\tools\streams")
import loot_places  # noqa: E402
from kmod import Ref  # noqa: E402
made_items = {}


class FakeS:
    report = __import__("collections").Counter()
    mb = types.SimpleNamespace(items={"T1": types.SimpleNamespace(refs={"loot spawn": [Ref("common_junk", 6, 14, 0), Ref("common_rare", 0, 1, 0)]})}, filename="KMM_Fix.mod")

    def new(self, tname, name, sid=None, values=None, refs=None):
        made_items[sid] = (name, refs)
        return types.SimpleNamespace(sid=sid)


class FakeReg:
    def sid(self, key):
        return "9-" + key

    def save(self):
        pass


real_rules = LG.rules()
pool_ = [(50 + i, "item%d" % i, "n%d" % i) for i in range(20)] + [(3000 + i, "rare%d" % i, "r%d" % i) for i in range(3)]
ctx_ = types.SimpleNamespace(_treasure={"pool": pool_, "rules": {"seed": 1}, "owner": {"T1": "Dust Bandits"},
                                          "tiers": {"junk": ("common_junk", {"vmin": 1, "vmax": 150, "size": 10, "spawn": [6, 14]}),
                                                    "rare": ("common_rare", {"vmin": 2001, "vmax": 10000, "size": 5, "spawn": [0, 1]})}})
loot_places.apply(ctx_, FakeS(), {"reg": FakeReg()})
got = [r.target for r in FakeS.mb.items["T1"].refs["loot spawn"]]
if not (got[0].startswith("9-loot:lair:bandits_dust:junk") and got[1] == "common_rare"):
    bad.append("lair lists not swapped as planned: %s" % got)
if len(made_items.get("9-loot:lair:bandits_dust:junk", ("", {"items": []}))[1]["items"]) != 10:
    bad.append("lair list size: %s" % made_items)
# H2 homes: a resident squad used by towns of one culture gets that culture's shop list; a shared, trader or bar squad does not
def Q(sid, tn, values=None, refs=None):
    return types.SimpleNamespace(sid=sid, name=sid, type_name=tn, values=values or {}, refs=refs or {})


Fac = lambda sid, name: Q(sid, "FACTION", refs={})
Fac_d, Fac_u = Q("fd", "FACTION"), Q("fu", "FACTION")
Fac_d.name, Fac_u.name = "Dust Bandits", "United Cities"
V = lambda t: Ref(t, 1, 1, 0)
mods = {x.sid: x for x in [Fac_d, Fac_u,
        Q("own", "SQUAD_TEMPLATE", refs={"vendors": [V("l0")]}), Q("shared", "SQUAD_TEMPLATE", refs={"vendors": [V("l0")]}),
        Q("trader", "SQUAD_TEMPLATE", {"is trader": 1}, {"vendors": [V("l0")]}), Q("bar", "SQUAD_TEMPLATE", refs={"vendors": [V("l0")]})]}
towns = [Q("ta", "TOWN", refs={"faction": [Ref("fd")], "residents": [Ref("own"), Ref("shared"), Ref("trader")], "bar squads": [Ref("bar")]}),
         Q("tb", "TOWN", refs={"faction": [Ref("fu")], "residents": [Ref("shared"), Ref("bar")]})]
added = []


class HS:
    report = __import__("collections").Counter()

    def add_refs(self, sid, cat, refs):
        added.append((sid, cat, [r.target for r in refs]))


hctx = types.SimpleNamespace(M=mods, all=lambda tn: towns if tn == "TOWN" else [])
loot_places.apply_homes(hctx, HS(), {"bandits_dust": "SHOPLIST"})
if added != [("own", "vendors", ["SHOPLIST"])] or HS.report["loot_home_shared_skipped"] != 1:
    bad.append("homes: %s %s" % (added, dict(HS.report)))
print("OK" if not bad else "FAIL " + " | ".join(bad))
sys.exit(1 if bad else 0)
