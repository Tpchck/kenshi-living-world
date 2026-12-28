"""One-command patch radar for MeitouClient releases and active Steam Workshop mods.

Usage:
  python -I -X utf8 tools/meitou/check_updates.py
  python -I -X utf8 tools/meitou/check_updates.py --days 3
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import paths as kp  # noqa: E402

CSPROJ = ROOT / "meitou" / "KMM_Meitou" / "KMM_Meitou.csproj"
MODS_CFG = ROOT / "build" / "meitou_mods.cfg"
MANIFEST = ROOT / "rules" / "installed_manifest.json"
RELEASES_API = "https://api.github.com/repos/VlcekM/MeitouClient/releases?per_page=30"


def read_pinned_version() -> str:
    if not CSPROJ.exists():
        return "unknown"
    text = CSPROJ.read_text(encoding="utf-8")
    m = re.search(r"meitou_bin[\\/]+(v[\d.]+)[\\/]+", text)
    return m.group(1) if m else "unknown"


def ver_tuple(tag: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", tag or "")
    return tuple(int(x) for x in nums) if nums else (0,)


def check_meitou_release(pinned: str) -> bool:
    req = urllib.request.Request(
        RELEASES_API,
        headers={"User-Agent": "KenshiModMap-UpdateCheck", "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            items = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        print(f"[OFFLINE] MeitouClient GitHub check failed: {exc}")
        return False

    engine_releases = [
        r for r in (items if isinstance(items, list) else [items])
        if isinstance(r, dict) and not r.get("draft") and not r.get("prerelease")
        and re.fullmatch(r"v\d+\.\d+\.\d+", str(r.get("tag_name") or "").strip())
    ]
    if not engine_releases:
        print(f"[OFFLINE] MeitouClient: no engine vX.Y.Z release found in GitHub response")
        return False
    data = max(engine_releases, key=lambda r: ver_tuple(str(r.get("tag_name") or "")))

    latest = str(data.get("tag_name") or "").strip()
    published = str(data.get("published_at") or "").strip()
    url = str(data.get("html_url") or "").strip()
    if latest and ver_tuple(latest) > ver_tuple(pinned):
        print(f"[UPDATE] MeitouClient: {pinned} -> {latest} ({published})")
        if url:
            print(f"         Release: {url}")
        print("         Next: download win-x64 release to state/meitou_bin/<ver>/,")
        print("               update KMM_Meitou.csproj pin, run build_mod.py + upgrade_check.py")
        return True
    print(f"[OK] MeitouClient: UP TO DATE ({pinned}, latest={latest or '?'}, published={published or '?'})")
    return False


def check_workshop_mods(days: float | None) -> int:
    if not MODS_CFG.exists():
        print(f"[SKIP] Missing {MODS_CFG}")
        return 0
    if days is not None:
        cutoff = datetime.datetime.now().timestamp() - days * 86400.0
        ref_desc = f"last {days:g} day(s)"
    elif MANIFEST.exists():
        cutoff = MANIFEST.stat().st_mtime
        ts = datetime.datetime.fromtimestamp(cutoff).strftime("%Y-%m-%d %H:%M:%S")
        ref_desc = f"installed_manifest.json ({ts})"
    else:
        cutoff = datetime.datetime.now().timestamp() - 86400.0
        ref_desc = "last 1 day"

    active = {
        line.strip().lower()
        for line in MODS_CFG.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    ws_dir = Path(kp.WORKSHOP)
    if not ws_dir.is_dir():
        print(f"[SKIP] Workshop dir not found: {ws_dir}")
        return 0

    updated: list[tuple[float, str, str]] = []
    for d in ws_dir.iterdir():
        if not d.is_dir():
            continue
        for mod_file in d.glob("*.mod"):
            if mod_file.name.lower() not in active:
                continue
            mt = mod_file.stat().st_mtime
            if mt > cutoff:
                updated.append((mt, mod_file.name, d.name))

    updated.sort(reverse=True)
    if not updated:
        print(f"[OK] Workshop active mods ({len(active)}): no .mod updates since {ref_desc}")
        return 0
    print(f"[UPDATE] Workshop active mods updated since {ref_desc}: {len(updated)}")
    for mt, name, ws_id in updated[:20]:
        ts = datetime.datetime.fromtimestamp(mt).strftime("%Y-%m-%d %H:%M")
        print(f"         - {name} ({ws_id}, {ts})")
    if len(updated) > 20:
        print(f"         ... and {len(updated) - 20} more")
    print("         Next: review DDS/names, rebuild KMM_* if needed, run verify_all.py + upgrade_check.py")
    return len(updated)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=None, help="Check Workshop updates in the last N days instead of manifest mtime")
    args = ap.parse_args(argv)

    pinned = read_pinned_version()
    print(f"Pinned Meitou: {pinned}")
    check_meitou_release(pinned)
    check_workshop_mods(args.days)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
