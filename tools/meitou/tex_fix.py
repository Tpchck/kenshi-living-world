"""KMM_TexFix: repair broken uncompressed and mipmapless DDS textures in active Meitou mods.

Meitou's TextureQuality.DropTopMips only drops top mip levels from DXT* textures with MipCount >= 2.
Uncompressed RGBA/RGB DDS files and mipmapless compressed DDS files bypass TextureQuality and stay
at full size in VRAM on a 4 GB GPU.

This script scans the active mod order from build/meitou_mods.cfg (skipping KMM_*), tracks the
winning file per (resource group, lower filename), and repairs:
  - uncompressed DDS (!(pf_flags & 0x4)) >= 256 KB
  - mipmapless DXT1/DXT3/DXT5 DDS (mips <= 1) >= 4 MB
  - oversized 4K+ DXT1/DXT3/DXT5 DDS (max side >= 4096, unless --no-cap-4k)
converting them to full-mipmapped DXT5 (if alpha < 250) or DXT1 (opaque), capping max side at 2048.
Terrain, water, GUI, icons, sky, blood and overlaymaps are never touched.

usage: python -I -X utf8 tools/meitou/tex_fix.py [--install] [--no-cap-4k] [--workers N]
"""
import json
import multiprocessing
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "vram"))
import kmod  # noqa: E402
import scan  # noqa: E402
import shrink  # noqa: E402

VERSION = "texfix-v3"
MOD_NAME = "KMM_TexFix"
STEAM = Path(os.environ.get("KMM_STEAMAPPS", r"C:\Program Files (x86)\Steam\steamapps"))
KENSHI = STEAM / "common" / "Kenshi"
WORKSHOP = STEAM / "workshop" / "content" / "233860"
OUT_DIR = ROOT / "build" / MOD_NAME
CACHE_PATH = ROOT / "build" / "tex_fix_cache.json"
MODS_CFG = ROOT / "build" / "meitou_mods.cfg"

MIN_UNCOMP_BYTES = 256 * 1024
MIN_NOMIP_BYTES = 4 * 1024 * 1024
SKIP_RX = re.compile(
    r"(^|/)(newland/land/|overlaymaps/|flowmaps?/|gui/|icons/|editor/|foliage/|skyx/|blood/|landscape/)"
    r"|^materials/|(/|^)water\.|(/|^)gui_map\.dds$|(/|^)gui_",
    re.I,
)


def mod_folders() -> dict:
    loc = {}
    for base in (WORKSHOP, KENSHI / "mods"):
        if not base.exists():
            continue
        for d in base.iterdir():
            if d.is_dir():
                for f in d.glob("*.mod"):
                    loc[f.name] = d
    return loc


def active_mods() -> list[tuple[str, Path]]:
    loc = mod_folders()
    if not MODS_CFG.exists():
        raise FileNotFoundError(f"Missing {MODS_CFG}")
    out = []
    for line in MODS_CFG.read_text(encoding="utf-8", errors="replace").splitlines():
        m = line.strip()
        if not m or m.startswith("KMM_"):
            continue
        d = loc.get(m)
        if d is not None:
            out.append((m, d))
    return out


def dds_info(path: Path, cap_4k: bool = True):
    try:
        sz = path.stat().st_size
        if sz < MIN_UNCOMP_BYTES:
            return None
        with path.open("rb") as f:
            hdr = f.read(148)
        if len(hdr) < 128 or hdr[:4] != b"DDS ":
            return None
        h, w = struct.unpack_from("<II", hdr, 12)
        mips = struct.unpack_from("<I", hdr, 28)[0]
        pf_flags, fcc_raw, bits, rm, gm, bm, am = struct.unpack_from("<IIIIIII", hdr, 80)
        is_fourcc = bool(pf_flags & 0x4)
        fourcc = fcc_raw.to_bytes(4, "little").decode("ascii", "replace") if is_fourcc else "RGB"
        if w < 4 or h < 4:
            return None
        if not is_fourcc:
            if bits not in (24, 32):
                return None
            return {"reason": "uncompressed", "sz": sz, "w": w, "h": h, "mips": mips, "cc": "RGB"}
        if fourcc in ("DXT1", "DXT3", "DXT5"):
            if mips <= 1 and sz >= MIN_NOMIP_BYTES:
                return {"reason": "no_mipmaps", "sz": sz, "w": w, "h": h, "mips": mips, "cc": fourcc}
            if cap_4k and max(w, h) >= 4096:
                return {"reason": "oversized_4k", "sz": sz, "w": w, "h": h, "mips": mips, "cc": fourcc}
        return None
    except OSError:
        return None


