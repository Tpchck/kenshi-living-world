"""Live real-GPU gameplay session driver for MeitouClient.

Actually plays a Wasteland Drifter session on-screen with real GPU rendering:
- Walks through The Hub streets and towards the bar/gates
- Measures real-time GPU/CPU frametimes & VRAM while moving, zooming in on NPCs, and in combat/crowds
- Opens WORLD CHRONICLE HUD (via ui-tree widget lookup), inspects live world pulse
- Runs out of The Hub towards Squin / border road, engages or observes live roaming squads
- Captures screenshots and full telemetry journal in state/perf_lab/<tag>/

Usage:
  python -I -X utf8 tools/meitou/live_session.py --tag live_v122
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


def sample(ctl: CtlClient, out_dir: Path, slug: str, label: str, journal: list):
    gpu_t = ctl.send("gpu-times 60", wait=30.0)
    cpu_t = ctl.send("cpu-times 60", wait=30.0)
    vram = ctl.send("vram", wait=15.0)
    obs = ctl.send("observe --brief", wait=10.0) or {}
    sp = out_dir / f"{slug}.png"
    ctl.send(f'screenshot "{sp}"', wait=60.0, show=True)
    entry = {
        "slug": slug,
        "label": label,
        "vram": vram,
        "gpu_times": gpu_t,
        "cpu_times": cpu_t,
        "observe": obs,
        "screenshot": str(sp),
    }
    journal.append(entry)
    gtxt = gpu_t.get("text", "")[:120] if isinstance(gpu_t, dict) else ""
    ctxt = cpu_t.get("text", "")[:120] if isinstance(cpu_t, dict) else ""
    vtxt = vram.get("text", "") if isinstance(vram, dict) else str(vram)
    print(f"  [{slug}] {label}", flush=True)
    print(f"    VRAM: {vtxt}", flush=True)
    print(f"    GPU : {gtxt}", flush=True)
    print(f"    CPU : {ctxt}", flush=True)


def run_live(tag: str, mods_cfg: Path, quit_after: int):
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
    print(f"[live_session] launching tag={tag}", flush=True)
    proc = subprocess.Popen(cmd, cwd=str(MEITOU_EXE.parent), env=env)
    ctl = CtlClient(ctl_dir)
    journal = []

    try:
        t0 = time.time()
        obs = None
        while time.time() - t0 < 120:
            if proc.poll() is not None:
                print(f"[live_session] exited early rc={proc.returncode}", flush=True)
                return 1
            obs = ctl.send("observe --brief", wait=5.0)
            if obs and obs.get("lead"):
                break
            time.sleep(1.0)
        if not obs:
            return 1

        me = str(obs.get("lead", "c:0.0"))
        pos = obs.get("pos") or [-50979, 2932]
        print(f"[live_session] loaded in {time.time()-t0:.1f}s, lead={me}, pos={pos}", flush=True)

        ctl.send("speed 1")
        ctl.send("profiler gpu", wait=10.0)
        time.sleep(3.0)

        # 1. Start in The Hub + walk down the main street
        ctl.send(f"select {me}")
        ctl.send(f"camera focus {me}")
        ctl.send("camera zoom 160")
        ctl.send("camera pitch 18")
        # Issue real movement order along The Hub street
        ctl.send(f"order move {pos[0] + 220:.0f} {pos[1] - 180:.0f}")
        time.sleep(6.0)
        sample(ctl, out_dir, "01_hub_walking", "Walking through The Hub main street", journal)

        # 2. Close-up while moving/idling on the street
        ctl.send(f"camera focus {me}")
        ctl.send("camera zoom 42")
        ctl.send("camera pitch 13")
        time.sleep(3.5)
        sample(ctl, out_dir, "02_hub_street_closeup", "Close-up on character in Hub street", journal)

        # 3. Open WORLD CHRONICLE via ui-tree lookup
        tree = ctl.send("ui-tree", wait=15.0)
        chronicle_id = None
        if isinstance(tree, list):
            for w in tree:
                txt = str(w.get("label") or w.get("text") or "")
                wid = str(w.get("id") or "")
                if "CHRONICLE" in txt.upper() or "chronicle" in wid.lower():
                    chronicle_id = wid or txt
                    break
        elif isinstance(tree, dict):
            for w in tree.get("widgets", []):
                txt = str(w.get("label") or w.get("text") or "")
                wid = str(w.get("id") or "")
                if "CHRONICLE" in txt.upper() or "chronicle" in wid.lower():
                    chronicle_id = wid or txt
                    break
        if chronicle_id:
            print(f"[live_session] clicking chronicle widget: {chronicle_id}", flush=True)
            ctl.send(f"ui-click --id {chronicle_id}", wait=10.0, show=True)
            time.sleep(2.5)
            sample(ctl, out_dir, "03_chronicle_hud_open", "WORLD CHRONICLE HUD open in live Hub", journal)
            ctl.send(f"ui-click --id {chronicle_id}", wait=10.0)
            time.sleep(1.0)
        else:
            print("[live_session] chronicle widget not matched in ui-tree, continuing", flush=True)

        # 4. Run out of The Hub into Border Zone wilderness (speed 2 for travel)
        ctl.send("camera zoom 240")
        ctl.send("camera pitch 22")
        ctl.send("speed 2")
        ctl.send(f"order move {pos[0] - 900:.0f} {pos[1] + 900:.0f}")
        time.sleep(12.0)
        ctl.send("speed 1")
        ctl.send(f"camera focus {me}")
        time.sleep(3.0)
        sample(ctl, out_dir, "04_border_zone_road", "Running on Border Zone road outside Hub", journal)

        # 5. Fast-forward live world on speed 5 in Squin -> check living world & FPS
        ctl.send('tp "Squin"', wait=45.0)
        time.sleep(4.0)
        ctl.send(f"camera focus {me}")
        ctl.send("camera zoom 150")
        ctl.send("camera pitch 18")
        ctl.send("speed 5")
        time.sleep(15.0)
        ctl.send("speed 1")
        time.sleep(3.5)
        sample(ctl, out_dir, "05_squin_live_sim", "Squin after live speed-5 simulation", journal)

        # 6. Squin close-up in street
        ctl.send("camera zoom 45")
        ctl.send("camera pitch 13")
        time.sleep(3.5)
        sample(ctl, out_dir, "06_squin_closeup", "Squin close-up on character", journal)

        ctl.send("quit", wait=10.0)
    finally:
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        (out_dir / "journal.json").write_text(
            json.dumps(journal, indent=2, ensure_ascii=False), encoding="utf8"
        )
    print(f"[live_session] done tag={tag}, rc={proc.returncode}", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="live_v122")
    ap.add_argument("--mods-cfg", default=str(DEFAULT_MODS_CFG))
    ap.add_argument("--quit-after", type=int, default=240)
    args = ap.parse_args()
    return run_live(args.tag, Path(args.mods_cfg), args.quit_after)


if __name__ == "__main__":
    raise SystemExit(main())
