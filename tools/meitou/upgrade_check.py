"""One-command health and Meitou-upgrade check for the active build.

Checks:
  1. Pinned Meitou version in KMM_Meitou.csproj and binary presence in state/meitou_bin/
  2. Workshop code-mod ports' gameVersion compatibility against the pinned Meitou version
  3. Build of KMM_Meitou.dll against the pinned Meitou assemblies
  4. build/meitou_mods.cfg generation (0 undecided, 0 missing ports)
  5. rules/engine_register.json check (0 errors for the pinned version)
  6. Offline ChangedRecordType scan across all active mods (must be 0)
  7. KMM_TexFix presence and meitou.user.json sanity (meitouMainMenu, rotateItems, frameGeneration)

usage:
  python -I -X utf8 tools/meitou/upgrade_check.py [--no-build]
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import kmod  # noqa: E402
import paths as _kp  # noqa: E402

KENSHI = Path(_kp.GAME)
WORKSHOP = Path(_kp.WORKSHOP)
USER_JSON = Path(os.environ.get("MEITOU_DATA_DIR") or Path(os.environ.get("LOCALAPPDATA", ".")) / "Meitou") / "meitou.user.json"


def parse_ver(s: str) -> tuple[int, ...]:
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", s)
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)


def run_step(label: str, cmd: list[str]) -> tuple[bool, str]:
    cp = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (cp.stdout + cp.stderr).strip()
    tail = " | ".join(out.splitlines()[-2:]) if out else ""
    ok = cp.returncode == 0
    print(f"[{'OK' if ok else 'FAIL'}] {label}: {tail[:180]}")
    return ok, out


def check_ports(pinned_ver: tuple[int, ...]) -> list[str]:
    rules = json.loads((ROOT / "rules" / "meitou.json").read_text(encoding="utf-8"))
    bad = []
    for name, wid in list(rules["ports"].items()) + list(rules["add"].items()):
        d = WORKSHOP / wid
        mj = d / "meitou.json"
        if not mj.exists():
            if any(d.rglob("*.dll")):
                bad.append(f"{name} ({wid}): meitou.json missing")
            continue
        raw = re.sub(r"(?m)^\s*//.*$", "", mj.read_text(encoding="utf-8-sig"))
        raw = re.sub(r",(\s*[}\]])", r"\1", raw)
        try:
            gv = json.loads(raw).get("gameVersion", "")
        except ValueError as e:
            bad.append(f"{name} ({wid}): invalid meitou.json ({e})")
            continue
        req = parse_ver(gv)
        if req > pinned_ver:
            bad.append(f"{name} ({wid}): requires {gv}, pinned is {'.'.join(map(str, pinned_ver))}")
    return bad


def check_changed_record_type() -> int:
    cfg = [l.strip() for l in (ROOT / "build" / "meitou_mods.cfg").read_text(encoding="utf-8").splitlines() if l.strip()]
    paths = {}
    for base in (KENSHI / "data", WORKSHOP, KENSHI / "mods"):
        if not base.exists():
            continue
        for p in base.rglob("*.mod"):
            if base.name == "mods":
                paths[p.name] = p
            else:
                paths.setdefault(p.name, p)
    base_core = ["gamedata.base", "Newwworld.mod", "Dialogue.mod", "rebirth.mod"]
    order = base_core + [m for m in cfg if m not in base_core]
    seen = {}
    changes = 0
    for m in order:
        p = paths.get(m)
        if not p:
            continue
        mf = kmod.read(p, strict=False)
        for it in mf.items:
            if it.change == kmod.CHANGE_NEW:
                prev = seen.get(it.sid)
                if prev and prev != it.type:
                    changes += 1
                seen[it.sid] = it.type
    return changes


def main(argv: list[str]) -> int:
    fails = 0
    csproj = (ROOT / "meitou" / "KMM_Meitou" / "KMM_Meitou.csproj").read_text(encoding="utf-8")
    m = re.search(r"meitou_bin\\(v[\d.]+)\\", csproj)
    pinned_str = m.group(1) if m else "unknown"
    pinned_ver = parse_ver(pinned_str)
    exe = ROOT / "state" / "meitou_bin" / pinned_str / f"Meitou-{pinned_str.lstrip('v')}-win-x64" / "MeitouClient.exe"
    if exe.exists():
        print(f"[OK] Pinned Meitou: {pinned_str} ({exe})")
    else:
        print(f"[FAIL] Pinned Meitou binary missing: {exe}")
        fails += 1

    port_bad = check_ports(pinned_ver)
    if port_bad:
        print(f"[FAIL] Workshop port version mismatch ({len(port_bad)}): {port_bad[:5]}")
        fails += 1
    else:
        print(f"[OK] Workshop ports compatible with {pinned_str}")

    if "--no-build" not in argv:
        ok, _ = run_step("build_mod.py", [sys.executable, "-I", "-X", "utf8", "tools/meitou/build_mod.py"])
        if not ok:
            fails += 1

    ok, _ = run_step("mods_cfg.py", [sys.executable, "-I", "-X", "utf8", "tools/meitou/mods_cfg.py", "--out", "build/meitou_mods.cfg"])
    if not ok:
        fails += 1

    ok, _ = run_step("register.py check", [sys.executable, "-I", "-X", "utf8", "tools/meitou/register.py", "check"])
    if not ok:
        fails += 1

    crt = check_changed_record_type()
    print(f"[{'OK' if crt == 0 else 'FAIL'}] ChangedRecordType offline scan: {crt}")
    if crt != 0:
        fails += 1

    tf_ok = (KENSHI / "mods" / "KMM_TexFix" / "KMM_TexFix.mod").exists()
    print(f"[{'OK' if tf_ok else 'FAIL'}] KMM_TexFix installed: {tf_ok}")
    if not tf_ok:
        fails += 1

    cfg_bad = []
    def nodup(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                raise ValueError(f"duplicate key '{k}'")
            d[k] = v
        return d
    cfg_files = sorted((ROOT / "meitou" / "KMM_Meitou" / "config").glob("*.json")) + [ROOT / "meitou" / "KMM_Meitou" / "ui-theme.json"]
    for cp_f in cfg_files:
        try:
            raw = re.sub(r"(?m)^\s*//.*$", "", cp_f.read_text(encoding="utf-8-sig"))
            raw = re.sub(r",(\s*[}\]])", r"\1", raw)
            json.loads(raw, object_pairs_hook=nodup)
        except Exception as e:
            cfg_bad.append(f"{cp_f.name}: {e}")
    print(f"[{'OK' if not cfg_bad else 'FAIL'}] KMM_Meitou JSON configs + ui-theme.json: {len(cfg_files)} checked, {len(cfg_bad)} errors")
    if cfg_bad:
        for line in cfg_bad[:5]:
            print("  ", line)
        fails += 1

    b_dll = ROOT / "build" / "KMM_Meitou" / "KMM_Meitou.dll"
    i_dll = KENSHI / "mods" / "KMM_Meitou" / "KMM_Meitou.dll"
    if b_dll.exists() and i_dll.exists():
        synced = b_dll.read_bytes() == i_dll.read_bytes()
        print(f"[{'OK' if synced else 'WARN'}] KMM_Meitou.dll installed matches build: {synced} ({b_dll.stat().st_size} B)")
    else:
        print(f"[WARN] KMM_Meitou.dll sync check skipped (build={b_dll.exists()}, installed={i_dll.exists()})")

    ss_cfg = ROOT / "meitou" / "KMM_Meitou" / "config" / "shot_sounds.json"
    if ss_cfg.exists():
        try:
            ssd = json.loads(ss_cfg.read_text(encoding="utf-8"))
            refs = sorted({p for arr in ssd.get("classes", {}).values() for p in arr})
            i_root = KENSHI / "mods" / "KMM_Meitou"
            missing = [p for p in refs if not (i_root / p).exists() or (i_root / p).stat().st_size < 44]
            print(f"[{'OK' if not missing else 'WARN'}] KMM_Meitou shot_sounds wavs installed: {len(refs) - len(missing)}/{len(refs)}")
            if missing:
                print(f"    missing: {', '.join(missing[:5])}")
        except Exception as e:
            print(f"[FAIL] shot_sounds.json check error: {e}")
            fails += 1

    if USER_JSON.exists():
        u = json.loads(USER_JSON.read_text(encoding="utf-8-sig"))
        print(f"[OK] meitou.user.json: menu={u.get('meitouMainMenu')} rotate={u.get('rotateItems')} fg={u.get('frameGeneration')} res={u.get('resolution')}")
    else:
        print("[WARN] meitou.user.json not found")

    print(f"\nupgrade_check: {'PASS' if fails == 0 else f'FAIL ({fails})'}")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
