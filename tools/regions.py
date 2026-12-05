r"""Region table (T-009 step 0): one record per BIOME_GROUP, joined from the data the build already holds (read only).

    region -> owners     factions whose FACTION "biomes" list the region (vanilla owners and mod owners)
              present    factions of the squads in "homeless spawns" with their share of the spawn weight and the mod share
              towns      placed towns inside the region (areasmap.tga cell of the town position): owner, type code, mod flag
              nests      towns the region spawns as nests (weight, owner, type, "loot spawn" lists with draw range and item weights)
              climate    every BIOME_GROUP field about rain, acid, seasons, temperature or weather, as the data holds it
              civilized  true when a town of a civilized faction (rules/streams/fix.json pa_zone) stands in the region
              mod_share  share of the homeless spawn weight and of the nest loot weight that comes from non-vanilla records

    python -I -X utf8 tools\regions.py            writes data/regions.json for the current build (build/KMM_*.mod applied)
    python -I -X utf8 tools\regions.py --print    prints the summary only

Town type codes are the TownType enum of fcs_enums.def, kept as numbers. Later steps read data/regions.json through load().
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import collections
import json
import os
import re
import sys

ROOT = KMM_ROOT
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "streams"))
OUT = os.path.join(ROOT, "data", "regions.json")
FIX = os.path.join(ROOT, "rules", "streams", "fix.json")
MAXI = 2147483647
CLIMATE_RX = re.compile(r"rain|acid|season|temperature|weather|wet|storm|snow|dust", re.I)
LOOT_CATS = ("clothing", "weapons", "crossbows", "containers", "items", "maps", "robotics", "weapon manufacturers")


def _live(refs):
    import kmod
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def _civilized():
    d = json.load(open(FIX, encoding="utf-8"))["pa_zone"]
    return set(d["civilized_factions"]), set(d["town_types"])


def _share(part, total):
    return round(part / total, 4) if total else 0.0


def build(ctx, rm, positions, civ_names=None, civ_types=None, is_mod=None):
    """-> {region name: record}. rm: areas.RegionMap-like (.at(x, z) -> item with .name | None); positions: {town sid: (x, z)}."""
    M = ctx.M
    if civ_names is None:
        civ_names, civ_types = _civilized()
    if is_mod is None:
        import _shared
        def is_mod(sid):
            return not _shared.is_vanilla(ctx, sid)

    def live(sid):
        it = M.get(sid)
        return it if it is not None and ctx.in_game(sid) and not it.values.get("REMOVED") else None

    def name_of(sid):
        it = M.get(sid)
        return it.name if it is not None else sid

    def fac_name(refs):
        f = _live(refs.get("faction", []))
        return name_of(f[0].target) if f else None

    def squad_faction(sq_sid):
        sq = live(sq_sid)
        if sq is None:
            return None
        got = fac_name(sq.refs)
        if got:
            return got
        votes = collections.Counter()
        for cat in ("leader", "squad", "squad2", "choosefrom list"):
            for r in _live(sq.refs.get(cat, [])):
                ch = live(r.target)
                if ch is not None and ch.type_name == "CHARACTER":
                    n = fac_name(ch.refs)
                    if n:
                        votes[n] += 1
        return votes.most_common(1)[0][0] if votes else None

    def town_rec(sid):
        t = live(sid)
        if t is None:
            return None
        return {"sid": sid, "name": t.name, "owner": fac_name(t.refs), "type": t.values.get("type"), "mod": bool(is_mod(sid))}

    def vendor_rec(r):
        v = live(r.target)
        if v is None:
            return None
        tot = mod = 0
        items = []
        for cat in LOOT_CATS:
            for x in _live(v.refs.get(cat, [])):
                if x.v0 > 0 and live(x.target) is not None:
                    tot += x.v0
                    mod += x.v0 if is_mod(x.target) else 0
                    items.append([cat, x.target, x.v0])
        return {"sid": r.target, "name": v.name, "draws": [r.v0, r.v1], "items": len(items), "weight": tot,
                "mod_share": _share(mod, tot), "list": sorted(items, key=lambda i: -i[2])[:200]}

    groups = {t.sid: t for t in ctx.all("BIOME_GROUP") if live(t.sid) is not None and t.name != "NONE"}
    out = {}
    for sid, g in sorted(groups.items(), key=lambda kv: kv[1].name):
        out[g.name] = {"sid": sid, "owners": [], "present": [], "homeless_amount": g.values.get("homeless spawn amount"),
                       "towns": [], "nests": [], "climate": {k: v for k, v in sorted(g.values.items()) if CLIMATE_RX.search(k)},
                       "civilized": False, "mod_share": {}}
        w_all = w_mod = 0
        pres = collections.defaultdict(lambda: {"weight": 0, "squads": 0, "mod_weight": 0})
        for r in _live(g.refs.get("homeless spawns", [])):
            if not (0 < r.v0 < MAXI) or live(r.target) is None:
                continue
            f = squad_faction(r.target) or "(none)"
            p = pres[f]
            p["weight"] += r.v0
            p["squads"] += 1
            w_all += r.v0
            if is_mod(r.target):
                p["mod_weight"] += r.v0
                w_mod += r.v0
        out[g.name]["present"] = [{"faction": f, "share": _share(p["weight"], w_all), "weight": p["weight"], "squads": p["squads"],
                                   "mod_share": _share(p["mod_weight"], p["weight"])}
                                  for f, p in sorted(pres.items(), key=lambda kv: -kv[1]["weight"])]
        n_all = n_mod = 0
        for r in _live(g.refs.get("nests", [])):
            tr = town_rec(r.target)
            if tr is None:
                continue
            tr["weight"] = r.v0
            loots = []
            for lr in _live(live(r.target).refs.get("loot spawn", [])):
                vr = vendor_rec(lr)
                if vr:
                    loots.append(vr)
                    n_all += vr["weight"]
                    n_mod += vr["weight"] * vr["mod_share"]
            tr["loot"] = loots
            out[g.name]["nests"].append(tr)
        out[g.name]["mod_share"] = {"spawns": _share(w_mod, w_all), "nest_loot": _share(n_mod, n_all)}
    owners = collections.defaultdict(list)
    for f in ctx.all("FACTION"):
        if live(f.sid) is None:
            continue
        for r in _live(f.refs.get("biomes", [])):
            if r.target in groups:
                owners[groups[r.target].name].append(f.name)
    for name, lst in owners.items():
        out[name]["owners"] = sorted(set(lst))
    for tsid, (x, z) in sorted(positions.items()):
        tr = town_rec(tsid)
        reg = rm.at(x, z) if tr is not None else None
        if reg is None or reg.name not in out:
            continue
        tr["pos"] = [round(x), round(z)]
        out[reg.name]["towns"].append(tr)
        if tr["owner"] in civ_names and tr["type"] in civ_types:
            out[reg.name]["civilized"] = True
    return out


def summary(regions):
    lines = ["%-28s %-4s %5s %5s %5s  %s" % ("region", "civ", "towns", "nests", "mod%", "top present")]
    for name, r in sorted(regions.items()):
        top = ", ".join("%s %d%%" % (p["faction"], round(p["share"] * 100)) for p in r["present"][:3])
        lines.append("%-28s %-4s %5d %5d %5d  %s" % (name, "yes" if r["civilized"] else "no", len(r["towns"]), len(r["nests"]),
                                                      round(r["mod_share"].get("spawns", 0) * 100), top))
    return "\n".join(lines)


def load(path=OUT):
    return json.load(open(path, encoding="utf-8"))


def main():
    import areas
    import gear_reach
    sys.path.insert(0, os.path.join(ROOT, "tools", "conductor"))
    import gen_conductor
    ctx = gear_reach.build_ctx()
    rm = areas.RegionMap(ctx.M)
    regions = build(ctx, rm, gen_conductor.town_positions(ctx.lo))
    if "--print" not in sys.argv:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        json.dump(regions, open(OUT, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1, sort_keys=True)
        print("wrote", OUT, len(regions), "regions")
    print(summary(regions))


if __name__ == "__main__":
    main()
