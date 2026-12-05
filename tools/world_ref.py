r"""World reference: who owns, lives, roams and starts where, read from the built world (vanilla + mods + build/KMM_*).

One file, data/world_ref.json, written by every build (tools/build/kmm_build.py after the gear map) and by hand:
    python -I -X utf8 tools\world_ref.py              rebuild data/world_ref.json from the current build
    python -I -X utf8 tools\world_ref.py q TEXT       cards of every town, faction, region and start whose name holds TEXT

  towns     sid -> name, type, owner, region, pos, own residents and bar squads, override variants with their world states
  factions  name -> sids, towns, capital (conductor.json), allies (>= 50) and enemies (<= -50), campaigns, regions it roams
  regions   name -> owners, roaming squads with weights and factions, nests with weights, towns
  starts    name -> pos, region, the menu text (REMOVED starts left out)

Only facts of the data; a lore line or design idea is checked here first. Read only.
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT, write_json  # noqa: E402
import collections
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(ROOT, "tools"))
OUT = os.path.join(ROOT, "data", "world_ref.json")
CONDUCTOR = os.path.join(ROOT, "build", "KMM_Conductor", "conductor.json")
NEAR = 8   # towns listed around a town or a start


def _live_refs(refs):
    import kmod
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def build(ctx, positions, rm, regions):
    """-> reference dict. ctx: the build context (gear_reach.build_ctx / kmm_build), positions {town sid: (x, z)},
    rm: areas.RegionMap, regions: tools/regions.build output for the same world."""
    M = ctx.M
    gone = set(getattr(ctx, "ghost", ())) | set(getattr(ctx, "removed", ()))   # made only by mods off the game (ghosts) or removed

    def live(sid):
        it = M.get(sid)
        return it if it is not None and sid not in gone and ctx.in_game(sid) and not it.values.get("REMOVED") else None

    def name(sid):
        it = M.get(sid)
        return (it.name or sid) if it is not None else sid

    def names(refs, cat):
        return sorted({name(r.target) for r in _live_refs(refs.get(cat, [])) if live(r.target) is not None})

    def owner(it):
        f = _live_refs(it.refs.get("faction", []))
        return name(f[0].target) if f else None

    def region_at(x, z):
        g = rm.at(x, z)
        return g.name if g is not None else None

    towns = {}
    for sid, (x, z) in sorted(positions.items()):
        t = live(sid)
        if t is None or t.type_name != "TOWN":
            continue
        var = []
        for r in _live_refs(t.refs.get("override town", [])):
            v = live(r.target)
            if v is not None:
                var.append({"name": v.name, "owner": owner(v), "world state": names(v.refs, "world state")})
        towns[sid] = {"name": t.name, "type": t.values.get("type"), "owner": owner(t), "region": region_at(x, z),
                      "pos": [round(x), round(z)], "residents": names(t.refs, "residents"), "bar": names(t.refs, "bar squads"),
                      "variants": var}

    cond = {}
    try:
        cond = json.load(open(CONDUCTOR, encoding="utf-8")).get("factions", {})
    except (OSError, ValueError):
        pass
    capital = {f.get("name"): (towns.get(f.get("capital")) or {}).get("name") for f in cond.values() if f.get("capital")}
    roams = collections.defaultdict(list)
    for rname, reg in regions.items():
        for p in reg.get("present", []):
            if p["share"] >= 0.02:
                roams[p["faction"]].append([rname, p["share"]])
    by_owner = collections.defaultdict(list)
    for sid, t in towns.items():
        if t["owner"]:
            by_owner[t["owner"]].append(t["name"])
    factions = {}
    for f in ctx.all("FACTION"):
        if live(f.sid) is None or not f.name:
            continue
        rel = {name(r.target): r.v0 for r in _live_refs(f.refs.get("relations", [])) if live(r.target) is not None}
        e = factions.setdefault(f.name, {"sids": [], "towns": [], "capital": None, "allies": [], "enemies": [], "campaigns": [],
                                         "roams": []})
        e["sids"].append(f.sid)
        e["allies"] = sorted(set(e["allies"]) | {k for k, v in rel.items() if v >= 50 and k != f.name})
        e["enemies"] = sorted(set(e["enemies"]) | {k for k, v in rel.items() if v <= -50 and k != f.name})
        e["campaigns"] = sorted(set(e["campaigns"]) | set(names(f.refs, "campaigns")))
    for fname, e in factions.items():
        e["towns"] = sorted(set(by_owner.get(fname, [])))
        e["capital"] = capital.get(fname)
        e["roams"] = sorted(roams.get(fname, []), key=lambda x: -x[1])

    regs = {}
    for rname, reg in regions.items():
        g = live(reg["sid"])
        spawns = []
        if g is not None:
            tot = sum(r.v0 for r in _live_refs(g.refs.get("homeless spawns", [])) if 0 < r.v0 < 2147483647 and live(r.target))
            for r in _live_refs(g.refs.get("homeless spawns", [])):
                sq = live(r.target)
                if sq is None or not (0 < r.v0 < 2147483647):
                    continue
                spawns.append({"squad": sq.name, "faction": owner(sq), "weight": r.v0, "share": round(r.v0 / tot, 4) if tot else 0})
        regs[rname] = {"owners": reg.get("owners", []), "present": [[p["faction"], p["share"]] for p in reg.get("present", [])],
                       "spawns": sorted(spawns, key=lambda s: -s["weight"]),
                       "nests": [[n["name"], n["owner"], n["weight"]] for n in sorted(reg.get("nests", []), key=lambda n: -n["weight"])],
                       "towns": sorted(t["name"] for t in reg.get("towns", []))}

    starts = {}
    for st in ctx.all("NEW_GAME_STARTOFF"):
        if live(st.sid) is None:
            continue
        pos = None
        if st.values.get("force start pos"):
            pos = [st.values.get("start pos X", 0), st.values.get("start pos Z", 0)]
        else:
            tr = _live_refs(st.refs.get("town", []))
            if tr and tr[0].target in towns:
                pos = towns[tr[0].target]["pos"]
        starts[st.name or st.sid] = {"sid": st.sid, "pos": pos, "region": region_at(*pos) if pos else None,
                                     "money": st.values.get("money"), "text": st.values.get("description", "")}
    return {"_doc": "tools/world_ref.py: facts of the built world, rebuilt with every build; query: world_ref.py q TEXT",
            "towns": towns, "factions": factions, "regions": regs, "starts": starts}


def write(ref, path=OUT):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    write_json(path, ref, ensure_ascii=False, indent=0, sort_keys=True)
    return path


def build_and_write(ctx):
    """Build hook (kmm_build): the same context the gear map reads."""
    import areas
    import regions
    sys.path.insert(0, os.path.join(ROOT, "tools", "conductor"))
    import gen_conductor
    rm = areas.RegionMap(ctx.M)
    pos = gen_conductor.town_positions(ctx.lo)
    ref = build(ctx, pos, rm, regions.build(ctx, rm, pos))
    write(ref)
    return "world_ref: %d towns, %d factions, %d regions, %d starts" % (
        len(ref["towns"]), len(ref["factions"]), len(ref["regions"]), len(ref["starts"]))


def _near(ref, pos, skip=None, n=NEAR):
    rows = [(math.hypot(t["pos"][0] - pos[0], t["pos"][1] - pos[1]), t) for sid, t in ref["towns"].items() if sid != skip]
    return [f"{t['name']} ({t['owner'] or '-'}, {d / 1000:.1f} km)" for d, t in sorted(rows, key=lambda r: r[0])[:n]]


def _region_lines(ref, rname, n=8):
    r = ref["regions"].get(rname) or {}
    out = [f"  region {rname}: owners {', '.join(r.get('owners', [])) or '-'}"]
    out.append("  roams: " + ", ".join(f"{s['squad']} [{s['faction'] or '-'}] {s['share'] * 100:.0f}%" for s in r.get("spawns", [])[:n]))
    if r.get("nests"):
        out.append("  nests: " + ", ".join(f"{a} [{b or '-'}] w{c}" for a, b, c in r["nests"][:n]))
    return out


def query(ref, text):
    q = text.casefold()
    lines = []
    for sid, t in sorted(ref["towns"].items(), key=lambda kv: kv[1]["name"]):
        if q not in t["name"].casefold():
            continue
        cap = [f for f, e in ref["factions"].items() if e.get("capital") == t["name"]]
        lines.append(f"TOWN {t['name']} ({sid}) type {t['type']}, owner {t['owner'] or '-'}" + (f", capital of {cap[0]}" if cap else "")
                     + f", pos {t['pos']}")
        if t["residents"]:
            lines.append("  residents: " + ", ".join(t["residents"]))
        if t["bar"]:
            lines.append("  bar: " + ", ".join(t["bar"]))
        for v in t["variants"]:
            lines.append(f"  variant {v['name']} [{v['owner'] or '-'}] when {', '.join(v['world state']) or '-'}")
        lines.append("  near: " + "; ".join(_near(ref, t["pos"], sid)))
        lines += _region_lines(ref, t["region"])
    for fname, e in sorted(ref["factions"].items()):
        if q not in fname.casefold():
            continue
        lines.append(f"FACTION {fname} ({', '.join(e['sids'][:3])}) capital {e['capital'] or '-'}")
        lines.append("  towns: " + (", ".join(e["towns"]) or "-"))
        lines.append("  allies: " + (", ".join(e["allies"]) or "-"))
        lines.append("  enemies: " + (", ".join(e["enemies"]) or "-"))
        lines.append("  roams: " + (", ".join(f"{r} {s * 100:.0f}%" for r, s in e["roams"][:10]) or "-"))
        if e["campaigns"]:
            lines.append("  campaigns: " + ", ".join(e["campaigns"]))
    for rname in sorted(ref["regions"]):
        if q in rname.casefold():
            lines.append(f"REGION {rname}: towns {', '.join(ref['regions'][rname]['towns']) or '-'}")
            lines += _region_lines(ref, rname, 12)
    for sname, s in sorted(ref["starts"].items()):
        if q in sname.casefold():
            lines.append(f"START {sname} ({s['sid']}) pos {s['pos']}, money {s['money']}")
            lines.append("  text: " + (s["text"] or "-"))
            if s["pos"]:
                lines.append("  near: " + "; ".join(_near(ref, s["pos"])))
                lines += _region_lines(ref, s["region"])
    return lines or [f"nothing named like '{text}'"]


def main(argv):
    if len(argv) >= 2 and argv[0] == "q":
        ref = json.load(open(OUT, encoding="utf-8"))
        print("\n".join(query(ref, " ".join(argv[1:]))))
        return
    import gear_reach
    print(build_and_write(gear_reach.build_ctx()))


if __name__ == "__main__":
    main(sys.argv[1:])
