"""Reusable multi-region probe for spawns, population, visibility and screenshots via Meitou's TCP control port.

usage:
  python -I -X utf8 tools/meitou/region_probe.py <port> <out_dir>
  PROBE_SHOTS=1 PROBE_REGIONS="hub stobes shark" python -I -X utf8 tools/meitou/region_probe.py <port> <out_dir>
"""
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ctl_tcp import TcpCtlClient

PORT = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 0
OUT_DIR = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(os.environ.get("KMM_LOG_DIR", "."))
SHOTS = os.environ.get("PROBE_SHOTS", "0") == "1"
SETTLE_S = float(os.environ.get("PROBE_SETTLE", "10"))
ONLY = os.environ.get("PROBE_REGIONS", "").split()

REGIONS = [
    ("hub", "The Hub", '"The Hub"'),
    ("stobes", "Stobe's Gamble", "64742 74758"),
    ("shark", "Shark (Swamp)", '"Shark"'),
    ("heng", "Heng (Great Desert)", '"Heng"'),
    ("mongrel", "Mongrel (Fog Islands)", '"Mongrel"'),
    ("ashlands", "Ashlands", "56000 79000"),
    ("venge", "Venge", "28500 32500"),
]

_CTL: TcpCtlClient | None = None


def c(cmd: str, wait: float = 60, show: bool = False):
    assert _CTL is not None
    return _CTL.send(cmd, wait=wait, show=show)


def find_player_id() -> str:
    d = c("observe --brief") or {}
    if isinstance(d, dict) and d.get("lead"):
        return str(d["lead"])
    squad = d.get("squad") or d.get("selected") or [] if isinstance(d, dict) else []
    if isinstance(squad, list) and squad:
        first = squad[0]
        if isinstance(first, dict) and first.get("id"):
            return str(first["id"])
        if isinstance(first, str):
            return first
    return "c:0.0"


def probe_region(me: str, key: str, label: str, target: str) -> dict:
    print(f"\n=== REGION: {label} ({target}) ===", flush=True)
    c(f"select {me}")
    c("heal")
    c(f"tp {target}", show=True)
    time.sleep(SETTLE_S)
    c(f"camera focus {me}")
    time.sleep(2)
    c("camera zoom 240")
    c("camera pitch 16")
    time.sleep(1.5)
    vram = c("vram")
    if key in ("hub", "shark"):
        dp = OUT_DIR / f"vram_{key}.txt"
        c(f'vram dump "{dp}"', wait=60, show=True)
    obs = c("observe --brief") or {}
    d = c(f"world --near {me} --radius 5000 --kind character --limit 500")
    chars = []
    if isinstance(d, dict):
        chars = d.get("entities") or d.get("items") or d.get("characters") or next((v for v in d.values() if isinstance(v, list)), [])
    elif isinstance(d, list):
        chars = d
    factions = Counter((x.get("faction") or "unknown") for x in chars if isinstance(x, dict))
    states = Counter((x.get("state") or "unknown") for x in chars if isinstance(x, dict))
    shot_path = None
    if SHOTS:
        sp = OUT_DIR / f"probe_{key}.png"
        c(f'screenshot "{sp}"', wait=90, show=True)
        shot_path = str(sp)
    row = {
        "key": key,
        "label": label,
        "target": target,
        "chars_5k": len(chars),
        "top_factions": factions.most_common(6),
        "states": dict(states),
        "vram": vram,
        "observe": obs,
        "screenshot": shot_path,
    }
    print(f"  chars_5k={len(chars)} factions={row['top_factions']} states={dict(states)}", flush=True)
    return row


def main() -> int:
    global _CTL
    if PORT <= 0:
        print("usage: region_probe.py <control_port> [out_dir]", file=sys.stderr)
        return 2
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _CTL = TcpCtlClient(PORT)
    try:
        c("speed 1")
        me = find_player_id()
        selected = [r for r in REGIONS if not ONLY or r[0] in ONLY]
        report = []
        for key, label, target in selected:
            report.append(probe_region(me, key, label, target))
        out_json = OUT_DIR / "region_probe.json"
        out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"\nregion_probe: wrote {out_json} ({len(report)} regions)", flush=True)
    finally:
        _CTL.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
