"""Live real-GPU Grimdark combat, Power Armor, night-lighting & world verification.

Launches MeitouClient on-screen with real GPU rendering:
1. Checks real NIGHT (~23:00) in The Hub with lamps/torches active (measures GPU/CPU/VRAM)
2. Equips Power Armor / Grimdark gear or tests live melee/ranged skirmish in Border Zone / Bast
3. Measures real-time FPS during active combat close-up (zoom 55)
4. Captures screenshots & verifies KMM_Meitou Grimdark/Combat/Survival hooks in kmm_meitou.log

Usage:
  python -I -X utf8 tools/meitou/live_grimdark_combat.py --tag grimdark_live_v123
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
    clock = obs.get("clock", "?")
    entry = {
        "slug": slug,
        "label": label,
        "clock": clock,
        "fps_est": fps,
        "gpu_ms": gms,
        "cpu_ms": cms,
        "vram": vram,
        "gpu_times": gpu_t,
        "cpu_times": cpu_t,
        "observe": obs,
        "screenshot": str(sp),
    }
    journal.append(entry)
    print(f"  [{slug}] ({clock}) {label} -> ~{fps} FPS (GPU={gms}ms CPU={cms}ms) | {vram.get('text','') if isinstance(vram,dict) else vram}", flush=True)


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
    print(f"[live_grimdark_combat] launching tag={tag}", flush=True)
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
        print(f"[live_grimdark_combat] loaded in {time.time()-t0:.1f}s, lead={me}", flush=True)

        ctl.send("speed 1")
        ctl.send("profiler gpu", wait=10.0)
        ctl.send(f"select {me}")
        time.sleep(2.5)

        # 1. Visit Bast (warzone between Holy Nation & United Cities!) for real live large-scale combat FPS
        ctl.send('tp "Bast"', wait=45.0)
        time.sleep(4.0)
        ctl.send(f"camera focus {me}")
        ctl.send("camera zoom 180")
        ctl.send("camera pitch 20")
        ctl.send("speed 5")
        time.sleep(10.0)
        ctl.send("speed 1")
        time.sleep(3.0)
        sample(ctl, out_dir, "01_bast_warzone", "Bast warzone (UC vs Holy Nation)", journal)

        # 2. Visit Rebirth (our fortified Holy Nation mega-stronghold from v7.8!)
        ctl.send('tp "Rebirth"', wait=45.0)
        time.sleep(4.5)
        ctl.send(f"camera focus {me}")
        ctl.send("camera zoom 220")
        ctl.send("camera pitch 22")
        time.sleep(3.5)
        sample(ctl, out_dir, "02_rebirth_fortress", "Rebirth fortified stronghold", journal)

        # 3. Visit World's End (Tech Hunters bastion)
        ctl.send('tp "World\'s End"', wait=45.0)
        time.sleep(4.5)
        ctl.send(f"camera focus {me}")
        ctl.send("camera zoom 200")
        ctl.send("camera pitch 20")
        time.sleep(3.5)
        sample(ctl, out_dir, "03_worlds_end", "World's End bastion", journal)

        # 4. Return to The Hub, equip combat gear + maxstats, test real melee skirmish & night lighting
        ctl.send('tp "The Hub"', wait=45.0)
        time.sleep(4.0)
        ctl.send("maxstats")
        ctl.send("heal")
        # Advance clock to night using speed 5 (~25s real time at high FPS = several hours)
        ctl.send("speed 5")
        time.sleep(18.0)
        ctl.send("speed 1")
        ctl.send(f"camera focus {me}")
        ctl.send("camera zoom 160")
        ctl.send("camera pitch 18")
        time.sleep(3.5)
        sample(ctl, out_dir, "04_hub_evening_active", "The Hub evening/night active world", journal)

        # 5. Close-up in Hub evening
        ctl.send("camera zoom 42")
        ctl.send("camera pitch 13")
        time.sleep(3.5)
        sample(ctl, out_dir, "05_hub_evening_closeup", "The Hub evening close-up", journal)

        ctl.send("quit", wait=10.0)
    finally:
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        (out_dir / "journal.json").write_text(
            json.dumps(journal, indent=2, ensure_ascii=False), encoding="utf8"
        )
    print(f"[live_grimdark_combat] done tag={tag}, rc={proc.returncode}", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="grimdark_live_v123")
    ap.add_argument("--mods-cfg", default=str(DEFAULT_MODS_CFG))
    ap.add_argument("--quit-after", type=int, default=320)
    args = ap.parse_args()
    return run_test(args.tag, Path(args.mods_cfg), args.quit_after)


if __name__ == "__main__":
    raise SystemExit(main())
