"""Cyber layer in data (T-014 step 2, ADR 0006): bodies as goods and augmented warbands. Rules: rules/streams/cyber.json.

Engine levers (docs/engine/data-fcs.md, fcs.def):
  CHARACTER `robot limbs`  LIMB_REPLACEMENT (val0 quality, val1 relative chance; quality < 0 = keep the own limb): the engine rolls
                           every limb slot alone among the entries listed for that slot. 427 vanilla characters carry such a list
                           (Dummy limbs with quality -1 and weight 940-980 against 2-60 per robotic entry).
  VENDOR_LIST `robotics`   LIMB_REPLACEMENT (val0 relative chance): limbs a shop or a loot spawn holds.
  SQUAD_TEMPLATE `vendors` VENDOR_LIST: what a squad carries (trader stock, camp or patrol loot).
  LIMB_REPLACEMENT `value` the price.
CHARACTER `inventory` takes ITEM only, so limbs are carried through squad vendors, never through pockets.

apply(ctx, s, syn) runs in tools/streams/fix.py after loot_places: prices by arms tier, one limb shop list per culture, a limb loot
list on slaver and manhunter squads, limbs in lair treasure lists, and the augmented warbands. Everything is sorted before any
random draw and seeded by rules `seed`, so a rebuild gives the same world. limb_p(item, M) is the expected share of a character with
a robotic limb (the gear map reports it per culture); check(gm) is the build check.
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import paths as _kp  # noqa: E402
import collections
import json
import math
import os
import random
import re
import zlib

import loot_groups as LG
import kmod
from kmod import DELETED_REF, F32, Ref

ROOT = KMM_ROOT
SLOTS = (50, 51, 52, 53)   # LimbSlot: two arms, then two legs
ARM_STATS = ("dexterity", "ranged", "strength", "thievery")   # swimming stays out: the fcs.def default of every limb is 0.75
LEG_STATS = ("athletics", "stealth")
TIERS = ("T0", "T1", "T2", "T3", "T4")
_RANK = {t: i for i, t in enumerate(TIERS)}


def rules():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "cyber.json"), encoding="utf-8"))


def tier_rank(t):
    return _RANK.get(t, 9)


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != DELETED_REF]


def slot_odds(refs, M):
    """-> ({slot: (keep weight, robotic weight)}). Entries of one slot compete by val1; quality below 0 keeps the own limb."""
    kr = {}
    for r in _live(refs):
        t = M.get(r.target)
        if t is None or t.type_name != "LIMB_REPLACEMENT":
            continue
        sl = t.values.get("slot")
        k, x = kr.get(sl, (0, 0))
        w = max(0, r.v1)
        kr[sl] = (k + w, x) if r.v0 < 0 else (k, x + w)
    return kr


def prob_any(kr):
    """Chance that a character rolls at least one robotic limb (slots independent)."""
    keep = 1.0
    for k, x in kr.values():
        if k + x > 0:
            keep *= k / float(k + x)
    return 1.0 - keep


def limb_p(item, M):
    """Expected chance that this CHARACTER gets a robotic limb (0 when it has no robot limbs list)."""
    refs = item.refs.get("robot limbs") if item is not None else None
    return round(prob_any(slot_odds(refs, M)), 4) if refs else 0.0


def per_slot_q(share):
    """Chance per limb slot that makes the chance of at least one robotic limb of four slots equal to share."""
    return 1.0 - (1.0 - share) ** 0.25


def priced(value, mult, rnd=50, cap=None):
    """New price: the vanilla price times the tier multiplier, rounded up to rnd, held at cap, never below the vanilla price."""
    new = int(math.ceil(value * mult / float(rnd))) * rnd
    if cap:
        new = min(new, int(cap))
    return max(int(value), new)


def penalty_factor(values, rule):
    """Price share a limb keeps for its stat penalties. Each slot stat is read in the middle of its quality range (the mean of
    "X mult" and "X mult 1", fcs.def). A limb whose worst stat is below rule `heavy` loses the mean penalty over the stats of
    its slot (a stat at or above 1 counts as none), never below `floor`; others keep 1."""
    if not rule:
        return 1.0
    keys = ARM_STATS if values.get("slot") in SLOTS[:2] else LEG_STATS
    mults = [(float(values.get(k + " mult", 1.0)) + float(values.get(k + " mult 1", 1.0))) / 2.0 for k in keys]
    if min(mults) >= rule["heavy"] - 1e-6:
        return 1.0
    share = sum(max(0.0, 1.0 - m) for m in mults) / len(mults)
    return max(float(rule["floor"]), 1.0 - share)


def priced_limb(values, value, tier, PR):
    """The tier price (priced) cut by the penalty factor, rounded up to the step, never below the vanilla price."""
    rnd = PR.get("round", 50)
    new = priced(value, PR["mult"][tier], rnd, PR.get("cap"))
    k = penalty_factor(values, PR.get("penalty"))
    if k < 1.0:
        new = max(int(value), int(math.ceil(round(new * k, 3) / float(rnd))) * rnd)
    return new


def pool(ctx, R, cat=None):
    """Sorted catalog limbs a culture may sell, carry or wear: [{sid, name, tier, slot, origin, value}]."""
    P = R["pool"]
    skip_o, skip_n = set(P["skip_origins"]), re.compile(P["skip_name_rx"], re.I)
    try:
        cat = cat if cat is not None else json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]
        excl = {x["sid"] for x in json.load(open(os.path.join(ROOT, "data", "catalog_excluded.json"), encoding="utf-8"))["items"]}
    except (OSError, ValueError, KeyError):
        return []
    out = []
    for x in cat:
        if x.get("type") != "LIMB_REPLACEMENT" or x["sid"] not in ctx.M or not ctx.in_game(x["sid"]) or x["sid"] in excl:
            continue
        if x.get("unreachable") or x.get("arms") not in P["tiers"] or not (x.get("value") or 0) > 0:
            continue
        if x.get("origin") in skip_o or skip_n.search(x.get("name") or ""):
            continue
        sl = ctx.M[x["sid"]].values.get("slot")
        if sl in SLOTS:
            out.append({"sid": x["sid"], "name": x.get("name"), "tier": x["arms"], "slot": sl, "origin": x.get("origin"), "value": int(x["value"])})
    return sorted(out, key=lambda p: (p["sid"]))


def pick(rows, origins, max_tier, min_tier="T0", slot=None):
    return [p for p in rows if p["origin"] in origins and tier_rank(min_tier) <= tier_rank(p["tier"]) <= tier_rank(max_tier)
            and (slot is None or p["slot"] == slot)]


def _weights(R, rows):
    return [(p["sid"], int(R["tier_weight"][p["tier"]])) for p in rows]


def apply_prices(ctx, s, R):
    PR = R.get("prices") or {}
    if not PR.get("enabled"):
        return
    for it in sorted(ctx.all("LIMB_REPLACEMENT"), key=lambda i: i.sid):
        v = it.values.get("value")
        arms = _tier_of(it.sid)
        if not isinstance(v, int) or v <= 0 or arms not in PR["mult"]:
            continue
        new = priced_limb(it.values, v, arms, PR)
        if new < priced(v, PR["mult"][arms], PR.get("round", 50), PR.get("cap")):
            s.report["cyber_price_penalty_cut"] += 1
        vals = {}
        if new > v:
            vals["value"] = new
            s.report["cyber_price_raised"] += 1
        v1 = it.values.get("value 1")
        if isinstance(v1, int):
            top = max(new, priced_limb(it.values, v1, arms, PR))
            if top > v1:
                vals["value 1"] = top
        if vals:
            s.change(it.sid, values=vals)
        s.report["cyber_price_tier:" + arms] += 1


_TIER_CACHE = {}


def _tier_of(sid):
    if not _TIER_CACHE:
        try:
            for x in json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]:
                if x.get("type") == "LIMB_REPLACEMENT":
                    _TIER_CACHE[x["sid"]] = x.get("arms")
        except (OSError, ValueError, KeyError):
            pass
        _TIER_CACHE.setdefault("_", None)
    return _TIER_CACHE.get(sid)


def _reg(s, syn):
    import synergy
    return syn["reg"] if syn else synergy._Reg(s.mb.filename)


def _limb_list(s, reg, key, name, rows, R, count, items):
    rng = random.Random(int(R["seed"]) + zlib.crc32(key.encode()))
    rows = sorted(rows, key=lambda p: p["sid"])
    chosen = []
    pool_ = list(rows)
    while pool_ and len(chosen) < items:   # weighted draw without repeats, heavy tiers rarer
        w = [int(R["tier_weight"][p["tier"]]) for p in pool_]
        p = rng.choices(pool_, weights=w)[0]
        chosen.append(p)
        pool_.remove(p)
    if not chosen:
        return None, []
    vl = s.new("VENDOR_LIST", name, sid=reg.sid(key),
               values={"items count": int(count), "money item prob": F32(0.0), "money item min": 0, "money item max": 0},
               refs={"robotics": [Ref(p["sid"], int(R["tier_weight"][p["tier"]]), 0, 0) for p in sorted(chosen, key=lambda p: p["sid"])]})
    return vl, chosen


def _squads_of(ctx, tbl, cid, trader=None):
    M = ctx.M
    out = []
    for sq in sorted(ctx.all("SQUAD_TEMPLATE"), key=lambda q: q.sid):
        if not sq.refs.get("faction") or sq.refs["faction"][0].target not in M:
            continue
        if LG.culture_of(M[sq.refs["faction"][0].target].name, tbl) != cid:
            continue
        if trader is None or bool(sq.values.get("is trader")) == trader:
            out.append(sq)
    return out


def apply_shops(ctx, s, reg, R, rows):
    SH = R.get("shops") or {}
    if not SH.get("enabled"):
        return
    tbl = LG.table()
    for cid in sorted(k for k in SH if isinstance(SH[k], dict)):
        C = SH[cid]
        traders = [q for q in _squads_of(ctx, tbl, cid, True)]
        if not traders or tbl["groups"].get(cid, {}).get("shop") is False:
            s.report["cyber_shop_no_traders:" + cid] += 1
            continue
        vl, chosen = _limb_list(s, reg, "cyber:shop:" + cid, "KMM Limb shop " + cid, pick(rows, C["origins"], C["max_tier"]), R,
                                SH.get("items_count", 5), int(C["items"]))
        if vl is None:
            s.report["cyber_shop_empty:" + cid] += 1
            continue
        for sq in traders:
            ex = sq.refs.get("vendors") or []
            v = (ex[0].v0, ex[0].v1, ex[0].v2) if ex else (1, 1, 0)
            s.add_refs(sq.sid, "vendors", [Ref(vl.sid, *v)])
            s.report["cyber_shop_squads"] += 1
        s.report["cyber_shop_lists"] += 1
        s.report["cyber_shop_limbs"] += len(chosen)


def apply_loot(ctx, s, reg, R, rows):
    LT = R.get("loot") or {}
    if not LT.get("enabled"):
        return
    tbl = LG.table()
    for cid in sorted(LT.get("cultures") or {}):
        C = LT["cultures"][cid]
        vl, chosen = _limb_list(s, reg, "cyber:loot:" + cid, "KMM Limb loot " + cid, pick(rows, C["origins"], C["max_tier"]), R,
                                LT.get("items_count", 2), int(C["items"]))
        if vl is None:
            s.report["cyber_loot_empty:" + cid] += 1
            continue
        for sq in _squads_of(ctx, tbl, cid):
            s.add_refs(sq.sid, "vendors", [Ref(vl.sid, int(LT.get("chance", 60)), 0, 0)])
            s.report["cyber_loot_squads"] += 1
        s.report["cyber_loot_lists"] += 1


def apply_lairs(ctx, s, R, rows):
    LA = R.get("lairs") or {}
    made = getattr(ctx, "_loot_lair_lists", None) or {}
    if not LA.get("enabled"):
        return
    for (cid, tier), sid in sorted(made.items()):
        C = (LA.get("cultures") or {}).get(cid)
        if not C or tier not in LA["tiers"] or not sid:
            continue
        cand = sorted(pick(rows, C["origins"], C["max_tier"], C.get("min_tier", "T0")), key=lambda p: p["sid"])
        rng = random.Random(int(R["seed"]) + zlib.crc32(("lair:%s:%s" % (cid, tier)).encode()))
        chosen = rng.sample(cand, min(int(C["items"]), len(cand)))
        if chosen:
            s.add_refs(sid, "robotics", [Ref(p["sid"], int(R["tier_weight"][p["tier"]]), 0, 0) for p in sorted(chosen, key=lambda p: p["sid"])])
            s.report["cyber_lair_lists"] += 1
            s.report["cyber_lair_limbs"] += len(chosen)


def memberships(ctx, WB):
    """-> {character sid: [(group or None, forbidden, places)]} over the squads the world spawns (gear map places and roles).
    forbidden = the character also serves as bar or town staff, unique, elite or a town guard (place caps keep those alone)."""
    import _shared
    import gear_map
    W = gear_map._world(ctx)
    places, hint, bar = gear_map.squad_places(ctx, W)
    MV = gear_map.view(ctx)
    GR = gear_map.rules()
    fac_group = {f: g for g, G in sorted(WB["groups"].items()) for f in G["factions"]}
    elite_mod = GR.get("elite_mod", "KMM_Elite.mod")
    out = collections.defaultdict(list)
    for q, pls in sorted(places.items()):
        sq = MV[q]
        fr = [r for r in _live(sq.refs.get("faction", [])) if r.target in MV]
        fac = MV[fr[0].target].name if fr else (MV[hint[q]].name if hint.get(q) in MV else None)
        group = fac_group.get(fac)
        in_town = "town" in pls
        sk = gear_map.squad_kind(MV.get, sq, q in bar, in_town, GR)
        sq_forbidden = bool(sk) or sq.type_name == "UNIQUE_SQUAD_TEMPLATE" or ctx.origin.get(q, "") == elite_mod or \
            q.endswith("-" + elite_mod) or (in_town and _shared.is_guard(ctx, sq))
        for cat in gear_map.MEMBERS:
            for r in _live(sq.refs.get(cat, [])):
                c = MV.get(r.target)
                if c is None or c.type_name != "CHARACTER" or not ctx.in_game(r.target):
                    continue
                out[r.target].append((group, sq_forbidden or c.values.get("unique") is True, frozenset(pls)))
    ctx._gm_view = None   # the gear map builds its own view after the streams
    return out


def apply_warbands(ctx, s, R, rows):
    WB = R.get("warbands") or {}
    if not WB.get("enabled"):
        return
    M = ctx.M
    dummy = {}
    for it in sorted(ctx.all("LIMB_REPLACEMENT"), key=lambda i: i.sid):
        if (it.name or "").startswith("Dummy") and it.values.get("slot") in SLOTS:
            dummy.setdefault(it.values["slot"], it.sid)
    if set(dummy) != set(SLOTS):
        s.report["cyber_warbands_no_dummy"] += 1
        return
    skip_race = re.compile(WB["skip_race_rx"], re.I)
    by_ch = memberships(ctx, WB)
    tier_place = WB["tier_by_place"]
    for ch in sorted(by_ch):
        mem = by_ch[ch]
        groups = [g for g, forb, pl in mem if g]
        if not groups or any(forb for g, forb, pl in mem):
            if groups:
                s.report["cyber_warband_skipped_staff_or_unique"] += 1
            continue
        c = M.get(ch)
        if c is None or c.values.get("slave") or c.values.get("unique") is True or c.values.get("mesh"):
            continue
        if any(skip_race.search(M[r.target].name or "") for r in c.refs.get("race", []) if r.target in M):
            s.report["cyber_warband_skipped_race"] += 1
            continue
        g = max(sorted(set(groups)), key=lambda x: (WB["groups"][x]["share"], x))
        G = WB["groups"][g]
        cap = min([tier_rank(G["max_tier"])] + [tier_rank(tier_place.get(p, "T3")) for _, _, pls in mem for p in pls])
        s.report["cyber_warband_eligible:" + g] += 1
        refs = _live(c.refs.get("robot limbs", []))
        kr = slot_odds(refs, M)
        p0 = prob_any(kr)
        if p0 >= G["share"] - 0.005:
            s.report["cyber_warband_enough:" + g] += 1
            s.report["cyber_warband_p_permille:" + g] += int(round(p0 * 1000))
            continue
        q = per_slot_q(G["share"])
        have = {r.target for r in refs}
        new = []
        for sl in SLOTS:
            k, x = kr.get(sl, (0, 0))
            if k == 0 and x == 0:
                new.append(Ref(dummy[sl], -1, 1000, 0))
                k = 1000
            if k == 0:
                continue   # the vanilla list always fits this slot with a limb: left as it is
            deficit = k * q / (1.0 - q) - x
            if deficit < 1:
                continue
            cand = [p for p in pick(rows, G["origins"], TIERS[cap] if cap < len(TIERS) else "T4", slot=sl) if p["sid"] not in have]
            if not cand:
                s.report["cyber_warband_no_limb:" + g] += 1
                continue
            rng = random.Random(int(R["seed"]) + zlib.crc32(("%s:%s" % (ch, sl)).encode()))
            n = min(2, len(cand))
            got = []
            while len(got) < n:
                p = rng.choices(cand, weights=[int(R["tier_weight"][p["tier"]]) for p in cand])[0]
                got.append(p)
                cand = [x_ for x_ in cand if x_ is not p]
            for p in sorted(got, key=lambda p: p["sid"]):
                new.append(Ref(p["sid"], int(R["quality"][p["tier"]]), max(1, int(round(deficit / len(got)))), 0))
            kr[sl] = (k, x + deficit)
        if not new:
            continue
        s.change(ch, set_refs={"robot limbs": new})
        s.report["cyber_warband_raised:" + g] += 1
        s.report["cyber_warband_p_permille:" + g] += int(round(prob_any(kr) * 1000))


def dummies(ctx):
    """{slot: sid} of the "keep the own limb" entries of the four limb slots."""
    out = {}
    for it in sorted(ctx.all("LIMB_REPLACEMENT"), key=lambda i: i.sid):
        if (it.name or "").startswith("Dummy") and it.values.get("slot") in SLOTS:
            out.setdefault(it.values["slot"], it.sid)
    return out


def returned_limbs(ctx, s, ch, faction, rank, key, R=None, rows=None, only_slot=None):
    """A09 (rules/streams/cyber.json returned): a fighter who comes back (town veteran, gang survivor) carries the mark of
    his side and rank on one limb of his own new record `ch`: a metal limb for the cultures that wear metal (grade held by
    culture and rank; a chance below 100 competes with the own limb), a missing arm for the cultures that do not. Other
    cultures and skipped races stay as they are. only_slot: the metal goes on that limb or nowhere. Seeded by `key`. -> "metal", "stump" or None."""
    R = R or rules()
    RT = R.get("returned") or {}
    if not (R.get("enabled") and RT.get("enabled")):
        return None
    K = RT["ranks"].get(rank)
    if not K:
        return None
    skip = re.compile(R["warbands"]["skip_race_rx"], re.I)
    if any(skip.search(ctx.M[r.target].name or "") for r in _live(ch.refs.get("race", [])) if r.target in ctx.M):
        s.report["limbs_skip_race"] += 1
        return None
    cid = LG.culture_of(faction, LG.table())
    C = RT["metal"].get(cid)
    if C is None and cid not in RT["stump_cultures"]:   # a faction without a culture row: its warband group decides
        C = next((G for _, G in sorted(R["warbands"]["groups"].items()) if faction in G["factions"]), None)
    rng = random.Random(int(R["seed"]) + zlib.crc32(("returned:%s" % key).encode()))

    def own_slot(slot):
        """Drop what the copied record already says about this limb: its limb list and its starting damage."""
        part = RT["body_parts"][str(slot)]
        for cat, gone in (("robot limbs", lambda r: r.target in ctx.M and ctx.M[r.target].values.get("slot") == slot),
                          ("starting health", lambda r: r.target == part)):
            ch.refs[cat] = [r for r in ch.refs.get(cat, []) if not gone(r)]

    if C:
        dummy = dummies(ctx)
        if set(dummy) != set(SLOTS):
            s.report["limbs_no_dummy"] += 1
            return None
        rows = pool(ctx, R) if rows is None else rows
        cap = TIERS[min(tier_rank(C["max_tier"]), tier_rank(K["max_tier"]))]
        slots = [sl for sl in SLOTS if only_slot in (None, sl) and pick(rows, C["origins"], cap, slot=sl)]
        if not slots:
            s.report["limbs_no_limb:" + str(cid)] += 1
            return None
        slot = rng.choice(slots)
        cand = pick(rows, C["origins"], cap, slot=slot)
        p = rng.choices(cand, weights=[int(R["tier_weight"][x["tier"]]) for x in cand])[0]
        chance = int(K["chance"])
        own_slot(slot)
        new = [Ref(p["sid"], int(R["quality"][p["tier"]]), chance, 0)]
        if chance < 100:
            new.append(Ref(dummy[slot], -1, 100 - chance, 0))
        ch.refs["robot limbs"] = ch.refs.get("robot limbs", []) + new
        s.report["limbs_metal:" + rank] += 1
        s.report["limbs_metal_tier:" + p["tier"]] += 1
        return "metal"
    if cid in RT["stump_cultures"] and rng.randrange(100) < int(K.get("stump_chance", 0)):
        slot = rng.choice(SLOTS[:2])   # an arm: a squad that walks keeps its legs
        own_slot(slot)
        ch.refs["starting health"] = ch.refs.get("starting health", []) + [
            Ref(RT["body_parts"][str(slot)], int(RT["stump_value"]), 100, 0)]
        s.report["limbs_stump:" + rank] += 1
        return "stump"
    s.report["limbs_unchanged:" + rank] += 1
    return None


def check_config(R, wardrobe_rules):
    """Build errors of the rules: a limb tier above the T-006 place caps (shops and loot sit in towns, warbands walk the roads)."""
    err = []
    PC = wardrobe_rules.get("place_caps") or {}
    staff = tier_rank((PC.get("town_staff") or {}).get("max_arms", "T4"))
    for cid, C in sorted((R.get("shops") or {}).items()):
        if isinstance(C, dict) and "max_tier" in C and tier_rank(C["max_tier"]) > staff:
            err.append("CYBER: limb shop of %s reaches %s, above the town staff cap" % (cid, C["max_tier"]))
    for place, t in sorted((R.get("warbands") or {}).get("tier_by_place", {}).items()):
        if place == "town" and tier_rank(t) > tier_rank((PC.get("town_resident") or {}).get("max_arms", "T5")):
            err.append("CYBER: warband limbs in towns reach %s, above the town resident cap" % t)
    return err


def check(gm):
    """Build errors of the gear map limb report: a warband group far above its ceiling share is a data error."""
    R = rules()
    if not R.get("enabled"):
        return []
    wr = _kp.expand_root(json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8")))
    err = check_config(R, wr)
    top = float((R.get("warbands") or {}).get("max_share_check", 1.0))
    for g, v in sorted(((gm.get("limbs") or {}).get("by_group") or {}).items()):
        if v["chars"] >= 10 and v["share"] > top:
            err.append("CYBER: group %s holds %.0f%% characters with robotic limbs (ceiling %.0f%%)" % (g, 100 * v["share"], 100 * top))
    return err


def _robot_races(ctx):
    return {r.sid for r in ctx.all("RACE") if r.values.get("is robot") and r.values.get("playable")}


def robot_squad(M, sq, robots):
    """True when a member of the squad template is of a robot race by its own record or the squad's race override (the faction's
    race list is not a fallback here: a human squad of a faction that also fields skeletons gets nothing)."""
    for cat in ("leader", "squad", "squad2", "choosefrom list"):
        for r in sq.refs.get(cat, []):
            c = M.get(r.target)
            if c is None or c.type_name != "CHARACTER":
                continue
            races = c.refs.get("race") or sq.refs.get("race override") or []
            if any(x.target in robots for x in races):
                return True
    return False


def _carries(M, sq, kits):
    """The squad already holds a repair kit: in a vendor list of its own or in a member's pockets."""
    for r in sq.refs.get("vendors", []):
        v = M.get(r.target)
        if v is not None and any(x.target in kits for cat in v.refs.values() for x in cat):
            return True
    for cat in ("leader", "squad", "squad2", "choosefrom list"):
        for r in sq.refs.get(cat, []):
            c = M.get(r.target)
            if c is not None and any(x.target in kits for x in c.refs.get("inventory", [])):
                return True
    return False


