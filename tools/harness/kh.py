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
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import paths  # noqa: E402

KH = os.path.join(paths.GAME, "mods", "KMM_Harness", "kh.exe")
CFG = os.path.join(paths.GAME, "data", "mods.cfg")
SESSION = os.path.join(paths.ROOT, "state", "kh_session.json")
TEST_PREFIX = "kmm_test_"
GAME_IMAGE = "kenshi_x64.exe"
STATE = os.path.join(paths.ROOT, "state")
LAST = os.path.join(STATE, "last.kmmstate")   # the runtime's shared world state: a test run must not leave its own there
GUARD = os.path.join(STATE, "kh_guard")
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


def press_mods_warning(done, pressed):
    """While `kh start` waits: the game's "Mods warning" message box (a mod lists a dependency that is not loaded; the
    harness presses only the launcher's OK) is hidden and answered "&Yes", as the owner does at each launch."""
    import ctypes
    from ctypes import wintypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    u.GetDlgCtrlID.restype = ctypes.c_int
    u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    k.OpenProcess.restype = wintypes.HANDLE

    def text(w):
        b = ctypes.create_unicode_buffer(64)
        u.GetWindowTextW(w, b, 64)
        return b.value

    def is_game(w):
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(w, ctypes.byref(pid))
        h = k.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        b, n = ctypes.create_unicode_buffer(260), wintypes.DWORD(260)
        k.QueryFullProcessImageNameW(wintypes.HANDLE(h), 0, b, ctypes.byref(n))
        k.CloseHandle(wintypes.HANDLE(h))
        return os.path.basename(b.value).lower() == GAME_IMAGE

    def child(c, dlg):
        if text(c) == "&Yes":
            u.ShowWindow(dlg, 0)
            u.PostMessageW(dlg, 0x0111, u.GetDlgCtrlID(c) & 0xFFFF, c)   # WM_COMMAND, BN_CLICKED of the Yes button
            pressed.append(time.time())
            return False
        return True

    on_child = proc(child)

    def top(w, _):
        if text(w) == "Mods warning" and is_game(w):
            u.EnumChildWindows(w, on_child, w)
        return True

    on_top = proc(top)
    while not done.is_set():
        u.EnumWindows(on_top, 0)
        done.wait(0.3)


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
    if running(GAME_IMAGE):
        s = session()
        sys.exit("a test game already runs (stop it first)" if s else "Kenshi is running: the owner's game, not touched")
    if not running("steam.exe"):
        sys.exit("Steam is not running: a game started without it drops the Workshop mods")
    save = [test_copy(args[0])] if args and not args[0].startswith("-") else []
    rest = args[1:] if save else args
    rest = [a for a in rest if a != "--show"]   # always hidden and muted
    os.makedirs(GUARD, exist_ok=True)
    if os.path.exists(LAST):
        shutil.copy2(LAST, os.path.join(GUARD, "last.kmmstate"))
    json.dump({"started": time.time(), "save": save[0] if save else None, "cfg_md5": md5(CFG), "last_md5": md5(LAST),
               "off": offs()}, open(SESSION, "w", encoding="utf-8"))
    done, pressed = threading.Event(), []
    watcher = threading.Thread(target=press_mods_warning, args=(done, pressed), daemon=True)
    watcher.start()
    try:
        rc = kh(["start"] + save + rest, timeout=900)
    finally:
        done.set()
        watcher.join(2)
    if pressed:
        print(f"mods warning answered Yes {len(pressed)}x")
    if rc != 0:
        stop()
    return rc


def stop():
    s = session()
    alive = running(GAME_IMAGE)
    rc = kh(["stop"], timeout=120) if alive else 0
    for _ in range(60):
        if not running(GAME_IMAGE):
            break
        time.sleep(1)
    if s and md5(CFG) != s.get("cfg_md5"):
        print("mods.cfg changed during the run: rewritten by the generator")
        subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(paths.TOOLS, "build", "mods_cfg.py"), "write"])
    if s and "last_md5" in s:
        guard_state(s)
    if s and alive:
        unlock(s["started"])
    if os.path.exists(SESSION):
        os.remove(SESSION)
    return rc


def offs():
    return sorted(f for f in os.listdir(STATE) if f.startswith("probe_") and f.endswith(".off"))


def unlock(since):
    """Session locks (probe_*.lock) the run left because stop ended a live game, not because it crashed: removed, so the
    owner's next session does not read them as a crash. A game that was already gone at stop keeps its locks as evidence."""
    left = [f for f in os.listdir(STATE) if f.startswith("probe_") and f.endswith(".lock")
            and os.path.getmtime(os.path.join(STATE, f)) >= since]
    for f in left:
        os.remove(os.path.join(STATE, f))
    if left:
        print("session locks of the stopped run removed:", ", ".join(sorted(left)))


def guard_state(s):
    """The owner's world state comes back as it was before the run; crash locks the run set are named, not removed."""
    if md5(LAST) != s["last_md5"]:
        keep = os.path.join(GUARD, "last.kmmstate")
        if s["last_md5"] and os.path.exists(keep):
            shutil.copy2(keep, LAST)
        elif os.path.exists(LAST):
            os.remove(LAST)
        print("last.kmmstate written by the run: restored")
    new = sorted(set(offs()) - set(s.get("off", [])))
    if new:
        print("crash locks set during the run (they switch the call off in the owner's game too):", ", ".join(new))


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
        print(json.dumps({"kenshi": running(GAME_IMAGE), "steam": running("steam.exe"), "test_session": s,
                          "age_s": round(time.time() - s["started"]) if s else None}))
        return 0
    reap()
    if not session():
        sys.exit("no test game of ours runs (kh.py start first); the owner's game is not driven")
    return kh(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]) or 0)
