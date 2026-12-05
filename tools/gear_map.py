r"""Gear map (T-006 step 2, ADR 0004): who wears what where. Read only.

faction x role x place -> worn refs per arms tier (T0..T5 | RELIC, data/catalog.json `arms`; "none" = item outside the
catalog, e.g. KMM-made), power armour refs, RELIC refs, characters. A worn ref is a clothing/weapons/crossbows ref of a
CHARACTER with a chance at least gear_guard min_chance.worn (tools/gear_reach.py rules), counted once per squad membership.

Places (where the squad is spawned; a squad listed in several places counts in each):
  town      TOWN residents / default resident / roaming squads / bar squads of a placed town (tools/gear_reach.placed_towns),
            FACTION bar squads
  road      homeless spawns of a biome holding a civilized town (pa_zone zones), ROAD spawns
  remote    homeless spawns of the other BIOME_GROUP records (pa_zone remote biomes)
  wastes    homeless spawns of BIOMES records, BUILDING spawns (ruins, nests)
  campaign  FACTION_CAMPAIGN squads to use, SINGLE_DIPLOMATIC_ASSAULT main squad, campaign special leaders
  other     unique squads and characters no list spawns (vanilla scripts, dialogue)
Housemates, slaves, prisoners and choose-from lists inherit the place of the squad that lists them.
Roles, first match wins (rules/streams/wardrobe.json gear_map):
  staff:barman | staff:surgeon | staff:shopkeeper   town squad with a shop AI package or a staff name (surgeon, then barman)
  bar        squad in a TOWN/FACTION bar squads list, or in a town list with AI package 14499-gamedata.base (hang out in a bar)
  unique     member of an UNIQUE_SQUAD_TEMPLATE or a CHARACTER flagged unique
  elite      squad or character of KMM_Elite.mod
  guard      _shared.is_guard (town guard AI packages, rules/streams/atlas.json stronghold)
  soldier    squad AI package of gear_map.soldier_ai_rx (patrols, military, assault, occupy)
  leader     the "leader" member of any other squad
  traveller  trader squad or AI package of gear_map.traveller_ai_rx outside a town
  remote     any other member of a squad in a remote place
  resident   the rest

    python -I -X utf8 tools\gear_map.py          build/gear_map.json for the current build (build/KMM_*.mod applied)
    python -I -X utf8 tools\gear_map.py --base   the same, also written as data/gear_map_base.json (the "as is" base)
kmm_build calls build_map(ctx) after the streams, writes build/gear_map.json, puts summary() into build/kmm_build_report.json
and fails on check(): a vanilla model above T4 (calibration: vanilla models per slot and arms tier, in the map as well).
The map also counts worn refs to catalog-excluded items (data/catalog_excluded.json); removing them is T-009 step 4.
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import json
import os
import re
import sys
import types

ROOT = KMM_ROOT
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
import kmod  # noqa: E402

OUT = os.path.join(ROOT, "build", "gear_map.json")
BASE = os.path.join(ROOT, "data", "gear_map_base.json")
BUCKETS = ("T0", "T1", "T2", "T3", "T4", "T5", "RELIC", "none")
LISTS = {"TOWN": (("residents", "town"), ("default resident", "town"), ("roaming squads", "town"), ("bar squads", "town")),
         "ROAD": (("spawns", "road"),), "BUILDING": (("spawns", "wastes"), ("squad", "wastes")),
         "FACTION_CAMPAIGN": (("squads to use", "campaign"),), "SINGLE_DIPLOMATIC_ASSAULT": (("main squad", "campaign"),)}
SQUAD_NEXT = ("housemates", "slaves", "prisoners", "choosefrom list")
MEMBERS = ("leader", "squad", "squad2", "squad3", "choosefrom list")
SQ_TYPES = ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE")
BAR_AI = "14499-gamedata.base"
MAXI = 2147483647


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def rules():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8"))["gear_map"]


def _world(ctx):
    """pa_zone's view of the world (zones, power armour test) without a stream of its own."""
    import pa_zone
    s = types.SimpleNamespace(mb=types.SimpleNamespace(items={}))
    return pa_zone.World(ctx, s, pa_zone.load_rules())


