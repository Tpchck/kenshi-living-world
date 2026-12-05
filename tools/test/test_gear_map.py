"""T-006 step 2: gear map. check() fails the build on a vanilla model above T4 (scale calibration); the staff names pick the
right kind (surgeon before barman); _shared.is_guard keeps the atlas rule (guard AI package, exclusions by package and name)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import re
import sys
import types

sys.path.insert(0, KMM_ROOT + r"\tools")
sys.path.insert(0, KMM_ROOT + r"\tools\streams")
import _shared  # noqa: E402
import gear_map  # noqa: E402

bad = []
# calibration: planted vanilla model above T4 fails, a clean map passes
gm = {"calibration": {"armour:boots": {"T4": 2}, "_above_t4": []}}
if gear_map.check(gm):
    bad.append("clean calibration gave an error")
gm["calibration"]["_above_t4"] = ["Samurai Boots (armour:boots T5)"]
e = gear_map.check(gm)
if not (e and "Samurai Boots" in e[0]):
    bad.append("vanilla model above T4 did not fail: %s" % e)
# staff kinds
R = gear_map.rules()
sur, bar, ai = re.compile(R["surgeon_rx"], re.I), re.compile(R["barman_rx"], re.I), re.compile(R["staff_ai_rx"], re.I)


def kind(nm):
    return "surgeon" if sur.search(nm) else "barman" if bar.search(nm) else "shopkeeper"


for nm, want in (("Bar indie", "barman"), ("UC big bar", "barman"), ("bar plastic surgeon", "surgeon"), ("Adventure shop", "shopkeeper"),
                 ("Tech Hunter Merc barflies", "shopkeeper")):
    if kind(nm) != want:
        bad.append("staff kind of %r = %s, want %s" % (nm, kind(nm), want))
for a, want in (("(LB) Shop-24hr", True), ("Shop", True), ("Guard building, residents", False), ("hang out in a bar", False)):
    if bool(ai.search(a)) != want:
        bad.append("staff AI package %r: %s" % (a, not want))
# is_guard: the atlas rule
pk = {"g": "Gate guard -no turrets", "b": "Guard building 24hr service", "t": "patrol town 24hr"}
ctx = types.SimpleNamespace(M={k: types.SimpleNamespace(name=v) for k, v in pk.items()})


def squad(name, *ais):
    return types.SimpleNamespace(name=name, refs={"AI packages": [types.SimpleNamespace(target=a) for a in ais]})


for q, want in ((squad("UC gate", "g"), True), (squad("shop guards", "b"), False), (squad("town patrol", "t", "b"), True),
                (squad("Daniel", "g"), False), (squad("vagrant", "t"), False)):
    if _shared.is_guard(ctx, q) != want:
        bad.append("is_guard(%s) != %s" % (q.name, want))
# T-006 step 3: a planted bar/staff/resident cap violation fails the build; the shared squad kind and cap helpers agree
gm = {"calibration": {"_above_t4": []}, "cap_violations": {"count": 1, "first": ["1-x.mod 2-x.mod (Bar squad, bar): Relic Blade"]}}
e = gear_map.check(gm)
if not (e and "Relic Blade" in e[0]):
    bad.append("cap violation did not fail: %s" % e)
if gear_map.check({"calibration": {"_above_t4": []}, "cap_violations": {"count": 0, "first": []}}):
    bad.append("clean caps gave an error")
rec = {"b": types.SimpleNamespace(name="hang out in a bar"), "s": types.SimpleNamespace(name="Shop-24hr")}


def sq(name, *ais):
    return types.SimpleNamespace(name=name, refs={"AI packages": [types.SimpleNamespace(target=a, v0=0, v1=0, v2=0) for a in ais]})


for q, in_bar, in_town, want in ((sq("drinkers"), True, True, "bar"), (sq("traders", "s"), False, True, "staff:shopkeeper"),
                                 (sq("bar surgeon"), True, True, "staff:surgeon"), (sq("homeless", gear_map.BAR_AI), False, False, None),
                                 (sq("patrol"), False, True, None)):
    got = gear_map.squad_kind(rec.get, q, in_bar, in_town, R)
    if got != want:
        bad.append("squad_kind(%s, bar %s, town %s) = %s, want %s" % (q.name, in_bar, in_town, got, want))
import bar_caps  # noqa: E402
PC = bar_caps.rules()
if bar_caps.maker_over(PC["town_resident"]) or not bar_caps.maker_over(PC["bar"]):
    bad.append("maker cap: residents have none, bars cut makers above Edgewalkers")
if bar_caps.member_cats("resident") == bar_caps.member_cats("bar") or "leader" in bar_caps.member_cats("resident"):
    bad.append("resident cap must leave the leader")
# T-006 review fixes:
# 1. Sign-building shops get town gear cap
rec_bld = {"s": types.SimpleNamespace(name="Shop-24hr")}
sq_shop = types.SimpleNamespace(name="Shop clothes", refs={"AI packages": [types.SimpleNamespace(target="s", v0=0, v1=0, v2=0)]})
if not (gear_map.squad_kind(rec_bld.get, sq_shop, False, True, R) or "").startswith("staff:"):
    bad.append("sign-building shop squad kind was not staff:*")
gm = {"calibration": {"_above_t4": []}, "cap_violations": {"count": 1, "first": ["bld 1192 (Shop clothes, staff:shopkeeper): Relic Blade"]}}
e = gear_map.check(gm)
if not (e and "Relic Blade" in e[0]):
    bad.append("sign-building shop cap violation did not fail: %s" % e)
# 2. Relic carriers fit lore
MV = PC.get("move", {})
race_ok = re.compile(MV["carrier_race_rx"], re.I)
skip_rx = re.compile(MV["carrier_skip_rx"], re.I)
for rn, nm, want in (("Greenlander", "Nomad", True), ("Scorchlander", "Hunter", True), ("Shek", "Warrior", True),
                     ("Skeleton", "Drifter", False), ("Iron Drone", "Guard", False),
                     ("Greenlander", "Holy Slave", False), ("Greenlander", "Kid runaway", False),
                     ("Beak Thing", "Beak Thing", False), ("Fishman", "Fisher", False)):
    ok = bool(race_ok.search(rn)) and not bool(skip_rx.search(rn)) and not bool(skip_rx.search(nm))
    if ok != want:
        bad.append("carrier lore (%s, %s) = %s, want %s" % (rn, nm, ok, want))
town_rx = re.compile(MV["carrier_town_rx"], re.I)
for ais, want in (("Wandering from town to town KMM Retreat and refresh", True), ("hang out in a bar", True),
                  ("Patrol map (short range) LOOTING", False), ("passing town assault then occupy", False)):
    if bool(town_rx.search(ais)) != want:
        bad.append("carrier town packages (%s) = %s, want %s" % (ais, not want, want))
for origin, want in (("imperial:relic_sword", "imperial"), ("chaos:axe", "chaos"), ("kenshi:katana", "kenshi"), ("vanilla", "kenshi")):
    got = bar_caps._family(origin)
    if got != want:
        bad.append("_family(%s) = %s, want %s" % (origin, got, want))
# 3. Clones keep source edits (Reactive World edits preserved in copy_record)
class FakeBuilder:
    def __init__(self):
        self.items = {}
    def new(self, tname, name, sid=None):
        it = types.SimpleNamespace(type_name=tname, name=name, sid=sid, values={}, refs={})
        self.items[sid] = it
        return it

class FakeWorld:
    def __init__(self, data):
        self.data = data
    def get(self, sid):
        return self.data.get(sid)

src_sid = "100-test.mod"
rw_src = types.SimpleNamespace(
    type_name="CHARACTER", name="RW Guy", sid=src_sid,
    values={"rw_state": 1, "combat stats": 50},
    refs={"clothing": [types.SimpleNamespace(target="hat", v0=1, v1=100, v2=0)],
          "weapons": [types.SimpleNamespace(target="late_wp", v0=1, v1=100, v2=0)]}
)
fake_b = FakeBuilder()
fake_s = types.SimpleNamespace(mb=fake_b, new=fake_b.new)
fake_ctx = types.SimpleNamespace(M={"hat": True})   # hat in base M, late_wp only in late mods
fake_w = FakeWorld({src_sid: rw_src})
clone = bar_caps.copy_record(fake_ctx, fake_s, fake_w, src_sid, "clone_rw")
if clone.values.get("rw_state") != 1 or clone.values.get("combat stats") != 50:
    bad.append("copy_record dropped Reactive World values: %s" % clone.values)
if not any(r.target == "hat" for r in clone.refs.get("clothing", [])):
    bad.append("copy_record dropped live ref: %s" % clone.refs)
if any(r.target == "late_wp" for r in clone.refs.get("weapons", [])):
    bad.append("copy_record kept unresolvable late mod ref: %s" % clone.refs)
# T-006 step 5: lore profile share check (corridor +-0.05) and plain_share check
PR_TEST = {
    "enabled": True, "corridor": 0.05, "min_refs": 50, "min_role_refs": 50,
    "bands": {"low": ["T0", "T1"], "mid": ["T2", "T3"], "high": ["T4", "T5"], "relic": ["RELIC"]},
    "cultures": {
        "test_cult": {
            "_why": "test culture", "factions": ["Test Faction"],
            "plain_share": {"resident": 0.35},
            "shares": {"low": 0.30, "mid": 0.45, "high": 0.25, "relic": 0.00}
        }
    }
}
gm_ok = {"calibration": {"_above_t4": []}, "cells": [
    {"faction": "Test Faction", "role": "resident", "place": "town", "refs": {"T0": 15, "T1": 20, "T2": 25, "T3": 20, "T4": 20, "T5": 0, "RELIC": 0}},
    {"faction": "Test Faction", "role": "soldier", "place": "road", "refs": {"T0": 10, "T1": 15, "T2": 25, "T3": 20, "T4": 30, "T5": 0, "RELIC": 0}},
]}
_, pe_ok = gear_map.profile_check(gm_ok, PR_TEST)
if pe_ok:
    bad.append("clean profile gave errors: %s" % pe_ok)
gm_bad_band = {"calibration": {"_above_t4": []}, "cells": [
    {"faction": "Test Faction", "role": "resident", "place": "town", "refs": {"T0": 15, "T1": 20, "T2": 20, "T3": 15, "T4": 30, "T5": 0, "RELIC": 0}},
    {"faction": "Test Faction", "role": "soldier", "place": "road", "refs": {"T0": 5, "T1": 5, "T2": 20, "T3": 20, "T4": 50, "T5": 0, "RELIC": 0}},
]}
_, pe_band = gear_map.profile_check(gm_bad_band, PR_TEST)
if not (pe_band and any("high=" in e and "gap=" in e for e in pe_band)):
    bad.append("planted band gap did not fail: %s" % pe_band)
gm_bad_plain = {"calibration": {"_above_t4": []}, "cells": [
    {"faction": "Test Faction", "role": "resident", "place": "town", "refs": {"T0": 10, "T1": 10, "T2": 30, "T3": 25, "T4": 25, "T5": 0, "RELIC": 0}},
    {"faction": "Test Faction", "role": "soldier", "place": "road", "refs": {"T0": 20, "T1": 20, "T2": 20, "T3": 15, "T4": 25, "T5": 0, "RELIC": 0}},
]}
_, pe_plain = gear_map.profile_check(gm_bad_plain, PR_TEST)
if not (pe_plain and any("resident plain=" in e for e in pe_plain)):
    bad.append("planted plain_share gap did not fail: %s" % pe_plain)
# real profiles schema check: every culture has _why, factions, makes, wears, loots, ceiling, shares summing to ~1.0
PR_REAL = gear_map.profile_rules()
if not PR_REAL.get("enabled") or len(PR_REAL.get("cultures") or {}) < 12:
    bad.append("profiles missing or too few cultures")
for cid, cprof in (PR_REAL.get("cultures") or {}).items():
    for req_k in ("_why", "factions", "makes", "wears", "loots", "ceiling", "shares"):
        if req_k not in cprof:
            bad.append("profile %s missing %s" % (cid, req_k))
    ssum = sum((cprof.get("shares") or {}).values())
    if abs(ssum - 1.0) > 0.011:
        bad.append("profile %s shares sum=%.3f != 1.0" % (cid, ssum))
# T-009 step 5: save frequencies against the profile corridor and the gear map, with the cause of a difference
PR_F = dict(PR_TEST, freq={"enabled": True, "min_refs": 50, "strict": False})
gm_map_ok = {"cells": [{"faction": "Test Faction", "role": "resident", "place": "town",
                        "refs": {"T0": 15, "T1": 20, "T2": 25, "T3": 20, "T4": 20, "T5": 0, "RELIC": 0}}]}
fq_in = ("s1", {"Test Faction": {"arms": {"T0": 14, "T1": 17, "T2": 26, "T3": 21, "T4": 22}}})
fq_out = ("s1", {"Test Faction": {"arms": {"T0": 2, "T1": 3, "T2": 20, "T3": 15, "T4": 60}}})
rows, fe = gear_map.freq_compare(gm_map_ok, fq_in, PR_F)
if not (rows and not rows[0]["bands_out"] and not fe):
    bad.append("agreeing save flagged: %s %s" % (rows, fe))
rows, fe = gear_map.freq_compare(gm_map_ok, fq_out, PR_F)
if not (rows and rows[0]["bands_out"] and "engine spawn" in rows[0]["cause"] and not fe):
    bad.append("save gap with a good map not reported as spawn cause (and not an error): %s %s" % (rows, fe))
rows, fe = gear_map.freq_compare(gm_map_ok, fq_out, dict(PR_F, freq=dict(PR_F["freq"], strict=True)))
if not fe:
    bad.append("strict save gap did not fail")
gm_map_bad = {"cells": [{"faction": "Test Faction", "role": "resident", "place": "town",
                         "refs": {"T0": 2, "T1": 3, "T2": 20, "T3": 15, "T4": 60}}]}
rows, fe = gear_map.freq_compare(gm_map_bad, fq_out, PR_F)
if not (rows and rows[0]["cause"].startswith("data")):
    bad.append("map gap not reported as data cause: %s" % rows)
if gear_map.freq_compare(gm_map_ok, None, PR_F)[0] != [] and gear_map._load_freq("no/such/file.json") is not None:
    bad.append("missing save report must give no rows")
# T-009 step 4: role ceiling is reported per faction and role
PR_R = {"enabled": True, "corridor": 0.05, "min_refs": 50, "min_role_refs": 50,
        "cultures": {"c": {"factions": ["Test Faction"], "shares": {"low": 0.3, "mid": 0.45, "high": 0.25, "relic": 0.0},
                           "roles": {"resident": {"max_arms": "T3"}}}}}
gm_r = {"cells": [{"faction": "Test Faction", "role": "resident", "place": "town",
                   "refs": {"T0": 15, "T1": 15, "T2": 20, "T3": 20, "T4": 30, "T5": 0, "RELIC": 0}}]}
rep_r, _ = gear_map.profile_check(gm_r, PR_R)
if abs(rep_r["Test Faction"]["role_over"]["resident"]["over_share"] - 0.30) > 0.001:
    bad.append("role_over share: %s" % rep_r)
print("OK" if not bad else "FAIL " + " | ".join(bad))
sys.exit(1 if bad else 0)
