"""Raids on a base and hunger, data side (docs/ideas/criminal-paths.md 4 items 8 and 10; rules/base_raids.json). Run by
fix.build right after turf. Three parts, each its own switch, fixed sids from `sid_base`:
  relink  a campaign no start reaches (fix.campaign_reach) is listed by its own faction: only dead links are mended
  pact    one reserved state per tribute-taking power; its territorial hostile campaigns need the state at 0 (inert until the
          runtime sets it for a term)
  hunger  per region: a reserved state and a Starving bandit mob copy gated by it, in the region's homeless spawns
Also writes the audit to the build report: per faction its hostile campaigns, how many start by themselves and the regions of
its towns. Blocks: hunger region i is sid_base + i*10 (state) and +1 (squad); pact state j is sid_base + 800 + j."""
import collections
import json
import os
import sys

from kmod import Ref

import synergy as SY
import living
import frontline
from paths import write_json

RULES = os.path.join(SY.ROOT, "rules", "base_raids.json")
OUT = os.path.join(SY.ROOT, "build", "KMM_Conductor", "base_raids.json")
FARM_WORDS = ("farm", "field", "plantation")


def _live(it, cat):
    return SY._live(it.refs.get(cat, []))


def town_regions(ctx):
    """-> (region name -> [placed town names], faction sid -> {region names of its towns})."""
    d = os.path.join(SY.ROOT, "tools", "conductor")
    if d not in sys.path:
        sys.path.insert(0, d)
    import gen_conductor
    import gear_reach
    import areas
    pos = gen_conductor.town_positions(ctx.lo)
    placed = gear_reach.placed_towns(ctx)
    rm = getattr(ctx, "_pa_rm", None) or areas.RegionMap(ctx.M)
    ctx._pa_rm = rm
    by_region, by_faction = collections.defaultdict(list), collections.defaultdict(set)
    for t in sorted(ctx.all("TOWN"), key=SY._key):
        if t.sid not in placed or t.sid not in pos:
            continue
        reg = rm.at(*pos[t.sid])
        if not reg:
            continue
        by_region[reg.name].append(t.name)
        for r in _live(t, "faction"):
            by_faction[r.target].add(reg.name)
    return by_region, by_faction


def world_items(ctx):
    return {k: v for k, v in ctx.M.items() if v is not None and ctx.in_game(k) and k not in ctx.ghost}