def view(ctx):
    """The world in game load order: the base, the late world mods (Reactive World), then the KMM mods (ctx.kmm_mods, set
    by kmm_build after the streams). ctx.M already holds base + KMM; the late mods go over it and the KMM edits are applied
    again, so a KMM deletion of a late ref stays deleted. Cached per build on the context."""
    F = getattr(ctx, "_gm_view", None)
    if F is None or getattr(ctx, "_gm_view_n", None) != len(ctx.M):
        F = dict(ctx.M)
        layers = list(getattr(ctx, "late", [])) + [(None, m) for m in getattr(ctx, "kmm_mods", [])]
        for _, m in layers:
            for it in m.items:
                if it.sid in F and F[it.sid] is ctx.M.get(it.sid):
                    F[it.sid] = kmod._copy(F[it.sid])
            kmod.apply(F, m, removed=False)
        ghost = getattr(ctx, "ghost", set())
        F = {sid: it for sid, it in F.items() if sid not in ghost}   # view-only mods are not in the game
        ctx._gm_view, ctx._gm_view_n = F, len(ctx.M)
    return F


def _all(ctx, M, tname):
    return [it for it in M.values() if it.type_name == tname and ctx.in_game(it.sid)]


def squad_places(ctx, W):
    """-> ({squad sid: {place}}, {squad sid: faction hint}, {bar squad sid}). Only spawned records, deleted refs skipped."""
    import gear_reach
    M = view(ctx)
    GR = rules()
    towns = gear_reach.placed_towns(ctx)
    _, cb, remote, _ = W.zones()
    remote = set(remote)
    places, hint, bar = collections.defaultdict(set), {}, set()

    def sq(sid):
        it = M.get(sid)
        return it is not None and it.type_name in SQ_TYPES and ctx.in_game(sid)

    def put(sid, place, fac=None):
        if sq(sid):
            places[sid].add(place)
            if fac and sid not in hint:
                hint[sid] = fac
    for tname, cats in LISTS.items():
        for it in _all(ctx, M, tname):
            if tname == "TOWN" and (it.sid not in towns or it.values.get("REMOVED") is True):
                continue
            fac = next((r.target for r in _live(it.refs.get("faction", []))), None) if tname == "TOWN" else None
            for cat, place in cats:
                for r in _live(it.refs.get(cat, [])):
                    pl = place
                    if tname == "BUILDING" and sq(r.target) and bool(squad_kind(M.get, M[r.target], False, True, GR)):
                        pl = "town"   # a shop or bar staff squad spawned by a sign building: the building stands in a town
                    put(r.target, pl, fac)
                    if cat == "bar squads" and sq(r.target):
                        bar.add(r.target)
    for f in _all(ctx, M, "FACTION"):
        for cat in ("residents", "default resident", "roaming squads"):
            for r in _live(f.refs.get(cat, [])):
                put(r.target, "town", f.sid)
        for r in _live(f.refs.get("bar squads", [])):
            put(r.target, "town", f.sid)
            if sq(r.target):
                bar.add(r.target)
    for tname in ("BIOME_GROUP", "BIOMES"):
        for b in _all(ctx, M, tname):
            place = "wastes" if tname == "BIOMES" else "road" if b.sid in cb else "remote" if b.sid in remote else "wastes"
            for r in _live(b.refs.get("homeless spawns", [])):
                if 0 < r.v0 < MAXI:
                    put(r.target, place)
    todo = list(places)
    while todo:
        q = todo.pop()
        for cat in SQUAD_NEXT:
            for r in _live(M[q].refs.get(cat, [])):
                if sq(r.target) and not places[q] <= places[r.target]:
                    places[r.target] |= places[q]
                    hint.setdefault(r.target, hint.get(q))
                    todo.append(r.target)
    for u in _all(ctx, M, "UNIQUE_SQUAD_TEMPLATE"):
        if u.sid not in places:
            places[u.sid].add("other")
    return places, hint, bar


_RX = {}


