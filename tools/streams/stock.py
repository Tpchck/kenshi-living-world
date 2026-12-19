"""What the towns make and sell: rules/town_production.json (docs/ideas/synthesis.md E4), read by the code mod and gen_conductor.py.

The snapshot (what each town's own placed buildings make, what its resident traders sell) is derived on purpose - it reads
every zone file - and not by the build:
    python -I -X utf8 tools/streams/stock.py --production
The same run sets `mine` of rules/conductor_world.json town_info: metal buildings make a mine, a town with farms and neither
ore, smelter nor quarry is none, every other town keeps its flag (the floor: places whose buildings the zone files do not hold).
Goods = the hand list below (SIDs checked against gamedata.base, Newwworld.mod, Dialogue.mod, rebirth.mod) plus the catalog's food,
medicine and drugs. Never goods: the divine (origin imperial/chaos/xenos, budget.json wh_mods), Crafting Redux (2PN8*), the Relics
tree (KMM_Tech), data/catalog_excluded.json, and the top tier (build/elite_trophy_top.json, written by the build)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import json
import os
import re

ROOT = KMM_ROOT

# category -> wealth tier (0 poor, 1 middle, 2 rich) -> [(sid, name)]
GOODS = {
    "food": [
        [("50568-rebirth.mod", "Dried Gristle Flaps"), ("1016-gamedata.base", "Rice Bowl"), ("43957-rebirth.mod", "Gohan"),
         ("42334-changes_otto.mod", "Dried Meat"), ("43955-rebirth.mod", "Cooked Vegetables")],
        [("1946-gamedata.base", "Bread"), ("43956-rebirth.mod", "Chewsticks"), ("43961-rebirth.mod", "Dustwich"),
         ("43959-rebirth.mod", "Foodcube"), ("43960-rebirth.mod", "Meatwrap")],
        [("50518-Newwworld.mod", "Dried Fish"), ("50517-Newwworld.mod", "Thinfish"), ("42337-changes_otto.mod", "Ration Pack")],
    ],
    "med": [
        [("209-gamedata.base", "Basic First Aid Kit"), ("582-gamedata.base", "Medical Supplies")],
        [("515-gamedata.base", "Standard first aid kit"), ("1435-gamedata.base", "Splint Kit")],
        [("1359-gamedata.base", "Advanced First Aid Kit"), ("1436-gamedata.base", "Advanced Splint Kit")],
    ],
    "drugs": [
        [("42311-changes_otto.mod", "Grog"), ("43316-rebirth.mod", "Bloodrum")],
        [("42310-changes_otto.mod", "Sake"), ("1015-gamedata.base", "Cactus Rum")],
        [("1230-gamedata.base", "Hashish"), ("55-NewItemsGoR.mod", "Garru Dust")],
    ],
    "lux": [
        [("2292-gamedata.base", "Leather"), ("42316-changes_otto.mod", "Ceramic Bowl")],
        [("584-gamedata.base", "Fabrics"), ("1534063-Newwworld.mod", "Simple Rug")],
        [("585-gamedata.base", "Luxury Goods"), ("42330-changes_otto.mod", "Pearl Cup")],
    ],
    "metal": [
        [("1866-gamedata.base", "Raw Iron")],
        [("42159-gamedata.base", "Iron Plates"), ("42160-gamedata.base", "Copper Alloy Plates")],
        [("579-gamedata.base", "Steel bars")],
    ],
    "scrap": [
        [("42318-changes_otto.mod", "Gears"), ("43396-changes_otto.mod", "Hinge")],
        [("97090-rebirth.mod", "Spring Steel"), ("580-gamedata.base", "Building Material")],
        [("42164-gamedata.base", "Electrical Components")],
    ],
}
DIVINE_ORIGINS = ("imperial", "chaos", "xenos", "relic")


def banned_mod(mod, wh):
    m = mod or ""
    return m in wh or m.startswith("2PN8") or "KMM_Tech" in m or "Crafting" in m


def top_tier():
    """Top-tier sids to keep off the shelves (empty when rules/elite_trophy.json is off). Fails loudly when the rule is on
    and the build has not produced the list yet: a silent empty set would put T5 and RELIC back into shops."""
    cfg = json.load(open(os.path.join(ROOT, "rules", "elite_trophy.json"), encoding="utf-8"))
    if not cfg.get("enabled"):
        return set()
    p = os.path.join(ROOT, "build", "elite_trophy_top.json")
    if not os.path.exists(p):
        raise RuntimeError("stock: rules/elite_trophy.json is on but build/elite_trophy_top.json is missing; run the build first")
    d = json.load(open(p, encoding="utf-8"))
    if not d.get("enabled") or not d.get("sids"):
        raise RuntimeError("stock: build/elite_trophy_top.json is stale or empty; run the build first")
    return set(d["sids"])


# Goods learn the mod items by item function (catalog group), not by hand: the hand list above stays the base of each tier,
# the catalog adds every food, first-aid and drink/drug item of the merged game that passes the same gate as gear. Tier of the
# catalog (T0 -> poor, T1 -> middle, T2 and T3 -> rich). Not goods: served-dish copies (a dish, not a ware: Hashish (Served) is
# contraband food), human meat, cannibal and soul mods (forbidden race), contracts, daggers, blood bags; value caps keep the
# royal and relic prices out of an ordinary shelf.
CATALOG_GOODS = {"food": ("item:food", 2500), "med": ("item:medical", 7000), "drugs": ("item:drug", 5000)}
GOODS_DENY = re.compile(r"served|human|cannib|dnu|dagger|contract|blood|test|dummy|crispworm|termite|mudsnack", re.I)
GOODS_DENY_MODS = ("Soulbody", "SimpleCannibalism", "ServingAlcoholAndHashish", "KMM_")
_GOODS = {}


def goods():
    """GOODS plus the catalog's food, medical and drink/drug items by item function; cached. Same shape as GOODS."""
    if _GOODS:
        return _GOODS
    cat = json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]
    exc = json.load(open(os.path.join(ROOT, "data", "catalog_excluded.json"), encoding="utf-8")).get("items", [])
    excl = {x["sid"] if isinstance(x, dict) else x for x in exc}
    wh = set(json.load(open(os.path.join(ROOT, "rules", "budget.json"), encoding="utf-8"))["wh_mods"])
    top = top_tier()
    have = {sid for tiers in GOODS.values() for t in tiers for sid, _ in t}
    add = {c: [[], [], []] for c in CATALOG_GOODS}
    for i in sorted(cat, key=lambda i: i["sid"]):
        for c, (grp, cap) in CATALOG_GOODS.items():
            if i["group"] != grp or i["sid"] in have or i["sid"] in excl or i["sid"] in top or i.get("race_lock"):
                continue
            mod = i.get("mod") or ""
            if banned_mod(mod, wh) or any(m in mod or i["sid"].endswith("-" + m + ".mod") for m in GOODS_DENY_MODS):
                continue
            if not 0 < (i.get("value") or 0) <= cap or GOODS_DENY.search(i["name"]) or str(i.get("origin", "")).startswith(DIVINE_ORIGINS):
                continue
            if not re.search(r"[A-Za-z]", i["name"]) or i.get("nonlatin"):
                continue
            add[c][min(int(i["tier"][1]), 2)].append((i["sid"], i["name"]))
    for c, tiers in GOODS.items():
        _GOODS[c] = [list(t) + add.get(c, [[], [], []])[k] for k, t in enumerate(tiers)]
    return _GOODS