class _Fixed:
    """Sid source of fixed numbers (sid_base + offset, KMM_Fix), so the sequential registry does not move."""
    def __init__(self, filename, base, keys):
        self.f, self.n = filename, {k: int(base) + i for i, k in enumerate(keys)}

    def sid(self, key):
        return "%d-%s" % (self.n[key], self.f)


def apply_robots(ctx, s, R, rows):
    """Robot squads (skeleton race members) that carry no repair kit get one list of existing repair kits and one of spare robotic
    limbs on their squad vendors (camp or patrol loot, dropped when they die), so the repair tasks of the NPC repair mods
    (rules behavior skeleton_repair) have kits to use and a fallen skeleton leaves parts. Traders keep their shops."""
    RB = R.get("robots") or {}
    if not RB.get("enabled"):
        return
    M = ctx.M
    reg = _Fixed(s.mb.filename, RB["sid_base"], ("cyber:robot:kits", "cyber:robot:limbs"))
    kit_refs = [Ref(k, int(w), 0, 0) for k, w in sorted((RB.get("kits") or {}).items()) if k in M and ctx.in_game(k)]
    if not kit_refs:
        s.report["cyber_robot_no_kits"] += 1
        return
    kits = {r.target for r in kit_refs}
    vl_kit = s.new("VENDOR_LIST", "KMM Robot repair kits", sid=reg.sid("cyber:robot:kits"),
                   values={"items count": int(RB.get("kit_count", 1)), "money item prob": F32(0.0), "money item min": 0, "money item max": 0},
                   refs={"items": kit_refs})
    LB = RB.get("limbs") or {}
    vl_limb, chosen = None, []
    if LB.get("enabled"):
        vl_limb, chosen = _limb_list(s, reg, "cyber:robot:limbs", "KMM Robot spare limbs", pick(rows, LB["origins"], LB["max_tier"]), R,
                                     LB.get("count", 1), int(LB["items"]))
        s.report["cyber_robot_limbs"] += len(chosen)
    robots = _robot_races(ctx)
    for sq in sorted(ctx.all("SQUAD_TEMPLATE"), key=lambda q: q.sid):
        if sq.values.get("is trader") or not robot_squad(M, sq, robots):
            continue
        if _carries(M, sq, kits):
            s.report["cyber_robot_has_kit"] += 1
            continue
        s.add_refs(sq.sid, "vendors", [Ref(vl_kit.sid, int(RB.get("chance", 50)), 0, 0)])
        s.report["cyber_robot_kit_squads"] += 1
        if vl_limb is not None:
            s.add_refs(sq.sid, "vendors", [Ref(vl_limb.sid, int(LB.get("chance", 30)), 0, 0)])
            s.report["cyber_robot_limb_squads"] += 1