def squad_kind(get, sq, in_bar_list, in_town, R):
    """Capped kind of a squad (shared with tools/streams/bar_caps.py): "staff:surgeon|barman|shopkeeper" for a town squad
    with a shop AI package or a staff name, "bar" for a squad in a bar list, or in a town list with AI package 14499, else None."""
    key = tuple(R[k] for k in ("staff_ai_rx", "staff_name_rx", "barman_rx", "surgeon_rx"))
    rx = _RX.get(key)
    if rx is None:
        rx = _RX[key] = tuple(re.compile(x, re.I) for x in key)
    staff_ai, staff_nm, barman, surgeon = rx
    ai = _live(sq.refs.get("AI packages", []))
    names = [(get(r.target).name or "") for r in ai if get(r.target) is not None]
    title = sq.name or ""
    if in_town and (any(staff_ai.search(a) for a in names) or staff_nm.search(title)):
        return "staff:surgeon" if surgeon.search(title) else "staff:barman" if barman.search(title) else "staff:shopkeeper"
    if in_bar_list or (in_town and any(r.target == BAR_AI for r in ai)):   # a bar AI package sits in the bar of its town
        return "bar"
    return None


def build_map(ctx):
    """-> gear map dict (cells sorted by faction, role, place)."""
    import _shared
    import gear_reach
    R = rules()
    M = view(ctx)
    W = _world(ctx)
    places, hint, bar = squad_places(ctx, W)
    mc = gear_reach.min_chance()["worn"]
    soldier, travel = re.compile(R["soldier_ai_rx"], re.I), re.compile(R["traveller_ai_rx"], re.I)
    elite_mod = R.get("elite_mod", "KMM_Elite.mod")
    fname = lambda sid: (M[sid].name if sid in M else sid) or sid  # noqa: E731
    worn_cache = {}

    def worn(ch):
        """[(item sid, bucket, power armour)] of the character's worn refs."""
        if ch in worn_cache:
            return worn_cache[ch]
        it = M[ch]
        out = []
        cl = [r for r in _live(it.refs.get("clothing", [])) if r.target in M and r.v0 > 0 and r.v1 > 0]
        slot = collections.Counter()
        for r in cl:
            slot[M[r.target].values.get("slot")] += r.v1
        picked = [r.target for r in cl if r.v1 / max(100.0, slot[M[r.target].values.get("slot")]) >= mc]
        for cat in ("weapons", "crossbows"):
            ch_ = (lambda r: r.v1) if cat == "crossbows" else (lambda r: r.v2)      # crossbows: v1 is the chance (fcs.def)
            wp = [r for r in _live(it.refs.get(cat, [])) if r.target in M and r.v0 > 0 and ch_(r) > 0]
            ws = collections.Counter()
            for r in wp:
                ws[0 if cat == "crossbows" else r.v1] += ch_(r)
            picked += [r.target for r in wp if ch_(r) / max(100.0, ws[0 if cat == "crossbows" else r.v1]) >= mc]
        for g in picked:
            t = _shared.arms_tier(g) or "none"
            out.append((g, t, bool(W.pa_item(g))))
        worn_cache[ch] = out
        return out

    def ai_names(q):
        return [(M[r.target].name or "") for r in _live(q.refs.get("AI packages", [])) if r.target in M]

    excl = {x["sid"] for x in json.load(open(os.path.join(ROOT, "data", "catalog_excluded.json"), encoding="utf-8"))["items"]}
    excl_worn = collections.Counter()
    import cyber   # T-014 step 2: share of characters with robotic limbs per culture and warband group
    import loot_groups
    CY = cyber.rules()
    fac_group = {f: g for g, G in sorted(((CY.get("warbands") or {}).get("groups") or {}).items()) for f in G["factions"]}
    limb_tbl = loot_groups.table()
    limb_cache = {}
    limb_rows = collections.defaultdict(lambda: [0, 0.0, 0])   # label -> [memberships, sum of limb chance, characters with a limb list]
    import bar_caps   # T-006 step 3: bar and staff memberships above the place cap (any live ref, any chance)
    PC = bar_caps.rules()
    kinds = (("bar", "bar"), ("staff", "town_staff"), ("resident", "town_resident"))
    over = {k: bar_caps.over_items(ctx, PC[c]) for k, c in kinds} if PC.get("enabled") else {}
    mk_over = {k: bar_caps.maker_over(PC[c]) for k, c in kinds} if PC.get("enabled") else {}
    viol = []
    cells = {}
    for q, pls in sorted(places.items()):
        sq = M[q]
        fr = _live(sq.refs.get("faction", []))
        fac = fname(fr[0].target) if fr else (fname(hint[q]) if hint.get(q) else "none")
        ais = ai_names(sq)
        in_town = "town" in pls
        trader = bool(sq.values.get("is trader"))
        sk = squad_kind(M.get, sq, q in bar, in_town, R)
        staff = sk if sk and sk.startswith("staff:") else None
        is_bar = sk == "bar"
        guard = _shared.is_guard(ctx, sq)
        sold = any(soldier.search(a) for a in ais)
        trav = trader or any(travel.search(a) for a in ais)
        uniq_sq = sq.type_name == "UNIQUE_SQUAD_TEMPLATE"
        elite_sq = ctx.origin.get(q, "") == elite_mod or q.endswith("-" + elite_mod)
        for cat in MEMBERS:
            for r in _live(sq.refs.get(cat, [])):
                ch = r.target
                if ch not in M or M[ch].type_name != "CHARACTER" or not ctx.in_game(ch):
                    continue
                c = M[ch]
                if staff:
                    role = staff
                elif is_bar:
                    role = "bar"
                elif uniq_sq or c.values.get("unique") is True:
                    role = "unique"
                elif elite_sq or ch.endswith("-" + elite_mod):
                    role = "elite"
                elif guard:
                    role = "guard"
                elif sold:
                    role = "soldier"
                elif cat == "leader":
                    role = "leader"
                elif trav and not in_town:
                    role = "traveller"
                elif "remote" in pls:
                    role = "remote"
                else:
                    role = "resident"
                gear = worn(ch)
                if ch not in limb_cache:
                    limb_cache[ch] = cyber.limb_p(c, M)
                lp = limb_cache[ch]
                for lab in ("culture:" + (loot_groups.culture_of(fac, limb_tbl) or "-"), "group:" + (fac_group.get(fac) or "-")):
                    row = limb_rows[lab]
                    row[0] += 1
                    row[1] += lp
                    row[2] += 1 if lp > 0 else 0
                kind = ("bar" if role == "bar" else "staff" if role.startswith("staff:") else
                        "resident" if role == "resident" and "town" in pls else None)
                if kind and over:
                    v = [M[r.target].name or r.target for cat in ("clothing", "weapons", "crossbows") for r in _live(c.refs.get(cat, []))
                         if r.target in over[kind] and r.target in M]
                    v += ["maker " + (M[r.target].name or r.target) for r in _live(c.refs.get("weapon level", [])) if r.target in mk_over[kind]
                          and r.target in M]
                    if v:
                        viol.append("%s %s (%s, %s): %s" % (q, ch, sq.name, role, ", ".join(v[:4])))
                for g, _, _ in gear:
                    if g in excl:
                        excl_worn[g] += 1
                for pl in sorted(pls):
                    k = (fac, role, pl)
                    e = cells.get(k)
                    if e is None:
                        e = cells[k] = {"faction": fac, "role": role, "place": pl, "chars": 0, "refs": dict.fromkeys(BUCKETS, 0),
                                        "pa": 0, "relic": 0, "squads": set()}
                    e["chars"] += 1
                    e["limb_p"] = round(e.get("limb_p", 0.0) + lp, 4)
                    e["squads"].add(q)
                    for g, t, pa in gear:
                        e["refs"][t] += 1
                        e["pa"] += 1 if pa else 0
                        e["relic"] += 1 if t == "RELIC" else 0
    rows = []
    for k in sorted(cells):
        e = cells[k]
        e["squads"] = len(e["squads"])
        rows.append(e)
    tot = {"chars": sum(e["chars"] for e in rows), "refs": dict.fromkeys(BUCKETS, 0), "pa": sum(e["pa"] for e in rows),
           "relic": sum(e["relic"] for e in rows)}
    for e in rows:
        for t in BUCKETS:
            tot["refs"][t] += e["refs"][t]
    by_role = collections.defaultdict(lambda: {"chars": 0, "relic": 0, "pa": 0, "T5": 0})
    for e in rows:
        d = by_role[e["role"]]
        d["chars"] += e["chars"]
        d["relic"] += e["relic"]
        d["pa"] += e["pa"]
        d["T5"] += e["refs"]["T5"]
    res = {"_doc": __doc__.split("\n\n")[0], "squads": len(places), "cells": rows, "totals": tot,
           "by_role": {k: by_role[k] for k in sorted(by_role)}, "calibration": calibration(ctx),
           "excluded_worn": {"memberships": sum(excl_worn.values()), "models": {fname(s): n for s, n in excl_worn.most_common()}},
           "cap_violations": {"count": len(viol), "first": viol[:40]},
           "limbs": {"by_culture": {k[8:]: {"chars": v[0], "share": round(v[1] / v[0], 4), "with_list": v[2]}
                                    for k, v in sorted(limb_rows.items()) if k.startswith("culture:") and k != "culture:-" and v[0]},
                     "by_group": {k[6:]: {"chars": v[0], "share": round(v[1] / v[0], 4), "with_list": v[2]}
                                  for k, v in sorted(limb_rows.items()) if k.startswith("group:") and k != "group:-" and v[0]}}}
    prep, _ = profile_check(res)
    res["profile_check"] = prep
    res["freq_check"] = freq_compare(res)[0]
    return res


