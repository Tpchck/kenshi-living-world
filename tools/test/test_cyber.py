"""T-014 step 2: cyber layer (tools/streams/cyber.py). The limb chance of a character follows the vanilla roll (keep entries against
robotic ones per slot), the per-slot chance gives the wanted share over four slots, prices keep the vanilla floor and rise with the
tier, the pool skips other races and stumps, and the build check rejects limb tiers above the place caps and a group above its ceiling."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import paths as _kp  # noqa: E402
import json
import os
import sys
import types

sys.path.insert(0, os.path.join(KMM_ROOT, "tools"))
sys.path.insert(0, os.path.join(KMM_ROOT, "tools", "streams"))
import cyber  # noqa: E402
from kmod import DELETED_REF, Ref  # noqa: E402

bad = []
M = {k: types.SimpleNamespace(type_name="LIMB_REPLACEMENT", values={"slot": sl}, name=k) for k, sl in
     (("keepA", 50), ("armA", 50), ("armA2", 50), ("keepL", 52), ("legL", 52))}
# vanilla-like list: left arm keep 980 against 20 robotic, left leg keep 980 against 20
refs = [Ref("keepA", -1, 980, 0), Ref("armA", 40, 20, 0), Ref("keepL", -1, 980, 0), Ref("legL", 40, 20, 0)]
kr = cyber.slot_odds(refs, M)
if kr != {50: (980, 20), 52: (980, 20)}:
    bad.append("slot_odds %s" % kr)
p = cyber.prob_any(kr)
if abs(p - (1 - 0.98 * 0.98)) > 1e-9:
    bad.append("prob_any %s" % p)
if cyber.limb_p(types.SimpleNamespace(refs={}), M) != 0.0:
    bad.append("no list must give 0")
dead = refs + [Ref("armA2", *DELETED_REF)]
if cyber.slot_odds(dead, M) != kr:
    bad.append("a deleted ref must not count")
# per-slot chance gives the wanted share over four slots
for share in (0.08, 0.14, 0.3):
    q = cyber.per_slot_q(share)
    if abs((1 - (1 - q) ** 4) - share) > 1e-9:
        bad.append("per_slot_q %s" % share)
# prices: vanilla floor, tier multiplier, rounded up to 50
if cyber.priced(500, 1.0) != 500 or cyber.priced(4000, 2.5) != 10000 or cyber.priced(9000, 5.0) != 45000 or cyber.priced(3500, 1.5) != 5250:
    bad.append("priced")
if cyber.priced(35000, 5.0, 50, 45000) != 45000 or cyber.priced(50000, 5.0, 50, 45000) != 50000:
    bad.append("price cap holds the multiplier, never goes below vanilla")
if cyber.priced(1010, 1.0) < 1010:
    bad.append("price below vanilla")
# a heavy stat penalty cuts the tier price: stats in the middle of the quality range, floor, vanilla price kept
PR = {"mult": {"T4": 5.0}, "round": 50, "cap": 45000, "penalty": {"heavy": 0.7, "floor": 0.5}}
leg = {"slot": 52, "athletics mult": 0.2, "athletics mult 1": 0.4, "stealth mult": 0.1, "stealth mult 1": 0.3, "dexterity mult": 0.1}
mild = {"slot": 50, "dexterity mult": 0.4, "dexterity mult 1": 1.0, "athletics mult": 0.1, "swimming mult": 0.1}
if cyber.priced_limb(leg, 10000, "T4", PR) != 22500:
    bad.append("a heavy penalty stops at the floor %s" % cyber.priced_limb(leg, 10000, "T4", PR))
if cyber.priced_limb(mild, 10000, "T4", PR) != 45000:
    bad.append("a penalty that max quality repairs keeps the price")
if cyber.priced_limb(leg, 30000, "T4", PR) != 30000:
    bad.append("the penalty never goes below the vanilla price")
R = cyber.rules()
mult = R["prices"]["mult"]
if not (mult["T0"] == 1.0 and all(mult[a] <= mult[b] for a, b in zip(cyber.TIERS, cyber.TIERS[1:])) and mult["T4"] >= 4.0 and R["prices"]["cap"] >= 40000):
    bad.append("price multipliers must start at 1 and rise to the top tier")
# the pool skips stumps, other races, off-world origins and unreachable limbs
ctx = types.SimpleNamespace(M={s: types.SimpleNamespace(values={"slot": 50}) for s in ("a", "b", "c", "d", "e")}, in_game=lambda s: True)
cat = [{"sid": "a", "type": "LIMB_REPLACEMENT", "name": "Scout Arm", "arms": "T2", "value": 4000, "origin": "generic"},
       {"sid": "b", "type": "LIMB_REPLACEMENT", "name": "Greenskin Arm", "arms": "T2", "value": 4000, "origin": "generic"},
       {"sid": "c", "type": "LIMB_REPLACEMENT", "name": "Ork Arm", "arms": "T2", "value": 4000, "origin": "xenos"},
       {"sid": "d", "type": "LIMB_REPLACEMENT", "name": "Human Arm Stump", "arms": "T0", "value": 0, "origin": "generic"},
       {"sid": "e", "type": "LIMB_REPLACEMENT", "name": "Old Arm", "arms": "T3", "value": 5000, "origin": "generic", "unreachable": "unreferenced"}]
rows = cyber.pool(ctx, R, cat)
if [r["sid"] for r in rows] != ["a"]:
    bad.append("pool %s" % [r["sid"] for r in rows])
if cyber.pick(rows, ["generic"], "T1"):
    bad.append("pick above the tier ceiling")
# config check: a shop above the town staff cap fails; the real rules pass
W = _kp.expand_root(json.load(open(os.path.join(KMM_ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8")))
if cyber.check_config(R, W):
    bad.append("real rules fail: %s" % cyber.check_config(R, W))
R2 = json.loads(json.dumps(R))
R2["shops"]["tech_hunters"]["max_tier"] = "T9"
W2 = {"place_caps": {"town_staff": {"max_arms": "T3"}}}
if not cyber.check_config(R2, W2):
    bad.append("shop above the staff cap must fail")
# group above its ceiling fails
gm = {"limbs": {"by_group": {"bandits": {"chars": 50, "share": 0.9, "with_list": 50}}}}
if not any("bandits" in e for e in cyber.check(gm)):
    bad.append("group above ceiling must fail")
if any("bandits" in e for e in cyber.check({"limbs": {"by_group": {"bandits": {"chars": 50, "share": 0.15, "with_list": 50}}}})):
    bad.append("group inside the ceiling must pass")
# rules sanity: shares rise from poor bandits to hunters; every group names factions
G = R["warbands"]["groups"]
if not (G["bandits_poor"]["share"] < G["bandits"]["share"] < G["mercenaries"]["share"] <= G["hunters"]["share"]):
    bad.append("shares must rise from poor bandits to mercenaries and hunters")
if any(not g["factions"] or not g["origins"] for g in G.values()):
    bad.append("a group without factions or origins")
# robot squads: own race or squad override counts, the faction's race list does not; a kit in pockets or vendors is seen
SN = types.SimpleNamespace
RM = {"sk": SN(type_name="CHARACTER", refs={"race": [Ref("robot")]}), "hu": SN(type_name="CHARACTER", refs={"race": [Ref("human")]}),
      "nr": SN(type_name="CHARACTER", refs={}), "kv": SN(type_name="VENDOR_LIST", refs={"items": [Ref("kit")]}),
      "pk": SN(type_name="CHARACTER", refs={"race": [Ref("robot")], "inventory": [Ref("kit")]})}
if not cyber.robot_squad(RM, SN(refs={"leader": [Ref("sk")]}), {"robot"}):
    bad.append("robot member not seen")
if cyber.robot_squad(RM, SN(refs={"leader": [Ref("hu")]}), {"robot"}) or cyber.robot_squad(RM, SN(refs={"leader": [Ref("nr")]}), {"robot"}):
    bad.append("a human or race-less squad is not a robot squad")
if not cyber.robot_squad(RM, SN(refs={"leader": [Ref("nr")], "race override": [Ref("robot")]}), {"robot"}):
    bad.append("race override not seen")
if not cyber.robot_squad(RM, SN(refs={"leader": [Ref("sk")], "squad": [Ref("hu")]}), {"robot"}):
    bad.append("mixed squad is a robot squad")
if not cyber._carries(RM, SN(refs={"vendors": [Ref("kv")]}), {"kit"}) or not cyber._carries(RM, SN(refs={"leader": [Ref("pk")]}), {"kit"}):
    bad.append("kit not seen")
if cyber._carries(RM, SN(refs={"leader": [Ref("sk")]}), {"kit"}):
    bad.append("no kit invented")
if not (R["robots"]["sid_base"] >= 829600 and set(R["robots"]["kits"])):
    bad.append("robots rules")
print("OK" if not bad else "FAIL " + " | ".join(bad))
sys.exit(1 if bad else 0)
