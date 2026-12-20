"""72-hour stepped geopolitics, economy & KMM_Meitou v13.1 stress test on Meitou v0.38.1.

Runs MeitouClient in --no-gpu mode, steps 72 full in-game hours (3 full days),
and prints a complete fault/hook/event audit from kmm_meitou.log and stderr.

Usage:
  python -I -X utf8 tools/meitou/stress_72h.py --tag stress72h_v131 --hours 72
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
MEITOU_EXE = ROOT / "state" / "meitou_bin" / "v0.38.1" / "Meitou-0.38.1-win-x64" / "MeitouClient.exe"
DEFAULT_MODS_CFG = ROOT / "build" / "meitou_mods.cfg"
OUT_ROOT = ROOT / "state" / "perf_lab"


class CtlClient:
    def __init__(self, ctl_dir: Path):
        self.ctl = ctl_dir
        self.seq = time.time_ns()

    def send(self, cmd: str, wait: float = 120.0, show: bool = False):
        self.seq += 1
        cid = str(self.seq)
        end = time.time() + wait
        while (self.ctl / "cmd").exists():
            if time.time() > end:
                print(f"> {cmd} | channel busy", flush=True)
                return None
            time.sleep(0.05)
        tmp = self.ctl / f".r{cid}"
        tmp.write_text(f"{cid} {cmd}\n", encoding="utf8", newline="\n")
        tmp.rename(self.ctl / "cmd")
        key = f'{{"id":{cid},'
        out_file = self.ctl / "out"
        while time.time() < end:
            if out_file.exists():
                lines = out_file.read_text(encoding="utf8", errors="replace").splitlines()[-400:]
                for line in reversed(lines):
                    if line.startswith(key):
                        try:
                            r = json.loads(line)
                        except json.JSONDecodeError:
                            return None
                        if show or not r.get("ok"):
                            print(f"> {cmd} | {line[len(key):][:200]}", flush=True)
                        return r.get("data") if r.get("ok") else None
            time.sleep(0.05)
        print(f"> {cmd} | timeout {wait}s", flush=True)
        return None


def run_stress(tag: str, hours: int, mods_cfg: Path):
    out_dir = OUT_ROOT / tag
    ctl_dir = out_dir / "ctl"
    if ctl_dir.exists():
        for f in ctl_dir.iterdir():
            if f.is_file():
                f.unlink()
    ctl_dir.mkdir(parents=True, exist_ok=True)
    stderr_path = out_dir / "stderr.txt"

    env = os.environ.copy()
    env["KMM_LOG_DIR"] = str(out_dir)

    cmd = [
        str(MEITOU_EXE),
        "--no-gpu",
        "--mods-cfg", str(mods_cfg),
        "--new-game", "Wasteland Drifter",
        "--fps-limit", "0",
        "--control-dir", str(ctl_dir),
        "--quit-after", "480",
    ]
    print(f"[stress_72h] launching tag={tag}, target_hours={hours}", flush=True)
    with open(stderr_path, "wb") as errf:
        proc = subprocess.Popen(cmd, cwd=str(MEITOU_EXE.parent), env=env, stderr=errf)
        ctl = CtlClient(ctl_dir)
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
    acted = Counter()
    if kmm_log.exists():
        for line in kmm_log.read_text(encoding="utf8", errors="replace").splitlines():
            low = line.lower()
            if ("fault" in low or "exception" in low or "error" in low or "failed" in low) and "defaultempirefactionsid" not in low:
                faults.append(line)
            if " first " in line:
                if " ok" in line:
                    first_ok += 1
                elif " refused" in line or " failed" in line:
                    first_fail += 1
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