def calibration(ctx):
    """Vanilla models per slot and arms tier (arms_audit.plan): the scale must keep ordinary vanilla kit at or below T4
    (save review 24.11). -> {group: {tier: n}, "_above_t4": [names]}."""
    import arms_audit
    out = collections.defaultdict(collections.Counter)
    above = []
    for sid, p in sorted(arms_audit.plan(ctx)["plan"].items()):
        if p["info"]["van"]:
            out[p["info"]["group"]][p["t1"]] += 1
            if p["t1"] in ("T5", "RELIC"):
                above.append("%s (%s %s)" % (p["info"]["name"], p["info"]["group"], p["t1"]))
    res = {g: {t: c[t] for t in BUCKETS if c[t]} for g, c in sorted(out.items())}
    res["_above_t4"] = above
    return res


_ARMS = {"T0": 0, "T1": 1, "T2": 2, "T3": 3, "T4": 4, "T5": 5, "RELIC": 6}


def _arms_rank(tier):
    return _ARMS.get(tier)


def profile_rules():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "wardrobe.json"), encoding="utf-8")).get("profiles") or {}


def profile_check(gm, prof_rules=None):
    """T-006 step 5: check each profiled faction's arms-tier band shares and resident/traveller plain-clothing share
    against rules/streams/wardrobe.json `profiles` (+-corridor). -> (report_dict, error_list)."""
    P = profile_rules() if prof_rules is None else (prof_rules or {})
    if not P.get("enabled") or not gm.get("cells"):
        return {}, []
    bands = P.get("bands") or {"low": ["T0", "T1"], "mid": ["T2", "T3"], "high": ["T4", "T5"], "relic": ["RELIC"]}
    cor = float(P.get("corridor", 0.05))
    min_refs = int(P.get("min_refs", 60))
    min_role = int(P.get("min_role_refs", 60))
    t2b = {t: b for b, ts in bands.items() for t in ts}
    by_f = collections.defaultdict(collections.Counter)
    by_fr = collections.defaultdict(collections.Counter)
    by_fr_t = collections.defaultdict(collections.Counter)   # (faction, role) -> refs per arms tier
    for c in gm["cells"]:
        fac, role = c["faction"], c["role"]
        by_fr_t[(fac, role)].update(c.get("refs") or {})
        for t, n in (c.get("refs") or {}).items():
            b = t2b.get(t)
            if b:
                by_f[fac][b] += n
                by_fr[(fac, role)][b] += n
    rep, errs = {}, []
    for cid, prof in sorted((P.get("cultures") or {}).items()):
        target = prof.get("shares") or {}
        plain = prof.get("plain_share") or {}
        cor = float(prof.get("corridor", P.get("corridor", 0.05)))   # a culture may carry a wider corridor with its _why
        for fac in prof.get("factions") or []:
            cnt = by_f.get(fac)
            tot = sum(cnt.values()) if cnt else 0
            if tot < min_refs:
                continue
            actual = {b: round(cnt[b] / tot, 4) for b in bands}
            gaps = {b: round(actual[b] - float(target.get(b, 0.0)), 4) for b in bands if b in target}
            f_errs = []
            for b, g in sorted(gaps.items()):
                if abs(g) > cor + 1e-9:
                    f_errs.append("PROFILE GAP: %s (%s) %s=%.3f target=%.3f gap=%+.3f (corridor +-%.2f, refs=%d)"
                                  % (fac, cid, b, actual[b], target[b], g, cor, tot))
            role_gaps = {}
            for rname, pt in sorted(plain.items()):
                rc = by_fr.get((fac, rname))
                rtot = sum(rc.values()) if rc else 0
                if rtot < min_role:
                    continue
                rlow = round(rc["low"] / rtot, 4)
                rgap = round(rlow - float(pt), 4)
                role_gaps[rname] = {"refs": rtot, "low": rlow, "target": float(pt), "gap": rgap}
                if rgap < -(cor + 1e-9):
                    f_errs.append("PROFILE GAP: %s (%s) %s plain=%.3f target>=%.3f gap=%+.3f (corridor +-%.2f, refs=%d)"
                                  % (fac, cid, rname, rlow, pt, rgap, cor, rtot))
            role_over = {}
            for rname, rcfg in sorted((prof.get("roles") or {}).items()):
                mx = _arms_rank(rcfg.get("max_arms"))
                rc2 = by_fr_t.get((fac, rname))
                if mx is None or not rc2:
                    continue
                rtot2 = sum(v for k, v in rc2.items() if k != "none")
                over2 = sum(v for k, v in rc2.items() if k != "none" and (9 if _arms_rank(k) is None else _arms_rank(k)) > mx)
                if rtot2 >= min_role:
                    role_over[rname] = {"refs": rtot2, "over_share": round(over2 / rtot2, 4), "max_arms": rcfg["max_arms"]}
            rep[fac] = {"culture": cid, "refs": tot, "actual": actual, "target": target, "gaps": gaps,
                        "plain": role_gaps, "role_over": role_over, "ok": not f_errs}
            errs += f_errs
    return rep, errs


