"""Ужатые копии тяжёлых текстур в своём моде KMM_Vram (вылет 18.11: nvlddmkm 153, видеопамять GTX 1650 4 ГБ).

Движок ищет текстуру по имени файла; при одинаковом имени берёт последний путь ресурса в порядке mods.cfg
(tools/vram/audit.py, 90 из 94 дублей). KMM_Vram стоит в хвосте load_order, поэтому его копия перекрывает источник.
Сторонние моды и data только читаются.

rules/vram.json:
  textures  — реестр: имя -> {mod, rel, w, h, ifmt}. Только дописывается (python ... --select берёт тяжёлые из
              logs/vram_audit.json последней сессии), чтобы ужатая однажды текстура оставалась ужатой и в следующих сборках;
  skip_rx   — пути, которые не трогаем (ландшафт: overlaymaps, water, flowmap — размер завязан на тайлы мира);
  max_side  — DDS: сторона не больше (4096 -> 2048), формат DXT тот же; несжатый DDS -> DXT5 (есть альфа) или DXT1;
  png_side  — PNG/TGA остаются своим форматом (расширение задаёт кодек движка), сторона не больше png_side.
  level2    — второй уровень одной правкой (enabled): броня, оружие, персонажи (path_rx по пути в моде, кроме skip_rx)
              ужимаются до max_side, включая сжатые 2048 из последнего аудита (их дописывает этот же запуск).
Каждая DDS-копия с полной цепочкой мипов (Pillow кодирует уровень, заголовок собирается здесь).
python -I -X utf8 tools/vram/shrink.py [--select]  -> build/KMM_Vram/textures/*, build/KMM_Vram/KMM_Vram.mod, отчёт"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import io
import json
import os
import re
import struct
import sys

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import kmod  # noqa: E402

ROOT = KMM_ROOT
RULES = os.path.join(ROOT, "rules", "vram.json")
AUDIT = os.path.join(ROOT, "logs", "vram_audit.json")
OUT = os.path.join(ROOT, "build", "KMM_Vram")
MOD = "KMM_Vram"
COMPRESSED = ("PF_DXT", "PF_BC")


def load_rules():
    return json.load(open(RULES, encoding="utf-8"))


def select(R):
    """Дописать в реестр тяжёлые текстуры последней сессии (audit.py)."""
    A = json.load(open(AUDIT, encoding="utf-8"))
    skip = re.compile(R["skip_rx"], re.I)
    n = 0
    for t in A["textures"]:
        if not t.get("heavy") or not t.get("path") or skip.search(t["rel"]) or t["mod"] == MOD:
            continue
        if t["name"].lower() not in {k.lower() for k in R["textures"]}:
            R["textures"][t["name"]] = {"mod": t["mod"], "rel": t["rel"], "w": t["w"], "h": t["h"], "ifmt": t["ifmt"]}
            n += 1
    R["textures"] = dict(sorted(R["textures"].items(), key=lambda kv: kv[0].lower()))
    open(RULES, "w", encoding="utf-8", newline="\n").write(json.dumps(R, ensure_ascii=False, indent=1) + "\n")
    return n


def level2_rx(R):
    L2 = R.get("level2") or {}
    if not L2.get("enabled"):
        return None
    inc, exc = re.compile(L2["path_rx"], re.I), re.compile(L2["skip_rx"], re.I)
    return lambda rel: bool(inc.search(rel)) and not exc.search(rel)


def select2(R):
    """Второй уровень: сжатые 2048 брони/оружия/персонажей из последнего аудита — в реестр."""
    pick = level2_rx(R)
    if pick is None or not os.path.exists(AUDIT):
        return 0
    A = json.load(open(AUDIT, encoding="utf-8"))
    have = {k.lower() for k in R["textures"]}
    n = 0
    for t in A["textures"]:
        if (t.get("path") and t["mod"] != MOD and max(t["w"], t["h"]) > R["level2"]["max_side"] and pick(t["rel"])
                and t["name"].lower() not in have):
            R["textures"][t["name"]] = {"mod": t["mod"], "rel": t["rel"], "w": t["w"], "h": t["h"], "ifmt": t["ifmt"], "level": 2}
            n += 1
    R["textures"] = dict(sorted(R["textures"].items(), key=lambda kv: kv[0].lower()))
    open(RULES, "w", encoding="utf-8", newline="\n").write(json.dumps(R, ensure_ascii=False, indent=1) + "\n")
    return n


def source_path(t):
    """Файл-источник: корень мода (data / Kenshi\\mods / workshop по имени .mod) + rel."""
    game = R_GLOBAL["game"]
    if t["mod"] == "data":
        return os.path.join(game, "data", t["rel"])
    p = os.path.join(game, "mods", t["mod"], t["rel"])
    if os.path.exists(p):
        return p
    work = R_GLOBAL["workshop"]
    for d in os.listdir(work):
        if os.path.exists(os.path.join(work, d, t["mod"] + ".mod")):
            return os.path.join(work, d, t["rel"])
    return None


def dds_fourcc(path):
    with open(path, "rb") as f:
        b = f.read(128)
    if b[:4] != b"DDS ":
        return None
    flags = struct.unpack_from("<I", b, 80)[0]
    return b[84:88].decode("ascii", "replace") if flags & 4 else "RGB"


def fit(w, h, side):
    while max(w, h) > side:
        w, h = max(1, w // 2), max(1, h // 2)
    return w, h


def encode_level(im, pf):
    b = io.BytesIO()
    im.save(b, "DDS", pixel_format=pf)
    d = b.getvalue()
    if d[84:88] == b"DX10":
        raise ValueError("DX10 header from encoder")
    return d[:128], d[128:]


def write_dds(im, pf, dst):
    """DDS с цепочкой мипов до 1x1: каждый уровень — Pillow DXT, заголовок первого уровня + mipmapcount."""
    levels, cur = [], im
    while True:
        levels.append(cur)
        if cur.size == (1, 1):
            break
        cur = cur.resize((max(1, cur.size[0] // 2), max(1, cur.size[1] // 2)), Image.LANCZOS)
    head, body = None, []
    for lv in levels:
        h, d = encode_level(lv, pf)
        head = head or bytearray(h)
        body.append(d)
    struct.pack_into("<I", head, 8, struct.unpack_from("<I", head, 8)[0] | 0x20000)       # DDSD_MIPMAPCOUNT
    struct.pack_into("<I", head, 28, len(levels))
    struct.pack_into("<I", head, 108, struct.unpack_from("<I", head, 108)[0] | 0x400008)  # COMPLEX | MIPMAP
    with open(dst, "wb") as f:
        f.write(bytes(head))
        for d in body:
            f.write(d)
    return len(levels)


GROUP_DIRS = {"character": os.path.join("character", "textures"), "animal": os.path.join("character", "textures"),
              "particles": os.path.join("particles", "textures")}


def group_dir(t):
    """The engine puts a mod folder into a resource group by its first folder (character/animal -> Characters,
    particles -> Particles, else General) and looks a texture up in its material's group first, so a copy wins
    only from a folder of the same group (19.11: Whipbot_NRM, Sailback_DIF still 4096 from 'textures')."""
    first = t["rel"].replace(chr(92), "/").split("/")[0].lower()
    return GROUP_DIRS.get(first, "textures")


def shrink_one(name, t, R):
    src = source_path(t)
    if not src or not os.path.exists(src):
        return None, "source missing"
    ext = os.path.splitext(name)[1].lower()
    os.makedirs(os.path.join(OUT, group_dir(t)), exist_ok=True)
    dst = os.path.join(OUT, group_dir(t), name)
    im = Image.open(src)
    im.load()
    w0, h0 = im.size
    if ext == ".dds":
        cc = dds_fourcc(src)
        if cc in ("DXT1",):
            pf = "DXT1"
        elif cc in ("DXT3", "DXT5"):
            pf = "DXT5"
        elif cc == "RGB":
            rgba = im.convert("RGBA")
            pf = "DXT5" if rgba.getchannel("A").getextrema()[0] < 250 else "DXT1"
        else:
            return None, f"format {cc} not handled"
        pick = level2_rx(R)
        w, h = fit(w0, h0, R["level2"]["max_side"] if pick and pick(t["rel"]) else R["max_side"])
        if (w, h) == (w0, h0) and cc in ("DXT1", "DXT3", "DXT5"):
            return None, "already small"
        img = im.convert("RGBA")
        if (w, h) != (w0, h0):
            img = img.resize((w, h), Image.LANCZOS)
        mips = write_dds(img, pf, dst)
        return {"from": f"{w0}x{h0} {cc}", "to": f"{w}x{h} {pf}", "mips": mips,
                "mb_from": t_mb(w0, h0, cc), "mb_to": t_mb(w, h, pf)}, None
    if ext in (".png", ".tga"):
        w, h = fit(w0, h0, R["png_side"])
        if (w, h) == (w0, h0):
            return None, "already small"
        img = im.resize((w, h), Image.LANCZOS)
        img.save(dst, "PNG" if ext == ".png" else "TGA")
        return {"from": f"{w0}x{h0} {ext}", "to": f"{w}x{h} {ext}", "mips": 0, "mb_from": t_mb(w0, h0, "RGBA"), "mb_to": t_mb(w, h, "RGBA")}, None
    return None, f"extension {ext} not handled"


def t_mb(w, h, fmt):
    return round(w * h * {"DXT1": 0.5, "DXT3": 1, "DXT5": 1}.get(fmt, 4) * 4 / 3 / 2 ** 20, 2)


R_GLOBAL = {}


def main():
    R = load_rules()
    R_GLOBAL.update(R)
    if "--select" in sys.argv:
        print("vram: в реестр добавлено", select(R))
        R = load_rules()
    if level2_rx(R):
        print("vram: второй уровень, в реестр добавлено", select2(R))
        R = load_rules()
    os.makedirs(os.path.join(OUT, "textures"), exist_ok=True)
    keep = set()
    rep, saved, skipped = [], 0.0, []
    for name, t in R["textures"].items():
        try:
            r, why = shrink_one(name, t, R)
        except Exception as e:   # битый файл источника: пропуск, текстура остаётся у источника
            r, why = None, f"error {type(e).__name__}: {e}"
        if r is None:
            skipped.append(f"{name}: {why}")
            continue
        keep.add(os.path.join(group_dir(t), name).lower())
        saved += r["mb_from"] - r["mb_to"]
        rep.append(f"  {r['mb_from']:6.1f} -> {r['mb_to']:5.1f} МБ  {r['from']} -> {r['to']}  {t['mod']}  {name}")
    for d in sorted(set(GROUP_DIRS.values()) | {"textures"}):   # снятые из реестра или из другой группы — убрать из сборки
        if os.path.isdir(os.path.join(OUT, d)):
            for f in os.listdir(os.path.join(OUT, d)):
                if os.path.join(d, f).lower() not in keep:
                    os.remove(os.path.join(OUT, d, f))
    e = kmod.ModFile(kmod.FILE_MOD17, kmod.Header(author="KMM", description="KMM VRAM: lighter copies of the heaviest textures"), 0, [])
    kmod.write(e, os.path.join(OUT, MOD + ".mod"))
    txt = [f"KMM_Vram: {len(keep)} текстур, экономия ~{saved:.0f} МБ видеопамяти; пропущено {len(skipped)}"] + rep + \
          ["пропущено:"] + ["  " + s for s in skipped]
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    open(os.path.join(ROOT, "logs", "vram_shrink.txt"), "w", encoding="utf-8").write("\n".join(txt) + "\n")
    print(txt[0])
    for s in skipped:
        print("  skip", s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
