r"""KMM_Vram selection: a header scan of the textures of the enabled mods (not the last session).

Owner word 01.12: only sources of 4096 px or more on a side are touched; they go to 2048 (DXT5 with alpha, DXT1 without,
full mips; BC7 and uncompressed are decoded first). Everything below 4096 stays as it is, whatever its format. The old
1024 caps and the level2 rule are retired.

Input: the game's data/mods.cfg order (last wins), the mod folders (Kenshi\mods\<Name> or the workshop folder that holds
<Name>.mod), vanilla data first. Each texture file gets a resource group from its first folder inside the mod (the engine's
folder to group mapping, checked against the "Added resource location" lines of kenshi.log: character/animal ->
Characters, particles -> Particles, everything else -> General). The same file name may exist in several groups
(Sailback_DIF.dds in animal/ and buildings/): the winner is chosen per group, so every group that holds the name gets its own
copy in KMM_Vram. Icons, GUI, terrain, water, foliage and sky are never touched. Header read is 128 bytes per DDS.
python -I -X utf8 tools/vram/scan.py prints the plan summary (no files written)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
import json
import os
import re
import struct
import sys
from concurrent.futures import ThreadPoolExecutor

EXT = (".dds", ".png", ".tga")
GROUP_DIR = {"Characters": os.path.join("character", "textures"), "Particles": os.path.join("particles", "textures"),
             "General": "textures"}
FIRST_GROUP = {"character": "Characters", "animal": "Characters", "particles": "Particles"}
SKIP_FIRST = {"icons", "gui", "editor", "foliage", "newland", "materials", "skyx", "blood", "landscape", "overlaymaps"}
BPP = {"DXT1": 0.5, "DXT3": 1.0, "DXT5": 1.0, "BC7": 1.0}


def load_rules(root):
    """rules/vram.json plus the machine paths ("game", "workshop") from tools/paths.py (env, kmm.local.json, Steam defaults)."""
    d = json.load(open(os.path.join(root, "rules", "vram.json"), encoding="utf-8"))
    import paths
    d["game"], d["workshop"] = paths.GAME, paths.WORKSHOP
    return d


def enabled_mods(game, workshop, cfg=None):
    """[(name, root)] in load order: vanilla data first, then mods.cfg; a missing folder is skipped. KMM_Vram is never a source."""
    cfg = cfg or os.path.join(game, "data", "mods.cfg")
    names = [l.strip() for l in open(cfg, encoding="utf-8", errors="replace") if l.strip().lower().endswith(".mod")]
    ws = {}
    if os.path.isdir(workshop):
        for d in os.listdir(workshop):
            p = os.path.join(workshop, d)
            if os.path.isdir(p):
                for f in os.listdir(p):
                    if f.lower().endswith(".mod"):
                        ws.setdefault(f.lower(), p)
    out = [("data", os.path.join(game, "data"))]
    for n in names:
        stem = n[:-4]
        if stem == "KMM_Vram":
            continue
        p = os.path.join(game, "mods", stem)
        if os.path.exists(os.path.join(p, n)):
            out.append((stem, p))
        elif n.lower() in ws:
            out.append((stem, ws[n.lower()]))
    return out


def group_of(rel):
    """Resource group of a mod-relative path, or None when the file is left alone."""
    first = rel.replace("\\", "/").split("/")[0].lower()
    if first in SKIP_FIRST:
        return None
    return FIRST_GROUP.get(first, "General")


def read_dds_header(path):
    """Header facts: w, h, cc ('DXT1','DXT3','DXT5','BC7','RGB', or other fourcc / 'DX10:<n>'), bytes per pixel, alpha mask flag."""
    with open(path, "rb") as f:
        b = f.read(148)
    if len(b) < 128 or b[:4] != b"DDS ":
        return None
    h, w = struct.unpack_from("<II", b, 12)
    flags, fcc, bits, rm, gm, bm, am = struct.unpack_from("<IIIIIII", b, 80)
    cc = b[84:88].decode("ascii", "replace") if flags & 4 else "RGB"
    if cc == "DX10":
        dx = struct.unpack_from("<I", b, 128)[0] if len(b) >= 132 else 0
        cc = "BC7" if dx in (98, 99) else f"DX10:{dx}"
    return {"w": w, "h": h, "cc": cc, "bits": bits, "masks": (rm, gm, bm, am), "alpha": bool(flags & 1)}


def mb(w, h, fmt, bits=32):
    if fmt in BPP:
        bpp = BPP[fmt]
    elif fmt in ("RGB", "RGBA", "PNG", "TGA"):
        bpp = 4.0 if bits >= 24 else bits / 8.0
    else:
        bpp = 1.0
    return w * h * bpp * 4 / 3 / 2 ** 20


def fit(w, h, side):
    while max(w, h) > side:
        w, h = max(1, w // 2), max(1, h // 2)
    return w, h


def collect(mods, audit=None):
    """{(group, lower name): {name, mod, rel, path}}; a later mod (and a later path inside a mod) replaces an earlier one."""
    win = {}
    for mod, root in mods:
        for dp, dn, fn in os.walk(root):
            dn.sort()
            relDir = os.path.relpath(dp, root)
            for f in sorted(fn):
                if not f.lower().endswith(EXT):
                    continue
                rel = f if relDir == "." else os.path.join(relDir, f)
                g = group_of(rel)
                if g:
                    win[(g, f.lower())] = {"name": f, "mod": mod, "rel": rel, "path": os.path.join(dp, f)}
    for t in (audit or []):   # the session audit as an extra input: a loaded file the walk did not see
        p, rel = t.get("path"), t.get("rel")
        if p and rel and os.path.exists(p) and t.get("mod") != "KMM_Vram":
            g = group_of(rel)
            if g and (g, t["name"].lower()) not in win:
                win[(g, t["name"].lower())] = {"name": t["name"], "mod": t["mod"], "rel": rel, "path": p, "audit": True}
    return win


def inspect(e, rules):
    """Header facts and the decision for one winner. Returns the entry with `job` (a dict) or `left` (a reason)."""
    path, rel, name = e["path"], e["rel"], e["name"]
    skip = re.compile(rules["skip_rx"], re.I)
    ext = os.path.splitext(name)[1].lower()
    try:
        if ext == ".dds":
            h = read_dds_header(path)
            if not h:
                e["left"] = "not a DDS header"
                return e
            w, ht, cc = h["w"], h["h"], h["cc"]
            e.update(w=w, h=ht, cc=cc, mb=mb(w, ht, cc, h["bits"]), bits=h["bits"])
        else:
            from PIL import Image
            with Image.open(path) as im:
                w, ht = im.size
                mode = im.mode
            cc = ext[1:].upper()
            e.update(w=w, h=ht, cc=cc, mb=mb(w, ht, cc), bits=32, mode=mode)
    except Exception as ex:   # a broken file stays where it is
        e["left"] = f"unreadable: {type(ex).__name__}"
        return e
    if skip.search(rel):
        e["left"] = "terrain/water (skip_rx)"
        return e
    if e["group"] == "Particles" and ext == ".dds" and cc == "RGB" and max(w, ht) >= rules["particle_texture_side_min"]:
        e["job"] = {"mode": "dds", "pf": None, "to": (w, ht)}   # owner 01.12: particles may be compressed, same size
        return e
    cap, side = rules["target_side"], max(w, ht)
    if re.search(rules["keep_rx"], rel, re.I):
        e["left"] = "armour/weapon path kept" if side >= rules["trigger_side"] else "below 4096"
        return e
    if side < rules["trigger_side"]:
        e["left"] = "below 4096"
        return e
    if ext == ".dds":
        if cc == "DXT1":
            pf = "DXT1"
        elif cc in ("DXT3", "DXT5"):
            pf = "DXT5"
        elif cc in ("RGB", "BC7"):
            pf = None   # DXT5, or DXT1 when the alpha is opaque: decided on the decoded pixels
        else:
            e["left"] = f"format {cc} not handled"
            return e
        tw, th = fit(w, ht, cap)
        e["job"] = {"mode": "dds", "pf": pf, "to": (tw, th)}
    else:
        tw, th = fit(w, ht, cap)
        if e.get("mode") not in ("RGB", "RGBA", "L", "LA", "P"):
            e["left"] = f"{ext[1:]} mode {e.get('mode')} not handled"
            return e
        e["job"] = {"mode": ext[1:], "pf": None, "to": (tw, th)}
    return e


def build_plan(mods, rules, audit=None, workers=16):
    """Plan for every texture winner: entries with `job` are converted, the others carry `left`."""
    win = collect(mods, audit)
    keys = sorted(win)
    with ThreadPoolExecutor(workers) as ex:
        ents = list(ex.map(lambda k: inspect(dict(win[k], group=k[0]), rules), keys))
    return ents


def main():
    from paths import ROOT
    rules = load_rules(ROOT)
    mods = enabled_mods(rules["game"], rules["workshop"])
    ents = build_plan(mods, rules)
    jobs = [e for e in ents if "job" in e]
    print(f"mods {len(mods)}, textures {len(ents)}, to convert {len(jobs)}, MB before {sum(e['mb'] for e in jobs):.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
