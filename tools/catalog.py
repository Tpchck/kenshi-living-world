"""Full lore catalog of the build (T-009 step 2): vanilla + base + WH (without KMM_*) -> data/catalog.json.

Covers every item type: ARMOUR, WEAPON, CROSSBOW, CONTAINER, ITEM, MAP_ITEM, LIMB_REPLACEMENT, ARTIFACTS.
- `tier`: old catalog tier T0..T3 (stats+price percentile for gear; value percentile for other item types).
- `arms`: one arms scale T0..T5 | RELIC (T-006 step 1: arms_audit.plan t1 for ARMOUR/WEAPON, group percentile T0..T4
  for other gear, value percentile T0..T4 for non-gear items; never RELIC outside plan).
- `origin`: from WH/mod_families -> selfmade -> worn_by -> sold_in shop owners -> set_rules -> generic.
- `lore_group`: from rules/streams/catalog_lore.json (rules first, regex last, every rule with `_why`).
- `unreachable`: concrete reason when an item is neither worn, sold in an active shop/loot list, nor looted.

python -I -X utf8 tools/catalog.py           full rebuild of the catalog from the mods on disk
python -I -X utf8 tools/catalog.py --arms    only refresh the arms tier in data/catalog.json (other fields kept)
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import json
import os
import re
import sys

sys.path.insert(0, (KMM_ROOT + r"\tools"))
sys.path.insert(0, (KMM_ROOT + r"\tools\build"))
sys.path.insert(0, (KMM_ROOT + r"\tools\streams"))
import ctx  # noqa: E402
import kmod  # noqa: E402
import _items  # noqa: E402

ROOT = KMM_ROOT
LORE_RULES_PATH = os.path.join(ROOT, "rules", "streams", "catalog_lore.json")
ATTACH = ["weapon", "back", "hair", "hat", "eyes", "body", "legs", "none", "shirt", "boots", "gloves", "neck", "backpack", "beard", "belt"]
WEAPON_CAT = {0: "katana", 1: "sabre", 2: "blunt", 3: "heavy", 4: "hacker", 5: "unarmed", 6: "bow", 7: "turret", 8: "polearm"}
GEAR_TYPES = ("ARMOUR", "WEAPON", "CROSSBOW")
ALL_ITEM_TYPES = ("ARMOUR", "WEAPON", "CROSSBOW", "CONTAINER", "ITEM", "MAP_ITEM", "LIMB_REPLACEMENT", "ARTIFACTS")
EXCLUDE_MODS = {"ChaosDaemonsStandalone.mod"}  # natural daemon claws, not equipment

STYLE = {"rags": r"rag|tatter|torn|cloth|robe|shirt|wrap|poncho|cape|cloak",
         "scrap": r"scrap|junk|trash|salvag|makeshift|rust|crude|improvis",
         "leather": r"leather|hide|fur|pelt|skin",
         "chain": r"chain|mail",
         "plate": r"plate|armou?r|cuirass|breastplate|samurai|heavy",
         "power": r"power|terminator|astartes|mark|mk\s?[ivx\d]|exo|servo",
         "carapace": r"carapace|flak|guard(?:sman)?|cadian|krieg|steel legion",
         "masked": r"mask|gas|respirator|helmet|helm|visor",
         "holy": r"holy|paladin|inquisit|okran",
         "tribal": r"bone|tribal|skull|tusk|horn|totem",
         "cyber": r"cyber|robot|mech|tech|laser|las|plasma|gauss|bolt",
         "xenos": r"necron|orc|ork|choppa|greenskin|xenos"}
STYLE = {k: re.compile(v, re.I) for k, v in STYLE.items()}

NONLATIN = re.compile(r"[\u0400-\u04ff\u3000-\u9fff\uac00-\ud7af]")
RW = json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8")).get("ranged", {})
R_ALLOW, R_DENY = re.compile(RW.get("allow_rx", "$^"), re.I), re.compile(RW.get("deny_rx", "$^"), re.I)
R_ALLOW_FIRST = re.compile(RW.get("allow_first_rx", "$^"), re.I)
R_HARD = re.compile(RW.get("hard_deny_rx", "$^"), re.I)
R_FIREARM = re.compile(RW.get("firearm_rx", "$^"), re.I)

ANIMAL_BP = re.compile(
    r"animal|bull|garru|crab|canine|dog\b|gorillo|spider|skimmer|raptor|goat|leviathan|behemoth|beak|bat\b|turtle|crimper|bovidae|cage beast|fiend|tyrant|"
    r"crocuta|horned|grigori|direwolf|runty|soul|stack|cyberimplant|queen|john's|compression|spectral|undertaker|sentry|plates|pack_beast|bull_bags|"
    r"[\/]animal[\/]",
    re.I,
)


def load_lore_rules(path=LORE_RULES_PATH):
    raw = json.load(open(path, encoding="utf-8"))
    return {
        "raw": raw,
        "chaos_rx": re.compile(raw["wh_mixed_chaos_rx"]["rx"], re.I),
        "self_rx": re.compile(raw["selfmade_rx"]["rx"], re.I),
        "sid_overrides": {k: v for k, v in raw.get("sid_overrides", {}).items() if not k.startswith("_")},
        "mod_families": raw.get("mod_families", {}),
        "neutral_traders": set(raw.get("neutral_traders", {}).get("factions", [])),
        "faction_culture_map": raw.get("faction_culture_map", {}),
        "type_group_defaults": raw.get("type_group_defaults", {}),
        "set_rules": [(re.compile(r["rx"], re.I), r.get("origin"), r["lore_group"]) for r in raw.get("set_rules", [])],
        "mod_fallbacks": raw.get("mod_fallbacks", {}),
    }


def derive_origin(name, typ, src, worn_fac, sold_fac, rules):
    """Derive item origin: strong mod_families -> selfmade (gear) -> worn_by -> sold_by shop owners -> set_rules -> generic."""
    mf = rules["mod_families"].get(src)
    if mf:
        org = mf["origin"]
        if org == "wh_mixed":
            return "chaos" if rules["chaos_rx"].search(name) else "imperial"
        return org
    if typ in GEAR_TYPES and rules["self_rx"].search(name):
        return "selfmade"
    if worn_fac:
        return "culture:" + worn_fac.most_common(1)[0][0]
    if sold_fac:
        neutral = rules["neutral_traders"]
        specific = [(f, c) for f, c in sold_fac.most_common() if f not in neutral]
        top_fac = specific[0][0] if specific else sold_fac.most_common(1)[0][0]
        return "culture:" + top_fac
    for rx, org, _ in rules["set_rules"]:
        if org and rx.search(name):
            return org
    return "generic"


def derive_lore_group(sid, name, typ, grp, src, org, arms_tier, rules):
    """Derive lore_group (rules first, regex last):
    1) sid_overrides; 2) strong mod_families; 3) arms == RELIC / ARTIFACTS;
    4) faction_culture_map on origin; 5) type_group_defaults (non-gear specific groups);
    6) set_rules (regex); 7) mod_fallbacks; 8) unknown."""
    ov = rules["sid_overrides"].get(sid)
    if ov:
        return ov["lore_group"]
    mf = rules["mod_families"].get(src)
    if mf:
        lg = mf["lore_group"]
        if lg == "wh_mixed":
            return "chaos" if rules["chaos_rx"].search(name) else "imperial"
        return lg
    if arms_tier == "RELIC" or typ == "ARTIFACTS":
        return "relic"
    if org in ("imperial", "chaos", "xenos", "selfmade", "savage", "tech", "relic"):
        return org
    if org.startswith("culture:"):
        fname = org[8:]
        mapped = rules["faction_culture_map"].get(fname)
        if mapped:
            return mapped["lore_group"]
        return org
    tgd = rules["type_group_defaults"]
    # For non-gear items whose group already defines a clear non-faction lore role (food/medical/trade/limb/map/etc.),
    # still allow set_rules to spot faction-specific items (e.g. Holy book, Swamp hashish, AI Core relic) first!
    for rx, _, lg in rules["set_rules"]:
        if rx.search(name):
            return lg
    if typ in tgd:
        return tgd[typ]["lore_group"]
    if grp in tgd:
        return tgd[grp]["lore_group"]
    fb = rules["mod_fallbacks"].get(src)
    if fb:
        return fb["lore_group"]
    return "unknown"


def unreachable_reason(typ, grp, is_worn, has_active_shop, has_any_vendor, is_looted, ref_types):
    """Return None if item is reachable in play, else a short reason string."""
    if grp == "item:token":
        return "token_or_debug"
    if is_worn or has_active_shop or is_looted or typ == "ARTIFACTS":
        return None
    if has_any_vendor:
        return "unreferenced_vendor_list"
    if ref_types:
        if ref_types <= {"RESEARCH", "BUILDING_FUNCTIONALITY", "BUILDING", "ITEM", "CROSSBOW", "WEAPON", "ARMOUR", "BLUEPRINT"}:
            return "craft_or_research_only"
        if ref_types <= {"DIALOGUE_LINE", "DIALOG_ACTION", "DIALOGUE", "FACTION_CAMPAIGN", "WORLD_EVENT_STATE"}:
            return "quest_or_dialogue_only"
    return "unreferenced"


def ranged_class(name, mod, i):
    if mod in RW.get("deny_mods", []):
        return "reject:mod"
    if NONLATIN.search(name):
        return "reject:nonlatin"
    if R_HARD.search(name):
        return "reject:modern/energy/auto"
    if R_ALLOW_FIRST.search(name):
        return "allow"
    if R_DENY.search(name):
        return "reject:modern/energy/auto"
    if R_ALLOW.search(name):
        return "allow"
    return "reject:unclassified"


REJ = set(json.load(open(os.path.join(ROOT, "rules", "game_rejected_sids.json"), encoding="utf-8"))["sids"])


def ctx_in_game(sid):
    return sid not in REJ


def arms_scale(out, pctl):
    """T-006 step 1 + T-009 step 2: one tier scale (ADR 0004).
    - ARMOUR/WEAPON in arms_audit.plan -> t1, arms_by = "plan" (only plan may grade RELIC).
    - Other gear (belt, neck, backpack, crossbow) -> T0..T4 by group percentile, arms_by = "pct".
    - Non-gear items (ITEM, MAP_ITEM, LIMB_REPLACEMENT, ARTIFACTS, non-backpack CONTAINER) -> T0..T4 by value percentile,
      arms_by = "value_pct"; never T5 or RELIC."""
    import arms_audit
    import kmm_build
    A = arms_audit.load_rules()
    P = arms_audit.plan(kmm_build.Ctx(), A, cat=out)["plan"]
    gbounds = A.get("group_percentiles") or [0.2, 0.4, 0.6, 0.8]
    for x in out:
        p = P.get(x["sid"])
        if p is not None:
            x["arms"], x["arms_by"] = p["t1"], "plan"
            continue
        v = pctl.get(x["sid"], 0.0)
        is_gear = x["type"] in GEAR_TYPES or x["group"] == "armour:backpack"
        if not is_gear:
            x["arms"] = next((arms_audit.TIERS[k] for k, t in enumerate(gbounds) if v < t), "T4")
            x["arms_by"] = "value_pct"
            continue
        if A.get("tier_by_group"):
            x["arms"] = next((arms_audit.TIERS[k] for k, t in enumerate(gbounds) if v < t), "T4")
        else:
            b = A["tier_percentiles"] if x["type"] in ("ARMOUR", "CONTAINER") else A["tier_percentiles_weapon"]
            x["arms"] = next((arms_audit.TIERS[k] for k, t in enumerate(b) if v < t), "T5")
        x["arms_by"] = "pct"


def arms_only():
    p = os.path.join(ROOT, "data", "catalog.json")
    d = json.load(open(p, encoding="utf-8"))
    by = collections.defaultdict(list)
    for x in d["items"]:
        by[x["group"]].append(x)

    def pct(vals, v):
        return (sum(1 for x in vals if x < v) + 0.5 * sum(1 for x in vals if x == v)) / max(1, len(vals))
    pctl = {}
    for lst in by.values():
        sv, pv = sorted(x.get("stat_score", 0.0) for x in lst), sorted(float(x.get("value", 0)) for x in lst)
        for x in lst:
            is_gear = x["type"] in GEAR_TYPES or x["group"] == "armour:backpack"
            pctl[x["sid"]] = (0.8 * pct(sv, x.get("stat_score", 0.0)) + 0.2 * pct(pv, float(x.get("value", 0)))) if is_gear else pct(pv, float(x.get("value", 0)))
    arms_scale(d["items"], pctl)
    json.dump(d, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=0)
    print(json.dumps({"items": len(d["items"]), "by_arms": collections.Counter(x["arms"] for x in d["items"]).most_common(),
                      "by_arms_by": collections.Counter(x["arms_by"] for x in d["items"]).most_common()}, ensure_ascii=False))


def _is_human_backpack(i):
    m = i.values.get("mesh")
    return (i.type_name == "CONTAINER" and i.values.get("slot") == 12 and isinstance(m, str) and m.strip()
            and re.search(r"backpack|knapsack|satchel|rucksack|\bbag\b|pack\b", i.name or "", re.I)
            and not re.search(r"quiver|crystal|barrel|luggage|mount|hat\b|basket|food", i.name or "", re.I)
            and not ANIMAL_BP.search(i.name or "") and not ANIMAL_BP.search(m))


def item_group(i):
    t = i.type_name
    if t == "CONTAINER":
        if _is_human_backpack(i):
            return "armour:backpack"
        m = str(i.values.get("mesh") or "")
        return "container:animal" if (ANIMAL_BP.search(i.name or "") or ANIMAL_BP.search(m)) else "container:other"
    if t == "ARMOUR":
        s = i.values.get("slot")
        return "armour:" + (ATTACH[s] if isinstance(s, int) and 0 <= s < len(ATTACH) else str(s))
    if t == "WEAPON":
        return "weapon:" + WEAPON_CAT.get(i.values.get("skill category"), str(i.values.get("skill category")))
    if t == "CROSSBOW":
        return "crossbow"
    if t == "MAP_ITEM":
        return "map"
    if t == "LIMB_REPLACEMENT":
        return "limb"
    if t == "ARTIFACTS":
        return "artifact"
    return "item:" + _items.group_of(i)


def make_mesh_checker(data_dir, lo, exr, merged=None, tex_fix_map=None):
    """mesh_problem(item, source_mod) -> reason or None: the mesh, skeleton, and texture check of the catalog (also used by the wardrobe for
    named picks outside the catalog)."""
    import mesh_skel
    check_mods = set(exr.get("mesh_check_mods", {}).get("list") or []) or {x["file"] for x in lo["wh"] + lo.get("extra", [])}
    folders = {x["file"]: os.path.dirname(x["path"]) for x in lo["base"] + lo["wh"] + lo.get("extra", [])}
    files_by_name = {}
    tex_names = set()
    for f, d in folders.items():
        for dp, _, fs in os.walk(d):
            for fn in fs:
                low = fn.lower()
                if f in check_mods and low.endswith(".mesh"):
                    files_by_name.setdefault(low, os.path.join(dp, fn))
                if low.endswith((".dds", ".png", ".tga", ".jpg")):
                    tex_names.add(low)
    for dp, _, fs in os.walk(data_dir):
        for fn in fs:
            low = fn.lower()
            if low.endswith((".dds", ".png", ".tga", ".jpg")):
                tex_names.add(low)
    van_names = set()
    for dp, _, fs in os.walk(os.path.join(data_dir, "items")):
        van_names |= {fn.lower() for fn in fs}
    other_names = set()
    for f, d in folders.items():
        if f not in check_mods:
            for dp, _, fs in os.walk(d):
                other_names |= {fn.lower() for fn in fs if fn.lower().endswith(".mesh")}
    all_by_name = {}
    for f, d in folders.items():
        for dp, _, fs in os.walk(d):
            for fn in fs:
                if fn.lower().endswith(".mesh"):
                    all_by_name.setdefault(fn.lower(), os.path.join(dp, fn))
    tex_fix_map = tex_fix_map or {}

    def _missing_tex(rec):
        ov = tex_fix_map.get(rec.sid) or {}
        for k, v in rec.values.items():
            if k in ov:
                v = ov[k]
            if isinstance(v, str) and v.strip():
                bn = v.replace("/", "\\").split("\\")[-1].strip().lower()
                if bn.endswith((".dds", ".png", ".tga", ".jpg")) and bn not in tex_names:
                    return f"{k}: no tex {bn}"
        return None

    def mesh_problem(i, src, force=False):
        """force: check the item whatever its mod (named picks), the mesh is looked up in every mod folder."""
        if i.type_name == "ARMOUR":
            has_mesh = bool((i.values.get("mesh") or "").strip() or (i.values.get("mesh female") or "").strip())
            has_tex = any(isinstance(v, str) and v.strip() and v.lower().endswith((".dds", ".png", ".tga", ".jpg")) for v in i.values.values())
            if not has_mesh and not has_tex:
                return "empty mesh and texture"
        if (force or src in check_mods) and i.type_name in ("ARMOUR", "WEAPON", "CONTAINER"):
            for k in (("mesh", "mesh female") if i.type_name in ("ARMOUR", "CONTAINER") else ("mesh", "bare sword", "sheath")):
                v = i.values.get(k)
                if not (isinstance(v, str) and v.strip()):
                    continue
                n = v.replace("/", "\\").split("\\")[-1].strip().lower()
                p = (all_by_name if force else files_by_name).get(n)
                if p is None:
                    if n in van_names or (n in other_names and not force):
                        continue
                    return f"{k}: no file {n}"
                r = mesh_skel.check_mesh(p, [os.path.dirname(p), folders.get(src, "")])
                if r:
                    return f"{k} {n}: {r}"
        if (force or src in check_mods or merged is not None) and i.type_name in ("ARMOUR", "WEAPON", "CROSSBOW"):
            mt = _missing_tex(i)
            if mt:
                return mt
            if merged:
                for mcat in ("material", "material spec", "material specs", "weapon material"):
                    for mr in i.refs.get(mcat, []):
                        mat = merged.get(mr.target)
                        if mat is not None:
                            mt2 = _missing_tex(mat)
                            if mt2:
                                return f"mat {mat.sid} {mt2}"
        return None
    return mesh_problem


def main():
    if "--arms" in sys.argv:
        return arms_only()
    lore_rules = load_lore_rules()
    lo, van, base, wh = ctx.load()
    layers = van + base + wh
    COMPAT = {"Animation - Collection Pack.mod", "MEGA - Item Integration Patch.mod"}
    loaded = {n for n, _, _ in layers}
    M, first = {}, {}
    for n, m, err in layers:
        if m is None:
            print(f"WARN: skipping unreadable mod {n}: {err}")
            continue
        for it in m.items:
            if (it.change == kmod.CHANGE_NEW or n in ctx.VANILLA) and n not in COMPAT:
                first.setdefault(it.sid, n)
        kmod.apply(M, m)
    origin = {}
    for sid in M:
        mm = re.match(r"^\d+-(.+\.(?:mod|base))$", sid)
        origin[sid] = mm.group(1) if mm and mm.group(1) in loaded else first.get(sid, "?")

    # --- wearers, shop owners, loot sources, and referrers
    # town -> owner faction name, and squad -> town owner fallback
    sq_town_fac = collections.defaultdict(collections.Counter)
    active_vls = set()
    vl_fac = collections.defaultdict(collections.Counter)
    for t in M.values():
        if t.type_name == "TOWN" and not t.values.get("REMOVED"):
            frefs = t.refs.get("faction", [])
            tf = M.get(frefs[0].target) if frefs else None
            for cat in ("residents", "bar squads", "roaming squads"):
                for r in t.refs.get(cat, []):
                    if tf:
                        sq_town_fac[r.target][tf.name] += 1
            for r in t.refs.get("loot spawn", []):
                active_vls.add(r.target)
                if tf:
                    vl_fac[r.target][tf.name] += 1
        elif t.type_name == "FACTION" and not t.values.get("REMOVED"):
            for cat in ("item spawns armoury", "item spawns bar", "item spawns HQ", "item spawns resident", "item spawns treasure"):
                for r in t.refs.get(cat, []):
                    active_vls.add(r.target)
                    vl_fac[r.target][t.name] += 1

    char_fac = collections.defaultdict(collections.Counter)
    for sq in M.values():
        if sq.type_name not in ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE") or sq.values.get("REMOVED"):
            continue
        frefs = sq.refs.get("faction", [])
        f = M.get(frefs[0].target) if frefs else None
        fname = f.name if f else (sq_town_fac[sq.sid].most_common(1)[0][0] if sq_town_fac.get(sq.sid) else None)
        if fname:
            for cat in ("leader", "squad", "squad2", "choosefrom list"):
                for r in sq.refs.get(cat, []):
                    char_fac[r.target][fname] += 1
        for r in sq.refs.get("vendors", []):
            active_vls.add(r.target)
            if fname:
                vl_fac[r.target][fname] += 1

    worn = collections.defaultdict(collections.Counter)
    carried_by = collections.defaultdict(collections.Counter)
    for ch in M.values():
        if ch.type_name != "CHARACTER" or ch.values.get("REMOVED"):
            continue
        cf = char_fac.get(ch.sid)
        if not cf:
            frefs = ch.refs.get("faction", [])
            f = M.get(frefs[0].target) if frefs else None
            if f:
                cf = {f.name: 1}
        for cat in ("clothing", "weapons", "crossbows", "backpack"):
            for r in ch.refs.get(cat, []):
                if cf:
                    for fn, k in cf.items():
                        worn[r.target][fn] += k
                else:
                    worn[r.target]["(unassigned)"] += 1
        for cat in ("inventory", "death items", "blueprints"):
            for r in ch.refs.get(cat, []):
                if cf:
                    for fn, k in cf.items():
                        carried_by[r.target][fn] += k
                else:
                    carried_by[r.target]["(unassigned)"] += 1

    sold = collections.defaultdict(list)
    sold_active = set()
    sold_fac = collections.defaultdict(collections.Counter)
    for vl in M.values():
        if vl.type_name == "VENDOR_LIST" and not vl.values.get("REMOVED"):
            is_act = vl.sid in active_vls
            vfacs = vl_fac.get(vl.sid, {})
            for cat, rs in vl.refs.items():
                for r in rs:
                    sold[r.target].append(vl.name)
                    if is_act:
                        sold_active.add(r.target)
                    for fn, k in vfacs.items():
                        sold_fac[r.target][fn] += k

    looted = set()
    ref_types = collections.defaultdict(set)
    for rec in M.values():
        if rec.values.get("REMOVED"):
            continue
        tn = rec.type_name
        for cat, rs in rec.refs.items():
            for r in rs:
                ref_types[r.target].add(tn)
                if tn in ("ITEM_PLACEMENT_GROUP", "ARTIFACTS", "NEST_ITEM"):
                    looted.add(r.target)
                elif tn == "BUILDING_FUNCTIONALITY" and cat == "produces":
                    looted.add(r.target)

    MESH = ("mesh", "mesh female", "ground mesh", "bare sword", "sheath", "vest texture", "vest texture female")
    items = []
    for i in M.values():
        if i.type_name not in ALL_ITEM_TYPES or not i.name or not ctx_in_game(i.sid) or i.values.get("REMOVED"):
            continue
        if i.type_name in GEAR_TYPES:
            if not any(isinstance(i.values.get(k), str) and i.values.get(k).strip() for k in MESH):
                continue
            if i.type_name == "ARMOUR" and i.values.get("slot") == 12:
                continue
        items.append(i)
    phantom = [i for i in items if origin.get(i.sid, "?") == "?"]
    items = [i for i in items if origin.get(i.sid, "?") != "?"]

    groups = collections.defaultdict(list)
    grp_of = {}
    for i in items:
        g = item_group(i)
        grp_of[i.sid] = g
        groups[g].append(i)

    def num(i, k, d=0.0):
        v = i.values.get(k, d)
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else d

    def stat_score(i):
        if i.type_name == "ARMOUR":
            mat = {0: 1.0, 1: 2.0, 2: 3.0, 3: 4.0}.get(int(num(i, "material type", 0)), 1.0)
            cov = sum(r.v0 for r in i.refs.get("part coverage", [])) / 100.0
            bonus = num(i, "cut def bonus") + num(i, "blunt def bonus") + 0.5 * max(0.0, num(i, "pierce def mult", 1.0) - 1.0)
            mob = (1 - num(i, "combat speed mult", 1.0)) + 0.5 * (1 - num(i, "dodge mult", 1.0))
            return mat * max(cov, 0.2) * (1 + bonus) + 0.05 * min(num(i, "weight kg"), 25.0) + num(i, "combat def bonus") / 10 + num(i, "level bonus") / 20 - mob
        if i.type_name == "WEAPON":
            dmg = num(i, "cut damage multiplier") + 0.8 * num(i, "blunt damage multiplier") + num(i, "pierce damage multiplier")
            return dmg * (1 + max(-0.5, num(i, "armour penetration"))) + num(i, "attack mod") / 20 + 0.05 * min(num(i, "weight kg"), 25.0)
        if i.type_name == "CROSSBOW":
            dmg = num(i, "pierce damage max 0", num(i, "pierce damage"))
            reload = max(0.5, (num(i, "reload time min", 3) + num(i, "reload time max", 4)) / 2)
            return dmg * (1 + num(i, "accuracy perfect skill") / 100) * max(1.0, num(i, "num shots", 1)) ** 0.3 / reload + num(i, "range") / 1000
        return num(i, "value") / 1000.0

    def pct(vals, v):
        n = len(vals)
        return (sum(1 for x in vals if x < v) + 0.5 * sum(1 for x in vals if x == v)) / max(1, n)

    tier, score_of, pctl = {}, {}, {}
    for g, lst in groups.items():
        st = {i.sid: stat_score(i) for i in lst}
        pr = {i.sid: float(i.values.get("value", 0) or 0) for i in lst}
        sv, pv = sorted(st.values()), sorted(pr.values())
        for i in lst:
            is_gear = i.type_name in GEAR_TYPES or g == "armour:backpack"
            p = (0.8 * pct(sv, st[i.sid]) + 0.2 * pct(pv, pr[i.sid])) if is_gear else pct(pv, pr[i.sid])
            pctl[i.sid] = p
            score_of[i.sid] = round(st[i.sid], 3)
            tier[i.sid] = "T3" if p >= 0.97 else "T2" if p >= 0.70 else "T1" if p >= 0.30 else "T0"
            m = re.search(r"\[T(\d)", i.name)
            if m and i.sid.endswith("-KMM_Relics.mod"):
                tier[i.sid] = "T" + m.group(1)

    exr = json.load(open(os.path.join(ROOT, "rules", "excluded_mods.json"), encoding="utf-8"))
    skip_mods = EXCLUDE_MODS | set(exr["mods"])
    race_lock = {sid: [r.sid for r in M.values() if r.type_name == "RACE" and re.search(rx, r.name or "", re.I)]
                 for sid, rx in exr["item_race_lock"].items() if not sid.startswith("_")}
    tf_map = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8")).get("tex_fix", {}).get("map", {})
    mesh_problem = make_mesh_checker(ctx.DATA, lo, exr, merged=M, tex_fix_map=tf_map)
    excluded_items = []

    out = []
    for i in items:
        src = origin.get(i.sid, "?")
        if src in skip_mods:
            continue
        if i.sid in exr.get("items", {}):
            excluded_items.append({"sid": i.sid, "name": i.name, "mod": src, "reason": exr["items"][i.sid]})
            continue
        if i.type_name in GEAR_TYPES or grp_of[i.sid] == "armour:backpack":
            mp = mesh_problem(i, src)
            if mp:
                excluded_items.append({"sid": i.sid, "name": i.name, "mod": src, "reason": mp})
                continue
        fac_worn = collections.Counter({k: v for k, v in worn.get(i.sid, {}).items() if k != "(unassigned)"})
        fac_carried = collections.Counter({k: v for k, v in carried_by.get(i.sid, {}).items() if k != "(unassigned)"})
        fac_sold = sold_fac.get(i.sid, collections.Counter())
        name = i.name
        g = grp_of[i.sid]
        org = derive_origin(name, i.type_name, src, fac_worn or fac_carried, fac_sold, lore_rules)
        styles = [k for k, rx in STYLE.items() if rx.search(name)]
        extra = {}
        if NONLATIN.search(name):
            extra["nonlatin"] = True
        if i.type_name == "CROSSBOW":
            extra["ranged"] = ranged_class(name, src, i)
            extra["firearm"] = bool(R_FIREARM.search(name))
        unr = unreachable_reason(
            i.type_name, g,
            is_worn=bool(worn.get(i.sid) or carried_by.get(i.sid)),
            has_active_shop=(i.sid in sold_active),
            has_any_vendor=bool(sold.get(i.sid)),
            is_looted=(i.sid in looted),
            ref_types=ref_types.get(i.sid, set()),
        )
        if unr:
            extra["unreachable"] = unr
        rec_out = {
            **extra,
            "sid": i.sid, "name": name, "type": i.type_name, "group": g, "tier": tier[i.sid],
            "stat_score": score_of[i.sid], "value": int(i.values.get("value", 0) or 0),
            "origin": org, "styles": styles, "mod": src,
            "worn_by": dict(fac_worn.most_common(5)),
            "wearers": sorted(fac_worn),   # every faction that wears it: worn_by keeps five for the build streams, the clash metric needs all
            "sold_in": sorted(set(sold.get(i.sid, [])))[:6],
        }
        if fac_sold:
            rec_out["sold_by"] = dict(fac_sold.most_common(5))
        if i.sid in race_lock:
            rec_out["race_lock"] = race_lock[i.sid]
        out.append(rec_out)

    arms_scale(out, pctl)
    for x in out:
        x["lore_group"] = derive_lore_group(x["sid"], x["name"], x["type"], x["group"], x["mod"], x["origin"], x.get("arms"), lore_rules)

    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    json.dump({"_doc": "items that did not reach the catalog/pools: mesh without a file, or a skeleton unlike the base item (stretch on animations)",
               "items": excluded_items}, open(os.path.join(ROOT, "data", "catalog_excluded.json"), "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    json.dump({"_doc": __doc__, "count": len(out), "items": out}, open(os.path.join(ROOT, "data", "catalog.json"), "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=0)

    # --- CHARACTER inventory loot pool (kept compatible with wardrobe.py)
    RL = json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8")).get("loot", {})
    bad = re.compile(RL.get("bad_rx", "$^"), re.I)
    loot = []
    for i in M.values():
        if i.type_name != "ITEM" or not i.name or not ctx_in_game(i.sid) or not i.name.isascii() or bad.search(i.name):
            continue
        src = origin.get(i.sid, "?")
        if src not in RL.get("mods", []) or i.values.get("artifact") or i.values.get("persistent") or i.values.get("food crop"):
            continue
        fn, val, wt = i.values.get("item function") or 0, int(i.values.get("value", 0) or 0), num(i, "weight kg")
        if wt > RL.get("max_weight", 6) or not (RL.get("min_value", 15) <= val <= RL.get("max_value", 6000)):
            continue
        if fn == 3:
            kind = "food"
        elif fn == 8:
            kind = "drug"
        elif fn == 13 and i.values.get("trade item"):
            kind = "book"
        elif fn == 0 and i.values.get("trade item"):
            kind = "luxury" if val >= 1000 else "junk"
        else:
            continue
        loot.append({"sid": i.sid, "name": i.name, "mod": src, "value": val, "kind": kind})
    json.dump({"_doc": "loot pool of CHARACTER inventory (tools/catalog.py, rules rules/streams/wardrobe.json loot)", "count": len(loot), "items": loot},
              open(os.path.join(ROOT, "data", "catalog_loot.json"), "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=0)

    def C(key):
        return collections.Counter(key(x) for x in out)
    unknowns = [x for x in out if x["lore_group"] == "unknown"]
    summ = {
        "total": len(out), "loot": len(loot),
        "by_type": C(lambda x: x["type"]).most_common(),
        "by_lore_group": C(lambda x: x["lore_group"]).most_common(),
        "by_origin_class": C(lambda x: x["origin"].split(":")[0]).most_common(),
        "by_unreachable": collections.Counter(x["unreachable"] for x in out if x.get("unreachable")).most_common(),
        "unknown_count": len(unknowns),
        "unknown_by_mod": collections.Counter(x["mod"] for x in unknowns).most_common(20),
        "unknown_by_group": collections.Counter(x["group"] for x in unknowns).most_common(15),
        "unknown_samples": [[x["sid"], x["name"], x["type"], x["group"], x["mod"]] for x in unknowns[:25]],
        "crossbow_ranged": dict(collections.Counter(x["ranged"] for x in out if x["type"] == "CROSSBOW")),
        "nonlatin": sum(1 for x in out if x.get("nonlatin")),
        "excluded_mesh": len(excluded_items),
        "race_locked": sum(1 for x in out if "race_lock" in x),
        "phantom_compat_stubs_excluded": len(phantom),
        "by_group": C(lambda x: x["group"]).most_common(),
        "by_tier": C(lambda x: x["tier"]).most_common(),
        "by_arms": C(lambda x: x["arms"]).most_common(),
        "top_cultures": C(lambda x: x["origin"]).most_common(25),
        "by_style": collections.Counter(s for x in out for s in x["styles"]).most_common(),
        "unworn_unsold": sum(1 for x in out if not x["worn_by"] and not x["sold_in"]),
        "by_mod_top": C(lambda x: x["mod"]).most_common(20),
        "group_x_tier": {g: dict(collections.Counter(x["tier"] for x in out if x["group"] == g)) for g, _ in C(lambda x: x["group"]).most_common(12)},
    }
    json.dump(summ, open(os.path.join(ROOT, "data", "catalog_summary.json"), "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    print(json.dumps({k: summ[k] for k in ("total", "by_type", "by_lore_group", "by_origin_class", "by_unreachable", "unknown_count", "unknown_by_mod")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
