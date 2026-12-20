"""Real-window GPU stress test across Kenshi's heaviest biomes & capitals.

Tests:
1. Shark (The Swamp) - dense foliage, trees, water, gang crowds
2. Black Desert City - acid rain particles, smoke, ScrapHouse
3. Venge (28500 32500) - orbital sky beams
4. Ashlands (56000 79000) - ash storms & domes
5. Blister Hill - fortified Holy Nation capital
6. Admag - fortified Shek Kingdom capital

Usage:
  python -I -X utf8 tools/meitou/live_extreme_biomes.py --tag extreme_v124
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MEITOU_EXE = ROOT / "state" / "meitou_bin" / "v0.38.1" / "Meitou-0.38.1-win-x64" / "MeitouClient.exe"
DEFAULT_MODS_CFG = ROOT / "build" / "meitou_mods.cfg"
LAB_DIR = ROOT / "state" / "perf_lab"


class CtlClient:
    def __init__(self, ctl_dir: Path):
        self.ctl = ctl_dir
        self.seq = time.time_ns()

    def send(self, cmd: str, wait: float = 45.0, show: bool = False):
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
                lines = out_file.read_text(encoding="utf8", errors="replace").splitlines()[-500:]
                for line in reversed(lines):
                    if line.startswith(key):
                        try:
                            r = json.loads(line)
                        except json.JSONDecodeError:
                            return None
                        if show or not r.get("ok"):
                            print(f"> {cmd} | {line[len(key):][:240]}", flush=True)
                        return r.get("data") if r.get("ok") else None
            time.sleep(0.05)
        print(f"> {cmd} | timeout {wait}s", flush=True)
        return None


def parse_total_ms(perf_data) -> float | None:
    if not isinstance(perf_data, dict):
        return None
    txt = perf_data.get("text", "")
    for tok in txt.split():
        if tok.startswith("total="):
            try:
                return float(tok.split("=", 1)[1])
            except ValueError:
                return None
    return None


def run_biomes(tag: str, mods_cfg: Path, quit_after: int):
    out_dir = LAB_DIR / tag
    ctl_dir = out_dir / "ctl"
    if ctl_dir.exists():
        for f in ctl_dir.iterdir():
            if f.is_file():
                f.unlink()
    ctl_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["KMM_LOG_DIR"] = str(out_dir)

    cmd = [
        str(MEITOU_EXE),
        "--mods-cfg", str(mods_cfg),
        "--new-game", "Wasteland Drifter",
        "--fps-limit", "0",
        "--control-dir", str(ctl_dir),
        "--quit-after", str(quit_after),
    ]
    print(f"[live_extreme_biomes] launching tag={tag}", flush=True)
    proc = subprocess.Popen(cmd, cwd=str(MEITOU_EXE.parent), env=env)
    ctl = CtlClient(ctl_dir)
    journal = []

    stops = [
        ("01_shark_swamp", "Shark (The Swamp: water + foliage)", '"Shark"', 210, 20),
        ("02_black_desert", "Black Desert City (acid rain + smoke)", '"Black Desert City"', 200, 18),
        ("03_venge", "Venge (orbital sun beams)", "28500 32500", 240, 22),
        ("04_ashlands", "Ashlands (ash storm + domes)", "56000 79000", 240, 22),
        ("05_blister_hill", "Blister Hill (Holy Nation capital)", '"Blister Hill"', 200, 20),
        ("06_admag", "Admag (Shek Kingdom capital)", '"Admag"', 200, 20),
    ]

    try:
        t0 = time.time()
        obs = None
        while time.time() - t0 < 120:
            if proc.poll() is not None:
                return 1
            obs = ctl.send("observe --brief", wait=5.0)
            if obs and obs.get("lead"):
                break
            time.sleep(1.0)
        if not obs:
            return 1

        me = str(obs.get("lead", "c:0.0"))
        ctl.send("speed 1")
        ctl.send("profiler gpu", wait=10.0)
        ctl.send(f"select {me}")
        ctl.send("maxstats")
        ctl.send("heal")
        time.sleep(2.0)

        for slug, label, tp_target, zoom, pitch in stops:
            ctl.send(f"tp {tp_target}", wait=45.0)
            time.sleep(6.0)
            ctl.send(f"camera focus {me}")
            ctl.send(f"camera zoom {zoom}")
            ctl.send(f"camera pitch {pitch}")
            time.sleep(4.0)

            gpu_t = ctl.send("gpu-times 60", wait=30.0)
            cpu_t = ctl.send("cpu-times 60", wait=30.0)
            vram = ctl.send("vram", wait=15.0)
            sp = out_dir / f"{slug}.png"
            ctl.send(f'screenshot "{sp}"', wait=60.0, show=True)
            gms = parse_total_ms(gpu_t)
            cms = parse_total_ms(cpu_t)
            fps = round(1000.0 / max(gms or 1.0, cms or 1.0), 1) if (gms or cms) else None
            journal.append({
                "slug": slug,
                "label": label,
                "fps_est": fps,
                "gpu_ms": gms,
                "cpu_ms": cms,
                "vram": vram,
                "gpu_times": gpu_t,
                "cpu_times": cpu_t,
                "screenshot": str(sp),
            })
            print(f"  [{slug}] {label} -> ~{fps} FPS (GPU={gms}ms CPU={cms}ms) | {vram.get('text','') if isinstance(vram,dict) else vram}", flush=True)
            if isinstance(gpu_t, dict) and gpu_t.get("text"):
                print("    GPU:", gpu_t["text"][:170], flush=True)
            if isinstance(cpu_t, dict) and cpu_t.get("text"):
                print("    CPU:", cpu_t["text"][:170], flush=True)

        ctl.send("quit", wait=10.0)
    finally:
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        (out_dir / "journal.json").write_text(
            json.dumps(journal, indent=2, ensure_ascii=False), encoding="utf8"
        )
    print(f"[live_extreme_biomes] done tag={tag}, rc={proc.returncode}", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="extreme_v124")
    ap.add_argument("--mods-cfg", default=str(DEFAULT_MODS_CFG))
    ap.add_argument("--quit-after", type=int, default=320)
    args = ap.parse_args()
    return run_biomes(args.tag, Path(args.mods_cfg), args.quit_after)


if __name__ == "__main__":
    raise SystemExit(main())
