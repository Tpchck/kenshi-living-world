"""Generator of herds.json for KMM_Herds.lua: ecology of the far world (herds, predators, hunters).
Run: a build stage (tools/build/kmm_build.py GEN_STAGES, T-003) or python -I -X utf8 tools/conductor/gen_herds.py; ~10 s, does not touch the game.
The output build/KMM_Conductor/herds.json is not kept in git: it is deterministic (seed) and follows the game data.
Data: animal squads = SQUAD_TEMPLATE with refs 'animals' (the main animal - by v1); factions are wild (Herbivore, Goats, Wild Bulls, Wildlife,
Wolves, Spiders, Blood Spiders, Gutters, Bone Jackals, Savannah Hounds...). Squads with 'world state' and 'forbidden' are dropped.
Biome: there are no direct spawn coordinates in the data (we do not parse .zone zones). The substitute is "habitat anchors": towns/holdings of conductor.json town_info,
in whose residents/bar squads/roaming squads there is a squad with this animal. Fewer than 4 anchors - a route over all points (towns+ruins), anchored=false.
Route: a cycle of 4 points, the cycle offset and the start come from the seed, deterministic.
2026-11-14: the habitat = real map regions. areasmap.tga (256x256, colour = BIOME_GROUP.index 0xRRGGBB; x/z -> pixel
int((x+147456)/1152), no flip - as in tools/conductor/gen_outlaws.py). The species' regions = BIOME_GROUP whose homeless spawns hold a squad with its
animal, plus neighbouring ones (shared pixel border). Route points = towns/ruins inside these regions; fewer than 4 - topped up with region cells
(sid "biome:<region>:<n>"). No regions - the old town anchors, then all points."""
import collections
import json
import math
import os
import random
import re
import sys

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
               os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build")]
from paths import ROOT  # noqa: E402  (T-002: repo root from tools/paths.py)
import paths as _kp  # noqa: E402
from paths import write_json  # noqa: E402  (T-015: whole-file JSON writes)
OUT = os.path.join(ROOT, "build", "KMM_Conductor", "herds.json")
SEED = 20261113
AREAS = os.path.join(_kp.GAME, "data", "newland", "land", "areasmap.tga")
ORIGIN, PX = 147456, 1152
HEIGHT = os.path.join(os.path.dirname(AREAS), "fullmap.tif")   # 16385 px, 18 u/px, same origin; 16-bit height
SEA_H, SEA_SHARE, LEG_MAX = 500, 0.25, 55000   # map audit 01.12: a land herd cannot walk a leg that is over a quarter sea; legs stay short


def biome_map(M):
    """-> (cell(x,z)->region name|None, adj{name:set}, cells{name:[(px,py)]}) from areasmap.tga and BIOME_GROUP.index."""
    from PIL import Image
    im = Image.open(AREAS).convert("RGB")
    W, H = im.size
    bg = {}
    for t in M.values():
        if t.type_name == "BIOME_GROUP" and not t.values.get("REMOVED"):
            bg.setdefault(int(t.values.get("index", 0)) & 0xFFFFFF, t.name)
    grid = [[None] * H for _ in range(W)]
    cells = collections.defaultdict(list)
    for x in range(W):
        for y in range(H):
            r, g, b = im.getpixel((x, y))
            n = bg.get((r << 16) | (g << 8) | b)
            if n and n != "NONE":
                grid[x][y] = n
                cells[n].append((x, y))
    adj = collections.defaultdict(set)
    for x in range(W):
        for y in range(H):
            a = grid[x][y]
            if not a:
                continue
            for dx, dy in ((1, 0), (0, 1)):
                if x + dx < W and y + dy < H:
                    b2 = grid[x + dx][y + dy]
                    if b2 and b2 != a:
                        adj[a].add(b2); adj[b2].add(a)

    def at(x, z):
        return grid[max(0, min(W - 1, int((x + ORIGIN) / PX)))][max(0, min(H - 1, int((z + ORIGIN) / PX)))]
    return at, adj, cells

