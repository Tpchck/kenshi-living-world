"""T-009 step 0: tools/regions.py joins biome spawns, owners, towns and nest loot into one table (planted records)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import sys
import types

sys.path.insert(0, KMM_ROOT + r"\tools")
import regions  # noqa: E402

bad = []


def ref(t, v0=0, v1=0, v2=0):
    return types.SimpleNamespace(target=t, v0=v0, v1=v1, v2=v2)


def rec(sid, name, typ, refs=None, values=None):
    return types.SimpleNamespace(sid=sid, name=name, type_name=typ, refs=refs or {}, values=values or {})


recs = [
    rec("f1", "United Cities", "FACTION", {"biomes": [ref("g1")]}),
    rec("f2", "Dust Bandits", "FACTION"),
    rec("g1", "Border Zone", "BIOME_GROUP", {"homeless spawns": [ref("s1", 30), ref("s2", 10), ref("s3", 0)], "nests": [ref("n1", 5)]},
        {"homeless spawn amount": 2, "acid rain": 1, "unrelated": 3}),
    rec("g2", "Empty Desert", "BIOME_GROUP"),
    rec("s1", "Bandit pack", "SQUAD_TEMPLATE", {"faction": [ref("f2")]}),
    rec("s2", "Mod pack", "SQUAD_TEMPLATE", {"leader": [ref("c1")]}),
    rec("s3", "Zero pack", "SQUAD_TEMPLATE", {"faction": [ref("f1")]}),
    rec("c1", "Mod man", "CHARACTER", {"faction": [ref("f1")]}),
    rec("t1", "Squin", "TOWN", {"faction": [ref("f1")]}, {"type": 2}),
    rec("n1", "Camp", "TOWN", {"faction": [ref("f2")], "loot spawn": [ref("v1", 1, 3)]}, {"type": 1}),
    rec("v1", "Camp loot", "VENDOR_LIST", {"items": [ref("i1", 60), ref("i2", 40)]}),
    rec("i1", "Rag", "ITEM"),
    rec("i2", "Mod rag", "ITEM"),
]
M = {r.sid: r for r in recs}
ctx = types.SimpleNamespace(M=M, in_game=lambda sid: True, all=lambda t: [r for r in recs if r.type_name == t])
cell = {"g1": M["g1"]}
rm = types.SimpleNamespace(at=lambda x, z: M["g1"] if x < 100 else None)
out = regions.build(ctx, rm, {"t1": (10, 10), "n1": (500, 500)}, {"United Cities"}, {2}, is_mod=lambda sid: sid in ("s2", "i2"))
g = out.get("Border Zone")
if g is None or "Empty Desert" not in out:
    bad.append("regions missing: %s" % list(out))
else:
    if g["owners"] != ["United Cities"]:
        bad.append("owners %s" % g["owners"])
    pr = {p["faction"]: p for p in g["present"]}
    if set(pr) != {"Dust Bandits", "United Cities"} or pr["Dust Bandits"]["share"] != 0.75:
        bad.append("present %s" % g["present"])
    if g["mod_share"]["spawns"] != 0.25 or g["mod_share"]["nest_loot"] != 0.4:
        bad.append("mod share %s" % g["mod_share"])
    if [t["sid"] for t in g["towns"]] != ["t1"] or not g["civilized"]:
        bad.append("towns/civilized %s %s" % (g["towns"], g["civilized"]))
    if out["Empty Desert"]["civilized"] or out["Empty Desert"]["towns"]:
        bad.append("empty region not remote")
    if g["climate"] != {"acid rain": 1}:
        bad.append("climate %s" % g["climate"])
    n = g["nests"][0] if g["nests"] else {}
    if n.get("loot", [{}])[0].get("draws") != [1, 3] or n.get("loot", [{}])[0].get("weight") != 100:
        bad.append("nest loot %s" % n)
if bad:
    print("FAIL")
    print("\n".join(bad))
    sys.exit(1)
print("ok")
