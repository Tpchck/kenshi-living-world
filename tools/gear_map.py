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
  bar        squad in a TOWN/FACTION bar squads list or with AI package 14499-gamedata.base (hang out in a bar)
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


def squad_places(ctx, W):
    """-> ({squad sid: {place}}, {squad sid: faction hint}, {bar squad sid}). Only spawned records, deleted refs skipped."""
    import gear_reach
    M = ctx.M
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
        for it in ctx.all(tname):
            if tname == "TOWN" and (it.sid not in towns or it.values.get("REMOVED") is True):
                continue
            fac = next((r.target for r in _live(it.refs.get("faction", []))), None) if tname == "TOWN" else None
            for cat, place in cats:
                for r in _live(it.refs.get(cat, [])):
                    put(r.target, place, fac)
                    if cat == "bar squads" and sq(r.target):
                        bar.add(r.target)
    for f in ctx.all("FACTION"):
        for r in _live(f.refs.get("bar squads", [])):
            put(r.target, "town", f.sid)
            if sq(r.target):
                bar.add(r.target)
    for tname in ("BIOME_GROUP", "BIOMES"):
        for b in ctx.all(tname):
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
    for u in ctx.all("UNIQUE_SQUAD_TEMPLATE"):
        if u.sid not in places:
            places[u.sid].add("other")
    return places, hint, bar


def build_map(ctx):
    """-> gear map dict (cells sorted by faction, role, place)."""
    import _shared
    import gear_reach
    R = rules()
    M = ctx.M
    W = _world(ctx)
    places, hint, bar = squad_places(ctx, W)
    mc = gear_reach.min_chance()["worn"]
    staff_ai, staff_nm = re.compile(R["staff_ai_rx"], re.I), re.compile(R["staff_name_rx"], re.I)
    barman, surgeon = re.compile(R["barman_rx"], re.I), re.compile(R["surgeon_rx"], re.I)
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
            wp = [r for r in _live(it.refs.get(cat, [])) if r.target in M and r.v0 > 0 and r.v2 > 0]
            ws = collections.Counter()
            for r in wp:
                ws[r.v1] += r.v2
            picked += [r.target for r in wp if r.v2 / max(100.0, ws[r.v1]) >= mc]
        for g in picked:
            t = _shared.arms_tier(g) or "none"
            out.append((g, t, bool(W.pa_item(g))))
        worn_cache[ch] = out
        return out

    def ai_names(q):
        return [(M[r.target].name or "") for r in _live(q.refs.get("AI packages", [])) if r.target in M]

    excl = {x["sid"] for x in json.load(open(os.path.join(ROOT, "data", "catalog_excluded.json"), encoding="utf-8"))["items"]}
    excl_worn = collections.Counter()
    cells = {}
    for q, pls in sorted(places.items()):
        sq = M[q]
        fr = _live(sq.refs.get("faction", []))
        fac = fname(fr[0].target) if fr else (fname(hint[q]) if hint.get(q) else "none")
        ais = ai_names(sq)
        aid = {r.target for r in _live(sq.refs.get("AI packages", []))}
        in_town = "town" in pls
        trader = bool(sq.values.get("is trader"))
        staff = None
        if in_town and (any(staff_ai.search(a) for a in ais) or staff_nm.search(sq.name or "")):
            nm = sq.name or ""
            staff = "staff:surgeon" if surgeon.search(nm) else "staff:barman" if barman.search(nm) else "staff:shopkeeper"
        is_bar = q in bar or BAR_AI in aid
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
    return {"_doc": __doc__.split("\n\n")[0], "squads": len(places), "cells": rows, "totals": tot,
            "by_role": {k: by_role[k] for k in sorted(by_role)}, "calibration": calibration(ctx),
            "excluded_worn": {"memberships": sum(excl_worn.values()), "models": {fname(s): n for s, n in excl_worn.most_common()}}}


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


def check(gm):
    """Build errors of the gear map: a vanilla model rated above T4 (the scale is off for its slot)."""
    a = gm["calibration"]["_above_t4"]
    return ["GEAR MAP: %d vanilla models above T4 on the arms scale (rules/streams/relics.json arms group bounds): %s"
            % (len(a), a[:5])] if a else []


def summary(gm):
    """One line for build/kmm_build_report.json."""
    t, br = gm["totals"], gm["by_role"]
    staff = {k: v for k, v in br.items() if k.startswith("staff:") or k == "bar"}
    return ("gear map: %d squads, %d cells, %d memberships, refs %s, RELIC %d, power armour %d; bar/staff RELIC/T5/PA %s; "
            "catalog-excluded worn %d; vanilla above T4 %d"
            % (gm["squads"], len(gm["cells"]), t["chars"], " ".join("%s=%d" % (b, t["refs"][b]) for b in BUCKETS), t["relic"], t["pa"],
               ", ".join("%s %d/%d/%d" % (k, v["relic"], v["T5"], v["pa"]) for k, v in sorted(staff.items())),
               gm["excluded_worn"]["memberships"], len(gm["calibration"]["_above_t4"])))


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
