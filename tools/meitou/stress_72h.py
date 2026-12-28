"""Stepped geopolitics, economy & KMM_Meitou stress test on pinned Meitou.

Runs MeitouClient in --no-gpu mode, steps N full in-game hours,
and prints a complete fault/hook/event audit from kmm_meitou.log and stderr.

Usage:
  python -I -X utf8 tools/meitou/stress_72h.py --tag stress48h_v051 --hours 48
"""
import argparse
import json
import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ctl_tcp import TcpCtlClient, find_meitou_exe, pick_free_port

MEITOU_EXE = find_meitou_exe(ROOT)
DEFAULT_MODS_CFG = ROOT / "build" / "meitou_mods.cfg"
OUT_ROOT = ROOT / "state" / "perf_lab"

CtlClient = TcpCtlClient


def run_stress(tag: str, hours: int, mods_cfg: Path):
    out_dir = OUT_ROOT / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    port = pick_free_port()
    stderr_path = out_dir / "stderr.txt"

    env = os.environ.copy()
    env["KMM_LOG_DIR"] = str(out_dir)

    cmd = [
        str(MEITOU_EXE),
        "--no-gpu",
        "--mods-cfg", str(mods_cfg),
        "--new-game", "Wasteland Drifter",
        "--fps-limit", "0",
        "--control-port", str(port),
        "--quit-after", str(max(480, hours * 15)),
    ]
    print(f"[stress_72h] launching tag={tag}, target_hours={hours}", flush=True)
    with open(stderr_path, "wb") as errf:
        proc = subprocess.Popen(cmd, cwd=str(MEITOU_EXE.parent), env=env, stderr=errf)
        ctl = CtlClient(port)
        try:
            t0 = time.time()
            obs = None
            while time.time() - t0 < 120:
                if proc.poll() is not None:
                    print(f"[stress_72h] exited early rc={proc.returncode}", flush=True)
                    return 1
                obs = ctl.send("observe --brief", wait=5.0)
                if obs and obs.get("lead"):
                    break
                time.sleep(0.5)
            if not obs:
                return 1
            print(f"[stress_72h] world loaded in {time.time()-t0:.1f}s, tick={obs.get('tick')}", flush=True)
            ctl.send("pause")
            # ~3000 ticks per in-game hour -> step 3000 * hours in chunks of 3000
            chunks = hours
            for i in range(chunks):
                if proc.poll() is not None:
                    print(f"  [stress_72h] Meitou exited cleanly at hour +{i}", flush=True)
                    break
                ctl.send("step 3000", wait=120.0)
                if proc.poll() is not None:
                    break
                if (i + 1) % 12 == 0 or i == chunks - 1:
                    o = ctl.send("observe --brief", wait=15.0) or {}
                    print(f"  [+{i+1:02d}h] tick={o.get('tick')} clock={o.get('clock')}", flush=True)
            ctl.send("quit", wait=15.0)
        finally:
            ctl.close()
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()

    # Audit kmm_meitou.log and stderr
    kmm_log = out_dir / "kmm_meitou.log"
    stderr_bytes = stderr_path.stat().st_size if stderr_path.exists() else -1
    faults = []
    first_ok = 0
    first_fail = 0
    first_hooks_ok = []
    first_hooks_fail = []
    acted = Counter()
    if kmm_log.exists():
        for line in kmm_log.read_text(encoding="utf8", errors="replace").splitlines():
            low = line.lower()
            if ("fault" in low or "exception" in low or "error" in low or ("failed" in low and " day " not in low)) and "defaultempirefactionsid" not in low:
                faults.append(line)
            if " first " in line:
                if " ok" in line:
                    first_ok += 1
                    first_hooks_ok.append(line.split(" first ", 1)[1].strip())
                elif " refused" in line or " failed" in line:
                    first_fail += 1
                    first_hooks_fail.append(line.split(" first ", 1)[1].strip())
            if " acted " in line:
                parts = line.split()
                if len(parts) >= 4:
                    acted[parts[2]] += 1
    summary = {
        "tag": tag,
        "hours": hours,
        "rc": proc.returncode,
        "stderr_bytes": stderr_bytes,
        "fault_count": len(faults),
        "first_ok": first_ok,
        "first_fail": first_fail,
        "first_hooks_ok": first_hooks_ok,
        "first_hooks_fail": first_hooks_fail,
        "acted_by_feature": dict(acted),
        "fault_samples": faults[:10],
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print("[stress_72h] SUMMARY:", json.dumps(summary, indent=2), flush=True)
    return 0 if (proc.returncode == 0 and stderr_bytes == 0 and len(faults) == 0) else 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="stress72h_v131")
    ap.add_argument("--hours", type=int, default=72)
    ap.add_argument("--mods-cfg", default=str(DEFAULT_MODS_CFG))
    args = ap.parse_args()
    return run_stress(args.tag, args.hours, Path(args.mods_cfg))


if __name__ == "__main__":
    raise SystemExit(main())
