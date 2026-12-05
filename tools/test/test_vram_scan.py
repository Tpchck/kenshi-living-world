"""KMM_Vram scan, shrink and particle copies on a temp fixture (nothing is written to rules/ or build/).
Checks: only sources of trigger_side or more are converted; armour/weapon paths and terrain are kept; a name present in two
resource groups gets a copy in each group made from that group's own winner (the Sailback case); an uncompressed particle DDS becomes
DXT at the same size; a second run converts nothing (cache); the particle copy halves quota and rate and shrinks a big billboard.
python -I -X utf8 tools/test/test_vram_scan.py -> ALL OK / FAIL (exit 1)"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(KMM_ROOT, "tools", "vram"))
import particles  # noqa: E402
import scan  # noqa: E402
import shrink  # noqa: E402
import meshfix  # noqa: E402
from PIL import Image  # noqa: E402

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL", msg)


def raw_dds(path, w, h, alpha=True):
    head = bytearray(128)
    head[:4] = b"DDS "
    struct.pack_into("<IIIII", head, 4, 124, 0x100F, h, w, w * 4)
    struct.pack_into("<I", head, 76, 32)
    struct.pack_into("<II", head, 80, 0x41 if alpha else 0x40, 0)
    struct.pack_into("<IIIII", head, 88, 32, 0xFF0000, 0xFF00, 0xFF, 0xFF000000 if alpha else 0)
    px = bytes([10, 120, 200, 128]) * (w * h)   # B G R A
    with open(path, "wb") as f:
        f.write(bytes(head) + px)


def dxt5(path, w, h):
    Image.new("RGBA", (w, h), (10, 120, 200, 128)).save(path, "DDS", pixel_format="DXT5")


def put(root, rel, fn):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    fn(p)


def main():
    rules = scan.load_rules(KMM_ROOT)
    rules = dict(rules, trigger_side=64, target_side=32, particle_texture_side_min=16)
    tmp = tempfile.mkdtemp(prefix="kmm_vram_test_")
    a, b = os.path.join(tmp, "A"), os.path.join(tmp, "B")
    put(a, r"animal\textures\Sail_DIF.dds", lambda p: dxt5(p, 64, 64))
    put(a, r"buildings\Sail_DIF.dds", lambda p: dxt5(p, 128, 128))
    put(b, r"buildings\Sail_DIF.dds", lambda p: dxt5(p, 64, 64))            # later mod wins in General
    put(a, r"items\armour\Plate.dds", lambda p: dxt5(p, 128, 128))          # kept
    put(a, r"newland\land\overlaymaps\colour.dds", lambda p: dxt5(p, 128, 128))   # kept: terrain folder
    put(a, r"icons\Big.dds", lambda p: dxt5(p, 128, 128))                   # kept: icons
    put(a, r"textures\Small.dds", lambda p: dxt5(p, 32, 32))                # below trigger
    put(a, r"particles\textures\Smoke.dds", lambda p: raw_dds(p, 32, 32))   # particle RGB: same size, DXT
    ents = scan.build_plan([("A", a), ("B", b)], rules)
    by = {(e["group"], e["name"]): e for e in ents}
    check(("General", "Sail_DIF.dds") in by and ("Characters", "Sail_DIF.dds") in by, "name kept per resource group")
    check(by[("General", "Sail_DIF.dds")]["mod"] == "B", "later mod wins inside a group")
    check(by[("Characters", "Sail_DIF.dds")]["mod"] == "A" and "job" in by[("Characters", "Sail_DIF.dds")], "other group has its own copy")
    check("job" in by[("General", "Sail_DIF.dds")] and by[("General", "Sail_DIF.dds")]["job"]["to"] == (32, 32), "64 -> 32")
    check("job" not in by[("General", "Plate.dds")] and "kept" in by[("General", "Plate.dds")]["left"], "armour path kept")
    check(("General", "colour.dds") not in by and ("General", "Big.dds") not in by, "terrain and icons never planned")
    check("job" not in by[("General", "Small.dds")], "below trigger left alone")
    sm = by[("Particles", "Smoke.dds")]
    check("job" in sm and sm["job"]["to"] == (32, 32), "particle RGB DDS planned at the same size")
    out = os.path.join(tmp, "out")
    cache = os.path.join(tmp, "cache.json")
    shrink.run(ents, out, cache, workers=1, log=lambda s: None)
    for rel, side in ((r"textures\Sail_DIF.dds", 32), (r"character\textures\Sail_DIF.dds", 32), (r"particles\textures\Smoke.dds", 32)):
        p = os.path.join(out, rel)
        check(os.path.exists(p), f"copy exists {rel}")
        if os.path.exists(p):
            h = scan.read_dds_header(p)
            check(h and h["cc"] in ("DXT1", "DXT5") and h["w"] == side, f"{rel} is DXT at {side}: {h}")
    ents2 = scan.build_plan([("A", a), ("B", b)], rules)
    shrink.run(ents2, out, cache, workers=1, log=lambda s: None)
    check(all(e.get("cached") for e in ents2 if "job" in e), "second run converts nothing (cache)")
    # particles
    sysb = ("system T\n{\n    technique A\n    {\n        visual_particle_quota 1000\n        default_particle_width 40\n"
            "        default_particle_height 10\n        emitter Point E\n        {\n            emission_rate 60\n"
            "            time_to_live 5\n        }\n    }\n    technique B\n    {\n        emitter Point F\n        {\n"
            "            emission_rate dyn_random\n            {\n                min 2\n                max 10\n            }\n"
            "        }\n    }\n}\n")
    new = particles.scale_text(sysb, 0.5, 0.5, 20.0, 0.7)
    c0, c1 = particles.system_cost(sysb), particles.system_cost(new)
    check("visual_particle_quota 500" in new.replace("                   ", " ").replace("  ", " "), "technique without quota gets half of 500: " + new)
    check("emission_rate 30" in new and "min 1" in new and "max 5" in new, "rates halved")
    check("default_particle_width 28" in new and "default_particle_height 10" in new, "only the billboard above 20 is shrunk")
    check(c1["live"] < c0["live"], "live estimate drops")
    # mesh_fix: a static stray named like a vanilla skinned mesh is found; the vanilla copy lands in the stray's folder
    def fake_mesh(flag):
        return b"\x00\x10[MeshSerializer_v1.8]\n" + struct.pack("<HI", 0x3000, 10) + bytes([flag]) + b"\x00" * 40

    def wb(data):
        return lambda p: open(p, "wb").write(data)
    g, m = os.path.join(tmp, "game"), os.path.join(tmp, "M")
    put(g, r"data\character\meshes\human\Arm_L.mesh", wb(fake_mesh(1)))
    put(m, r"items\limbs\Arm_L.mesh", wb(fake_mesh(0)))
    put(m, r"items\limbs\Other.mesh", wb(fake_mesh(0)))   # no vanilla namesake
    put(m, "M.mod", wb(b"Arm_L_ground.mesh"))
    mr = {"game": g, "mesh_fix": [{"file": "Arm_L.mesh", "src": "character/meshes/human/Arm_L.mesh", "dir": "items/limbs"}]}
    st = meshfix.find_strays([("data", os.path.join(g, "data")), ("M", m)], mr)
    check(len(st) == 1 and st[0]["name"] == "Arm_L.mesh" and not st[0]["referenced"] and st[0]["group"] == "General", f"stray found: {st}")
    mo = os.path.join(tmp, "mout")
    put(mo, r"items\limbs\Old.mesh", wb(b"x"))
    check(meshfix.write(mr, mo) == 1, "mesh_fix writes one file")
    check(meshfix.mesh_flag(os.path.join(mo, "items", "limbs", "Arm_L.mesh")) == 1, "copy is the skinned vanilla file")
    check(not os.path.exists(os.path.join(mo, "items", "limbs", "Old.mesh")), "stale mesh in a mesh_fix folder removed")
    rr = scan.load_rules(KMM_ROOT)
    check(len(rr.get("mesh_fix", [])) == 2 and all(e["dir"] == "items/limbs" for e in rr["mesh_fix"]), "rules/vram.json lists the two arms")
    if FAILS:
        print("FAIL", len(FAILS))
        return 1
    print("ALL OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
