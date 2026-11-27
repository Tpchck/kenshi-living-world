r"""Save frequency report (T-009 step 1): worn and carried items per faction and squad across saves (read-only).

Reads Kenshi saves (%LOCALAPPDATA%\kenshi\save, kmod.read) and joins each item with data/catalog.json and
data/catalog_excluded.json:
  - per save and aggregated over all saves: NPC count, regions covered (areasmap.tga on PLATOON position)
  - per faction and squad: worn items per slot, carried items, arms-tier mix, monotony (top item share per slot)
  - clash flags: catalog-excluded items worn, WH gear on non-WH factions, foreign-culture clashes, T5/RELIC on low/civilian factions

    python -I -X utf8 tools\gear_freq.py                     all saves -> data/gear_freq.json + text summary
    python -I -X utf8 tools\gear_freq.py --latest            newest save only (no data/gear_freq.json overwrite unless --write)
    python -I -X utf8 tools\gear_freq.py --save "Horus 2"    named save(s)
    python -I -X utf8 tools\gear_freq.py --summary-line      one-line clash summary of the newest save (for session_report)
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import argparse
import collections
import glob
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = KMM_ROOT
SAVES = os.path.expandvars(r"%LOCALAPPDATA%\kenshi\save")
OUT = os.path.join(ROOT, "data", "gear_freq.json")
CATALOG = os.path.join(ROOT, "data", "catalog.json")
EXCLUDED = os.path.join(ROOT, "data", "catalog_excluded.json")
BUDGET = os.path.join(ROOT, "rules", "budget.json")
GAME_DATA = r"C:\Program Files (x86)\Steam\steamapps\common\Kenshi\data"

PLAYER_FACTIONS = {"Nameless", "Player"}
PLAYER_FACTION_SIDS = {"204-gamedata.base"}

SLOT_MAP = {
    "armour": "armour",
    "legs": "legs",
    "shirt": "shirt",
    "boots": "boots",
    "head": "head",
    "belt": "belt",
    "neck": "neck",
    "gloves": "gloves",
    "eyes": "eyes",
    "eyes_eyes": "eyes",
    "eyes_belts": "eyes",
    "back": "weapon",
    "hip": "weapon",
    "backpack_attach": "backpack",
}
CARRIED_SECTIONS = {"main", "backpack_content"}
WH_ORIGINS = {"imperial", "chaos", "xenos"}
WH_FACTION_RX = re.compile(
    r"imperi(?:al|um)|astartes|space marine|inquisit|krieg|steel legion|cadian|guard(?:smen)?|"
    r"chaos|khorne|nurgle|slaanesh|tzeentch|daemon|ork|orc|greenskin|necron|sororitas|mechanicus|adeptus|wh40k|40k",
    re.I,
)
NEUTRAL_LORE_GROUPS = {
    "", "generic", "common", "civilian", "selfmade", "trade", "trade_good", "savage", "tech", "relic", "unknown", "food", "medical", "drug", "book", "material", "tool", "junk",
}
LOW_TIER_FACTION_RX = re.compile(
    r"starving|hungry|outlaw|rebel|peasant|farmer|vagrant|drifter|slave|bandit|looter|scavenger|exile|refugee|dust|black dragon|red sabre",
    re.I,
)
FACTION_CULTURE_ALIASES = {
    "United Cities": {"united cities", "uc", "samurai", "traders guild", "slave traders", "manhunters", "empire", "empire peasants", "free traders"},
    "Empire Peasants": {"united cities", "uc", "empire", "empire peasants", "rebel farmers"},
    "The Holy Nation": {"the holy nation", "holy nation", "hn", "holy nation outlaws", "flotsam ninjas"},
    "Holy Nation": {"the holy nation", "holy nation", "hn", "holy nation outlaws", "flotsam ninjas"},
    "Holy Nation Outlaws": {"holy nation outlaws", "the holy nation", "holy nation", "hn", "outlaws"},
    "Shek Kingdom": {"shek kingdom", "shek", "berserkers", "band of bones", "kral's chosen"},
    "Western Hive": {"western hive", "hive", "southern hive", "hiver"},
    "Southern Hive": {"southern hive", "hive", "western hive", "hiver"},
    "Swampers": {"swampers", "swamp", "swamp ninjas", "hounds", "grayflayers", "blackshifters", "stone rats", "twinblades", "red sabres"},
    "Swamp Ninjas": {"swamp ninjas", "swamp", "swampers", "ninjas"},
    "Tech Hunters": {"tech hunters", "machinists", "tech", "skeletons"},
    "Machinists": {"machinists", "tech hunters", "tech", "skeletons"},
    "Skeletons": {"skeletons", "tech hunters", "machinists", "second empire", "tech"},
    "Deadcat": {"deadcat", "cannibal hunters", "flotsam ninjas"},
    "Cannibals": {"cannibals", "savage"},
    "Fogmen": {"fogmen", "hive", "savage"},
}


def _load_catalog(catalog_path=CATALOG, excluded_path=EXCLUDED, budget_path=BUDGET):
    cat = {}
    if os.path.isfile(catalog_path):
        for x in json.load(open(catalog_path, encoding="utf-8")).get("items", []):
            cat[x["sid"]] = x
    excl = {}
    if os.path.isfile(excluded_path):
        for x in json.load(open(excluded_path, encoding="utf-8")).get("items", []):
            if isinstance(x, dict):
                excl[x["sid"]] = x
            else:
                excl[x] = {"sid": x, "name": x, "reason": "excluded"}
    wh_mods = set()
    if os.path.isfile(budget_path):
        wh_mods = set(json.load(open(budget_path, encoding="utf-8")).get("wh_mods", []))
    return cat, excl, wh_mods


def _load_region_map():
    try:
        import areas
        import kmod
        files = [os.path.join(GAME_DATA, f) for f in ("gamedata.base", "Newwworld.mod", "rebirth.mod")]
        if not all(os.path.isfile(f) for f in files) or not os.path.isfile(areas.AREAS):
            return None
        M = kmod.load_chain(files)
        return areas.RegionMap(M)
    except Exception:
        return None


def list_saves(save_root=SAVES, include_smoke=False):
    if not os.path.isdir(save_root):
        return []
    out = []
    for d in glob.glob(os.path.join(save_root, "*")):
        name = os.path.basename(d)
        if not include_smoke and name == "KMM_SMOKE":
            continue
        pdir = os.path.join(d, "platoon")
        if os.path.isdir(pdir) and os.path.isfile(os.path.join(d, "quick.save")) and os.listdir(pdir):
            out.append(d)
    return sorted(out, key=os.path.getmtime)


def latest_save(save_root=SAVES):
    ds = list_saves(save_root=save_root)
    return ds[-1] if ds else None


def _item_origin_kind(sid, info, wh_mods):
    if info:
        lg = info.get("lore_group") or ""
        if lg:
            return lg
        org = info.get("origin") or "unknown"
        return org
    mod = sid.split("-", 1)[-1] if "-" in sid else ""
    if mod in wh_mods:
        return "wh_mod"
    return "unknown"


def _is_wh_item(sid, info, wh_mods):
    if info:
        if (info.get("origin") or "").split(":")[0] in WH_ORIGINS:
            return True
        if (info.get("lore_group") or "").split(":")[0] in WH_ORIGINS:
            return True
        if info.get("mod") in wh_mods:
            return True
    mod = sid.split("-", 1)[-1] if "-" in sid else ""
    return mod in wh_mods


def _faction_aliases(faction):
    base = {faction.lower()}
    for k, v in FACTION_CULTURE_ALIASES.items():
        if k.lower() == faction.lower():
            base |= v
    return base


def _culture_clash(faction, info):
    """Return culture tag if item belongs to a specific foreign culture that clashes with faction, else None."""
    if not info:
        return None
    lg = (info.get("lore_group") or "").strip()
    org = (info.get("origin") or "").strip()
    # Prefer step-2 lore_group when present; otherwise only flag explicit culture: origins that are genuinely faction-specific
    tag = ""
    # the full wearer set (catalog `wearers`); worn_by keeps only the five most frequent factions
    worn_by = set(info.get("worn_by") or {}) | set(info.get("wearers") or ())
    if lg:
        if lg.lower() in NEUTRAL_LORE_GROUPS or lg.split(":")[0].lower() in WH_ORIGINS:
            return None
        tag = lg.split(":", 1)[-1].strip()
    elif org.startswith("culture:"):
        # Pre-step-2 fallback: skip universal items worn across 3+ factions
        if len(worn_by) >= 3:
            return None
        tag = org[8:].strip()
    else:
        return None
    if not tag or tag.lower() in NEUTRAL_LORE_GROUPS:
        return None
    # If this faction is already listed as a known wearer of this item in catalog worn_by, not a foreign clash
    if faction in worn_by:
        return None
    aliases = _faction_aliases(faction)
    if tag.lower() in aliases:
        return None
    # Mercenaries/drifters/nomads/bounty hunters naturally mix non-WH cultures
    if faction in ("Drifters", "Tech Hunters", "Mercenary Guild", "Bounty Hunters", "Nomads", "Anti-Slavers", "Shinobi Thieves", "Traders Guild"):
        return None
    return tag


def scan_save(save_dir, cat=None, excl=None, wh_mods=None, rm=None):
    """Scan one save directory -> structured raw counts per faction, squad, slot, region, and clashes."""
    import kmod
    if cat is None or excl is None or wh_mods is None:
        cat, excl, wh_mods = _load_catalog()

    qpath = os.path.join(save_dir, "quick.save")
    qs = kmod.read(qpath, strict=False)
    platoons = {}
    for it in qs.items:
        if it.type_name == "PLATOON":
            pid = it.values.get("platoon stringID") or it.name
            platoons[pid] = it

    regions = collections.Counter()
    fac_data = {}
    total_npcs = 0
    total_worn = 0
    total_carried = 0

    def get_fac(fname):
        d = fac_data.get(fname)
        if d is None:
            d = fac_data[fname] = {
                "npcs": 0,
                "squads": {},
                "worn": collections.defaultdict(collections.Counter),
                "carried": collections.Counter(),
                "arms": collections.Counter(),
                "lore": collections.Counter(),
                "clashes": collections.Counter(),
                "clash_items": collections.defaultdict(collections.Counter),
            }
        return d

    pdir = os.path.join(save_dir, "platoon")
    for pfile in sorted(glob.glob(os.path.join(pdir, "*"))):
        pid = os.path.splitext(os.path.basename(pfile))[0]
        pl = platoons.get(pid)
        fname = (pl.values.get("faction name") if pl else None) or pid.rsplit("_", 1)[0]
        fsid = pl.values.get("faction stringID") if pl else ""
        if fname in PLAYER_FACTIONS or fsid in PLAYER_FACTION_SIDS:
            continue
        sq_tmpl = (pl.values.get("squad template") if pl else None) or "(unknown)"
        reg = None
        if pl is not None:
            pos = pl.values.get("position")
            if rm is not None and isinstance(pos, (list, tuple)) and len(pos) >= 3:
                r = rm.at(pos[0], pos[2])
                if r is not None:
                    reg = r.name
            if not reg:
                reg = pl.values.get("map area name") or None
        try:
            pf = kmod.read(pfile, strict=False)
        except Exception:
            continue

        chars = [it for it in pf.items if it.type_name == "GAMESTATE_CHARACTER"]
        n_npc = len(chars)
        if n_npc == 0:
            continue
        total_npcs += n_npc
        if reg:
            regions[reg] += n_npc

        fd = get_fac(fname)
        fd["npcs"] += n_npc
        sq = fd["squads"].get(sq_tmpl)
        if sq is None:
            sq = fd["squads"][sq_tmpl] = {
                "npcs": 0,
                "worn": collections.Counter(),
                "carried": collections.Counter(),
                "arms": collections.Counter(),
            }
        sq["npcs"] += n_npc
        is_wh_fac = bool(WH_FACTION_RX.search(fname))
        is_low_fac = bool(LOW_TIER_FACTION_RX.search(fname))

        for it in pf.items:
            if it.type_name != "INVENTORY_ITEM_STATE":
                continue
            sid = it.values.get("base data sid") or ""
            if not sid:
                continue
            sec = it.values.get("section") or ""
            qty = int(it.values.get("quantity", 1) or 1)
            slot = SLOT_MAP.get(sec)
            if slot:
                fd["worn"][slot][sid] += 1
                sq["worn"][sid] += 1
                total_worn += 1
                info = cat.get(sid)
                arms = (info.get("arms") if info else None) or "none"
                fd["arms"][arms] += 1
                sq["arms"][arms] += 1
                fd["lore"][_item_origin_kind(sid, info, wh_mods)] += 1

                if sid in excl:
                    fd["clashes"]["excluded"] += 1
                    fd["clash_items"]["excluded"][sid] += 1
                elif not is_wh_fac and _is_wh_item(sid, info, wh_mods):
                    fd["clashes"]["wh_leak"] += 1
                    fd["clash_items"]["wh_leak"][sid] += 1
                else:
                    foreign = _culture_clash(fname, info)
                    if foreign:
                        fd["clashes"]["foreign_culture"] += 1
                        fd["clash_items"]["foreign_culture"][sid] += 1
                if is_low_fac and arms in ("T5", "RELIC"):
                    fd["clashes"]["high_tier_low_faction"] += 1
                    fd["clash_items"]["high_tier_low_faction"][sid] += 1
            elif sec in CARRIED_SECTIONS or it.values.get("in inventory"):
                fd["carried"][sid] += qty
                sq["carried"][sid] += qty
                total_carried += qty

    return {
        "name": os.path.basename(save_dir),
        "mtime": os.path.getmtime(save_dir),
        "npcs": total_npcs,
        "worn_total": total_worn,
        "carried_total": total_carried,
        "regions": regions,
        "factions": fac_data,
    }


def _item_name(sid, cat, excl):
    if sid in cat:
        return cat[sid].get("name", sid)
    if sid in excl:
        return excl[sid].get("name", sid)
    return sid


def finalize(raw, cat, excl, top_n=5, monotony_min_npcs=20, monotony_min_slot=10, monotony_thresh=0.6):
    """Convert raw counters into JSON-serializable report dict with shares, monotony, and clash summary."""
    factions_out = {}
    clash_totals = collections.Counter()
    monotony_flags = []
    arms_total = collections.Counter()

    for fname, fd in sorted(raw["factions"].items(), key=lambda kv: -kv[1]["npcs"]):
        slots_out = {}
        for slot, cnt in sorted(fd["worn"].items()):
            tot = sum(cnt.values())
            top = [[sid, _item_name(sid, cat, excl), n, round(n / tot, 4)] for sid, n in cnt.most_common(top_n)]
            mono = top[0][3] if top else 0.0
            slots_out[slot] = {"total": tot, "unique": len(cnt), "monotony": mono, "top": top}
            if fd["npcs"] >= monotony_min_npcs and tot >= monotony_min_slot and mono >= monotony_thresh:
                monotony_flags.append({
                    "faction": fname, "npcs": fd["npcs"], "slot": slot, "total": tot,
                    "monotony": mono, "item": top[0][1], "sid": top[0][0],
                })
        ctot = sum(fd["carried"].values())
        carried_top = [[sid, _item_name(sid, cat, excl), n, round(n / ctot, 4)] for sid, n in fd["carried"].most_common(top_n)] if ctot else []
        arms_d = dict(fd["arms"])
        arms_total.update(fd["arms"])
        clashes_d = dict(fd["clashes"])
        clash_totals.update(fd["clashes"])
        clash_items_d = {
            kind: [[sid, _item_name(sid, cat, excl), n] for sid, n in cnt.most_common(10)]
            for kind, cnt in fd["clash_items"].items()
        }
        squads_out = {}
        for sq_id, sq in sorted(fd["squads"].items(), key=lambda kv: -kv[1]["npcs"])[:25]:
            wt = sum(sq["worn"].values())
            ct = sum(sq["carried"].values())
            squads_out[sq_id] = {
                "npcs": sq["npcs"],
                "worn_total": wt,
                "carried_total": ct,
                "arms": dict(sq["arms"]),
                "top_worn": [[sid, _item_name(sid, cat, excl), n] for sid, n in sq["worn"].most_common(3)],
            }
        factions_out[fname] = {
            "npcs": fd["npcs"],
            "worn_total": sum(s["total"] for s in slots_out.values()),
            "carried_total": ctot,
            "arms": arms_d,
            "lore": dict(fd["lore"].most_common(10)),
            "slots": slots_out,
            "carried_top": carried_top,
            "clashes": clashes_d,
            "clash_items": clash_items_d,
            "squads": squads_out,
        }

    monotony_flags.sort(key=lambda x: (-x["monotony"], -x["npcs"]))
    return {
        "name": raw["name"],
        "npcs": raw["npcs"],
        "worn_total": raw["worn_total"],
        "carried_total": raw["carried_total"],
        "regions": dict(raw["regions"].most_common()),
        "arms": dict(arms_total),
        "clashes": dict(clash_totals),
        "clash_total": sum(clash_totals.values()),
        "monotony_flags": monotony_flags,
        "factions": factions_out,
    }


def merge_raw(raws):
    """Aggregate raw scan dicts across multiple saves."""
    out = {
        "name": f"ALL ({len(raws)} saves)",
        "mtime": max((r["mtime"] for r in raws), default=0),
        "npcs": 0,
        "worn_total": 0,
        "carried_total": 0,
        "regions": collections.Counter(),
        "factions": {},
    }
    for r in raws:
        out["npcs"] += r["npcs"]
        out["worn_total"] += r["worn_total"]
        out["carried_total"] += r["carried_total"]
        out["regions"].update(r["regions"])
        for fname, fd in r["factions"].items():
            dst = out["factions"].get(fname)
            if dst is None:
                dst = out["factions"][fname] = {
                    "npcs": 0,
                    "squads": {},
                    "worn": collections.defaultdict(collections.Counter),
                    "carried": collections.Counter(),
                    "arms": collections.Counter(),
                    "lore": collections.Counter(),
                    "clashes": collections.Counter(),
                    "clash_items": collections.defaultdict(collections.Counter),
                }
            dst["npcs"] += fd["npcs"]
            for slot, cnt in fd["worn"].items():
                dst["worn"][slot].update(cnt)
            dst["carried"].update(fd["carried"])
            dst["arms"].update(fd["arms"])
            dst["lore"].update(fd["lore"])
            dst["clashes"].update(fd["clashes"])
            for kind, cnt in fd["clash_items"].items():
                dst["clash_items"][kind].update(cnt)
            for sq_id, sq in fd["squads"].items():
                dsq = dst["squads"].get(sq_id)
                if dsq is None:
                    dsq = dst["squads"][sq_id] = {
                        "npcs": 0,
                        "worn": collections.Counter(),
                        "carried": collections.Counter(),
                        "arms": collections.Counter(),
                    }
                dsq["npcs"] += sq["npcs"]
                dsq["worn"].update(sq["worn"])
                dsq["carried"].update(sq["carried"])
                dsq["arms"].update(sq["arms"])
    return out


def format_summary(rep):
    lines = [
        f"=== gear_freq: {rep['name']} ===",
        f"NPCs: {rep['npcs']}  worn: {rep['worn_total']}  carried: {rep['carried_total']}  regions: {len(rep['regions'])}",
        "arms: " + ", ".join(f"{k}={v}" for k, v in sorted(rep["arms"].items())),
        f"clashes: total={rep['clash_total']} " + (
            "(" + ", ".join(f"{k}={v}" for k, v in sorted(rep["clashes"].items())) + ")" if rep["clashes"] else "(none)"
        ),
    ]
    if rep["regions"]:
        lines.append("regions covered: " + ", ".join(f"{r} ({n})" for r, n in list(rep["regions"].items())[:12]))
    if rep["monotony_flags"]:
        lines.append(f"monotony >= 0.60 ({len(rep['monotony_flags'])} faction-slots):")
        for m in rep["monotony_flags"][:15]:
            lines.append(f"  {m['faction']:28s} {m['slot']:10s} {m['monotony']*100:5.1f}%  {m['item']} (n={m['total']}, npcs={m['npcs']})")
    clash_facs = [(fn, fd) for fn, fd in rep["factions"].items() if fd["clashes"]]
    if clash_facs:
        clash_facs.sort(key=lambda kv: -sum(kv[1]["clashes"].values()))
        lines.append("top clash factions:")
        for fn, fd in clash_facs[:12]:
            parts = []
            for kind, items in fd["clash_items"].items():
                top_it = ", ".join(f"{nm} x{n}" for _, nm, n in items[:2])
                parts.append(f"{kind}={fd['clashes'][kind]} [{top_it}]")
            lines.append(f"  {fn:28s} ({fd['npcs']:4d} NPCs): " + "; ".join(parts))
    return "\n".join(lines)


def latest_summary_line(save_root=SAVES, catalog_path=CATALOG, excluded_path=EXCLUDED, budget_path=BUDGET):
    """One-line clash summary of the newest save (for tools/session_report.py)."""
    sv = latest_save(save_root=save_root)
    if not sv:
        return "gear_freq: сейвов нет"
    cat, excl, wh_mods = _load_catalog(catalog_path, excluded_path, budget_path)
    rm = _load_region_map()
    rep = finalize(scan_save(sv, cat, excl, wh_mods, rm), cat, excl)
    parts = ", ".join(f"{k}={v}" for k, v in sorted(rep["clashes"].items())) or "none"
    return (
        f"gear_freq ({rep['name']}): {rep['npcs']} NPCs, clashes={rep['clash_total']} ({parts}), "
        f"monotony>=0.6={len(rep['monotony_flags'])}, regions={len(rep['regions'])}"
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description="Save gear frequency and lore clash report (T-009 step 1).")
    ap.add_argument("--save", action="append", help="Specific save name(s) or path(s) to scan")
    ap.add_argument("--latest", action="store_true", help="Scan only the newest save")
    ap.add_argument("--summary-line", action="store_true", help="Print one-line summary for newest save and exit")
    ap.add_argument("--no-write", action="store_true", help="Do not write data/gear_freq.json")
    ap.add_argument("--out", default=OUT, help="Output JSON path (default data/gear_freq.json)")
    ap.add_argument("--save-root", default=SAVES, help="Saves root directory")
    args = ap.parse_args(argv)

    if args.summary_line:
        print(latest_summary_line(save_root=args.save_root))
        return 0

    if args.save:
        dirs = [s if os.path.isdir(s) else os.path.join(args.save_root, s) for s in args.save]
    elif args.latest:
        sv = latest_save(save_root=args.save_root)
        dirs = [sv] if sv else []
    else:
        dirs = list_saves(save_root=args.save_root)

    if not dirs:
        print("gear_freq: no saves found")
        return 1

    cat, excl, wh_mods = _load_catalog()
    rm = _load_region_map()
    raws = []
    per_save = {}
    for d in dirs:
        if not os.path.isdir(d):
            continue
        r = scan_save(d, cat, excl, wh_mods, rm)
        raws.append(r)
        per_save[r["name"]] = finalize(r, cat, excl)

    overall = finalize(merge_raw(raws), cat, excl)
    payload = {
        "_doc": "Save gear frequencies and lore clashes (tools/gear_freq.py, T-009 step 1)",
        "save_count": len(raws),
        "overall": overall,
        "saves": per_save,
    }
    if not args.no_write and not args.latest:
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
        json.dump(payload, open(args.out, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
        print("wrote", args.out)
    print(format_summary(overall))
    return 0


if __name__ == "__main__":
    sys.exit(main())
