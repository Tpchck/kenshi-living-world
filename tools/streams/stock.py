"""Поток STOCK — генератор списков вещей для материализации складов (build/KMM_Stock/scripts/kmm_stock_items.lua).
Lua-поток: записей FCS не создаёт и чужих полей не меняет. Запуск (офлайн, < 5 с):
    python -I -X utf8 tools/streams/stock.py
Источники: data/catalog.json (оружие/броня: тир, происхождение), data/wardrobe_tiers.json (пулы брони фракций),
ванильные ITEM (еда, медицина, наркотики, роскошь, металл, скрап) — список ниже (SID проверены по gamedata.base,
Newwworld.mod, Dialogue.mod, rebirth.mod).
Исключено всегда: «божественное» (origin imperial/chaos/xenos, моды budget.json wh_mods), Crafting Redux (2PN8*),
дерево Relics (KMM_Tech), вещи вне каталога и из data/catalog_excluded.json — склад их не производит и в лавки не кладёт,
бюджет 2 % не трогается. При включённом rules/elite_trophy.json исключён и верхний ярус после нормализации ARMS
(build/elite_trophy_top.json, пишет поток fix): лавки не получают T5 и RELIC и через рантайм. Таблицу перегенерирует
сборка (tools/build/kmm_build.py) после потоков данных.
`production` (docs/ideas/synthesis.md E4): what each town's own placed buildings make and what its resident traders sell,
read from rules/town_production.json. That snapshot is derived on purpose (it reads every zone file), not by the build:
    python -I -X utf8 tools/streams/stock.py --production
It also sets `mine` of rules/conductor_world.json town_info (the flag the conductor's ore nodes, and so the store's metal,
come from): metal buildings make a mine, a town with farms and neither ore, smelter nor quarry is none, every other town
keeps its flag (the floor: places whose buildings the zone files do not hold).
Also writes `law`: which stock goods each faction's trade culture bans (ITEMS_CULTURE "illegal goods") or never spawns
("forbidden items"). Faction culture only: by fcs.def a town culture overrides price multipliers alone. This table is the one
source of contraband in the stock model and the runtime."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import json
import os
import re

ROOT = KMM_ROOT
OUT = os.path.join(ROOT, "build", "KMM_Stock", "scripts", "kmm_stock_items.lua")
ITEM, WEAPON, ARMOUR = 4, 2, 3  # itemType для gamedata:getData(sid, type)

# категория → ярус богатства (0 бедный, 1 средний, 2 богатый) → [(sid, имя)]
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
PER_TIER_ARMOUR, PER_TIER_WEAPON, GLOBAL_WEAPON = 10, 6, 24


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


def build():
    cat = {i["sid"]: i for i in json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]}
    exc = json.load(open(os.path.join(ROOT, "data", "catalog_excluded.json"), encoding="utf-8")).get("items", [])
    excl = set(x["sid"] if isinstance(x, dict) else x for x in exc)
    wh = set(json.load(open(os.path.join(ROOT, "rules", "budget.json"), encoding="utf-8"))["wh_mods"])
    tiers = json.load(open(os.path.join(ROOT, "data", "wardrobe_tiers.json"), encoding="utf-8"))["factions"]

    top = top_tier()

    def ok(sid):
        i = cat.get(sid)
        return bool(i) and sid not in excl and sid not in top and not str(i.get("origin", "")).startswith(DIVINE_ORIGINS) and not banned_mod(i.get("mod"), wh) \
            and not i.get("race_lock")

    armour = {}
    for fname, ft in sorted(tiers.items()):
        row = []
        for t in ("T0", "T1", "T2", "T3"):
            pool = []
            groups = sorted((ft.get(t) or {}).items())
            k = 0
            while len(pool) < PER_TIER_ARMOUR and any(k < len(l) for _, l in groups):  # по кругу по слотам — разнообразие
                for _, l in groups:
                    if k < len(l) and ok(l[k]) and l[k] not in pool and len(pool) < PER_TIER_ARMOUR:
                        pool.append(l[k])
                k += 1
            row.append(pool)
        armour[fname] = row
    weapons_g = []
    for t in ("T0", "T1", "T2", "T3"):
        lst = sorted((i for i in cat.values() if i["type"] == "WEAPON" and i["tier"] == t and ok(i["sid"])
                      and not str(i.get("origin", "")).startswith("culture:")), key=lambda i: (-i.get("stat_score", 0), i["sid"]))
        weapons_g.append([i["sid"] for i in lst[:GLOBAL_WEAPON]])
    weapons_c = {}
    for i in sorted(cat.values(), key=lambda i: (-i.get("stat_score", 0), i["sid"])):
        o = str(i.get("origin", ""))
        if i["type"] == "WEAPON" and o.startswith("culture:") and ok(i["sid"]):
            row = weapons_c.setdefault(o[8:], [[], [], [], []])
            ti = int(i["tier"][1])
            if len(row[ti]) < PER_TIER_WEAPON:
                row[ti].append(i["sid"])
    return armour, weapons_g, weapons_c


LAW_TYPES = ("FACTION", "ITEMS_CULTURE")


def law_view(ctx=None):
    """sid -> record (factions and trade cultures only) as the game sees them. In the build: the streams' view plus the late
    world mods. Standalone: the load order layers plus the built KMM mods."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
    import kmod

    def only(m):
        return kmod.ModFile(items=[i for i in m.items if i.type_name in LAW_TYPES])

    if ctx is not None:
        view = {sid: kmod._copy(it) for sid, it in ctx.M.items() if it.type_name in LAW_TYPES}
        for _, m in ctx.late:
            kmod.apply(view, only(m))
        return view
    import glob
    import ctx as _ctx
    _, van, base, wh = _ctx.load()
    view = {}
    for _, m, _ in van + base + wh:
        if m is not None:
            kmod.apply(view, only(m))
    for p in sorted(glob.glob(os.path.join(ROOT, "build", "KMM_*", "KMM_*.mod"))):
        kmod.apply(view, only(kmod.read(p)))
    return view


