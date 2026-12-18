"""A1 (2026-11-15, docs/LORE_ASTARTES.md): offline check of the space marine orders against the BUILT mods (build/KMM_*), without the game, ~15 s.
Context: vanilla + base + the WH layer (tools/build/ctx.py) + streams in the DATA_STREAMS order + KMM_Cleanup (as in mods.cfg).
1) space marine camps (remove_camps) REMOVED; no live homeless spawns/nests records on Astartes survivors squads;
2) 4 order factions: not real=false, race Astartes, squads master/captain/sergeant, the master squad has a unique leader with his own name;
3) relations (the result after behavior): UC/HN/Shek in [-20..0] on both sides, the orders among themselves and with allies +80, chaos/necrons/orks <= -100,
   cannibals/fog people <= -40; no strong faction (UC/HN/Shek) is hostile to an order;
4) order spawns are in the biomes of their region; since 21.11 (pa_zone, rules/streams/fix.json) a squad that lacked the budget for the power
   armour of its biome is in one biome without towns of civilised factions with weight 1; every squad has a record; weights > 0;
5) equipment: the clone ranks keep the original's body power armour (the wardrobe did not remove it), the race is set;
6) a dialogue "KMM Order: <order>" with the condition my faction = the order and a chain of >= 9 lines is on all members of the order's squads;
7) the conductor (rules/conductor.json): an order is a relic faction of the imperium archetype with a model camp in its region;
8) the build report: errors [], fcs_errors 0, the WH share of spawns within budget.
python -I -X utf8 build/KMM_Relics/_dev/test_a1_astartes.py -> OK"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import json
import os
import sys

ROOT = KMM_ROOT
for _p in ("", "build"):
    sys.path.insert(0, os.path.join(ROOT, "tools", _p))
import kmod  # noqa: E402
import ctx as _ctx  # noqa: E402
import areas  # noqa: E402

FAILS, N = [], [0]


def check(cond, what):
    N[0] += 1
    if not cond:
        FAILS.append(what)


A = json.load(open(os.path.join(ROOT, "rules", "streams", "relics.json"), encoding="utf-8"))["astartes_chapters"]
D = json.load(open(os.path.join(ROOT, "rules", "streams", "diplo.json"), encoding="utf-8"))["astartes_orders"]
COND = __import__("sys").path.insert(0, (KMM_ROOT + r"\tools\build")) or __import__("conductor_data").load()
REP = json.load(open(os.path.join(ROOT, "build", "kmm_build_report.json"), encoding="utf-8"))
BUD = json.load(open(os.path.join(ROOT, "rules", "budget.json"), encoding="utf-8"))

lo, van, base, wh = _ctx.load()
M = {}
for _, m, _ in van + base + wh:
    kmod.apply(M, m, removed=False)   # the flag stays a value: the camps must carry REMOVED
src = open(os.path.join(ROOT, "tools", "build", "kmm_build.py"), encoding="utf-8").read()
streams = [m for _, m in eval(src.split("DATA_STREAMS = ", 1)[1].split("\n", 1)[0])] + ["KMM_Cleanup"]
for mod in streams:
    p = os.path.join(ROOT, "build", mod, mod + ".mod")
    if os.path.exists(p):
        kmod.apply(M, kmod.read(p), removed=False)
DEL = kmod.DELETED_REF
live = lambda r: (r.v0, r.v1, r.v2) != DEL and r.v0 > 0  # noqa: E731
fac_by = {}
for it in M.values():
    if it.type_name == "FACTION":
        fac_by.setdefault(it.name, []).append(it)
own_fac = {}   # chapter name as KMM_Relics creates it -> sid (lorefit may rename the shown name later, e.g. without the suffix)
_rp = os.path.join(ROOT, "build", "KMM_Relics", "KMM_Relics.mod")
if os.path.exists(_rp):
    for it in kmod.read(_rp).items:
        if it.type_name == "FACTION":
            own_fac.setdefault(it.name, []).append(it.sid)
nm = lambda sid: M[sid].name if sid in M else sid  # noqa: E731
_civ = []


def civ_biomes():
    """Biomes with a town of a civilized faction (rules/streams/fix.json pa_zone)."""
    if not _civ:
        sys.path.insert(0, os.path.join(ROOT, "tools", "conductor"))
        import gen_conductor
        PZ = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["pa_zone"]
        civ = {it.sid for it in M.values() if it.type_name == "FACTION" and it.name in set(PZ["civilized_factions"])}
        pos, rm = gen_conductor.town_positions(lo), areas.RegionMap(M)
        out = set()
        for t in M.values():
            f = [r for r in t.refs.get("faction", []) if (r.v0, r.v1, r.v2) != DEL] if t.type_name == "TOWN" else []
            if f and f[0].target in civ and t.values.get("type", 2) in PZ["town_types"] and t.sid in pos \
                    and t.values.get("REMOVED") is not True:
                b = rm.at(*pos[t.sid])
                if b is not None:
                    out.add(b.name)
        _civ.append(out)
    return _civ[0]

# 1. camps and random spawns
for sid, why in A["remove_camps"]:
    check(sid in M and M[sid].values.get("REMOVED") is True, f"camp not REMOVED: {why}")
old = {f.sid for n in A["remove_spawn_factions"] for f in fac_by.get(n, [])}
old_sq = {q.sid for q in M.values() if q.type_name == "SQUAD_TEMPLATE" and q.refs.get("faction") and q.refs["faction"][0].target in old}
# the unique roamers of rules/cleanup.json (mode roam: T-011 D11 loyalist hunters, one squad each, a native nomad of their zone) are the deliberate exception
_roam = {q for c in json.load(open(os.path.join(ROOT, "rules", "cleanup.json"), encoding="utf-8"))["camps"] if c.get("mode") == "roam"
         for cat in ("residents", "bar squads", "roaming squads") for q in [r.target for r in M[c["camp"]].refs.get(cat, [])]}
left = [(b.name, nm(r.target)) for b in M.values() if b.type_name == "BIOME_GROUP" for c in ("homeless spawns", "nests")
        for r in b.refs.get(c, []) if r.target in old_sq and live(r) and r.target not in _roam]
check(not left, f"Astartes survivors spawns left: {left[:5]}")

# 2-5. orders
rmap = areas.RegionMap(M)
strong = {n: [f.sid for f in fac_by.get(n, [])] for n in ("United Cities", "The Holy Nation", "Shek Kingdom")}
chap_sids = {}
for ch in A["chapters"]:
    fs = fac_by.get(ch["faction"], []) or [M[x] for x in own_fac.get(ch["faction"], []) if x in M]   # lorefit renames shown names
    check(len(fs) == 1, f"{ch['faction']}: factions {len(fs)}")
    if len(fs) != 1:
        continue
    f = fs[0]
    chap_sids[ch["faction"]] = f.sid
    check(f.values.get("not real") is False, f"{f.name}: not real")
    check(any("Astartes" in nm(r.target) for r in f.refs.get("races", [])), f"{f.name}: races")
    rel = {}
    for r in f.refs.get("relations", []):
        rel.setdefault(r.target, r.v0)
    for n, sids in strong.items():
        for x in sids:
            v = rel.get(x, f.values.get("default relation", 0))
            check(-20 <= v <= 0, f"{f.name} -> {n}: {v}")
            back = {r.target: r.v0 for r in M[x].refs.get("relations", [])}.get(f.sid)
            check(back is None or back > -30, f"{n} -> {f.name}: {back}")
    for n in ("Midnight Lord", "Space Necromancer - Sora Dynasty", "Greenskins", "Lost Chaos Space Marines", "World Devourer War Gang"):
        for x in fac_by.get(n, []):
            check(rel.get(x.sid, 0) <= -100, f"{f.name} -> {n}: {rel.get(x.sid)}")
    for n in ("Cannibals", "Fogmen"):
        for x in fac_by.get(n, []):
            check(rel.get(x.sid, 0) <= -40, f"{f.name} -> {n}: {rel.get(x.sid)}")
    sq = [M[r.target] for r in f.refs.get("squads", []) if r.target in M]
    by_name = {q.name: q for q in sq}
    check(len(sq) == len(ch["squads"]), f"{f.name}: squads {len(sq)}")
    home = {b for b, _ in ch["spawns"]}
    for spec in ch["squads"]:
        q = by_name.get(spec["name"])
        check(q is not None, f"{f.name}: squad {spec['name']} missing")
        if q is None:
            continue
        check(q.refs.get("faction") and q.refs["faction"][0].target == f.sid, f"{q.name}: faction")
        check(any(nm(r.target) == "Patrol map (short range)" for r in q.refs.get("AI packages", [])), f"{q.name}: AI")
        lead = M.get(q.refs["leader"][0].target)
        check(lead is not None and lead.type_name == "CHARACTER", f"{q.name}: leader")
        if spec["role"] == "master":
            check(lead.values.get("unique") is True and lead.name == ch["ranks"]["master"]["name"], f"{q.name}: master unique/name")
        hs = [(b.name, r.v0) for b in M.values() if b.type_name == "BIOME_GROUP" for r in b.refs.get("homeless spawns", []) if r.target == q.sid and live(r)]
        where = {b for b, _ in hs}
        moved = len(hs) == 1 and hs[0][1] == 1 and hs[0][0] not in civ_biomes()   # pa_zone: out of budget at home
        check(where and (where <= home or moved), f"{q.name}: spawns {sorted(hs)} not in {sorted(home)}")
        for c in ("leader", "squad", "squad2"):
            for r in q.refs.get(c, []):
                m_ = M.get(r.target)
                check(m_ is not None and m_.type_name == "CHARACTER", f"{q.name}: member {r.target}")
    for rk, sp in ch["ranks"].items():
        clones = [c for c in M.values() if c.type_name == "CHARACTER" and c.name == sp["name"] and c.sid.endswith("KMM_Relics.mod")]
        check(len(clones) == 1, f"{f.name}: rank {sp['name']} x{len(clones)}")
        if len(clones) != 1:
            continue
        c, s0 = clones[0], M[sp["src"][2]]
        # the TEXT TEXTURE update of 11.12 brought pieces named in Chinese only, English names say "Armour" (装甲 armour, 腿 leg, 靴 boot, 头盔 helmet, 内衬 liner, 手 hand, 爪 claw)
        body = [r.target for r in s0.refs.get("clothing", []) if r.target in M and any(w in nm(r.target).lower() for w in ("armor", "armour", "装甲"))
                and not any(w in nm(r.target).lower() for w in ("leg", "boot", "helm", "liner", "lining", "gauntlet", "claw",
                                                                 "腿", "靴", "头盔", "内衬", "手", "爪"))]
        have = {r.target for r in c.refs.get("clothing", []) if (r.v0, r.v1, r.v2) != DEL}
        check(body and set(body) <= have, f"{c.name}: body armour {[nm(x) for x in body]} lost")
        check(bool(c.refs.get("race")), f"{c.name}: race")
    # 6. the order's dialogue
    dl = [d for d in M.values() if d.type_name == "DIALOGUE" and d.name == "KMM Order: " + ch["faction"]]
    check(len(dl) == 1, f"{f.name}: order dialogue x{len(dl)}")
    if dl:
        d = dl[0]
        check([r.target for r in d.refs.get("my faction", [])] == [f.sid], f"{f.name}: dialogue my faction")
        n_lines, stack = 0, [r.target for r in d.refs.get("lines", [])]
        while stack:
            x = stack.pop()
            n_lines += 1
            stack += [r.target for r in M[x].refs.get("lines", [])]
        check(n_lines >= 9, f"{f.name}: dialogue lines {n_lines}")
        mem = {r.target for q in sq for c in ("leader", "squad", "squad2") for r in q.refs.get(c, [])}
        miss = [nm(x) for x in mem if not any(r.target == d.sid for r in M[x].refs.get("dialogue", []))]
        check(not miss, f"{f.name}: no order dialogue at {miss}")
    # 7. conductor
    cf = COND["factions"].get(f.sid)
    check(cf is not None, f"{f.name}: not in conductor.json")
    if cf:
        check(cf.get("relic") == ch["relic"] and cf.get("arch") == "imperium", f"{f.name}: conductor relic/arch {cf.get('relic')}/{cf.get('arch')}")
        b = rmap.at(cf["x"], cf["z"]) if cf.get("x") is not None else None
        check(b is not None and b.name in home, f"{f.name}: conductor camp {cf.get('camp_name')} in {getattr(b, 'name', None)}")
check(len(chap_sids) == len(A["chapters"]), "chapters")
for a in chap_sids.values():   # the orders among themselves
    ra = {r.target: r.v0 for r in M[a].refs.get("relations", [])}
    for b in chap_sids.values():
        if a != b:
            check(ra.get(b) == A["chapter_value"], f"{nm(a)} -> {nm(b)}: {ra.get(b)}")

# 8. build report
check(REP["errors"] == [], f"build errors {REP['errors'][:3]}")
check(all(s.get("fcs_errors", 0) == 0 for s in REP["streams"]), "fcs_errors")
check(REP["budget"]["spawn_share_wh"] <= BUD["share_max"] * (1 + BUD["tolerance"]), f"WH spawn share {REP['budget']['spawn_share_wh']}")
rel_rep = next(s["report"] for s in REP["streams"] if s["stream"] == "relics")
check(rel_rep.get("astartes_squads") == sum(len(c["squads"]) for c in A["chapters"]), "report astartes_squads")
check(len(D["orders"]) == len(A["chapters"]), "diplo orders")

print(f"A1 astartes: {N[0] - len(FAILS)}/{N[0]} checks")
for x in FAILS:
    print("FAIL", x)
print("OK" if not FAILS else f"FAILED {len(FAILS)}")
sys.exit(1 if FAILS else 0)