PRODUCTION = os.path.join(ROOT, "rules", "town_production.json")
TOWN_RADIUS = 3000          # world units around a town's position; the nearest placed town owns a building
MAKES = {"metal": ("Raw Iron", "Copper", "Iron Plates", "Steel Bars"), "stone": ("Raw Stone", "Building Material"),
         "food": ("Riceweed", "Wheatstraw", "Purple Wheatstraw", "Greenfruit", "Purplefruit", "Cactus", "Strawflour",
                  "Purple Strawflour", "Bread", "Dried Fish"),
         "drugs": ("Hashish", "Garru Dust"), "armor": ("Armour Plating",)}
NOT_WORK = ("Campfire",)    # a cooking fire is no farm
RECYCLER = 14               # functionality "function" of the item furnace: it melts gear down, it is no mine


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != (2147483647,) * 3]


def building_makes(M, sid):
    """Production categories of one BUILDING record (the items its functionality produces)."""
    b = M.get(sid)
    if b is None or b.type_name != "BUILDING" or any(w in (b.name or "") for w in NOT_WORK):
        return set()
    out = set()
    for r in _live(b.refs.get("functionality", [])):
        f = M.get(r.target)
        if f is None or f.values.get("function") == RECYCLER:
            continue
        names = {M[p.target].name for p in _live(f.refs.get("produces", [])) if p.target in M}
        out.update(c for c, items in MAKES.items() if names & set(items))
    return out


