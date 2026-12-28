"""Build the KMM_Meitou code mod (docs/decisions/0019) into build/KMM_Meitou/.

Compiles meitou/KMM_Meitou with the pinned .NET 11 SDK (state/dotnet11) against the pinned Meitou release, then lays out
the mod folder Meitou reads: KMM_Meitou.mod (data, no records), meitou.json, KMM_Meitou.dll, config/*.json, data/*.json.
usage: python -I -X utf8 tools/meitou/build_mod.py
"""
import json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import kmod  # noqa: E402

PROJ = ROOT / "meitou" / "KMM_Meitou"
OUT = ROOT / "build" / "KMM_Meitou"
# data the streams wrote that the features read: one copy, inside the mod
DATA = (ROOT / "data/runtime/conductor.json", ROOT / "data/runtime/campaigns.json",
        ROOT / "data/runtime/gang_fates.json", ROOT / "data/runtime/relicrace.json",
        ROOT / "data/runtime/veterans.json", ROOT / "data/runtime/turf.json", ROOT / "data/runtime/base_raids.json",
        ROOT / "rules/town_production.json", ROOT / "rules/budget.json")
DOTNET = next((p for p in (ROOT / "state" / "dotnet11" / "dotnet.exe", Path("C:/KenshiModMap/state/dotnet11/dotnet.exe")) if p.exists()), None)


def main() -> int:
    dotnet = str(DOTNET) if DOTNET else "dotnet"
    r = subprocess.run([dotnet, "build", str(PROJ / "KMM_Meitou.csproj"), "-c", "Release", "-nologo", "-v", "q"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-4000:], r.stderr[-2000:])
        return 1
    dll = PROJ / "bin" / "Release" / "net11.0" / "KMM_Meitou.dll"
    manifest = json.loads((PROJ / "meitou.json").read_text(encoding="utf8"))
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy2(dll, OUT / "KMM_Meitou.dll")
    shutil.copy2(PROJ / "meitou.json", OUT / "meitou.json")
    ui_theme = PROJ / "ui-theme.json"
    if ui_theme.exists():
        shutil.copy2(ui_theme, OUT / "ui-theme.json")
    tips = PROJ / "tips.txt"
    if tips.exists():
        shutil.copy2(tips, OUT / "tips.txt")
    if (OUT / "config").exists():
        shutil.rmtree(OUT / "config")
    shutil.copytree(PROJ / "config", OUT / "config")
    sr = subprocess.run([sys.executable, "-I", "-X", "utf8", str(ROOT / "tools" / "meitou" / "gen_shot_sounds.py"),
                         "--out", str(OUT / "sounds")], capture_output=True, text=True)
    if sr.returncode != 0:
        print("gen_shot_sounds failed:", sr.stdout, sr.stderr)
        return 1
    if (OUT / "data").exists():
        shutil.rmtree(OUT / "data")
    (OUT / "data").mkdir()
    missing = [str(f) for f in DATA if not f.exists()]
    if missing:
        print("data missing:", missing)
        return 1
    for f in DATA:
        shutil.copy2(f, OUT / "data" / f.name)
    mod = kmod.ModFile(header=kmod.Header(description="Living World runtime for the Meitou engine (code mod)."))
    kmod.write(mod, OUT / "KMM_Meitou.mod")
    print(f"KMM_Meitou {manifest.get('version')} -> {OUT} (dll {dll.stat().st_size} B, replacesScripts {manifest.get('replacesScripts')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
