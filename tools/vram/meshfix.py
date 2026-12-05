r"""KMM_Vram mesh_fix: vanilla skinned character meshes copied over stray static copies of other mods.

Case (Dropped in Style, items/limbs/Robotic_muscular_Arm_L/R.mesh): a mod ships a file whose name equals a vanilla skinned
character mesh, but the copy is static (the skeletally-animated flag of its M_MESH chunk is 0, no bone assignments) and its own
mod never names it. Files of group General and of group Characters share the resource name space per group: the vanilla file
lives in Characters, the stray in General; a General lookup would draw the unskinned copy. KMM_Vram parses last, so a copy of
the vanilla file in the same folder (same group General) wins there, and the vanilla file stays the winner in Characters.
rules/vram.json "mesh_fix": [{file, src (under game data/), dir (mod-relative folder, group General), stray (mod)}].
python -I -X utf8 tools/vram/meshfix.py          scan the enabled mods, list strays (no files written)
python -I -X utf8 tools/vram/meshfix.py --write  also write the mesh_fix list into build/KMM_Vram
Header read: first 160 bytes of each mesh; the owner mod's .mod file is read once to see whether it names the file."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
import os
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scan  # noqa: E402

VANILLA_DIRS = (os.path.join("character", "meshes"), os.path.join("animal", "meshes"))


def mesh_flag(path):
    """Skeletally-animated flag of a .mesh (1/0), or None when the file is not a readable Ogre mesh."""
    try:
        with open(path, "rb") as f:
            b = f.read(160)
    except OSError:
        return None
    if len(b) < 16 or b[:2] != b"\x00\x10":
        return None
    j = b.find(b"\n")
    if j < 0 or len(b) < j + 8:
        return None
    cid, = struct.unpack_from("<H", b, j + 1)
    return b[j + 7] if cid == 0x3000 else None


def vanilla_skinned(game):
    """{lower name: path} of vanilla meshes with the skeletal flag set."""
    out = {}
    for sub in VANILLA_DIRS:
        for dp, _, fs in os.walk(os.path.join(game, "data", sub)):
            for f in fs:
                if f.lower().endswith(".mesh") and mesh_flag(os.path.join(dp, f)) == 1:
                    out.setdefault(f.lower(), os.path.join(dp, f))
    return out


def find_strays(mods, rules):
    """[{mod, rel, name, vanilla, referenced, group}] for mod meshes named like a vanilla skinned mesh but flag 0."""
    van = vanilla_skinned(rules["game"])
    rows = []
    for mod, root in mods:
        if mod == "data" or not os.path.isdir(root):
            continue
        hits = []
        for dp, _, fs in os.walk(root):
            for f in fs:
                if f.lower().endswith(".mesh") and f.lower() in van and mesh_flag(os.path.join(dp, f)) == 0:
                    hits.append((os.path.relpath(os.path.join(dp, f), root), f))
        if not hits:
            continue
        blob = b""
        for f in os.listdir(root):
            if f.lower().endswith(".mod"):
                blob += open(os.path.join(root, f), "rb").read().lower()
        for rel, f in hits:
            rows.append({"mod": mod, "rel": rel.replace("\\", "/"), "name": f, "vanilla": van[f.lower()],
                         "referenced": f.lower().encode() in blob, "group": scan.group_of(rel) or "skipped"})
    return rows


def write(rules, out):
    """Copy every mesh_fix entry from vanilla data into out/<dir>/<file>; other .mesh files in those folders are removed."""
    fixes = rules.get("mesh_fix", [])
    keep = {}
    for e in fixes:
        d = os.path.join(out, *e["dir"].split("/"))
        os.makedirs(d, exist_ok=True)
        shutil.copyfile(os.path.join(rules["game"], "data", *e["src"].split("/")), os.path.join(d, e["file"]))
        keep.setdefault(d, set()).add(e["file"].lower())
    for d, names in keep.items():
        for f in os.listdir(d):
            if f.lower().endswith(".mesh") and f.lower() not in names:
                os.remove(os.path.join(d, f))
    return len(fixes)


def report(rows):
    L = [f"mesh strays: {len(rows)} static copies named like a vanilla skinned mesh"]
    for r in rows:
        L.append(f"  {r['mod']}  {r['rel']}  group {r['group']}  {'REFERENCED by its mod' if r['referenced'] else 'unreferenced'}")
    return L


def main():
    from paths import ROOT
    rules = scan.load_rules(ROOT)
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(ROOT, "build", "KMM_Vram")
    rows = find_strays(scan.enabled_mods(rules["game"], rules["workshop"]), rules)
    print("\n".join(report(rows)))
    listed = {(e["file"].lower(), e["dir"].lower()) for e in rules.get("mesh_fix", [])}
    for r in rows:
        if r["group"] == "General" and not r["referenced"] and (r["name"].lower(), os.path.dirname(r["rel"]).lower()) not in listed:
            print("NOT IN mesh_fix:", r["mod"], r["rel"])
    if "--write" in sys.argv:
        print("mesh_fix: wrote", write(rules, out), "files to", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
