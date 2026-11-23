"""Аудит видеопамяти (вылет 18.11 13:52: nvlddmkm 153, DEVICE_HUNG; GTX 1650, 4 ГБ).

Источник — kenshi.log (OGRE) последней сессии:
  «Added resource location '<папка>' ... to resource group '<группа>'» — пути ресурсов в порядке mods.cfg; при одинаковом
      имени файла движок берёт ПОСЛЕДНИЙ путь (проверено на 90 из 94 дублей с разным размером, 18.11);
  «Texture: <имя>: Loading N faces(<формат>,WxH...)» — что загружено и в каком размере (после texture resolution gimping).
Вес в видеопамяти: W*H*байт на пиксель внутреннего формата * 4/3 (мипы); DXT1/BC4 0.5, DXT3/DXT5/BC5/BC7 1, прочее 4.
Тяжёлые: сторона >= 4096, или сторона >= 2048 без сжатия (PNG/TGA/RGBA).
python -I -X utf8 tools/vram/audit.py  -> logs/vram_audit.txt, logs/vram_audit.json (вход для tools/vram/shrink.py)"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import json
import os
import re

GAME = r"C:\Program Files (x86)\Steam\steamapps\common\Kenshi"
WORK = r"C:\Program Files (x86)\Steam\steamapps\workshop\content\233860"
ROOT = KMM_ROOT
LOC = re.compile(r"Added resource location '([^']+)' of type 'FileSystem' to resource group '(\w+)'")
TEX = re.compile(r"Texture: (.+?): Loading (\d+) faces\((PF_\w+),(\d+)x(\d+)x\d+\).*?Internal format is (PF_\w+),")
EXT = (".dds", ".png", ".tga", ".jpg", ".jpeg", ".bmp")
COMPRESSED = ("PF_DXT", "PF_BC")


def bpp(fmt):
    if fmt in ("PF_DXT1", "PF_BC1_UNORM", "PF_BC4_UNORM", "PF_BC4_SNORM"):
        return 0.5
    if fmt.startswith(COMPRESSED):
        return 1.0
    if fmt in ("PF_L8", "PF_A8", "PF_R8"):
        return 1.0
    if fmt in ("PF_BYTE_LA", "PF_R5G6B5", "PF_A4R4G4B4", "PF_L16"):
        return 2.0
    if "FLOAT16" in fmt:
        return 8.0
    if "FLOAT32" in fmt:
        return 16.0
    return 4.0


def mod_of(path):
    """Папка ресурса -> (мод, корень мода)."""
    p = path.replace("/", "\\")
    m = re.search(r"\\workshop\\content\\233860\\(\d+)", p)
    if m:
        root = p[:m.end()]
        mods = [f[:-4] for f in os.listdir(root) if f.endswith(".mod")] if os.path.isdir(root) else []
        return (mods[0] if mods else "ws:" + m.group(1)), root
    m = re.search(r"\\Kenshi\\mods\\([^\\]+)", p)
    if m:
        return m.group(1), p[:m.end()]
    return "data", os.path.join(GAME, "data")


def load_session():
    lines = open(os.path.join(GAME, "kenshi.log"), encoding="utf-8", errors="replace").read().splitlines()
    locs = []
    for l in lines:
        m = LOC.search(l)
        if m:
            p = m.group(1)
            if not os.path.isabs(p):
                p = os.path.join(GAME, p)
            locs.append(os.path.normpath(p))
    win, count = {}, collections.Counter()
    for p in locs:
        try:
            names = os.listdir(p)
        except OSError:
            continue
        for f in names:
            if f.lower().endswith(EXT):
                win[f.lower()] = os.path.join(p, f)   # последний путь побеждает
                count[f.lower()] += 1
    tex = {}
    for l in lines:
        m = TEX.search(l)
        if not m:
            continue
        name = os.path.basename(m.group(1).replace("\\", "/"))
        faces, w, h, ifmt = int(m.group(2)), int(m.group(4)), int(m.group(5)), m.group(6)
        tex[name.lower()] = {"name": name, "w": w, "h": h, "faces": faces, "ifmt": ifmt,
                             "mb": round(w * h * bpp(ifmt) * faces * 4 / 3 / 2 ** 20, 2)}
    for k, t in tex.items():
        p = win.get(k)
        t["path"] = p or ""
        t["mod"], t["mod_root"] = mod_of(p) if p else ("?", "")
        t["rel"] = os.path.relpath(p, t["mod_root"]) if p else ""
        t["copies"] = count.get(k, 0)
        side = max(t["w"], t["h"])
        t["heavy"] = side >= 4096 or (side >= 2048 and not t["ifmt"].startswith(COMPRESSED))
    return tex


def main():
    tex = load_session()
    total = sum(t["mb"] for t in tex.values())
    heavy = [t for t in tex.values() if t["heavy"]]
    per = collections.defaultdict(lambda: [0.0, 0, 0, 0, 0.0])
    for t in tex.values():
        r = per[t["mod"]]
        r[0] += t["mb"]; r[1] += 1
        r[2] += max(t["w"], t["h"]) >= 4096
        r[3] += max(t["w"], t["h"]) >= 2048 and not t["ifmt"].startswith(COMPRESSED)
        r[4] += t["mb"] if t["heavy"] else 0
    out = [f"kenshi.log: {len(tex)} текстур, ~{total:.0f} МБ видеопамяти (с мипами). Тяжёлых {len(heavy)}: "
           f"{sum(1 for t in heavy if max(t['w'], t['h']) >= 4096)} со стороной 4096, "
           f"{sum(1 for t in heavy if max(t['w'], t['h']) < 4096)} несжатых 2048; вместе {sum(t['mb'] for t in heavy):.0f} МБ.",
           "", "мод: МБ всего | текстур | 4096 | несжатых 2048 | МБ тяжёлых"]
    for k, r in sorted(per.items(), key=lambda kv: -kv[1][0]):
        if r[0] >= 5 or r[2] or r[3]:
            out.append(f"  {r[0]:7.0f} | {r[1]:4d} | {r[2]:3d} | {r[3]:3d} | {r[4]:6.0f}  {k}")
    out += ["", "тяжёлые (МБ, размер, формат, мод, путь в моде):"]
    for t in sorted(heavy, key=lambda t: -t["mb"]):
        out.append(f"  {t['mb']:6.1f}  {t['w']}x{t['h']} {t['ifmt']:<13} {t['mod']}  {t['rel']}")
    open(os.path.join(ROOT, "logs", "vram_audit.txt"), "w", encoding="utf-8").write("\n".join(out) + "\n")
    json.dump({"total_mb": round(total), "textures": sorted(tex.values(), key=lambda t: -t["mb"])},
              open(os.path.join(ROOT, "logs", "vram_audit.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("\n".join(out[:40]))


if __name__ == "__main__":
    main()
