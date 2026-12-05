r"""Race audit (2026-11-14, playtest: "link the mod races to the vanilla ones, no duplicates, everyone with everyone"). Read only.
python -I -X utf8 tools\race_audit.py  -> print + data\race_audit.json

For each race in the game: the mod, the base (a vanilla race with the same body: mesh/animations/editor limits), duplicates (same fields and links).
Native engine lists where races take part: dialogue conditions (my race / my subrace / target race / no target race), item bans
(races / races exclude), damage bonus (race damage), race groups (RACE_GROUP races), factions (races). For a mod race with a vanilla
base we count "gaps": the list contains the base but not the race. These are candidates for a linking stream (it writes nothing)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import json
import os
import sys

sys.path.insert(0, (KMM_ROOT + r"\tools"))
sys.path.insert(0, (KMM_ROOT + r"\tools\build"))
sys.path.insert(0, (KMM_ROOT + r"\tools\streams"))
import _shared  # noqa: E402
import kmm_build  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BODY_KEYS = ("male mesh", "female mesh", "editor limits")
LIST_CATS = {"DIALOGUE": ("my race", "my subrace", "target race", "no target race"),
             "DIALOGUE_LINE": ("my race", "my subrace", "target race", "no target race"),
             "ARMOUR": ("races", "races exclude"), "WEAPON": ("race damage",), "CROSSBOW": ("race damage",),
             "ITEM": ("races", "races exclude"), "RACE_GROUP": ("races",), "FACTION": ("races",)}


def norm(v):
    return str(v or "").strip().lower().replace("/", "\\")


def main():
    ctx = kmm_build.Ctx()
    M = ctx.M
    races = ctx.all("RACE")
    is_van = {r.sid: _shared.is_vanilla(ctx, r.sid) for r in races}   # first loader, not the sid suffix (T-012 step 2)
    body = {}
    for r in races:
        anims = tuple(sorted(x.target for x in r.refs.get("animation files", [])))
        body[r.sid] = (norm(r.values.get("male mesh")), norm(r.values.get("editor limits")), anims)
    # base: a vanilla race with the same male mesh (otherwise the same editor limits; otherwise the same animations)
    van_by = collections.defaultdict(list)
    for r in races:
        if is_van[r.sid]:
            van_by[("m", body[r.sid][0])].append(r)
            van_by[("e", body[r.sid][1])].append(r)
            van_by[("a", body[r.sid][2])].append(r)
    base = {}
    for r in races:
        if is_van[r.sid]:
            continue
        for k, idx in (("m", 0), ("e", 1), ("a", 2)):
            key = body[r.sid][idx]
            if key and van_by.get((k, key)):
                cands = van_by[(k, key)]
                # of several, the one whose name is closer (shared first token)
                tok = (r.name or "").split(" ")[0].lower()
                best = next((c for c in cands if (c.name or "").split(" ")[0].lower() == tok), cands[0])
                base[r.sid] = (best.sid, k)
                break
    # duplicates: same values and links (ignoring the name)
    sig = collections.defaultdict(list)
    for r in races:
        vals = tuple(sorted((k, norm(v)) for k, v in r.values.items() if k not in ("name",)))
        refs = tuple(sorted((c, tuple(sorted((x.target, x.v0, x.v1, x.v2) for x in xs))) for c, xs in r.refs.items()))
        sig[(vals, refs)].append(r)
    dupes = [[(r.sid, r.name, ctx.origin.get(r.sid)) for r in g] for g in sig.values() if len(g) > 1]
    # native lists where races take part
    usage = collections.defaultdict(collections.Counter)   # race sid -> {type.cat: n}
    lists = []   # (item, cat, set targets)
    for it in M.values():
        cats = LIST_CATS.get(it.type_name)
        if not cats or not ctx.in_game(it.sid):
            continue
        for c in cats:
            xs = it.refs.get(c)
            if xs:
                tg = {x.target for x in xs}
                lists.append((it, c, tg))
                for t in tg:
                    usage[t][it.type_name + "." + c] += 1
    gaps = collections.Counter()
    gap_by_race = collections.defaultdict(collections.Counter)
    for it, c, tg in lists:
        for rs, (bs, _) in base.items():
            if bs in tg and rs not in tg:
                gaps[it.type_name + "." + c] += 1
                gap_by_race[rs][it.type_name + "." + c] += 1
    rows = []
    for r in sorted(races, key=lambda r: (not is_van[r.sid], r.name or "")):
        b = base.get(r.sid)
        rows.append({"sid": r.sid, "name": r.name, "mod": ctx.origin.get(r.sid), "vanilla": is_van[r.sid],
                     "base": M[b[0]].name if b else None, "base_sid": b[0] if b else None, "base_by": b[1] if b else None,
                     "playable": bool(r.values.get("playable", True)), "robot": bool(r.values.get("is robot", False)),
                     "used_in": dict(usage.get(r.sid, {})), "gaps": dict(gap_by_race.get(r.sid, {}))})
    out = {"_doc": __doc__, "races": len(races), "vanilla": sum(is_van.values()), "mod": len(races) - sum(is_van.values()),
           "mod_with_base": len(base), "dupes": dupes, "gaps_total": dict(gaps), "rows": rows}
    json.dump(out, open((KMM_ROOT + r"\data\race_audit.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"races in the game {len(races)}: vanilla {out['vanilla']}, mods {out['mod']}, with a vanilla base {len(base)}")
    print("duplicates:", len(dupes))
    for g in dupes[:15]:
        print("   ", g)
    print("gaps in native lists (a mod subrace not listed next to its base):", dict(gaps))
    print("mod races without a base:")
    for x in rows:
        if not x["vanilla"] and not x["base"]:
            print(f"    {x['name']!s:40} {x['mod']!s:45} used {sum(x['used_in'].values())}")
    print("mod races with a base (top by gaps):")
    for x in sorted((x for x in rows if x["gaps"]), key=lambda x: -sum(x["gaps"].values()))[:40]:
        print(f"    {x['name']!s:38} <- {x['base']!s:26} ({x['base_by']}) gaps {sum(x['gaps'].values()):4d} {x['gaps']}")


if __name__ == "__main__":
    main()
