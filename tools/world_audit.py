r"""Audit of faction connectivity: FACTIONs used by squads/towns of the final chain (ctx.M + build/KMM_*/*.mod).
Counts before (without KMM_*) and after (with KMM_*): number of relations, links to key vanilla factions, isolated ones, matrix contradictions.
python toolsworld_audit.py  -> print + data\world_audit.json (read only)"""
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
import kmod  # noqa: E402
import kmm_build  # noqa: E402
import behavior  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

KEY = ["The Holy Nation", "United Cities", "Shek Kingdom", "Traders Guild", "Tech Hunters", "Flotsam Ninjas", "Anti-Slavers",
       "Western Hive", "Southern Hive", "Dust Bandits", "Starving Bandits", "Cannibals", "Fogmen", "Skeleton Legion",
       "Second Empire", "Black Dragon Ninjas"]


def snapshot(M, origin, rejected, wr):
    fac = [f for f in M.values() if f.type_name == "FACTION" and f.sid not in rejected]
    used = set()
    for t in M.values():
        if t.type_name in ("SQUAD_TEMPLATE", "TOWN") and t.sid not in rejected:
            used.update(r.target for r in t.refs.get("faction", []))
    key_sids = {f.sid for f in fac if f.name in KEY}
    arch_map = {}
    rows, isolated, contra = [], [], []
    core = set(wr["core_origins"])
    mat = {}
    for k, v in wr["matrix"].items():
        a, b = k.split("|")
        mat[(a, b)] = mat[(b, a)] = v
    byid = {f.sid: f for f in fac}
    for f in fac:
        if f.sid not in used:
            continue
        a = behavior.archetype_of(f, origin, wr)
        arch_map[f.sid] = a
        rels = {r.target: r.v0 for r in f.refs.get("relations", [])}
        dflt = f.values.get("default relation", 0)
        keyn = sum(1 for t in rels if t in key_sids)
        part = bool(a) and a not in wr["skip_archetypes"] and f.values.get("fundamental type", 4) != 0
        row = {"name": f.name, "mod": origin.get(f.sid, "KMM"), "archetype": a, "participant": part,
               "relations": len(rels), "key_relations": keyn, "default_relation": dflt}
        rows.append(row)
        if part and keyn == 0 and dflt == 0:
            isolated.append(f.name + " [" + row["mod"] + "]")
        if part:
            for t, v in rels.items():
                g = byid.get(t)
                if g is None or g.sid not in used or arch_map.get(g.sid, behavior.archetype_of(g, origin, wr)) is None:
                    continue
                b = arch_map.get(g.sid) or behavior.archetype_of(g, origin, wr)
                m = mat.get((a, b))
                if m is None or (origin.get(f.sid) in core and origin.get(t) in core):
                    continue
                if (m <= -40 and v > -10) or (m >= 40 and v <= -40):
                    contra.append(f"{f.name} -> {g.name}: {v} (matrix {a}|{b} = {m})")
    return {"used_factions": len(rows), "participants": sum(r["participant"] for r in rows), "isolated": sorted(isolated),
            "contradictions": len(contra), "contradiction_samples": contra[:40],
            "by_archetype": dict(collections.Counter(r["archetype"] or "(not a participant)" for r in rows)),
            "zero_relations_participants": sorted(r["name"] for r in rows if r["participant"] and r["relations"] == 0)}, rows


def main():
    ctx = kmm_build.Ctx()
    wr = json.load(open((KMM_ROOT + r"\rules\streams\behavior.json"), encoding="utf-8"))["world_relations"]
    before, rows_b = snapshot(ctx.M, ctx.origin, ctx.rejected, wr)
    M = dict(ctx.M)
    origin = dict(ctx.origin)
    for d in sorted(os.listdir((KMM_ROOT + r"\build"))):
        p = os.path.join((KMM_ROOT + r"\build"), d, d + ".mod")
        if d.startswith("KMM_") and os.path.exists(p):
            m = kmod.read(p)
            kmod.apply(M, m)
            for it in m.items:
                origin.setdefault(it.sid, d)
    after, rows_a = snapshot(M, origin, ctx.rejected, wr)
    out = {"key_vanilla": KEY, "before_KMM": before, "after_KMM": after, "factions_after": rows_a}
    json.dump(out, open((KMM_ROOT + r"\data\world_audit.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in (("before KMM", before), ("after KMM", after)):
        print(f"{k}: used {v['used_factions']}, participants {v['participants']}, isolated {len(v['isolated'])}, "
              f"without relations {len(v['zero_relations_participants'])}, contradictions {v['contradictions']}")
    print("isolated (after):", after["isolated"][:40])
    print("archetypes:", after["by_archetype"])


if __name__ == "__main__":
    main()
