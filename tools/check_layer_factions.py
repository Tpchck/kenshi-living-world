"""Check of the KMM_* layers: a squad (SQUAD_TEMPLATE) to which different layers add different factions ends up with two factions,
and the game picks one at random (Mongrel bug 2026-11-14: KMM_Cleanup set Mongrel, the fix stream set a copy of Gunsmiths).
python -I -X utf8 tools/check_layer_factions.py -> OK / list of conflicts, exit code 1."""
import collections, glob, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import kmod
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
add = collections.defaultdict(dict)   # sid -> {layer: {factions}}
for p in sorted(glob.glob(os.path.join(ROOT, "build", "KMM_*", "*.mod"))):
    layer = os.path.basename(p)
    try:
        m = kmod.read(p)
    except Exception as e:
        print("unreadable", layer, e); continue
    for it in m.items:
        if it.type_name in ("SQUAD_TEMPLATE", "CHARACTER") and it.refs.get("faction"):
            add[it.sid][layer] = {x.target for x in it.refs["faction"] if (x.v0, x.v1, x.v2) != kmod.DELETED_REF}
bad = []
for sid, per in add.items():
    fs = set().union(*per.values())
    if len(per) > 1 and len(fs) > 1:
        bad.append((sid, {k: sorted(v) for k, v in per.items()}))
for b in bad:
    print("CONFLICT", b)
print("OK" if not bad else f"conflicts: {len(bad)}")
sys.exit(1 if bad else 0)
