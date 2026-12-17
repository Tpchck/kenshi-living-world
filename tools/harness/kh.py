"""The one way a session starts and drives the game: KenshiHarness (MeitouClient tools/KenshiHarness, GPL-3.0, built into
build/KMM_Harness by tools/harness/build.ps1) through its kh.exe, with the guards of this build around it.

  python -I -X utf8 tools/harness/kh.py start [save]   copy the save to a test save, start Kenshi hidden and muted, load it
  python -I -X utf8 tools/harness/kh.py stop           end the game; mods.cfg is checked and rewritten by the generator if changed
  python -I -X utf8 tools/harness/kh.py <kh command>   any other kh command (state, goals, track, shot, wait, ui, click, ...)
  python -I -X utf8 tools/harness/kh.py status         whose game runs, the test session, the age of the run

start refuses while any Kenshi runs (the owner's game is never touched) or Steam is not running (a game started without
Steam drops the Workshop mods from mods.cfg). Saves are never loaded in place: a test run loads a copy named kmm_test_<save>.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import paths  # noqa: E402

KH = os.path.join(paths.GAME, "mods", "KMM_Harness", "kh.exe")
CFG = os.path.join(paths.GAME, "data", "mods.cfg")
SESSION = os.path.join(paths.ROOT, "state", "kh_session.json")
TEST_PREFIX = "kmm_test_"
MAX_RUN_S = 3600   # a test game older than this is stopped by the next call (a run left behind)


def running(image):
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}", "/NH"], capture_output=True, text=True).stdout
    return image.lower() in out.lower()


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None


def session():
    try:
        return json.load(open(SESSION, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def kh(args, timeout=900):
    if not os.path.exists(KH):
        sys.exit(f"kh.exe not installed at {KH} (tools/harness/build.ps1, then the install)")
    r = subprocess.run([KH] + args, capture_output=True, text=True, timeout=timeout)
    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    return r.returncode


def test_copy(save):
    """The save the run loads: a copy, so a test never writes into the owner's campaign."""
    if save.startswith(TEST_PREFIX):
        return save
    src, name = os.path.join(paths.SAVES, save), TEST_PREFIX + save
    if not os.path.isdir(src):
        sys.exit(f"no save {src}")
    dst = os.path.join(paths.SAVES, name)
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    return name


def start(args):
    if running("kenshi_x64.exe"):
        s = session()
        sys.exit("a test game already runs (stop it first)" if s else "Kenshi is running: the owner's game, not touched")
    if not running("steam.exe"):
        sys.exit("Steam is not running: a game started without it drops the Workshop mods")
    save = [test_copy(args[0])] if args and not args[0].startswith("-") else []
    rest = args[1:] if save else args
    rest = [a for a in rest if a != "--show"]   # always hidden and muted
    json.dump({"started": time.time(), "save": save[0] if save else None, "cfg_md5": md5(CFG)},
              open(SESSION, "w", encoding="utf-8"))
    rc = kh(["start"] + save + rest, timeout=900)
    if rc != 0:
        stop()
    return rc


def stop():
    s = session()
    rc = kh(["stop"], timeout=120) if running("kenshi_x64.exe") else 0
    for _ in range(60):
        if not running("kenshi_x64.exe"):
            break
        time.sleep(1)
    if s and md5(CFG) != s.get("cfg_md5"):
        print("mods.cfg changed during the run: rewritten by the generator")
        subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(paths.TOOLS, "build", "mods_cfg.py"), "write"])
    if os.path.exists(SESSION):
        os.remove(SESSION)
    return rc


def reap():
    s = session()
    if s and time.time() - s.get("started", 0) > MAX_RUN_S:
        print("a test game left behind: stopped")
        stop()


def main(argv):
    if not argv:
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    if cmd == "start":
        reap()
        return start(args)
    if cmd == "stop":
        return stop()
    if cmd == "status":
        s = session()
        print(json.dumps({"kenshi": running("kenshi_x64.exe"), "steam": running("steam.exe"), "test_session": s,
                          "age_s": round(time.time() - s["started"]) if s else None}))
        return 0
    reap()
    if not session():
        sys.exit("no test game of ours runs (kh.py start first); the owner's game is not driven")
    return kh(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]) or 0)