def _load_freq(path=None):
    """(save name, {faction: {"arms": {tier: n}}}) of the newest save in data/gear_freq.json (tools/gear_freq.py), or None."""
    p = path or os.path.join(ROOT, "data", "gear_freq.json")
    try:
        d = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    saves = d.get("saves") or {}
    name = None
    try:
        import gear_freq
        sv = gear_freq.latest_save()
        name = os.path.basename(sv) if sv else None
    except Exception:
        name = None
    if name not in saves:
        name = next(reversed(saves), None) if saves else None
    rep_ = saves.get(name) if name else d.get("overall")
    return (name or "overall", (rep_ or {}).get("factions") or {}) if rep_ else None


def freq_compare(gm, freq=None, prof_rules=None):
    """T-009 step 5: each profiled faction's band shares in the newest save (data/gear_freq.json) against the profile corridor and
    against the gear map of the build. A difference gets its cause: the gear map itself outside the corridor (data, build error in
    profile_check) or the map inside while the save is outside (engine spawn: rolls, an older build in the save).
    -> (rows, errors); errors only when profiles.freq.strict is set (a save of an older build must not stop a build)."""
    P = profile_rules() if prof_rules is None else (prof_rules or {})
    cfg = P.get("freq") or {}
    if not P.get("enabled") or not cfg.get("enabled") or not gm.get("cells"):
        return [], []
    got = _load_freq() if freq is None else freq
    if not got:
        return [], []
    name, facs = got
    bands = P.get("bands") or {"low": ["T0", "T1"], "mid": ["T2", "T3"], "high": ["T4", "T5"], "relic": ["RELIC"]}
    t2b = {t: b for b, ts in bands.items() for t in ts}
    cor = float(P.get("corridor", 0.05))
    min_refs = int(cfg.get("min_refs", 60))
    mp = collections.defaultdict(collections.Counter)
    for c in gm["cells"]:
        for t, n in (c.get("refs") or {}).items():
            if t2b.get(t):
                mp[c["faction"]][t2b[t]] += n
    rows, errs = [], []
    for cid, prof in sorted((P.get("cultures") or {}).items()):
        target = prof.get("shares") or {}
        cor = float(prof.get("corridor", P.get("corridor", 0.05)))
        for fac in prof.get("factions") or []:
            fd = (facs.get(fac) or {}).get("arms") or {}
            sv = collections.Counter()
            for t, n in fd.items():
                if t2b.get(t):
                    sv[t2b[t]] += n
            stot, mtot = sum(sv.values()), sum(mp[fac].values())
            if stot < min_refs or mtot < min_refs:
                continue
            ssh = {b: round(sv[b] / stot, 4) for b in bands}
            msh = {b: round(mp[fac][b] / mtot, 4) for b in bands}
            gap_s = {b: round(ssh[b] - target[b], 4) for b in target}
            gap_m = {b: round(msh[b] - target[b], 4) for b in target}
            s_out = sorted(b for b, g in gap_s.items() if abs(g) > cor + 1e-9)
            m_out = sorted(b for b, g in gap_m.items() if abs(g) > cor + 1e-9)
            cause = ("data: gear map outside the corridor" if m_out else
                     "engine spawn or older build: gear map inside the corridor, the save outside" if s_out else "")
            rows.append({"faction": fac, "culture": cid, "save": name, "save_refs": stot, "save_shares": ssh, "map_shares": msh,
                         "target": target, "save_gap": gap_s, "map_gap": gap_m, "bands_out": s_out, "cause": cause})
            if s_out and cfg.get("strict"):
                errs.append("FREQ GAP: %s (%s) save %s bands %s (%s)" % (fac, cid, name, s_out, cause))
    return rows, errs


