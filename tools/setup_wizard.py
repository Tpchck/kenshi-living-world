"""One-click community setup & verification wizard for Kenshi: Living World on Meitou.

Automatically handles fresh Windows PCs:
  1. Finds Steam / Kenshi / Workshop on any drive (via registry + libraryfolders.vdf) and writes kmm.local.json if needed.
  2. Installs missing Python packages (Pillow, numpy) from requirements.txt.
  3. Downloads and unpacks the pinned MeitouClient release into state/meitou_bin/<ver>/ (flattening nested folders).
  4. Audits all 751 Steam Workshop mods; if any are missing, writes state/download_workshop.txt and offers one-step
     download via Valve's official steamcmd.exe.
  5. Checks Nexus mod #1838 (Extra Inventory Sections Plugin).
  6. On a fresh clone, runs the initial data pipeline (lo.py -> catalog.py -> items_audit.py) before kmm_build.py.
  7. Compiles KMM_Meitou with .NET 11 SDK if present, or downloads the prebuilt KMM_Meitou.dll from the latest
     GitHub release and assembles build/KMM_Meitou/ with zero .NET SDK required.
  8. Installs KMM_TexFix, generates meitou_mods.cfg + mod settings, runs upgrade_check.py, and applies the official
     Meitou Ultra/Max graphics preset + migrated Kenshi controls.cfg (unless --no-preset or --preset <name>).

usage:
  python -I -X utf8 tools/setup_wizard.py              # full automated setup
  python -I -X utf8 tools/setup_wizard.py --check-only # check prerequisites & missing mods only
  python -I -X utf8 tools/setup_wizard.py --preset 4gb # use 4 GB VRAM preset instead of ultra
  python -I -X utf8 tools/setup_wizard.py --no-preset  # skip changing meitou.user.json and controls.cfg
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

try:
    import winreg
except ImportError:
    winreg = None

ROOT = Path(__file__).resolve().parents[1]
REPO_SLUG = "Tpchck/kenshi-living-world"
STEAMCMD_URL = "https://steamcdn-a.akamaihd.net/client/installer/steamcmd.zip"
NEXUS_URL = "https://www.nexusmods.com/kenshi/mods/1838"

# Keep in sync with tools/meitou/build_mod.py DATA tuple
MEITOU_MOD_DATA = (
    "data/runtime/conductor.json",
    "data/runtime/campaigns.json",
    "data/runtime/gang_fates.json",
    "data/runtime/relicrace.json",
    "data/runtime/veterans.json",
    "data/runtime/turf.json",
    "data/runtime/base_raids.json",
    "rules/town_production.json",
    "rules/budget.json",
)


def parse_vdf_paths(vdf_path: Path) -> list[Path]:
    paths: list[Path] = []
    if not vdf_path.exists():
        return paths
    text = vdf_path.read_text(encoding="utf-8", errors="replace")
    for m in re.finditer(r'"path"\s+"([^"]+)"', text):
        p = Path(m.group(1).replace("\\\\", "\\"))
        if p not in paths:
            paths.append(p)
    return paths


def find_steam_roots() -> list[Path]:
    roots: list[Path] = []
    if winreg is not None:
        for hive, subkey, val in (
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
        ):
            try:
                with winreg.OpenKey(hive, subkey) as k:
                    v, _ = winreg.QueryValueEx(k, val)
                    p = Path(str(v))
                    if p.exists() and p not in roots:
                        roots.append(p)
            except OSError:
                continue
    default_steam = Path(r"C:\Program Files (x86)\Steam")
    if default_steam.exists() and default_steam not in roots:
        roots.append(default_steam)

    libs: list[Path] = []
    for r in roots:
        if r not in libs:
            libs.append(r)
        for lp in parse_vdf_paths(r / "steamapps" / "libraryfolders.vdf"):
            if lp.exists() and lp not in libs:
                libs.append(lp)
    return libs


def detect_kenshi_paths() -> tuple[Path, Path, Path, bool]:
    """Return (steamapps_dir, kenshi_dir, workshop_dir, found_on_disk)."""
    local_cfg_path = ROOT / "kmm.local.json"
    local_cfg: dict = {}
    if local_cfg_path.exists():
        try:
            loaded = json.loads(local_cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                local_cfg = loaded
        except (OSError, ValueError):
            pass

    default_sa = Path(r"C:\Program Files (x86)\Steam\steamapps")
    env_sa = os.environ.get("KMM_STEAMAPPS")
    env_game = os.environ.get("KMM_GAME") or local_cfg.get("game")
    env_ws = os.environ.get("KMM_WORKSHOP") or local_cfg.get("workshop")

    if env_game:
        game = Path(env_game)
        sa = Path(env_sa) if env_sa else game.parent.parent
        ws = Path(env_ws) if env_ws else sa / "workshop" / "content" / "233860"
        if (game / "data" / "gamedata.base").exists():
            return sa, game, ws, True

    if env_sa:
        sa = Path(env_sa)
        game = sa / "common" / "Kenshi"
        ws = Path(env_ws) if env_ws else sa / "workshop" / "content" / "233860"
        if (game / "data" / "gamedata.base").exists():
            return sa, game, ws, True

    # Auto-scan all Steam libraries across every drive
    for lib in find_steam_roots():
        sa = lib / "steamapps"
        game = sa / "common" / "Kenshi"
        ws = sa / "workshop" / "content" / "233860"
        if (game / "data" / "gamedata.base").exists():
            return sa, game, ws, True

    game = Path(env_game) if env_game else default_sa / "common" / "Kenshi"
    ws = Path(env_ws) if env_ws else default_sa / "workshop" / "content" / "233860"
    return default_sa, game, ws, False


def ensure_local_json(kenshi: Path, workshop: Path, saves_default: Path | None = None) -> None:
    default_game = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Kenshi")
    default_ws = Path(r"C:\Program Files (x86)\Steam\steamapps\workshop\content\233860")
    if kenshi.resolve() == default_game.resolve() and workshop.resolve() == default_ws.resolve():
        return
    local_path = ROOT / "kmm.local.json"
    cfg: dict = {}
    if local_path.exists():
        try:
            loaded = json.loads(local_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cfg = loaded
        except (OSError, ValueError):
            pass
    changed = False
    if cfg.get("game") != str(kenshi):
        cfg["game"] = str(kenshi)
        changed = True
    if cfg.get("workshop") != str(workshop):
        cfg["workshop"] = str(workshop)
        changed = True
    if saves_default and not cfg.get("saves"):
        cfg["saves"] = str(saves_default)
        changed = True
    if changed:
        local_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"[OK] Updated kmm.local.json with detected Steam paths ({kenshi})")


def pinned_meitou() -> tuple[str, Path]:
    csproj = (ROOT / "meitou" / "KMM_Meitou" / "KMM_Meitou.csproj").read_text(encoding="utf-8")
    m = re.search(r"meitou_bin\\(v[\d.]+)\\", csproj)
    ver = m.group(1) if m else "v0.55.1"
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


def download_file(url: str, dest: Path, label: str) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"==> Downloading {label}\n    {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "KenshiLivingWorld-Setup/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=180) as resp, open(tmp, "wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            last_pct = -10
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if total > 0:
                    pct = int(done * 100 / total)
                    if pct >= last_pct + 20 or pct == 100:
                        last_pct = pct
                        print(f"    {pct}% ({done // (1024 * 1024)} / {total // (1024 * 1024)} MB)")
        os.replace(tmp, dest)
        print(f"[OK] Downloaded {label} ({dest.stat().st_size} B)")
        return True
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        print(f"[FAIL] Failed to download {label}: {e}")
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        return False


def ensure_meitou_binary(ver: str, exe: Path) -> bool:
    if exe.exists():
        print(f"[OK] Pinned MeitouClient {ver}: {exe}")
        return True
    ver_num = ver.lstrip("v")
    url = f"https://github.com/VlcekM/MeitouClient/releases/download/{ver}/Meitou-{ver_num}-win-x64.zip"
    ver_dir = ROOT / "state" / "meitou_bin" / ver
    zip_path = ver_dir / f"Meitou-{ver_num}-win-x64.zip"
    if not download_file(url, zip_path, f"MeitouClient {ver}"):
        return False

    tmp_extract = ver_dir / "_extract"
    if tmp_extract.exists():
        shutil.rmtree(tmp_extract)
    tmp_extract.mkdir(parents=True, exist_ok=True)
    print(f"==> Extracting {zip_path.name}")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(tmp_extract)

    found_exe = next(tmp_extract.rglob("MeitouClient.exe"), None)
    if not found_exe:
        print(f"[FAIL] MeitouClient.exe not found inside {zip_path.name}")
        return False

    target_dir = exe.parent
    if target_dir.exists():
        shutil.rmtree(target_dir)
    shutil.move(str(found_exe.parent), str(target_dir))
    shutil.rmtree(tmp_extract, ignore_errors=True)
    try:
        zip_path.unlink()
    except OSError:
        pass

    if exe.exists():
        print(f"[OK] Installed MeitouClient {ver} -> {exe}")
        return True
    print(f"[FAIL] MeitouClient {ver} missing after extraction at {exe}")
    return False


def has_dotnet11_sdk() -> tuple[bool, str | None]:
    pinned = ROOT / "state" / "dotnet11" / "dotnet.exe"
    if pinned.exists():
        return True, str(pinned)
    dotnet = shutil.which("dotnet")
    if not dotnet:
        return False, None
    try:
        cp = subprocess.run([dotnet, "--list-sdks"], capture_output=True, text=True, timeout=15)
        if cp.returncode == 0 and any(line.strip().startswith("11.") for line in cp.stdout.splitlines()):
            return True, dotnet
    except (OSError, subprocess.SubprocessError):
        pass
    return False, dotnet


def ensure_python_packages(check_only: bool) -> bool:
    missing = []
    for mod_name, pkg_name in (("PIL", "Pillow"), ("numpy", "numpy")):
        if importlib.util.find_spec(mod_name) is None:
            missing.append(pkg_name)
    if not missing:
        print("[OK] Python packages: Pillow, numpy")
        return True
    if check_only:
        print(f"[WARN] Missing Python packages: {', '.join(missing)} (will auto-install on full run)")
        return True
    print(f"==> Installing missing Python packages: {', '.join(missing)}")
    cp = subprocess.run([sys.executable, "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")], cwd=ROOT)
    if cp.returncode != 0:
        print("[FAIL] pip install -r requirements.txt failed")
        return False
    print("[OK] Installed Python packages from requirements.txt")
    return True


def write_workshop_script(missing: list[tuple[str, str]]) -> Path:
    script_path = ROOT / "state" / "download_workshop.txt"
    script_path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["// Auto-generated SteamCMD script for missing Kenshi Workshop mods"]
    for wid, _ in missing:
        lines.append(f"workshop_download_item 233860 {wid}")
    lines.append("quit")
    script_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return script_path


def offer_steamcmd_download(steamapps: Path, workshop: Path, missing: list[tuple[str, str]]) -> list[tuple[str, str]]:
    script_path = write_workshop_script(missing)
    print(f"[INFO] Wrote SteamCMD download list for {len(missing)} missing mods -> {script_path}")
    print("       You can either let SteamCMD download them now (requires your Steam login)")
    print("       OR subscribe via docs/WORKSHOP_LIST.md in Steam and press Enter to skip.")
    if not sys.stdin or not sys.stdin.isatty():
        return missing
    try:
        user = input("Steam username for SteamCMD download (leave blank to skip): ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return missing
    if not user:
        return missing

    sc_dir = ROOT / "state" / "steamcmd"
    sc_exe = sc_dir / "steamcmd.exe"
    if not sc_exe.exists():
        zip_path = sc_dir / "steamcmd.zip"
        if not download_file(STEAMCMD_URL, zip_path, "Valve SteamCMD"):
            return missing
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(sc_dir)
        try:
            zip_path.unlink()
        except OSError:
            pass

    steam_root = steamapps.parent
    cmd = [
        str(sc_exe),
        "+force_install_dir", str(steam_root),
        "+login", user,
        "+runscript", str(script_path),
        "+quit",
    ]
    print(f"==> Running SteamCMD for {len(missing)} Workshop items (enter Steam password/Guard code if prompted)...")
    subprocess.run(cmd, cwd=sc_dir)
    req_ids = required_workshop_ids()
    return [(wid, nm) for wid, nm in sorted(req_ids.items()) if not (workshop / wid).exists()]


def assemble_prebuilt_kmm_meitou() -> bool:
    """Download prebuilt KMM_Meitou.dll from latest GitHub release and lay out build/KMM_Meitou/ without .NET SDK."""
    proj = ROOT / "meitou" / "KMM_Meitou"
    out = ROOT / "build" / "KMM_Meitou"
    out.mkdir(parents=True, exist_ok=True)
    dll_url = f"https://github.com/{REPO_SLUG}/releases/latest/download/KMM_Meitou.dll"
    if not download_file(dll_url, out / "KMM_Meitou.dll", "prebuilt KMM_Meitou.dll"):
        return False

    shutil.copy2(proj / "meitou.json", out / "meitou.json")
    ui_theme = proj / "ui-theme.json"
    if ui_theme.exists():
        shutil.copy2(ui_theme, out / "ui-theme.json")
    tips = proj / "tips.txt"
    if tips.exists():
        shutil.copy2(tips, out / "tips.txt")

    if (out / "config").exists():
        shutil.rmtree(out / "config")
    shutil.copytree(proj / "config", out / "config")

    sound_gen = ROOT / "tools" / "meitou" / "gen_shot_sounds.py"
    if sound_gen.exists():
        sr = subprocess.run([sys.executable, "-I", "-X", "utf8", str(sound_gen), "--out", str(out / "sounds")],
                            capture_output=True, text=True)
        if sr.returncode != 0:
            print(f"[WARN] gen_shot_sounds failed ({sr.returncode}): {(sr.stdout + sr.stderr).strip()[:300]}")

    if (out / "data").exists():
        shutil.rmtree(out / "data")
    (out / "data").mkdir(parents=True, exist_ok=True)
    missing_data = []
    for rel in MEITOU_MOD_DATA:
        src = ROOT / rel
        if src.exists():
            shutil.copy2(src, out / "data" / src.name)
        else:
            missing_data.append(rel)
    if missing_data:
        print(f"[FAIL] Missing generated runtime data for KMM_Meitou: {missing_data}")
        return False

    sys.path.insert(0, str(ROOT / "tools"))
    import kmod  # noqa: E402
    mod = kmod.ModFile(header=kmod.Header(description="Living World runtime for the Meitou engine (code mod)."))
    kmod.write(mod, out / "KMM_Meitou.mod")
    print(f"[OK] Assembled prebuilt KMM_Meitou -> {out} (no .NET SDK needed)")
    return True


def run_step(title: str, cmd: list[str], env: dict[str, str]) -> bool:
    print(f"\n==> {title}")
    cp = subprocess.run(cmd, cwd=ROOT, env=env)
    if cp.returncode != 0:
        print(f"[FAIL] {title} exited with code {cp.returncode}")
        return False
    print(f"[OK] {title}")
    return True


def ensure_extra_inventory_mod(kenshi: Path, check_only: bool) -> bool:
    """Install Extra Inventory Sections Plugin automatically if placed next to install.bat or in state/."""
    dst_dir = kenshi / "mods" / "Extra Inventory Sections Plugin"
    dst_mod = dst_dir / "Extra Inventory Sections Plugin.mod"
    if dst_mod.exists():
        print("[OK] Nexus mod present: Extra Inventory Sections Plugin")
        return True

    candidates_zip: list[Path] = []
    for base in (ROOT, ROOT / "state"):
        if base.exists():
            for p in sorted(base.glob("*.zip")):
                n = p.name.lower()
                if "extra" in n and "inventory" in n and "sections" in n:
                    candidates_zip.append(p)
    folder_candidates = [ROOT / "Extra Inventory Sections Plugin", ROOT / "state" / "Extra Inventory Sections Plugin"]
    found_zip = candidates_zip[0] if candidates_zip else None
    found_dir = next((d for d in folder_candidates if (d / "Extra Inventory Sections Plugin.mod").exists()), None)

    if check_only:
        if found_zip or found_dir:
            src = found_zip or found_dir
            print(f"[OK] Extra Inventory Sections Plugin bundle found locally: {src} (will auto-install on full run)")
            return True
        print("[INFO] Extra Inventory Sections Plugin not in Kenshi/mods (full run will auto-create an empty stub for Meitou port 3844431017; no Nexus download needed)")
        return True

    if found_dir:
        dst_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(found_dir, dst_dir, dirs_exist_ok=True)
        if dst_mod.exists():
            print(f"[OK] Auto-installed Extra Inventory Sections Plugin from {found_dir} -> {dst_dir}")
            return True

    if found_zip:
        print(f"==> Extracting {found_zip.name} -> {kenshi / 'mods'}")
        tmp_ex = ROOT / "state" / "_extra_inv_extract"
        if tmp_ex.exists():
            shutil.rmtree(tmp_ex)
        tmp_ex.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(found_zip, "r") as zf:
            zf.extractall(tmp_ex)
        mod_file = next(tmp_ex.rglob("Extra Inventory Sections Plugin.mod"), None)
        if mod_file:
            dst_dir.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(mod_file.parent, dst_dir, dirs_exist_ok=True)
        shutil.rmtree(tmp_ex, ignore_errors=True)
        if dst_mod.exists():
            print(f"[OK] Auto-installed Extra Inventory Sections Plugin from {found_zip} -> {dst_dir}")
            return True
        print(f"[FAIL] Could not find Extra Inventory Sections Plugin.mod inside {found_zip}")
        return False

    dst_dir.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT / "tools"))
    import kmod  # noqa: E402
    stub = kmod.ModFile(header=kmod.Header(description="Empty compatibility stub for Meitou port 3844431017 (ExtraInventorySections)."))
    kmod.write(stub, dst_mod)
    print("[OK] Created Extra Inventory Sections Plugin.mod stub (Meitou port 3844431017 provides all 5 extra slots natively — no Nexus download needed)")
    return True


def main(argv: list[str]) -> int:
    check_only = "--check-only" in argv
    print("=== Kenshi: Living World — One-Click Setup Wizard ===")

    ok = True
    # 1. Python version & packages
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    print(f"[OK] Python: {py_ver}")
    if not ensure_python_packages(check_only):
        ok = False

    # 2. .NET 11 SDK (optional: falls back to prebuilt KMM_Meitou.dll release asset)
    has_net11, dotnet_path = has_dotnet11_sdk()
    if has_net11:
        print(f"[OK] .NET 11 SDK: {dotnet_path}")
    else:
        print("[INFO] .NET 11 SDK not found — will use prebuilt KMM_Meitou.dll from GitHub release")

    # 3. Auto-detect Steam / Kenshi / Workshop on any drive
    steamapps, kenshi, workshop, found_kenshi = detect_kenshi_paths()
    if found_kenshi:
        print(f"[OK] Kenshi folder: {kenshi}")
        if not check_only:
            ensure_local_json(kenshi, workshop)
    else:
        print(f"[FAIL] Kenshi not found (checked Steam libraries and {kenshi}). Install Kenshi via Steam or set KMM_GAME.")
        ok = False

    child_env = os.environ.copy()
    child_env["KMM_STEAMAPPS"] = str(steamapps)
    child_env["KMM_GAME"] = str(kenshi)
    child_env["KMM_WORKSHOP"] = str(workshop)

    # 4. Local Nexus mod check (+ auto-install from Extra_Inventory_Sections_Plugin.zip or folder)
    ensure_extra_inventory_mod(kenshi, check_only)

    # 5. Workshop subscription audit (+ optional SteamCMD download)
    req_ids = required_workshop_ids()
    missing = [(wid, nm) for wid, nm in sorted(req_ids.items()) if not (workshop / wid).exists()]
    if not missing:
        print(f"[OK] Steam Workshop mods: {len(req_ids)}/{len(req_ids)} present")
    else:
        print(f"[WARN] Steam Workshop mods: {len(req_ids) - len(missing)}/{len(req_ids)} present ({len(missing)} missing)")
        for wid, nm in missing[:10]:
            print(f"  missing: {nm} -> https://steamcommunity.com/sharedfiles/filedetails/?id={wid}")
        if len(missing) > 10:
            print(f"  ... and {len(missing) - 10} more (see docs/WORKSHOP_LIST.md)")
        if not check_only and found_kenshi:
            missing = offer_steamcmd_download(steamapps, workshop, missing)
            if not missing:
                print(f"[OK] Steam Workshop mods: {len(req_ids)}/{len(req_ids)} present")
            else:
                print(f"[WARN] Still missing {len(missing)} Workshop mods (see state/download_workshop.txt or docs/WORKSHOP_LIST.md)")

    # 6. Pinned MeitouClient binary
    ver, exe = pinned_meitou()
    if check_only:
        if exe.exists():
            print(f"[OK] Pinned MeitouClient {ver}: {exe}")
        else:
            print(f"[WARN] Pinned MeitouClient {ver} missing (will auto-download on full run)")
        print(f"\nsetup_wizard (--check-only): {'READY' if ok and not missing else 'ACTION NEEDED'}")
        return 0 if ok else 1

    if not ok:
        print("\nFix the [FAIL] prerequisites above before running the full install.")
        return 1

    if not ensure_meitou_binary(ver, exe):
        return 1

    # 7. Fresh-clone first-run pipeline before kmm_build.py
    py = [sys.executable, "-I", "-X", "utf8"]
    if not (ROOT / "tools" / "build" / "out" / "final_lo.json").exists():
        if not run_step("Generate initial load order (lo.py)", py + ["tools/build/lo.py"], child_env):
            return 1
    if not (ROOT / "data" / "catalog.json").exists():
        if not run_step("Build item/gear catalog (catalog.py)", py + ["tools/catalog.py"], child_env):
            return 1
    if not (ROOT / "data" / "items_audit.json").exists():
        if not run_step("Audit non-gear items (items_audit.py)", py + ["tools/items_audit.py"], child_env):
            return 1

    # 8. Build & install KMM_* data mods (--no-verify avoids chicken-and-egg register check before mods.cfg exists)
    if not run_step("Build & install KMM_* data mods", py + ["tools/build/kmm_build.py", "--write", "all", "--install", "--no-verify"], child_env):
        return 1

    # 9. KMM_Meitou code mod (local .NET 11 build OR prebuilt DLL fallback)
    if has_net11:
        if run_step("Compile KMM_Meitou C# mod", py + ["tools/meitou/build_mod.py"], child_env):
            ui_theme = ROOT / "meitou" / "KMM_Meitou" / "ui-theme.json"
            if ui_theme.exists():
                shutil.copy2(ui_theme, ROOT / "build" / "KMM_Meitou" / "ui-theme.json")
        else:
            print("[WARN] Local .NET build failed — falling back to prebuilt KMM_Meitou.dll from GitHub release")
            if not assemble_prebuilt_kmm_meitou():
                return 1
    else:
        print("\n==> Download & assemble prebuilt KMM_Meitou")
        if not assemble_prebuilt_kmm_meitou():
            return 1

    src_m = ROOT / "build" / "KMM_Meitou"
    dst_m = kenshi / "mods" / "KMM_Meitou"
    if (dst_m / "config").exists():
        shutil.rmtree(dst_m / "config")
    shutil.copytree(src_m, dst_m, dirs_exist_ok=True)
    print(f"[OK] Synced KMM_Meitou -> {dst_m}")

    # 10. Generate initial build/meitou_mods.cfg (required input for tex_fix.py)
    if not run_step("Generate initial build/meitou_mods.cfg", py + ["tools/meitou/mods_cfg.py", "--out", "build/meitou_mods.cfg"], child_env):
        return 1

    # 11. Repair oversized/uncompressed DDS textures
    if not (kenshi / "mods" / "KMM_TexFix" / "KMM_TexFix.mod").exists():
        if not run_step("Repair oversized/uncompressed DDS textures (KMM_TexFix)", py + ["tools/meitou/tex_fix.py", "--install"], child_env):
            return 1
    else:
        print("[OK] KMM_TexFix already installed")

    # 12. Apply graphics preset + Kenshi controls (creates meitou.user.json before --settings)
    no_preset = "--no-preset" in argv
    preset = "ultra"
    for i, a in enumerate(argv):
        if a == "--preset" and i + 1 < len(argv):
            preset = argv[i + 1]
        elif a.startswith("--preset="):
            preset = a.split("=", 1)[1]
    if not no_preset:
        if not run_step(f"Apply GPU graphics preset ({preset})", py + ["tools/meitou/apply_preset.py", preset], child_env):
            return 1
        src_ctrl = ROOT / "rules" / "gfx_presets" / "controls.cfg"
        dst_ctrl = kenshi / "controls.cfg"
        if src_ctrl.exists():
            if dst_ctrl.exists():
                bdir = ROOT / "backup" / "controls"
                bdir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst_ctrl, bdir / "controls.cfg.bak")
            shutil.copy2(src_ctrl, dst_ctrl)
            print(f"[OK] Installed Kenshi control bindings -> {dst_ctrl}")

    # 13. Finalize build/meitou_mods.cfg (including KMM_TexFix) & write mod settings into meitou.user.json
    if not run_step("Finalize build/meitou_mods.cfg and mod settings", py + ["tools/meitou/mods_cfg.py", "--out", "build/meitou_mods.cfg", "--settings"], child_env):
        return 1

    # 14. Final health gate
    if not run_step("Final health gate (upgrade_check.py)", py + ["tools/meitou/upgrade_check.py", "--no-build"], child_env):
        return 1

    print("\n=== ALL DONE! Launch the game using play_meitou.bat ===")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
