"""G WARDROBE stream (rules/streams/wardrobe.json, model - docs/generated/WARDROBE.md §3).

A faction pool = own production (items of its culture by the catalog + unused items by style affinity)
            + trade with neighbours (pools of factions with relation ≥ trade_min) + trophies from enemies (≤ trophy_max)
            (+ homemade items for the poor). Tiers by stats (data/catalog.json), the tier range - by faction wealth.
Variants are added to characters in the slots they already have (the silhouette is kept), weights - by wealth class;
to the elite - 1-2 identifying items of the faction (the slot is replaced entirely); to bandits - a T3 relic with weight 1 (≈1:45000).
Absorbs stream D: quality levels (armour grade / upgrade chance / weapon level), WH T0 items; bandit trophies from ECONOMY.
Fields (DECISIONS 2026-11-11): CHARACTER clothing/weapons/crossbows/weapon level/armour grade/armour upgrade chance;
VENDOR_LIST clothing. Additions only - existing variants are not removed (except the slot of the elite identifying item).
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import json
import random
import re
import zlib
from math import ceil as math_ceil

from kmod import DELETED_REF, F32, Ref

TIERS = ["T0", "T1", "T2", "T3"]
FOOT = ("inventory footprint width", "inventory footprint height")


def fit_footprint(values, section):
    """Values to write so an item fits its plugin section [width, height]: each side cut to the section's; {} when it already fits."""
    new = {k: min(values[k], lim) for k, lim in zip(FOOT, section)}
    return {k: v for k, v in new.items() if v != values[k]}


def slot_misfits(items, enum, sections):
    """ARMOUR in a plugin slot with a footprint bigger than that slot's section: the game cannot put it in. enum: group -> AttachSlot,
    sections: group -> [width, height]."""
    limit = {enum[g]: tuple(sections[g]) for g in sections}
    out = []
    for it in items:
        lim = limit.get(it.values.get("slot")) if it.type_name == "ARMOUR" else None
        if lim and fit_footprint(it.values, lim):
            out.append("%s (%s) %dx%d in slot %d of %dx%d" % ((it.name, it.sid) + tuple(it.values[k] for k in FOOT) + (it.values["slot"],) + lim))
    return sorted(out)


_NP_ATTACH = ["weapon", "back", "hair", "hat", "eyes", "body", "legs", "none", "shirt", "boots", "gloves", "neck", "backpack", "beard", "belt"]


def _np_group(it):   # tools/catalog.py item_group for ARMOUR
    sl = it.values.get("slot")
    return "armour:" + (_NP_ATTACH[sl] if isinstance(sl, int) and 0 <= sl < len(_NP_ATTACH) else str(sl))


