"""Snapshots of the installed build and a one-command rollback.

python tools\\release.py snapshot          - snapshot: Kenshi\\mods\\KMM_* + data\\mods.cfg + data\\__mods.list
python tools\\release.py rollback          - restore the state before the last install (the latest *_pre_install snapshot);
                                            a repeated run gives the same state
python tools\\release.py rollback <name>   - restore a specific snapshot
python tools\\release.py safe              - safe mode: mods.cfg without KMM_* (our mods are off, the build base stays)
python tools\\release.py vault             - vault: a copy of the fresh campaign tagged session in backup\\saves (5 of them, the game may be running)
python tools\\release.py list              - list of snapshots

kmm_build.py --install takes a snapshot itself before copying. Vanilla files are not touched.
Snapshots are not deleted by themselves (T-020): a rollback checks the source before touching anything in the game.
Before an install, rollback and safe, the freshest campaign and its state/ are copied to backup\\saves\\ (3 distinct copies are kept):
a save written by one build may lose objects under another at the next save.
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import json
import os
import shutil
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = KMM_ROOT
GAME = _kp.GAME
MODS = os.path.join(GAME, "mods")
CFG = os.path.join(GAME, "data", "mods.cfg")
REG = os.path.join(GAME, "data", "__mods.list")
SNAP = os.path.join(ROOT, "backup", "releases")
SAVES = _kp.SAVES
STATE = os.path.join(ROOT, "state")
SAVE_COPIES = os.path.join(ROOT, "backup", "saves")
SAVE_KEEP = 3          # copies before install/rollback/safe (any tags except session)
SESSION_TAG = "session"
SESSION_KEEP = 5       # copies of the campaign vault (python tools/release.py vault), counted separately from SAVE_KEEP
VAULT_TRIES = 3        # the save is open for writing by the game (a save is in progress): retries with a pause
VAULT_PAUSE = 5.0
SNAP_NOTE = 8          # from this many snapshots a disk space reminder is printed
PART = ".part"         # an unfinished snapshot or save copy: such a folder is not restored from


def _game_running():
    try:
        out = subprocess.run(["tasklist"], capture_output=True, text=True).stdout.lower()
    except Exception:
        return False
    return "kenshi_x64.exe" in out or "meitouclient.exe" in out


def require_game_closed():
    if _game_running():
        sys.exit("Kenshi is running - close the game")


def _kmm_dirs():
    return sorted(d for d in os.listdir(MODS) if d.startswith("KMM_") and os.path.isdir(os.path.join(MODS, d)))


def _free_name(base, stamp):
    """stamp, and if such a folder exists (two operations in one second) - stamp_2, stamp_3, ..."""
    name, n = stamp, 1
    while os.path.exists(os.path.join(base, name)) or os.path.exists(os.path.join(base, name + PART)):
        n += 1
        name = f"{stamp}_{n}"
    return name


def _list():
    if not os.path.isdir(SNAP):
        return []
    return sorted(d for d in os.listdir(SNAP) if not d.endswith(PART) and os.path.isdir(os.path.join(SNAP, d)))


def snapshot(tag=""):
    stamp = time.strftime("%Y%m%d_%H%M%S") + (f"_{tag}" if tag else "")
    os.makedirs(SNAP, exist_ok=True)
    stamp = _free_name(SNAP, stamp)
    dst = os.path.join(SNAP, stamp)
    os.makedirs(os.path.join(dst + PART, "mods"))
    for d in _kmm_dirs():
        shutil.copytree(os.path.join(MODS, d), os.path.join(dst + PART, "mods", d))
    for f in (CFG, REG):
        if os.path.exists(f):
            shutil.copy2(f, os.path.join(dst + PART, os.path.basename(f)))
    os.rename(dst + PART, dst)
    print("snapshot:", dst)
    n = len(_list())
    if n > SNAP_NOTE:
        print(f"snapshots {n} (backup\\releases, about 0.5 GB each): not deleted by themselves, remove the extra ones by hand")
    return stamp


def source_errors(name):
    """Why a snapshot cannot be restored from ([] = it can)."""
    src = os.path.join(SNAP, name)
    if name.endswith(PART) or not os.path.isdir(src):
        return [f"no snapshot {name}"]
    errs = []
    if not os.path.isdir(os.path.join(src, "mods")):
        errs.append("the snapshot has no mods folder")   # an empty folder is allowed: the first install's snapshot holds no KMM_*
    if not os.path.isfile(os.path.join(src, os.path.basename(CFG))):
        errs.append("the snapshot has no mods.cfg")
    return errs


def restore(name):
    """Restore the KMM_* mods, mods.cfg and the launcher registry from a snapshot. The source is checked before the first deletion."""
    errs = source_errors(name)
    if errs:
        sys.exit(f"snapshot {name} is not usable, game untouched: " + "; ".join(errs))
    src = os.path.join(SNAP, name)
    for d in _kmm_dirs():
        shutil.rmtree(os.path.join(MODS, d))
    for d in sorted(os.listdir(os.path.join(src, "mods"))):
        shutil.copytree(os.path.join(src, "mods", d), os.path.join(MODS, d))
    for f in (CFG, REG):
        b = os.path.join(src, os.path.basename(f))
        if os.path.exists(b):
            shutil.copy2(b, f)


def replace_with_restore(name, apply):
    """apply() changes the mod folders and mods.cfg; on any error (and sys.exit) the snapshot name is restored, the error goes on."""
    try:
        return apply()
    except BaseException:
        if _game_running():
            print(f"INSTALL ABORTED, game is running: close it and run python tools\\release.py rollback {name}")
        else:
            print(f"INSTALL ABORTED: restoring snapshot {name}")
            try:
                restore(name)
                print("previous build restored")
            except BaseException as e:   # noqa: BLE001 - report and re-raise the original error
                print(f"RESTORE FAILED ({type(e).__name__}: {e}): python tools\\release.py rollback {name}")
        raise


def latest_campaign():
    """Name of the save folder with the freshest quick.save | None."""
    best, when = None, -1.0
    if os.path.isdir(SAVES):
        for d in os.listdir(SAVES):
            if "kmm" in d.lower():   # test and smoke saves (KMMTEST, KMM_Test2) are not the campaign
                continue
            q = os.path.join(SAVES, d, "quick.save")
            if os.path.isfile(q) and os.path.getmtime(q) > when:
                best, when = d, os.path.getmtime(q)
    return best


def _copies():
    if not os.path.isdir(SAVE_COPIES):
        return []
    return sorted(d for d in os.listdir(SAVE_COPIES) if not d.endswith(PART)
                  and os.path.isfile(os.path.join(SAVE_COPIES, d, "copy.json")))


def _copy_tag(name):
    try:
        return json.load(open(os.path.join(SAVE_COPIES, name, "copy.json"), encoding="utf-8")).get("tag", "")
    except (OSError, ValueError):
        return ""


def _trim_copies(tag):
    """The vault (session) and the copies before operations are counted separately: one does not push out the other."""
    mine = [c for c in _copies() if (_copy_tag(c) == SESSION_TAG) == (tag == SESSION_TAG)]
    for old_copy in mine[:-(SESSION_KEEP if tag == SESSION_TAG else SAVE_KEEP)]:
        shutil.rmtree(os.path.join(SAVE_COPIES, old_copy))


def _mark_of(name):
    st = os.stat(os.path.join(SAVES, name, "quick.save"))
    return {"campaign": name, "size": st.st_size, "mtime_ns": st.st_mtime_ns}


def backup_save(tag):
    """A copy of the freshest campaign and its state/ in backup/saves/ -> copy path | None (no saves).
    The same save is not copied again (the session vault is compared with all copies, the others with the last one).
    SAVE_KEEP copies before operations and SESSION_KEEP vault copies are kept, separately from each other.
    The save is only read; if quick.save changed during copying (the game was saving), the copy is discarded."""
    name = latest_campaign()
    if name is None:
        print("save copy: no saves")
        return None
    mark = _mark_of(name)
    have = _copies()
    for cand in (reversed(have) if tag == SESSION_TAG else have[-1:]):
        last = os.path.join(SAVE_COPIES, cand)
        old = json.load(open(os.path.join(last, "copy.json"), encoding="utf-8"))
        if {k: old.get(k) for k in mark} == mark:
            print(f"save copy: \"{name}\" unchanged, copy {last}")
            return last
    os.makedirs(SAVE_COPIES, exist_ok=True)
    stamp = _free_name(SAVE_COPIES, time.strftime("%Y%m%d_%H%M%S") + f"_{tag}")
    dst = os.path.join(SAVE_COPIES, stamp)
    try:
        shutil.copytree(os.path.join(SAVES, name), os.path.join(dst + PART, "save", name))
        os.makedirs(os.path.join(dst + PART, "state"))
        for f in sorted(os.listdir(STATE)) if os.path.isdir(STATE) else []:
            if f.startswith(name + ".") or f == "last.kmmstate":
                shutil.copy2(os.path.join(STATE, f), os.path.join(dst + PART, "state", f))
        if _mark_of(name) != mark:
            raise OSError("the save changed during copying (a save is in progress)")
        json.dump(dict(mark, tag=tag), open(os.path.join(dst + PART, "copy.json"), "w", encoding="utf-8"), ensure_ascii=False)
        os.rename(dst + PART, dst)
    except BaseException:
        shutil.rmtree(dst + PART, ignore_errors=True)
        raise
    _trim_copies(tag)
    print(f"save copy \"{name}\": {dst}")
    return dst


def vault():
    """Campaign vault: a save copy tagged session (possible while the game runs, the save is only read).
    -> copy path | None; an error is not raised but printed (after retries, if the save is busy being written)."""
    err = None
    for i in range(VAULT_TRIES):
        try:
            return backup_save(SESSION_TAG)
        except Exception as e:   # noqa: BLE001
            err = e
            if i + 1 < VAULT_TRIES:
                time.sleep(VAULT_PAUSE)
    print(f"WARNING: campaign vault not copied ({type(err).__name__}: {err}); retry later: python tools\\release.py vault")
    return None


def _try_backup_save(tag):
    """Emergency operations do not stop because of the copy: a failure is reported."""
    try:
        backup_save(tag)
    except Exception as e:   # noqa: BLE001
        print(f"WARNING: save not copied ({type(e).__name__}: {e})")


def default_snapshot():
    """The last usable snapshot of the state before an install | None."""
    for name in reversed(_list()):
        if "_pre_install" in name and not source_errors(name) and                 any(d.startswith("KMM_") for d in os.listdir(os.path.join(SNAP, name, "mods"))):
            return name
    return None


def rollback(name=None):
    require_game_closed()
    if name is None:
        name = default_snapshot()
        if name is None:
            sys.exit("no usable *_pre_install snapshot; available: " + (", ".join(_list()) or "none"))
    errs = source_errors(name)
    if errs:
        sys.exit(f"snapshot {name} is not usable, game untouched: " + "; ".join(errs) + f"; available: {', '.join(_list())}")
    _try_backup_save("before_rollback")
    before = snapshot("before_rollback")   # a rollback is reversible too: release.py rollback <this snapshot>
    replace_with_restore(before, lambda: restore(name))
    print("rollback to snapshot:", name)


def safe():
    require_game_closed()
    _try_backup_save("before_safe")
    snapshot("before_safe")
    raw = open(CFG, "rb").read().decode("utf-8")
    lines = [l for l in raw.split("\r\n") if l]
    keep = [l for l in lines if not l.startswith("KMM_") or l == "KMM_Merged.mod"]   # KMM_Merged - merged foreign small mods, not our edits
    open(CFG, "wb").write("".join(l + "\r\n" for l in keep).encode("utf-8"))
    print(f"safe mode: switched off {len(lines) - len(keep)} KMM_* mods, {len(keep)} left")


if __name__ == "__main__":
    a = sys.argv[1:] or ["list"]
    if a[0] == "snapshot":
        snapshot(a[1] if len(a) > 1 else "")
    elif a[0] == "rollback":
        rollback(a[1] if len(a) > 1 else None)
    elif a[0] == "safe":
        safe()
    elif a[0] == "vault":
        vault()
    else:
        print("\n".join(_list()) or "no snapshots")