def check(gm):
    """Build errors of the gear map: a vanilla model rated above T4 (the scale is off for its slot); a bar, town staff or
    town resident membership with gear above its place cap (rules/streams/wardrobe.json place_caps;
    tools/streams/bar_caps.py); a profiled faction outside its lore profile share corridor (T-006 step 5)."""
    a = gm["calibration"]["_above_t4"]
    err = ["GEAR MAP: %d vanilla models above T4 on the arms scale (rules/streams/relics.json arms group bounds): %s"
           % (len(a), a[:5])] if a else []  # vanilla calibration
    v = gm.get("cap_violations") or {}
    if v.get("count"):
        err.append("GEAR MAP: %d bar/staff/town resident memberships above the place cap (tools/streams/bar_caps.py): %s" % (v["count"], v["first"][:4]))
    _, perrs = profile_check(gm)
    err += perrs
    err += freq_compare(gm)[1]
    import cyber
    err += cyber.check(gm)   # T-014 step 2: limb tiers under the place caps, no warband group above its share ceiling
    import loot_groups
    err += loot_groups.check()   # T-009 step 3: loot groups name only lore groups the catalog rules know
    return err


def summary(gm):
    """One line for build/kmm_build_report.json."""
    t, br = gm["totals"], gm["by_role"]
    staff = {k: v for k, v in br.items() if k.startswith("staff:") or k == "bar"}
    pc = gm.get("profile_check") or {}
    p_ok = sum(1 for v in pc.values() if v.get("ok"))
    p_str = "; profiles %d/%d ok" % (p_ok, len(pc)) if pc else ""
    fc = gm.get("freq_check")
    if fc and pc:
        p_str += "; save agreement %d/%d (newest save)" % (sum(1 for r in fc if not r["bands_out"]), len(fc))
    lb = gm.get("limbs") or {}
    l_str = ""
    if lb:
        cu = ["%s %d%%" % (k, round(100 * v["share"])) for k, v in sorted(lb["by_culture"].items()) if v["chars"] >= 10 and v["share"] > 0]
        gr = ["%s %d%%" % (k, round(100 * v["share"])) for k, v in sorted(lb["by_group"].items())]
        l_str = "; robotic limbs (expected share of characters) by group: %s; by culture: %s" % (", ".join(gr) or "-", ", ".join(cu) or "-")
    return ("gear map: %d squads, %d cells, %d memberships, refs %s, RELIC %d, power armour %d; bar/staff RELIC/T5/PA %s; "
            "catalog-excluded worn %d; vanilla above T4 %d; over place cap %d%s"
            % (gm["squads"], len(gm["cells"]), t["chars"], " ".join("%s=%d" % (b, t["refs"][b]) for b in BUCKETS), t["relic"], t["pa"],
               ", ".join("%s %d/%d/%d" % (k, v["relic"], v["T5"], v["pa"]) for k, v in sorted(staff.items())),
               gm["excluded_worn"]["memberships"], len(gm["calibration"]["_above_t4"]),
               (gm.get("cap_violations") or {}).get("count", 0), p_str + l_str))


def write(gm, path=OUT):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(gm, fh, ensure_ascii=False, indent=0, sort_keys=True)
        fh.write("\n")


def main():
    import gear_reach
    gm = build_map(gear_reach.build_ctx())
    write(gm)
    if "--base" in sys.argv:
        write(gm, BASE)
    print(summary(gm))
    for e in check(gm):
        print(e)


if __name__ == "__main__":
    main()