# key -> (label en, role, faction name, names of the main animals, names for habitat anchors)
SPECIES = {
    "garru": ("Garru", "herd", "Herbivore", {"Garru", "Greater Garru"}, {"Garru", "Greater Garru"}),
    "goat": ("goats", "herd", "Goats", {"Goat"}, {"Goat"}),
    "bull": ("wild bulls", "herd", "Wild Bulls", {"Wild Bull"}, {"Wild Bull", "Domesticated Bull", "Pack Bull"}),
    "turtle": ("swamp turtles", "herd", "Wildlife", {"Swamp Turtle"}, {"Swamp Turtle"}),
    "leviathan": ("leviathans", "herd", "Wildlife", {"Leviathan"}, {"Leviathan", "Runty Leviathan"}),
    "horse": ("wild horses", "herd", "Herbivore", {"Wild Horse"}, {"Wild Horse"}),
    "bonedog": ("bonedogs", "pred", "Wolves", {"Bonedog", "Bloodhound"}, {"Bonedog", "Crested Bonedog", "Bone Mutt"}),
    "jackal": ("bone jackals", "pred", "Bone Jackals", {"Bone Jackal"}, {"Bone Jackal"}),
    "savhound": ("savannah hounds", "pred", "Savannah Hounds", {"Savannah Hound"}, {"Savannah Hound", "Dust Hound"}),
    "beak": ("beak things", "pred", "Gutters", {"Beak Thing"}, {"Beak Thing"}),
    "skinspider": ("skin spiders", "pred", "Spiders", {"Skin Spider"}, {"Skin Spider"}),
    "bloodspider": ("blood spiders", "pred", "Blood Spiders", {"Blood Spider"}, {"Blood Spider"}),
}
# Classes by the animal's own race data (vanilla behaviour: AI Goals and special food), for animals no keyed species names:
# class -> (label, role, goal that marks it). Mod animals (Dune Dog, hyenas, Tainted Garru ...) join herds and packs this way.
CLASSES = {
    "grazers": ("grazing beasts", "herd"),
    "canines": ("wild dogs", "pred"),
    "carrion": ("carrion beasts", "pred"),
}


def animal_classes(ctx):
    """animal name -> class: grass-eaters (special food, no corpse goal) graze; the 'dogs ... severed limbs' goals mark a canine pack;
    'eating any bodies' without grass marks a carrion beast. Robots and animals with no goal data stay out."""
    out = {}
    M = ctx.M
    for a in ctx.all("ANIMAL_CHARACTER"):
        r = M.get(a.refs["race"][0].target) if a.refs.get("race") else None
        if r is None or r.values.get("is robot") or r.values.get("playable"):
            continue
        goals = {M[g.target].name for g in r.refs.get("AI Goals", []) if g.target in M}
        grass = bool(r.refs.get("special food"))
        if any("severed limbs" in g for g in goals):
            out.setdefault(a.name, "canines")
        elif grass and "eating any bodies" not in goals:
            out.setdefault(a.name, "grazers")
        elif "eating any bodies" in goals and not grass:
            out.setdefault(a.name, "carrion")
    return out


# who goes after whom (the first that has squads)
FOLLOW = {"garru": ["bonedog", "savhound"], "goat": ["bonedog", "jackal"], "bull": ["savhound", "bonedog"], "turtle": ["beak", "skinspider"],
          "leviathan": ["bloodspider", "beak"], "horse": ["savhound", "bonedog"],
          "grazers": ["canines", "carrion", "bonedog"]}
HERDS = ["garru", "garru", "garru", "goat", "goat", "goat", "bull", "bull", "turtle", "leviathan", "horse", "grazers", "grazers"]   # 11 vanilla + 2 mod-grazer herds
HUNTER_NAMES = ["Nomads", "Drifters", "Cannibal Hunters"]
PARAMS = {"_doc": "KMM_Herds: params are edited by hand; species/herds/hunters are generated by gen_herds.py", "cycle_days": 30, "stay": 0.4, "pred_delay": 4,
          "hunt_delay": 9, "near_r": 45000, "max_live": 3, "live_days": 1.0, "cooldown_days": 3.0, "global_cd_days": 0.5, "tick_sec": 25,
          "aim_town": True, "herd_size": [8, 14], "hunter_size": 4,
          "glut": {"herd": {"food": 0.08, "lux": 0.03}, "hunt": {"food": 0.2, "lux": 0.1}, "cap": 1.6, "range": 35000}, "max_events_day": 3, "seed": SEED}