def target_size(w: int, h: int) -> tuple[int, int]:
    while max(w, h) >= 4096:
        w = max(4, w // 2)
        h = max(4, h // 2)
    # DXT blocks require multiples of 4
    w = max(4, (w + 3) & ~3) if w % 4 else w
    h = max(4, (h + 3) & ~3) if h % 4 else h
    return w, h


def convert_one(job: tuple[str, str, int, int]):
    src, dst, tw, th = job
    from PIL import Image
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        im = shrink.read_rgba(src, ".dds")
        pf = "DXT5" if im.getchannel("A").getextrema()[0] < 250 else "DXT1"
        if im.size != (tw, th):
            im = im.resize((tw, th), Image.LANCZOS)
        mips = shrink.write_dds(im, pf, dst)
        out_sz = os.path.getsize(dst)
        return src, dst, pf, mips, out_sz, None
    except Exception as e:
        return src, dst, None, 0, 0, f"{type(e).__name__}: {e}"


def game_running() -> bool:
    r = subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace")
    txt = r.stdout.lower()
    return ("meitouclient" in txt) or ("kenshi_x64" in txt)


def collect_winners(mods: list[tuple[str, Path]]) -> dict:
    winners = {}
    for mod_name, root in mods:
        for dp, dn, fn in os.walk(root):
            dn.sort()
            for f in sorted(fn):
                if not f.lower().endswith(".dds"):
                    continue
                full = Path(dp) / f
                rel_posix = full.relative_to(root).as_posix()
                if SKIP_RX.search(rel_posix):
                    continue
                grp = scan.group_of(rel_posix)
                if grp is None:
                    continue
                winners[(grp, f.lower())] = (mod_name, rel_posix, full)
    return winners


def main(argv: list[str]) -> int:
    do_install = "--install" in argv
    cap_4k = "--no-cap-4k" not in argv
    workers = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else max(1, min(8, (os.cpu_count() or 2) - 1))
    if do_install and game_running():
        print("tex_fix: a game is running; refusing --install")
        return 1

    t0 = time.time()
    mods = active_mods()
    print(f"tex_fix: scanning {len(mods)} active mods from {MODS_CFG.name}", flush=True)
    winners = collect_winners(mods)
    print(f"tex_fix: {len(winners)} winning DDS assets found in {time.time() - t0:.1f}s", flush=True)

    planned = []
    for (grp, _lname), (mod_name, rel_posix, full) in sorted(winners.items(), key=lambda kv: kv[1][1].lower()):
        info = dds_info(full, cap_4k=cap_4k)
        if info is None:
            continue
        tw, th = target_size(info["w"], info["h"])
        st = full.stat()
        key = [str(full), st.st_size, st.st_mtime_ns, tw, th, VERSION]
        planned.append({
            "mod": mod_name,
            "grp": grp,
            "rel": rel_posix,
            "src": str(full),
            "dst": str(OUT_DIR / rel_posix),
            "in_sz": info["sz"],
            "w": info["w"],
            "h": info["h"],
            "tw": tw,
            "th": th,
            "cc": info["cc"],
            "reason": info["reason"],
            "key": key,
        })

    cache = {}
    if CACHE_PATH.exists():
        try:
            cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cache = {}

    todo = []
    for e in planned:
        c = cache.get(e["rel"])
        if c and c.get("key") == e["key"] and os.path.exists(e["dst"]):
            e["out_sz"] = os.path.getsize(e["dst"])
            e["pf"] = c.get("pf", "?")
            e["cached"] = True
        else:
            todo.append(e)

    print(f"tex_fix: {len(planned)} broken DDS planned ({len(planned) - len(todo)} cached, {len(todo)} to convert)", flush=True)
    todo.sort(key=lambda e: -e["in_sz"])
    errors = []
    if todo:
        jobs = [(e["src"], e["dst"], e["tw"], e["th"]) for e in todo]
        if workers > 1 and len(jobs) >= 4:
            with multiprocessing.Pool(workers) as pool:
                results = list(pool.imap(convert_one, jobs, chunksize=2))
        else:
            results = [convert_one(j) for j in jobs]
        for e, (_src, dst, pf, mips, out_sz, err) in zip(todo, results):
            if err:
                errors.append((e["mod"], e["rel"], err))
                e["failed"] = True
                if os.path.exists(dst):
                    os.remove(dst)
            else:
                e["pf"] = pf
                e["mips"] = mips
                e["out_sz"] = out_sz

    # Build new cache & prune stale outputs
    new_cache = {}
    keep_rels = set()
    for e in planned:
        if e.get("failed"):
            continue
        new_cache[e["rel"]] = {"key": e["key"], "pf": e.get("pf", "?"), "mod": e["mod"]}
        keep_rels.add(e["rel"].lower())

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for f in list(OUT_DIR.rglob("*.dds")):
        rp = f.relative_to(OUT_DIR).as_posix().lower()
        if rp not in keep_rels:
            f.unlink()

    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_cache = CACHE_PATH.with_suffix(".tmp")
    tmp_cache.write_text(json.dumps(new_cache, indent=0, sort_keys=True), encoding="utf-8", newline="\n")
    os.replace(tmp_cache, CACHE_PATH)

    # Write minimal empty FCS .mod header
    mod_path = OUT_DIR / f"{MOD_NAME}.mod"
    kmod.write(
        kmod.ModFile(
            kmod.FILE_MOD17,
            kmod.Header(author="KMM", description="Repaired mipmapped DXT copies of uncompressed or mipmapless DDS textures"),
            0,
            [],
        ),
        str(mod_path),
    )

    ok = [e for e in planned if not e.get("failed")]
    in_mb = sum(e["in_sz"] for e in ok) / 1048576
    out_mb = sum(e["out_sz"] for e in ok) / 1048576
    by_reason = Counter(e["reason"] for e in ok)
    saved_by_mod = Counter()
    cnt_by_mod = Counter()
    for e in ok:
        saved_by_mod[e["mod"]] += (e["in_sz"] - e["out_sz"]) / 1048576
        cnt_by_mod[e["mod"]] += 1

    print(f"tex_fix: done in {time.time() - t0:.1f}s | fixed={len(ok)} errors={len(errors)} reasons={dict(by_reason)}")
    print(f"tex_fix: disk size {in_mb:.1f} MB -> {out_mb:.1f} MB (saved {in_mb - out_mb:.1f} MB)")
    print("tex_fix: top 10 mods by MB saved:")
    for m, mb_saved in saved_by_mod.most_common(10):
        print(f"  {mb_saved:7.1f} MB ({cnt_by_mod[m]:3d} files) | {m}")
    if errors:
        print("tex_fix: errors (first 10):")
        for m, rel, err in errors[:10]:
            print(f"  {m} :: {rel} -> {err}")

    if do_install:
        if game_running():
            print("tex_fix: a game started during conversion; refusing install")
            return 1
        dst_mod = KENSHI / "mods" / MOD_NAME
        if dst_mod.exists():
            shutil.rmtree(dst_mod)
        shutil.copytree(OUT_DIR, dst_mod)
        print(f"tex_fix: installed -> {dst_mod}")
    return 0


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main(sys.argv[1:]))
