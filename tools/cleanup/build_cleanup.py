"""Map cleanup: build/KMM_Cleanup/KMM_Cleanup.mod (+ leveldata/*.zone) and docs/generated/CLEANUP_PLAN.md. A mod ONLY for a new game.
Reads: rules/cleanup.json, Ctx (kmm_build.Ctx - read only), layer zones (zone_fix.layers). Writes only build/KMM_Cleanup,
build/cleanup_report.json and docs/generated/CLEANUP_PLAN.md.
python -I -X utf8 tools/cleanup/build_cleanup.py [--write]   # without --write - only checks and the report (the mod is not written)"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import glob
import json
import math
import os
import shutil
import sys

ROOT = KMM_ROOT
for _p in ("", "build", "streams"):
    sys.path.insert(0, os.path.join(ROOT, "tools", _p))
import kmod  # noqa: E402
import fcsdef  # noqa: E402
import zone_fix  # noqa: E402
import mods_cfg  # noqa: E402
import kmm_build as kb  # noqa: E402
import areas  # noqa: E402

OUT = os.path.join(ROOT, "build", "KMM_Cleanup")
TMP = OUT + ".tmp"
SQ_CATS = ("residents", "bar squads", "roaming squads")


def main(write):
    R = json.load(open(os.path.join(ROOT, "rules", "cleanup.json"), encoding="utf-8"))
    ctx = kb.Ctx()
    M = ctx.M
    sch = fcsdef.load(kb.KENSHI)
    mb = kmod.ModBuilder("KMM_Cleanup.mod", M, author="KMM", description="KMM Cleanup: camps -> towns (new game only; after KMM_Fix)")
    errors, rows = [], []

    # --- zone layers: the final state of instances and "who introduced it" ---
    first, final, src_file = {}, {}, {}
    for lname, zs in zone_fix.layers():
        if lname == "KMM_Cleanup.mod":
            continue
        for z, f in zs.items():
            try:
                mm = kmod.read(f)
            except Exception:
                continue
            for it in mm.items:
                if it.type_name != "INSTANCE_COLLECTION":
                    continue
                for ins in it.instances:
                    k = (z, ins.id)
                    if ins.target and k not in first:
                        first[k] = lname
                        src_file[k] = f
                    final[k] = (lname, ins.target, ins.pos[0], ins.pos[2])
    live = {k: v for k, v in final.items() if v[1]}

    # --- TOWN positions from leveldata.level (the last layer wins) ---
    game = os.path.join(kb.KENSHI, "data", "newland")
    levels = [os.path.join(game, "leveldata.level")] + sorted(glob.glob(os.path.join(game, "leveldata", "*", "leveldata.level")))
    levels += [os.path.join(os.path.dirname(p), "leveldata", "leveldata.level") for p in mods_cfg.mod_paths().values()]
    pos = {}
    for lf in levels:
        if os.path.isfile(lf):
            try:
                for it in kmod.read(lf).items:
                    if it.type_name == "GAMESTATE_TOWN_INSTANCE_LIST":
                        for ins in it.instances:
                            if ins.target:
                                pos[ins.target] = (ins.pos[0], ins.pos[2])
            except Exception:
                pass

    def fac(t):
        r = t.refs.get("faction")
        return r[0].target if r else None

    rmap = areas.RegionMap(M)
    AI_ROAM = [("hang out in a bar", 0), ("Wandering from town to town", 1)]   # as in Poacher Ring (Sailback) / Draul (LFW): a native nomad
    ai_sid = {}
    for t in M.values():
        if t.type_name == "AI_PACKAGE" and t.name in dict(AI_ROAM) and t.name not in ai_sid and not t.values.get("REMOVED"):
            ai_sid[t.name] = t.sid
    roam_added = collections.defaultdict(list)    # BIOME_GROUP sid -> [squad sid]
    spawn_added = collections.defaultdict(list)   # BIOME_GROUP sid -> [squad sid] (mode spawn)
    merch_ai = next((t.sid for t in M.values() if t.type_name == "AI_PACKAGE" and t.name == "Merchant (Mod)" and not t.values.get("REMOVED")), None)
    hosts_added = collections.defaultdict(list)   # host sid -> [(squad sid, kind)]
    del_by_zone = collections.defaultdict(list)   # zone -> [instance ids]
    radius = R.get("radius", 2000)
    # one owner check: a host that any KMM layer REMOVES (chapters stream: relics.json remove_camps) is no host
    try:
        gone = {x[0] for x in json.load(open(os.path.join(ROOT, "rules", "streams", "relics.json"), encoding="utf-8"))["astartes_chapters"]["remove_camps"]}
    except (OSError, KeyError, ValueError):
        gone = set()
    for c in R["camps"]:
        if c["host"] in gone:
            errors.append(f"{c['camp']}: host {c['host']} removed by the KMM layer (relics.json remove_camps)")
    for c in R["camps"]:
        camp, host = M[c["camp"]], M[c["host"]]
        if camp.type_name != "TOWN" or host.type_name != "TOWN":
            errors.append(f"{c['camp']}/{c['host']}: not a TOWN")
            continue
        if host.values.get("REMOVED") or c["host"] in ctx.rejected:
            errors.append(f"host {host.name} REMOVED/rejected")
        src = ctx.origin.get(camp.sid)
        want = set(c.get("squads") or [])
        sqs = [(cat, r) for cat in SQ_CATS for r in camp.refs.get(cat, [])
               if r.target in M and M[r.target].type_name == "SQUAD_TEMPLATE" and (not want or r.target in want)]
        hf = fac(host)
        has_bar = bool(host.refs.get("bar squads"))
        moved = []
        roam = c.get("mode") == "roam"
        region = None
        if roam:   # a wanted unique: not into the host's bar, but as a native nomad of their region (BIOME_GROUP.homeless spawns + AI "from town to town")
            cx0, cz0 = pos.get(camp.sid, (None, None))
            region = rmap.at(cx0, cz0) if cx0 is not None else None
            if c.get("region"):   # T-011 C8: a loyalist of the orders walks the WH zone the lore gives him, not the region of his old camp
                region = next((b for b in M.values() if b.type_name == "BIOME_GROUP" and b.name == c["region"] and not b.values.get("REMOVED")), None)
            if region is None or len(ai_sid) < 2:   # the point is outside the map regions -> fallback: the host town
                print(f"WARNING {camp.name}: roam impossible (region {region}, AI {len(ai_sid)}) - the squad goes to the host {host.name}")
                roam = False
        if roam:
            lead = [(cat, r) for cat, r in sqs if cat != "roaming squads" and M[r.target].refs.get("leader")]
            pets = [(cat, r) for cat, r in sqs if cat != "roaming squads" and not M[r.target].refs.get("leader")]
            if not lead:
                errors.append(f"{camp.name}: roam - no squad with a leader")
                continue
            q0 = M[lead[0][1].target]
            for _, r in pets:   # pets (a separate squad without a leader) join the owner's squad, otherwise they would wander alone
                pq = M[r.target]
                for cat2 in ("squad", "squad2", "animals"):
                    if pq.refs.get(cat2):
                        mb.change(q0.sid, set_refs={cat2: [kmod.Ref(x.target, x.v0, x.v1, x.v2) for x in pq.refs[cat2]]})
                moved.append((pq.name, "into squad " + q0.name, False))
            for _, r in lead:
                q = M[r.target]
                old_ai = [x.target for x in q.refs.get("AI packages", []) if x.target not in ai_sid.values()]
                mb.change(q.sid, set_refs={"AI packages": [kmod.Ref(ai_sid[n], v, 0, 0) for n, v in AI_ROAM]},
                          del_refs={"AI packages": old_ai} if old_ai else None)
                mb.change(region.sid, set_refs={"homeless spawns": [kmod.Ref(q.sid, 1, 0, 0)]})
                roam_added[region.sid].append(q.sid)
                moved.append((q.name, "nomad: " + region.name, False))
            sqs = []
        if c.get("mode") == "spawn":   # T-011 C8: a foreign-universe site leaves the heartland, its fighters live in a WH zone of docs/LORE.md
            reg = next((b for b in M.values() if b.type_name == "BIOME_GROUP" and b.name == c["region"] and not b.values.get("REMOVED")), None)
            patrol = next((t_.sid for t_ in M.values() if t_.type_name == "AI_PACKAGE" and t_.name == c.get("ai", "Patrol map (short range)")
                           and not t_.values.get("REMOVED")), None)
            if reg is None or patrol is None:
                errors.append(f"{camp.name}: spawn - region {c['region']!r} or the patrol AI package not found")
                continue
            keep = []
            for cat, r in sqs:
                q = M[r.target]
                if cat == "roaming squads" or q.values.get("is trader") or not q.refs.get("leader"):
                    moved.append((q.name, "does not move (shop, housing, other)", False))
                    continue
                old_ai = [x.target for x in q.refs.get("AI packages", []) if x.target != patrol]
                mb.change(q.sid, values={"patrol approaches towns": False},
                          set_refs={"AI packages": [kmod.Ref(patrol, 0, 0, 0)]}, del_refs={"AI packages": old_ai} if old_ai else None)
                mb.change(reg.sid, set_refs={"homeless spawns": [kmod.Ref(q.sid, int(c.get("weight", 1)), 0, 0)]})
                spawn_added[reg.sid].append(q.sid)
                qf = fac(q)
                refac = bool(R.get("refaction") and qf and hf and qf != hf)
                if refac:
                    mb.change(q.sid, set_refs={"faction": [kmod.Ref(hf, 0, 0, 0)]}, del_refs={"faction": [qf]})
                moved.append((q.name, "homeless spawn: " + reg.name, refac))
            sqs = []
            region = reg
        shop = c.get("mode") == "shop"
        if shop:   # a lone shop -> a street trader in the host's bar (model Live Street: is trader, no building, AI "Merchant (Mod)")
            if not merch_ai:
                errors.append(f"{camp.name}: shop - no AI_PACKAGE \"Merchant (Mod)\"")
                continue
            keep = []
            for cat, r in sqs:
                q = M[r.target]
                if cat == "roaming squads" or not q.values.get("is trader"):
                    moved.append((q.name, "does not move (guards/other)", False))
                    continue
                old_ai = [x.target for x in q.refs.get("AI packages", []) if x.target != merch_ai]
                mb.change(q.sid, values={"building designation": 0, "layout interior": "", "building name": ""},
                          set_refs={"AI packages": [kmod.Ref(merch_ai, 0, 0, 0)]}, del_refs={"AI packages": old_ai} if old_ai else None)
                keep.append((cat, r))
            sqs = keep
        for cat, r in sqs:
            if cat == "roaming squads":
                continue
            q = M[r.target]
            if has_bar:
                kind, ref = "bar squads", kmod.Ref(q.sid, 1, 100, 0)
            else:
                kind, ref = "residents", kmod.Ref(q.sid, 1, 2, 0)
            mb.change(host.sid, set_refs={kind: [ref]})
            hosts_added[host.sid].append((q.sid, kind))
            qf = fac(q)
            refac = bool(R.get("refaction") and qf and hf and qf != hf)
            if refac:
                mb.change(q.sid, set_refs={"faction": [kmod.Ref(hf, 0, 0, 0)]}, del_refs={"faction": [qf]})
            moved.append((q.name, kind, refac))
        rem = [camp.sid] + [r.target for r in camp.refs.get("override town", []) if r.target in M]
        for sid in rem:
            mb.change(sid, values={"REMOVED": True})
        cx, cz = pos.get(camp.sid, (None, None))
        if cx is None:
            errors.append(f"{camp.name}: no position in leveldata")
            continue
        mine, other = [], []
        for k, (l, t, x, zz) in live.items():
            d = math.hypot(x - cx, zz - cz)
            if d > 12000:
                continue
            (mine if (first.get(k) == src and d <= radius) else other).append((d, k))
        other.sort()
        for d, k in mine:
            del_by_zone[k[0]].append(k[1])
        rows.append({"camp": camp.name, "camp_sid": camp.sid, "host": ("nomad: " + region.name) if roam else (("WH zone: " + region.name) if c.get("mode") == "spawn" else host.name), "roam": roam, "host_sid": host.sid, "host_faction": M[hf].name if hf else None,
                     "who": c["who"], "why": c["why"], "moved": moved, "has_bar": has_bar, "removed_towns": len(rem),
                     "pos": [round(cx), round(cz)], "src": src, "bld": len(mine), "bld_far": round(max([d for d, _ in mine], default=0)),
                     "nearest_other": round(other[0][0]) if other else None, "nearest_other_src": first.get(other[0][1]) if other else None,
                     "alt": c.get("alt")})

    # --- clusters: buildings of a removed site that no camp entry covers (T-011 C8: the model camps of removed Astartes outposts) ---
    for cl in R.get("clusters", []):
        cx, cz, rad = cl["x"], cl["z"], cl.get("radius", 2500)
        mine, other = [], []
        for k, (l, t, x, zz) in live.items():
            d = math.hypot(x - cx, zz - cz)
            if d > 12000:
                continue
            (mine if (first.get(k) == cl["mod"] and d <= rad) else other).append((d, k))
        other.sort()
        if not mine:
            errors.append(f"cluster {cl['name']}: no building of {cl['mod']} within {rad} of ({cx}, {cz})")
            continue
        for d, k in mine:
            del_by_zone[k[0]].append(k[1])
        rows.append({"camp": cl["name"], "camp_sid": None, "host": "(buildings only)", "roam": False, "host_sid": None, "host_faction": None,
                     "who": cl.get("who", "-"), "why": cl["why"], "moved": [], "has_bar": True, "removed_towns": 0,
                     "pos": [round(cx), round(cz)], "src": cl["mod"], "bld": len(mine), "bld_far": round(max(d for d, _ in mine)),
                     "nearest_other": round(other[0][0]) if other else None, "nearest_other_src": first.get(other[0][1]) if other else None,
                     "alt": None})

    # --- drops: developer/test squads out of a town's squad list (T-011 D12) ---
    for d in R.get("drops", []):
        tw = M.get(d["town"])
        have = [r.target for r in tw.refs.get(d["cat"], [])] if tw is not None and tw.type_name == "TOWN" else []
        if d["squad"] not in have:
            errors.append(f"drops: {d['squad']} not in {d['cat']} of town {d['town']}")
            continue
        mb.change(d["town"], del_refs={d["cat"]: [d["squad"]]})

    # --- zones: deletions (the file template is the source mod's zone) ---
    if write:
        if os.path.isdir(TMP):
            shutil.rmtree(TMP)
        os.makedirs(os.path.join(TMP, "leveldata"))   # built aside; swapped into OUT only without errors (a failed run leaves the old layer whole)
    zones = {}
    for z, ids in sorted(del_by_zone.items()):
        tf = src_file[(z, ids[0])]
        zm = kmod.read(tf)
        ic = next(it for it in zm.items if it.type_name == "INSTANCE_COLLECTION")
        ic.instances = [kmod.Instance(i, "", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0), []) for i in sorted(set(ids))]
        zm.items = [ic]
        data = kmod.write(zm)
        if kmod.write(kmod.read(data)) != data:
            errors.append(f"zone round trip {z}")
        zones[z] = len(ic.instances)
        if write:
            open(os.path.join(TMP, "leveldata", z), "wb").write(data)

    # --- header: dependencies in layer order, KMM_Fix last ---
    m = mb.build()
    need = set()
    for it in m.items:
        if it.sid in ctx.origin:
            need.add(ctx.origin[it.sid])
        for rs in it.refs.values():
            for r in rs:
                if r.target in ctx.origin:
                    need.add(ctx.origin[r.target])
    m.header.dependencies = [n for n, _, _ in ctx.layers if n in need] + ["KMM_Fix.mod"]
    data = kmod.write(m)
    back = kmod.read(data)
    if kmod.write(back) != data:
        errors.append("round-trip KMM_Cleanup.mod")

    # --- checks ---
    missing = [(it.sid, c, r.target) for it in back.items for c, rs in it.refs.items() for r in rs
               if (r.v0, r.v1, r.v2) != kmod.DELETED_REF and r.target not in M]
    errors += [f"broken reference {x}" for x in missing]
    errors += [f"rejected sid {it.sid}" for it in back.items if it.sid in ctx.rejected]
    M2 = dict(M)
    kmod.apply(M2, back)
    for hs, lst in hosts_added.items():
        have = {r.target for cat in ("bar squads", "residents") for r in M2[hs].refs.get(cat, [])}
        errors += [f"host {M[hs].name}: squad {sq} not added" for sq, _ in lst if sq not in have]
    errors += [f"{c['camp']}: REMOVED was not applied" for c in R["camps"] if not M2[c["camp"]].values.get("REMOVED")]
    errors += [f"drops: {d['squad']} stayed in {d['cat']} of town {d['town']}" for d in R.get("drops", [])
               if d["squad"] in {r.target for r in M2[d["town"]].refs.get(d["cat"], [])}]
    for d in R.get("drops", []):
        print(f"cleanup check: drop {d['squad']} out of {d['cat']} of {M[d['town']].name}: "
              f"{'done' if d['squad'] not in {r.target for r in M2[d['town']].refs.get(d['cat'], [])} else 'NOT DONE'}")
    for c in R["camps"]:
        if c.get("who", "").startswith(("Midnight Lord - Karl", "Black Shield", "Grey Knight")):
            hs = c["host"]
            on = [M[q].name for q, _k in hosts_added.get(hs, [])]
            print(f"cleanup check: {c['who']}: camp REMOVED, " + (f"host {M[hs].name} gets {on}" if not c.get("mode") == "roam" else f"roams (fallback host {M[hs].name})"))
    for bs, lst in spawn_added.items():
        have = {r.target for r in M2[bs].refs.get("homeless spawns", [])}
        errors += [f"region {M[bs].name}: fighter {sq} not added" for sq in lst if sq not in have]
    for bs, lst in roam_added.items():
        have = {r.target for r in M2[bs].refs.get("homeless spawns", [])}
        errors += [f"region {M[bs].name}: nomad {sq} not added" for sq in lst if sq not in have]
        for sq in lst:
            ai = {M2[r.target].name for r in M2[sq].refs.get("AI packages", []) if r.target in M2}
            if ai != {"hang out in a bar", "Wandering from town to town"}:
                errors.append(f"{M[sq].name}: AI packages {sorted(ai)}")
    fe = 0
    for it in back.items:
        e, _ = fcsdef.validate(M2[it.sid], sch, resolve=M2.get)
        pre, _ = fcsdef.validate(M[it.sid], sch, resolve=M.get)
        fe += len([x for x in e if x not in pre])
    if fe:
        errors.append(f"fcsdef: {fe} new schema errors")
    for r_ in rows:
        if r_["nearest_other"] is not None and r_["nearest_other"] <= radius:
            errors.append(f"{r_['camp']}: a foreign building within the removal radius ({r_['nearest_other']})")
    hosts_n = len(hosts_added)
    if write:
        if errors:
            shutil.rmtree(TMP, ignore_errors=True)
        else:
            open(os.path.join(TMP, "KMM_Cleanup.mod"), "wb").write(data)
            if os.path.isdir(OUT):
                shutil.rmtree(OUT)
            os.replace(TMP, OUT)
    rep = {"errors": errors, "records": len(back.items), "deps": back.header.dependencies, "zones": zones, "hosts": hosts_n,
           "camps": [{k: v for k, v in r.items() if k != "why"} for r in rows], "fcs_new_errors": fe, "written": bool(write and not errors)}
    json.dump(rep, open(os.path.join(ROOT, "build", "cleanup_report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    plan(R, rows, zones)
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:7000])
    if errors:
        sys.exit(1)


def plan(R, rows, zones):
    L = ["# CLEANUP_PLAN - map cleanup (the KMM_Cleanup mod, new game only)", "",
         "Generated by tools\\cleanup\\build_cleanup.py from rules\\cleanup.json (approved: remove a location together with its buildings; the host is chosen by lore).",
         "What it does: the camp's squads (the unique, pets inside the squad) move to the host town (bar squads v0=1, v1=100; if the host has no bars - residents (1, 2, 0) as with camp residents); "
         "the camp's TOWN and its override variants get REMOVED=true; the camp's buildings are deleted from the zone files. If the faction of the moving squad differs from the host's faction, "
         "it is replaced with the host's faction (otherwise the squad fights the residents).",
         "", "## MERGE: camp -> host", "",
         "| Camp (position; mod) | Host (faction) | Who moves | Why, by lore | How | Buildings removed | Nearest foreign building |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        how = ", ".join(sorted({k for _, k, _ in r["moved"]})) + (" (no bars)" if not r["has_bar"] else "")
        if any(f for _, _, f in r["moved"]):
            how += "; faction replaced with the host's"
        near = f"{r['nearest_other']} units" if r["nearest_other"] is not None else "none within 12000 units"
        L.append(f"| {r['camp']} ({r['pos'][0]}, {r['pos'][1]}; {r['src']}) | {r['host']} ({r['host_faction']}) | {r['who']} | {r['why']} | {how} | {r['bld']} (up to {r['bld_far']} units) | {near} |")
    L += ["", f"Total: {len(rows)} camps, {sum(r['bld'] for r in rows)} buildings in {len(zones)} zones. Building selection: zone instances first introduced by the camp's source mod, "
          f"within a radius of {R.get('radius')} units of the camp position; there are no foreign buildings in this radius (checked by the build).", "",
          "## REVIEW: recommendations (NOT part of the build)", "", "| Location | Recommendation | Reason |", "|---|---|---|"]
    for v in R["review"]:
        L.append(f"| {v['name']} | {v['rec']} | {v['why']} |")
    L += ["", "## How to enable", "",
          "1. rules\\load_order.json: add \"KMM_Cleanup\" to the kmm list after \"KMM_Fix\" (last). The mods_cfg generator takes the mod from build\\KMM_Cleanup\\KMM_Cleanup.mod.",
          "2. Install: kmm_build copies only the stream mods from its summary; the build\\KMM_Cleanup folder (with leveldata) must be copied to Kenshi\\mods\\KMM_Cleanup the same way (add it to the installer's copy list) - until then the mod does not reach the game.",
          "3. Enable only on a new game: an old save keeps the camps, their residents and buildings; REMOVED and building deletion over an old save will desync.", ""]
    open(os.path.join(ROOT, "docs", "generated", "CLEANUP_PLAN.md"), "w", encoding="utf-8").write("<!-- generated by tools/cleanup/build_cleanup.py, do not edit -->\n" + "\n".join(L))


if __name__ == "__main__":
    main("--write" in sys.argv)