def main():
    import kmm_build
    ctx = kmm_build.Ctx()
    M = ctx.M
    cond = __import__("conductor_data").load()   # T-002: rules/conductor_params.json + rules/conductor_world.json
    ti = {k: v for k, v in cond["town_info"].items() if v.get("x") is not None}
    sites = [s for s in cond["sites"] if s.get("x") is not None]
    traces = json.load(open(os.path.join(ROOT, "build", "KMM_Conductor", "traces.json"), encoding="utf-8"))["factions"]
    fid_by_name = collections.defaultdict(list)
    for f in M.values():
        if f.type_name == "FACTION" and ctx.in_game(f.sid):
            fid_by_name[f.name].append(f.sid)
    sq_main = {}
    for q in ctx.all("SQUAD_TEMPLATE"):
        an = q.refs.get("animals", [])
        if not an:
            continue
        main = max(an, key=lambda r: (r.v1 or 0, r.v2 or 0))
        m = M.get(main.target)
        if m is None:
            continue
        sq_main[q.sid] = (q, m.name, main.v0 or 0, main.v1 or 0)
    home = collections.defaultdict(set)
    for t in M.values():
        if t.type_name != "TOWN" or t.sid not in ti:
            continue
        for k in ("residents", "bar squads", "roaming squads", "default resident"):
            for r in t.refs.get(k, []):
                if r.target in sq_main:
                    home[sq_main[r.target][1]].add(t.sid)
    at, adj, cells = biome_map(M)
    regions_of = collections.defaultdict(set)   # animal name -> regions where its squads are in BIOME_GROUP.homeless spawns
    for b in M.values():
        if b.type_name == "BIOME_GROUP" and not b.values.get("REMOVED") and b.name in cells:
            for r in b.refs.get("homeless spawns", []):
                if r.target in sq_main:
                    regions_of[sq_main[r.target][1]].add(b.name)
    rng = random.Random(SEED)
    species = {}
    cls_of = animal_classes(ctx)
    owners = {r.target for t in M.values() if t.type_name == "TOWN" and t.values.get("type") in (1, 2, 3, 5, 6, 7) for r in t.refs.get("faction", [])}   # settled factions; nests and ruins do not count
    spawned = {r.target for b in M.values() if b.type_name in ("BIOME_GROUP", "BIOMES") and not b.values.get("REMOVED")
               for r in b.refs.get("homeless spawns", [])}

    def wild(q):   # spawned by a biome and owned by a faction that holds no town: a wild squad, whatever its faction is called (a faction of a settled people is not wild)
        return q.sid in spawned and not any(r.target in owners for r in q.refs.get("faction", []))
    keyed = {n for v in SPECIES.values() for n in v[3] | v[4]}
    all_an = {x.name for x in M.values() if x.type_name == "ANIMAL_CHARACTER"}
    keyed |= {n for n in all_an if any(re.search(r"%s" % re.escape(k), n) for k in keyed if k != n)}   # Tainted Garru is a Garru
    spec_all = dict(SPECIES)
    for key, (label, role) in CLASSES.items():
        mem = {n for n, c in cls_of.items() if c == key and n not in keyed}
        if mem:
            spec_all[key] = (label, role, None, mem, mem)
    for key, (label, role, facname, names, anames) in spec_all.items():
        fids = fid_by_name.get(facname, []) if facname else []
        # a mod race that carries a keyed name as a word (Tainted Garru for Garru) is the same kind of animal
        stem = {n for n in all_an if facname and n not in names and any(re.search(r"%s" % re.escape(k), n) for k in names)}
        names, anames = names | stem, anames | stem
        sqs, fcount = [], collections.Counter()
        for sid, (q, mname, mn, mx) in sq_main.items():
            if mname not in names or q.refs.get("world state") or re.search(r"forbidden|loner|lone|dead", q.name, re.I):
                continue
            if not (any(r.target in fids for r in q.refs.get("faction", [])) or wild(q)):
                continue
            sqs.append({"sid": sid, "name": q.name, "min": mn, "max": mx})
            fcount.update(r.target for r in q.refs.get("faction", []))
        if not sqs:
            continue
        fid = fids[0] if fids else sorted(fcount.items(), key=lambda x: (-x[1], x[0]))[0][0]
        anch = sorted({t for n in anames for t in home.get(n, ())})
        core = sorted({rg for n in anames for rg in regions_of.get(n, ())})
        hab = sorted(set(core) | {a for rg in core for a in adj.get(rg, ())})
        species[key] = {"label": label, "role": role, "fid": fid, "squads": sorted(sqs, key=lambda x: (-x["max"], x["sid"])), "anchors": anch,
                        "regions": core, "habitat": hab, "animals": sorted(names)}
    pts_all = [{"sid": k, "name": v["name"], "x": v["x"], "z": v["z"]} for k, v in sorted(ti.items())] + \
              [{"sid": s["sid"], "name": s["name"], "x": s["x"], "z": s["z"]} for s in sites]

    def d(a, b):
        return math.hypot(a["x"] - b["x"], a["z"] - b["z"])
    hmap = None
    try:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        hmap = Image.open(HEIGHT)
    except Exception:   # no heightmap: legs are judged by length only
        hmap = None

    def land(a, b):
        """The straight line a-b crosses at most SEA_SHARE of sea (36 samples of fullmap.tif height <= SEA_H)."""
        if hmap is None:
            return True
        n, sea = 36, 0
        for k in range(n + 1):
            t = k / n
            px = int((a["x"] + (b["x"] - a["x"]) * t + ORIGIN) / 18)
            pz = int((a["z"] + (b["z"] - a["z"]) * t + ORIGIN) / 18)
            sea += hmap.getpixel((max(0, min(hmap.size[0] - 1, px)), max(0, min(hmap.size[1] - 1, pz)))) <= SEA_H
        return sea / (n + 1) <= SEA_SHARE
    used_start = set()
    used_pts = set()
    herds = []
    for i, key in enumerate(HERDS):
        sp = species.get(key)
        if not sp:
            continue
        anch = set(sp["anchors"])
        hab = set(sp.get("habitat") or [])
        mode = "all"
        if hab:
            mode = "biome"
            core = set(sp.get("regions") or [])   # first the regions where the species really lives; neighbouring ones - if there are few points
            pool = [p for p in pts_all if at(p["x"], p["z"]) in core]
            if len(pool) < 4:
                pool = [p for p in pts_all if at(p["x"], p["z"]) in hab]
            if len(pool) < 4:   # top up with cells of the habitat regions (deterministic from SEED)
                cl = sorted(c for rg in sorted(hab) for c in cells.get(rg, ()))
                for n, (cx, cy) in enumerate(rng.sample(cl, min(len(cl), 12))):
                    rg = at(cx * PX - ORIGIN + PX / 2, cy * PX - ORIGIN + PX / 2)
                    pool.append({"sid": f"biome:{rg}:{n}", "name": rg, "x": int(cx * PX - ORIGIN + PX / 2), "z": int(cy * PX - ORIGIN + PX / 2)})
        elif len(anch) >= 4:
            mode = "towns"
            pool = [p for p in pts_all if p["sid"] in anch]
        else:
            pool = pts_all
        starts = [p for p in pool if p["sid"] not in used_start and p["sid"] not in used_pts] or [p for p in pool if p["sid"] not in used_start] or pool
        cur = rng.choice(starts)
        used_start.add(cur["sid"])
        route = [cur]
        for _ in range(3):
            last = route[-1]
            cand = [p for p in pool if p not in route and 15000 <= d(p, last) <= LEG_MAX and land(p, last)]
            fresh = [p for p in cand if p["sid"] not in used_pts]   # herds do not share route points if there is a choice
            cand = fresh or cand
            if not cand and mode == "biome":
                cand = [p for p in pool if p not in route and d(p, last) <= 75000 and land(p, last)]
            if not cand:
                cand = [p for p in pts_all if p not in route and 15000 <= d(p, last) <= 90000 and land(p, last)]
            cand.sort(key=lambda p: d(p, last))
            route.append(rng.choice(cand[:3]) if cand else rng.choice(pts_all))
        used_pts.update(p["sid"] for p in route)
        pred = next((k for k in FOLLOW.get(key, []) if k in species), None)
        herds.append({"id": f"h{i + 1}", "species": key, "pred": pred, "off": round(rng.uniform(0, 30), 1), "anchored": mode != "all", "habitat": mode,
                      "route": [{"sid": p["sid"], "name": p["name"], "x": p["x"], "z": p["z"]} for p in route]})
    hunters = [fid for n in HUNTER_NAMES for fid, e in sorted(traces.items()) if e["name"] == n and e.get("tiers")]
    out = {"_doc": "KMM_Herds data (tools/conductor/gen_herds.py). Do not edit by hand, except params.", "params": PARAMS, "species": species, "herds": herds,
           "hunters": hunters}
    write_json(OUT, out, ensure_ascii=False, indent=1)
    print("species (squads, anchors):", {k: (len(v["squads"]), len(v["anchors"])) for k, v in species.items()})
    print("regions:", {k: (len(v["regions"]), len(v["habitat"])) for k, v in species.items()})
    print("herds", len(herds), [(h["id"], h["species"], h["pred"], h["habitat"], [p["name"] for p in h["route"]]) for h in herds], "hunters", hunters)


if __name__ == "__main__":
    main()
