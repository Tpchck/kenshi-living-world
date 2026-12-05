"""Lair treasure by the owner's loot group (T-009 step 3).

fix.py gives every boss lair the four common treasure lists (rules/streams/fix.json treasure.tiers). Here a lair whose boss squad
belongs to a faction with a loot group (tools/loot_groups.py) gets, instead, lists of the same tiers drawn only from the items of
that group (catalog lore_group), so a Dust Bandit king's barrels hold what Dust Bandits plunder and a Hive boss's hold Hive goods.
A tier with fewer than rules/streams/loot.json lair.min_items fitting items keeps the common list. The new lists take their sids
from the synergy registry (key "loot:lair:<culture>:<tier>"), so the others keep theirs.
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import json
import os
import random
import zlib

import loot_groups as LG
from kmod import F32, Ref

ROOT = KMM_ROOT


def _lore_of():
    p = os.path.join(ROOT, "data", "catalog.json")
    try:
        return {x["sid"]: x.get("lore_group") for x in json.load(open(p, encoding="utf-8"))["items"]}
    except (OSError, ValueError, KeyError):
        return {}


def apply(ctx, s, syn):
    LR = LG.rules()
    T = getattr(ctx, "_treasure", None)
    if not LR.get("enabled") or not (LR.get("lair") or {}).get("enabled") or not T or not T["owner"]:
        return
    import synergy
    reg = syn["reg"] if syn else synergy._Reg(s.mb.filename)
    tbl = LG.table()
    lore = _lore_of()
    min_items = int(LR["lair"].get("min_items", 12))
    seed = int(T["rules"].get("seed", 1313))
    made = {}   # (culture, tier) -> list sid or None
    for tsid, fname in sorted(T["owner"].items()):
        cid = LG.culture_of(fname, tbl)
        town = s.mb.items.get(tsid)
        if not cid or town is None:
            s.report["loot_lair_no_group"] += 1
            continue
        refs = town.refs.get("loot spawn", [])
        swapped = 0
        for i, r in enumerate(refs):
            tier = next((tid for tid, (lsid, _) in T["tiers"].items() if lsid == r.target), None)
            if tier is None:
                continue
            key = (cid, tier)
            if key not in made:
                spec = T["tiers"][tier][1]
                cand = sorted({p for p in T["pool"] if spec["vmin"] <= p[0] <= spec["vmax"]
                               and LG.lore_ok(lore.get(p[1]) or "civilian", cid, "lair", tbl)})
                if len(cand) < min_items:
                    made[key] = None
                    s.report["loot_lair_tier_kept_common"] += 1
                else:
                    rng = random.Random(seed + zlib.crc32(("%s:%s" % key).encode()))
                    pick = rng.sample(cand, min(spec["size"], len(cand)))
                    vals = {"items count": 40, "money item prob": F32(0.0), "money item min": 0, "money item max": 0}
                    if spec.get("money"):
                        vals.update({"money item prob": F32(spec["money"][0]), "money item min": spec["money"][1], "money item max": spec["money"][2]})
                    vl = s.new("VENDOR_LIST", "KMM Treasure %s %s" % (tier, cid), sid=reg.sid("loot:lair:%s:%s" % key), values=vals,
                               refs={"items": [Ref(p[1], 100, 0, 0) for p in pick]})
                    made[key] = vl.sid
                    s.report["loot_lair_list_items:%s:%s" % key] = len(pick)
            if made[key]:
                refs[i] = Ref(made[key], r.v0, r.v1, r.v2)
                swapped += 1
        if swapped:
            s.report["loot_lair_towns"] += 1
    ctx._loot_lair_lists = {k: v for k, v in made.items() if v}   # (culture, tier) -> list sid: tools/streams/cyber.py adds limbs to them
    reg.save()


def apply_shops(ctx, s, syn):
    """One extra VENDOR_LIST per culture ("KMM Loot shop <culture>"): armour, weapons and crossbows the culture makes, arms tier at or
    below rules/streams/loot.json shop.arms_max (T2: the lowest town shop ceiling of rules/elite_trophy.json), added to the trader squads
    of its factions. Runs after elite_trophy, so a list is never swapped for a shop copy. Sids from the synergy registry ("loot:shop:<culture>")."""
    LR = LG.rules()
    SH = LR.get("shop") or {}
    if not LR.get("enabled") or not SH.get("enabled"):
        return
    import _shared
    import synergy
    reg = syn["reg"] if syn else synergy._Reg(s.mb.filename)
    tbl = LG.table()
    arms_max = _shared.arms_rank(SH.get("arms_max", "T2"))
    try:
        cat = json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]
        lock = set(json.load(open(os.path.join(ROOT, "rules", "gear_world_lock.json"), encoding="utf-8"))["models"])
        slots = set(json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8"))["slots"])
    except (OSError, ValueError, KeyError):
        return
    M = ctx.M
    by_cult = {}
    for sq in sorted(ctx.all("SQUAD_TEMPLATE"), key=lambda q: q.sid):
        if not sq.values.get("is trader") or not sq.refs.get("faction") or sq.refs["faction"][0].target not in M:
            continue
        cid = LG.culture_of(M[sq.refs["faction"][0].target].name, tbl)
        if cid and tbl["groups"][cid]["shop"] is not False:
            by_cult.setdefault(cid, []).append(sq)
    shops = {}
    for cid in sorted(by_cult):
        G = tbl["groups"][cid]
        rng = random.Random(SH.get("seed", 9031) + zlib.crc32(cid.encode()))
        rows = {"clothing": [], "weapons": [], "crossbows": []}
        for x in cat:
            if x["sid"] not in M or x["sid"] in lock or x.get("race_lock") or x.get("origin") in G["gen"] or x.get("origin") in ("imperial", "chaos", "xenos"):
                continue
            if not LG.gear_ok(x, cid, "make", tbl) or x.get("arms") not in ("T0", "T1", "T2", "T3", "T4") or _shared.arms_rank(x["arms"]) > arms_max:
                continue
            if x["type"] == "ARMOUR" and x["group"] in slots:
                rows["clothing"].append(x["sid"])
            elif x["type"] == "WEAPON" and x["group"] != "weapon:turret":
                rows["weapons"].append(x["sid"])
            elif x["type"] == "CROSSBOW" and x.get("ranged") == "allow" and (G["firearms"] or not x.get("firearm")):
                rows["crossbows"].append(x["sid"])
        refs = {}
        for cat_, key in (("clothing", "armour"), ("weapons", "weapons"), ("crossbows", "crossbows")):
            pool = sorted(set(rows[cat_]))
            rng.shuffle(pool)
            if pool and int(SH.get(key, 0)) > 0:
                refs[cat_] = [Ref(sid, int(SH.get("weight", 40)), 0, 0) for sid in pool[:int(SH[key])]]
                if cat_ == "crossbows":   # every gun comes with its own ammo (B9: a gun without ammo cannot be shot)
                    ammo = sorted({a.target for sid in pool[:int(SH[key])] for a in M[sid].refs.get("ammo", []) if a.target in M})
                    if ammo:
                        refs["items"] = [Ref(a, int(SH.get("ammo_weight", 120)), 0, 0) for a in ammo]
                        s.report["loot_shop_ammo_refs"] += len(ammo)
        if not refs:
            s.report["loot_shop_empty:" + cid] += 1
            continue
        vl = s.new("VENDOR_LIST", "KMM Loot shop " + cid, sid=reg.sid("loot:shop:" + cid),
                   values={"items count": int(SH.get("items_count", 5)), "money item prob": F32(0.0), "money item min": 0, "money item max": 0}, refs=refs)
        for sq in by_cult[cid]:
            ex = sq.refs.get("vendors") or []
            v = (ex[0].v0, ex[0].v1, ex[0].v2) if ex else (1, 1, 0)
            s.add_refs(sq.sid, "vendors", [Ref(vl.sid, *v)])
            s.report["loot_shop_squads"] += 1
        s.report["loot_shop_lists"] += 1
        s.report["loot_shop_items"] += sum(len(v) for v in refs.values())
        shops[cid] = vl.sid
    reg.save()
    apply_homes(ctx, s, shops)


def apply_homes(ctx, s, shops):
    """H2: the containers of a town's houses take the lists of its resident squads (docs/engine/world.md), so a non-trader resident
    squad used only by towns of one culture also gets that culture's shop list ("KMM Loot shop <culture>": its own armour, weapons and
    crossbows): a faction's buildings hold its own crafted things. No new record. A squad shared by towns of several cultures, a trader,
    bar and roaming squads, and towns of a culture without a shop list are skipped. Switch loot.json home.enabled. Counters loot_home_*."""
    HM = (LG.rules().get("home") or {})
    if not HM.get("enabled") or not shops:
        return
    M = ctx.M
    tbl = LG.table()
    cult, other = {}, set()
    for town in sorted(ctx.all("TOWN"), key=lambda q: q.sid):
        if town.values.get("REMOVED") or not town.refs.get("faction") or town.refs["faction"][0].target not in M:
            continue
        f = M[town.refs["faction"][0].target]
        cid = LG.culture_of(f.name, tbl)
        lst = list(town.refs.get("residents", []))
        if not town.values.get("residents override"):
            lst += list(f.refs.get("residents", []))
        for r in lst:
            if r.target in M:
                cult.setdefault(r.target, set()).add(cid)
        other.update(r.target for c in ("roaming squads", "bar squads") for r in town.refs.get(c, []))
    for sid in sorted(cult):
        q = M[sid]
        cs = cult[sid]
        if q.type_name != "SQUAD_TEMPLATE" or q.values.get("REMOVED") or q.values.get("is trader") or sid in other or not q.refs.get("vendors"):
            continue
        if len(cs) != 1:
            s.report["loot_home_shared_skipped"] += 1
            continue
        lid = shops.get(next(iter(cs)))
        if not lid:
            s.report["loot_home_no_list"] += 1
            continue
        if any(r.target == lid for r in q.refs["vendors"]):
            continue
        ex = q.refs["vendors"][0]
        s.add_refs(sid, "vendors", [Ref(lid, ex.v0, ex.v1, ex.v2)])
        s.report["loot_home_squads"] += 1
        s.report["loot_home_squads:" + next(iter(cs))] += 1
