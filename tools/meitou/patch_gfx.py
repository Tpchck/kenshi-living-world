"""Patch meitou.user.json cleanly from baseline + named profile."""
import json
import sys
from pathlib import Path

BASE = Path(r"C:\KenshiModMap\state\perf_lab\meitou.user.baseline.json")
LIVE = Path(r"C:\Users\Mephistopheles\AppData\Local\Meitou\meitou.user.json")

PROFILES = {
    "baseline": {"top": {}, "gfx": {}},
    "tune_gold_60plus": {
        "top": {
            "frameGeneration": False,
            "vSync": False,
            "fpsLimit": 75,
        },
        "gfx": {
            "Anti-aliasing: 0 off 1 FXAA 2 SMAA 3 TAA 4 FSR 5 DLSS": 3,
            "Render scale (upscaler)": 0.65,
            "Upscaler sharpness": 0.85,
            "Character texture quality": 2,
            "Terrain texture quality": 2,
            "Object & foliage texture quality": 2,
            "Anisotropic filtering (texture filtering)": 2,
            "Shadow cascades (Meitou)": 3,
            "Shadow map size (game quality 0-2)": 0,
            "Shadow filter 0-2 (Meitou; 0 low-end)": 0,
            "Shadow distance (game 1k-9k, 0 off)": 1200,
            "Meitou: Moving shadows": 0,
            "Ambient occlusion type": 0,
            "Meitou: Ambient occlusion": 0,
            "Meitou: Bloom": 0,
            "Meitou: Adaptive exposure": 0,
            "Meitou: Light shafts": 0,
            "Meitou: Skin": 0,
            "Meitou: Skin sheen and glow": 0,
            "Meitou: Hair highlights": 0,
            "Meitou: Cloth sheen": 0,
            "Meitou: Eye catchlights": 0,
            "Meitou: Metal on characters": 1,
            "Meitou: Polished armour": 0,
            "Meitou: Blood on weapons and gear": 1,
            "Meitou: Mesh welding": 1,
            "Meitou: People in closed buildings": 0,
            "Meitou: Advanced materials": 0,
            "Meitou: PBR highlights": 0,
            "Meitou: Soft grazing sun": 0,
            "Meitou: Simple terrain shading": 1,
            "Meitou: Ground normal maps": 1,
            "Object draw distance": 3300,
            "Landmark distance (Meitou)": 9500,
            "Object LOD distance x": 0.55,
            "Terrain material distance": 3300,
            "Character draw distance": 1400,
            "Haze strength (1 = game)": 2.1,
            "Full haze distance": 7800,
            "Meitou: Clouds": 0,
            "Meitou: Cloud shadows": 0,
            "Meitou: Lit dust": 0,
            "Meitou: Light through grass": 0,
            "Blood decals drawn": 128,
        },
    },
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in PROFILES:
        print(f"Usage: patch_gfx.py <{'|'.join(PROFILES)}>")
        return 1
    name = sys.argv[1]
    d = json.loads(BASE.read_text(encoding="utf8"))
    p = PROFILES[name]
    d.update(p["top"])
    d["graphics"].update(p["gfx"])
    LIVE.write_text(json.dumps(d, indent=2), encoding="utf8")
    print(f"Applied profile '{name}' -> {LIVE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
