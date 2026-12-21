"""One-click community setup & verification wizard for Kenshi: Living World on Meitou.

usage:
  python -I -X utf8 tools/setup_wizard.py              # full check + build + install
  python -I -X utf8 tools/setup_wizard.py --check-only # check prerequisites & missing Workshop mods only
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEAM = Path(os.environ.get("KMM_STEAMAPPS", r"C:\Program Files (x86)\Steam\steamapps"))
KENSHI = Path(os.environ.get("KMM_GAME", str(STEAM / "common" / "Kenshi")))
WORKSHOP = Path(os.environ.get("KMM_WORKSHOP", str(STEAM / "workshop" / "content" / "233860")))


def pinned_meitou() -> tuple[str, Path]:
    csproj = (ROOT / "meitou" / "KMM_Meitou" / "KMM_Meitou.csproj").read_text(encoding="utf-8")
    m = re.search(r"meitou_bin\\(v[\d.]+)\\", csproj)
    ver = m.group(1) if m else "v0.38.1"
    exe = ROOT / "state" / "meitou_bin" / ver / f"Meitou-{ver.lstrip('v')}-win-x64" / "MeitouClient.exe"
    return ver, exe


def required_workshop_ids() -> dict[str, str]:
    """Return {workshop_id: mod_name} from MODMAP.md + rules/meitou.json."""
    ids: dict[str, str] = {}
    modmap = ROOT / "docs" / "generated" / "MODMAP.md"
    if modmap.exists():
        for line in modmap.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^\|\s*\d+\s*\|\s*([^|]+?)\s*\|\s*(\d{7,12})\s*\|", line)
            if m:
                ids[m.group(2).strip()] = m.group(1).strip()
    mj = ROOT / "rules" / "meitou.json"
    if mj.exists():
        data = json.loads(mj.read_text(encoding="utf-8"))
        for grp in ("ports", "add"):
            for name, wid in (data.get(grp) or {}).items():
                if str(wid).isdigit():
                    ids[str(wid)] = name
    return ids


def run_step(title: str, cmd: list[str]) -> bool:
    print(f"\n==> {title}")
    cp = subprocess.run(cmd, cwd=ROOT)
    if cp.returncode != 0:
        print(f"[FAIL] {title} exited with code {cp.returncode}")
        return False
    print(f"[OK] {title}")
    return True


def main(argv: list[str]) -> int:
    check_only = "--check-only" in argv
    print("=== Kenshi: Living World — Community Setup Wizard ===")

    ok = True
    # 1. Python & .NET SDK
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    print(f"[OK] Python: {py_ver}")
    dotnet = shutil.which("dotnet")
    if dotnet:
        print(f"[OK] .NET SDK: {dotnet}")
    else:
        print("[FAIL] .NET SDK not found in PATH (required to compile KMM_Meitou)")
        ok = False

    # 2. Kenshi & Workshop folders
    if (KENSHI / "data" / "gamedata.base").exists():
        print(f"[OK] Kenshi folder: {KENSHI}")
    else:
        print(f"[FAIL] Kenshi not found at {KENSHI} (set KMM_GAME or kmm.local.json)")
        ok = False

    # 3. Local Nexus mod check
    extra_inv = KENSHI / "mods" / "Extra Inventory Sections Plugin" / "Extra Inventory Sections Plugin.mod"
    if extra_inv.exists():
        print("[OK] Nexus mod present: Extra Inventory Sections Plugin")
    else:
        print("[WARN] Missing Nexus mod #1838: Extra Inventory Sections Plugin -> https://www.nexusmods.com/kenshi/mods/1838")

    # 4. Workshop subscription audit
    req_ids = required_workshop_ids()
    missing = [(wid, nm) for wid, nm in sorted(req_ids.items()) if not (WORKSHOP / wid).exists()]
    if not missing:
        print(f"[OK] Steam Workshop mods: {len(req_ids)}/{len(req_ids)} present")
    else:
        print(f"[WARN] Steam Workshop mods: {len(req_ids) - len(missing)}/{len(req_ids)} present ({len(missing)} missing)")
        for wid, nm in missing[:15]:
            print(f"  missing: {nm} -> https://steamcommunity.com/sharedfiles/filedetails/?id={wid}")
        if len(missing) > 15:
            print(f"  ... and {len(missing) - 15} more (see docs/WORKSHOP_LIST.md)")

    # 5. Pinned MeitouClient binary
    ver, exe = pinned_meitou()
    if exe.exists():
        print(f"[OK] Pinned MeitouClient {ver}: {exe}")
    else:
        print(f"[FAIL] Pinned MeitouClient {ver} missing at {exe}")
        print(f"       Download Meitou-{ver.lstrip('v')}-win-x64.zip from https://github.com/VlcekM/MeitouClient/releases/tag/{ver}")
        ok = False

    if check_only:
        print(f"\nsetup_wizard (--check-only): {'READY' if ok and not missing else 'ACTION NEEDED'}")
        return 0 if ok else 1

    if not ok:
        print("\nFix the [FAIL] prerequisites above before running the full install.")
        return 1

    # 6. Build & install pipeline
    steps = [
        ("Build & install KMM_* data mods", [sys.executable, "-I", "-X", "utf8", "tools/build/kmm_build.py", "--write", "all", "--install"]),
        ("Compile KMM_Meitou C# mod", [sys.executable, "-I", "-X", "utf8", "tools/meitou/build_mod.py"]),
    ]
    for title, cmd in steps:
        if not run_step(title, cmd):
            return 1

    # Sync KMM_Meitou to Kenshi/mods
    src_m = ROOT / "build" / "KMM_Meitou"
    dst_m = KENSHI / "mods" / "KMM_Meitou"
    shutil.copytree(src_m, dst_m, dirs_exist_ok=True)
    print(f"[OK] Synced KMM_Meitou -> {dst_m}")

    if not (KENSHI / "mods" / "KMM_TexFix" / "KMM_TexFix.mod").exists():
        if not run_step("Repair oversized/uncompressed DDS textures (KMM_TexFix)", [sys.executable, "-I", "-X", "utf8", "tools/meitou/tex_fix.py", "--install"]):
            return 1
    else:
        print("[OK] KMM_TexFix already installed")

    if not run_step("Final health gate (upgrade_check.py)", [sys.executable, "-I", "-X", "utf8", "tools/meitou/upgrade_check.py", "--no-build"]):
        return 1

    no_preset = "--no-preset" in argv
    preset = "ultra"
    for i, a in enumerate(argv):
        if a == "--preset" and i + 1 < len(argv):
            preset = argv[i + 1]
        elif a.startswith("--preset="):
            preset = a.split("=", 1)[1]
    if not no_preset:
        if not run_step(f"Apply GPU graphics preset ({preset})", [sys.executable, "-I", "-X", "utf8", "tools/meitou/apply_preset.py", preset]):
            return 1
        src_ctrl = ROOT / "rules" / "gfx_presets" / "controls.cfg"
        dst_ctrl = KENSHI / "controls.cfg"
        if src_ctrl.exists():
            if dst_ctrl.exists():
                bdir = ROOT / "backup" / "controls"
                bdir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst_ctrl, bdir / "controls.cfg.bak")
            shutil.copy2(src_ctrl, dst_ctrl)
            print(f"[OK] Installed Kenshi control bindings -> {dst_ctrl}")

    print("\n=== ALL DONE! Launch the game using play_meitou.bat ===")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