def attribute(M, instances, towns):
    """instances [(building sid, x, z)], towns {sid: (x, z)} -> {town: {category: buildings}}."""
    import collections
    made, kinds = collections.defaultdict(collections.Counter), {}
    for sid, x, z in instances:
        if sid not in kinds:
            kinds[sid] = building_makes(M, sid)
        if not kinds[sid] or not towns:
            continue
        d, t = min(((x - p[0]) ** 2 + (z - p[1]) ** 2, t) for t, p in towns.items())
        if d <= TOWN_RADIUS ** 2:
            made[t].update(kinds[sid])
    return {t: dict(sorted(c.items())) for t, c in made.items()}


def sells(M, town):
    """Stock categories the traders living in the town sell (resident and bar trader squads -> vendor lists)."""
    cat_of = {sid: c for c, tiers in goods().items() for t in tiers for sid, _ in t}
    out = set()
    for c in ("residents", "bar squads", "default resident"):
        for r in _live(M[town].refs.get(c, [])):
            q = M.get(r.target)
            if q is None or not q.values.get("is trader"):
                continue
            holders = [q] + [M[m.target] for k in ("leader", "squad") for m in _live(q.refs.get(k, [])) if m.target in M]
            for h in holders:
                for v in _live(h.refs.get("vendors", [])):
                    lst = M.get(v.target)
                    for rs in (lst.refs.values() if lst is not None else ()):
                        out.update(cat_of[x.target] for x in _live(rs) if x.target in cat_of)
    return sorted(out)


def mine_flag(row, old):
    """The conductor's `mine` of one town from its snapshot row; `old` is the floor."""
    makes = (row or {}).get("makes", {})
    if makes.get("metal"):
        return True
    if makes.get("food") and not makes.get("stone"):
        return False
    return old


def town_production():
    if not os.path.exists(PRODUCTION):
        return {}
    return json.load(open(PRODUCTION, encoding="utf-8"))["towns"]


def derive_production(ctx):
    """Reads the final zone state of the load order and rewrites the snapshot and the mine flags (run on purpose)."""
    import sys
    for p in ("tools", os.path.join("tools", "build"), os.path.join("tools", "conductor")):
        sys.path.append(os.path.join(ROOT, p))
    import glob
    import gear_reach
    import gen_conductor
    import kmod
    import zone_fix
    from paths import write_json
    chain = list(zone_fix.layers())
    chain.append(("KMM_Fix", {os.path.basename(f): f for f in glob.glob(os.path.join(ROOT, "build", "KMM_Fix", "leveldata", "*.zone"))}))
    final = {}
    for _, zones in chain:
        for z, f in zones.items():
            for it in kmod.read(f).items:
                if it.type_name == "INSTANCE_COLLECTION":
                    for ins in it.instances:
                        final[(z, ins.id)] = (ins.target, ins.pos[0], ins.pos[2])
    M, placed = ctx.M, gear_reach.placed_towns(ctx)
    pos = {t: p for t, p in gen_conductor.town_positions(ctx.lo).items() if t in placed and t in M}
    made = attribute(M, [v for v in final.values() if v[0]], pos)
    world_path = os.path.join(ROOT, "rules", "conductor_world.json")
    raw = open(world_path, "rb").read()
    world = json.loads(raw.decode("utf-8"))
    rows = {}
    for t in sorted(set(world["town_info"]) & set(pos)):
        row = {"name": world["town_info"][t]["name"], "makes": made.get(t, {}), "sells": sells(M, t)}
        if row["makes"] or row["sells"]:
            rows[t] = row
    write_json(PRODUCTION, {"_generated": "tools/streams/stock.py --production, do not edit", "towns": rows},
               ensure_ascii=False, indent=1, sort_keys=True)
    on = off = 0
    for t, info in world["town_info"].items():
        new = mine_flag(rows.get(t), info["mine"])
        on, off = on + (new and not info["mine"]), off + (info["mine"] and not new)
        info["mine"] = new
    text = json.dumps(world, ensure_ascii=False, indent=1) + ("\n" if raw.endswith(b"\n") else "")
    open(world_path, "w", encoding="utf-8", newline="\r\n" if b"\r\n" in raw else "\n").write(text)
    print(f"production: {len(rows)} towns, {sum(1 for r in rows.values() if r['makes'])} with buildings; mine +{on} -{off}")


if __name__ == "__main__":
    import sys
    if sys.argv[1:] != ["--production"]:
        sys.exit(__doc__)
    sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
    import kmm_build
    c = kmm_build.Ctx()
    import kmod
    for _, mod in kmm_build.DATA_STREAMS:
        q = os.path.join(ROOT, "build", mod, mod + ".mod")
        if os.path.exists(q):
            kmod.apply(c.M, kmod.read(q))
    c._reindex()
    derive_production(c)
