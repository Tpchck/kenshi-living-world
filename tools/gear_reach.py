r"""Where each armour and weapon model can actually be found in the world (read only).

A model is counted only through a chain that ends in the running world:
  worn     a CHARACTER with the model in "clothing"/"weapons" that is a member of a squad the world spawns, with a chance of
           at least min_chance.worn (clothing: val1 normalised over the items of the same slot, fcs.def; weapons: val2 %)
  loot     a VENDOR_LIST used as TOWN "loot spawn", as storage of a non-trader squad, or as FACTION "item spawns ...",
           with a per-roll weight share of at least min_chance.loot (val0 is relative chance, fcs.def)
  shop     a VENDOR_LIST a trader squad sells from
  artifact an ARTIFACTS record (the vanilla one-of-a-kind placement in ruins)
  craft    RESEARCH "enable armour"/"enable weapon type" or a bench recipe
A squad is spawned by the world when a placed TOWN, BIOME_GROUP/BIOMES, FACTION_CAMPAIGN, ROAD, BUILDING or diplomatic
assault lists it, or another such squad lists it as housemates, slaves, prisoners or a choose-from list. A town is placed
when the level data holds its position, a region or a squad uses it as a nest, or a placed town overrides into it.
Player starts (NEW_GAME_STARTOFF) and faction-level default lists do not count. Records the game rejects, towns flagged
REMOVED and deleted or zero-weight spawn entries do not count.

    python -I -X utf8 tools\gear_reach.py            table for the current build (reads build/KMM_*.mod, writes nothing)
    python -I -X utf8 tools\gear_reach.py <save>     plus what is physically present in that save
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import json
import os
import sys

ROOT = KMM_ROOT
sys.path.insert(0, os.path.join(ROOT, "tools"))
import kmod  # noqa: E402

GUARD = os.path.join(ROOT, "rules", "gear_guard.json")
MAXI = 2147483647
WORLD = ("worn", "loot", "artifact")            # sources that do not depend on a shop or on the player's bench
SQUAD_FROM = {"TOWN": ("residents", "bar squads", "default resident", "roaming squads"),
              "BIOME_GROUP": ("homeless spawns",), "BIOMES": ("homeless spawns",),
              "FACTION_CAMPAIGN": ("squads to use",), "ROAD": ("spawns",), "BUILDING": ("spawns", "squad"),
              "SINGLE_DIPLOMATIC_ASSAULT": ("main squad",)}
SQUAD_NEXT = ("housemates", "slaves", "prisoners", "choosefrom list")
MEMBERS = ("leader", "squad", "squad2", "choosefrom list")
GEAR = ("ARMOUR", "WEAPON", "CROSSBOW", "CONTAINER")   # T-009 step 4: crossbows and backpacks are seen too (belts and necks are ARMOUR slots)


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def placed_towns(ctx):
    """Sids of towns that exist in the world: positioned in level data (vanilla, mods, build/KMM_*), used as a nest, or reached
    through "override town" from such a town. Not flagged REMOVED. Cached on the context."""
    got = getattr(ctx, "_placed_towns", None)
    if got is not None:
        return got
    import glob
    sys.path.insert(0, os.path.join(ROOT, "tools", "conductor"))
    import gen_conductor
    placed = set(gen_conductor.town_positions(ctx.lo))
    for p in glob.glob(os.path.join(ROOT, "build", "KMM_*", "leveldata", "leveldata.level")):
        for it in kmod.read(p).items:
            if it.type_name == "GAMESTATE_TOWN_INSTANCE_LIST":
                placed.update(ins.target for ins in it.instances if ins.target)
    for tname in ("BIOME_GROUP", "BIOMES"):
        for b in ctx.all(tname):
            placed.update(r.target for r in _live(b.refs.get("nests", [])))
    for sq in ctx.all("SQUAD_TEMPLATE"):
        placed.update(r.target for r in _live(sq.refs.get("nest", [])))
    live = {t.sid: t for t in ctx.all("TOWN") if t.values.get("REMOVED") is not True}
    todo = [t for t in placed if t in live]
    placed = set(todo)
    while todo:
        for r in _live(live[todo.pop()].refs.get("override town", [])):
            if r.target in live and r.target not in placed:
                placed.add(r.target)
                todo.append(r.target)
    ctx._placed_towns = placed
    return placed


def reach(ctx):
    """-> {item sid: {source kind: count}} for every ARMOUR and WEAPON that has at least one source."""
    M = ctx.M

    def typ(sid):
        it = M.get(sid)
        return it.type_name if it is not None and ctx.in_game(sid) else None

    towns = placed_towns(ctx)
    squads = set()
    for tname, cats in SQUAD_FROM.items():
        for it in ctx.all(tname):
            if tname == "TOWN" and it.sid not in towns:
                continue
            for cat in cats:
                for r in _live(it.refs.get(cat, [])):
                    if "homeless" in cat and not (0 < r.v0 < MAXI):
                        continue
                    if typ(r.target) == "SQUAD_TEMPLATE":
                        squads.add(r.target)
    todo = list(squads)
    while todo:
        sq = M[todo.pop()]
        for cat in SQUAD_NEXT:
            for r in _live(sq.refs.get(cat, [])):
                if typ(r.target) == "SQUAD_TEMPLATE" and r.target not in squads:
                    squads.add(r.target)
                    todo.append(r.target)
    chars, shop_lists, loot_lists = set(), set(), set()
    for q in squads:
        sq = M[q]
        trader = bool(sq.values.get("is trader"))
        mem = set()
        for cat in MEMBERS:
            for r in _live(sq.refs.get(cat, [])):
                if typ(r.target) in ("CHARACTER", "ANIMAL_CHARACTER"):
                    mem.add(r.target)
        chars |= mem
        own = {r.target for r in _live(sq.refs.get("vendors", []))}
        for c in mem:
            own |= {r.target for r in _live(M[c].refs.get("vendors", []))}
        (shop_lists if trader else loot_lists).update(v for v in own if typ(v) == "VENDOR_LIST")
    for c in ctx.all("FACTION_CAMPAIGN"):
        chars.update(r.target for r in _live(c.refs.get("special leader", [])) if typ(r.target) == "CHARACTER")
    for u in ctx.all("UNIQUE_SQUAD_TEMPLATE"):
        for cat in ("leader", "squad"):
            chars.update(r.target for r in _live(u.refs.get(cat, [])) if typ(r.target) == "CHARACTER")
    todo = list(chars)
    while todo:
        for r in _live(M[todo.pop()].refs.get("unique replacement spawn", [])):
            if typ(r.target) == "CHARACTER" and r.target not in chars:
                chars.add(r.target)
                todo.append(r.target)
    for t in towns:
        loot_lists.update(r.target for r in _live(M[t].refs.get("loot spawn", [])) if typ(r.target) == "VENDOR_LIST")
    for f in ctx.all("FACTION"):
        for cat, refs in f.refs.items():
            if cat.startswith("item spawns"):
                loot_lists.update(r.target for r in _live(refs) if typ(r.target) == "VENDOR_LIST")
    out = collections.defaultdict(collections.Counter)
    mc = min_chance()

    def add(kind, refs, chance=None):
        for r in _live(refs):
            if typ(r.target) in GEAR and (chance is None or chance(r)):
                out[r.target][kind] += 1

    for c in chars:
        it = M[c]
        cl = [r for r in _live(it.refs.get("clothing", [])) if typ(r.target) == "ARMOUR" and r.v0 > 0 and r.v1 > 0]
        slot_sum = collections.Counter()
        for r in cl:
            slot_sum[M[r.target].values.get("slot")] += r.v1
        add("worn", cl, lambda r: r.v1 / max(100.0, slot_sum[M[r.target].values.get("slot")]) >= mc["worn"])
        wp = [r for r in _live(it.refs.get("weapons", [])) if r.v0 > 0 and (r.v2 > 0 or r.v1 == 0)]
        wsum = collections.Counter()
        for r in wp:
            wsum[r.v1] += r.v2 or 100        # vanilla (1, 0, 0) row: always carried
        add("worn", wp, lambda r: (r.v2 or 100) / max(100.0, wsum[r.v1]) >= mc["worn"])        # quantity, slot, absolute chance
        add("worn", it.refs.get("weapon", []))                                        # ANIMAL_CHARACTER
        add("worn", it.refs.get("crossbows", []), lambda r: r.v0 > 0 and r.v1 / 100.0 >= mc["worn"])   # crossbows: v1 is the chance (fcs.def)
        add("worn", it.refs.get("backpack", []), lambda r: r.v0 > 0 and r.v1 / 100.0 >= mc["worn"])   # backpack: v1 is the chance
    for kind, lists in (("loot", loot_lists), ("shop", shop_lists)):
        for v in lists:
            for cat in ("clothing", "weapons"):
                refs = [r for r in _live(M[v].refs.get(cat, [])) if r.v0 > 0]
                tot = float(sum(r.v0 for r in refs)) or 1.0
                add(kind, refs, (lambda r, tot=tot: r.v0 / tot >= mc["loot"]) if kind == "loot" else None)
    for a in ctx.all("ARTIFACTS"):
        for refs in a.refs.values():
            add("artifact", refs)
    for r_ in ctx.all("RESEARCH"):
        add("craft", r_.refs.get("enable armour", []))
        add("craft", r_.refs.get("enable weapon type", []))
    for b in ctx.all("BUILDING_FUNCTIONALITY"):
        add("craft", b.refs.get("armour crafts", []))
        add("craft", b.refs.get("weapon types", []))
    return out


def min_chance():
    try:
        d = json.load(open(GUARD, encoding="utf-8")).get("min_chance", {})
    except (OSError, ValueError):
        d = {}
    return {"worn": float(d.get("worn", 0.05)), "loot": float(d.get("loot", 0.005))}


def in_world(src):
    return any(src.get(k) for k in WORLD)


def summary(ctx, tiers=("T5", "RELIC")):
    """-> (rows, counts). rows: [(tier, type, sid, name, sources)] for the given tiers; counts: Counter of (tier, type, state)."""
    import arms_audit
    plan = arms_audit.plan(ctx)["plan"]
    R = reach(ctx)
    rows, cnt = [], collections.Counter()
    for sid, p in sorted(plan.items()):
        if p["t1"] not in tiers or sid not in ctx.M or not ctx.in_game(sid):
            continue
        it = ctx.M[sid]
        src = dict(R.get(sid, {}))
        state = "world" if in_world(src) else "shop only" if src.get("shop") else "craft only" if src.get("craft") else "nowhere"
        rows.append((p["t1"], it.type_name, sid, it.name, src))
        cnt[(p["t1"], it.type_name, state)] += 1
    return rows, cnt


def measure(ctx, tiers=("T5", "RELIC")):
    """-> (rows, {"<tier> <type>": {"models_in_world": n, "worn_refs": n}})."""
    rows, _ = summary(ctx, tiers)
    m = {}
    for t, ty, sid, name, src in rows:
        d = m.setdefault(t + " " + ty, {"models_in_world": 0, "worn_refs": 0})
        d["models_in_world"] += 1 if in_world(src) else 0
        d["worn_refs"] += src.get("worn", 0)
    return rows, m


def guard(ctx):
    """Build check (rules/gear_guard.json) -> list of error strings. Fails the build when top-tier gear thins out in the
    world below the floors, or when a model taken off the shelves is left with no source at all."""
    import json
    cfg = json.load(open(GUARD, encoding="utf-8"))
    if not cfg.get("enabled"):
        return []
    rows, m = measure(ctx, tuple(cfg["tiers"]))
    errs = []
    for k, floor in sorted(cfg["floors"].items()):
        for f, v in sorted(floor.items()):
            have = m.get(k, {}).get(f, 0)
            if have < v:
                errs.append(f"СНАРЯЖЕНИЕ: {k} {f} = {have}, ниже порога {v} (rules/gear_guard.json, tools/gear_reach.py)")
    by = {r[2]: r for r in rows}
    lock_p = os.path.join(ROOT, cfg.get("lock_file", "rules/gear_world_lock.json"))
    if cfg.get("lock_tiers") and os.path.exists(lock_p):
        lock = json.load(open(lock_p, encoding="utf-8"))["models"]
        for sid, (tier, name) in sorted(lock.items()):
            r = by.get(sid)
            if r is None or not in_world(r[4]):
                errs.append(f"СНАРЯЖЕНИЕ: {tier} «{name}» {sid} пропал из мира (замок rules/gear_world_lock.json)")
    top_p = os.path.join(ROOT, "build", "elite_trophy_top.json")
    stock_p = os.path.join(ROOT, "build", "KMM_Stock", "scripts", "kmm_stock_items.lua")
    if os.path.exists(top_p) and os.path.exists(stock_p):
        import re
        top = json.load(open(top_p, encoding="utf-8"))
        if top.get("enabled"):
            leak = sorted(set(re.findall(r'"([^"]+)"', open(stock_p, encoding="utf-8").read())) & set(top.get("sids", ())))
            if leak:
                errs.append(f"СНАРЯЖЕНИЕ: таблица рантайма Stock кладёт в лавки {len(leak)} вещей верхнего яруса, напр. {leak[:3]}"
                            " (перегенерировать tools/streams/stock.py после сборки)")
    drops = os.path.join(ROOT, "build", "elite_trophy_drops.json")   # written by tools/streams/elite_trophy.py in this build
    if os.path.exists(drops):
        for sid, names in sorted(json.load(open(drops, encoding="utf-8")).items()):
            r = by.get(sid)
            if r is not None and not in_world(r[4]) and not r[4].get("shop"):
                errs.append(f"СНАРЯЖЕНИЕ: «{r[3]}» {sid} снято с продажи (списки {sorted(set(names))[:3]}) и больше нигде в мире не встречается")
    # a shop list with "weapon manufacturers" and no live "weapons" hangs the game when its town loads (playtest 2026-11-17);
    # no vanilla or mod shop has one, so any such list on a squad or character is a build error
    M = ctx.M
    for it in ctx.all("SQUAD_TEMPLATE") + ctx.all("CHARACTER"):
        for r in it.refs.get("vendors", []):
            v = M.get(r.target)
            if v is None or v.type_name != "VENDOR_LIST" or not v.refs.get("weapon manufacturers"):
                continue
            if not any(w.target in M and w.v0 > 0 for w in v.refs.get("weapons", [])):
                errs.append(f"ЛАВКА: «{it.name}» продаёт из «{v.name}» {v.sid}: есть weapon manufacturers, нет оружия (зависание при загрузке города)")
    # an ITEM a vendor list can put on a shelf must have an inventory footprint: a bar restocking WANTED posters without one
    # hung the game in Inventory::autoArrange (playtest 2026-11-17, stack from the KMM_Native hang watchdog)
    bad = {}
    for v in ctx.all("VENDOR_LIST"):
        for rs in v.refs.values():
            for r in rs:
                t = M.get(r.target)
                if t is None or t.type_name != "ITEM" or r.target in bad:
                    continue
                w, h = t.values.get("inventory footprint width"), t.values.get("inventory footprint height")
                if not (isinstance(w, int) and isinstance(h, int) and w > 0 and h > 0):
                    bad[r.target] = (t.name, v.name)
    for sid, (n, vn) in sorted(bad.items()):
        errs.append(f"ЛАВКА: предмет «{n}» {sid} в списке «{vn}» без размера в инвентаре (зависание в Inventory::autoArrange)")
    return errs


def save_presence(save_dir):
    """-> Counter of base data sids of every item instance in the save (worn, carried, stored)."""
    import glob
    have = collections.Counter()
    for p in glob.glob(os.path.join(save_dir, "platoon", "*")) + glob.glob(os.path.join(save_dir, "zone", "*")):
        try:
            items = kmod.read(p).items
        except Exception:
            continue
        for it in items:
            b = it.values.get("base data sid") if it.type_name == "INVENTORY_ITEM_STATE" else None
            if b:
                have[b] += 1
    return have


def build_ctx(skip=()):
    """Context with the mods of the current build applied (build/KMM_*.mod), nothing written. skip: layers left out
    (a test that reruns a stream on top of its own built layer would find its fixed sids taken)."""
    sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
    import kmm_build
    ctx = kmm_build.Ctx()
    for _, mod in kmm_build.DATA_STREAMS:
        if mod in skip:
            continue
        p = os.path.join(ROOT, "build", mod, mod + ".mod")
        if os.path.exists(p):
            kmod.apply(ctx.M, kmod.read(p))
    ctx._reindex()
    return ctx


def relock(ctx):
    """Write rules/gear_world_lock.json: every model of the lock tiers the world holds now."""
    cfg = json.load(open(GUARD, encoding="utf-8"))
    rows, _ = summary(ctx, tuple(cfg["lock_tiers"]))
    models = {sid: [t, name] for t, ty, sid, name, src in rows if in_world(src)}
    json.dump({"_doc": "Models the world must keep holding (tools/gear_reach.py guard). Written by --relock; rewrite only on purpose.",
               "models": models}, open(os.path.join(ROOT, cfg["lock_file"]), "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=0, sort_keys=True)
    print("lock:", len(models), "models")


def main():
    ctx = build_ctx()
    if "--relock" in sys.argv:
        relock(ctx)
        return
    rows, cnt = summary(ctx)
    for k in sorted(cnt):
        print("%-6s %-7s %-10s %d" % (k + (cnt[k],)))
    print("measure:", measure(ctx)[1])
    print("guard:", guard(ctx) or "ok")
    for t, ty, sid, name, src in rows:
        if not in_world(src):
            print("  not in world: %s %s «%s» %s %s" % (t, ty, name, sid, src))
    if len(sys.argv) > 1 and not sys.argv[1].startswith("--"):
        d = os.path.join(os.path.expandvars(r"%LOCALAPPDATA%\kenshi\save"), sys.argv[1])
        have = save_presence(d)
        c = collections.Counter()
        for t, ty, sid, name, src in rows:
            c[(t, ty, "models in save" if have[sid] else "models not in save")] += 1
            c[(t, ty, "instances in save")] += have[sid]
        for k in sorted(c):
            print("save: %-6s %-7s %-20s %d" % (k + (c[k],)))


if __name__ == "__main__":
    main()
