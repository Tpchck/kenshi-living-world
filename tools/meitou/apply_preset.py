"""Apply a tracked Meitou graphics preset (rules/gfx_presets/vram_*.json) to meitou.user.json.

Preserves the player's continueSave and modSettings, backs up the existing meitou.user.json
under backup/graphics/, and refuses to write while a game process is running.

usage:
  python -I -X utf8 tools/meitou/apply_preset.py --list
  python -I -X utf8 tools/meitou/apply_preset.py 4gb | 8gb | 12gb
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRESETS_DIR = ROOT / "rules" / "gfx_presets"
USER_JSON = Path(os.environ.get("MEITOU_DATA_DIR") or Path(os.environ.get("LOCALAPPDATA", ".")) / "Meitou") / "meitou.user.json"
PRESETS = {
    "ultra": ("ultra_max.json", "High-end GPU (official Meitou Ultra/Max): native 1.0 TAA, Maximum textures, 6x 4096 shadow cascades, GI + GTAO + tessellation + volumetric haze + vanilla world + Kenshi controls"),
    "4gb": ("vram_4gb.json", "4 GB VRAM (GTX 1650 class): 1080p TAA 0.72 + FG ON, 3x 2048 shadows (3400), Obj 4024 / Char 2550, Terrain mat 8000, 48 MB impostors, PBR/AE/water/cloud shadows/metal bldgs/grass light ON, memoryWarning OFF"),
    "8gb": ("vram_8gb.json", "6-8 GB VRAM (RTX 3060 / 4060 class): TAA 0.85, Character/Object High, 4 shadow cascades, water reflections"),
    "12gb": ("vram_12gb.json", "12+ GB VRAM (RTX 3080 / 4070+ class): native TAA 1.0, High textures, Shadow map size 2, ground blend & contact shadows"),
}


def game_running() -> bool:
    try:
        out = subprocess.check_output(["tasklist"], text=True, errors="replace").lower()
        return "meitouclient.exe" in out or "kenshi_x64.exe" in out
    except OSError:
        return False


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "--list"):
        print("Available graphics presets (rules/gfx_presets/):")
        for key, (fname, desc) in PRESETS.items():
            ok = (PRESETS_DIR / fname).exists()
            print(f"  {key:5s} -> {fname} ({'ok' if ok else 'missing'}): {desc}")
        return 0

    key = argv[0].lower().removeprefix("vram_").removesuffix(".json")
    if key not in PRESETS:
        print(f"Unknown preset {argv[0]!r}. Choose one of: {', '.join(PRESETS)}")
        return 2

    src = PRESETS_DIR / PRESETS[key][0]
    if not src.exists():
        print(f"Preset file missing: {src}")
        return 1

    if game_running():
        print("A game is running (MeitouClient.exe or kenshi_x64.exe); close it before changing meitou.user.json.")
        return 1

    preset = json.loads(src.read_text(encoding="utf-8"))
    USER_JSON.parent.mkdir(parents=True, exist_ok=True)
    cur = {}
    if USER_JSON.exists():
        cur = json.loads(USER_JSON.read_text(encoding="utf-8-sig"))
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        bdir = ROOT / "backup" / "graphics" / f"{stamp}_preset"
        bdir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(USER_JSON, bdir / "meitou.user.json")
        print(f"Backup written -> {bdir / 'meitou.user.json'}")

    merged = dict(preset)
    for keep_key in ("continueSave", "modSettings", "audioDevice", "gpu", "bindings"):
        if keep_key in cur:
            merged[keep_key] = cur[keep_key]
    if isinstance(cur.get("multiplayer"), dict) and cur["multiplayer"].get("playerId"):
        mp = dict(merged.get("multiplayer") or {})
        mp["playerId"] = cur["multiplayer"]["playerId"]
        merged["multiplayer"] = mp

    tmp = USER_JSON.with_suffix(".kmm")
    tmp.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8", newline="\r\n")
    os.replace(tmp, USER_JSON)
    print(f"Applied preset {key} ({src.name}) -> {USER_JSON}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
