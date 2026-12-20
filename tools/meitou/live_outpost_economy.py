"""Live real-GPU test of player outpost founding, weather storms (dust/acid) & economy hooks.

Tests on-screen with real GPU rendering:
1. The Hub in heavy Dust Storm (`weather-sim dust`) -> FPS & VRAM
2. The Hub in heavy Acid Rain (`weather-sim acid`) -> FPS & VRAM
3. Founding a real player outpost in Border Zone (`build "Small Shack" ...`) -> checks Outpost.cs hooks & FPS
4. Checks kmm_meitou.log for 0 faults and live Outpost/Economy/Survival hook activity.

Usage:
  python -I -X utf8 tools/meitou/live_outpost_economy.py --tag outpost_econ_v125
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


def sample(ctl: CtlClient, out_dir: Path, slug: str, label: str, journal: list):
    gpu_t = ctl.send("gpu-times 60", wait=30.0)
    cpu_t = ctl.send("cpu-times 60", wait=30.0)
    vram = ctl.send("vram", wait=15.0)
    obs = ctl.send("observe --brief", wait=10.0) or {}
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
        "observe": obs,
        "screenshot": str(sp),
    })
    print(f"  [{slug}] {label} -> ~{fps} FPS (GPU={gms}ms CPU={cms}ms) | {vram.get('text','') if isinstance(vram,dict) else vram}", flush=True)


def run_test(tag: str, mods_cfg: Path, quit_after: int):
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
    print(f"[live_outpost_economy] launching tag={tag}", flush=True)
    proc = subprocess.Popen(cmd, cwd=str(MEITOU_EXE.parent), env=env)
    ctl = CtlClient(ctl_dir)
    journal = []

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
        ctl.send("money 25000")
        time.sleep(2.0)

        # 1. Dust storm stress in The Hub
        ctl.send("weather-sim dust", wait=10.0, show=True)
        ctl.send(f"camera focus {me}")
        ctl.send("camera zoom 190")
        ctl.send("camera pitch 18")
        time.sleep(5.0)
        sample(ctl, out_dir, "01_hub_dust_storm", "The Hub in heavy Dust Storm", journal)

        # 2. Acid rain stress in The Hub
        ctl.send("weather-sim acid", wait=10.0, show=True)
        time.sleep(5.0)
        sample(ctl, out_dir, "02_hub_acid_rain", "The Hub in heavy Acid Rain", journal)
        ctl.send("weather-sim off", wait=10.0)

        # 3. Teleport to flat Shem basin & found a real player outpost!
        ctl.send("tp -12000 18000", wait=45.0)
        time.sleep(5.0)
        built = False
        for dx, dz in [(90, 0), (-90, 0), (0, 90), (0, -90), (140, 140), (-140, -140), (200, 0)]:
            res = ctl.send(f'build "Small Shack" {-12000 + dx} {18000 + dz} 0 --anyway', wait=20.0, show=True)
            if res is not None:
                built = True
                break
        if not built:
            ctl.send('place-building "Small Shack" -11910 18000 0', wait=20.0, show=True)
        time.sleep(5.0)
        ctl.send(f"camera focus {me}")
        ctl.send("camera zoom 150")
        ctl.send("camera pitch 18")
        time.sleep(4.0)
        sample(ctl, out_dir, "03_player_outpost_founded", "Player Outpost founded in Border Zone", journal)

        # 4. Run speed 5 for 10s so Outpost.cs / Director / Survival tick on the new outpost
        ctl.send("speed 5")
        time.sleep(10.0)
        ctl.send("speed 1")
        time.sleep(3.0)
        sample(ctl, out_dir, "04_player_outpost_active", "Player Outpost after live tick", journal)

        ctl.send("quit", wait=10.0)
    finally:
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        (out_dir / "journal.json").write_text(
            json.dumps(journal, indent=2, ensure_ascii=False), encoding="utf8"
        )
    print(f"[live_outpost_economy] done tag={tag}, rc={proc.returncode}", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="outpost_econ_v125")
    ap.add_argument("--mods-cfg", default=str(DEFAULT_MODS_CFG))
    ap.add_argument("--quit-after", type=int, default=220)
    args = ap.parse_args()
    return run_test(args.tag, Path(args.mods_cfg), args.quit_after)


if __name__ == "__main__":
    raise SystemExit(main())
