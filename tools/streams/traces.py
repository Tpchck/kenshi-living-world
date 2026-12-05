"""TRACES stream (step 1 of the offline build): squad templates for visible traces of conductor events near the player.

Only NEW records (existing ones are unchanged -> no field overlaps):
- faction squads by gear tiers T0..T3 (a clone of the main fighter, clothing from the tier pool of data/wardrobe_tiers.json);
  KMM_Traces.lua spawns them in a batch in the tier of the faction current wealth (impoverishment/enrichment is visible at once, not by swapping items);
- faction refugees (T0 fighters without weapons, the AI of Drifter squad vagabonds) - from a fallen, starving or captured town;
- "plundered caravan" (a clone of a trading squad without a shop) - Lua kills it right after the spawn: bodies and pack animals on the road.
Clones do not inherit the "world state" of the sample: trace squads are spawned by Lua by the conductor model, the vanilla world condition (is an NPC alive) does not apply to them.
Exotics (WH/relic) - only for their own WH factions (2 % budget). The template map for Lua -> build/KMM_Conductor/traces.json."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
from paths import write_json  # noqa: E402  (T-015: whole-file JSON writes)
import collections
import json
import os
import random
import re
import zlib

import cyber
import kmod
import weapon_share
from kmod import Ref


def _pub(name):
    """Faction name as the squad label the player reads: no leading 'The' ('the The ...' in a sentence), no editor marks."""
    n = " ".join(str(name).replace("_", " ").replace('"', "").split())
    return n[4:] if n[:4].lower() == "the " and len(n) > 4 else n


def runtime_template_lists(out):
    """Template lists used by Traces and the shared Outlaws, Nemesis and Fates tier selectors."""
    tier_sids = sorted({sid for entry in (out.get("factions") or {}).values()
                        for sid in (entry.get("tiers") or {}).values() if sid})
    all_sids = set(tier_sids)
    for entry in (out.get("factions") or {}).values():
        all_sids.update(sid for sid in (entry.get("refugees"), entry.get("veteran")) if sid)
    for group in ("caravans", "live_caravans"):
        all_sids.update((out.get(group) or {}).values())
    all_sids.update(out.get("dead_caravan_sids") or [])
    all_sids.update((out.get("daemons") or {}).get("squads") or [])
    all_sids.update(out.get("elite_squads") or [])   # KMM_Elite squads (the elite stream asks for their variants)
    recruit = recruit_race_template() if "factions" in out else None
    if recruit:
        all_sids.add(recruit)
    return {
        "traces.json": sorted(all_sids),
        "outlaws.json": tier_sids,
        "nemesis": tier_sids,
        "fates": tier_sids,
    }


def recruit_race_template():
    """The squad template KMM_RecruitRace gives its direct platoon (the Lua default `tpl`); None when not found."""
    try:
        text = open(os.path.join(KMM_ROOT, "build", "KMM_Conductor", "scripts", "init", "KMM_RecruitRace.lua"),
                    encoding="utf-8").read()
    except OSError:
        return None
    m = re.search(r'^\s*tpl\s*=\s*"([^"]+)"', text, re.M)
    return m.group(1) if m else None


def validate_runtime_variants(out, variants):
    missing = {name: sorted(set(sids) - set(variants)) for name, sids in runtime_template_lists(out).items()}
    missing = {name: sids for name, sids in missing.items() if sids}
    if missing:
        detail = "; ".join(f"{name}: {', '.join(sids[:8])}" for name, sids in sorted(missing.items()))
        raise RuntimeError("runtime town gear variants missing: " + detail)


ROOT = KMM_ROOT
TIERS = ["T0", "T1", "T2", "T3"]
GEAR_CATS = ("clothing", "weapons", "crossbows")
MEMBER_CATS = ("leader", "squad", "squad2", "squad3", "choosefrom list")


ARMS_ORDER = ("T0", "T1", "T2", "T3", "T4", "T5", "RELIC")
NEUTRAL_ORIGINS = ("common", "selfmade")


def pick_replacement(catalog, usable, blocked, removed, taken):
    """The item that stands in for the cut `removed` (catalog dict sid -> item): same type and slot or weapon group, not above
    the cap (not in `blocked`), nearest in culture (same origin, then neutral origins, then any), then in style, then in arms tier
    (nearest not above the cut one, else nearest above), then by sid, so the choice is deterministic. None when nothing fits."""
    src = catalog.get(removed)
    if not src or not src.get("group"):
        return None
    src_arms = ARMS_ORDER.index(src["arms"]) if src.get("arms") in ARMS_ORDER else len(ARMS_ORDER)
    src_styles = set(src.get("styles") or [])
    best = None
    for sid, it in catalog.items():
        if sid in blocked or sid in taken or it.get("type") != src.get("type") or it.get("group") != src["group"] or not usable(sid):
            continue
        origin = it.get("origin")
        culture = 0 if origin == src.get("origin") else 1 if origin in NEUTRAL_ORIGINS else 2
        arms = ARMS_ORDER.index(it["arms"]) if it.get("arms") in ARMS_ORDER else len(ARMS_ORDER)
        gap = src_arms - arms
        key = (culture, -len(src_styles & set(it.get("styles") or [])), 0 if gap >= 0 else 1, abs(gap), sid)
        if best is None or key < best[0]:
            best = (key, sid)
    return best[1] if best else None


OFFWORLD_ORIGINS = ("imperial", "chaos", "xenos")


def _live_targets(rec, cat):
    return [r.target for r in rec.refs.get(cat, []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF] if rec is not None else []


def race_allows(item, races):
    """ARMOUR `races` (only these) and `races exclude` (never these) against the wearer's races (one sid, a list, or None = unknown,
    passes). A character with several race refs needs an item that every one of them can wear."""
    if not races or item is None:
        return True
    allowed, banned = _live_targets(item, "races"), _live_targets(item, "races exclude")
    return all(r not in banned and (not allowed or r in allowed) for r in ([races] if isinstance(races, str) else races))


def offworld_templates(get, sids, catalog, wh_templates=()):
    """-> {template sid: "faction" | "gear"}: runtime squad templates of off-world factions (WH layer: Astartes, Imperial remnants, Chaos,
    xenos). "faction": a template of a WH faction (`wh_templates`); "gear": the catalogued gear of all members together is at least half of
    imperial, chaos or xenos origin. They keep to remote zones (concept rule 6): no town variant, KMM_Traces does not send them into a
    civilised town."""
    out = {}
    for sid in sorted(sids):
        if sid in wh_templates:
            out[sid] = "faction"
            continue
        sq = get(sid)
        if sq is None:
            continue
        worn = []
        for cat in MEMBER_CATS:
            for member in _live_targets(sq, cat):
                ch = get(member)
                if ch is not None and ch.type_name == "CHARACTER":
                    worn += [catalog[t] for c in ("clothing", "weapons") for t in _live_targets(ch, c) if t in catalog]
        if worn and 2 * sum(1 for it in worn if it.get("origin") in OFFWORLD_ORIGINS) >= len(worn):
            out[sid] = "gear"
    return out


class Variants(dict):
    """template sid -> capped template sid; `.offworld` = {sid: reason} of the templates left as they are (see offworld_templates)."""
    offworld = {}


def runtime_town_variants(ctx, s, out, blocked, makers=None, maker_fallback=None, catalog=None, wh_templates=()):
    """Capped copies of the runtime templates. `blocked`: item sids above the bar cap; `makers`: WEAPON_MANUFACTURER
    sids above it (a character left with no maker gets `maker_fallback`, as bar_caps does); `catalog`: data/catalog.json items by
    sid, the source of replacements: a clothing slot or the weapon list left empty by the cut gets an item of the same
    slot or group within the cap (see pick_replacement)."""
    makers = makers or set()
    catalog = catalog or {}
    removed_in = getattr(ctx, "removed", ()) or ()
    usable = lambda sid: (sid in ctx.M or sid in s.mb.items) and sid not in removed_in and (
        not hasattr(ctx, "in_game") or ctx.in_game(sid))
    records = dict(s.mb.items)
    chars = {}
    squads = {}

    def get(sid):
        return records.get(sid) or ctx.M.get(sid)

    def replacements_for(refs, cat, cut, kept, race=None):
        """One stand-in per cut slot that the kept refs no longer cover (weapons: only when no weapon is left)."""
        live = [r for r in kept if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]
        have = {(catalog.get(r.target) or {}).get("group") for r in live}
        if cat == "weapons" and live:
            return []
        out_refs, taken = [], {r.target for r in live}
        for r in sorted((r for r in refs if r.target in cut), key=lambda r: r.target):
            grp = (catalog.get(r.target) or {}).get("group")
            if not grp or grp in have or (catalog.get(r.target) or {}).get("type") == "CONTAINER":
                continue
            pick = pick_replacement(catalog, lambda sid: usable(sid) and race_allows(get(sid), race), blocked, r.target, taken)
            if pick:
                have.add(grp)
                taken.add(pick)
                out_refs.append(Ref(pick, r.v0, r.v1, r.v2))
        return out_refs

    def cap_character(sid):
        if sid in chars:
            return chars[sid]
        src = get(sid)
        if src is None or src.type_name != "CHARACTER":
            chars[sid] = sid
            return sid
        bad = {cat: [r.target for r in src.refs.get(cat, [])
                     if (r.v0, r.v1, r.v2) != kmod.DELETED_REF and r.target in blocked]
               for cat in GEAR_CATS}
        bad["weapon level"] = [r.target for r in src.refs.get("weapon level", [])
                               if (r.v0, r.v1, r.v2) != kmod.DELETED_REF and r.target in makers]
        bad = {cat: targets for cat, targets in bad.items() if targets}
        if not bad:
            chars[sid] = sid
            return sid
        clone = s.new("CHARACTER", src.name, template=sid)
        for cat, targets in bad.items():
            kept = [Ref(r.target, r.v0, r.v1, r.v2) for r in src.refs.get(cat, [])
                    if (r.v0, r.v1, r.v2) == kmod.DELETED_REF or r.target not in targets]
            if cat in ("clothing", "weapons"):
                kept += replacements_for(src.refs.get(cat, []), cat, targets, kept, _live_targets(src, "race") or None)
            if cat == "weapons" and sid in getattr(ctx, "weapon_dealt", ()):
                live_ = lambda rs: [r for r in rs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]  # noqa: E731
                new_ = weapon_share.refill(live_(src.refs.get(cat, [])), live_(kept))
                kept = [new_.get(r.target, r) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF else r for r in kept]
            if cat == "weapon level" and maker_fallback and not any(
                    (r.v0, r.v1, r.v2) != kmod.DELETED_REF for r in kept):
                v0 = max([r.v0 for r in src.refs.get(cat, []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF] or [30])
                kept.append(Ref(maker_fallback, v0, 0, 0))
            clone.refs[cat] = kept
        records[clone.sid] = clone
        chars[sid] = clone.sid
        return clone.sid

    def cap_squad(sid):
        if sid in squads:
            return squads[sid]
        src = get(sid)
        if src is None or src.type_name not in ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE"):
            raise RuntimeError(f"runtime town gear: missing squad template {sid}")
        replacements = {}
        for cat in MEMBER_CATS:
            refs = src.refs.get(cat, [])
            updated = []
            changed = False
            for r in refs:
                target = get(r.target)
                replacement = cap_character(r.target) if target is not None and target.type_name == "CHARACTER" else r.target
                changed = changed or replacement != r.target
                updated.append(Ref(replacement, r.v0, r.v1, r.v2))
            if changed:
                replacements[cat] = updated
        if not replacements:
            squads[sid] = sid
            return sid
        clone = s.new(src.type_name, src.name, template=sid)
        clone.refs.update(replacements)
        records[clone.sid] = clone
        squads[sid] = clone.sid
        return clone.sid

    sources = sorted({sid for rows in runtime_template_lists(out).values() for sid in rows})
    away = offworld_templates(get, sources, catalog, wh_templates)
    variants = Variants({sid: (sid if sid in away else cap_squad(sid)) for sid in sources})
    variants.offworld = away
    validate_runtime_variants(out, variants)

    live_refs = lambda sid, cat: [r for r in get(sid).refs.get(cat, []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]
    for original, clone in sorted(chars.items()):
        for cat in ("clothing", "weapons"):
            if original != clone and live_refs(original, cat) and not live_refs(clone, cat):
                raise RuntimeError(f"runtime town gear: capped {clone} (of {original}) has no {cat} left and no replacement within the cap")

    for original, variant in variants.items():
        if original in away:
            continue
        squad = get(variant)
        if squad is None or squad.type_name not in ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE"):
            raise RuntimeError(f"runtime town gear: invalid capped template {original} -> {variant}")
        for cat in MEMBER_CATS:
            for member in squad.refs.get(cat, []):
                char = get(member.target)
                if char is None or char.type_name != "CHARACTER":
                    continue
                if any((r.v0, r.v1, r.v2) != kmod.DELETED_REF and r.target in blocked
                       for gear in GEAR_CATS for r in char.refs.get(gear, [])) or any(
                        (r.v0, r.v1, r.v2) != kmod.DELETED_REF and r.target in makers
                        for r in char.refs.get("weapon level", [])):
                    raise RuntimeError(f"runtime town gear: capped template {variant} still uses over-cap gear")
    return variants


def veteran_gates(ctx, s, rules, vet_bars, town_info):
    """T-003 (P3, one owner): veterans sit in a bar only where a real battle left them. Per bar town: an own
    WORLD_EVENT_STATE "KMM veterans in <town>", false by its data ("NPC is" and "NPC is NOT" of the same never-spawned
    NPC, as the own town-owner states of ws_own), true only through KMM_Native.ws_set from KMM_Veterans while the
    town's veteran pool is not empty (the pool follows the conductor's battle events, so only towns of town_info are in
    the gate map; the rest stay closed and are listed in the report as veteran_no_town_info); and a copy of the faction's
    veteran squad gated by that state ("world state", AND
    condition for the squad to spawn) in the town's "bar squads". The engine spawns the bar squad; the module only opens
    the gate. These records are made after every other record of the stream, so the older sids stay where they are.
    -> {town sid: state sid} for KMM_Veterans (traces.json "veteran_ws")."""
    vcfg = rules.get("veteran") or {}
    npc = vcfg.get("false_npc", "51751-Dialogue.mod")
    if not vet_bars:
        return {}
    if npc not in ctx.M or ctx.M[npc].type_name != "CHARACTER":
        raise KeyError(f"traces veteran: false_npc {npc} is not a CHARACTER")
    gates = {}
    skipped = set()
    for fname, vq_sid, t in vet_bars:
        ws = s.new("WORLD_EVENT_STATE", f"KMM veterans in {t.name}",
                   values={"notes": "KMM_Veterans gate: true only via KMM_Native.ws_set while the town keeps veterans",
                           "player involvement": False})
        ws.refs["NPC is"] = [Ref(npc, 1, 0, 0)]
        ws.refs["NPC is NOT"] = [Ref(npc, 1, 0, 0)]
        q = s.new("SQUAD_TEMPLATE", f"{_pub(fname)} veterans of {t.name}", template=vq_sid)
        q.refs["world state"] = [Ref(ws.sid, 1, 0, 0)]
        s.add_refs(t.sid, "bar squads", [Ref(q.sid, 1, vcfg["bar_chance"], 0)])
        if t.sid not in town_info:   # review S7: no conductor town -> no battle event fills its pool -> KMM_Veterans gets no gate
            skipped.add(f"{t.name} ({t.sid})")   # records and the bar entry stay (closed by data): the living stream picks its bar
            continue                             # towns by "bar squads", dropping them renames 4 installed KMM_Fix records
        gates[t.sid] = ws.sid
        s.report["veteran_bar_towns"] += 1
    s.report["veteran_no_town_info"] = sorted(skipped)
    return gates


def build(ctx, s, rules):
    M = ctx.M
    cond = __import__("conductor_data").load()
    tiers_data = json.load(open(os.path.join(ROOT, "data", "wardrobe_tiers.json"), encoding="utf-8"))["factions"]
    wr = _kp.expand_root(json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8")))
    cat = {x["sid"]: x for x in json.load(open(os.path.join(ROOT, wr["catalog"]) if not os.path.isabs(wr["catalog"]) else wr["catalog"], encoding="utf-8"))["items"]}
    wh_names = {n for v in wr["wh_origin_factions"].values() for n in v}
    base_tier = {r["faction"][1]: (r["base"], r["leader"]) for r in wr["factions"]}
    SVG = wr["context"]["lore_hard"].get("savage") or {}
    def sav_ban(sid):   # savages without helmets and metal (as in the wardrobe, rules wardrobe.json savage.ban_rx)
        nm = (M[sid].name if sid in M else "") or ""
        return bool(SVG.get("ban_rx")) and bool(re.search(SVG["ban_rx"], nm, re.I)) and not re.search(SVG.get("ban_keep_rx", "^$"), nm, re.I)

    def exotic(sid):
        x = cat.get(sid)
        return bool(x) and (x["origin"] in ("imperial", "chaos", "xenos") or (x["tier"] == "T3" and not x["origin"].startswith("culture:")))

    fac_of = lambda it: it.refs["faction"][0].target if it.refs.get("faction") and it.refs["faction"][0].target in M else None  # noqa: E731
    squads = collections.defaultdict(list)
    for sq in ctx.all("SQUAD_TEMPLATE"):
        f = fac_of(sq)
        if f:
            squads[f].append(sq)
    # wave 1 (18.11): veterans - by data. The template "KMM <faction> Veterans" goes into the "bar squads" of the faction towns where a bar already
    # exists (engine spawn instead of the KMM_Veterans runtime). Only towns and villages (TownType 2 TOWN, 3 VILLAGE; a veteran
    # settles in a town), without "(override)" variants, and only records that the game loads.
    bar_towns = collections.defaultdict(list)
    vt = set((rules.get("veteran") or {}).get("bar_town_types", [2, 3]))
    for t in ctx.all("TOWN"):
        f = fac_of(t)
        if f and t.refs.get("bar squads") and t.values.get("type", 2) in vt and "(override)" not in (t.name or "").lower():
            bar_towns[f].append(t)
    drifter = ctx.find(*rules["refugee_ai_from"])
    vet_bars = []   # (faction name, veteran squad sid, bar town): gated per town after every other record of the stream
    out = {"factions": {}, "caravans": {}, "dead_caravan_sids": [], "live_caravans": {}}
    rng_for = lambda key: random.Random(rules["seed"] + zlib.crc32(key.encode()))  # noqa: E731

    import lorefit   # T-010 step 6: folded stub factions own nothing; a real squad stands for a faction whose clones were the wrong creature
    folded = lorefit.folded_factions()
    real_squad = (lorefit.rules().get("traces") or {}).get("real_squad", {}) if lorefit.rules().get("enabled") else {}
    for fid, fd in sorted(cond["factions"].items()):
        if fd.get("player") or fid not in M:
            continue
        if fid in folded:
            s.report["folded_faction_skipped"] += 1
            continue
        if fid in real_squad:
            bt = base_tier.get(fd["name"], ("T0", "T1"))[0]
            out["factions"][fid] = {"name": fd["name"], "tiers": {bt: real_squad[fid]}, "base_tier": bt}
            s.report["real_squad_factions"] += 1
            continue
        # a fighting squad: not a shop and led or filled by someone (a one-leader squad is a squad: Sysus Bandits, Lost Oni, the Wolven Order)
        mil = [q for q in squads.get(fid, []) if not q.values.get("is trader") and (q.refs.get("squad") or q.refs.get("leader")) and ctx.in_game(q.sid)]
        if not mil:
            s.report["no_military_squad"] += 1
            continue
        members = collections.Counter()
        uniques = collections.Counter()
        for q in mil:
            for cat_name in ("leader", "squad", "squad2"):
                for r in q.refs.get(cat_name, []):
                    t = M.get(r.target)
                    if t is not None and t.type_name == "CHARACTER" and ctx.in_game(t.sid):
                        (uniques if t.values.get("unique") else members)[t.sid] += max(1, r.v1 or r.v0 or 1)
        if not members and uniques:   # only named leaders: the band is made of their clones, unnamed
            members = uniques
            s.report["unique_leader_band"] += 1
        if not members:
            s.report["no_soldier"] += 1
            continue
        soldier = M[sorted(members.items(), key=lambda x: (-x[1], x[0]))[0][0]]
        main_sq = sorted(mil, key=lambda q: (-sum(r.v1 or r.v0 or 1 for r in q.refs.get("squad", [])), q.sid))[0]
        pools = tiers_data.get(fd["name"], {})
        allow_exotic = fd["name"] in wh_names
        rng = rng_for(fid)
        entry = {"name": fd["name"], "tiers": {}, "base_tier": base_tier.get(fd["name"], ("T0", "T1"))[0]}
        for t in TIERS:
            slots = pools.get(t) or {}
            clothing = []
            loot_n = 0 if t in ("T2", "T3") else 1   # savages: helmet/metal - only looting of the older tiers (faction growth), at most one item
            for g, lst in sorted(slots.items()):
                lst = [x for x in lst if x in M and ctx.in_game(x) and (allow_exotic or not exotic(x))]
                if fd["name"] in SVG.get("factions", []):
                    ok_ = [x for x in lst if not sav_ban(x)]
                    if loot_n < 1 and len(ok_) < len(lst) and rng.random() < 0.5:
                        lst = [x for x in lst if sav_ban(x)][:1] or ok_; loot_n += 1 if lst and sav_ban(lst[0]) else 0
                    else:
                        lst = ok_
                if lst:
                    for x in rng.sample(lst, min(2, len(lst))):
                        clothing.append(Ref(x, 1, 50, 0))
            if len(clothing) < 4:   # the tier pool is empty - no tier is made (Lua takes the nearest)
                continue
            ch = s.new("CHARACTER", soldier.name, template=soldier.sid)   # the name is visible to the player: no service marks (the tier is in the sid/report)
            if soldier.values.get("unique"):
                ch.values["unique"] = False   # a band of copies: no second named one
            ch.refs["clothing"] = clothing
            q = s.new("SQUAD_TEMPLATE", f"{_pub(fd['name'])} band", template=main_sq.sid)
            for k in ("leader", "squad", "squad2", "squad3", "vendors", "special", "world state"):   # world state: condition of the vanilla sample squad does not apply to the conductor trace
                q.refs.pop(k, None)
            q.refs["leader"] = [Ref(ch.sid, 1, 0, 0)]
            q.refs["squad"] = [Ref(ch.sid, rules["tier_squad"][0], rules["tier_squad"][1], 0)]
            entry["tiers"][t] = q.sid
            s.report["tier_squads"] += 1
        if not entry["tiers"]:   # clothing pools are empty: take real military squads of the faction (no clones), quantiles by size -> T0..T3
            ranked = sorted(mil, key=lambda q: (sum(r.v1 or r.v0 or 1 for r in q.refs.get("squad", [])), q.sid))
            if len(ranked) == 1:
                entry["tiers"][entry["base_tier"]] = ranked[0].sid
            else:
                for i, t in enumerate(TIERS):
                    entry["tiers"][t] = ranked[round(i * (len(ranked) - 1) / (len(TIERS) - 1))].sid
            s.report["tier_real_squads"] += len(entry["tiers"])
            s.report["tier_fallback_factions"] += 1
        # refugees: T0 fighters without weapons, the AI of vagabonds
        t0 = pools.get("T0") or {}
        cl = []
        for g, lst in sorted(t0.items()):
            lst = [x for x in lst if x in M and ctx.in_game(x) and not exotic(x)]
            if lst:
                cl.append(Ref(rng.choice(lst), 1, 70, 0))
        rch = s.new("CHARACTER", soldier.name, template=soldier.sid)
        rch.refs["weapons"] = []
        rch.refs.pop("crossbows", None)
        if cl:
            rch.refs["clothing"] = cl
        rq = s.new("SQUAD_TEMPLATE", f"{_pub(fd['name'])} refugees", template=drifter.sid)
        rq.refs = {k: v for k, v in rq.refs.items() if k in ("AI packages",)}
        rq.refs["faction"] = [Ref(fid)]
        rq.refs["leader"] = [Ref(rch.sid, 1, 0, 0)]
        rq.refs["squad"] = [Ref(rch.sid, rules["refugees"][0], rules["refugees"][1], 0)]
        entry["refugees"] = rq.sid
        s.report["refugee_squads"] += 1
        # cripple veterans (vanilla: CHARACTER."starting health" = LOCATIONAL_DAMAGE, val0 in percent -100..100, < -100 = amputation)
        vcfg = rules.get("veteran")
        if vcfg:
            vrng = rng_for(fid + "|vet")
            vcl = []
            for tn in ("T1", "T0"):
                for g, lst in sorted((pools.get(tn) or {}).items()):
                    lst = [x for x in lst if x in M and ctx.in_game(x) and (allow_exotic or not exotic(x)) and not (fd["name"] in SVG.get("factions", []) and sav_ban(x))]
                    if lst:
                        vcl.append(Ref(vrng.choice(lst), 1, 50, 0))
                if len(vcl) >= 4:
                    break
            vch = []
            variants = vcfg["variants"]
            single = bool(vcfg.get("single_rx")) and re.search(vcfg["single_rx"], soldier.name or "", re.I)   # T-010 step 6: one Terminator, not three alike
            if single:
                variants = variants[:1]
                s.report["veteran_single"] += 1
            for label, limbs in variants:
                c = s.new("CHARACTER", soldier.name, template=soldier.sid)
                if vcl:
                    c.refs["clothing"] = list(vcl)
                sh = [r for r in c.refs.get("starting health", []) if r.target not in {vcfg["limbs"][k] for k, _ in limbs}]
                for k, val in limbs:
                    sh.append(Ref(vcfg["limbs"][k], val, 100, 0))
                c.refs["starting health"] = sh
                if label in vcfg.get("metal_variants", []) and not single:   # A09: metal where his side wears it, else the stump
                    cyber.returned_limbs(ctx, s, c, fd["name"], "town_veterans", f"{fid}:{label}",
                                         only_slot=cyber.SLOTS[0])   # the left arm of the "one-armed" variant
                vch.append(c)
            vq = s.new("SQUAD_TEMPLATE", f"{_pub(fd['name'])} veterans", template=main_sq.sid)
            for k in ("leader", "squad", "squad2", "squad3", "vendors", "special", "world state"):
                vq.refs.pop(k, None)
            vq.refs["leader"] = [Ref(vch[0].sid, 1, 0, 0)]
            if single:
                vq.refs.pop("squad", None)
            else:
                vq.refs["squad"] = [Ref(c.sid, 1, 1, 0) for c in vch]
            entry["veteran"] = vq.sid
            s.report["veteran_squads"] += 1
            if vcfg.get("bar_chance"):   # T-003: the town's own gated copy goes into its bar (records made after the loop)
                for t in sorted(bar_towns.get(fid, []), key=lambda x: x.sid):
                    vet_bars.append((fd["name"], vq.sid, t))
        if entry["tiers"] or entry.get("refugees"):
            out["factions"][fid] = entry
        # plundered caravan: a trading squad of the faction without a shop
        tr = sorted([q for q in squads.get(fid, []) if q.values.get("is trader") and q.refs.get("squad") and ctx.in_game(q.sid)], key=lambda q: q.sid)
        if tr:   # a live trading squad of the faction (an existing template, not a clone) - a trade route on the road (KMM_Traces: trade_for)
            out["live_caravans"][fid] = tr[0].sid
        if tr and len(out["caravans"]) < rules["max_caravans"]:
            dq = s.new("SQUAD_TEMPLATE", f"Ruined caravan of {_pub(fd['name'])}", template=tr[0].sid, values={"is trader": False})
            dq.refs.pop("vendors", None)
            dq.refs.pop("world state", None)
            out["caravans"][fid] = dq.sid
            out["dead_caravan_sids"].append(dq.sid)
            s.report["caravans"] += 1
    s.report["factions"] = len(out["factions"])
    # Chaos demons (Chaos Demons): only breakthroughs in crisis powers (KMM_Traces, event chaos_incursion)
    dm = [q for q in ctx.all("SQUAD_TEMPLATE") if ctx.origin.get(q.sid) == rules.get("daemon_mod", "ChaosDaemonsStandalone.mod")]
    if dm:
        dfac = next((fac_of(q) for q in dm if fac_of(q)), None)
        out["daemons"] = {"faction": dfac, "squads": sorted(q.sid for q in dm if fac_of(q) == dfac)}
        s.report["daemon_squads"] = len(out["daemons"]["squads"])
    out["veteran_ws"] = veteran_gates(ctx, s, rules, vet_bars, cond.get("town_info", {}))
    out["item_tiers"] = {sid: TIERS.index(x["tier"]) for sid, x in cat.items() if x.get("tier") in TIERS}   # for KMM_Self: gear tier of the opponent
    import bar_caps   # T-006: runtime squads use a capped template in town and loot stays under the bar cap
    PC = bar_caps.rules()
    if not PC.get("enabled"):
        raise RuntimeError("runtime town gear caps are disabled")
    over = bar_caps.over_items(ctx, PC["bar"])
    wh_tpl = set((out.get("daemons") or {}).get("squads") or [])   # off-world: templates of the WH factions and the Chaos daemons
    for fid, entry in out["factions"].items():
        if entry["name"] in wh_names:
            wh_tpl.update(x for x in [*entry["tiers"].values(), entry.get("refugees"), entry.get("veteran"),
                                      out["caravans"].get(fid), out["live_caravans"].get(fid)] if x)
    town_templates = runtime_town_variants(ctx, s, out, over, bar_caps.maker_over(PC["bar"]), PC["bar"].get("max_maker"), cat, wh_tpl)
    away = town_templates.offworld
    out["place_cap"] = {"over": sorted(over), "town_radius": PC["town_radius"], "templates": dict(town_templates), "offworld": sorted(away)}
    s.report["runtime_offworld_templates"] = len(away)
    s.report["runtime_offworld_by_faction"] = sum(1 for why in away.values() if why == "faction")
    s.report["runtime_offworld_by_gear"] = sum(1 for why in away.values() if why == "gear")
    s.report["runtime_offworld_gear_in_normal_faction"] = sorted(   # a tier template of a non-WH faction in by gear: check its gear or its WH status
        f"{entry['name']}:{sid}" for entry in out["factions"].values() if entry["name"] not in wh_names
        for sid in [*entry["tiers"].values(), entry.get("refugees"), entry.get("veteran")] if away.get(sid) == "gear")
    s.report["place_cap_over"] = len(over)
    s.report["runtime_town_templates"] = len(town_templates)
    s.report["runtime_town_templates_cloned"] = sum(1 for sid, town_sid in town_templates.items() if sid != town_sid)
    # One owner of a squad's cats: a template that carries a data purse (vendor money, inherited from the model squad) is skipped by
    # the runtime wallet of KMM_Traces (out["purse"], read as TR.purse).
    cand = set(runtime_template_lists(out)["traces.json"]) | set(town_templates.values())
    def _has_purse(sid):
        it = s.mb.items.get(sid) or ctx.M.get(sid)
        return bool(it is not None and (it.values.get("vendor money") or 0) > 0)
    out["purse"] = sorted(sid for sid in cand if _has_purse(sid))
    s.report["purse_templates"] = len(out["purse"])
    # Land mask of the heightmap (rules/land_mask.json, tools/land_mask.py): KMM_Traces ring_gen and line_gen reject sea points.
    lm_path = os.path.join(ROOT, "rules", "land_mask.json")
    if os.path.exists(lm_path):
        with open(lm_path, encoding="utf-8") as fh:
            lm = json.load(fh)
        out["land"] = {k: lm[k] for k in ("cell", "origin", "n", "rows")}
        s.report["land_mask_cells"] = lm.get("land_cells", 0)
    else:
        s.report["land_mask_missing"] = 1
    dst = os.path.join(ROOT, "build", "KMM_Conductor", "traces.json")
    write_json(dst, out, ensure_ascii=False)