def law_table(view):
    """(cultures, factions): culture sid -> (name, [illegal goods], [forbidden goods], [illegal goods with a trade price of the culture]), limited to the stock goods; faction
    sid -> culture sid. Cultures that name no stock good are left out. Sorted, so the output does not depend on load details."""
    goods_ = {sid for tiers in goods().values() for t in tiers for sid, _ in t}
    cultures, factions = {}, {}
    for fid in sorted(view):
        fac = view[fid]
        if fac.type_name != "FACTION":
            continue
        for sid in sorted(r.target for r in fac.refs.get("trade culture", [])):
            cul = view.get(sid)
            if cul is None or cul.type_name != "ITEMS_CULTURE":
                continue
            ill = sorted(goods_ & {r.target for r in cul.refs.get("illegal goods", [])})
            forb = sorted(goods_ & {r.target for r in cul.refs.get("forbidden items", [])})
            if ill or forb:
                # the culture's own "trade prices" entry of a banned good is its black-market price: our contraband factor yields to it
                priced = sorted(set(ill) & {r.target for r in cul.refs.get("trade prices", [])})
                cultures[sid] = (cul.name, ill, forb, priced)
                factions[fid] = sid
            break
    return cultures, factions


def lua_law(cultures, factions):
    def lua_set(lst):
        return "{" + ",".join(f"[{lua_str(x)}]=true" for x in lst) + "}"
    out = [" law = {", "  culture = {"]
    for sid in sorted(cultures):
        name, ill, forb, priced = cultures[sid]
        out.append(f"  [{lua_str(sid)}] = {{ name = {lua_str(name)}, illegal = {lua_set(ill)}, forbidden = {lua_set(forb)}, priced = {lua_set(priced)} }},")
    out += ["  },", "  faction = {"]
    out += [f"  [{lua_str(f)}] = {lua_str(factions[f])}," for f in sorted(factions)]
    names = {sid: name for tiers in goods().values() for t in tiers for sid, name in t}
    banned = sorted({sid for _, ill, _, _ in cultures.values() for sid in ill})
    out += ["  },", "  names = {"]
    out += [f"  [{lua_str(sid)}] = {lua_str(names[sid])}," for sid in banned]
    out += ["  },", " },"]
    return out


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


