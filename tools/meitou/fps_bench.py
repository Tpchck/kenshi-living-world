"""Real-window GPU FPS benchmark for MeitouClient on this machine.

Launches MeitouClient.exe with real on-screen GPU rendering (no --headless, no --no-gpu),
presses F12 to show Meitou's native performance overlay, and captures screenshots + VRAM
at fixed camera zooms in The Hub (wide, mid, player close-up, NPC crowd close-up).

Usage:
  python -I -X utf8 tools/meitou/fps_bench.py --tag baseline
"""
import argparse
import ctypes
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

VK_F12 = 0x7B
KEYEVENTF_KEYUP = 0x0002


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


def press_f12():
    user32 = ctypes.windll.user32
    user32.keybd_event(VK_F12, 0, 0, 0)
    time.sleep(0.08)
    user32.keybd_event(VK_F12, 0, KEYEVENTF_KEYUP, 0)


def run_bench(tag: str, mods_cfg: Path, quit_after: int, settle: float, multiregion: bool = False):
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
    print(f"[fps_bench] launching tag={tag}: {' '.join(cmd)}", flush=True)
    proc = subprocess.Popen(cmd, cwd=str(MEITOU_EXE.parent), env=env)
    ctl = CtlClient(ctl_dir)

    results = {"tag": tag, "mods_cfg": str(mods_cfg), "points": []}
    try:
        # Wait for game world ready
        t0 = time.time()
        obs = None
        while time.time() - t0 < 120:
            if proc.poll() is not None:
                print(f"[fps_bench] Meitou exited early rc={proc.returncode}", flush=True)
                return 1
            obs = ctl.send("observe --brief", wait=5.0)
            if obs and obs.get("lead"):
                break
            time.sleep(1.0)
        if not obs:
            print("[fps_bench] failed to connect to control channel", flush=True)
            return 1

        me = str(obs.get("lead", "c:0.0"))
        print(f"[fps_bench] world loaded in {time.time()-t0:.1f}s, lead={me}", flush=True)

        # Save help output once
        help_data = ctl.send("help", wait=10.0)
        if help_data is not None:
            (out_dir / "ctl_help.json").write_text(
                json.dumps(help_data, indent=2, ensure_ascii=False), encoding="utf8"
            )

        # Unpause to speed 1 and let simulation settle
        ctl.send("speed 1")
        time.sleep(2.0)

        # Enable native GPU profiler overlay
        ctl.send("profiler gpu", wait=10.0, show=True)
        time.sleep(settle)

        if multiregion:
            stops = [
                ("01_hub_wide", "The Hub wide (zoom 260)", None, 260, 22),
                ("02_hub_closeup", "The Hub close-up (zoom 38)", None, 38, 12),
                ("03_squin", "Squin (Shek Kingdom)", '"Squin"', 180, 18),
                ("04_stack", "Stack (Holy Nation)", '"Stack"', 180, 18),
                ("05_heng", "Heng (Great Desert)", '"Heng"', 200, 18),
                ("06_mongrel", "Mongrel (Fog Islands)", '"Mongrel"', 200, 18),
            ]
        else:
            stops = [
                ("01_hub_wide", "Hub wide view (zoom 260)", None, 260, 22),
                ("02_hub_mid", "Hub mid street (zoom 110)", None, 110, 16),
                ("03_hub_closeup", "Player close-up (zoom 38)", None, 38, 12),
            ]

        for slug, label, tp_target, zoom, pitch in stops:
            if tp_target:
                ctl.send(f"select {me}")
                ctl.send(f"tp {tp_target}", wait=45.0)
                time.sleep(settle + 2.5)
            ctl.send(f"camera focus {me}")
            ctl.send(f"camera zoom {zoom}")
            ctl.send(f"camera pitch {pitch}")
            time.sleep(settle)

            gpu_t = ctl.send("gpu-times 60", wait=30.0)
            cpu_t = ctl.send("cpu-times 60", wait=30.0)
            vram = ctl.send("vram", wait=15.0)
            o_now = ctl.send("observe --brief", wait=10.0)
            sp = out_dir / f"{slug}.png"
            ctl.send(f'screenshot "{sp}"', wait=60.0, show=True)
            results["points"].append({
                "slug": slug,
                "label": label,
                "target": tp_target or me,
                "zoom": zoom,
                "vram": vram,
                "gpu_times": gpu_t,
                "cpu_times": cpu_t,
                "tick": o_now.get("tick") if isinstance(o_now, dict) else None,
                "clock": o_now.get("clock") if isinstance(o_now, dict) else None,
                "screenshot": str(sp),
            })
            print(f"  [{slug}] vram={vram}", flush=True)
            if isinstance(gpu_t, dict) and gpu_t.get("text"):
                print("  GPU:", gpu_t["text"][:320], flush=True)
            if isinstance(cpu_t, dict) and cpu_t.get("text"):
                print("  CPU:", cpu_t["text"][:320], flush=True)

        ctl.send("quit", wait=10.0)
    finally:
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        (out_dir / "result.json").write_text(
            json.dumps(results, indent=2, ensure_ascii=False), encoding="utf8"
        )
    print(f"[fps_bench] done tag={tag}, rc={proc.returncode}", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--mods-cfg", default=str(DEFAULT_MODS_CFG))
    ap.add_argument("--quit-after", type=int, default=160)
    ap.add_argument("--settle", type=float, default=4.5)
    ap.add_argument("--multiregion", action="store_true")
    args = ap.parse_args()
    return run_bench(args.tag, Path(args.mods_cfg), args.quit_after, args.settle, args.multiregion)


if __name__ == "__main__":
    raise SystemExit(main())