def apply(ctx, s, syn, R=None, out=OUT):
    R = R or json.load(open(RULES, encoding="utf-8"))
    if not R.get("enabled"):
        if out:
            write_json(out, {"_doc": "tools/streams/base_raids.py: switched off (rules/base_raids.json)", "enabled": False})
        return None
    import fix
    M = ctx.M
    base = int(R["sid_base"])

    def rep(key, n=1):
        s.report[f"base_raids_{key}"] += n

    items = world_items(ctx)
    reach = fix.campaign_reach(items)
    fac_of = collections.defaultdict(list)
    for f in ctx.all("FACTION"):
        if f.sid in items:
            for r in _live(f, "campaigns"):
                fac_of[r.target].append(f.sid)
    data = {"_doc": "tools/streams/base_raids.py from rules/base_raids.json", "enabled": True, "pact": [], "hunger": []}
    L = living._Ctx(ctx, s, syn)

    def new(tname, name, at, **kw):
        k = f"{base + at}-{s.mb.filename}"
        if k in M or k in s.mb.items:
            raise RuntimeError(f"base_raids: sid {k} is taken")
        return s.new(tname, name, sid=k, **kw)

    RL = R.get("relink") or {}
    if RL.get("enabled"):
        done = 0
        for x in RL["links"]:
            c, f = M.get(x["campaign"]), M.get(x["faction"])
            if (c is None or c.type_name != "FACTION_CAMPAIGN" or f is None or f.type_name != "FACTION"
                    or x["campaign"] not in items or x["faction"] not in items):
                rep("relink_missing")
                continue
            if reach.get(x["campaign"]) is not None or fac_of.get(x["campaign"]):
                rep("relink_already_started")
                continue
            if done >= int(RL["max"]):
                raise RuntimeError("base_raids: relink over max")
            s.add_refs(x["faction"], "campaigns", [Ref(x["campaign"], 0, 0, 0)])
            fac_of[x["campaign"]].append(x["faction"])
            reach[x["campaign"]] = "territorial" if c.values.get("territorial triggers") else "relinked"
            done += 1
            rep("relinked")
    PA = R.get("pact") or {}
    if PA.get("enabled"):
        total = 0
        for j, (key, g) in enumerate(sorted(PA["factions"].items())):
            if g["faction"] not in items or M[g["faction"]].type_name != "FACTION":
                rep("pact_faction_missing")
                continue
            st = new("WORLD_EVENT_STATE", f"KMM pact: {g['name']}", 800 + j, values={"notes": SY.MARK},
                     refs=living._never(L, g["faction"]))
            camps = sorted(c for c, fl in fac_of.items() if g["faction"] in fl and c in items
                           and items[c].type_name == "FACTION_CAMPAIGN" and items[c].values.get("is hostile")
                           and items[c].values.get("territorial triggers") and reach.get(c) == "territorial")
            for c in camps:
                s.add_refs(c, "world state", [Ref(st.sid, 0, 0, 0)])
            total += len(camps)
            data["pact"].append({"key": key, "faction": g["faction"], "name": g["name"], "state": st.sid, "campaigns": len(camps)})
            rep("pact_states")
        if total > int(PA["max_campaigns"]):
            raise RuntimeError(f"base_raids: pact gates {total} campaigns, over {PA['max_campaigns']}")
        rep("pact_campaigns", total)
    by_region, by_faction = town_regions(ctx)
    HU = R.get("hunger") or {}
    if HU.get("enabled"):
        where = frontline.biomes(L)
        src = HU["squad"]
        if src not in M or M[src].type_name != "SQUAD_TEMPLATE" or HU["faction"] not in M:
            raise RuntimeError("base_raids: hunger squad or faction missing")
        added = collections.Counter()
        for i, x in enumerate(HU["regions"]):
            name, w = x["region"], int(x["weight"])
            towns = by_region.get(name, [])
            if name not in where or len(towns) < int(HU["min_towns"]) or any(k in t.lower() for t in towns for k in FARM_WORDS):
                rep("hunger_region_skipped")
                continue
            st = new("WORLD_EVENT_STATE", f"KMM hunger: {name}", i * 10, values={"notes": SY.MARK}, refs=living._never(L, HU["faction"]))
            q = new("SQUAD_TEMPLATE", f"Starving bandit mob ({name})", i * 10 + 1, template=src)
            q.refs["world state"] = [r for r in _live(M[src], "world state")] + [Ref(st.sid, 1, 0, 0)]
            s.add_refs(where[name][0], "homeless spawns", [Ref(q.sid, w, 0, 0)])
            added[name] += w
            if added[name] > int(where[name][1] * float(HU["cap"])):
                raise RuntimeError(f"base_raids: hunger {name}: weight {added[name]} over the cap of {where[name][1]}")
            data["hunger"].append({"region": name, "state": st.sid, "squad": q.sid, "weight": w})
            rep("hunger_regions")
    per = collections.defaultdict(lambda: [0, 0, 0])
    for c, fl in fac_of.items():
        if c in items and items[c].type_name == "FACTION_CAMPAIGN" and items[c].values.get("is hostile"):
            for f in fl:
                per[f][0] += 1
                per[f][1] += 1 if reach.get(c) else 0
                per[f][2] += 1 if reach.get(c) == "territorial" else 0
    for f, (n, started, terr) in sorted(per.items()):
        s.report[f"base_raids_reach:{M[f].name} [{f}] hostile {n}, started {started}, territorial {terr}, "
                 f"towns in {','.join(sorted(by_faction.get(f, ()))) or 'none'}"] = 1
    if out:
        write_json(out, data, ensure_ascii=False, indent=1, sort_keys=True)
    return data