def build(ctx, s, rules):
    M = ctx.M
    cat = [x for x in json.load(open(rules["catalog"], encoding="utf-8"))["items"]
           if x["sid"] in M and M[x["sid"]].type_name == x["type"] and not re.search(r"-KMM_\w+\.mod$", x["sid"])
           and not re.search(r"^#|\btest(er|ing)?\b|debug|dummy item|placeholder", x["name"], re.I)]   # without debug items
    cat = [x for x in cat if not x.get("nonlatin")                                                # without an English name - not taken
           and (x["type"] != "CROSSBOW" or x.get("ranged") == "allow" or x["origin"] in ("imperial", "chaos", "xenos"))]   # firearms - by the playtest rule
    # --- WARD_SHARE C: mod ARMOUR without a mesh of their own (mesh/mesh female empty or .\data\...) look like vanilla - removed from the candidate pools.
    # Vanilla is untouched; exceptions: slots_ext sources and the bandit relic (T3 in the bandit_relic slot).
    if rules.get("require_own_mesh"):
        van_names = {n for n, _, _ in ctx.van}
        sx_src = {i["sid"] for i in rules["slots_ext"]["items"]}
        br_ = rules["bandit_relic"]

        def own_mesh(it):   # own look: own mesh OR own texture (a recolour with a new texture is visible to the eye, 2026-11-13)
            for k, v in it.values.items():
                if not isinstance(v, str) or not v.strip():
                    continue
                vl = v.strip().lower().replace("/", "\\")
                if vl.startswith(".\\data\\") or vl.startswith("data\\"):
                    continue
                if k in ("mesh", "mesh female") or vl.endswith((".dds", ".png", ".tga", ".jpg")):
                    return True
            return False
        n0 = len(cat)
        own_ok = set(rules.get("own_mesh_ok_mods", []))   # mods whose ".\data\\" meshes are really their own (reason in rules/streams/wardrobe.json _own_mesh_ok_doc)
        cat = [x for x in cat if x["type"] != "ARMOUR" or ctx.origin.get(x["sid"]) in van_names or ctx.origin.get(x["sid"]) in own_ok or x["sid"] in sx_src
               or (x["tier"] == br_["tier"] and x["group"] == br_["slot"]) or own_mesh(M[x["sid"]])]
        s.report["no_own_mesh_excluded"] = n0 - len(cat)
    LOOT = json.load(open((KMM_ROOT + r"\data\catalog_loot.json"), encoding="utf-8"))["items"]
    LOOT = [x for x in LOOT if x["sid"] in M and M[x["sid"]].type_name == "ITEM"]
    CLOAK = re.compile(rules["cloak_rx"], re.I)
    slots = rules["slots"]
    # an item that is a race body part (rules/excluded_mods.json item_race_lock, e.g. Whistler Suit): only for characters with an explicit race from the list
    LOCK = {x["sid"]: set(x["race_lock"]) for x in cat if x.get("race_lock")}

    # --- WH T0 items (from stream D) ----------------------------------------------------
    t0_items = []
    for spec in rules["t0"]["items"]:
        src = ctx.find(*spec["src"])
        vals = {}
        for k, mult in spec["mult"].items():
            v = src.values[k]
            vals[k] = int(round(v * mult)) if isinstance(v, int) and not isinstance(v, bool) else F32(v * mult)
        vals["description"] = (src.values.get("description", "") + " Worn trophy from a fallen expedition.").strip()
        it = s.new(src.type_name, spec.get("prefix", "") + src.name + spec.get("suffix", ""), template=src.sid, values=vals)   # T-015 D1: a plain leading word, no brackets
        grp = None
        grp = next((x["group"] for x in cat if x["sid"] == src.sid), None)
        t0_items.append({"sid": it.sid, "name": it.name, "group": grp, "tier": "T0", "arms": "T0", "origin": "imperial", "styles": ["scrap"],
                         "worn_by": {}, "sold_in": [], "type": it.type_name})
        s.report["t0_items"] += 1
    cat += t0_items

    # --- SLOTS: clones of small items into Nexus 1838 slots (EYES=4, GLOVES=10, NECK=11); the source is not changed, removed from our pools ---------
    SX = dict(rules["slots_ext"])
    if SX.get("enabled", True) is False:   # switch rules/features.json: slots_ext=false -> no clones
        SX["items"] = []
    hum_rx, hum_deny = re.compile(SX["human_mesh_rx"], re.I), re.compile(SX["human_deny_rx"], re.I)
    _ex_mods = set(json.load(open(KMM_ROOT + r"\rules\excluded_mods.json", encoding="utf-8")).get("mods", []))
    HUMAN_RACES = [r.sid for r in ctx.all("RACE")
                   if hum_rx.search(str(r.values.get("male mesh") or "")) and not hum_deny.search(r.name or "")
                   and r.sid.split("-", 1)[-1] not in _ex_mods]
    s.report["slotx_human_races"] = len(HUMAN_RACES)
    HUMAN_SET = set(HUMAN_RACES)
    src_cat = {x["sid"]: x for x in cat}
    SRC_SIDS = {i["sid"] for i in SX["items"]}
    CLONES, clone_of, vendor_clone = [], {}, []
    for spec in SX["items"]:
        src = M.get(spec["sid"])
        if src is None or src.type_name != "ARMOUR" or spec["sid"] not in src_cat:
            s.report["slotx_missing_src"] += 1
            continue
        allow = [r.target for r in src.refs.get("races", [])]
        if allow and set(allow) & HUMAN_SET:   # the author allowed humans (Greenlander/Scorchlander) - so a human body:
            # the clone gets all races with this body (playtest 17.11: an Astartes could not put on glasses at the neck from such a list)
            races_ref = [Ref(t_, 0, 0, 0) for t_ in list(dict.fromkeys(allow + HUMAN_RACES))]
            rkind = "data+human"
        elif allow:   # a restriction in the source data without humans (the mod author) - keep as is
            races_ref = [Ref(t_, 0, 0, 0) for t_ in allow]
            rkind = "data"
        else:       # no data, the mesh is human - only races with a human body
            races_ref = [Ref(t_, 0, 0, 0) for t_ in HUMAN_RACES]
            rkind = "human"
        clone_name = spec.get("name") or src.name
        fit = fit_footprint(src.values, SX["sections"][spec["group"]])   # a body or belt item can be bigger than the slot's box
        if fit:
            s.report["slotx_footprint_fitted"] += 1
        it = s.new("ARMOUR", clone_name, template=src.sid, values={"slot": SX["enum"][spec["group"]], **fit})
        if races_ref:
            it.refs["races"] = races_ref
        so = src_cat[spec["sid"]]
        tier = so["tier"] if TIERS.index(so["tier"]) <= TIERS.index(SX["tier_max"]) else SX["tier_max"]
        ent = {**{k: v for k, v in so.items() if k not in ("sid", "group", "tier")}, "sid": it.sid, "group": spec["group"], "tier": tier,
               "name": it.name, "slotx": True, "src": spec["sid"], "rkind": rkind, "wearers_only": bool(spec.get("keep_source"))}
        CLONES.append(ent)
        clone_of[it.sid] = spec["sid"]
        s.report[f"slotx_clone:{spec['group']}"] += 1
        s.report[f"slotx_races:{rkind}"] += 1
    KEEP_SRC = {i["sid"] for i in SX["items"] if i.get("keep_source")}   # body items copied to HANDS: the body piece stays in its pools, the player only gains
    cat = [x for x in cat if x["sid"] not in SRC_SIDS or x["sid"] in KEEP_SRC] + CLONES
    # the same shops as the source: a clone is added to every VENDOR_LIST where the source is sold (not more than vendor_cap per item)
    vl_all = sorted((v for v in ctx.all("VENDOR_LIST") if v.refs.get("clothing")), key=lambda v: v.sid)
    vend_n = collections.Counter()
    for c_ in CLONES:
        for vl in vl_all:
            if vend_n[c_["sid"]] >= SX["vendor_cap"]:
                break
            for r in vl.refs["clothing"]:
                if r.target == c_["src"]:
                    vendor_clone.append((vl.sid, Ref(c_["sid"], r.v0, r.v1, r.v2)))
                    vend_n[c_["sid"]] += 1
                    break
    s.report["slotx_vendor_refs"] = len(vendor_clone)
    G = {x["sid"]: x["group"] for x in cat}

    # --- DEDUP-POOLS (rules/dedup_canonical.json, tools/dedup_canonical.py): exact clones and recolours = one item in the pool -------------
    # BK: sid -> group key (the repeat counter and the choice weight - per group); inside a group a canon (clones) or a colour (family).
    # slots_ext (CLONES) and their sources are not part of the groups. Foreign records are not changed.
    DP = rules.get("dedup_pools", {})
    BK, CANON_OF, COLOR_OF = {}, {}, {}
    if DP.get("enabled"):
        dcan = json.load(open(DP["file"], encoding="utf-8"))
        in_cat = {x["sid"] for x in cat if not x.get("slotx")}
        for g_ in dcan["clone_groups"]:
            mem = [g_["canon"]] + g_["clones"]
            if g_["canon"] in in_cat:
                for m_ in mem:
                    if m_ in in_cat:
                        BK[m_] = "dg:" + g_["canon"]
                        CANON_OF[m_] = g_["canon"]
        for f_ in dcan["families"]:
            ents = [e for e in f_["members"] if e["sid"] in in_cat]
            if len(ents) < 2:
                continue
            for e in ents:
                COLOR_OF[e["sid"]] = e["color"]
                for m_, c_ in list(CANON_OF.items()) + [(e["sid"], e["sid"])]:
                    if c_ == e["sid"]:
                        BK[m_] = "df:" + f_["key"]
        s.report["dedup_clone_items"] = sum(1 for k in BK if k in CANON_OF and BK[k].startswith("dg:"))
        s.report["dedup_group_keys"] = len(set(BK.values()))
        s.report["dedup_family_items"] = sum(1 for v in BK.values() if v.startswith("df:"))
    CUR_FAC = [None]   # faction of the current character/shop - for the cultural colour choice inside a group

    class GSet(set):
        """have: the character already wears any item of the group -> the other items of the group count as "in stock" (one colour per character)."""
        def __init__(self, it=()):
            super().__init__()
            for v in it:
                self.add(v)

        def add(self, v):
            set.add(self, v)
            if v in BK:
                set.add(self, BK[v])

        def __contains__(self, v):
            return set.__contains__(self, v) or (v in BK and set.__contains__(self, BK[v]))

    # PALETTE (2026-11-14, playtest: "remove the abundance of recolours, grim dark shades where appropriate and for whom appropriate"):
    # a bright colour (by name/hex, tools/palette_audit.py -> data/palette_audit.json) in the added pools - only for factions to whom it belongs by lore.
    PAL = rules.get("palette") or {}
    IC = {}
    if PAL.get("enabled"):
        try:
            IC = json.load(open(PAL["item_colors"], encoding="utf-8"))["item_colors"]
        except Exception:
            IC = {}

    def pal_ok(y, fname):
        c = IC.get(y["sid"])
        if not c or c[0] != "bright":
            return True
        return c[1] in PAL.get("faction_bright_ok", {}).get(fname or "", ())

    def member_pick(rng, members):
        """Inside a group: clones -> canon; recolours -> weight 1, ×3 if the colour is worn by this faction by the catalog, × the faction color_pref."""
        m2 = [x for x in members if x["sid"] not in CANON_OF or CANON_OF[x["sid"]] == x["sid"]] or members
        if IC:
            m2 = [x for x in m2 if pal_ok(x, CUR_FAC[0])] or m2   # of the recolours - a colour appropriate for the faction
        if len(m2) == 1:
            return m2[0]
        fn_ = CUR_FAC[0]
        cp = DP.get("color_pref", {}).get(fn_, {}) if fn_ else {}
        w_ = [(DP.get("worn_mult", 3.0) if fn_ and fn_ in x["worn_by"] else 1.0) * cp.get(COLOR_OF.get(x["sid"], ""), 1.0) for x in m2]
        return rng.choices(m2, weights=w_)[0]

    # --- factions, wealth, relations -----------------------------------------------------
    # "not real" in Kenshi only hides the faction from the interface lists (Cannibals, Fogmen, Shrieking Bandits, Skeleton Legion...) -
    # their squads are real. Until 2026-11-14 the wardrobe dropped them, and ~500 characters were dressed as factionless. The name is behind a normal record.
    facs = {}
    for f in sorted(ctx.all("FACTION"), key=lambda f: bool(f.values.get("not real", False))):
        facs.setdefault(f.name, f)
    frule = {ctx.find(*f["faction"]).name: f for f in rules["factions"]}

    def wealth(fname):
        if fname is None:
            return "mid", "T0", "T1"
        f = frule.get(fname)
        if f:
            return {"T0": "poor", "T1": "mid"}.get(f["base"], "rich"), f["base"], f["leader"]
        if facs[fname].values.get("fundamental type") == 8:
            return "poor", "T0", "T1"
        return "mid", "T0", "T1"

    rel = collections.defaultdict(dict)
    rel_dir = collections.defaultdict(dict)   # T-009 step 3: a faction's own relation list only (a trophy source is who it fights, not who fights it)
    for f in facs.values():
        for r in f.refs.get("relations", []):
            if r.target in M and M[r.target].name in facs:
                rel[f.name][M[r.target].name] = r.v0
                rel_dir[f.name][M[r.target].name] = r.v0
                rel[M[r.target].name].setdefault(f.name, r.v0)   # we symmetrise relations for the pools

    # --- pools: own production -------------------------------------------------------------
    own = collections.defaultdict(list)
    # gusoku_gate: items placed only by name to listed factions (never by style, selfmade, generic or trade); the rest is craft only
    GATE = [(re.compile(g_["name_rx"], re.I), g_.get("factions", []), set(g_.get("slots", []))) for g_ in rules.get("gusoku_gate", {}).get("items", [])]

    def gated(x):
        return any(rx_.search(x["name"]) for rx_, _, _ in GATE)
    for x in cat:
        for rx_, fl_, sl_ in GATE:
            if rx_.search(x["name"]) and fl_ and (not sl_ or x["group"] in sl_):
                for fn_ in fl_:
                    if fn_ in facs and x not in own[fn_]:
                        own[fn_].append(x)
    s.report["gusoku_gate_placed"] = sum(1 for f_ in own.values() for x in f_ if gated(x))
    whmap = rules["wh_origin_factions"]
    poor_names = [n for n in facs if wealth(n)[0] == "poor"]
    unused_placed = 0
    for x in cat:
        if gated(x):
            continue
        if x["worn_by"]:
            for fn in x["worn_by"]:
                if fn in facs:
                    own[fn].append(x)
        org = x["origin"]
        targets = []
        if org == "imperial":
            targets = list(whmap["imperial"])   # a copy: += below spoiled the rule (2026-11-13: WH exotics on paladins and bandits)
        elif org == "chaos":
            targets = list(whmap["chaos"])
        elif org == "xenos":
            targets = list(whmap["xenos_necron"] if "Necron" in x.get("mod", "") or "40K Necrons" in x.get("mod", "") else whmap["xenos_orc"])
        if not x["worn_by"] and not x["sold_in"] and org not in ("imperial", "chaos", "xenos"):   # unused items - by style affinity (exotics - only for their own)
            for st in x["styles"]:
                for t in rules["style_affinity"].get(st, []):
                    targets += poor_names if t == "poor" else [t]
            if targets:
                unused_placed += 1
        for t in set(targets):
            if t in facs and x not in own[t]:
                own[t].append(x)
    selfmade = [x for x in cat if x["origin"] == "selfmade" and not gated(x)]
    generic = [x for x in cat if x["origin"] == "generic" and x["worn_by"] == {} and not gated(x)]
    s.report["unused_items_placed"] = unused_placed

    # T-009 step 6 (rules context.craft_only): pieces only a research or bench makes go to wearers of their culture, selected by the row itself
    CORULES = ((rules.get("context") or {}).get("craft_only")) or {}
    CO_CLOTH, CO_WEAP = collections.defaultdict(list), collections.defaultdict(list)   # faction -> [(items, chance, label)]
    if CORULES.get("enabled"):
        _co_seen = set()
        for row_ in CORULES.get("rows", []):
            if row_["faction"] not in facs:
                s.report["craft_only_faction_missing:" + row_["faction"]] += 1
                continue
            _nrx = re.compile(row_["name_rx"], re.I) if row_.get("name_rx") else None
            _xrx = re.compile(row_["name_ex"], re.I) if row_.get("name_ex") else None
            _mrx = re.compile(row_["mod_rx"], re.I) if row_.get("mod_rx") else None
            _w = row_.get("kind") == "weapon"
            _it = [x for x in cat if (x["type"] == "WEAPON") == _w and (_w or x["group"].startswith("armour:")) and x["sid"] not in LOCK and not gated(x)
                   and (_nrx is None or _nrx.search(x["name"])) and (_xrx is None or not _xrx.search(x["name"]))
                   and (_mrx is None or _mrx.search(x.get("mod") or "")) and (not row_.get("lore_group") or x.get("lore_group") == row_["lore_group"])
                   and (not row_.get("only_unworn") or not x["worn_by"]) and (not row_.get("arms") or x.get("arms") in row_["arms"])]
            if not _it:
                s.report["craft_only_row_empty:" + row_["faction"] + ":" + str(row_.get("name_rx") or row_.get("mod_rx"))[:20]] += 1
                continue
            _co_seen.update(x["sid"] for x in _it)
            (CO_WEAP if _w else CO_CLOTH)[row_["faction"]].append((_it, row_["chance"], "craft_" + row_["faction"]))
            s.report["craft_only_rows"] += 1
        s.report["craft_only_items"] = len(_co_seen)

    # COHERENCE (2026-11-14, playtest: Desert Divers without their own armour, ninjas/samurai in a foreign one): the faction profile = the origins and
    # styles of the items its authors dressed it in (the original clothing of its characters). The common pool and trade - only from these cultures;
    # generic/selfmade - only when the narrow style matches (the broad "plate" does not count).
    CO = rules.get("coherence", {})
    IDN = rules.get("identity", {})
    XCAT = {x["sid"]: x for x in json.load(open(rules["catalog"], encoding="utf-8"))["items"]}   # full catalog: native items without a mesh of their own are recognised too
    FPROF = {}

    def fprof(fname):
        if fname in FPROF:
            return FPROF[fname]
        pr = None
        if fname is not None and CO.get("enabled"):
            orig, sty = {"culture:" + fname}, set()
            for csid, cfn in char_fac.items():
                if cfn != fname or csid not in M:
                    continue
                for r in M[csid].refs.get("clothing", []):
                    x = XCAT.get(r.target)
                    if x and x["type"] == "ARMOUR":
                        if x["origin"].startswith("culture:"):
                            orig.add(x["origin"])
                        sty.update(x["styles"])
            pr = {"orig": orig, "styles": sty - set(CO.get("broad_styles", []))}
        FPROF[fname] = pr
        return pr

    def coh(lst, fname):
        pr = fprof(fname)
        if not pr:
            return lst
        return [y for y in lst if y["origin"] in pr["orig"]
                or (y["origin"] in ("generic", "selfmade") and set(y["styles"]) & pr["styles"])]

    # --- T-006 step 5: lore profiles per culture (rules/streams/wardrobe.json profiles) --------------------------
    import _shared as _sh_prof
    import gear_map as _gm_prof
    PROF_CFG = rules.get("profiles") or {}
    PROF_ON = bool(PROF_CFG.get("enabled"))
    PROF_BANDS = PROF_CFG.get("bands") or {"low": ["T0", "T1"], "mid": ["T2", "T3"], "high": ["T4", "T5"], "relic": ["RELIC"]}
    BAND_OF = {t_: b_ for b_, ts_ in PROF_BANDS.items() for t_ in ts_}
    FAC_PROF = {fn_: (cid_, p_) for cid_, p_ in (PROF_CFG.get("cultures") or {}).items() for fn_ in (p_.get("factions") or [])}
    ARMS_OF = {x["sid"]: x.get("arms") for x in XCAT.values() if x.get("arms")}
    for x in cat:
        if x.get("arms"):
            ARMS_OF[x["sid"]] = x["arms"]
    try:
        LOCK_GEAR = set(json.load(open(KMM_ROOT + r"\rules\gear_world_lock.json", encoding="utf-8"))["models"])
    except (OSError, ValueError, KeyError):
        LOCK_GEAR = set()
    import loot_groups as LG   # T-009 step 3: faction loot groups (rules/streams/loot.json)
    LG_RULES = LG.rules()
    LG_ON = bool(LG_RULES.get("enabled"))
    LG_ONE_WAY = LG_ON and bool(LG_RULES.get("trophy_one_way"))
    s.report["loot_group_errors"] = len(LG.check())
    LORE_OF = {x["sid"]: x.get("lore_group") for x in XCAT.values()}

    def lg_gear(x, fname, kind="trade"):
        """True when the catalog row may sit in the faction's loot group (no group: always)."""
        cid_ = LG.culture_of(fname) if LG_ON else None
        return cid_ is None or LG.gear_ok(x, cid_, kind)

    def lg_filter(lst, fname, kind="trade", key=lambda x: x):
        """The rows of lst that fit the faction's group; the whole list when none fit (a group never leaves a slot empty)."""
        ok_ = [y for y in lst if lg_gear(key(y), fname, kind)]
        if len(ok_) < len(lst):
            s.report["loot_group_dropped"] += len(lst) - len(ok_)
        return ok_ or lst

    CAT_BY_ORIG = collections.defaultdict(list)
    if PROF_ON:
        for x in cat:
            CAT_BY_ORIG[x["origin"]].append(x)

    def pools(fname):
        tr = rules["relations"]
        trade = [y for o, v in rel[fname].items() if v >= tr["trade_min"] for y in own.get(o, []) if not gated(y)] + generic
        trophy = [y for o, v in (rel_dir if LG_ONE_WAY else rel)[fname].items() if v <= tr["trophy_max"] for y in own.get(o, []) if not gated(y)]
        if fname in (tr.get("no_trophy") or ()):   # T-016: wardrobe.json relations.no_trophy (Bar Thugs wore the clothes of whoever they hate)
            trophy = []
        elif LG_ON and LG.culture_of(fname):   # the trophy of a faction with a loot group: origins the group makes or loots, plus plain generic/selfmade
            trophy = [y for y in trophy if LG.gear_ok(y, LG.culture_of(fname), "trophy")]
        if wealth(fname)[0] == "poor":
            trophy += t0_items
        P_ = {"own": own.get(fname, []), "trade": coh(trade, fname), "trophy": trophy, "selfmade": selfmade, "common": coh(COMMON, fname)}
        if IC:
            for k_ in ("trade", "trophy", "selfmade", "common"):
                P_[k_] = [y for y in P_[k_] if pal_ok(y, fname)]
            # own: bright - only an item of this faction culture (canon: white HN, Shrieking Bandits outfits), not just "someone wore it"
            P_["own"] = [y for y in P_["own"] if pal_ok(y, fname) or y["origin"] == "culture:" + fname]
        return P_

    # --- who wears: character -> faction, leader or not ---------------------------------------------------
    start_squads = {r.target for st in M.values() if st.type_name == "NEW_GAME_STARTOFF" for rs in st.refs.values() for r in rs}
    town_fac = {}   # a squad without its own faction -> the faction of the town where it lives/walks
    for t in ctx.all("TOWN"):
        if t.refs.get("faction") and t.refs["faction"][0].target in M:
            for c in ("residents", "bar squads", "roaming squads"):
                for r in t.refs.get(c, []):
                    town_fac.setdefault(r.target, M[t.refs["faction"][0].target].name)
    town_sq_set, bar_sq_set = set(), set()
    for t in ctx.all("TOWN"):
        if t.values.get("REMOVED") is True:
            continue
        for c in ("residents", "default resident", "bar squads", "roaming squads"):
            for r in t.refs.get(c, []):
                town_sq_set.add(r.target)
                if c == "bar squads":
                    bar_sq_set.add(r.target)
    for f_ in ctx.all("FACTION"):
        for c in ("residents", "default resident", "bar squads", "roaming squads"):
            for r in f_.refs.get(c, []):
                town_sq_set.add(r.target)
                if c == "bar squads":
                    bar_sq_set.add(r.target)
    TOWN_CH = {r.target for q_ in town_sq_set if q_ in M for c in ("leader", "squad", "squad2") for r in M[q_].refs.get(c, [])}
    CUR_TOWN = [False]   # the character being dressed stands in a town squad (P5 cap of by_group)
    GM_R = rules.get("gear_map") or {}
    gm_sold_rx = re.compile(GM_R.get("soldier_ai_rx", "$^"), re.I)
    gm_trav_rx = re.compile(GM_R.get("traveller_ai_rx", "$^"), re.I)
    char_fac, leaders, ranks = {}, set(), set()   # ranks: template of a rank-and-file: a fixed elite item would go to everyone
    fac_char_mult = collections.defaultdict(collections.Counter)   # fname -> {csid: squad memberships}
    fac_role_mult = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))   # fname -> role -> {csid: count}
    char_roles = collections.defaultdict(collections.Counter)   # csid -> {role: count}
    for sq in ctx.all("SQUAD_TEMPLATE") + ctx.all("UNIQUE_SQUAD_TEMPLATE"):
        if sq.sid in start_squads:
            continue
        if sq.refs.get("faction") and sq.refs["faction"][0].target in M:
            fn = M[sq.refs["faction"][0].target].name
        elif sq.sid in town_fac:
            fn = town_fac[sq.sid]
        else:
            continue
        if fn not in facs:
            continue
        in_t = sq.sid in town_sq_set
        sk = _gm_prof.squad_kind(M.get, sq, sq.sid in bar_sq_set, in_t, GM_R) if GM_R else None
        ais_ = [(M[r.target].name or "") for r in sq.refs.get("AI packages", []) if r.target in M]
        sq_guard = _sh_prof.is_guard(ctx, sq)
        sq_sold = any(gm_sold_rx.search(a) for a in ais_)
        sq_trav = bool(sq.values.get("is trader")) or any(gm_trav_rx.search(a) for a in ais_)
        sq_uniq = sq.type_name == "UNIQUE_SQUAD_TEMPLATE"
        for c in ("leader", "squad", "squad2") + tuple(rules.get("squad_ref_cats_extra", ())):   # WARD_SHARE B: "choosefrom list" (mercenaries/recruits)
            for r in sq.refs.get(c, []):
                char_fac.setdefault(r.target, fn)
                if c == "leader":
                    leaders.add(r.target)
                else:
                    ranks.add(r.target)
                if PROF_ON and r.target in M and M[r.target].type_name == "CHARACTER":
                    ch_ = M[r.target]
                    if sk and sk.startswith("staff:"):
                        rl_ = sk
                    elif sk == "bar":
                        rl_ = "bar"
                    elif sq_uniq or ch_.values.get("unique") is True:
                        rl_ = "unique"
                    elif sq_guard:
                        rl_ = "guard"
                    elif sq_sold:
                        rl_ = "soldier"
                    elif c == "leader":
                        rl_ = "leader"
                    elif sq_trav:
                        rl_ = "traveller"
                    else:
                        rl_ = "resident"
                    fac_char_mult[fn][r.target] += 1
                    fac_role_mult[fn][rl_][r.target] += 1
                    char_roles[r.target][rl_] += 1
    # B5 crossbow roles: a faction whose own squad templates already carry crossbows (data: share of members) gets crossbowmen among its
    # guard and soldier roles, in proportion to that share (never above the cap); nothing is invented for a faction the data shows no crossbow in
    XR = rules["weapons"]["crossbow"].get("roles") or {}
    xb_fac_share = {}
    if XR.get("enabled"):
        _n, _x = collections.Counter(), collections.Counter()
        for _c, _f in char_fac.items():
            if _c in M and M[_c].type_name == "CHARACTER":
                _n[_f] += 1
                _x[_f] += bool(M[_c].refs.get("crossbows"))
        for _f, _k in _n.items():
            if _k >= XR["min_members"] and _x[_f] / _k >= XR["min_ratio"]:
                xb_fac_share[_f] = min(XR["cap"], _x[_f] / _k * XR["mult"])
        s.report["crossbow_role_factions"] = len(xb_fac_share)
    leaders -= ranks   # 2026-11-15 playtest: all Fogmen in one Armoured Hood - a common template of leader and rank-and-file

    # firearm geography (B4 N9/I8): the gun frequency multiplier by the distance of the template home to the nearest workshop
    GEO_ = rules["context"]["firearms"].get("geo") or {}
    GG = None
    char_gmult, fac_gmult = {}, {}
    if GEO_.get("enabled"):
        from _shared import GunGeo
        GG = GunGeo(ctx, GEO_, [x["sid"] for x in cat if x["type"] == "CROSSBOW" and x.get("firearm")])
        _cpos, _ = GG.maps()
        char_gmult = {c_: sum(GG.mult(p_) for p_ in ps) / len(ps) for c_, ps in _cpos.items()}
        _fm = collections.defaultdict(list)
        for t_ in GG.towns:
            fr_ = t_.refs.get("faction")
            if fr_ and fr_[0].target in M and t_.sid in GG.pos:
                _fm[M[fr_[0].target].name].append(GG.mult(GG.pos[t_.sid]))
        fac_gmult = {k_: sum(v_) / len(v_) for k_, v_ in _fm.items()}
        s.report["geo_hubs"] = len(GG.hubs)
        s.report["geo_hub:" + "; ".join(sorted(h[0] for h in GG.hubs.values()))] = 1

    RACE_EXPLICIT = set()   # characters with an explicit race (ref "race"): strict check

    def race_set(ch, fname):
        if fname is None and not ch.refs.get("race"):
            return set()
        r = [x.target for x in ch.refs.get("race", [])]
        if r:
            RACE_EXPLICIT.add(ch.sid)
            return set(r)
        return {x.target for x in facs[fname].refs.get("races", [])}   # mix of races of the faction: the race is rolled at spawn

    restricted_given = collections.Counter()

    HUMAN_RACE_IDS = {r.sid for r in ctx.all("RACE") if (r.name or "") in ("Greenlander", "Scorchlander")}

    def race_ok(item_sid, races, explicit=True):
        """Explicit race - the item must suit it. A mix of faction races (the race is unknown before the spawn) - an item with an
        explicit race whitelist must fit at least half of the faction's races, and if humans are in the faction mix, at least one
        human race (keeps Hive-only gear off human-majority bandits, conscripts and drifters)."""
        if item_sid in LOCK:   # the item has no race restriction in the data - the game would put it on anyone; we give it only to an explicit race
            return explicit and bool(races) and races <= LOCK[item_sid]
        it = M.get(item_sid) or s.mb.items.get(item_sid)   # own new T0 items are not in the context yet
        if it is None:
            return True
        allow = {x.target for x in it.refs.get("races", [])}
        deny = {x.target for x in it.refs.get("races exclude", [])}
        if not allow and not deny:
            return True
        if explicit:
            return bool(races) and (not allow or races <= allow) and not (races & deny)
        if not races:
            return False
        fit = (races & allow if allow else set(races)) - deny
        if not fit:
            return False
        if allow:
            if (races & HUMAN_RACE_IDS) and not (fit & HUMAN_RACE_IDS):
                return False
            if len(fit) < max(1, (len(races) + 1) // 2):
                return False
        return True

    FAMLIM = {"fam:gorillo_pelt": rules.get("family_cap", 30)}   # family "Gorillo Pelt" (6 colourings of one cape) counts as one item

    # rare families (rules rare_items): a common ceiling of placements for the whole family - playtest 2026-11-13: Hazards Shell too often
    RARE = [(re.compile(r_["name_rx"], re.I), "rare:" + r_["id"], int(r_["cap"])) for r_ in rules.get("rare_items", [])]
    for _rx, _k, _cap in RARE:
        FAMLIM[_k] = _cap

    def UK(x):
        for _rx, _k, _cap in RARE:
            if _rx.search(x["name"]):
                return _k
        return "fam:gorillo_pelt" if "gorillo pelt" in x["name"].lower() else BK.get(x["sid"], x["sid"])

    LIM = lambda x: FAMLIM.get(UK(x), HARD)  # noqa: E731
    use = collections.Counter(vend_n)   # SLOTS: placements of clones in shops are already counted. Soft ceiling of repeats: the choice weight falls with the number of uses; hard - above it the item is not issued
    use_w, use_x, use_b, use_l = (collections.Counter() for _ in range(4))   # weapons / crossbows / backpacks / loot - separate counters
    CAP = rules.get("repeat_soft_cap", 20)
    HARD = rules.get("repeat_hard_cap", 25)

    def pick(rng, cand, hard=None, counter=None, cap=None, boost_cloak=False):
        counter = use if counter is None else counter
        cap = CAP if cap is None else cap
        if hard:
            cand = [c for c in cand if counter[UK(c)] < FAMLIM.get(UK(c), hard)]
        if not cand:
            return None
        if BK:   # group = one item: weight 1 per group (not per record), colour/canon - inside
            bk = {}
            for c in cand:
                bk.setdefault(UK(c), {}).setdefault(c["sid"], c)
            if any(len(v) > 1 for v in bk.values()):
                keys = list(bk)
                w = [(1.0 / (1.0 + (counter[k] / cap) ** 2)) * (rules["cloak_boost"] if boost_cloak and any(CLOAK.search(c["name"]) for c in bk[k].values()) else 1.0) for k in keys]
                k = rng.choices(keys, weights=w)[0]
                mem = list(bk[k].values())
                x = mem[0] if len(mem) == 1 else member_pick(rng, mem)
                counter[k] += 1
                return x
        w = [(1.0 / (1.0 + (counter[UK(c)] / cap) ** 2)) * (rules["cloak_boost"] if boost_cloak and CLOAK.search(c["name"]) else 1.0) for c in cand]
        x = rng.choices(cand, weights=w)[0]
        counter[UK(x)] += 1
        return x

    # ADR 0007 P5 at the cause, one tier scale (arms, concept rule 6): for a character of a town squad (residents, bars, staff,
    # town roamers) the stat window ("tier") never hands out a piece whose arms tier is T5 or RELIC (309 catalog pieces read
    # T0-T3 by stats; the save of 06.12 showed Onyx Fortress Waistguard, Talon and Tsume Armor MkIV on barmen, shopkeepers and
    # gate guards). Remote and relic factions keep their picks (their profiles want relics).
    by_group = lambda lst, g, tiers: [x for x in lst if x["group"] == g and x["tier"] in tiers  # noqa: E731
                                      and not (CUR_TOWN[0] and (x.get("arms") or ARMS_OF.get(x["sid"])) in ("T5", "RELIC"))]

    def is_exotic(x):
        """The divine (docs/concept.md): WH origin or a relic = T3 without a vanilla culture (not the elite armour of the Holy Nation etc.)."""
        return x["origin"] in ("imperial", "chaos", "xenos") or (x["tier"] == "T3" and not x["origin"].startswith("culture:"))
    COMMON = [x for x in cat if x["type"] == "ARMOUR" and x["sid"] not in LOCK and not is_exotic(x) and not gated(x) and x["group"] in slots]   # common pool without a faction binding
    BP_OK = [x for x in cat if x["group"] == "armour:backpack" and not is_exotic(x) and not gated(x) and x["sid"] not in LOCK]
    qlev = rules["quality_levels"]
    relic_pool = [x for x in cat if x["tier"] == rules["bandit_relic"]["tier"] and x["group"] == rules["bandit_relic"]["slot"] and not gated(x) and x["sid"] not in LOCK]
    tiers_data = {}
    WH_NAMES = {n for v in whmap.values() for n in v}
    n_chars = 0
    pending, pending_v = [], []   # first the plan, then the origin budget, then the write
    # characters outside squads with a faction (residents, loners, mod templates): their own faction from the "faction" reference, otherwise a factionless "common" wardrobe (None)
    SKIP_NAME = re.compile(r"test|initialisation|generation_template|nobody|player|dummy|placeholder", re.I)
    SKIP_RACE = re.compile(r"skeleton|robot|machine|spider|animal|beast|crab|bull|dog|garru|raptor|leviathan|goat|bat\b", re.I)
    start_chars = {r.target for sq in M.values() if sq.sid in start_squads for c in ("leader", "squad", "squad2") for r in sq.refs.get(c, [])}
    fb = {}
    for ch in M.values():
        if ch.type_name != "CHARACTER" or ch.sid in char_fac or ch.sid in start_chars or not ch.refs.get("clothing") or SKIP_NAME.search(ch.name or ""):
            continue
        rn = " ".join(M[r.target].name for r in ch.refs.get("race", []) if r.target in M)
        if SKIP_RACE.search(rn):
            continue
        fr = ch.refs.get("faction", [])
        fn = M[fr[0].target].name if fr and fr[0].target in M and M[fr[0].target].name in facs else None
        fb[ch.sid] = fn
    s.report["fallback_candidates"] = len(fb)
    order = sorted(char_fac.items()) + sorted(fb.items())
    random.Random(rules["seed"]).shuffle(order)   # random walk: the hard repeat ceiling does not hit the late ones in the alphabet
    OPS = rules["options_per_slot"]
    FILL = rules["fill_empty"]
    BPR = rules["backpack"]
    LT = rules["loot"]
    # E3 PERSONAL ITEMS: the faction archetype (the same as in the relation matrix behavior.json) -> a household set; replaces part of the common loot, not on top
    PB = LT.get("belongings") or {}
    WRB = json.load(open((KMM_ROOT + r"\rules\streams\behavior.json"), encoding="utf-8"))["world_relations"] if PB.get("enabled") else None
    FAC_N = {f.name: f for f in ctx.all("FACTION")} if PB.get("enabled") else {}
    ARCH = {}

    def belong_set(fname):
        if fname in ARCH:
            return ARCH[fname]
        key = None
        for k_, rx_ in PB.get("by_name_rx", []):
            if fname and re.search(rx_, fname, re.I):
                key = k_
                break
        if key is None and fname in FAC_N:
            n_, f_ = fname, FAC_N[fname]
            import behavior as _bh   # rules/culture.json archetype - above override_by_name (the same order as in behavior.archetype_of)
            a_ = (_bh.culture().get("factions", {}).get(n_) or {}).get("archetype") or WRB["override_by_name"].get(n_)
            if a_ is None:
                a_ = next((a for a, names in WRB["archetype_by_name"].items() if n_ in names), None)
            if a_ is None:
                a_ = next((a for a, rx in WRB["archetype_regex"] if re.search(rx, n_)), None)
            if a_ is None and not f_.values.get("not real"):
                a_ = WRB["type_fallback"].get(str(f_.values.get("fundamental type", 4)), "settler")
            key = PB["by_arch"].get(a_ or "")
        items = []
        for it in PB["sets"].get(key, []) if key else []:
            sid = it["sid"]
            if sid in M and M[sid].type_name == "ITEM" and float(M[sid].values.get("value", 0) or 0) <= PB["value_cap"]:
                items.append(it)
        ARCH[fname] = (key, items)
        return ARCH[fname]
    WR = rules["weapons"]
    CX = rules["context"]
    stat = collections.Counter()
    # WARD_SHARE B: "unique" is taken from the vanilla chain (gamedata/Newwworld/Dialogue/rebirth), not from the final context: mods such as
    # No_generic_recruits_now_unique / Kaizo set unique on all mercenaries and barmen - these are not story characters with a fixed look.
    van_unique = {}
    if rules.get("unique_from_vanilla"):
        for _n, _m, _ in ctx.van:
            for it_ in _m.items:
                if it_.type_name == "CHARACTER" and "unique" in it_.values:
                    van_unique[it_.sid] = bool(it_.values["unique"])
    SVF = set((CX["lore_hard"].get("savage") or {}).get("factions", []))
    PA_FAC_N, PA_FAC_ALL = collections.Counter(), collections.Counter()
    # SET_PACKAGES (2026-11-14, docs/history.md): Kenshi chooses an item in every slot separately - sets fall apart.
    # Some characters get a "package": one set (a name prefix + a mod), its item in a slot weighs mult × the other additions,
    # native items in these slots are not raised. Randomness stays: the other variants of the slot and the originals are in place.
    SP = rules.get("set_packages") or {}
    SETS = []
    if SP.get("enabled"):
        gen_tok = set(SP.get("generic_tokens", []))
        by_ = collections.defaultdict(list)
        for x in cat:
            if x["type"] != "ARMOUR":
                continue
            nm = x["name"]
            pre = nm.split(" - ")[0].strip() if " - " in nm else nm.split()[0]
            if pre.lower() in gen_tok or len(pre) < 3:
                continue
            by_[(pre, x["sid"].split("-", 1)[-1])].append(x)
        main_ = set(SP["main_slots"])
        for (pre, mod_), L_ in by_.items():
            sl_ = {x["group"] for x in L_}
            if len(sl_ & main_) >= SP.get("min_main_slots", 3):
                SETS.append({"key": pre + "|" + mod_, "items": L_, "slots": sl_})
        s.report["set_packages_sets"] = len(SETS)
    UNTOUCHED = set(rules.get("untouched_factions", []))   # 2026-11-15 playtest: Soulbodies with backpacks and junk - factions with their own lore are not dressed
    for sid, fname in order:
        ch = M.get(sid)
        if fname in UNTOUCHED:
            s.report["untouched_faction_chars"] += 1
            continue
        if fname in SVF:
            s.report["savage_seen"] += 1
        if (ch is None or ch.type_name != "CHARACTER" or not ctx.in_game(sid)
                or (ch.values.get("unique") and (not rules.get("unique_from_vanilla") or van_unique.get(sid, True))) or ch.values.get("slave", 0)
                or ch.values.get("NPC class") == 6 or n_chars >= rules["max_characters"]):
            continue
        CUR_FAC[0] = fname
        CUR_TOWN[0] = sid in TOWN_CH
        cls, base_t, lead_t = wealth(fname)
        W = rules["wealth"][cls]
        is_leader = sid in leaders
        is_wh = fname in WH_NAMES
        bi, li = TIERS.index(base_t), TIERS.index(lead_t)
        tiers = TIERS[max(0, bi - 1):bi + 1] if not is_leader else TIERS[bi:li + 1]
        tiers = [t for t in tiers if t != "T3" or is_leader]
        rng = random.Random(rules["seed"] + zlib.crc32(sid.encode()))
        P = pools(fname)
        if fname in ("United Cities", "Traders Guild") and re.search(r"peasant|servant|slave|rogue|bandit|outlaw|worker|farmer|vagrant|beggar|drifter|thief|raider|looter", ch.name or "", re.I):
            P = {k_: ([x for x in v_ if not re.search(r"^noble'?s robe", x["name"], re.I)] if k_ == "own" else v_) for k_, v_ in P.items()}
        races = race_set(ch, fname)
        explicit = sid in RACE_EXPLICIT
        rok = lambda item_sid: race_ok(item_sid, races, explicit)  # noqa: E731
        SV = CX["lore_hard"].get("savage") or {}
        savage = fname in SV.get("factions", []) or bool(
            SV.get("char_name_rx") and re.search(SV["char_name_rx"], ch.name or "", re.I)
            and not re.search(SV.get("char_name_exclude_rx", "^$"), ch.name or "", re.I))
        PG = CX["lore_hard"].get("pagan") or {}
        pagan_allowed = (fname in PG.get("factions", []) or (PG.get("poor_ok") and cls == "poor"))
        def pg_ok(x):
            return pagan_allowed or not PG or not re.search(PG["name_rx"], x["name"], re.I)
        cname0 = ch.name or ""
        uni_by_name = False
        is_uniform = False
        if not savage:   # uniform of the regular army (rules lore_hard.uniforms): the same culture lock, its own style
            for U in CX["lore_hard"].get("uniforms", []):
                by_name = bool(U.get("char_name_rx") and re.search(U["char_name_rx"], cname0, re.I)
                               and not re.search(U.get("char_name_exclude_rx", "^$"), cname0, re.I)
                               and (not U.get("char_factions") or fname in U["char_factions"]))
                if fname in U.get("factions", []) or by_name:
                    SV, savage = U, True
                    is_uniform = True
                    uni_by_name = fname not in U.get("factions", [])   # uniform by name in a foreign faction: its worn_by does not count
                    s.report["uniform_chars:" + str(U.get("id") or fname)] += 1
                    break
        if savage:
            s.report["savage_chars"] += 1
            s.report["savage_fac:" + str(fname)] += 1
        # BALANCE: the window of gear tiers around the stat tier of the character (rules stat_tiers); savages/uniform - unchanged
        STR = rules.get("stat_tiers") or {}
        st_i = None
        cap_i = bi
        if STR.get("enabled") and not savage:
            cs_ = int(ch.values.get("combat stats", 0) or 0)
            st_i = sum(cs_ >= b_ for b_ in STR["bounds"])
            hi0 = li if is_leader else bi
            hi = max(min(hi0, st_i + 1), min(st_i, hi0 + 1))
            lo = max(0, hi - 1) if not is_leader else max(0, min(bi, hi))
            new_t = [t_ for t_ in TIERS[lo:hi + 1] if t_ != "T3" or is_leader] or [TIERS[min(hi, 2)]]
            if new_t != tiers:
                stat["stat_tier_shift_up" if TIERS.index(new_t[-1]) > TIERS.index(tiers[-1]) else "stat_tier_shift_down" if TIERS.index(new_t[-1]) < TIERS.index(tiers[-1]) else "stat_tier_shift_same_top"] += 1
            tiers = new_t
            cap_i = min(bi, hi)
            stat["stat_tier_chars:T%d" % st_i] += 1
        def sav_ban(nm):   # helmet/metal of savages (playtest 2026-11-15): neither as a trophy nor as "own" by worn_by
            return bool(SV.get("ban_rx")) and bool(re.search(SV["ban_rx"], nm or "", re.I)) and not re.search(SV.get("ban_keep_rx", "^$"), nm or "", re.I)
        def sav_ok(x):
            if re.search(SV.get("exclude_rx", "^$"), x["name"], re.I) or sav_ban(x["name"]):
                return False
            return bool(re.search(SV["name_rx"], x["name"], re.I)) or (fname in x.get("worn_by", {}) and not uni_by_name)
        have = GSet(r.target for r in ch.refs.get("clothing", []))
        # Full power armour set (playtest 2026-11-13: the Astartes "Man-eating shark" were left in partial sets):
        # a character who wears power armour on the body in the source data - the wardrobe does not touch the set slots.
        PAX = CX["lore_hard"]["power_armor"]
        pa_char = any(G.get(r.target) == "armour:body" and r.target in M and re.search(PAX["name_rx"], M[r.target].name or "", re.I)
                      for r in ch.refs.get("clothing", []))
        SET_SLOTS = set(PAX.get("set_slots", ["armour:hat", "armour:body", "armour:legs", "armour:boots"]))
        if pa_char:
            s.report["pa_full_set_kept"] += 1
            PA_FAC_N[fname] += 1
        PA_FAC_ALL[fname] += 1
        groups_here = {G.get(r.target) for r in ch.refs.get("clothing", [])}
        add, dele = [], []
        spk = {}   # slot -> set item
        if SETS and not pa_char and not savage and not is_wh and rng.random() < (SP["p_leader"] if is_leader else SP["p_by_class"].get(cls, 0)):
            okp = {y["sid"] for k_ in ("own", "trade", "common") for y in P[k_]}
            wide_ = set(TIERS[max(0, TIERS.index(tiers[0]) - 1):min(len(TIERS), TIERS.index(tiers[-1]) + 2)]) if tiers else set(TIERS)
            cands_ = []
            for st_ in SETS:
                its_ = [x for x in st_["items"] if x["sid"] in okp and x["tier"] in wide_ and rok(x["sid"]) and pg_ok(x) and not is_exotic(x)
                        and use[UK(x)] < LIM(x) and (not is_uniform or sav_ok(x))
                        and (x["origin"] == "culture:" + (fname or "") or coh([x], fname))   # a set of its own culture, not what came by trade
                        and (not re.search(SP["profession_rx"], x["name"], re.I) or re.search(SP["profession_rx"], ch.name or "", re.I))]
                sc_ = SP.get("set_culture", {}).get(st_["key"].split("|")[0])
                if sc_ and fname not in sc_:
                    continue   # a set of a foreign people (Hive "Stickperson" etc.)
                if any(x["origin"].startswith("culture:") and x["origin"] != "culture:" + (fname or "") for x in its_)                         and not any(x["origin"] == "culture:" + (fname or "") for x in its_):
                    continue   # a cultural set - only for its own faction
                gs_ = {x["group"] for x in its_} & set(slots)
                if len(gs_ & set(SP["main_slots"])) >= SP.get("min_main_slots", 3):
                    own_ = sum(1 for x in its_ if x["origin"] == "culture:" + (fname or ""))
                    cands_.append((st_, its_, 1 + 3 * own_))
            if cands_:
                st_, its_, _ = rng.choices(cands_, weights=[c[2] for c in cands_])[0]
                for g_ in sorted({x["group"] for x in its_}):   # sorted: set order follows the string hash seed of the run
                    spk[g_] = rng.choice(sorted([x for x in its_ if x["group"] == g_], key=lambda x: x["sid"]))
                s.report["set_packages_chars"] += 1
                s.report["set_pkg:" + str(fname) + " <- " + st_["key"]] += 1
                s.report["set_packages_slots"] += len(spk)
        for g in slots:
            if pa_char:   # a power armour bearer: the mod author equipment entirely (the belt too: shackles/hats do not suit them)
                continue
            if g not in groups_here:
                if is_wh or rng.random() >= FILL.get(g, 0) * (SV.get("fill_mult", 1) if savage else 1):   # an empty-in-vanilla slot is filled for a share of characters; WH has its own set; savages less often (SAVAGE_BARE)
                    continue
                stat["slot_filled"] += 1
            fixed = is_leader and not savage and g in W["elite_fixed"] and fname not in WH_NAMES and g in groups_here   # WH elite already has an identifying item of its own (mods)
            if fixed:
                cand = [x for x in by_group(P["own"], g, TIERS) if rok(x["sid"]) and not is_exotic(x) and use[UK(x)] < LIM(x)]
                if cand:
                    best = max(cand, key=lambda x: (sum(x["worn_by"].values()), x["stat_score"] if "stat_score" in x else 0))
                    dele += [r.target for r in ch.refs.get("clothing", []) if G.get(r.target) == g
                             and r.target != best["sid"]]
                    add.append(Ref(best["sid"], 1, 100, 0))
                    use[UK(best)] += 1
                    s.report["elite_fixed"] += 1
                    continue
            for _ in range(OPS.get(g, OPS["default"])):
                src = rng.choices(list(W["mix"]), weights=list(W["mix"].values()))[0]
                cand = [x for x in by_group(P[src], g, tiers) if x["sid"] not in have and rok(x["sid"]) and use[UK(x)] < LIM(x) and (is_wh or not is_exotic(x)) and pg_ok(x)]
                if len(cand) < rules.get("min_pool", 15):   # a small pool (T0 tank tops etc.): the tier is wider by a neighbour
                    wide = TIERS[max(0, TIERS.index(tiers[0]) - 1):min(len(TIERS), TIERS.index(tiers[-1]) + 2)] if tiers else TIERS
                    wide = [t for t in wide if t != "T3" or is_leader]
                    cand = [x for x in by_group(P[src], g, wide) if x["sid"] not in have and rok(x["sid"]) and use[UK(x)] < LIM(x) and (is_wh or not is_exotic(x)) and pg_ok(x)] or cand
                if not cand:
                    cand = [x for x in by_group(P["own"] + P["trade"] + P["common"], g, tiers) if x["sid"] not in have and rok(x["sid"]) and use[UK(x)] < LIM(x) and (is_wh or not is_exotic(x)) and pg_ok(x)]
                trophy = False
                if savage:
                    if rng.random() < SV.get("trophy", 0):
                        trophy = True   # looting: a helmet/metal can be a trophy too, but rarely (trophy_share)
                    else:
                        cand = [x for x in cand if sav_ok(x)] or [x for x in by_group(P["own"] + P["trade"] + P["common"], g, TIERS[:bi + 2])
                                                               if x["sid"] not in have and rok(x["sid"]) and use[UK(x)] < LIM(x) and sav_ok(x) and (is_wh or not is_exotic(x))]
                if not cand:
                    continue
                x = pick(rng, cand, hard=HARD, boost_cloak=g in ("armour:shirt", "armour:body"))
                if x is None:
                    continue
                have.add(x["sid"])
                it_ = M.get(x["sid"])
                if it_ is not None and (it_.refs.get("races") or it_.refs.get("races exclude")):
                    restricted_given["explicit" if explicit else "faction_mix"] += 1
                w_sv = SV.get("weight", W["weight"]) if savage else W["weight"]   # SAVAGE_BARE: savages have the weight of vanilla bones/hides, not 15000 of the poor class
                add.append(Ref(x["sid"], 1, max(1, int(w_sv * SV.get("trophy_share", 0.1))) if trophy else w_sv, 0))
                s.report[f"pick:{src}"] += 1
                if savage:
                    s.report["ctx:savage_trophy" if trophy else "ctx:savage_own"] += 1
        for g_, x in spk.items():   # SET_PACKAGES: the set item dominates in its slot
            if x["sid"] in have:
                continue
            ow_ = sum(r.v1 for r in add if (G.get(r.target) == g_)) or W["weight"]
            have.add(x["sid"]); add.append(Ref(x["sid"], 1, max(1, int(ow_ * SP["mult"])), 0))
        # --- context v3 (rules context): lore, climate, craft, accessories ----------------------------
        cname = ch.name or ""
        crng = random.Random(rules["seed"] + zlib.crc32(sid.encode()) + 4242)   # craft-only rows draw apart: the main sequence of the character stays as before

        def cx_add(g, rx, p, label, n=1, extra=None):
            if pa_char:
                return
            if rng.random() >= p and not extra:
                return
            if extra and crng.random() >= p:
                return
            c_ = [x for x in P["own"] + P["trade"] + P["common"] + (extra or []) if x["group"] == g and x["sid"] not in have and rok(x["sid"]) and (not is_exotic(x) or extra)
                  and use[UK(x)] < LIM(x) and (rx is None or re.search(rx, x["name"], re.I)) and x["tier"] in TIERS[:cap_i + 2]
                  and (not savage or sav_ok(x)) and pg_ok(x)]
            for _ in range(n):
                x = pick(crng if extra else rng, list({c["sid"]: c for c in c_ if c["sid"] not in have}.values()), hard=HARD)
                if x:
                    have.add(x["sid"]); add.append(Ref(x["sid"], 1, W["weight"], 0)); s.report["ctx:" + label] += 1
        PA = CX["lore_hard"]["power_armor"]
        if fname in PA["factions"] and ch.refs.get("clothing") and not ch.values.get("unique") and not pa_char:
            if rng.random() < PA["share"]:
                org = PA["factions"][fname]
                pa = [x for x in cat if x["group"] == PA["slot"] and x["origin"] == org and re.search(PA["name_rx"], x["name"], re.I) and x["sid"] not in LOCK
                      and rok(x["sid"]) and use[UK(x)] < LIM(x)]
                pa_set_rx = PA.get("set_item_rx", PA["name_rx"])
                got_pa = []
                for _ in range(PA["options"]):
                    x = pick(rng, [y for y in pa if y["sid"] not in {z["sid"] for z in got_pa}], hard=HARD)
                    if x:
                        got_pa.append(x)
                if got_pa:
                    dele += [r.target for r in ch.refs["clothing"] if G.get(r.target) == PA["slot"] and r.target not in {z["sid"] for z in got_pa}]
                    add = [r for r in add if G.get(r.target) != PA["slot"]]
                    for x in got_pa:
                        have.add(x["sid"]); add.append(Ref(x["sid"], 1, 100, 0))
                    s.report["ctx:power_armor_chars"] += 1
                    # the other slots of the set - of the same order (name prefix), otherwise any power item of its origin
                    pref = got_pa[0]["name"].split(" - ")[0].strip().lower()
                    for g2 in sorted(SET_SLOTS - {PA["slot"]}):
                        pool2 = [y for y in cat if y["group"] == g2 and y["origin"] == org and re.search(pa_set_rx, y["name"], re.I)
                                 and y["sid"] not in LOCK and rok(y["sid"])]
                        same = [y for y in pool2 if y["name"].split(" - ")[0].strip().lower() == pref]
                        y = pick(rng, same or pool2, hard=HARD)
                        if y is None:
                            continue
                        dele += [r.target for r in ch.refs["clothing"] if G.get(r.target) == g2 and r.target != y["sid"]]
                        add = [r for r in add if G.get(r.target) != g2]
                        have.add(y["sid"]); add.append(Ref(y["sid"], 1, 100, 0))
                        s.report["ctx:power_armor_set_piece"] += 1
        WE = CX["lore_hard"]["wear"]
        if t0_items and not pa_char and ch.refs.get("clothing") and rng.random() < WE["factions"].get(fname, WE["poor_default"] if cls == "poor" else 0):
            x = pick(rng, [y for y in t0_items if y["group"] == WE["slot"] and y["sid"] not in have and rok(y["sid"])] or [], hard=HARD)
            if x:
                have.add(x["sid"]); add.append(Ref(x["sid"], 1, W["weight"], 0)); s.report["ctx:rusty_t0"] += 1
        for items_, p_, lab_ in CO_CLOTH.get(fname, ()):   # T-009 step 6: craft-only pieces of the faction's culture
            for g_ in sorted({x["group"] for x in items_}):
                cx_add(g_, None, p_, lab_, extra=[x for x in items_ if x["group"] == g_])
        if not is_wh:
            for cn, cl in CX["climate"].items():
                k = cl["factions"].get(fname, 0.0) or (0.8 if re.search(cl["name_rx"], cname, re.I) else 0.0)
                for g in cl["slots"]:
                    if k:
                        cx_add(g, cl["item_rx"], cl["chance"] * k, "climate_" + cn)
            for b in CX["bias"]:
                if re.search(b["name_rx"], cname, re.I):
                    for g in b["slots"]:
                        cx_add(g, b["item_rx"], b["chance"], "bias_" + b["id"])
            for row_ in CX.get("sight", {}).get("rows", []) if CX.get("sight", {}).get("enabled") else []:   # T7: signature piece of the faction's own culture
                if row_["faction"] == fname:
                    cx_add(row_["group"], row_["item_rx"], row_["chance"], "sight_" + fname)
            AC = CX["accessories"]
            ncls_ = ch.values.get("NPC class")
            armed = ncls_ in WR["classes"] and bool(ch.refs.get("weapons"))
            if not is_leader and CLONES:
                ownset = {y["sid"] for y in P["own"] + P["trade"]}
                deny_f = SX["deny_by_faction"].get(fname)
                for g, ar in AC.items():
                    if not g.startswith("armour:"):
                        continue
                    pa_ = ar["base"]
                    if armed:
                        pa_ = max(pa_, ar.get("armed", 0))
                    if ar.get("role_rx") and re.search(ar["role_rx"], cname, re.I):
                        pa_ = max(pa_, ar["role"])
                    for cn, v in ar.get("climate", {}).items():
                        k = CX["climate"][cn]["factions"].get(fname, 0.0) or (0.8 if re.search(CX["climate"][cn]["name_rx"], cname, re.I) else 0.0)
                        pa_ = max(pa_, v * k)
                    if ar.get("name_rx") and re.search(ar["name_rx"], cname, re.I):
                        pa_ = max(pa_, ar["name_p"])
                    if rng.random() >= min(AC["cap"], pa_):
                        continue
                    c_ = [x for x in CLONES if x["group"] == g and x["sid"] not in have and rok(x["sid"]) and use[UK(x)] < LIM(x)
                          and not (deny_f and re.search(deny_f, x["name"], re.I))
                          and (not x.get("wearers_only") or fname in x.get("worn_by", {}))   # a HANDS copy goes only to the faction that wears its body original
                          and (cls == "poor" or x["sid"] in ownset or not re.search(SX["savage_rx"], x["name"], re.I))]
                    sub = [x for x in c_ if x["sid"] in ownset]
                    if sub and rng.random() < SX["own_first"]:
                        c_ = sub
                    if not c_:
                        continue
                    w_ = [(1.0 / (1.0 + (use[UK(x)] / CAP) ** 2)) * min([SX["weight_rx"][k] for k in SX["weight_rx"] if re.search(k, x["name"], re.I)] or [1.0]) for x in c_]
                    x = rng.choices(c_, weights=w_)[0]
                    use[UK(x)] += 1
                    have.add(x["sid"]); add.append(Ref(x["sid"], 1, W["weight"], 0))
                    s.report["ctx:acc_" + g.split(":")[1]] += 1
                    s.report["slotx_recv:" + x["name"]] += 1
                    if sid in RACE_EXPLICIT:
                        for rr in races:
                            s.report["slotx_race:" + (M[rr].name if rr in M else rr)] += 1
                    else:
                        s.report["slotx_faction_mix:" + str(fname)] += 1
        if cls == "poor" and not savage and not pa_char and relic_pool and rules["bandit_relic"]["slot"] in groups_here:
            x = pick(rng, [y for y in relic_pool if rok(y["sid"])] or relic_pool)
            if x["sid"] not in have:
                add.append(Ref(x["sid"], 1, rules["bandit_relic"]["weight"], 0))
                s.report["bandit_relic_options"] += 1
        # SAVAGE_BARE (playtest 2026-11-13: "fogmen are a feral hive, the pool is good, but the clothes are on them too often"):
        # in slots empty in vanilla we add the native Kenshi "no item" variant (val1 < 0) with a weight that gives a share of naked bare_share.
        if savage and SV.get("bare_share") and not pa_char:
            wsum = collections.Counter()
            for r_ in add:
                gg = G.get(r_.target)
                if gg and gg not in groups_here and r_.v0 > 0:
                    wsum[gg] += r_.v1
            for gg, ws in wsum.items():
                bs = SV["bare_share"]
                wn = max(1, int(round(ws * bs / max(0.01, 1 - bs))))
                cnone = [x for x in by_group(P["own"] + P["trade"] + P["common"], gg, TIERS) if x["sid"] not in have and rok(x["sid"])]
                if cnone:
                    x = cnone[0]
                    have.add(x["sid"]); add.append(Ref(x["sid"], -1, wn, 0))
                    s.report["savage_bare_slots"] += 1
        if savage and not pa_char:   # helmet/metal in the source data of savages (foreign mods) -> trophy weight; v0 < 0 = the native "no item", untouched
            got_ = {r_.target for r_ in add}
            for r_ in ch.refs.get("clothing", []):
                if r_.v0 > 0 and r_.target in M and sav_ban(M[r_.target].name) and r_.target not in dele and r_.target not in got_:
                    add.append(Ref(r_.target, r_.v0, max(1, min(r_.v1, int(SV.get("weight", 40) * SV.get("trophy_share", 0.1)))), r_.v2))
                    s.report["savage_banned_to_trophy"] += 1
        refs, dels, vals = {}, {}, {}
        if add:
            refs["clothing"] = add
        if dele:
            dels["clothing"] = dele
        ncls = ch.values.get("NPC class")
        # weapons: several melee variants, some from neighbouring classes (the world freely mixes equipment)
        if ncls in WR["classes"] and ch.refs.get("weapons"):
            wcats = {G.get(r.target) for r in ch.refs["weapons"]} - {None}
            have_w = {r.target for r in ch.refs["weapons"]}
            n_opt = WR["add_options"] + (1 if rng.random() < WR["third_option_chance"] else 0)
            got = []
            for _ in range(n_opt):
                cats = set(wcats) if (wcats and rng.random() >= WR["cross_class_chance"]) else set(WR["melee_cats"])
                cand = [x for x in P["trade"] + P["trophy"] + P["own"] + P["common"] + selfmade if x["type"] == "WEAPON" and x["group"] in cats
                        and x["group"] != "weapon:turret" and x["tier"] in tiers and x["sid"] not in have_w and rok(x["sid"])]
                x = pick(rng, list({c["sid"]: c for c in cand}.values()), hard=WR["hard_cap"], counter=use_w, cap=15)
                if x is None:
                    continue
                have_w.add(x["sid"])
                got.append(Ref(x["sid"], 1, 0, WR["chance"]))
                s.report["weapon_options"] += 1
            for items_, p_, lab_ in CO_WEAP.get(fname, ()):   # T-009 step 6: a craft-only weapon of the faction's culture, inside the tier cap
                if crng.random() < p_:
                    wc_ = [x for x in items_ if x["sid"] not in have_w and x["tier"] in tiers and rok(x["sid"])]
                    if wc_:
                        x = crng.choice(wc_)
                        have_w.add(x["sid"])
                        got.append(Ref(x["sid"], 1, 0, WR["chance"]))
                        s.report["craft_weapon_" + fname] += 1
            if got:
                refs["weapons"] = got
                stat["weapon_chars"] += 1
        # crossbows/musket-like - only those allowed by the playtest rule (rules ranged); crossbow owners get variants, some fighters get new ones
        if not is_wh:
            XB = WR["crossbow"]
            has_xb = bool(ch.refs.get("crossbows"))
            xr_share = xb_fac_share.get(fname, 0) if (not has_xb and set(char_roles.get(sid, ())) & set(XR.get("roles", ()))) else 0
            if has_xb or (ncls in WR["classes"] and ch.refs.get("weapons") and (rng.random() < XB["new_share"] or (xr_share and rng.random() < xr_share))):
                if not has_xb and xr_share:
                    stat["crossbow_role_candidates"] += 1
                have_x = {r.target for r in ch.refs.get("crossbows", [])}
                gotx = []
                for _ in range(XB["owner_add_options"] if has_xb else 1):
                    cand = [x for x in cat if x["type"] == "CROSSBOW" and x.get("ranged") == "allow" and not x.get("firearm") and not is_exotic(x) and x["sid"] not in have_x
                            and x["sid"] not in LOCK and rok(x["sid"])]
                    cand = lg_filter(cand, fname)
                    x = pick(rng, cand, hard=XB["hard_cap"], counter=use_x, cap=30)
                    if x is None:
                        continue
                    have_x.add(x["sid"])
                    gotx.append(Ref(x["sid"], 1, XB["chance"], 0))
                if gotx:
                    refs["crossbows"] = gotx
                    stat["crossbow_chars"] += 1
        # firearms (powder): rarity by faction technology, one gun; not WH, not HN
        FX = CX["firearms"]
        if not is_wh and fname not in CX["lore_hard"]["no_firearms"]:
            tech = FX["tech"].get(fname, FX["tech_default"])
            pf = tech * FX["base"] * (FX["leader_mult"] if is_leader else 1) * (FX["vet_mult"] if re.search(FX["vet_rx"], cname, re.I) else 1)                 * (FX["hunter_mult"] if re.search(FX["hunter_rx"], cname, re.I) else 1)
            if GG is not None:
                gm_ = char_gmult.get(sid, fac_gmult.get(fname, GEO_["unknown_mult"]))
                pf *= gm_
                stat["geo_chars"] += 1
                stat["geo_mult_sum_x1000"] += int(gm_ * 1000)
            if ncls in WR["classes"] and rng.random() < min(FX["cap"], pf):
                have_f = {r.target for r in ch.refs.get("crossbows", [])} | {r.target for r in refs.get("crossbows", [])}
                cf = [x for x in cat if x["type"] == "CROSSBOW" and x.get("ranged") == "allow" and x.get("firearm") and x["origin"] not in ("imperial", "chaos", "xenos")
                      and not is_exotic(x) and x["sid"] not in have_f and x["sid"] not in LOCK and rok(x["sid"])]
                cf = lg_filter(cf, fname)
                x = pick(rng, cf, hard=WR["crossbow"]["hard_cap"], counter=use_x, cap=30)
                if x:
                    refs.setdefault("crossbows", []).append(Ref(x["sid"], 1, FX["chance"], 0))
                    stat["firearm_chars"] += 1
                    s.report["firearm_fac:" + str(fname)] += 1
        # backpack: the CHARACTER field "backpack" (CONTAINER slot 12, reference item/1/chance %/0); those who already have their own are not touched
        stat["wh_chars"] += is_wh
        stat["has_own_backpack"] += bool(ch.refs.get("backpack"))
        if not is_wh and not ch.refs.get("backpack") and BP_OK:
            stat["bp_eligible"] += 1
            ch_p = BPR["chance_by_role"].get(str(ncls), 35)
            if re.search(BPR["name_boost_rx"], ch.name or "", re.I):
                ch_p = max(ch_p, BPR["name_chance"])
            wide_t = {"poor": ["T0", "T1"], "mid": ["T0", "T1", "T2"], "rich": TIERS}[cls]
            cand = [x for x in BP_OK if x["tier"] in wide_t and rok(x["sid"])] or [x for x in BP_OK if rok(x["sid"])]
            cand = lg_filter(cand, fname)
            n_bp = BPR["options"]
            bps = []
            for _ in range(n_bp):
                x = pick(rng, [c for c in cand if c["sid"] not in {b.target for b in bps}], counter=use_b, cap=60)
                if x:
                    bps.append(Ref(x["sid"], 1, int(round(ch_p / n_bp)), 0))
            if bps:
                refs["backpack"] = bps
                stat["backpack_chars"] += 1
                stat["backpack_p_sum"] += ch_p
        # junk and loot: the CHARACTER field "inventory" (ITEM, count 1, chance %, 0) - by wealth tier
        # empty pockets (B4 N10/I9): hungry bandits - without food, luxury and money; only cheap junk, the template own food/money is removed
        EP = LT.get("empty_pockets") or {}
        starving = bool(EP.get("enabled")) and (bool(re.search(EP["faction_rx"], fname or "")) or bool(re.search(EP["name_rx"], cname, re.I)))
        if starving:
            ep_rx = re.compile(EP["strip_rx"], re.I)
            strip = [r.target for r in ch.refs.get("inventory", []) if r.target in M and ep_rx.search(M[r.target].name or "")]
            if strip:
                dels["inventory"] = strip
                s.report["empty_pockets_stripped"] += len(strip)
            s.report["empty_pockets_chars"] += 1
        if not is_wh and LOOT and rng.random() < LT["share"]:
            kw = EP["kinds"] if starving else LT["kinds_by_wealth"][cls]
            vcap = EP["value_cap"] if starving else LT["value_cap"][cls]
            have_i = {r.target for r in ch.refs.get("inventory", [])}
            gl = []
            for _ in range(rng.randint(*(EP["items"] if starving else LT["items"]))):
                kind = rng.choices(list(kw), weights=list(kw.values()))[0]
                cand = [x for x in LOOT if x["kind"] == kind and x["value"] <= vcap and x["sid"] not in have_i]
                if LG_ON and LG.culture_of(fname):   # pockets of the dead: items of the faction's lore groups (unknown lore group of an item: kept out)
                    cand_g = [x for x in cand if LG.lore_ok(LORE_OF.get(x["sid"]) or "civilian", LG.culture_of(fname), "dead")]
                    s.report["loot_pocket_dropped"] += len(cand) - len(cand_g)
                    cand = cand_g or cand
                x = pick(rng, cand, counter=use_l, cap=LT["cap_soft"]) if cand else None
                if x:
                    have_i.add(x["sid"])
                    gl.append(Ref(x["sid"], 1, 0, 0))
            if PB.get("enabled") and not starving:
                bkey, bset = belong_set(fname)
                if bset:
                    bl = []
                    for it in sorted(bset, key=lambda it_: -rng.random() ** (1.0 / max(1, it_["chance"]))):   # weighted by chance: bread more often than a letter
                        if len(bl) >= PB["max"]:
                            break
                        if it["sid"] not in have_i:
                            have_i.add(it["sid"])
                            bl.append(Ref(it["sid"], 1, 0, 0))
                    if bl:
                        gl = bl + gl[:max(0, LT["items"][1] - len(bl))]
                        stat["belong_chars"] += 1
                        stat["belong_items"] += len(bl)
                        s.report["belong:" + str(bkey)] += 1
            if gl:
                refs["inventory"] = gl
                stat["loot_chars"] += 1
                stat["loot_items"] += len(gl)
        # quality: armour upgrade chance and weapon manufacturer of its tier
        if int(ch.values.get("armour upgrade chance", 5) or 0) < W["upgrade_chance"]:
            vals["armour upgrade chance"] = W["upgrade_chance"]
        wt_ = lead_t if is_leader else base_t
        if st_i is not None:
            wi_ = TIERS.index(wt_)
            wt_ = TIERS[max(min(wi_, st_i + 1), min(st_i, wi_ + 1))]
        wl = ctx.find(*qlev[wt_]["weapon level"])
        if ch.refs.get("weapon level") and wl.sid not in {r.target for r in ch.refs["weapon level"]}:
            refs["weapon level"] = [Ref(wl.sid, 30, 0, 0)]
        # uniform/savages: source items of a foreign style (put in by foreign armour mods) - almost never drop in the slot (IDENTITY)
        unfit = set()
        if is_uniform and IDN.get("enabled"):
            for r in ch.refs.get("clothing", []):
                x_ = XCAT.get(r.target)
                if x_ and x_["group"] in slots and not sav_ok(x_):
                    unfit.add(r.target)
        if refs or dels or vals or unfit:
            pending.append({"sid": sid, "fac": fname, "vals": vals, "refs": refs, "dels": dels, "unfit": unfit, "setg": set(spk)})
            n_chars += 1
            if sid in fb:
                stat["fallback_chars"] += 1
    CUR_TOWN[0] = False
    for k, v in stat.items():
        s.report["stat:" + k] = v
    s.report["characters"] = n_chars
    s.report["race_restricted_given_explicit"] = restricted_given["explicit"]
    s.report["race_restricted_given_faction_mix"] = restricted_given["faction_mix"]

    # --- unique characters: relic sets by lore (rules unique_relics / relic_tier, BALANCE 2026-11-13) --------------------
    UR = rules.get("unique_relics") or {}
    uq_rows, uq_skipped = [], []
    if UR.get("enabled"):
        RTS = {x["id"]: x for x in rules["relic_tier"]["sets"]}
        used_r = set()
        skip_nm = re.compile(UR["skip_name_rx"], re.I)
        by_name = [(re.compile(a, re.I), b.split("|")) for a, b in UR["by_name"]]
        skip_f = set(UR["skip_factions"])
        cands = []
        # named picks (playtest 04.12): exact items for one named unique, past the race, tier and set rules (a Skeleton wears the
        # salvaged plate); weight 100 = signature, shielded from the later passes. Everything else keeps SKIP_RACE.
        named_done = set()
        _np_mesh = None
        XCATN = {x["sid"]: x for x in cat}
        for np_ in UR.get("named_picks") or []:
            ch = M.get(np_["sid"])
            if ch is None or ch.type_name != "CHARACTER" or not ctx.in_game(ch.sid) or ch.values.get("slave", 0):
                s.report["named_pick:missing"] += 1
                continue
            # an item the wardrobe catalog leaves out (an orphan of its mod, no own mesh) is still a named pick: read it from the
            # merged data, its group from its slot (the same rule as tools/catalog.py item_group)
            items_ = [XCATN.get(t_) or (M[t_] is not None and M[t_].type_name == "ARMOUR" and {"sid": t_, "name": M[t_].name, "group": _np_group(M[t_])})
                      if t_ in M else None for t_ in np_["clothing"]]
            if not all(items_) or any(x_["sid"] in LOCK for x_ in items_) or any(t_ not in M for t_ in (np_.get("weapons") or {}).values()):
                s.report["named_pick:item_missing"] += 1
                continue
            # an item outside the catalog skipped the catalog's mesh and skeleton check: run the same check here
            if _np_mesh is None:
                import catalog as _cat_
                import ctx as _bc_
                _np_mesh = _cat_.make_mesh_checker(_bc_.DATA, ctx.lo, json.load(open(KMM_ROOT + "/rules/excluded_mods.json", encoding="utf-8")))
            bad_ = [(x_["sid"], _np_mesh(M[x_["sid"]], x_["sid"].split("-", 1)[-1], True)) for x_ in items_ if x_["sid"] not in XCATN]
            bad_ = [b_ for b_ in bad_ if b_[1]]
            if bad_:
                s.report["named_pick:mesh_fail"] += len(bad_)
                s.report["named_pick:mesh_fail " + bad_[0][0]] = bad_[0][1]
                continue
            adds, dels_ = [], []
            for x_ in items_:
                dels_ += [r.target for r in ch.refs.get("clothing", []) if G.get(r.target) == x_["group"] and r.target != x_["sid"]]
                adds.append(Ref(x_["sid"], 1, 100, 0))
            refs_ = {"clothing": adds}
            wdels = []
            for old_, new_ in (np_.get("weapons") or {}).items():
                old_r = next((r for r in ch.refs.get("weapons", []) if r.target == old_), None)
                if old_r is None or new_ not in M:
                    s.report["named_pick:weapon_missing"] += 1
                    continue
                wdels.append(old_)
                refs_.setdefault("weapons", []).append(Ref(new_, old_r.v0, old_r.v1, old_r.v2))
            pending.append({"sid": ch.sid, "fac": char_fac.get(ch.sid), "vals": {}, "refs": refs_, "dels": {"clothing": sorted(set(dels_)), "weapons": wdels}, "unique": True})
            named_done.add(ch.sid)
            s.report["named_pick:" + (ch.name or ch.sid)] = len(adds) + len(wdels)
            uq_rows.append({"name": ch.name, "faction": char_fac.get(ch.sid), "level": "named", "items": [x_["name"] for x_ in items_] + [M[v_].name for v_ in (np_.get("weapons") or {}).values() if v_ in M]})
        for ch in M.values():
            if ch.sid in named_done or ch.type_name != "CHARACTER" or not ch.values.get("unique") or not ctx.in_game(ch.sid) or ch.values.get("slave", 0) or ch.values.get("NPC class") == 6:
                continue
            cs_ = int(ch.values.get("combat stats", 0) or 0)
            bty = int(ch.values.get("bounty amount", 0) or 0)
            imp = float(ch.values.get("faction importance", 0) or 0)
            vanilla_u = van_unique.get(ch.sid) is True
            if not vanilla_u and not (cs_ >= UR["mod_min_cs"] and (bty >= UR["mod_min_bounty"] or imp >= UR["mod_min_imp"])):
                continue
            if skip_nm.search(ch.name or "") or SKIP_NAME.search(ch.name or ""):
                s.report["unique_skip:name"] += 1
                continue
            rn = " ".join(M[r.target].name for r in ch.refs.get("race", []) if r.target in M)
            if SKIP_RACE.search(rn):
                s.report["unique_skip:race"] += 1
                continue
            fn = char_fac.get(ch.sid)
            if fn is None:
                fr_ = ch.refs.get("faction", [])
                fn = M[fr_[0].target].name if fr_ and fr_[0].target in M else None
            if fn in skip_f or fn in SVF:
                s.report["unique_skip:faction_lore"] += 1
                continue
            lead = ch.sid in leaders
            score = lead * 20 + imp * 0.5 + bty / 2000 + cs_ * 0.3
            cands.append((score, ch, fn, lead, cs_, bty, imp))
        cands.sort(key=lambda x: (-x[0], x[1].sid))
        nset = nacc = 0
        for score, ch, fn, lead, cs_, bty, imp in cands:
            st_ = sum(cs_ >= b_ for b_ in rules["stat_tiers"]["bounds"])
            lvl = None
            if (lead or imp >= UR["set_imp"] or bty >= UR["set_bounty"]) and cs_ >= UR["set_min_cs"] and nset < UR["max_sets"]:
                lvl = "set"
            elif cs_ >= UR["accent_min_cs"] and (lead or bty >= UR["accent_bounty"] or imp >= UR["accent_imp"]) and nacc < UR["max_accents"]:
                lvl = "accent"
            if lvl is None:
                s.report["unique_skip:weak_or_minor"] += 1; uq_skipped.append([ch.name, fn, "weak_or_minor", cs_])
                continue
            styles = next((ids for rx_, ids in by_name if rx_.search(ch.name or "")), None) or UR["by_faction"].get(fn) or (UR.get("default_styles") if cs_ >= UR.get("default_min_cs", 999) else None)
            if not styles:
                s.report["unique_skip:no_style"] += 1; uq_skipped.append([ch.name, fn, "no_style", cs_])
                continue
            races = race_set(ch, fn)
            explicit_ = ch.sid in RACE_EXPLICIT
            got, got1 = [], []
            for sid_set in styles:
                if lvl == "set" or True:
                    pieces = []
                    for g, rx_ in RTS[sid_set]["slots"].items():
                        cc = [x for x in cat if x["group"] == g and x["sid"] not in used_r and x["sid"] not in LOCK and re.search(rx_, x["name"])
                              and TIERS.index(x["tier"]) <= st_ + 1 and race_ok(x["sid"], races, explicit_)]
                        if cc:
                            cc.sort(key=lambda x: (sum(x["worn_by"].values()), -x["stat_score"]))
                            pieces.append(cc[0])
                    if lvl == "accent" and pieces:
                        pieces = [next((p_ for p_ in pieces if p_["group"] == "armour:hat"), None) or next((p_ for p_ in pieces if p_["group"] == "armour:body"), pieces[0])]
                    if pieces and (lvl == "accent" or len(pieces) >= 2):
                        got = pieces
                        break
                    if pieces and not got1:
                        got1 = pieces   # the set did not come together (items handed out) - fallback: one item
            if not got and got1:
                got = [next((p_ for p_ in got1 if p_["group"] == "armour:hat"), None) or next((p_ for p_ in got1 if p_["group"] == "armour:body"), got1[0])]
                lvl = "accent"
            if not got:
                s.report["unique_skip:no_items"] += 1; uq_skipped.append([ch.name, fn, "no_items", cs_])
                continue
            adds, dels_ = [], []
            for p_ in got:
                used_r.add(p_["sid"])
                dels_ += [r.target for r in ch.refs.get("clothing", []) if G.get(r.target) == p_["group"] and r.target != p_["sid"]]
                adds.append(Ref(p_["sid"], 1, 100, 0))
            pending.append({"sid": ch.sid, "fac": fn, "vals": {}, "refs": {"clothing": adds}, "dels": {"clothing": dels_}, "unique": True})
            if lvl == "set":
                nset += 1
            else:
                nacc += 1
            s.report["unique_relic_chars"] += 1
            s.report["unique_relic_" + lvl] += 1
            s.report["unique_relic_items"] += len(got)
            uq_rows.append({"name": ch.name, "faction": fn, "level": lvl, "score": round(score, 1), "combat": cs_, "stat_tier": "T%d" % st_, "set": styles[0] if len(styles) == 1 else [x for x in styles if all(g in RTS[x]["slots"] for g in {p_["group"] for p_ in got})][:1],
                            "items": [p_["name"] for p_ in got]})
        s.report["unique_candidates"] = len(cands)
        json.dump({"_doc": "WARDROBE unique_relics: what the uniques received (generated by the build)", "count": len(uq_rows), "rows": uq_rows, "left_unchanged": uq_skipped},
                  open((KMM_ROOT + r"\data\unique_relics.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # --- traders: the same pools ---------------------------------------------------------------------
    vrule = rules["vendors"]
    done = set()
    for sq in ctx.all("SQUAD_TEMPLATE"):
        if not sq.values.get("is trader") or not sq.refs.get("faction") or sq.refs["faction"][0].target not in M:
            continue
        fn = M[sq.refs["faction"][0].target].name
        if fn not in facs:
            continue
        P = pools(fn)
        CUR_FAC[0] = fn
        cls, base_t, lead_t = wealth(fn)
        tiers = TIERS[:TIERS.index(lead_t) + 1]
        for vr in sq.refs.get("vendors", []):
            vl = M.get(vr.target)
            if vl is None or vl.sid in done or not vl.refs.get("clothing") or not ctx.in_game(vl.sid):
                continue
            done.add(vl.sid)
            rng = random.Random(rules["seed"] + zlib.crc32(vl.sid.encode()))
            have = {r.target for r in vl.refs["clothing"]}
            cand = [x for x in {y["sid"]: y for y in P["own"] + P["trade"] + P["common"]}.values()
                    if x["type"] == "ARMOUR" and x["group"] in slots and x["tier"] in tiers and x["sid"] not in have and x["sid"] not in LOCK]
            chosen = []
            gcount = collections.Counter(BK[r.target] for r in vl.refs["clothing"] if r.target in BK)   # shop: ≤ vendor_group_max colours of a group (clones - 1)
            for _ in range(min(vrule["clothing_items"], len(cand))):
                rest = [c for c in cand if c not in chosen and gcount[BK.get(c["sid"], "")] < (DP.get("vendor_family_max", 2) if BK.get(c["sid"], "").startswith("df:") else 1)
                        or c["sid"] not in BK and c not in chosen]
                x = pick(rng, rest, hard=rules["vendor_hard_cap"], boost_cloak=True) if rest else None
                if x is None:
                    break
                chosen.append(x)
                if x["sid"] in BK:
                    gcount[BK[x["sid"]]] += 1
            if chosen:
                pending_v.append({"sid": vl.sid, "fac": fn, "refs": {"clothing": [Ref(x["sid"], vrule["weight"], 0, 0) for x in chosen]}})
                s.report["vendor_lists"] += 1

    # --- origin budget (rules/budget.json): exotics ≤ share_max of all issues, mostly for their own factions ---------
    bud = json.load(open((KMM_ROOT + r"/rules/budget.json"), encoding="utf-8"))
    XC = {x["sid"]: x for x in cat}
    exotic = lambda sid: sid in XC and is_exotic(XC[sid])  # noqa: E731
    wh_names = {n for v in whmap.values() for n in v}
    slots_all = []   # (record, category, ref, own faction or not, removable or not)
    for rec in pending + pending_v:
        for c in ("clothing", "weapons"):
            for r in rec["refs"].get(c, []):
                if c == "clothing" and r.v1 == rules["bandit_relic"]["weight"]:
                    continue   # bandit relic: weight 1 against 15000 (~1:45000) - not part of the issue budget, its share is negligible
                slots_all.append((rec, c, r, rec["fac"] in wh_names, r.v1 != 100))
    total = len(slots_all)
    ex = [x for x in slots_all if exotic(x[2].target)]
    cap = int(bud["share_max"] * total)
    rng_b = random.Random(rules["seed"])
    order = sorted([x for x in ex if not x[3] and x[4]], key=lambda _: rng_b.random()) + sorted([x for x in ex if x[3] and x[4]], key=lambda _: rng_b.random())
    removed = 0
    while len(ex) - removed > bud["share_max"] * (total - removed) and order:   # the share is counted from the issues after trimming
        rec, c, r, _, _ = order.pop(0)
        rec["refs"][c].remove(r)
        removed += 1
    ex_after = [x for x in slots_all if exotic(x[2].target) and x[2] in x[0]["refs"].get(x[1], [])]
    tot_after = total - removed
    s.report["exotic_share"] = round(len(ex_after) / max(1, tot_after), 4)
    s.report["exotic_own_share"] = round(sum(1 for x in ex_after if x[3]) / max(1, len(ex_after)), 3)
    s.report["exotic_removed_for_budget"] = removed
    s.report["placements"] = tot_after
    # --- the added weapon variants take a real share of the engine's one roll per slot (weapon_share.py); before the profile
    # shaping, whose band counts read the final weapon chances ---
    import rw_world
    import weapon_share
    import _shared
    GONE_W = set()   # items the clash step takes off every character: no part of a slot
    if (rules.get("profiles") or {}).get("enabled") and (rules.get("clashes") or {}).get("drop_excluded"):
        try:
            rows_ = json.load(open(KMM_ROOT + r"\data\catalog_excluded.json", encoding="utf-8")).get("items", [])
            GONE_W = {x["sid"] if isinstance(x, dict) else x for x in rows_}
        except (OSError, ValueError):
            pass
    ctx.weapon_dealt = weapon_share.apply(pending, rw_world.full_view(ctx),   # the late world mods load before KMM in game
                       lambda t_: t_ in M and t_ not in ctx.removed and t_ not in ctx.ghost and t_ not in GONE_W,
                       lambda t_: _shared.arms_tier(t_) in ("T5", "RELIC"), WR.get("share") or {}, s.report)

    # WARD_SHARE A: vanilla clothing references of a slot where the character got ≥ min_mods of our variants are overwritten (the same target,
    # v1 smaller) - in Kenshi v1 = weight inside the slot. We do not delete, do not raise the weight; the total vanilla weight ≤ (1-share)/share of the weight of ours.
    RW = rules.get("vanilla_reweight", {})
    relic_w = rules["bandit_relic"]["weight"]

    # DISGUISE (2026-11-14): vanilla disguise - NPC clothing with "wears uniform" is branded as a faction uniform. Vanilla sets the brand
    # on most military/guards of UC, HN, slavers, ninjas; mod characters of the same factions often did not get it - their armour
    # is useless for disguise. Rule: (faction, NPC class) where most vanilla characters have the brand (and without vanilla ones - most mod ones)
    # - the brand to all mod characters of this pair. Branded ones get a denser native set (share_uniform).
    DG = rules.get("disguise") or {}
    uni = set()
    if DG.get("enabled"):
        van_n = {n for n, _, _ in ctx.van}
        grp_ = collections.defaultdict(lambda: [0, 0, 0, 0, []])   # van n, van uni, mod n, mod uni, mod sids
        for csid, cfn in char_fac.items():
            ch_ = M.get(csid)
            if ch_ is None or ch_.type_name != "CHARACTER" or not ctx.in_game(csid) or ch_.values.get("slave", 0):
                continue
            cls_ = ch_.values.get("NPC class")
            if cls_ in DG.get("skip_classes", []):
                continue
            a_ = grp_[(cfn, cls_)]
            u_ = bool(ch_.values.get("wears uniform"))
            if ctx.origin.get(csid) in van_n:
                a_[0] += 1; a_[1] += u_
            else:
                a_[2] += 1; a_[3] += u_
                if not u_ and not ch_.values.get("unique"):
                    a_[4].append(csid)
                if u_:
                    uni.add(csid)
            if u_:
                uni.add(csid)
        new_uni = set()
        for (cfn, cls_), a_ in grp_.items():
            ok_ = (a_[0] and a_[1] / a_[0] >= DG["min_share"]) or (not a_[0] and a_[2] >= 2 and a_[3] / a_[2] >= DG["min_share"])
            if ok_ and a_[4]:
                new_uni.update(a_[4])
                s.report["disguise_groups"] += 1
        uni |= new_uni
        s.report["disguise_new_uniform_chars"] = len(new_uni)
        seen_ = set()
        for rec in pending:
            seen_.add(rec["sid"])
            if rec["sid"] in new_uni:
                rec["vals"]["wears uniform"] = True
        for csid in sorted(new_uni - seen_):
            pending.append({"sid": csid, "fac": char_fac[csid], "vals": {"wears uniform": True}, "refs": {}, "dels": {}, "unfit": set()})

    def is_sig(sid_, fn_):   # identifying item of a faction: of its culture or worn by few, and it is among them
        x = XCAT.get(sid_)
        if not x or not fn_:
            return False
        return x["origin"] == "culture:" + fn_ or (fn_ in x["worn_by"] and len(x["worn_by"]) <= IDN.get("sig_max_wearers", 6))
    if RW.get("enabled") or IDN.get("enabled"):
        van_names_ = {n for n, _, _ in ctx.van}
        is_van = lambda sid_: ctx.origin.get(sid_) in van_names_  # noqa: E731
        G_all = {x["sid"]: x["group"] for x in json.load(open(rules["catalog"], encoding="utf-8"))["items"]}   # group for items dropped from cat too (non-Latin etc.)
        for rec in pending:
            chs = M[rec["sid"]]
            add_ = rec["refs"].get("clothing", [])
            gone = set(rec["dels"].get("clothing", []))
            taken = {r.target for r in add_}
            out = []
            for g in slots:
                grp = lambda t_: G.get(t_) or G_all.get(t_)  # noqa: E731
                mods_ = [r for r in add_ if grp(r.target) == g and r.v0 > 0 and r.v1 != relic_w and r.v1 != 100 and not is_van(r.target)]   # 100 = elite identifying items/power armour
                van_old = [r for r in chs.refs.get("clothing", []) if grp(r.target) == g and r.target not in gone and r.target not in taken]
                van_real = [r for r in van_old if r.v0 > 0]
                van_none = [r for r in van_old if r.v0 <= 0]
                van_new = [r for r in add_ if grp(r.target) == g and r.v0 > 0 and r.v1 != relic_w and r.v1 != 100 and is_van(r.target)]   # vanilla items chosen into the pool
                neww = {}   # target -> new weight of the source reference
                if RW.get("enabled") and len(mods_) >= RW["min_mods"] and (van_real or van_new):
                    nv = len(van_real) + len(van_new)
                    cap_tot = sum(r.v1 for r in mods_) * (1 - RW["mod_share"]) / RW["mod_share"]
                    per = max(1, min(RW["vanilla_weight"], int(cap_tot / nv)))
                    for r in van_real:
                        if r.v1 > per and not (IDN.get("enabled") and is_sig(r.target, rec["fac"])):   # a native faction item is not lowered
                            neww[r.target] = per
                    for r in van_new:
                        if r.v1 > per:
                            add_[add_.index(r)] = Ref(r.target, r.v0, per, r.v2)
                            s.report["vanilla_picks_reweighted"] += 1
                # IDENTITY (2026-11-14): source items of a character (chosen by the author) keep a share of the slot weight:
                # share_sig if among them there is a faction identifying item, otherwise share_gen. Raise only.
                # Only real items (v0 > 0) take part; "no item" placeholders (v0 <= 0) keep a capped bare ratio separately.
                unfit_ = rec.get("unfit") or set()
                for r in van_real:
                    if r.target in unfit_:
                        neww[r.target] = 1
                        s.report["identity_unfit_refs"] += 1
                    elif IC and not is_van(r.target) and not is_sig(r.target, rec["fac"]) and XCAT.get(r.target)                             and not pal_ok(XCAT[r.target], rec["fac"]):   # a foreign bright recolour put in by an armour mod
                        unfit_ = unfit_ | {r.target}
                        neww[r.target] = 1
                        s.report["palette_damped_refs"] += 1
                prot = [r for r in van_real if r.target not in unfit_ and (is_sig(r.target, rec["fac"]) or is_van(r.target))]   # we protect the identifying and the base vanilla
                if IDN.get("enabled") and prot and g not in rec.get("setg", ()):   # a set slot: the native is not raised
                    add_w = sum(r.v1 for r in add_ if grp(r.target) == g and r.v0 > 0 and r.v1 != relic_w and r.v1 != 100)
                    add_w += sum(neww.get(r.target, r.v1) for r in van_real if r not in prot and r.target not in unfit_)   # foreign ones put in by mods - count as "additions"
                    cur = {r.target: neww.get(r.target, r.v1) for r in prot}
                    # Lift crushed vanilla staples (e.g. Bandana at w=3 vs Straw Hat at w=100) to at least 0.25 * max
                    max_cur = max((max(1, v) for v in cur.values()), default=0)
                    floor_v = max(1, int(math_ceil(0.25 * max_cur)))
                    if max_cur >= 4:
                        cur = {t_: max(floor_v, max(1, v)) for t_, v in cur.items()}
                    o_w = sum(max(1, v) for v in cur.values())
                    sig = any(is_sig(r.target, rec["fac"]) for r in prot)
                    S_ = IDN["share_sig"] if sig else IDN["share_gen"]
                    if sig and rec["sid"] in uni:
                        S_ = max(S_, DG.get("share_uniform", S_))   # branded uniform: the native set almost always
                    need = S_ / (1 - S_) * add_w
                    if add_w and o_w < need:
                        k_ = need / o_w
                        for t_, v in cur.items():
                            neww[t_] = int(math_ceil(max(1, v) * k_))
                        s.report["identity_raised_slots" + (":sig" if sig else ":gen")] += 1
                    elif max_cur >= 4:
                        for t_, v in cur.items():
                            neww[t_] = v
                if van_none and (van_real or add_):
                    orig_real_w = sum(max(0, r.v1) for r in van_real)
                    orig_none_w = sum(max(0, r.v1) for r in van_none)
                    if orig_real_w > 0 and orig_none_w > 0:
                        none_ratio = min(0.55, orig_none_w / float(orig_real_w + orig_none_w))
                        real_tot = sum(max(0, neww.get(r.target, r.v1)) for r in van_real)
                        real_tot += sum(max(0, r.v1) for r in add_ if grp(r.target) == g and r.v0 > 0 and r.v1 != relic_w and r.v1 != 100)
                        if real_tot > 0:
                            none_target = int(round(real_tot * none_ratio / max(0.01, 1.0 - none_ratio)))
                            scale = none_target / float(orig_none_w)
                            for r in van_none:
                                nw = max(1, int(round(max(1, r.v1) * scale)))
                                if nw != r.v1:
                                    neww[r.target] = nw
                for r in van_old:
                    if r.target in neww and neww[r.target] != r.v1:
                        out.append(Ref(r.target, r.v0, neww[r.target], r.v2))
            if out:
                rec["rew"] = out
                s.report["vanilla_reweighted_refs"] += len(out)
                s.report["vanilla_reweighted_chars"] += 1

    # --- T-006 step 5: profile share shaping (add variants / lower weights to hold each faction in its corridor) ---
    if PROF_ON and FAC_PROF:
        import gear_reach as _gr_prof
        mc_worn = _gr_prof.min_chance()["worn"]
        corridor = float(PROF_CFG.get("corridor", 0.05))
        margin = corridor * 0.45
        rec_by_sid = {rec["sid"]: rec for rec in pending}
        pa_rx_ = re.compile(CX["lore_hard"]["power_armor"]["name_rx"], re.I)

        def _is_pa_ch(csid):
            ch_ = M.get(csid)
            return bool(ch_ and any(r.target in M and pa_rx_.search(M[r.target].name or "")
                                    for r in ch_.refs.get("clothing", [])))

        def _eff_clothing(csid):
            """-> {slot_int: {target: [v0, v1, v2, is_orig]}} after pending add/rew/dels."""
            ch_ = M.get(csid)
            if ch_ is None:
                return {}
            rec_ = rec_by_sid.get(csid)
            gone_ = set(rec_["dels"].get("clothing", [])) if rec_ else set()
            by_t = {}
            for r in ch_.refs.get("clothing", []):
                if r.target in M and r.target not in gone_ and r.v0 > 0 and r.v1 > 0:
                    by_t[r.target] = [r.v0, r.v1, r.v2, True]
            if rec_:
                for r in rec_.get("rew") or []:
                    if r.target in M and r.v0 > 0 and r.v1 > 0:
                        by_t[r.target] = [r.v0, r.v1, r.v2, True]
                for r in rec_["refs"].get("clothing", []):
                    if r.target in M and r.v0 > 0 and r.v1 > 0:
                        by_t[r.target] = [r.v0, r.v1, r.v2, False]
            by_s = collections.defaultdict(dict)
            for t_, row_ in by_t.items():
                sl_ = M[t_].values.get("slot")
                by_s[sl_][t_] = row_
            return by_s

        def _char_bands(csid, eff_cl=None):
            """Worn-ref counts per band (low/mid/high/relic) matching gear_map.py mc_worn."""
            cnt_ = collections.Counter()
            eff_ = _eff_clothing(csid) if eff_cl is None else eff_cl
            for sl_, items_ in eff_.items():
                ssum = max(100.0, float(sum(v[1] for v in items_.values())))
                for t_, v in items_.items():
                    if v[1] / ssum >= mc_worn:
                        b_ = BAND_OF.get(ARMS_OF.get(t_))
                        if b_:
                            cnt_[b_] += 1
            ch_ = M.get(csid)
            if ch_ is not None:
                rec_ = rec_by_sid.get(csid)
                for cat_ in ("weapons", "crossbows"):
                    ch_fn = (lambda r: r.v1) if cat_ == "crossbows" else (lambda r: r.v2)
                    by_t = {r.target: r for r in ch_.refs.get(cat_, []) if r.target in M and r.v0 > 0 and ch_fn(r) > 0}
                    if rec_:
                        for r in rec_["refs"].get(cat_, []):
                            if r.target in M and r.v0 > 0 and ch_fn(r) > 0:
                                by_t[r.target] = r
                        for r in rec_.get("wrew", []) if cat_ == "weapons" else []:
                            if r.v2:
                                by_t[r.target] = r
                            else:
                                by_t.pop(r.target, None)
                    ws = collections.Counter()
                    for r in by_t.values():
                        ws[0 if cat_ == "crossbows" else r.v1] += ch_fn(r)
                    for t_, r in by_t.items():
                        k_ = 0 if cat_ == "crossbows" else r.v1
                        if ch_fn(r) / max(100.0, float(ws[k_])) >= mc_worn:
                            b_ = BAND_OF.get(ARMS_OF.get(t_))
                            if b_:
                                cnt_[b_] += 1
            return cnt_

        def _ensure_rec(csid, fn_):
            rec_ = rec_by_sid.get(csid)
            if rec_ is None:
                rec_ = {"sid": csid, "fac": fn_, "vals": {}, "refs": {}, "dels": {}, "unfit": set()}
                pending.append(rec_)
                rec_by_sid[csid] = rec_
            return rec_

        def _set_cl_weight(csid, fn_, target, v0, new_v1, v2, is_orig):
            rec_ = _ensure_rec(csid, fn_)
            if is_orig:
                rew_ = [r for r in (rec_.get("rew") or []) if r.target != target]
                rew_.append(Ref(target, v0, new_v1, v2))
                rec_["rew"] = rew_
            else:
                cl_ = rec_["refs"].get("clothing", [])
                cl_ = [r for r in cl_ if r.target != target]
                cl_.append(Ref(target, v0, new_v1, v2))
                rec_["refs"]["clothing"] = cl_

        def _add_cl_variant(csid, fn_, target, w):
            rec_ = _ensure_rec(csid, fn_)
            cl_ = [r for r in rec_["refs"].get("clothing", []) if r.target != target]
            cl_.append(Ref(target, 1, w, 0))
            rec_["refs"]["clothing"] = cl_

        p_rng = random.Random(rules["seed"] + 605)
        # a character shared by squads of several profiled factions keeps the plain-clothing floor of the strictest role it plays
        plain_floor = collections.defaultdict(float)
        for fn2_, (_c2, PR2_) in FAC_PROF.items():
            for rn2_, pt2_ in (PR2_.get("plain_share") or {}).items():
                for c2_ in fac_role_mult.get(fn2_, {}).get(rn2_, {}):
                    plain_floor[c2_] = max(plain_floor[c2_], float(pt2_))
        for fn_ in sorted(FAC_PROF):
            if fn_ not in facs or fn_ in UNTOUCHED or fn_ not in fac_char_mult:
                continue
            cid_, PR = FAC_PROF[fn_]
            f_mult = fac_char_mult[fn_]
            if not f_mult:
                continue
            target_sh = PR.get("shares") or {}
            margin = float(PR.get("corridor", corridor)) * 0.45
            ceil_r = _sh_prof.arms_rank(PR.get("ceiling"))
            if ceil_r is None:
                ceil_r = 6
            is_wh_f = fn_ in WH_NAMES
            CUR_FAC[0] = fn_
            P_f = pools(fn_)
            # uniform / savage lock for this faction so shaping never adds off-lore gear
            lk_u = None
            for U_ in [CX["lore_hard"].get("savage") or {}] + CX["lore_hard"].get("uniforms", []):
                if fn_ in U_.get("factions", []):
                    lk_u = U_
                    break
            PG_ = CX["lore_hard"].get("pagan") or {}
            cls_f = wealth(fn_)[0]
            pag_ok = fn_ in PG_.get("factions", []) or (PG_.get("poor_ok") and cls_f == "poor")
            prof_extra = [y for org_ in (PR.get("makes") or []) + (PR.get("loots") or []) for y in CAT_BY_ORIG.get(org_, ()) if pal_ok(y, fn_) and not gated(y)]
            wear_styles = set(PR.get("wears") or [])
            if wear_styles:
                prof_extra += [y for y in COMMON if set(y.get("styles") or []) & wear_styles and pal_ok(y, fn_) and not gated(y)]
            raw_pool = list({x["sid"]: x for x in P_f["own"] + P_f["trade"] + P_f["common"] + prof_extra + (selfmade if cls_f == "poor" else [])}.values())
            band_pool = {"low": collections.defaultdict(list), "mid": collections.defaultdict(list), "high": collections.defaultdict(list)}
            for x in raw_pool:
                if x["type"] != "ARMOUR" or x["group"] not in slots or x["sid"] in LOCK:
                    continue
                if not is_wh_f and is_exotic(x):
                    continue
                if not pag_ok and PG_ and re.search(PG_["name_rx"], x["name"], re.I):
                    continue
                if lk_u is not None:
                    if re.search(lk_u.get("exclude_rx", "^$"), x["name"], re.I):
                        continue
                    if lk_u.get("ban_rx") and re.search(lk_u["ban_rx"], x["name"], re.I) and not re.search(lk_u.get("ban_keep_rx", "^$"), x["name"], re.I):
                        continue
                    if not (re.search(lk_u["name_rx"], x["name"], re.I) or fn_ in x.get("worn_by", {})):
                        continue
                at_ = x.get("arms") or ARMS_OF.get(x["sid"])
                if at_ not in ("T0", "T1", "T2", "T3", "T4"):   # shaping only adds T0..T4 (never T5/RELIC)
                    continue
                if _sh_prof.arms_rank(at_) > ceil_r:
                    continue
                b_ = BAND_OF.get(at_)
                if b_ in band_pool:
                    sl_id = M[x["sid"]].values.get("slot") if x["sid"] in M else None
                    if sl_id is not None:
                        band_pool[b_][sl_id].append(x)

            # eligible characters for shaping (non-unique, non-slave, non-PA)
            elig = {}
            eff_cache = {}
            cb_cache = {}
            for csid in sorted(f_mult):
                ch_ = M.get(csid)
                if ch_ is None or ch_.type_name != "CHARACTER" or not ctx.in_game(csid):
                    continue
                eff_cache[csid] = _eff_clothing(csid)
                cb_cache[csid] = _char_bands(csid, eff_cache[csid])
                is_u = bool(ch_.values.get("unique") and (not rules.get("unique_from_vanilla") or van_unique.get(csid, True)))
                if not is_u and not ch_.values.get("slave", 0) and ch_.values.get("NPC class") != 6 and not _is_pa_ch(csid):
                    elig[csid] = (race_set(ch_, fn_), csid in RACE_EXPLICIT)

            def _low_share(csid):
                cb_ = cb_cache.get(csid)
                tot_ = sum(cb_.values()) if cb_ else 0
                return cb_["low"] / tot_ if tot_ else 1.0

            def _tot_bands(c_mult_map):
                tot_ = collections.Counter()
                for csid, m_ in c_mult_map.items():
                    if csid in cb_cache:
                        for b_, n_ in cb_cache[csid].items():
                            tot_[b_] += n_ * m_
                return tot_

            def _lower_one(csid, bad_bands, cap_rank=None):
                """Lower weight of one eligible T0..T4 clothing ref in bad_bands to v1=1 (below 5% when sum>=100). With cap_rank
                (T-009 step 4: a role ceiling) it lowers any unlocked ref above that arms rank, T5 and RELIC included."""
                eff_ = eff_cache[csid]
                for sl_ in sorted(eff_, key=lambda k: -len(eff_[k])):
                    items_ = eff_[sl_]
                    if len(items_) < 2:
                        continue
                    ssum = max(100.0, float(sum(v[1] for v in items_.values())))
                    worn_in = [t_ for t_, v in items_.items() if v[1] / ssum >= mc_worn]
                    if len(worn_in) < 2:
                        continue
                    for t_ in sorted(worn_in):
                        at_ = ARMS_OF.get(t_)
                        if t_ in LOCK_GEAR or (cap_rank is None and at_ in ("T5", "RELIC")):
                            continue
                        b_ = BAND_OF.get(at_)
                        v0, v1, v2, is_orig = items_[t_]
                        if cap_rank is not None:
                            rk_ = _sh_prof.arms_rank(at_) if at_ else None
                            if rk_ is None or rk_ <= cap_rank or v1 == 100 or v1 <= 1:
                                continue
                        elif b_ not in bad_bands or v1 == 100 or v1 <= 1:
                            continue
                        # ensure remaining items in this slot still sum >= 100 (or raise the best kept item to 100)
                        rest_sum = sum(v[1] for k_, v in items_.items() if k_ != t_)
                        if rest_sum < 100:
                            best_k = max((k_ for k_ in items_ if k_ != t_), key=lambda k_: items_[k_][1])
                            bv = items_[best_k]
                            bv[1] = max(bv[1], 100)
                            _set_cl_weight(csid, fn_, best_k, bv[0], bv[1], bv[2], bv[3])
                        items_[t_][1] = 1
                        _set_cl_weight(csid, fn_, t_, v0, 1, v2, is_orig)
                        cb_cache[csid] = _char_bands(csid, eff_)
                        s.report["profile_lowered"] += 1
                        return True
                return False

            def _add_one(csid, want_band):
                """Add one clothing variant from band_pool[want_band] into a slot of csid with weight >= 12% of slot."""
                eff_ = eff_cache[csid]
                if not eff_:
                    return False
                rcs, exp_ = elig[csid]
                for sl_ in sorted(eff_, key=lambda k: len(eff_[k])):
                    if len(eff_[sl_]) >= 12:
                        continue
                    # never dilute a slot that carries a T5, RELIC or locked model
                    if any(ARMS_OF.get(t_) in ("T5", "RELIC") or t_ in LOCK_GEAR for t_ in eff_[sl_]):
                        continue
                    cands_ = [x for x in band_pool[want_band].get(sl_, ()) if x["sid"] not in eff_[sl_] and race_ok(x["sid"], rcs, exp_)]
                    if not cands_:
                        continue
                    x = p_rng.choice(cands_)
                    ssum = max(100, sum(v[1] for v in eff_[sl_].values()))
                    w_ = max(25, int(math_ceil(ssum * 0.14)))
                    eff_[sl_][x["sid"]] = [1, w_, 0, False]
                    _add_cl_variant(csid, fn_, x["sid"], w_)
                    cb_cache[csid] = _char_bands(csid, eff_)
                    s.report["profile_added"] += 1
                    return True
                return False

            shaped_any = False
            # --- T-009 step 4: civilians keep to their profile role ceiling; a slot no faction item may dominate ---
            CL = rules.get("clashes") or {}
            roles_cfg = PR.get("roles") or {}
            if CL.get("role_ceiling"):
                for csid in sorted(c_ for c_ in f_mult if c_ in elig):
                    rls = char_roles.get(csid) or {}
                    caps_ = [_sh_prof.arms_rank(roles_cfg[r_].get("max_arms")) for r_ in rls if r_ in roles_cfg and r_ in CL["role_ceiling"]]
                    if not rls or len(caps_) != len(rls) or None in caps_:
                        continue   # a character that also serves as guard, soldier or leader keeps its gear
                    for _ in range(8):
                        if not _lower_one(csid, (), max(caps_)):
                            break
                        shaped_any = True
                        s.report["clash_role_lowered"] += 1
            if CL.get("monotony_max") and sum(f_mult.values()) >= int(CL.get("monotony_min_npcs", 20)):
                own_ids = {x["sid"] for x in P_f["own"]} | {x["sid"] for org_ in (PR.get("makes") or []) for x in CAT_BY_ORIG.get(org_, ())}
                for _ in range(int(CL.get("monotony_rounds", 6))):
                    exp_ = collections.defaultdict(collections.Counter)   # slot -> expected worn count per item
                    for csid, m_ in f_mult.items():
                        for sl_, items_ in (eff_cache.get(csid) or _eff_clothing(csid)).items():
                            ssum_ = float(sum(v[1] for v in items_.values())) or 1.0
                            for t_, v in items_.items():
                                exp_[sl_][t_] += m_ * v[1] / ssum_
                    worst = None
                    for sl_, cnt_ in exp_.items():
                        tot_ = sum(cnt_.values())
                        if tot_ < int(CL.get("monotony_min_slot", 10)):
                            continue
                        t_, n_ = cnt_.most_common(1)[0]
                        if n_ / tot_ > float(CL["monotony_max"]) and (worst is None or n_ / tot_ > worst[0]):
                            worst = (n_ / tot_, sl_, t_)
                    if worst is None:
                        break
                    _, sl_, top_ = worst
                    band_top = BAND_OF.get(ARMS_OF.get(top_)) or "mid"
                    added_ = 0
                    wearers = sorted((c_ for c_ in f_mult if c_ in elig and top_ in (eff_cache.get(c_) or {}).get(sl_, {})), key=lambda c_: -f_mult[c_])
                    for csid in wearers[:60]:
                        eff_ = eff_cache[csid]
                        if len(eff_[sl_]) >= 12 or any(ARMS_OF.get(k_) in ("T5", "RELIC") or k_ in LOCK_GEAR for k_ in eff_[sl_]):
                            continue
                        rcs, exp2_ = elig[csid]
                        bands_ = [band_top] + [b_ for b_ in ("mid", "low", "high") if b_ != band_top]
                        cands_ = []
                        for b_ in bands_:
                            cands_ = [x for x in band_pool[b_].get(sl_, ()) if x["sid"] in own_ids and x["sid"] not in eff_[sl_] and race_ok(x["sid"], rcs, exp2_)]
                            if cands_:
                                break
                        if not cands_:
                            continue
                        x = p_rng.choice(cands_)
                        ssum_ = max(100, sum(v[1] for v in eff_[sl_].values()))
                        w_ = max(25, int(math_ceil(ssum_ * float(CL.get("monotony_weight", 0.6)))))
                        eff_[sl_][x["sid"]] = [1, w_, 0, False]
                        _add_cl_variant(csid, fn_, x["sid"], w_)
                        cb_cache[csid] = _char_bands(csid, eff_)
                        added_ += 1
                        shaped_any = True
                        s.report["clash_monotony_added"] += 1
                    if not added_:
                        s.report["clash_monotony_unresolved:" + fn_] += 1
                        break
            # Pass A: plain_share (T0-T1) for resident and traveller roles
            for rname, pt in sorted((PR.get("plain_share") or {}).items()):
                rmap = fac_role_mult[fn_].get(rname)
                if not rmap:
                    continue
                rcnt = _tot_bands(rmap)
                rtot = sum(rcnt.values())
                if rtot < 20 or rcnt["low"] / rtot >= pt:
                    continue
                r_elig = sorted((c for c in rmap if c in elig), key=lambda c: -rmap[c])
                for _ in range(40):
                    rcnt = _tot_bands(rmap)
                    rtot = sum(rcnt.values())
                    if not rtot or rcnt["low"] / rtot >= pt + 0.03:
                        break
                    moved = False
                    for csid in r_elig:
                        if _lower_one(csid, ("high",)):
                            moved = True; shaped_any = True
                            rcnt = _tot_bands(rmap); rtot = sum(rcnt.values())
                            if rtot and rcnt["low"] / rtot >= pt + 0.03:
                                break
                        if _add_one(csid, "low"):
                            moved = True; shaped_any = True
                            rcnt = _tot_bands(rmap); rtot = sum(rcnt.values())
                            if rtot and rcnt["low"] / rtot >= pt + 0.03:
                                break
                    if not moved:
                        break

            # Pass B: overall faction band shares (low, mid, high)
            fcnt = _tot_bands(f_mult)
            ftot = sum(fcnt.values())
            if ftot >= int(PROF_CFG.get("min_refs", 60)) and target_sh:
                f_elig = sorted((c for c in f_mult if c in elig), key=lambda c: -f_mult[c])
                plain_r = PR.get("plain_share") or {}
                for _ in range(40):
                    fcnt = _tot_bands(f_mult)
                    ftot = sum(fcnt.values())
                    if not ftot:
                        break
                    over = sorted([b_ for b_ in ("high", "mid", "low") if b_ in target_sh and fcnt[b_] / ftot > target_sh[b_] + margin],
                                  key=lambda b_: -(fcnt[b_] / ftot - target_sh[b_]))
                    under = sorted([b_ for b_ in ("low", "mid", "high") if b_ in target_sh and fcnt[b_] / ftot < target_sh[b_] - margin],
                                   key=lambda b_: -(target_sh[b_] - fcnt[b_] / ftot))
                    if not over and not under:
                        break
                    moved = False
                    for b_ in over:
                        for csid in f_elig:
                            if b_ == "low" and plain_floor.get(csid) and _low_share(csid) <= plain_floor[csid] + 0.02:
                                continue
                            if _lower_one(csid, (b_,)):
                                moved = True; shaped_any = True
                                fcnt = _tot_bands(f_mult); ftot = sum(fcnt.values())
                                if fcnt[b_] / ftot <= target_sh[b_] + margin * 0.5:
                                    break
                    for b_ in under:
                        ord_c = f_elig
                        if b_ == "high":
                            ord_c = sorted(f_elig, key=lambda c: (any(fac_role_mult[fn_][rn_].get(c) for rn_ in plain_r), -f_mult[c]))
                        elif b_ == "low":
                            ord_c = sorted(f_elig, key=lambda c: (not any(fac_role_mult[fn_][rn_].get(c) for rn_ in plain_r), -f_mult[c]))
                        for csid in ord_c:
                            if b_ != "low" and plain_floor.get(csid) and _low_share(csid) <= plain_floor[csid] + 0.02:
                                continue
                            if _add_one(csid, b_):
                                moved = True; shaped_any = True
                                fcnt = _tot_bands(f_mult); ftot = sum(fcnt.values())
                                if fcnt[b_] / ftot >= target_sh[b_] - margin * 0.5:
                                    break
                    if not moved:
                        break
            if shaped_any:
                s.report["profile_factions_shaped"] += 1

    # --- T-009 step 4: an item the catalog excludes (missing mesh or skeleton) is worn by nobody: its refs go from every character ---
    CLX = rules.get("clashes") or {}
    if PROF_ON and CLX.get("drop_excluded"):
        try:
            EXCL_ = {x["sid"] if isinstance(x, dict) else x for x in json.load(open(KMM_ROOT + r"\data\catalog_excluded.json", encoding="utf-8")).get("items", [])}
        except (OSError, ValueError):
            EXCL_ = set()
        rbs_ = {rec["sid"]: rec for rec in pending}
        for ch_ in sorted(ctx.all("CHARACTER"), key=lambda c_: c_.sid):
            for cat_ in ("clothing", "weapons", "crossbows", "backpack"):
                gone_ = [r.target for r in ch_.refs.get(cat_, []) if r.target in EXCL_ and (r.v0, r.v1, r.v2) != DELETED_REF]
                if not gone_:
                    continue
                rec_ = rbs_.get(ch_.sid)
                if rec_ is None:
                    rec_ = rbs_[ch_.sid] = {"sid": ch_.sid, "fac": char_fac.get(ch_.sid), "vals": {}, "refs": {}, "dels": {}, "unfit": set()}
                    pending.append(rec_)
                have_ = set(rec_["dels"].get(cat_, []))
                rec_["dels"].setdefault(cat_, []).extend(g_ for g_ in gone_ if g_ not in have_)
                s.report["clash_excluded_refs_dropped"] += len(gone_)
    # --- ADR 0007 P5: named characters of town-list squads (rules staff_cap.characters; not unique, not KMM_Elite) lose
    # clothing refs of arms T5 or RELIC (the place caps spared guards, soldiers and leaders; the save of 02.12 showed Onyx Fortress plates on gate guards and a
    # T5 Tagelmust on a police chief, both mod additions to vanilla and Tech Hunter characters). A slot left without a live option gets a stand-in of the
    # same slot group, same origin first, arms T4 at most; nothing is deleted from a character that is unique, and power armour stays with the pa_zone rules.
    SCX = rules.get("staff_cap") or {}
    if SCX.get("enabled"):
        _rk2 = {t_: i_ for i_, t_ in enumerate(["T0", "T1", "T2", "T3", "T4", "T5", "RELIC"])}
        _top = lambda sid_: (XCAT.get(sid_) or {}).get("arms") in ("T5", "RELIC")   # noqa: E731
        _recs2 = {rec_["sid"]: rec_ for rec_ in pending}
        _elite = SCX.get("skip_mod", "KMM_Elite.mod")
        _seen_c = set()
        for q_ in sorted(town_sq_set):
            sq_ = M.get(q_)
            if sq_ is None or sq_.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(q_) or ctx.origin.get(q_) == _elite:
                continue
            for c_ in ("leader", "squad", "squad2"):
                for r_ in sq_.refs.get(c_, []):
                    ch_ = M.get(r_.target)
                    if ch_ is None or ch_.type_name != "CHARACTER" or r_.target in _seen_c or not ctx.in_game(r_.target):
                        continue
                    _seen_c.add(r_.target)
                    if r_.target not in SCX.get("characters", ()):   # only the named records: a wider cut broke the gear guard, the world lock and Fix (02.12)
                        continue
                    if ch_.values.get("unique") is True or van_unique.get(r_.target):
                        continue
                    rec_ = _recs2.get(r_.target)
                    gone_ = set(rec_["dels"].get("clothing", [])) if rec_ else set()
                    bad_ = [x_ for x_ in ch_.refs.get("clothing", []) if x_.target in M and (x_.v0, x_.v1, x_.v2) != DELETED_REF and x_.target not in gone_ and _top(x_.target)]
                    adds_ = [x_ for x_ in (rec_["refs"].get("clothing", []) if rec_ else []) if _top(x_.target)]
                    if not bad_ and not adds_:
                        continue
                    if rec_ is None:
                        rec_ = _recs2[r_.target] = {"sid": r_.target, "fac": char_fac.get(r_.target), "vals": {}, "refs": {}, "dels": {}, "unfit": set()}
                        pending.append(rec_)
                    rec_["refs"]["clothing"] = [x_ for x_ in rec_["refs"].get("clothing", []) if not _top(x_.target)]
                    live_ = {x_.target: x_ for x_ in ch_.refs.get("clothing", []) if x_.target in M and (x_.v0, x_.v1, x_.v2) != DELETED_REF
                             and x_.target not in gone_ and not _top(x_.target)}
                    live_.update({x_.target: x_ for x_ in rec_["refs"]["clothing"]})
                    have_ = set(live_)
                    for x_ in bad_:
                        rec_["dels"].setdefault("clothing", []).append(x_.target)
                        s.report["staff_cap_cut"] += 1
                        grp_ = G.get(x_.target) or (XCAT.get(x_.target) or {}).get("group")
                        if x_.v1 <= 1 or any(G.get(k_) == grp_ and live_[k_].v1 > 1 for k_ in live_):
                            continue
                        org_ = (XCAT.get(x_.target) or {}).get("origin")
                        fn_ = char_fac.get(r_.target) or town_fac.get(q_)
                        try:
                            rc_ = race_set(ch_, fn_) if fn_ in facs or ch_.refs.get("race") else set()
                        except Exception:
                            rc_ = set()
                        st_ = [y_ for y_ in cat if y_["group"] == grp_ and y_["sid"] not in have_ and y_["sid"] not in LOCK and not _top(y_["sid"])
                               and _rk2.get(y_.get("arms"), 9) <= 4 and y_["origin"] not in ("imperial", "chaos", "xenos") and race_ok(y_["sid"], rc_, bool(ch_.refs.get("race")))]
                        st_.sort(key=lambda y_: (y_["origin"] != org_, abs(_rk2.get(y_.get("arms"), 9) - 4), y_["sid"]))
                        if st_:
                            nr_ = Ref(st_[0]["sid"], 1, x_.v1, 0)
                            rec_["refs"]["clothing"].append(nr_)
                            live_[nr_.target] = nr_
                            have_.add(nr_.target)
                            s.report["staff_cap_standin"] += 1
                        else:
                            s.report["staff_cap_no_standin"] += 1

    # --- T-009 step 6: weapon monotony. A faction of >= monotony_min_npcs members whose top melee weapon holds more than weapon_monotony_max of a role
    # (or of the whole faction) gets variants of weapons its own people already carry (any role), of its culture origin or of its profile origins;
    # never a foreign culture, WH weapons only for WH factions, nothing above T4 and nothing above the best weapon the character carries.
    WMX = float(CLX.get("weapon_monotony_max") or 0)
    if WMX:
        _rk = {t_: i_ for i_, t_ in enumerate(["T0", "T1", "T2", "T3", "T4", "T5", "RELIC"])}
        _arm = lambda sid_: _rk.get((XCAT.get(sid_) or {}).get("arms"), 9)   # noqa: E731
        _melee = set(WR["melee_cats"])
        _recs = {rec_["sid"]: rec_ for rec_ in pending}
        _wrng = random.Random(rules["seed"] + 913)
        _mk = {}
        for _pr in ((rules.get("profiles") or {}).get("cultures") or {}).values():
            for _f in _pr.get("factions", []):
                _mk[_f] = set(_pr.get("makes") or [])

        def _eff_w(csid_):
            ch_ = M.get(csid_)
            by_ = {}
            if ch_ is not None:
                for r_ in ch_.refs.get("weapons", []):
                    if r_.target in M and r_.v0 > 0 and (r_.v0, r_.v1, r_.v2) != DELETED_REF:
                        by_[r_.target] = r_
            rec_ = _recs.get(csid_)
            if rec_:
                for r_ in rec_["dels"].get("weapons", []):
                    by_.pop(r_, None)
                for r_ in rec_["refs"].get("weapons", []):
                    by_[r_.target] = r_
                for r_ in rec_.get("wrew", []):
                    if r_.v2:
                        by_[r_.target] = r_
                    else:
                        by_.pop(r_.target, None)
            return by_

        def _shares(chars_):   # {char: memberships} -> (top item, share, slots counted)
            tot_, n_ = collections.Counter(), 0.0
            for c_, m_ in chars_.items():
                sl_ = collections.defaultdict(list)
                for r_ in _eff_w(c_).values():
                    sl_[r_.v1].append(r_)
                for rs_ in sl_.values():
                    sm_ = float(sum((r_.v2 or 100) for r_ in rs_))
                    n_ += m_
                    for r_ in rs_:
                        tot_[r_.target] += m_ * (r_.v2 or 100) / sm_
            if n_ < int(CLX.get("monotony_min_slot", 10)):
                return None, 0.0, n_
            t_, v_ = tot_.most_common(1)[0]
            return t_, v_ / n_, n_

        def _cells(fn_):
            cells_ = {"ALL": dict(fac_char_mult[fn_])}
            for rl_, ch_ in fac_role_mult[fn_].items():
                cells_[rl_] = dict(ch_)
            return cells_
        _bad0 = _bad1 = 0
        for fn_ in sorted(fac_char_mult):
            if sum(fac_char_mult[fn_].values()) < int(CLX.get("monotony_min_npcs", 20)):
                continue
            allowed_ = {"culture:" + fn_} | _mk.get(fn_, set())
            carried_ = {r_ for c_ in fac_char_mult[fn_] for r_ in _eff_w(c_)}
            pool_ = [x for x in cat if x["type"] == "WEAPON" and x["group"] in _melee and x["sid"] not in LOCK and x["tier"] != "T5" and _arm(x["sid"]) <= 4
                     and (x["origin"] not in ("imperial", "chaos", "xenos") or fn_ in WH_NAMES)
                     and (x["sid"] in carried_ or x["origin"] in allowed_) and not (M[x["sid"]].refs.get("races") or M[x["sid"]].refs.get("races exclude"))]
            for rl_, chars_ in sorted(_cells(fn_).items()):
                t_, v_, n_ = _shares(chars_)
                if t_ is None or v_ <= WMX:
                    continue
                _bad0 += 1
                v0_ = v_
                for _ in range(4):
                    t_, v_, n_ = _shares(chars_)
                    if t_ is None or v_ <= WMX:
                        break
                    added_ = 0
                    for csid_ in sorted((c_ for c_ in chars_ if t_ in _eff_w(c_)), key=lambda c_: -chars_[c_])[:60]:
                        have_ = _eff_w(csid_)
                        best_ = max((_arm(k_) for k_ in have_), default=0)
                        cand_ = [x for x in pool_ if x["sid"] not in have_ and x["sid"] != t_ and _arm(x["sid"]) <= best_]
                        if not cand_:
                            continue
                        same_ = [x for x in cand_ if x["group"] == (XCAT.get(t_) or {}).get("group")]
                        x = _wrng.choice(same_ or cand_)
                        rec_ = _recs.get(csid_)
                        if rec_ is None:
                            rec_ = _recs[csid_] = {"sid": csid_, "fac": fn_, "vals": {}, "refs": {}, "dels": {}, "unfit": set()}
                            pending.append(rec_)
                        rec_["refs"].setdefault("weapons", []).append(Ref(x["sid"], 1, 0, WR["chance"]))
                        added_ += 1
                        s.report["weapon_mono_added"] += 1
                    if not added_:
                        s.report["weapon_mono_unresolved:%s:%s" % (fn_, rl_)] += 1
                        break
                t2_, v2_, _n = _shares(chars_)
                if v2_ > WMX:
                    _bad1 += 1
                s.report["weapon_mono_cell:%s:%s" % (fn_, rl_)] = "%.2f -> %.2f" % (v0_, v2_)
        s.report["weapon_mono_cells_over_before"] = _bad0
        s.report["weapon_mono_cells_over_after"] = _bad1

    for rec in pending:
        refs = {k: v for k, v in rec["refs"].items() if v}
        if rec.get("wrew"):
            refs["weapons"] = rec["wrew"] + refs.get("weapons", [])
        if rec.get("rew"):
            by_t = {r.target: r for r in refs.get("clothing", [])}
            for r in rec["rew"]:
                by_t[r.target] = r
            refs["clothing"] = list(by_t.values())
        if refs or rec["dels"] or rec["vals"]:
            s.change(rec["sid"], values=rec["vals"], set_refs=refs, del_refs=rec["dels"])
    for rec in pending_v:
        if rec["refs"]["clothing"]:
            s.add_refs(rec["sid"], "clothing", rec["refs"]["clothing"])
    for vsid, vref in vendor_clone:   # SLOTS: clones in the same shops as the sources
        s.add_refs(vsid, "clothing", [vref])
    import gear_balance
    gear_balance.apply(ctx, s, rules, _shared.arms_tier)   # rare heavy armour on ordinary guards

    # --- HAZARD LANDS (docs/ideas/hazard-lands.md): native squads of acid, gas and burning lands wear a piece against it ---
    HLR = rules.get("hazard_lands") or {}
    if HLR.get("enabled"):
        import _hazard
        wr_ = json.load(open(KMM_ROOT + r"\data\world_ref.json", encoding="utf-8"))
        hp_ = _hazard.Plan(ctx, wr_, cat, LG.culture_of, LG.gear_ok, s.mb.items, HLR)
        hch_, hrows_, hrep_ = hp_.adapt()
        s.hazard_changed = {c_["src"] for c_ in hch_.values() if not c_["copy"]}   # read by tools/test/test_hazard_lands.py
        s.hazard_copies = {k_: c_ for k_, c_ in hch_.items() if c_["copy"]}
        if hch_:
            import synergy
            hreg_ = synergy._Reg(s.mb.filename)   # sids of the copies: the registry of bar_caps (keys "haz:<land>:<sid>"), appended and saved
            hp_.apply(s, hch_, hrep_, hreg_)
            hreg_.save()
        for k_, v_ in hrep_.items():
            s.report["hazard_" + k_] = v_
        s.report["hazard_lands"] = len(hp_.N)

    # --- repeat statistics over the final issues (after budget trimming)
    fin, fin_w, fin_bp, fin_loot, fin_xb = (collections.Counter() for _ in range(5))
    for rec in pending + pending_v:
        for r in rec["refs"].get("clothing", []):
            if r.v1 != rules["bandit_relic"]["weight"]:
                fin[r.target] += 1
        for r in rec["refs"].get("weapons", []):
            fin_w[r.target] += 1
        for r in rec["refs"].get("crossbows", []):
            fin_xb[r.target] += 1
        for r in rec["refs"].get("backpack", []):
            fin_bp[r.target] += 1
        for r in rec["refs"].get("inventory", []):
            fin_loot[r.target] += 1
    nm = {x["sid"]: (x["name"], x["group"]) for x in cat}
    cl = sorted(fin.values())
    bkey = lambda k: BK.get(k, k)  # noqa: E731
    fin_g = collections.Counter()
    for k, v in fin.items():
        fin_g[bkey(k)] += v
    nm_g = lambda k: (nm[k][0] if k in nm else (nm[k[3:]][0] if k[3:] in nm else k)) if True else k  # noqa: E731
    ACPM = "Animation - Collection Pack"
    xmod = {x["sid"]: x.get("mod", "") for x in cat}
    acp_n = sum(v for k, v in fin.items() if ACPM in xmod.get(k, "") or k.endswith("-" + ACPM + ".mod"))
    n_ch = max(1, len(pending))
    has = lambda c: sum(1 for rec in pending if rec["refs"].get(c))  # noqa: E731
    cloaks = {k: v for k, v in fin.items() if k in nm and CLOAK.search(nm[k][0]) and nm[k][1] in ("armour:shirt", "armour:body")}
    stats_out = {"top10": [[nm.get(k, (k, "?"))[0], nm.get(k, (k, "?"))[1], v] for k, v in fin.most_common(10)],
                 "max": cl[-1] if cl else 0, "median": cl[len(cl) // 2] if cl else 0, "distinct": len(fin), "placements": sum(fin.values()),
                 "characters": len(pending), "characters_fallback": stat["fallback_chars"], "vendor_lists": len(pending_v),
                 "share_with_backpack": round(has("backpack") / n_ch, 3), "backpack_expected_share": round(stat["backpack_p_sum"] / 100 / n_ch, 3),
                 "backpack_distinct": len(fin_bp), "backpack_max": max(fin_bp.values(), default=0),
                 "share_with_extra_weapon": round(has("weapons") / n_ch, 3), "weapon_distinct": len(fin_w), "weapon_max": max(fin_w.values(), default=0),
                 "share_with_crossbow_options": round(has("crossbows") / n_ch, 3), "crossbow_distinct": len(fin_xb), "crossbow_max": max(fin_xb.values(), default=0),
                 "share_with_loot": round(has("inventory") / n_ch, 3), "loot_distinct": len(fin_loot), "loot_max": max(fin_loot.values(), default=0),
                 "cloaks_distinct": len(cloaks), "cloaks_max": max(cloaks.values(), default=0),
                 "gorillo_pelt_total": sum(v for k, v in fin.items() if k in nm and "gorillo pelt" in nm[k][0].lower()),
                 "slots_filled_empty": stat["slot_filled"],
                 "distinct_groups": len(fin_g), "acp_share": round(acp_n / max(1, sum(fin.values())), 4),
                 "top10_groups": [[nm_g(k), v] for k, v in fin_g.most_common(10)], "dedup_enabled": bool(BK),
                 "dedup_group_max": max((v for k, v in fin_g.items() if k in set(BK.values())), default=0)}
    json.dump(stats_out, open((KMM_ROOT + r"\data\wardrobe_repeat_stats.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k in ("max", "distinct", "share_with_backpack", "share_with_extra_weapon", "share_with_loot", "cloaks_max"):
        s.report["rs:" + k] = stats_out[k]

    # --- extra slots: items, NPC holders and shop lists per plugin slot (eyes, belt goggle row, neck, hands); counts go to the report and data/wardrobe_slots.json
    SLOT_NAMES = {4: "eyes", 11: "neck", 10: "hands", 14: "belt_goggles"}
    cg_ = {c_["sid"]: SX["enum"][c_["group"]] for c_ in CLONES}

    def slot_key(sid_):
        it_ = M.get(sid_)
        sl_ = cg_.get(sid_) if sid_ in cg_ else (it_.values.get("slot") if it_ is not None and it_.type_name == "ARMOUR" else None)
        if sl_ == 14:
            h_ = (it_.values.get(FOOT[1]) if it_ is not None else 2)
            return "belt_goggles" if h_ == 1 else None
        return SLOT_NAMES.get(sl_)
    sl_items, sl_chars, sl_shops = (collections.defaultdict(set) for _ in range(3))
    for it_ in ctx.all("ARMOUR"):
        if it_.sid not in ctx.removed and slot_key(it_.sid):
            sl_items[slot_key(it_.sid)].add(it_.sid)
    for sid_ in cg_:
        sl_items[slot_key(sid_)].add(sid_)
    for ch_ in ctx.all("CHARACTER"):
        for r_ in ch_.refs.get("clothing", []):
            if slot_key(r_.target):
                sl_chars[slot_key(r_.target)].add(ch_.sid)
    for rec in pending:
        for r_ in rec["refs"].get("clothing", []):
            if slot_key(r_.target):
                sl_chars[slot_key(r_.target)].add(rec["sid"])
    for vl_ in ctx.all("VENDOR_LIST"):
        for r_ in vl_.refs.get("clothing", []):
            if slot_key(r_.target):
                sl_shops[slot_key(r_.target)].add(vl_.sid)
    for rec in pending_v:
        for r_ in rec["refs"]["clothing"]:
            if slot_key(r_.target):
                sl_shops[slot_key(r_.target)].add(rec["sid"])
    for vsid_, vref_ in vendor_clone:
        if slot_key(vref_.target):
            sl_shops[slot_key(vref_.target)].add(vsid_)
    slot_rows = {n_: {"items": len(sl_items[n_]), "npc_holders": len(sl_chars[n_]), "shop_lists": len(sl_shops[n_])} for n_ in SLOT_NAMES.values()}
    for n_, row_ in slot_rows.items():
        for k_, v_ in row_.items():
            s.report[f"slot_count:{n_}:{k_}"] = v_
    json.dump({"_doc": "WARDROBE: extra plugin slots, items / NPC holders (characters wearing or given one) / shop lists, counted at build", "slots": slot_rows},
              open((KMM_ROOT + r"\data\wardrobe_slots.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # --- tiers ahead (data for the future conductor: switching by wealth) ------------------------
    for fn in facs:
        P = pools(fn)
        if not P["own"]:
            continue
        pa_fac = fn in CX["lore_hard"]["power_armor"]["factions"] or (PA_FAC_ALL[fn] and PA_FAC_N[fn] * 3 >= PA_FAC_ALL[fn])
        set_sl = set(CX["lore_hard"]["power_armor"].get("set_slots", ["armour:hat", "armour:body", "armour:legs", "armour:boots"]))
        if pa_fac:
            s.report["tiers_pa_factions"] += 1   # the conductor (try_gear) does not change their helmet/body/legs/boots - the set stays whole
        # 2026-11-13: paladins in power armour - the conductor try_gear took items from here, and here there was WH exotics (hundreds of helmets
        # of the Imperium on the Holy Nation). Exotics - only for WH factions; factions with a culture lock (savages/uniform) - only their style.
        LK = None
        for U in [CX["lore_hard"].get("savage") or {}] + CX["lore_hard"].get("uniforms", []):
            if fn in U.get("factions", []):
                LK = U
        def tier_ok(x):
            if x["sid"] in LOCK or (is_exotic(x) and fn not in WH_NAMES):
                s.report["tiers_exotic_blocked"] += 1
                return False
            if LK is not None:
                if re.search(LK.get("exclude_rx", "^$"), x["name"], re.I):
                    return False
                return bool(re.search(LK["name_rx"], x["name"], re.I)) or fn in x.get("worn_by", {})
            return True
        tiers_data[fn] = {t: {g: [x["sid"] for x in by_group(P["own"] + P["trade"], g, [t]) if tier_ok(x)][:40]
                              for g in slots if not (pa_fac and g in set_sl)} for t in TIERS}
    json.dump({"_doc": "WARDROBE: faction pools by tiers (own+trade), for the future switching by the conductor by wealth", "factions": tiers_data},
              open((KMM_ROOT + r"\data\wardrobe_tiers.json"), "w", encoding="utf-8"), ensure_ascii=False)
    s.report["factions_with_tiers"] = len(tiers_data)
    import medkits
    medkits.apply(ctx, s, rules)   # playtest 19.11: kits and first aid for patrols and guards of the big factions

    # --- BARE HANDS (synthesis B6 b, CB20): a template the lore already gives empty hands gets its unarmed level raised (never lowered);
    # NPC side only: the player's unlock levels are not touched; no weapon is added or taken away ---
    BH = rules.get("bare_hands") or {}
    if BH.get("enabled"):
        for ch_sid, want in sorted(BH.get("characters", {}).items()):
            ch = ctx.M.get(ch_sid)
            if ch is None or ch.type_name != "CHARACTER" or not ctx.in_game(ch_sid):
                s.report["bare_hands_missing"] += 1
                continue
            if ch.refs.get("weapons"):   # only a template with empty weapon slots counts as a bare-hand fighter
                s.report["bare_hands_armed_skipped"] += 1
                continue
            for st in [r.target for r in ch.refs.get("stats", [])]:
                if st in ctx.M and ctx.in_game(st):
                    users = [c for c in ctx.all("CHARACTER") if any(r.target == st for r in c.refs.get("stats", []))]
                    if all(not c.refs.get("weapons") for c in users) and s.raise_values(st, {"unarmed": F32(want)}):
                        s.report["bare_hands_stats_raised"] += 1
            if s.raise_values(ch_sid, {"unarmed stats": int(want)}):
                s.report["bare_hands_raised"] += 1