def apply_no_limbs(ctx, s, reg, R):
    """Pure Kenshi lore: strip all robotic LIMB_REPLACEMENT refs from non-Skeleton characters belonging to
    Holy Nation factions/squads (rules strip_holy_nation_limbs). Shared templates also used outside HN are
    cloned without robotic limbs and swapped only inside HN squads."""
    NH = R.get("strip_holy_nation_limbs") or {}
    if not NH.get("enabled"):
        return
    M = ctx.M
    hn_facs = set(NH.get("factions") or [])
    skip_race = re.compile(NH.get("skip_race_rx") or "skeleton|robot|machine", re.I)
    extra_chars = set(NH.get("extra_chars") or [])
    # Include late world mods (e.g. Reactive World) and current stream records when identifying HN squads/chars
    all_recs = dict(M)
    for sid, it in s.mb.items.items():
        if sid not in all_recs:
            all_recs[sid] = it
    for _, lm in getattr(ctx, "late", ()):
        for it in lm.items:
            if it.sid not in all_recs:
                all_recs[it.sid] = it
    # Wait: collect squads whose faction is in hn_facs, plus non-foreign residents/roaming squads of HN towns/factions
    hn_squads = set()
    late_hn_squads = set()
    for sid, it in list(all_recs.items()):
        if it.type_name not in ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE") or it.values.get("REMOVED"):
            continue
        cur = s.mb.resolve(sid) if sid in M else it
        frefs = {r.target for r in _live(cur.refs.get("faction", []))}
        if frefs & hn_facs:
            hn_squads.add(sid)
            if sid not in M:
                late_hn_squads.add(sid)
    for sid, it in list(all_recs.items()):
        if it.type_name not in ("FACTION", "TOWN") or it.values.get("REMOVED"):
            continue
        if it.type_name == "FACTION":
            if sid not in hn_facs:
                continue
        else:
            cur = s.mb.resolve(sid) if sid in M else it
            if not ({r.target for r in _live(cur.refs.get("faction", []))} & hn_facs):
                continue
        cur = s.mb.resolve(sid) if sid in M else it
        for cat in ("residents", "default resident", "roaming squads"):
            for r in _live(cur.refs.get(cat, [])):
                sq = s.mb.resolve(r.target) if r.target in M else all_recs.get(r.target)
                if sq is None or sq.type_name not in ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE"):
                    continue
                sf = {x.target for x in _live(sq.refs.get("faction", []))}
                if not sf or (sf & hn_facs):
                    hn_squads.add(r.target)
                    if r.target not in M:
                        late_hn_squads.add(r.target)
    # Classify characters used in HN vs non-HN squads
    member_cats = ("leader", "squad", "squad2", "choosefrom list")
    hn_chars, non_hn_chars = set(), set()
    for sid, it in list(all_recs.items()):
        if it.type_name not in ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE") or it.values.get("REMOVED"):
            continue
        cur = s.mb.resolve(sid) if sid in M else it
        target_set = hn_chars if sid in hn_squads else non_hn_chars
        for cat in member_cats:
            for r in _live(cur.refs.get(cat, [])):
                rec = all_recs.get(r.target)
                if rec is not None and rec.type_name == "CHARACTER":
                    target_set.add(r.target)
    for sid, it in list(M.items()):
        if it.type_name != "CHARACTER" or it.values.get("REMOVED"):
            continue
        cur = s.mb.resolve(sid)
        if ({r.target for r in _live(cur.refs.get("faction", []))} & hn_facs) or sid in extra_chars:
            hn_chars.add(sid)

    def _is_skel(ch):
        return any(skip_race.search((M[r.target].name or "") if r.target in M else "") for r in _live(ch.refs.get("race", [])))

    def _keep_limb(r):
        t = M.get(r.target)
        nm = (t.name or "").lower() if t is not None else ""
        return "stump" in nm and "hive" not in nm

    clones = {}  # old_csid -> new_clone_sid
    nl_base = int(NH.get("sid_base", 832000))
    nl_idx = 0
    for csid in sorted(hn_chars):
        ch = s.mb.resolve(csid)
        if ch is None or ch.type_name != "CHARACTER" or ch.values.get("REMOVED") or _is_skel(ch):
            continue
        rlimbs = _live(ch.refs.get("robot limbs", []))
        if not rlimbs:
            continue
        kept = [r for r in rlimbs if _keep_limb(r)]
        drop = [r.target for r in rlimbs if not _keep_limb(r)]
        if not drop:
            continue
        if csid not in non_hn_chars:
            if csid in s.mb.items and csid not in M:
                s.mb.items[csid].refs["robot limbs"] = kept
            else:
                s.change(csid, del_refs={"robot limbs": drop})
            s.report["hn_limbs_stripped_chars"] += 1
            s.report["hn_limbs_stripped_refs"] += len(drop)
        else:
            clone_sid = "%d-%s" % (nl_base + nl_idx, s.mb.filename)
            nl_idx += 1
            new_refs = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in _live(v)] for k, v in ch.refs.items() if k != "robot limbs"}
            if kept:
                new_refs["robot limbs"] = [Ref(r.target, r.v0, r.v1, r.v2) for r in kept]
            s.new("CHARACTER", ch.name, sid=clone_sid, values=dict(ch.values), refs=new_refs)
            clones[csid] = clone_sid
            s.report["hn_limbs_cloned_chars"] += 1
    if clones:
        for sqsid in sorted(hn_squads):
            sq = (s.mb.resolve(sqsid) or all_recs[sqsid]) if sqsid in late_hn_squads else s.mb.resolve(sqsid)
            if sq is None:
                continue
            dels, adds = {}, {}
            for cat in member_cats:
                hit = [r for r in _live(sq.refs.get(cat, [])) if r.target in clones]
                if hit:
                    dels[cat] = [r.target for r in hit]
                    adds[cat] = [Ref(clones[r.target], r.v0, r.v1, r.v2) for r in hit]
            if dels:
                if sqsid in late_hn_squads:
                    src_sq = all_recs[sqsid]
                    it_sq = s.mb.items.get(sqsid)
                    if it_sq is None:
                        it_sq = s.mb.items[sqsid] = kmod.Item(src_sq.type, 0, src_sq.name, sqsid, kmod.CHANGE_CHANGED | (1 << 4))
                        s.late_sids.add(sqsid)
                        ctx.late_items[sqsid] = src_sq
                        ctx.origin.setdefault(sqsid, sqsid.split("-", 1)[1])
                    for cat, drop_t in dels.items():
                        it_sq.refs.setdefault(cat, []).extend(Ref(t, *DELETED_REF) for t in drop_t)
                        it_sq.refs[cat].extend(adds[cat])
                elif sqsid in s.mb.items and not (s.mb.items[sqsid].save_data & kmod.CHANGE_CHANGED):
                    it_sq = s.mb.items[sqsid]
                    for cat, drop_t in dels.items():
                        drop_s = set(drop_t)
                        it_sq.refs[cat] = [r for r in _live(it_sq.refs.get(cat, [])) if r.target not in drop_s] + adds[cat]
                else:
                    s.change(sqsid, del_refs=dels, set_refs=adds)
                s.report["hn_limbs_swapped_squads"] += 1


def apply(ctx, s, syn):
    R = rules()
    if not R.get("enabled"):
        return
    rows = pool(ctx, R)
    s.report["cyber_pool_limbs"] = len(rows)
    errs = check_config(R, _kp.expand_root(json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8"))))
    if errs:
        raise RuntimeError("; ".join(errs))
    apply_prices(ctx, s, R)
    reg = _reg(s, syn)
    apply_shops(ctx, s, reg, R, rows)
    apply_loot(ctx, s, reg, R, rows)
    apply_lairs(ctx, s, R, rows)
    apply_robots(ctx, s, R, rows)
    apply_warbands(ctx, s, R, rows)
    apply_no_limbs(ctx, s, reg, R)
    reg.save()