def lua_production(rows):
    out = [" production = {"]
    for t in sorted(rows):
        makes = ",".join(f"{c}={n}" for c, n in sorted(rows[t]["makes"].items()))
        sold = ",".join(f"{c}=true" for c in rows[t]["sells"])
        out.append(f"  [{lua_str(t)}] = {{ makes = {{{makes}}}, sells = {{{sold}}} }},")
    out.append(" },")
    return out


def lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def lua_list(lst):
    return "{" + ",".join(lua_str(x) for x in lst) + "}"


def main(ctx=None):
    armour, wg, wc = build()
    cultures, factions = law_table(law_view(ctx))
    if not any(ill for _, ill, _, _ in cultures.values()):
        raise RuntimeError("stock: no trade culture bans any stock good; the law table would make everything legal")
    out = ["-- KMM_Stock: списки вещей для лавок/ящиков. СГЕНЕРИРОВАНО tools/streams/stock.py — не править руками.",
           "-- Без «божественного» (imperial/chaos/xenos, WH-моды), Crafting Redux и дерева Relics (KMM_Tech).",
           f"return {{ type = {{ ITEM = {ITEM}, WEAPON = {WEAPON}, ARMOUR = {ARMOUR} }},", " goods = {"]
    for c, tiers in goods().items():
        out.append(f"  {c} = {{" + ",".join(lua_list([s for s, _ in t]) for t in tiers) + "},")
    out.append(" },")
    out.append(" weapons = {" + ",".join(lua_list(t) for t in wg) + "},")
    out.append(" weapons_culture = {")
    for f, row in sorted(wc.items()):
        out.append(f"  [{lua_str(f)}] = {{" + ",".join(lua_list(t) for t in row) + "},")
    out.append(" },")
    out.append(" armour = {")
    for f, row in sorted(armour.items()):
        out.append(f"  [{lua_str(f)}] = {{" + ",".join(lua_list(t) for t in row) + "},")
    out.append(" },")
    out += lua_law(cultures, factions)
    out += lua_production(town_production())
    out.append("}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    na = sum(len(t) for r in armour.values() for t in r)
    print(f"{OUT}: goods {sum(len(t) for v in goods().values() for t in v)} (hand {sum(len(t) for v in GOODS.values() for t in v)}), weapons {sum(len(t) for t in wg)} + culture "
          f"{sum(len(t) for r in wc.values() for t in r)} ({len(wc)} cultures), armour {na} ({len(armour)} factions), "
          f"law {len(cultures)} cultures / {len(factions)} factions")


def check():
    """Офлайн-проверка списков: ванильные SID товаров существуют как ITEM; в оружии/броне нет «божественного» и CR."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import kmod
    data = r"C:\Program Files (x86)\Steam\steamapps\common\Kenshi\data"
    merged = {}
    for f in ("gamedata.base", "Newwworld.mod", "Dialogue.mod", "rebirth.mod"):
        kmod.apply(merged, kmod.read(os.path.join(data, f)))
    errs = []
    for c, tiers in GOODS.items():
        for t in tiers:
            for sid, nm in t:
                it = merged.get(sid)
                if not it or kmod.type_name(it.type) != "ITEM":
                    errs.append(f"{c}: {sid} ({nm}) нет ITEM в ванили")
    cat = {i["sid"]: i for i in json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]}
    armour, wg, wc = build()
    for sid in [x for r in armour.values() for t in r for x in t] + [x for t in wg for x in t] + [x for r in wc.values() for t in r for x in t]:
        i = cat.get(sid)
        if not i or str(i.get("origin", "")).startswith(DIVINE_ORIGINS) or str(i.get("mod", "")).startswith("2PN8"):
            errs.append(f"gear: {sid} вне каталога или «божественное»/CR")
    for e in errs:
        print("ERROR", e)
    print(f"stock check: {len(errs)} errors")
    return 1 if errs else 0


if __name__ == "__main__":
    import sys
    if "--check" in sys.argv:
        sys.exit(check())
    if "--production" in sys.argv:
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
    main()
