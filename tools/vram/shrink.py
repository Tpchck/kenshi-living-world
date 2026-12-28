"""KMM_Vram: lighter copies of the textures of the enabled mods (crash 18.11 and 30.11: GTX 1650 4 GB, DXGI device hung).

The engine looks a texture up by file name; for the same name in one resource group the last resource path in mods.cfg order
wins, and KMM_Vram is last. Selection is a header scan of the enabled mods (tools/vram/scan.py), caps in rules/vram.json.
Each copy is written into the KMM_Vram folder of every resource group that holds the name (textures/, character/textures/,
particles/textures/), made from that group's own winner. Third-party mods and data are only read.

Cache: build/vram_cache.json maps a copy to (source path, size, mtime_ns, target, version); a copy whose key is unchanged and
whose file exists is not converted again. The manifest is a build product (build/ is not tracked); deleting it only costs a rerun.
Registry: rules/vram.json no longer holds a texture list (it was append-only, from one session audit); the plan is generated
from the files on every run and listed in logs/vram_shrink.txt.

python -I -X utf8 tools/vram/shrink.py [--audit] [--workers N] [--out DIR]
  --audit: also take loaded files of logs/vram_audit.json that the folder walk did not find."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
import io
import json
import multiprocessing
import os
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scan  # noqa: E402

VERSION = "v3"
MOD = "KMM_Vram"


def resize_rgba(im, size):
    """Resize channels independently so Kenshi gloss/specular maps with low alpha never zero out RGB."""
    from PIL import Image
    if im.mode != "RGBA":
        return im.resize(size, Image.LANCZOS)
    r, g, b, a = im.split()
    return Image.merge("RGBA", (
        r.resize(size, Image.LANCZOS),
        g.resize(size, Image.LANCZOS),
        b.resize(size, Image.LANCZOS),
        a.resize(size, Image.LANCZOS),
    ))


def read_rgba(path, ext):
    """RGBA Pillow image of the top level. Uncompressed DDS: a numpy read of the first level (Pillow's decoder took 8 s for 2048)."""
    from PIL import Image
    if ext == ".dds":
        h = scan.read_dds_header(path)
        rm, gm, bm, am = h["masks"]
        bits = h["bits"]
        idx = {0xFF: 0, 0xFF00: 1, 0xFF0000: 2, 0xFF000000: 3}
        if h["cc"] == "RGB" and bits in (24, 32) and rm in idx and gm in idx and bm in idx:
            import numpy as np
            n = bits // 8
            with open(path, "rb") as f:
                f.seek(128)
                raw = f.read(h["w"] * h["h"] * n)
            if len(raw) == h["w"] * h["h"] * n:
                a = np.frombuffer(raw, np.uint8).reshape(h["h"], h["w"], n)
                out = np.empty((h["h"], h["w"], 4), np.uint8)
                out[..., 0], out[..., 1], out[..., 2] = a[..., idx[rm]], a[..., idx[gm]], a[..., idx[bm]]
                out[..., 3] = a[..., idx[am]] if (h["alpha"] and am in idx and n == 4) else 255
                return Image.fromarray(out, "RGBA")
    im = Image.open(path)
    im.load()
    return im.convert("RGBA")


def encode_level(im, pf):
    b = io.BytesIO()
    im.save(b, "DDS", pixel_format=pf)
    d = b.getvalue()
    if d[84:88] == b"DX10":
        raise ValueError("DX10 header from encoder")
    return d[:128], d[128:]


def write_dds(im, pf, dst):
    """DDS with a full mip chain down to 1x1: each level encoded by Pillow, the first level's header plus the mip count."""
    from PIL import Image
    levels, cur = [], im
    while True:
        levels.append(cur)
        if cur.size == (1, 1):
            break
        cur = resize_rgba(cur, (max(1, cur.size[0] // 2), max(1, cur.size[1] // 2)))
    head, body = None, []
    for lv in levels:
        h, d = encode_level(lv, pf)
        head = head or bytearray(h)
        body.append(d)
    struct.pack_into("<I", head, 8, struct.unpack_from("<I", head, 8)[0] | 0x20000)       # DDSD_MIPMAPCOUNT
    struct.pack_into("<I", head, 28, len(levels))
    struct.pack_into("<I", head, 108, struct.unpack_from("<I", head, 108)[0] | 0x400008)  # COMPLEX | MIPMAP
    tmp = dst + ".tmp"
    with open(tmp, "wb") as f:
        f.write(bytes(head))
        for d in body:
            f.write(d)
    os.replace(tmp, dst)
    return len(levels)


def convert(job):
    """Worker: one copy. job = (src, dst, ext, mode, pf, (w, h)). Returns (dst, pf_used, error)."""
    from PIL import Image
    src, dst, ext, mode, pf, to = job
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if mode == "dds":
            im = read_rgba(src, ext)
            if pf is None:
                pf = "DXT5" if im.getchannel("A").getextrema()[0] < 250 else "DXT1"
            if im.size != tuple(to):
                im = resize_rgba(im, tuple(to))
            write_dds(im, pf, dst)
            return dst, pf, None
        im = Image.open(src)
        im.load()
        if im.mode == "P":
            im = im.convert("RGBA")
        im = resize_rgba(im, tuple(to))
        tmp = dst + ".tmp"
        im.save(tmp, "PNG" if mode == "png" else "TGA")
        os.replace(tmp, dst)
        return dst, mode.upper(), None
    except Exception as e:   # a broken source: no copy, the texture stays at the source
        return dst, pf, f"{type(e).__name__}: {e}"


def out_rel(e):
    return os.path.join(scan.GROUP_DIR[e["group"]], e["name"])


def key_of(e):
    st = os.stat(e["path"])
    return [e["path"], st.st_size, st.st_mtime_ns, list(e["job"]["to"]), e["job"]["pf"], e["job"]["mode"], VERSION]


def run(ents, out, cache_path, workers=None, log=print):
    """Convert the planned entries (those with `job`) into `out`. Unchanged copies (same key, file present) are reused."""
    cache = {}
    if os.path.exists(cache_path):
        try:
            cache = json.load(open(cache_path, encoding="utf-8"))
        except (OSError, ValueError):
            cache = {}
    jobs, todo = [e for e in ents if "job" in e], []
    for e in jobs:
        rel = out_rel(e)
        e["rel_out"] = rel
        e["key"] = key_of(e)
        c = cache.get(rel)
        if c and c["key"] == e["key"] and os.path.exists(os.path.join(out, rel)):
            e["to_pf"] = c["pf"]
            e["cached"] = True
        else:
            todo.append(e)
    todo.sort(key=lambda e: (-e["mb"], e["rel_out"]))   # the heavy ones first: the pool stays busy to the end
    t0 = time.time()
    log(f"vram: {len(jobs)} copies planned, {len(jobs) - len(todo)} cached, {len(todo)} to convert")
    args = [(e["path"], os.path.join(out, e["rel_out"]), os.path.splitext(e["name"])[1].lower(), e["job"]["mode"],
             e["job"]["pf"], e["job"]["to"]) for e in todo]
    workers = workers or max(1, min(12, (os.cpu_count() or 2) - 1))
    pool = multiprocessing.Pool(workers) if todo and workers > 1 and len(todo) >= 4 else None
    it = pool.imap(convert, args, chunksize=2) if pool else map(convert, args)   # ordered: the report does not depend on timing
    for n, (e, (dst, pf, err)) in enumerate(zip(todo, it), 1):
        if err:
            e["left"] = f"error: {err}"
            e.pop("job", None)
        else:
            e["to_pf"] = pf
        if n % 100 == 0 or n == len(todo):
            log(f"vram: converted {n}/{len(todo)}  {time.time() - t0:.0f} s")
    if pool:
        pool.close()
        pool.join()
    new = {}
    for e in jobs:
        if "job" in e:
            new[e["rel_out"]] = {"key": e["key"], "pf": e["to_pf"]}
            w, h = e["job"]["to"]
            e["mb_to"] = scan.mb(w, h, e["to_pf"] if e["to_pf"] in scan.BPP else e["cc"])
        else:   # failed: no half copy stays
            p = os.path.join(out, e["rel_out"])
            if os.path.exists(p):
                os.remove(p)
    have = {k.lower() for k in new}
    for d in set(scan.GROUP_DIR.values()):   # copies of entries that are no longer planned: remove
        full = os.path.join(out, d)
        if os.path.isdir(full):
            for f in os.listdir(full):
                if os.path.join(d, f).lower() not in have:
                    os.remove(os.path.join(full, f))
    os.makedirs(os.path.dirname(cache_path), exist_ok=True)
    tmp = cache_path + ".tmp"
    json.dump(new, open(tmp, "w", encoding="utf-8", newline="\n"), indent=0, sort_keys=True)
    os.replace(tmp, cache_path)
    return ents


def report(ents, secs):
    jobs = [e for e in ents if "job" in e]
    lines = [f"KMM_Vram: {len(jobs)} copies of {len(ents)} textures of the enabled mods, run {secs:.0f} s",
             "(MB: width x height x bytes per pixel x 4/3 mips; an estimate, not a measured VRAM figure)", "",
             "per resource group (copies, MB before -> after, saved):"]
    tb = ta = 0.0
    for g in sorted({e["group"] for e in ents}):
        j = [e for e in jobs if e["group"] == g]
        b, a = sum(e["mb"] for e in j), sum(e["mb_to"] for e in j)
        tb, ta = tb + b, ta + a
        lines.append(f"  {g:<11} {len(j):5d}  {b:8.0f} -> {a:7.0f}  saved {b - a:8.0f}")
    lines.append(f"  {'total':<11} {len(jobs):5d}  {tb:8.0f} -> {ta:7.0f}  saved {tb - ta:8.0f}")
    lines += ["", "per mod (top 25 by saved MB):"]
    pm = {}
    for e in jobs:
        r = pm.setdefault(e["mod"], [0, 0.0, 0.0])
        r[0] += 1
        r[1] += e["mb"]
        r[2] += e["mb_to"]
    for m, r in sorted(pm.items(), key=lambda kv: -(kv[1][1] - kv[1][2]))[:25]:
        lines.append(f"  {r[0]:5d}  {r[1]:8.0f} -> {r[2]:7.0f}  {m}")
    left = sorted((e for e in ents if "job" not in e and e.get("mb")), key=lambda e: -e["mb"])
    reasons = {}
    for e in left:
        k = "error" if e["left"].startswith("error") else e["left"]
        r = reasons.setdefault(k, [0, 0.0])
        r[0] += 1
        r[1] += e["mb"]
    lines += ["", "left alone, by reason (files, MB):"] + [f"  {v[0]:5d} {v[1]:8.0f}  {k}" for k, v in sorted(reasons.items(), key=lambda kv: -kv[1][1])]
    lines += ["", "top 30 skipped by MB (not converted; 'already small' and terrain included):"]
    for e in left[:30]:
        lines.append(f"  {e['mb']:6.1f}  {e['w']}x{e['h']} {e['cc']:<6} {e['left'][:40]:<40} {e['mod']}  {e['rel']}")
    lines += ["", "skipped, not 'already small' (top 30):"]
    for e in [x for x in left if x["left"] != "already small"][:30]:
        lines.append(f"  {e['mb']:6.1f}  {e['w']}x{e['h']} {e['cc']:<6} {e['left'][:40]:<40} {e['mod']}  {e['rel']}")
    lines += ["", "copies (MB before -> after, from -> to, mod, group, file):"]
    for e in sorted(jobs, key=lambda e: -e["mb"]):
        lines.append(f"  {e['mb']:6.1f} -> {e['mb_to']:5.1f}  {e['w']}x{e['h']} {e['cc']} -> {e['job']['to'][0]}x{e['job']['to'][1]} {e['to_pf']}"
                     f"  {e['mod']}  {e['group']}  {e['name']}")
    return lines


def main():
    from paths import ROOT
    args = sys.argv[1:]
    workers = int(args[args.index("--workers") + 1]) if "--workers" in args else None
    out = args[args.index("--out") + 1] if "--out" in args else os.path.join(ROOT, "build", MOD)
    rules = scan.load_rules(ROOT)
    audit = None
    ap = os.path.join(ROOT, "logs", "vram_audit.json")
    if "--audit" in args and os.path.exists(ap):
        audit = json.load(open(ap, encoding="utf-8"))["textures"]
    t0 = time.time()
    mods = scan.enabled_mods(rules["game"], rules["workshop"])
    print(f"vram: {len(mods)} sources in mods.cfg order, scanning headers", flush=True)
    ents = scan.build_plan(mods, rules, audit)
    print(f"vram: {len(ents)} textures scanned in {time.time() - t0:.0f} s", flush=True)
    run(ents, out, os.path.join(os.path.dirname(out), "vram_cache.json"), workers, log=lambda s: print(s, flush=True))
    import meshfix
    print(f"vram: mesh_fix {meshfix.write(rules, out)} vanilla meshes copied", flush=True)
    import kmod
    kmod.write(kmod.ModFile(kmod.FILE_MOD17, kmod.Header(author="KMM", description="KMM VRAM: lighter copies of heavy textures"), 0, []),
               os.path.join(out, MOD + ".mod"))
    txt = report(ents, time.time() - t0)
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    open(os.path.join(ROOT, "logs", "vram_shrink.txt"), "w", encoding="utf-8").write("\n".join(txt) + "\n")
    print("\n".join(txt[:40]))
    return 0


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
