"""Compatibility of armour skeletons with the base (bug "stretching on rare animations").

Clothing in Kenshi shares the character's skeleton instance: a bone index in the mesh vertex weights must mean the same bone
as in vanilla male_skeleton / female_skeleton. If a mesh is made for another skeleton (another bone order/set),
on animations that move the "extra" bones (rare animations from packs) the vertices stretch.

Per-mesh check: vertex weights (chunks 0x4100/0x7000, 16 bytes each) -> used bone indices -> names by the skeleton
the mesh references (0x6000), -> comparison with the vanilla skeleton at the same index.
python -I -X utf8 tools/build/mesh_skel.py <mod folder> [...]   (or import: check_mesh(path, search_dirs))
"""
import functools
import os
import re
import struct
import sys

import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
import paths as _kp  # noqa: E402
KD = (_kp.GAME + r"\data")
VANILLA_SKEL = {"male": os.path.join(KD, "character", "meshes", "male_skeleton", "male_skeleton.skeleton"),
                "female": os.path.join(KD, "character", "meshes", "female_skeleton", "female_skeleton.skeleton")}
BA = re.compile(rb"(?:\x00\x41|\x00\x70)\x10\x00\x00\x00(.{4})(.{2})(.{4})", re.S)
BONE = re.compile(rb"\x00\x20.{4}([\x20-\x7e]{1,80})\n(.{2})", re.S)
NAME_OK = re.compile(r"^[A-Za-z][\w .\-]{1,79}$")
LINK = re.compile(rb"\x00\x60.{4}([\x20-\x7e]{1,200}\.skeleton)\n", re.S)


@functools.lru_cache(maxsize=None)
def skeleton_bones(path):
    """{handle: name} from a binary .skeleton (flat top-level chunks, SKELETON_BONE = 0x2000)."""
    b = open(path, "rb").read()
    bones = {}
    for m in BONE.finditer(b):   # chunk length is unreliable in old serializers - we look for bone chunks ourselves;
        h = struct.unpack("<H", m.group(2))[0]   # we cut off junk matches in animation data
        name = m.group(1).decode("latin-1")
        if h < 512 and NAME_OK.match(name):
            bones.setdefault(h, name)
    return bones


def mesh_info(path):
    b = open(path, "rb").read()
    m = LINK.search(b)
    used = set()
    for mm in BA.finditer(b):
        w = struct.unpack("<f", mm.group(3))[0]
        if 0.0 <= w <= 1.0001:
            used.add(struct.unpack("<H", mm.group(2))[0])
    return (m.group(1).decode("ascii") if m else None), used


@functools.lru_cache(maxsize=None)
def _index(d):
    out = {}
    for dp, _, fs in os.walk(d):
        for f in fs:
            if f.lower().endswith(".skeleton"):
                out.setdefault(f.lower(), os.path.join(dp, f))
    return out


def find_skeleton(name, search_dirs):
    for d in list(search_dirs) + [os.path.join(KD, "character"), os.path.join(KD, "items")]:
        p = _index(d).get(os.path.basename(name).lower())
        if p:
            return p
    return None


def norm(n):
    return n.replace("Bip001", "Bip01").lower()


def check_mesh(path, search_dirs):
    """None - compatible/static; otherwise a reason string."""
    link, used = mesh_info(path)
    if not used:
        return None  # static mesh (attached to a bone as a whole) - no stretching
    if not link:   # vanilla clothing is made this way: bone index = index in the character skeleton
        n = min(len(skeleton_bones(v)) for v in VANILLA_SKEL.values())
        base = os.path.splitext(path)[0]
        if max(used) < n or any(os.path.exists(base + x) for x in (".skeleton", ".mesh.skeleton")):
            return None   # own skeleton alongside (cloaks with cloth bones, as in vanilla)
        return f"bone index {max(used)} >= {n} (bones of the character), no skeleton reference"
    sp = find_skeleton(link, search_dirs)
    if not sp:
        return f"skeleton {link} not found"
    mine = skeleton_bones(sp)
    best = None
    for g, vp in VANILLA_SKEL.items():
        van = skeleton_bones(vp)
        bad = sorted(i for i in used if i not in mine or i not in van or norm(mine[i]) != norm(van[i]))
        if best is None or len(bad) < len(best[1]):
            best = (g, bad, van)
    g, bad, van = best
    if not bad:
        return None
    ex = ", ".join(f"{i}:{mine.get(i, '?')}≠{van.get(i, '—')}" for i in bad[:4])
    return f"{len(bad)}/{len(used)} bones differ from {g}_skeleton ({ex})"


if __name__ == "__main__":
    for root in sys.argv[1:]:
        n = bad = 0
        for dp, _, fs in os.walk(root):
            for f in fs:
                if f.lower().endswith(".mesh"):
                    n += 1
                    r = check_mesh(os.path.join(dp, f), [root])
                    if r:
                        bad += 1
                        print(" ", os.path.relpath(os.path.join(dp, f), root), "—", r)
        print(f"{root}: meshes {n}, incompatible {bad}")
