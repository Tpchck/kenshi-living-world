"""ELITE stream (rules/streams/elite.json): elite mini-units of rich factions.
Data (KMM_Elite.mod, new records only): per unit 3 CHARACTER (fighter, veteran, commander; a clone of the faction base fighter
with a full set of armour and weapons from the catalog) + SQUAD_TEMPLATE (a clone of the faction combat squad: 1 commander + 2-3 fighters + 1-2 veterans).
For Lua writes build/KMM_Elite/scripts/kmm_elite_data.lua (faction -> squad template, name, parameters).
Standalone run:  python -I -X utf8 tools/streams/elite.py --check [--write]"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import collections
import json
import os
import sys

ROOT = KMM_ROOT
OUT_DIR = os.path.join(ROOT, "build", "KMM_Elite", "scripts")
for _p in ("build", ""):
    sys.path.insert(0, os.path.join(ROOT, "tools", _p))
from kmod import Ref  # noqa: E402

SLOT_ORDER = ("hat", "body", "legs", "boots", "belt")


def _lua(v, ind=""):
    if isinstance(v, dict):
        inner = ",\n".join(f"{ind}  [{_lua(k)}] = {_lua(x, ind + '  ')}" for k, x in sorted(v.items(), key=lambda kv: str(kv[0])))
        return "{\n" + inner + "\n" + ind + "}" if v else "{}"
    if isinstance(v, (list, tuple)):
        return "{ " + ", ".join(_lua(x, ind) for x in v) + " }"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def town_squads(ctx, s, out, cat):
    """T-013: gear by place. Each elite squad gets a capped variant (`town_squad`: no item above the bar cap, stand-ins from the catalog);
    KMM_Traces spawns it instead of the full squad inside the walls of a civilised town or when the squad marches to one. Last in the
    stream: the clones take the sequential sids after every other record."""
    import bar_caps
    import traces
    PC = bar_caps.rules()
    if not PC.get("enabled") or not out["units"]:
        return
    over = bar_caps.over_items(ctx, PC["bar"])
    squads = {u["squad"] for u in out["units"].values()}
    variants = traces.runtime_town_variants(ctx, s, {"elite_squads": sorted(squads)}, over, bar_caps.maker_over(PC["bar"]),
                                            PC["bar"].get("max_maker"), cat)
    for u in out["units"].values():
        u["town_squad"] = variants[u["squad"]]
    s.report["town_squads"] = sum(1 for u in out["units"].values() if u["town_squad"] != u["squad"])


def build(ctx, s, rules):
    cat = {x["sid"]: x for x in json.load(open(rules["catalog"], encoding="utf-8"))["items"]}
    ex = json.load(open(rules["excluded"], encoding="utf-8"))
    excluded = {x["sid"] if isinstance(x, dict) else x for x in (ex["items"] if isinstance(ex, dict) and "items" in ex else ex)}
    bad = tuple(rules["bad_origins"])
    M = ctx.M

    def check_item(sid, typ, unit):
        it = M.get(sid)
        if it is None or it.type_name != typ or not ctx.in_game(sid):
            raise KeyError(f"elite {unit}: {typ} {sid} not found")
        if sid in excluded:
            raise ValueError(f"elite {unit}: {sid} in catalog_excluded")
        c = cat.get(sid)
        if c is None or c["origin"] in bad:
            raise ValueError(f"elite {unit}: {sid} outside the catalog or WH/exotic")

    out = {"units": {}, "params": rules["lua"]}
    for u in rules["units"]:
        fid = u["faction"]
        if fid not in M or M[fid].type_name != "FACTION" or not ctx.in_game(fid):
            s.report["faction_missing"] += 1   # faction is not in the build - skip silently
            continue
        base = M.get(u["char_template"])
        tsq = M.get(u["squad_template"])
        if base is None or base.type_name != "CHARACTER" or tsq is None or tsq.type_name != "SQUAD_TEMPLATE":
            raise KeyError(f"elite {u['key']}: fighter/squad template not found")
        clothing = []
        for slot in SLOT_ORDER:
            lst = u["slots"][slot]
            for i, sid in enumerate(lst):
                check_item(sid, "ARMOUR", u["key"])
                clothing.append(Ref(sid, 1, 100 if i == len(lst) - 1 else 60, 0))
        weapons = []
        for i, sid in enumerate(u["weapons"]):
            check_item(sid, "WEAPON", u["key"])
            weapons.append(Ref(sid, 1, 1, 100 if i == len(u["weapons"]) - 1 else 45))
        chars = {}
        for role, rr in rules["roles"].items():
            ch = s.new("CHARACTER", f"{u['name']} {rr['suffix']}", template=base.sid, values={
                "combat stats": rr["combat"], "wages": rr["wages"], "money min": rr["money"][0], "money max": rr["money"][1],
                "stats randomise": 3})
            ch.refs["clothing"] = list(clothing)
            ch.refs["weapons"] = list(weapons)
            chars[role] = ch.sid
            s.report["characters"] += 1
        q = s.new("SQUAD_TEMPLATE", f"KMM Elite {u['name']}", template=tsq.sid)
        for k in ("leader", "squad", "squad2", "squad3", "vendors", "special items", "world state", "housemates"):
            q.refs.pop(k, None)
        q.refs["leader"] = [Ref(chars["commander"], 1, 0, 0)]
        q.refs["squad"] = [Ref(chars["guard"], *rules["squad_size"]["guard"], 0), Ref(chars["veteran"], *rules["squad_size"]["veteran"], 0)]
        q.refs["faction"] = [Ref(fid)]
        s.report["squads"] += 1
        bcs = base.values.get("combat stats")
        if not isinstance(bcs, (int, float)) or bcs <= 0:
            raise ValueError(f"elite {u['key']}: base fighter {base.name} has no combat stats (the runtime gate compares the player to it)")
        out["units"][fid] = {"squad": q.sid, "name": u["name"], "key": u["key"], "base_cs": int(bcs)}   # T-003 review 2 R8
        ns = rules.get("native_special")
        if ns and ns.get("enabled"):
            native_special(ctx, s, ns, fid, u, q, chars, base, out["units"][fid], rules["own_ws"]["false_npc"])
    s.report["units"] = len(out["units"])
    if rules.get("personal_guard", {}).get("enabled"):
        personal_guard(ctx, s, rules["personal_guard"])
    if rules.get("gate_guards", {}).get("enabled"):   # T-013 step 2: one elite gate squad per big civilised town
        gate_guards(ctx, s, rules)
    if rules.get("own_ws", {}).get("enabled"):   # LINKN: own WS + TOWN variants (explicit sids from the registry) - last, after all sequential sids
        import ws_own
        ws_own.build(ctx, s, rules["own_ws"])
    if rules.get("town_variants", {}).get("enabled"):   # W3/L9: traffic on vanilla sacked, freed and taken town variants
        import ws_own
        ws_own.fill_variants(ctx, s, rules["town_variants"])
    if rules.get("item_text", {}).get("enabled"):   # T10 (IF12): who makes and who wears the piece, one line on the tooltip
        import item_text
        item_text.apply(ctx, s, rules["item_text"])
    town_squads(ctx, s, out, cat)
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "kmm_elite_data.lua"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- KMM_Elite data (generated by tools/streams/elite.py - do not edit by hand)\nreturn " + _lua(out) + "\n")


def _check():
    import collections
    import kmm_build as kb
    import fcsdef
    import kmod
    rules = _kp.expand_root(json.load(open(os.path.join(ROOT, "rules", "streams", "elite.json"), encoding="utf-8")))
    ctx = kb.Ctx()
    sch = fcsdef.load(kb.KENSHI)
    s = kb.Stream("elite", "KMM_Elite", ctx)
    build(ctx, s, rules)
    m = s.mb.build()
    need = {ctx.origin[r.target] for it in m.items for rs in it.refs.values() for r in rs if r.target in ctx.origin}
    m.header.dependencies = [n for n, _, _ in ctx.layers if n in need]
    data = kmod.write(m)
    back = kmod.read(data)
    assert kmod.write(back) == data, "round-trip"
    M = dict(ctx.M)
    kmod.apply(M, back)
    errs = []
    for it in back.items:
        e, _ = fcsdef.validate(M[it.sid], sch, resolve=M.get)
        errs += [f"{it.name}: {x}" for x in e]
    broken = [(it.name, c, r.target) for it in back.items for c, rs in it.refs.items() for r in rs if r.target not in M]
    changed = [it.sid for it in back.items if it.change != kmod.CHANGE_NEW]
    print(json.dumps({"records": len(back.items), "by_type": dict(collections.Counter(i.type_name for i in back.items)),
                      "fcs_errors": len(errs), "broken_refs": len(broken), "changed_existing": len(changed),
                      "report": dict(s.report)}, ensure_ascii=False))
    for e in errs[:20]:
        print("  ERR", e)
    for b in broken[:10]:
        print("  BROKEN", b)
    if "--write" in sys.argv and not errs and not broken and not changed:
        os.makedirs(os.path.join(ROOT, "build", "KMM_Elite"), exist_ok=True)
        open(os.path.join(ROOT, "build", "KMM_Elite", "KMM_Elite.mod"), "wb").write(data)
        print("written KMM_Elite.mod", len(data))
    sys.exit(1 if (errs or broken or changed) else 0)


def personal_guard(ctx, s, R):
    """Personal guard of important characters (playtest 2026-11-13: "strengthen the personal guard of important characters").
    VIP - a unique CHARACTER (combat >= vip_min_cs or faction importance >= vip_min_imp) in SQUAD_TEMPLATE together with
    non-unique fighters. Each such fighter is replaced in THESE squads by a guard clone (same name/look/gear/AI,
    higher combat stats), and the number of guards grows moderately. Original fighter templates (shared by the whole faction) are unchanged."""
    import math
    import re
    M = ctx.M
    skip_sq = re.compile(R["skip_squad_rx"], re.I)
    not_guard = re.compile(R["not_guard_rx"], re.I)
    skip_fac = set(R.get("skip_factions", []))
    clones = {}
    inc = None
    if R.get("skip_dead_squads"):   # T-010 step 6: a squad nothing spawns (no parent record) gets no guard clones
        inc = set()
        for it in M.values():
            for xs in it.refs.values():
                inc.update(x.target for x in xs)

    def fac_name(ch):
        f = ch.refs.get("faction")
        return M[f[0].target].name if f and f[0].target in M else ""

    def is_vip(ch):
        v = ch.values
        return bool(v.get("unique")) and not v.get("slave") and fac_name(ch) not in skip_fac and (
            (v.get("combat stats") or 0) >= R["vip_min_cs"] or (v.get("faction importance") or 0) >= R["vip_min_imp"])

    def guard_clone(g):
        if g.sid in clones:
            return clones[g.sid]
        cs = int(g.values.get("combat stats") or 0)
        new_cs = min(R["cs_cap"], max(cs + R["cs_add"], int(round(cs * R["cs_mult"]))))
        if R.get("skip_no_gain") and new_cs <= cs:   # the source already stands at the cap: a clone is the same fighter under the same name
            clones[g.sid] = g.sid
            s.report["guard_no_gain"] += 1
            return g.sid
        c = s.new("CHARACTER", g.name, template=g.sid, values={"combat stats": new_cs})
        clones[g.sid] = c.sid
        s.report["guard_clones"] += 1
        return c.sid

    for sq in sorted(M.values(), key=lambda x: x.sid):
        if sq.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(sq.sid) or skip_sq.search(sq.name or ""):
            continue
        if inc is not None and (sq.sid not in inc or sq.sid in ctx.removed or sq.values.get("REMOVED")):
            s.report["guard_skip_dead_squad"] += 1
            continue
        mem = [(c, r) for c in ("leader", "squad", "squad2") for r in sq.refs.get(c, []) if r.target in M and M[r.target].type_name == "CHARACTER"]
        if not any(is_vip(M[r.target]) for _, r in mem):
            continue
        guards = [(c, r) for c, r in mem if c != "leader" and not M[r.target].values.get("unique") and not M[r.target].values.get("slave")
                  and not not_guard.search(M[r.target].name or "") and (M[r.target].values.get("combat stats") or 0) >= R["guard_min_cs"]
                  and fac_name(M[r.target]) not in skip_fac]
        if not guards:
            continue
        total = sum(max(r.v0, 0) for _, r in mem)
        if total > R["max_squad_total"]:   # an army, not a personal guard (Nail's Army 55)
            s.report["guard_skip_army"] += 1
            continue
        sets, dels = {}, {}
        for c, r in guards:
            n0 = max(r.v0, 1)
            add = 0 if total >= R["max_squad_for_growth"] else min(R["add_max"], max(1, math.ceil(n0 * R["add_frac"])))
            v1 = r.v1 + add if r.v1 > 0 else r.v1
            gc = guard_clone(M[r.target])
            sets.setdefault(c, []).append(kmod_ref(gc, r.v0 + add if r.v0 > 0 else r.v0, v1, r.v2))
            if gc != r.target:
                dels.setdefault(c, []).append(r.target)
            s.report["guard_slots"] += 1
            s.report["guard_added_min"] += add if r.v0 > 0 else 0
        s.change(sq.sid, set_refs=sets, del_refs=dels)
        s.report["vip_squads"] += 1


def native_special(ctx, s, R, fid, u, q, chars, base, rec, npc):
    """Native mechanism: UNIQUE_SQUAD_TEMPLATE in FACTION."special squads" (the engine itself keeps and respawns the squad, replacement time).
    Lock - the squad WORLD_EVENT_STATE (fcs.def: "AND condition for this squad to spawn"). T-003 (P4, rivals grow with the
    world): one lock. Wave 2 (19.11) gave the lock the vanilla "player enemy", and the runtime opened the same lock by wealth through
    ws_set - two doors on one squad (without the plugin the elite went by enmity alone, with the plugin by wealth alone), and the same WS
    was read by the KMM_Fix rumours. Now the lock is false by its own data ("npc alive" AND "npc NOT alive", npc = own_ws.false_npc), the module decides
    (wealth AND faction enmity with the player) and opens it with ws_set; enmity rumours keep their own clean WS (living.py).
    The sid, type and name of the lock are unchanged (save). The "gate" character is removed (T-010 step 6: no references, sids shifted per ADR 0005)."""
    M = ctx.M
    tpl = R["template"]
    if tpl not in M or M[tpl].type_name != "UNIQUE_SQUAD_TEMPLATE":
        raise KeyError(f"elite native: template {tpl} is not UNIQUE_SQUAD_TEMPLATE")
    ws = s.new("WORLD_EVENT_STATE", f"KMM Elite open {u['name']}", values={
        "notes": "KMM_Elite lock: false by its data, the module opens it (wealth and player enemy) via KMM_Native.ws_set",
        "player involvement": False})
    import ws_own
    ws.refs.update(ws_own.false_refs(npc))
    uq = s.new("UNIQUE_SQUAD_TEMPLATE", f"KMM Elite {u['name']}", template=tpl, values={
        "replacement time": R["replacement_hours"], "persistent": R.get("persistent", True)})
    for k in ("leader", "squad", "squad2", "missions", "world state", "faction"):
        uq.refs.pop(k, None)
    uq.refs["leader"] = [Ref(chars["commander"], 1, 0, 0)]
    uq.refs["squad"] = [Ref(chars["guard"], *R["squad_size"]["guard"], 0), Ref(chars["veteran"], *R["squad_size"]["veteran"], 0)]
    uq.refs["faction"] = [Ref(fid)]
    uq.refs["world state"] = [Ref(ws.sid, 1, 0, 0)]
    s.add_refs(fid, "special squads", [Ref(uq.sid, 1, 100, 0)])
    s.report["native_special"] += 1
    rec["uniq"] = uq.sid
    rec["wes"] = ws.sid


def kmod_ref(t, a, b, c):
    return Ref(t, a, b, c)



# --- T-013 step 2 (block E): elite gate squads in big civilised towns -----------------------------------------------------
def _gate_cat(rules):
    cat = {x["sid"]: x for x in json.load(open(rules["catalog"], encoding="utf-8"))["items"]}
    ex = json.load(open(rules["excluded"], encoding="utf-8"))
    excl = {x["sid"] if isinstance(x, dict) else x for x in (ex["items"] if isinstance(ex, dict) and "items" in ex else ex)}
    return cat, excl


def _gate_gear(ctx, cat, excl, bad, G, spec, unit):
    """Gear of one gate unit from the catalog: arms tier <= T4 (T4 first, T3 when a slot has no T4), what the faction wears first
    (worn_by), the explicit set of the faction's elite unit first of all; one rusted RELIC body piece by the faction's chance."""
    M = ctx.M
    wf = spec["gear_factions"]
    worn = lambda x: sum(x["worn_by"].get(f, 0) for f in wf)  # noqa: E731

    def ok(x):
        it = M.get(x["sid"])
        return (it is not None and it.type_name == ("ARMOUR" if x["type"] == "ARMOUR" else "WEAPON") and ctx.in_game(x["sid"])
                and x["sid"] not in excl and x["origin"] not in bad)

    def pick(group, explicit):
        got = [s for s in explicit if s in cat and ok(cat[s]) and cat[s]["arms"] in G["gear_tiers"]]
        for tier in G["gear_tiers"]:
            pool = [x for x in cat.values() if x["group"] == group and x["arms"] == tier and ok(x) and worn(x) > 0 and x["sid"] not in got]
            pool.sort(key=lambda x: (-worn(x), -x.get("stat_score", 0), x["sid"]))
            got += [x["sid"] for x in pool]
            if len(got) >= G["slot_pick"]:
                break
        return got[:G["slot_pick"]]

    ref_u = next((u for u in G["_units"] if u["key"] == spec.get("prefer_unit")), None)
    clothing = []
    for slot in SLOT_ORDER:
        lst = pick("armour:" + slot, (ref_u["slots"][slot] if ref_u else []))
        if slot == "body":
            relic = [x for x in cat.values() if x["group"] == "armour:body" and x["arms"] == "RELIC" and ok(x) and worn(x) > 0]
            relic.sort(key=lambda x: (-worn(x), x["sid"]))
            if relic and spec["relic_pct"] > 0:
                clothing.append(Ref(relic[0]["sid"], 1, spec["relic_pct"], 0))
                unit["relic"] = relic[0]["sid"]
        for i, sid in enumerate(lst):
            clothing.append(Ref(sid, 1, 100 if i == len(lst) - 1 else 60, 0))
    weapons = []
    prefer_w = ref_u["weapons"] if ref_u else []
    for group in spec["weapon_groups"]:
        lst = pick(group, [w for w in prefer_w if cat.get(w, {}).get("group") == group])[:2]
        for i, sid in enumerate(lst):
            weapons.append(Ref(sid, 1, 1, 100 if (i == len(lst) - 1) else 45))
    if not weapons or not any(r.v2 == 100 for r in weapons):
        raise ValueError(f"gate guard {unit['key']}: no weapon of tier {G['gear_tiers']} for {spec['weapon_groups']}")
    return clothing, weapons


def _gate_towns(ctx, G, fids):
    """Big towns of the listed factions: type 2/5/6/7, not an override variant, a gate guard squad among the residents or the
    faction defaults, listed squads (residents + defaults + bar + roaming) >= min_squads. -> {fid: [(town, gate squad sid)]}"""
    import re
    M = ctx.M
    rx = re.compile(G["gate_ai_regex"], re.I)
    variant = {r.target for t in ctx.all("TOWN") for r in t.refs.get("override town", [])}
    out = {f: [] for f in fids}
    for t in sorted(ctx.all("TOWN"), key=lambda x: x.sid):
        fr = [r for r in t.refs.get("faction", []) if r.target in out]
        if (not fr or t.values.get("type") not in G["town_types"] or t.sid in variant or "(override)" in (t.name or "").lower()
                or ctx.origin.get(t.sid, "").startswith("KMM") or t.values.get("REMOVED")):
            continue
        fid = fr[0].target
        res = [r.target for r in t.refs.get("residents", [])]
        dfl = [] if t.values.get("residents override") else [r.target for r in M[fid].refs.get("residents", [])]
        n = len(res) + len(dfl) + len(t.refs.get("bar squads", [])) + len(t.refs.get("roaming squads", []))
        gates = [q for q in res + dfl if q in M and M[q].type_name == "SQUAD_TEMPLATE" and ctx.in_game(q)
                 and any(rx.search(M[r.target].name or "") for r in M[q].refs.get("AI packages", []) if r.target in M)]
        if n >= G["min_squads"] and gates:
            out[fid].append((t, gates[0]))
    return out


def gate_violations(ctx, s, G, info, cat):
    """Build check: the planted-violation test calls it too. A gate squad has one vanilla gate guard package, gear not above the
    tier ceiling (a RELIC piece only as one body item with a chance <= relic_max_pct), one squad per town, only listed towns."""
    import re
    rx = re.compile(G["gate_ai_regex"], re.I)
    items = s.mb.items
    bad = []
    seen = {}
    for fid, rec in info.items():
        q = items.get(rec["squad"])
        if q is None:
            bad.append(f"{fid}: gate squad {rec['squad']} missing")
            continue
        pk = [ctx.M[r.target].name or "" for r in q.refs.get("AI packages", []) if r.target in ctx.M]
        if not pk or not all(rx.search(n) for n in pk):
            bad.append(f"{q.name}: AI packages {pk} are not gate guard packages")
        for csid in rec["chars"]:
            ch = items.get(csid)
            relics = 0
            for cat_n in ("clothing", "weapons"):
                for r in ch.refs.get(cat_n, []):
                    a = (cat.get(r.target) or {}).get("arms")
                    if a == "RELIC":
                        relics += 1
                        if cat_n != "clothing" or (r.v1 > G["relic_max_pct"]):
                            bad.append(f"{ch.name}: RELIC {r.target} outside the rusted body piece (chance {r.v1})")
                    elif a is None or a not in ("T0", "T1", "T2", "T3", "T4"):
                        bad.append(f"{ch.name}: {r.target} arms {a} above the gate ceiling")
            if relics > 1:
                bad.append(f"{ch.name}: {relics} RELIC items")
        for t in rec["towns"]:
            if t in seen:
                bad.append(f"town {t}: more than one gate squad ({seen[t]}, {rec['squad']})")
            seen[t] = rec["squad"]
            tw = ctx.M.get(t)
            if tw is None or tw.values.get("type") not in G["town_types"]:
                bad.append(f"town {t}: not a big town")
    return bad


def gate_guards(ctx, s, rules):
    """One elite gate squad per big town of a civilised faction (see rules gate_guards): a clone of the faction's own gate guard
    squad (faction, dialogue, look stay) with a captain and 2-3 guards, gear T4 (rusted relic piece by a small chance), combat
    stats x mult (guard_stats), vanilla package 'Gate guard -no turrets -arrests'; the TOWN gets it in `residents`, one entry."""
    G = dict(rules["gate_guards"])
    if not G.get("enabled"):
        return None
    import guard_stats
    M = ctx.M
    mult = float(G["stats_mult"])
    if not 1.10 <= mult <= 1.15:
        raise ValueError("gate_guards.stats_mult %s outside 1.10-1.15" % mult)
    pkg = M.get(G["package"])
    if pkg is None or pkg.type_name != "AI_PACKAGE" or "gate guard" not in (pkg.name or "").lower():
        raise KeyError(f"gate guard package {G['package']} not found")
    cat, excl = _gate_cat(rules)
    bad = tuple(rules["bad_origins"])
    G["_units"] = rules["units"]
    fids = [f for f in G["units"] if f in M and M[f].type_name == "FACTION" and ctx.in_game(f)]
    towns = _gate_towns(ctx, G, fids)
    stats_clone = {}

    def clone_stats(sid):
        if sid not in stats_clone:
            src = guard_stats.game_record(ctx, sid)
            c = s.new("STATS", src.name or sid, template=sid)
            c.values = dict(src.values)
            c.values.update(guard_stats.scaled(src.values, G["stats_fields"], mult, G["cap"]))
            c.refs = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in v] for k, v in src.refs.items()}
            stats_clone[sid] = c.sid
            s.report["gate_stats_records"] += 1
        return stats_clone[sid]

    def clone_char(src_sid, name, clothing, weapons):
        src = guard_stats.game_record(ctx, src_sid)
        st = [r for r in _shared_live(src.refs.get("stats", [])) if r.target in M]
        c = s.new("CHARACTER", name, template=src_sid)
        c.values = dict(src.values)
        c.refs = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in v] for k, v in src.refs.items()}
        if st:
            c.refs["stats"] = [Ref(clone_stats(st[0].target), st[0].v0, st[0].v1, st[0].v2)]
        else:
            c.values.update(guard_stats.scaled(src.values, ("combat stats",), mult, G["cap"]))
        c.values["wages"] = max(int(c.values.get("wages") or 0), G["wages"])
        c.refs["clothing"] = list(clothing)
        c.refs["weapons"] = list(weapons)
        s.report["gate_characters"] += 1
        return c.sid

    info = {}
    for fid in fids:
        lst = towns.get(fid) or []
        if not lst:
            s.report["gate_faction_no_town"] += 1
            continue
        spec = G["units"][fid]
        # the faction's gate squad template: the one most towns use (ties: lower sid)
        cnt = collections.Counter(q for _, q in lst)
        gsq = M[sorted(cnt, key=lambda q: (-cnt[q], q))[0]]
        mem = lambda cat_n: [r for r in _shared_live(gsq.refs.get(cat_n, [])) if r.target in M and M[r.target].type_name == "CHARACTER"]  # noqa: E731
        lead = (mem("leader") or mem("squad"))[:1]
        body = [r for r in mem("squad") if not M[r.target].values.get("unique")] or mem("squad")
        if not lead or not body:
            raise KeyError(f"gate guard {spec['key']}: template {gsq.name} has no fighters")
        body = max(body, key=lambda r: (r.v0 if isinstance(r.v0, int) else 1, r.target))
        unit = {"key": spec["key"], "name": spec["name"], "base": gsq.sid}
        clothing, weapons = _gate_gear(ctx, cat, excl, bad, G, spec, unit)
        cap_ = clone_char(lead[0].target, f"{spec['name']} Captain", clothing, weapons)
        grd = clone_char(body.target, f"{spec['name']} Guard", clothing, weapons)
        q = s.new("SQUAD_TEMPLATE", f"KMM Gate {spec['name']}", template=gsq.sid)
        for k in ("leader", "squad", "squad2", "squad3", "vendors", "special items", "world state", "housemates", "choosefrom list"):
            q.refs.pop(k, None)
        q.refs["leader"] = [Ref(cap_, 1, 0, 0)]
        q.refs["squad"] = [Ref(grd, *G["squad_size"], 0)]
        q.refs["faction"] = [Ref(fid)]
        ai0 = (_shared_live(gsq.refs.get("AI packages", [])) or [Ref(G["package"], 1, 0, 0)])[0]
        q.refs["AI packages"] = [Ref(G["package"], ai0.v0, ai0.v1, ai0.v2)]
        s.report["gate_squads"] += 1
        info[fid] = {"squad": q.sid, "chars": [cap_, grd], "towns": [t.sid for t, _ in lst], "unit": unit}
        for t, vq in lst:
            # a gate squad takes a gate building of its town (its `building` list); the vanilla gate squads of the town (flats
            # lagoon: eight copies of 'adventurer gate guards', priority 2) fill them first when ours has the lower priority,
            # so ours is listed one priority above the vanilla gate entry (T-018 step 4)
            pv = [r.v1 for r in _shared_live(t.refs.get("residents", []) + ([] if t.values.get("residents override")
                                                                              else M[fid].refs.get("residents", []))) if r.target == vq]
            s.add_refs(t.sid, "residents", [Ref(q.sid, 1, (max(pv) + 1) if pv else 1, 0)])
            s.report["gate_towns"] += 1
    bads = gate_violations(ctx, s, G, info, cat)
    if bads:
        raise ValueError("gate guard check failed:\n  " + "\n  ".join(bads[:20]))
    s.report["gate_units"] = len(info)
    return info, G, cat


def _shared_live(refs):
    import kmod
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


if __name__ == "__main__":
    if "--check" in sys.argv:
        _check()
    print(__doc__)
