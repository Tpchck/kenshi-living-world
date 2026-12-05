r"""Единый вход перед установкой (RELY): python -I -X utf8 tools\verify_all.py   (<= 2-3 мин, обычно секунды)

1. окружение: kenshi_x64.exe == откатанный 1.0.65 (rules/env_baseline.json), RE_Kenshi.dll / KenshiLib.dll на месте и совпадают с эталоном,
   KenshiLua (3817000612) на диске, md5 модов из mods.cfg против rules/installed_manifest.json (изменённые Steam-моды - предупреждение);
2. все test_*.py (build/**/_dev, KMM_Rumors/tools, tools/cpp/kmm_native, tools/conductor, tools/test) параллельно, каждый из своей папки,
   через tools/test/log_sandbox.py (logs/ теста -> своя временная папка); живые logs/ до и после прогона сверяются (рост = FAIL);
3. lua_lint; mods_cfg check; modules check (rules/modules.json); test_conflict (ДОЛЖЕН остановить сборку: «СБОРКА ОСТАНОВЛЕНА»/EXIT 1 = успех); kmm_build холостой (errors == []).
Итог последней строкой: OK / OK, предупреждений: N / FAIL (N). Код выхода 0 только при OK.
  --init-env        записать текущие хэши exe/dll как эталон rules/env_baseline.json
  --init-manifest   записать rules/installed_manifest.json по живому mods.cfg (kmm_build --install делает это сам)
Игровые папки только читаются.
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
import tempfile
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = KMM_ROOT
GAME = _kp.GAME
WORK = _kp.WORKSHOP
LUA_ID = _kp.KENSHILUA_ID
BASELINE = os.path.join(ROOT, "rules", "env_baseline.json")
MANIFEST = os.path.join(ROOT, "rules", "installed_manifest.json")
EXE_BACKUP = os.path.join(ROOT, "backup", "pre_rekenshi", "kenshi_x64.exe")
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
TEST_GLOBS = ["build/*/_dev/test_*.py", "build/KMM_Rumors/tools/test_rumors_world.py", "tools/cpp/kmm_native/test_adapter.py", "tools/cpp/kmm_native/test_salvage.py",
              "tools/conductor/test_*.py", "tools/test/test_*.py", "tools/streams/test_synergy.py",
              "tools/streams/test_build_menu.py", "tools/streams/test_culture.py", "tools/streams/test_rename_auto.py",
              "tools/streams/test_ws_scope.py", "tools/streams/test_races.py", "tools/streams/test_living.py",
              "tools/streams/test_economy.py", "tools/streams/test_elite_trophy.py"]   # T-003: Elite one gate, the test is back in the gate
NATIVE_DLL = os.path.join(ROOT, "build", "KMM_Native", "KMM_Native.dll")
NATIVE_SRC = os.path.join(ROOT, "tools", "cpp", "kmm_native", "src")


def native_stale():
    """KMM_Native.dll старше своих исходников (src/*.cpp, *.h, кроме тестов) -> текст причины, иначе None."""
    if not os.path.exists(NATIVE_DLL):
        return None
    src = [p for p in glob.glob(os.path.join(NATIVE_SRC, "*")) if p.endswith((".cpp", ".h"))
           and not os.path.basename(p).startswith(("test_", "verify_"))]
    if not src:
        return None
    newest = max(src, key=os.path.getmtime)
    if os.path.getmtime(newest) > os.path.getmtime(NATIVE_DLL) + 1:
        return (f"build/KMM_Native/KMM_Native.dll ({time.strftime('%m-%d %H:%M', time.localtime(os.path.getmtime(NATIVE_DLL)))}) "
                f"старше {os.path.basename(newest)} ({time.strftime('%m-%d %H:%M', time.localtime(os.path.getmtime(newest)))}): "
                "пересобрать tools/cpp/kmm_native/build.bat")
    return None


def _h(path, algo):
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def env_files():
    return {"kenshi_x64.exe": (os.path.join(GAME, "kenshi_x64.exe"), "sha256"),
            "RE_Kenshi.dll": (os.path.join(GAME, "RE_Kenshi.dll"), "md5"),
            "KenshiLib.dll": (os.path.join(GAME, "KenshiLib.dll"), "md5")}


def init_env():
    base = {"_doc": "Environment baseline (verify_all.py): hashes of kenshi_x64.exe (the exe of game 1.0.65 as RE_Kenshi leaves it), RE_Kenshi.dll and KenshiLib.dll. Written once per machine and after a deliberate RE_Kenshi or game update: python -I -X utf8 tools/verify_all.py --init-env",
            "game_version": "1.0.65", "files": {}}
    for k, (p, a) in env_files().items():
        base["files"][k] = {"algo": a, "hash": _h(p, a), "size": os.path.getsize(p)}
    if os.path.exists(EXE_BACKUP):
        base["backup_exe_sha256"] = _h(EXE_BACKUP, "sha256")
    json.dump(base, open(BASELINE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return base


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
    """Манифест установленного: md5 .mod каждого мода из mods.cfg. Зовётся после успешной установки."""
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
    try:   # which commit went into the game (tools/state_md.py shows it); the build manifest rewrites itself each build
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
    if not os.path.exists(BASELINE):
        fails.append("rules/env_baseline.json is missing: run `python -I -X utf8 tools/verify_all.py --init-env` once to record this machine's exe/dll hashes")
        return
    base = json.load(open(BASELINE, encoding="utf-8"))
    for k, (p, a) in env_files().items():
        if not os.path.exists(p):
            fails.append(f"нет файла {k}")
            continue
        want = base["files"].get(k)
        if not want:
            warns.append(f"{k}: в эталоне нет записи")
        elif _h(p, a) != want["hash"]:
            fails.append(f"{k}: хэш не совпал с эталоном" + (" (exe не откатан на 1.0.65 или обновился Steam-ом - запусти RE_Kenshi-установщик)" if k == "kenshi_x64.exe" else ""))
    if os.path.exists(EXE_BACKUP) and base.get("backup_exe_sha256") and _h(EXE_BACKUP, "sha256") != base["backup_exe_sha256"]:
        warns.append("backup/pre_rekenshi/kenshi_x64.exe изменился относительно эталона")
    if not os.path.exists(os.path.join(WORK, LUA_ID, "KenshiLua.mod")):
        fails.append(f"KenshiLua ({LUA_ID}) не найден на диске")
    if not os.path.exists(os.path.join(WORK, LUA_ID, "plugin", "KenshiLua.dll")):
        fails.append("KenshiLua plugin/KenshiLua.dll отсутствует")
    if not os.path.exists(MANIFEST):
        warns.append("rules/installed_manifest.json нет (появится после установки или --init-manifest)")
        return
    man = json.load(open(MANIFEST, encoding="utf-8"))["mods"]
    lines, paths = live_mods()
    changed, missing = [], []
    for n in lines:
        if n.startswith("KMM_"):
            continue   # свои собирает генератор; их ставит --install
        p = paths.get(n)
        if not p:
            missing.append(n)
            continue
        m = man.get(n)
        if m is None:
            changed.append(f"{n} (нет в манифесте)")
        elif _h(p, "md5") != m["md5"]:
            changed.append(f"{n} [{_kind(p)}]")
    info.append(f"манифест: {len(man)} модов, сверено {len(lines)}")
    if changed:
        warns.append(f"моды изменились с момента установки ({len(changed)}): " + "; ".join(changed[:15]) + (" ..." if len(changed) > 15 else ""))
    if missing:
        fails.append(f"моды из mods.cfg не найдены на диске: {missing[:10]}")


SANDBOX = os.path.join(ROOT, "tools", "test", "log_sandbox.py")   # B3 И9: тесты пишут logs/ в свою временную папку
LOGS = os.path.join(ROOT, "logs")


def sandbox_env():
    return dict(ENV, KMM_TEST_LOG_DIR=tempfile.mkdtemp(prefix="kmm_testlogs_"))


def logs_snapshot():
    """Размер и mtime живых logs/* (кроме verify_fail_*, их пишет сам verify_all)."""
    snap = {}
    for p in glob.glob(os.path.join(LOGS, "*")):
        n = os.path.basename(p)
        if os.path.isfile(p) and not n.startswith("verify_fail_"):
            st = os.stat(p)
            snap[n] = (st.st_size, st.st_mtime_ns)
    return snap


def logs_changed(before, after):
    return sorted(n for n in set(before) | set(after) if before.get(n) != after.get(n))


# whole-world stream tests: test_living takes ~240 s alone (04.12); under 8 parallel tests it passed 300 s and read as unstable
SLOW_TIMEOUT = {"test_living.py": 900}


def run_test(f):
    t = time.time()
    lim = SLOW_TIMEOUT.get(os.path.basename(f), 300)
    with tempfile.TemporaryDirectory(prefix="kmm_testlogs_", ignore_cleanup_errors=True) as d:
        try:
            p = subprocess.run([sys.executable, "-I", "-X", "utf8", SANDBOX, f], cwd=os.path.dirname(f), capture_output=True, text=True,
                               encoding="utf-8", errors="replace", env=dict(ENV, KMM_TEST_LOG_DIR=d), timeout=lim)
            return f, p.returncode, time.time() - t, p.stdout + p.stderr
        except subprocess.TimeoutExpired:
            return f, -1, time.time() - t, "таймаут %d с" % lim


def py(args, **kw):
    kw.setdefault("env", ENV)
    return subprocess.run([sys.executable, "-I", "-X", "utf8"] + args, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", **kw)


def _last(r):
    t = (r.stdout + r.stderr).strip().splitlines()
    return t[-1][:200] if t else "код %d" % r.returncode


OWNERS_FILE = os.path.join(ROOT, "rules", "engine_owners.json")
LOCK_FILE = os.path.join(LOGS, ".build.lock")
STAMP_FILE = os.path.join(LOGS, "verify_ok.json")
HASH_SKIP = {"merged_manifest.json", "installed_manifest.json"}   # rewritten by every build / install, not inputs


def _strip_lua_comments(text):
    return "\n".join(ln.split("--", 1)[0] if "--" in ln else ln for ln in text.splitlines())


def _lua_files(root):
    return sorted(glob.glob(os.path.join(root, "build", "KMM_*", "scripts", "**", "*.lua"), recursive=True))


def engine_owner_violations(root=ROOT, table_file=None):
    """G1 (lessons 30.11): the files allowed to call each engine write call, table in rules/engine_owners.json (T-004 pattern generalised).
    A call of a listed mutator in any other build/KMM_*/scripts file is a violation; edit the table and the module doc to clear it."""
    import re
    table = json.load(open(table_file or os.path.join(root, "rules", "engine_owners.json"), encoding="utf-8")).get("owners", {})
    rx = {c: re.compile(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(c)) for c in table}
    bad = []
    for f in _lua_files(root):
        try:
            txt = _strip_lua_comments(open(f, encoding="utf-8", errors="replace").read())
        except OSError:
            continue
        base = os.path.basename(f)
        for call, r in rx.items():
            if base not in table[call] and r.search(txt):
                bad.append(f"{call} in {os.path.relpath(f, root).replace(os.sep, '/')}")
    return bad


def decode_dupes(root=ROOT):
    """D2 (5d726db class): JSON is decoded once, by the memoised loader (the file that defines load_json). Returns texts for: a
    json.decode( call in any other Lua file, and a literal .json name read by a direct reader (read_file / io.open) in more than one file."""
    import re
    rx_dec = re.compile(r"json\.decode\(")
    rx_lit = re.compile(r"(?:read_file|io\.open)\(\s*[\"']([^\"']+\.json)[\"']")
    out, seen = [], {}
    for f in _lua_files(root):
        try:
            raw = open(f, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        txt = _strip_lua_comments(raw)
        base = os.path.basename(f)
        if rx_dec.search(txt) and not re.search(r"function\s+\w+\.load_json", txt):
            out.append(f"{base} calls json.decode outside the memoised loader")
        for n in set(rx_lit.findall(txt)):
            seen.setdefault(n, set()).add(base)
    out += [f"{n} is read directly by {', '.join(sorted(v))}" for n, v in sorted(seen.items()) if len(v) > 1]
    return out


def tree_hash(root=ROOT):
    """P1: hash of what verify ran on: build/KMM_*/scripts, rules/*.json and rules/streams/*.json (not the two manifests)."""
    files = glob.glob(os.path.join(root, "build", "KMM_*", "scripts", "**", "*"), recursive=True)
    files += [p for p in glob.glob(os.path.join(root, "rules", "*.json")) if os.path.basename(p) not in HASH_SKIP]
    files += glob.glob(os.path.join(root, "rules", "streams", "*.json"))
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
    """T2: content hash of rules/, tools/streams/, build/*/scripts (size+mtime for build/*/*.mod); compared after the test phase."""
    snap = {}
    for pat in ("rules/**/*", "tools/streams/**/*", "build/*/scripts/**/*", "build/*/*.mod"):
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


def ws_lua_script_count(items):
    """D1: WORLD_EVENT_STATE records (of our built mods) that carry a "run lua script" ref; each costs ~0.55 s when a character carries it at load."""
    return sum(1 for i in items if i.type_name == "WORLD_EVENT_STATE" and i.refs.get("run lua script"))


def freeze_limit(root=ROOT):
    return json.load(open(os.path.join(root, "rules", "engine_owners.json"), encoding="utf-8")).get("limits", {}).get("ws_lua_script_states")


def build_checks(fails, info, built=False, warns=None):
    """Последовательно (общий build/kmm_build_report.json): lua_lint, mods_cfg check, test_conflict, затем холостой kmm_build.
    built=True (kmm_build --install после настоящей сборки): lua_lint и холостая сборка уже прошли в ней — не повторяются."""
    b = os.path.join(ROOT, "tools", "build")
    st = native_stale()
    if st:
        fails.append("KMM_Native: " + st)
    own = engine_owner_violations()   # G1: one writer per engine mutator (rules/engine_owners.json; T-004 for setPersistentSquad)
    if own:
        fails.append("engine mutator outside its owner file (rules/engine_owners.json): " + "; ".join(own[:6]))
    if warns is not None:
        warns += ["more than one decode of a data file: " + x for x in decode_dupes()]
    if not built:
        r = py([os.path.join(b, "lua_lint.py")])
        if r.returncode != 0:
            fails.append("lua_lint: " + _last(r))
    r = py([os.path.join(ROOT, "tools", "api_audit.py")])   # вызовы API и заглушки тестов против BindingsReference
    if r.returncode != 0:
        fails.append("api_audit: " + _last(r))
    # 2026-11-13: офлайн-прогон Lua на мире из реального сейва и аудит зон мира (снимковые откаты после KMM_Fix должны быть 0)
    r = py([SANDBOX, os.path.join(ROOT, "tools", "test", "save_replay.py"), "--days", "4"], timeout=600, env=sandbox_env())
    if r.returncode != 0:
        fails.append("save_replay: " + _last(r))
    r = py([os.path.join(ROOT, "tools", "zone_audit.py")], timeout=600)
    try:
        za = json.load(open(os.path.join(ROOT, "data", "zone_audit.json"), encoding="utf-8"))
        rl = za["rollbacks_left"]; nleft = rl.get("count", 0) if isinstance(rl, dict) else (rl if isinstance(rl, int) else len(rl))
        if r.returncode not in (0, 1) or nleft:
            fails.append("zone_audit: снимковых откатов после KMM_Fix %s (код %d)" % (nleft, r.returncode))
    except Exception as e:
        fails.append("zone_audit: отчёт не прочитан: %s" % e)
    r = py([os.path.join(b, "features.py"), "check"])   # T-002: один источник выключателей, без противоречий
    if r.returncode != 0:
        fails.append("features check: " + _last(r))
    r = py([os.path.join(b, "mods_cfg.py"), "check"])
    if r.returncode != 0:
        fails.append("mods_cfg check: " + _last(r))
    r = py([os.path.join(b, "modules.py"), "check"])   # слой модулей: модуль у каждого мода, дубли ресурсов и откаты к ванили по белым спискам
    if r.returncode != 0:
        fails.append("modules check: " + _last(r))
    else:
        info.append(_last(r))
    r = py([os.path.join(b, "test_conflict.py")], cwd=b)
    out = r.stdout + r.stderr
    if "СБОРКА ОСТАНОВЛЕНА" not in out or "EXIT 1" not in out:
        fails.append("test_conflict: искусственный конфликт потоков НЕ остановил сборку (защита сломана)")
    if not built:
        r = py([os.path.join(b, "kmm_build.py")], cwd=b)     # холостой: без --write
        rep = os.path.join(ROOT, "build", "kmm_build_report.json")
        try:
            errs = json.load(open(rep, encoding="utf-8"))["errors"]
        except Exception as e:
            errs = [f"нет отчёта сборки: {e}"]
        if r.returncode != 0 or errs:
            fails.append(f"kmm_build холостой: код {r.returncode}, errors={len(errs)} {errs[:3]} {_last(r)[:150]}")
    r = py([os.path.join(b, "campaign_starts.py")])   # волна 2 (18.11): у каждой кампании KMM есть достижимый запуск
    if r.returncode != 0:
        fails.append("campaign_starts: " + _last(r))
    else:
        info.append(_last(r))


def run(quiet=False, built=False):
    t0 = time.time()
    fails, warns, info = [], [], []
    check_env(fails, warns, info)
    files = sorted({f for g in TEST_GLOBS for f in glob.glob(os.path.join(ROOT, g))})
    logs0 = logs_snapshot()
    h0, snap0 = tree_hash(), tree_snapshot()
    with cf.ThreadPoolExecutor(8) as tex:
        results = list(tex.map(run_test, files))
    for d in snapshot_diff(snap0, tree_snapshot())[:10]:   # T2: the test phase leaves rules/, build/, tools/streams as it found them
        fails.append("tests changed the tree: " + d)
    build_checks(fails, info, built, warns)
    changed = logs_changed(logs0, logs_snapshot())
    if changed:   # B3 И9: рост живого лога от тестов даёт ложные [+] в session_report
        fails.append("прогон изменил живые logs/ (тест пишет мимо песочницы или игра/другой процесс писал во время проверки): " + ", ".join(changed[:10]))
    for f, rc, dt, out in results:
        if rc != 0:
            name = os.path.splitext(os.path.basename(f))[0]
            try:   # полный вывод упавшего прогона — для разбора нестабильности
                os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
                open(os.path.join(ROOT, "logs", f"verify_fail_{name}.log"), "w", encoding="utf-8").write(out)
            except OSError:
                pass
            _, rc2, _, out2 = run_test(f)   # повтор в одиночку: прошёл — нестабилен под нагрузкой (предупреждение), нет — настоящий провал
            if rc2 == 0:
                warns.append(f"нестабилен под параллельной нагрузкой: {os.path.relpath(f, ROOT)} (повтор прошёл; вывод logs/verify_fail_{name}.log)")
            else:
                fails.append(f"тест {os.path.relpath(f, ROOT)}: код {rc2} (и в повторе); " + " | ".join(out2.strip().splitlines()[-2:])[:200])
    if tree_hash() != h0:
        fails.append("tree changed during verify (scripts or rules edited while it ran): the stamp is not written")
    if not fails:
        write_stamp(h0)   # P1: kmm_build --install copies only a tree equal to this hash
    dt = time.time() - t0
    if not quiet:
        for i in info:
            print("инфо:", i)
        for w in warns:
            print("ВНИМАНИЕ:", w)
        print(f"тестов: {len(files)}, время: {dt:.0f} с")
        for x in fails:
            print("ПРИЧИНА:", x)
        print("verify_all: " + ("FAIL (%d)" % len(fails) if fails else ("OK, предупреждений: %d" % len(warns) if warns else "OK")))
    return not fails, fails, warns


if __name__ == "__main__":
    if "--init-env" in sys.argv:
        print(json.dumps(init_env()["files"], indent=1))
    elif "--init-manifest" in sys.argv:
        print("манифест:", write_manifest(), "модов")
    else:
        lock_or_exit()
        sys.exit(0 if run()[0] else 1)
