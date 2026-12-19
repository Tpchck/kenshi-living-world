r"""Single entry before an install (RELY): python -I -X utf8 tools\verify_all.py

1. environment: the game's own records (data/gamedata.base) and the pinned engine (state/meitou_bin) are on disk, md5 of the mods from
   mods.cfg against rules/installed_manifest.json (changed Steam mods are a warning);
2. all test_*.py (TEST_GLOBS) in parallel, each from its own folder; they leave rules/, tools/streams/ and build/ as they found them;
3. zone audit; features check; mods_cfg check; modules check (rules/modules.json); test_conflict (MUST stop the build: "BUILD STOPPED"/EXIT 1
   = success); kmm_build dry run (errors == []); campaign starts.
Result on the last line: OK / OK, warnings: N / FAIL (N). Exit code 0 only on OK.
  --init-manifest   write rules/installed_manifest.json from the live mods.cfg (kmm_build --install does this itself)
Game folders are only read.
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import concurrent.futures as cf
import glob
import hashlib
import json
import os
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = KMM_ROOT
GAME = _kp.GAME
WORK = _kp.WORKSHOP
MANIFEST = os.path.join(ROOT, "rules", "installed_manifest.json")
MEITOU = os.path.join(ROOT, "state", "meitou_bin")
LOGS = os.path.join(ROOT, "logs")
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
TEST_GLOBS = ["tools/conductor/test_*.py", "tools/test/test_*.py", "tools/streams/test_synergy.py",
              "tools/streams/test_build_menu.py", "tools/streams/test_culture.py", "tools/streams/test_rename_auto.py",
              "tools/streams/test_ws_scope.py", "tools/streams/test_races.py", "tools/streams/test_living.py",
              "tools/streams/test_economy.py", "tools/streams/test_elite_trophy.py"]   # T-003: Elite one gate, the test is back in the gate


def _h(path, algo):
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def live_mods():
    sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
    import mods_cfg
    return mods_cfg.read_live(), mods_cfg.mod_paths()


def _kind(path):
    p = os.path.normcase(path)
    if p.startswith(os.path.normcase(WORK)):
        return "workshop:" + os.path.relpath(path, WORK).split(os.sep)[0]
    return "build" if p.startswith(os.path.normcase(os.path.join(ROOT, "build"))) else "game"


def write_manifest(lines=None, paths=None, stamp=None):
    """Manifest of what is installed: md5 of each mod's .mod from mods.cfg. Called after a successful install."""
    if lines is None or paths is None:
        l2, p2 = live_mods()
        lines = l2 if lines is None else lines
        paths = p2 if paths is None else paths
    mods = {}
    for n in lines:
        p = paths.get(n)
        if p and os.path.exists(p):
            mods[n] = {"md5": _h(p, "md5"), "src": _kind(p)}
    commit, dirty = "", False
    try:   # which commit went into the game; the build manifest rewrites itself each build
        r = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
        commit = r.stdout.strip() if r.returncode == 0 else ""
        st = subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True).stdout
        dirty = any(ln[3:].strip() != "rules/merged_manifest.json" for ln in st.splitlines() if ln.strip())
    except OSError:
        pass
    json.dump({"_generated": "tools/verify_all.py write_manifest (after install), do not edit",
               "stamp": stamp or time.strftime("%Y%m%d_%H%M%S"), "commit": commit, "dirty": dirty,
               "count": len(mods), "mods": mods},
              open(MANIFEST, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return len(mods)


def check_env(fails, warns, info):
    if not os.path.exists(os.path.join(GAME, "data", "gamedata.base")):
        fails.append(f"no game data in {GAME}")
    if not os.path.isdir(MEITOU) or not os.listdir(MEITOU):
        fails.append("state/meitou_bin is empty: the pinned engine is not there (tools/meitou)")
    if not os.path.exists(MANIFEST):
        warns.append("rules/installed_manifest.json is missing (appears after an install or --init-manifest)")
        return
    man = json.load(open(MANIFEST, encoding="utf-8"))["mods"]
    lines, paths = live_mods()
    changed, missing = [], []
    for n in lines:
        if n.startswith("KMM_"):
            continue   # our own are built by the generator; --install installs them
        p = paths.get(n)
        if not p:
            missing.append(n)
            continue
        m = man.get(n)
        if m is None:
            changed.append(f"{n} (not in the manifest)")
        elif _h(p, "md5") != m["md5"]:
            changed.append(f"{n} [{_kind(p)}]")
    info.append(f"manifest: {len(man)} mods, compared {len(lines)}")
    if changed:
        warns.append(f"mods changed since the install ({len(changed)}): " + "; ".join(changed[:15]) + (" ..." if len(changed) > 15 else ""))
    if missing:
        fails.append(f"mods from mods.cfg not found on disk: {missing[:10]}")


# whole-world stream tests: test_living takes ~240 s alone (04.12); under 8 parallel tests it passed 300 s and read as unstable
# test_ws_scope: 61 s alone (17.12), "timeout 300 s" in the 15.12 pool of 8 (CPU share)
SLOW_TIMEOUT = {"test_living.py": 900, "test_ws_scope.py": 900}

def run_test(f):
    t = time.time()
    lim = SLOW_TIMEOUT.get(os.path.basename(f), 300)
    try:
        p = subprocess.run([sys.executable, "-I", "-X", "utf8", f], cwd=os.path.dirname(f), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=ENV, timeout=lim)
        return f, p.returncode, time.time() - t, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        return f, -1, time.time() - t, "timeout %d s" % lim


def py(args, **kw):
    kw.setdefault("env", ENV)
    return subprocess.run([sys.executable, "-I", "-X", "utf8"] + args, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", **kw)


def _last(r):
    t = (r.stdout + r.stderr).strip().splitlines()
    return t[-1][:200] if t else "code %d" % r.returncode


LOCK_FILE = os.path.join(LOGS, ".build.lock")
STAMP_FILE = os.path.join(LOGS, "verify_ok.json")
HASH_SKIP = {"merged_manifest.json", "installed_manifest.json"}   # rewritten by every build / install, not inputs


def tree_hash(root=ROOT):
    """P1: hash of what verify ran on: rules/*.json (not the two manifests), rules/streams/*.json and tools/streams/*.py."""
    files = [p for p in glob.glob(os.path.join(root, "rules", "*.json")) if os.path.basename(p) not in HASH_SKIP]
    files += glob.glob(os.path.join(root, "rules", "streams", "*.json")) + glob.glob(os.path.join(root, "tools", "streams", "*.py"))
    h = hashlib.sha256()
    for p in sorted(f for f in files if os.path.isfile(f) and "__pycache__" not in f):
        h.update(os.path.relpath(p, root).replace(os.sep, "/").encode() + b"\0" + _h(p, "sha256").encode() + b"\0")
    return h.hexdigest()


def write_stamp(h, path=None):
    path = path or STAMP_FILE
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump({"hash": h, "time": time.strftime("%Y-%m-%d %H:%M:%S")}, open(path, "w", encoding="utf-8"))
    except OSError:
        pass


def stamp_problem(root=ROOT, path=None):
    """None when the tree equals the last green verify, else the reason text (kmm_build --install refuses on it)."""
    path = path or os.path.join(root, "logs", "verify_ok.json")
    try:
        st = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return "no green verify stamp (logs/verify_ok.json): run tools/verify_all.py"
    if st.get("hash") != tree_hash(root):
        return "tree changed since the last green verify (%s): run verify again" % st.get("time", "?")
    return None


def pid_alive(pid):
    try:
        out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/NH"], capture_output=True, text=True).stdout
    except OSError:
        return True
    return str(pid) in out.split()


def acquire_lock(path=None, alive=pid_alive):
    """P2: single instance of build / verify. Returns (True, '') or (False, text). A lock of a dead pid is removed.
    A child of the lock owner (env KMM_LOCK_OWNER = owner pid) passes."""
    path = path or LOCK_FILE
    me = os.getpid()
    for _ in range(2):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                owner = int(open(path, encoding="utf-8").read().split()[0])
            except (OSError, ValueError, IndexError):
                owner = 0
            if owner and (owner == me or str(owner) == os.environ.get("KMM_LOCK_OWNER")):
                return True, ""
            if owner and alive(owner):
                return False, "another build or verify runs (pid %d, %s): exiting" % (owner, path)
            try:
                os.remove(path)   # stale: the owner is dead
            except OSError:
                pass
            continue
        except OSError as e:
            return True, "lock not taken (%s)" % e   # logs/ not writable: do not block the work
        with os.fdopen(fd, "w") as f:
            f.write("%d %s\n" % (me, time.strftime("%Y-%m-%d %H:%M:%S")))
        import atexit

        def _rel(p=path, me=me):
            try:
                if int(open(p, encoding="utf-8").read().split()[0]) == me:
                    os.remove(p)
            except (OSError, ValueError, IndexError):
                pass
        atexit.register(_rel)
        os.environ["KMM_LOCK_OWNER"] = str(me)
        ENV["KMM_LOCK_OWNER"] = str(me)
        return True, ""
    return False, "lock busy: " + path


def lock_or_exit():
    ok, msg = acquire_lock()
    if not ok:
        sys.exit("LOCKED: " + msg)


def tree_snapshot(root=ROOT):
    """T2: content hash of rules/, tools/streams/ (size+mtime for build/*/*.mod); compared after the test phase."""
    snap = {}
    for pat in ("rules/**/*", "tools/streams/**/*", "build/*/*.mod"):
        for p in glob.glob(os.path.join(root, pat), recursive=True):
            if not os.path.isfile(p) or "__pycache__" in p or p.endswith(".pyc"):
                continue
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            try:
                snap[rel] = (os.path.getsize(p), os.stat(p).st_mtime_ns) if p.endswith(".mod") else (os.path.getsize(p), _h(p, "sha1"))
            except OSError:
                pass
    return snap


def snapshot_diff(a, b):
    out = []
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            tmp = "stray tmp file: " if ".tmp" in os.path.basename(k) or k.endswith((".bak", ".orig")) else ""
            out.append(tmp + ("new " if k not in a else "removed " if k not in b else "changed ") + k)
    return out


def build_checks(fails, info, built=False):
    """Sequentially (shared build/kmm_build_report.json). built=True (kmm_build --install after a real build): the dry build is not repeated."""
    b = os.path.join(ROOT, "tools", "build")
    r = py([os.path.join(ROOT, "tools", "zone_audit.py")], timeout=600)
    try:
        za = json.load(open(os.path.join(ROOT, "data", "zone_audit.json"), encoding="utf-8"))
        rl = za["rollbacks_left"]; nleft = rl.get("count", 0) if isinstance(rl, dict) else (rl if isinstance(rl, int) else len(rl))
        if r.returncode not in (0, 1) or nleft:
            fails.append("zone_audit: snapshot rollbacks after KMM_Fix %s (code %d)" % (nleft, r.returncode))
    except Exception as e:
        fails.append("zone_audit: report not read: %s" % e)
    r = py([os.path.join(b, "features.py"), "check"])   # T-002: one source of switches, no contradictions
    if r.returncode != 0:
        fails.append("features check: " + _last(r))
    r = py([os.path.join(b, "mods_cfg.py"), "check"])
    if r.returncode != 0:
        fails.append("mods_cfg check: " + _last(r))
    r = py([os.path.join(b, "modules.py"), "check"])   # module layer: a module for every mod, resource duplicates and rollbacks to vanilla by whitelists
    if r.returncode != 0:
        fails.append("modules check: " + _last(r))
    else:
        info.append(_last(r))
    r = py([os.path.join(b, "..", "meitou", "register.py"), "check"])   # decision 0020: a verdict for every mod and feature, gone through for the pinned engine
    if r.returncode != 0:
        fails.append("register check: " + _last(r))
    else:
        info.append(_last(r))
    r = py([os.path.join(b, "test_conflict.py")], cwd=b)
    out = r.stdout + r.stderr
    if "BUILD STOPPED" not in out or "EXIT 1" not in out:
        fails.append("test_conflict: an artificial stream conflict did NOT stop the build (the guard is broken)")
    if not built:
        r = py([os.path.join(b, "kmm_build.py")], cwd=b)     # dry: without --write
        rep = os.path.join(ROOT, "build", "kmm_build_report.json")
        try:
            errs = json.load(open(rep, encoding="utf-8"))["errors"]
        except Exception as e:
            errs = [f"no build report: {e}"]
        if r.returncode != 0 or errs:
            fails.append(f"kmm_build dry run: code {r.returncode}, errors={len(errs)} {errs[:3]} {_last(r)[:150]}")
    r = py([os.path.join(b, "campaign_starts.py")])   # wave 2 (18.11): every KMM campaign has a reachable start
    if r.returncode != 0:
        fails.append("campaign_starts: " + _last(r))
    else:
        info.append(_last(r))


def run(quiet=False, built=False):
    t0 = time.time()
    fails, warns, info = [], [], []
    check_env(fails, warns, info)
    files = sorted({f for g in TEST_GLOBS for f in glob.glob(os.path.join(ROOT, g))})
    h0, snap0 = tree_hash(), tree_snapshot()
    with cf.ThreadPoolExecutor(8) as tex:
        results = list(tex.map(run_test, files))
    for d in snapshot_diff(snap0, tree_snapshot())[:10]:   # T2: the test phase leaves rules/, build/, tools/streams as it found them
        fails.append("tests changed the tree: " + d)
    build_checks(fails, info, built)
    for f, rc, dt, out in results:
        if rc != 0:
            name = os.path.splitext(os.path.basename(f))[0]
            try:   # full output of a failed run - for analysing instability
                os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
                open(os.path.join(ROOT, "logs", f"verify_fail_{name}.log"), "w", encoding="utf-8").write(out)
            except OSError:
                pass
            _, rc2, _, out2 = run_test(f)   # rerun alone: passed - unstable under load (a warning), failed - a real failure
            if rc2 == 0:
                warns.append(f"unstable under parallel load: {os.path.relpath(f, ROOT)} (the rerun passed; output logs/verify_fail_{name}.log)")
            else:
                fails.append(f"test {os.path.relpath(f, ROOT)}: code {rc2} (and in the rerun); " + " | ".join(out2.strip().splitlines()[-2:])[:200])
    if tree_hash() != h0:
        fails.append("tree changed during verify (rules edited while it ran): the stamp is not written")
    if not fails:
        write_stamp(h0)   # P1: kmm_build --install copies only a tree equal to this hash
    dt = time.time() - t0
    if not quiet:
        for i in info:
            print("info:", i)
        for w in warns:
            print("WARNING:", w)
        print(f"tests: {len(files)}, time: {dt:.0f} s")
        for x in fails:
            print("REASON:", x)
        print("verify_all: " + ("FAIL (%d)" % len(fails) if fails else ("OK, warnings: %d" % len(warns) if warns else "OK")))
    return not fails, fails, warns


if __name__ == "__main__":
    if "--init-manifest" in sys.argv:
        print("manifest:", write_manifest(), "mods")
    else:
        lock_or_exit()
        sys.exit(0 if run()[0] else 1)
