"""Report after a game session (read only, does not launch the game): one command instead of manual analysis.
python tools\\session_report.py   -> print + logs\\session_last.txt
The report takes all runs since the previous report: each has a window, health and crash traces. Overwritten logs are taken from copies
of the plugin (logs/crash_keep/<date_time>/, logs/exit_keep/1..3/) and from the crashDump zip (kenshi.log, kenshi_info.log); what is nowhere
is called lost. The other sections are counted from the start of the first of these runs.
Sections: runs; health (logs, crashes, module disables); self-check (KMM_Probe: fail/absent, result, comparison with the previous session); module activity by debug.log/chronicle for the last session;
combat signs (combat constants and AttackSlots
of the installed build, people of the fresh save); Windows event log (driver, kenshi crashes); NPC clothing by the fresh save (save_report).
Markers: [+] confirmed, [!] BROKEN (an explicit refusal in the log), [0] lines exist but the value is 0 everywhere, [ ] no lines; ≈ - a log without
timestamps counted in full. Logs without timestamps (chronicle) are cut by size at the moment of the previous report (logs/session_offsets.json).
Bursts of >= 5 identical lines per second (offline tests) do not count. The markers are checked against the sources by tools/test/test_session_report.py.
  --since "YYYY-MM-DD HH:MM"   runs from this time (instead of "after the previous report")
  --since install             all runs after the last install (stamp rules/installed_manifest.json, otherwise a backup/releases snapshot)
The section "modules since the last install" (KMM_Gov "mod"/"why" lines from debug.log) always takes the install window.
  --no-offsets   do not write log sizes (a repeated analysis of the same session)"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import bisect
import collections
import datetime
import glob
import json
import math
import os
import re
import subprocess
import sys
import zipfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = KMM_ROOT
LOGS = os.path.join(ROOT, "logs")
GAME_DIR = _kp.GAME
LUALOG = (_kp.KENSHILUA + r"\logs\KenshiLua.log")
PY = [sys.executable, "-I", "-X", "utf8"]


def run_tool(script):
    r = subprocess.run(PY + [os.path.join(ROOT, "tools", script)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (r.stdout or "") + (r.stderr or "")


def session_start():
    """Start of the last session = the time of the first line of KenshiLua.log (the log is rewritten on every launch)."""
    try:
        first = open(LUALOG, encoding="utf-8", errors="replace").readline()
        return datetime.datetime.strptime(first[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


# --- launches (T-019): every launch since the previous report, each with its own window, health and crash evidence ----------
# one line per launch, written while the game loads the scripts; KenshiLua.log holds only the latest launch
LAUNCH_MARKS = (("deeds.log", "affectRelations hook registered"), ("rumors.log", "loaded v1:"),
                ("debug.log", "KO hold: override registered at load"))
LUA_INIT = "KenshiLua logger initialized"
LAUNCH_GAP = 60      # marks further apart than this belong to two launches; a repeated source starts a new launch too
LOAD_LIMIT = 600     # a process start at most this long before the first mark is the same launch
KEPT_NAMES = ("crash.txt", "KenshiLua.log", "kenshi.log")


def _read_lines(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().splitlines()
    except OSError:
        return None


def _first_line(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.readline().strip()
    except OSError:
        return ""


def kept_copies():
    """Copies the plugin keeps: logs/crash_keep/<YYYYMMDD_HHMMSS>/ (one folder per caught crash) and logs/exit_keep/1..3/
    (taken at game exit, 1 the newest). -> [{t, kind ("exit" | "crash"), dir, files {name: path}}], exit copies first.
    t places a copy in a launch window: the folder stamp of a crash, else the first line of its KenshiLua.log, else the
    write time of its kenshi.log (that log's first line has no date)."""
    out = []
    for kind in ("exit", "crash"):
        for d in sorted(glob.glob(os.path.join(LOGS, kind + "_keep", "*"))):
            files = {n: os.path.join(d, n) for n in KEPT_NAMES if os.path.isfile(os.path.join(d, n))}
            if not files:
                continue
            t = None
            if kind == "crash":
                try:
                    t = datetime.datetime.strptime(os.path.basename(d)[:15], "%Y%m%d_%H%M%S")
                except ValueError:
                    pass
            if t is None and "KenshiLua.log" in files:
                t = _ts(_first_line(files["KenshiLua.log"]))
            t = t or _file_time(files.get("kenshi.log") or sorted(files.values())[0])
            if t:
                out.append({"t": t, "kind": kind, "dir": d, "files": files})
    return out


def _shown(path):
    return "logs/" + os.path.relpath(path, LOGS).replace(os.sep, "/")


def launch_starts():
    """Start time of every launch the logs still show, oldest first."""
    marks = set()
    for name, sub in LAUNCH_MARKS:
        marks.update((_ts(l), name) for l in session_lines(name, None)[0] if sub in l and _ts(l))
    try:
        with open(LUALOG, encoding="utf-8", errors="replace") as f:
            marks.update((_ts(l), "KenshiLua.log") for i, l in enumerate(f) if (i == 0 or LUA_INIT in l) and _ts(l))
    except OSError:
        pass
    for c in kept_copies():   # a kept KenshiLua.log shows a launch the live logs may no longer show
        t = _ts(_first_line(c["files"]["KenshiLua.log"])) if "KenshiLua.log" in c["files"] else None
        if t:
            marks.add((t, "KenshiLua.log"))
    starts, seen, prev = [], set(), None
    for t, src in sorted(marks):
        if prev is None or src in seen or (t - prev).total_seconds() > LAUNCH_GAP:
            starts.append(t)
            seen = set()
        seen.add(src)
        prev = t
    return starts


def engine_start():
    """Process start of the launch kenshi.log holds: the time of day of its first line, dated by the file. None: no log."""
    path = os.path.join(GAME_DIR, "kenshi.log")
    try:
        mtime = datetime.datetime.fromtimestamp(os.path.getmtime(path))
        with open(path, encoding="utf-8", errors="replace") as f:
            t = datetime.datetime.combine(mtime.date(), datetime.datetime.strptime(f.readline()[:8], "%H:%M:%S").time())
    except (OSError, ValueError):
        return None
    return t - datetime.timedelta(days=1) if t > mtime else t


def launches():
    """[{n, start, next (start of the following launch or None), last (latest log line of the window), bare}], oldest first.
    kenshi.log moves the start of the latest launch back to the process start (its crash or engine logs can be older than the
    first KMM mark); a process younger than the latest mark is a launch of its own that ended before any KMM script (bare)."""
    starts = launch_starts()
    if not starts:
        return []
    bare = False
    t = engine_start()
    if t and t > starts[-1]:
        starts.append(t)
        bare = True
    elif t and (starts[-1] - t).total_seconds() <= LOAD_LIMIT and (len(starts) < 2 or t > starts[-2]):
        starts[-1] = t
    out = [{"n": i + 1, "start": t, "next": starts[i + 1] if i + 1 < len(starts) else None, "last": t, "bare": False}
           for i, t in enumerate(starts)]
    out[-1]["bare"] = bare
    for name in _kmm_logs() + ["KenshiLua.log"]:
        lines, mode = session_lines(name, starts[0])
        if mode != "ts":
            continue
        for l in lines:
            t = _ts(l)
            if t and t >= starts[0]:
                run = out[bisect.bisect_right(starts, t) - 1]
                run["last"] = max(run["last"], t)
    return out


def _file_time(path):
    """Time of the record a file holds: the stamp in its first line (crash.txt), else its modification time. None: no file."""
    try:
        mtime = datetime.datetime.fromtimestamp(os.path.getmtime(path)).replace(microsecond=0)
        if path.endswith((".txt", "KenshiLua.log")):
            with open(path, encoding="utf-8", errors="replace") as f:
                return _ts(f.readline()) or mtime
        return mtime
    except OSError:
        return None


def _place(t, run):
    """Where a record of time t stands against a launch window: "in", "earlier" or "later"."""
    if t < run["start"]:
        return "earlier"
    return "later" if run["next"] and t >= run["next"] else "in"


def dump_of(run):
    """The newest crashDump zip of the game folder when it belongs to this window, else None."""
    dumps = sorted(glob.glob(os.path.join(GAME_DIR, "crashDump*.zip")), key=os.path.getmtime)
    t = _file_time(dumps[-1]) if dumps else None
    return dumps[-1] if t and _place(t, run) == "in" else None


def _zip_lines(path, name):
    """Lines of a member of the game's crash dump zip, None when it is not there."""
    try:
        with zipfile.ZipFile(path) as z:
            member = next((m for m in z.namelist() if m.replace("\\", "/").split("/")[-1].lower() == name.lower()), None)
            return z.read(member).decode("utf-8", "replace").splitlines() if member else None
    except (OSError, zipfile.BadZipFile):
        return None


def crash_evidence(run):
    """-> lines. The plugin keeps one folder per caught crash (logs/crash_keep/). The crashDump zip of the game folder,
    logs/crash.txt and logs/crash.dmp hold one crash each: a record newer than the window means this launch's record, if
    there was one, is gone."""
    dumps = sorted(glob.glob(os.path.join(GAME_DIR, "crashDump*.zip")), key=os.path.getmtime)
    files = [("crashDump zip", dumps[-1] if dumps else None), ("logs/crash.txt", os.path.join(LOGS, "crash.txt")),
             ("logs/crash.dmp", os.path.join(LOGS, "crash.dmp"))]
    found, lost, rest = [], [], []
    kept_txt = False
    for c in kept_copies():
        if c["kind"] == "crash" and _place(c["t"], run) == "in":
            txt = c["files"].get("crash.txt")
            kept_txt = kept_txt or bool(txt)
            found.append(f"{_shown(c['dir'])}: {', '.join(sorted(c['files']))}" + (": " + _first_line(txt)[:200] if txt else ""))
    for label, path in files:
        t = _file_time(path) if path else None
        if t is None:
            rest.append(f"{label}: no file")
            continue
        where = _place(t, run)
        if where == "in":
            size = os.path.getsize(path)
            note = f"{os.path.basename(path)} {t:%Y-%m-%d %H:%M:%S}, {size} bytes" + (" (empty)" if not size else "")
            if label.endswith(".txt"):
                note += ": " + _first_line(path)[:200]
            found.append(f"{label}: {note}")
        elif where == "later" and label.endswith(".txt") and kept_txt:
            rest.append(f"{label}: overwritten later, this run's record is in the crash_keep copy")
        elif where == "later":
            lost.append(f"{label}: LOST - overwritten later ({t:%Y-%m-%d %H:%M:%S}), whether this run crashed cannot be learned from it")
        else:
            rest.append(f"{label}: not written in this window (last {t:%Y-%m-%d %H:%M:%S})")
    verdict = "CRASH" if found else "unknown (records overwritten)" if lost else "no crash records"
    return [f"crash: {verdict}"] + ["  " + x for x in found + lost + rest]


WORKER_DEAF = re.compile(r"worker thread.*(no handler|none is registered)", re.I)


def worker_deaf(lines):
    """Lines of KenshiLua.log that say an event was raised on a worker thread and no handler is registered for it."""
    return [l for l in lines if WORKER_DEAF.search(l)]


def lua_summary(lines):
    """Short reading of one KenshiLua.log."""
    err = [l for l in lines if "[ERROR]" in l or "[ERR]" in l]
    off = [l for l in lines if "disabled until restart" in l]
    out = [f"    lines {len(lines)}, errors [ERROR] {len(err)}, disables until restart {len(off)}, "
           f"warnings [WARN] {sum('[WARN]' in l for l in lines)}"]
    out += ["    ! " + l.strip()[:200] for l in (err + [x for x in off if x not in err])[:5]]
    out += ["    ERROR worker-thread event with no handler (register it with { workerThread = true }): " + l.strip()[:200] for l in worker_deaf(lines)]
    if lines:
        out.append("    last: " + lines[-1].strip()[:200])
    return out


ENGINE_CRASH = re.compile(r"access violation|unhandled|assertion|fatal|crash dump|stack trace|0xC0000|RenderingAPIException|887a000[56]|"
                          r"blitToMemory failed|purecall|device (hung|removed)", re.I)   # 30.11: a GPU hang shows only as these


def engine_summary(lines):
    """Short reading of one kenshi.log (the crash signs of tools/health.py)."""
    bad = [l for l in lines if ENGINE_CRASH.search(l)]
    out = [f"    lines {len(lines)}, up to {lines[-1][:8] if lines else '?'}, crash signs {len(bad)}"]
    return out + ["    ! " + l.strip()[:200] for l in bad[:5]]


def game_logs(run):
    """-> (the live KenshiLua.log is this launch's, lines). For each log every launch truncates: where this launch's text is
    (the live file, a copy the plugin kept, for kenshi.log also the crash dump zip) with a short reading, else lost."""
    files = [("KenshiLua.log", LUALOG, lua_summary), ("kenshi.log", os.path.join(GAME_DIR, "kenshi.log"), engine_summary),
             ("RE_Kenshi_log.txt", os.path.join(GAME_DIR, "RE_Kenshi_log.txt"), None)]
    copies = [c for c in kept_copies() if _place(c["t"], run) == "in"]
    out, lost, missing, live_lua = [], [], [], False
    for name, path, summary in files:
        t = _file_time(path)
        where = _place(t, run) if t else None
        src, lines = None, None
        if where == "in":
            live_lua = live_lua or name == "KenshiLua.log"
            if not run["next"]:   # the latest launch: tools/health.py reads the live files
                continue
            src, lines = "still held by this run (the next one did not overwrite it)", _read_lines(path)
        else:
            copy = next((c["files"][name] for c in copies if name in c["files"]), None)   # an exit copy is the whole log
            if copy:
                src, lines = "copy " + _shown(copy), _read_lines(copy)
            elif name == "kenshi.log" and dump_of(run):
                lines = _zip_lines(dump_of(run), name)
                if lines is not None:
                    src = "from " + os.path.basename(dump_of(run)) + " (kenshi_info.log is there too)"
        if src is None:
            (lost if where == "later" else missing).append(name)
            continue
        out.append(f"{name}: {src}")
        if summary and lines is not None:
            out += summary(lines)
    if lost:
        out.append("LOST (overwritten by a later run, no copy): " + ", ".join(lost)
                   + " - what was only in them is unknown for this window")
    if missing:
        out.append("not written in this window or missing: " + ", ".join(missing))
    return live_lua, out


def launch_section(run, total):
    """One launch: window, crash evidence, health."""
    t0, t1 = run["start"], run["next"]
    mins = (run["last"] - t0).total_seconds() / 60
    out = [f"--- run {run['n']}/{total}: {t0:%Y-%m-%d %H:%M:%S} .. {run['last']:%Y-%m-%d %H:%M:%S} (log lines for {mins:.0f} min"
           + (f"; next run {t1:%H:%M:%S}" if t1 else "; last run") + ") ---"]
    if run["bare"]:
        out.append("no KMM log lines: the run ended before the scripts loaded")
    out += crash_evidence(run)
    has_lua, notes = game_logs(run)
    out += notes
    if not t1:   # health.py reads whatever the truncated logs hold: that is the latest launch
        if not has_lua:
            out.append("in health below KenshiLua.log is not of this run")
        out.append(run_tool("health.py").strip())
    out += health_registry(t0, t1)
    err = [f"{f}: {l.strip()[:200]}" for f in _kmm_logs() for l in window_lines(f, t0, t1)
           if re.search(r"(?i)\berror\b|traceback|attempt to", l)]
    out.append(f"lines with errors in the KMM logs for the window: {len(err)}")
    out += ["    ! " + x for x in err[:5]]
    ps = [p for p in probe_passes() if p["t"] and p["t"] >= t0 and (not t1 or p["t"] < t1)]
    out.append("self-check for the window: " + ("; ".join(f"{p['t']:%H:%M:%S} {p['summ']}" for p in ps[-4:]) if ps else "no passes"))
    return out


def last_report_time():
    """When the previous report saved the log sizes (a run with --no-offsets leaves no mark)."""
    seen = []
    for rows in _offsets().values():
        for row in rows:
            try:
                seen.append(datetime.datetime.strptime(row[0], "%Y-%m-%d %H:%M:%S"))
            except (ValueError, TypeError, IndexError):
                pass
    return max(seen) if seen else None


def since_arg(argv):
    """--since "YYYY-MM-DD[ HH:MM[:SS]]" (or --since=...) -> datetime, None when absent; a bad value stops the run."""
    val = None
    for i, a in enumerate(argv):
        if a.startswith("--since="):
            val = a.split("=", 1)[1]
        elif a == "--since":
            val = argv[i + 1] if i + 1 < len(argv) else ""
    if val is None:
        return None
    if val.strip() == "install":
        t = installed_time()[0]
        if not t:
            sys.exit("--since install: no install time (rules/installed_manifest.json, backup/releases)")
        return t
    try:
        return datetime.datetime.fromisoformat(val.strip())
    except ValueError:
        sys.exit(f"--since: cannot parse \"{val}\", expected \"YYYY-MM-DD HH:MM\"")


def select_launches(runs, since):
    """-> (launches with anything at or after `since`, note). Without a bound, or when nothing is that new: the latest one."""
    if not runs:
        return [], "no runs found in the logs"
    if since is None:
        return runs[-1:], "no previous report: the last run is shown"
    sel = [r for r in runs if r["last"] >= since or r["start"] >= since]
    if not sel:
        return runs[-1:], f"no runs after {since:%Y-%m-%d %H:%M:%S}: the last one is shown"
    return sel, f"runs after {since:%Y-%m-%d %H:%M:%S}: {len(sel)}"


def installed_time(manifest=None, releases=None):
    """-> (time of the last install, where it was read): the stamp of rules/installed_manifest.json, else the newest
    snapshot backup/releases/<stamp>_pre_install; (None, "") when neither is there."""
    def stamp(s):
        try:
            return datetime.datetime.strptime(str(s)[:15], "%Y%m%d_%H%M%S")
        except ValueError:
            return None
    try:
        with open(manifest or INSTALLED, encoding="utf-8") as f:
            t = stamp(json.load(f).get("stamp", ""))
    except (OSError, ValueError, AttributeError):
        t = None
    if t:
        return t, "rules/installed_manifest.json"
    snaps = glob.glob(os.path.join(releases or os.path.join(ROOT, "backup", "releases"), "*_pre_install"))
    ts = [x for x in (stamp(os.path.basename(p)) for p in snaps) if x]
    return (max(ts), "backup/releases") if ts else (None, "")


# R1: KMM_Gov module summaries in debug.log; the counters live as long as the game process, so the latest line of a module in a
# launch holds that launch's totals ("mods unchanged" lines repeat nothing)
GOV_MOD = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d \[KMM_Gov\] mod (\w+): (.*)$")
GOV_WHY = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d \[KMM_Gov\] why (\w+) (.*)$")


def _mod_body(body):
    """'state, ticks .. | tries T ok K | last X | why a=1; b=2 | stats k=v' -> dict."""
    seg = body.split(" | ")
    d = {"state": seg[0].split(", ticks ")[0], "tries": None, "ok": None, "last": None, "why": {}, "stats": ""}
    for s in seg[1:]:
        m = re.match(r"tries (\d+|-) ok (\d+|-)", s)
        if m:
            d["tries"], d["ok"] = (None if v == "-" else int(v) for v in m.groups())
        elif s.startswith("last "):
            d["last"] = s[5:]
        elif s.startswith("why "):
            for item in s[4:].split("; "):
                k, sep, v = item.rpartition("=")
                if sep and v.isdigit():
                    d["why"][k] = int(v)
        elif s.startswith("stats "):
            d["stats"] = s[6:]
    return d


def module_section(starts, t0, whys=4):
    """One line per module over every launch since t0 (starts: launch start times, oldest first): attempts and successes
    added up over the launches, blocking causes, the last cause, then its latest «why» lines."""
    per, why = {}, {}
    for l in session_lines("debug.log", t0)[0]:
        m, w, t = GOV_MOD.match(l), GOV_WHY.match(l), _ts(l)
        if m:
            per.setdefault(m.group(1), {})[bisect.bisect_right(starts, t)] = _mod_body(m.group(2))
        elif w:
            rows = why.setdefault(w.group(1), [])
            if w.group(2) in rows:
                rows.remove(w.group(2))
            rows.append(w.group(2))
    if not per and not why:
        return ["no module summaries in the window (KMM_Gov writes them after 5 minutes of play and on save)"]
    out, idle = [], []
    for name in list(per) + [n for n in why if n not in per]:
        runs = [per[name][k] for k in sorted(per.get(name, {}))]
        if runs:
            total = {k: [r[k] for r in runs if r[k] is not None] for k in ("tries", "ok")}
            causes = collections.Counter()
            for r in runs:
                causes.update(r["why"])
            last = next((r["last"] for r in reversed(runs) if r["last"]), None)
            tries, ok = (sum(total[k]) if total[k] else "-" for k in ("tries", "ok"))
            if tries in (0, "-") and not causes and runs[-1]["stats"] in ("", "all 0"):
                idle.append(f"{name} [{runs[-1]['state']}]")
            else:
                line = f"{name} [{runs[-1]['state']}]: runs {len(runs)}, tries {tries}, successes {ok}"
                if last:
                    line += f"; last obstacle: {last}"
                if causes:
                    line += "; obstacles: " + ", ".join(f"{k} {v}" for k, v in causes.most_common(6))
                out.append(line)
                if runs[-1]["stats"] not in ("", "all 0"):
                    out.append("    counters of the last run: " + runs[-1]["stats"][:260])
        else:
            out.append(f"{name}: no summary, only why lines")
        out += ["    why " + x[:200] for x in why.get(name, [])[-whys:]]
    if idle:
        out.append("without tries, obstacles and counters: " + ", ".join(idle))
    return out


def activity(t0):
    out = []
    p = os.path.join(LOGS, "debug.log")
    tags = collections.Counter()
    if os.path.exists(p):
        for l in open(p, encoding="utf-8", errors="replace"):
            try:
                t = datetime.datetime.strptime(l[:19], "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
            if t0 and t < t0:
                continue
            m = re.match(r".{19} \[(\w+)\] (\w+)", l)
            if m:
                tags[m.group(1) + " " + m.group(2)] += 1
    out.append("debug.log for the session: " + (", ".join(f"{k} x{v}" for k, v in tags.most_common(14)) or "empty"))
    out += health_registry(t0)
    if os.path.exists(os.path.join(LOGS, "chronicle.log")):   # T-001 F: only this session's lines (a log without timestamps is cut by offset)
        cl, cmode = session_lines("chronicle.log", t0)
        kinds = collections.Counter(l.split("\t")[2] for l in cl if l.count("\t") >= 3)
        out.append("world chronicle for the session (event types" + (", ≈ whole file" if cmode == "approx" else "") + "): "
                   + (", ".join(f"{k} {v}" for k, v in kinds.most_common(12)) or "empty"))
    lua = "\n".join(session_lines("KenshiLua.log", t0)[0])
    out.append(f"KenshiLua: dialogue bridge lines {lua.count('DialogueScriptBridge: Triggered')}, diplomacy decisions {lua.count('[KMM_Diplo] decision')}, "
               f"errors {len(re.findall(r'(?i)\berror\b|attempt to|bad argument', lua))}")
    return out


STATE = os.path.join(ROOT, "state")
# what must appear in the logs if the module really works in the game (file, substring, meaning)
MARKERS = [
    ("debug.log", ": OFF (", "WARNING: the health registry switched a mechanic off for good (noapi/crash) - look at the line"),
    ("debug.log", "-> pause", "PAUSE: health registry - a mechanic failed, pause and retry (not forever)"),
    ("tempo.log", "PAUSED", "PAUSE: shop tempo - a step failed, registry pause"),
    ("debug.log", "recovered after", "health registry: a mechanic recovered after a pause"),
    ("debug.log", "health: ok", "health registry: KMM_Gov summary (some mechanics are not ok)"),
    ("probe.log", "PROBE summary", "self-check: a pass finished (result ok/fail/absent - section \"Self-check\")"),
    ("probe.log", "PROBE internal fail", "WARNING: the self-check module switched itself off with an error"),
    ("debug.log", "override registered at load", "defeated lies down: the core override is registered at load"),
    ("debug.log", "override calls=", "defeated lies down: how many times the core asked (calls>0 and asks>0 - the window works)", r"override calls=(\d+)"),
    ("debug.log", "dropped:", "a Traces trace cancelled: the player left the planning place"),
    ("debug.log", "hookbus day:", "Gov hook bus: a day with engine notification counters (hookbus day: name=n)"),
    ("debug.log", "herald said:", "herald: a resident told the player about a world event (ok=)"),
    ("debug.log", "PACE: player squad down", "pace: the player's squad is down - hostile encounters wait"),
    ("nemesis.log", "beaten:", "defeated: a player character went down - who won (a rival from this or not)"),
    ("nemesis.log", "-> contempt", "a rival scorned the player's weak squad without loot (left, did not attack)"),
    ("debug.log", "PROSPERITY disabled forever", "WARNING: the prosperity call crashed the game last time - disabled for good"),
    ("relicrace.log", "ruinloot probe", "ruins: a probe of moving/removing loot from crates ok/FAIL"),
    ("relicrace.log", "ruinloot moved", "ruins: seekers carried the loot out - it is with the leader (kill and take)"),
    ("relicrace.log", "ruinloot removed", "ruins: an expedition opened the ruins - the crates grow poorer"),
    ("relicrace.log", "DISABLED forever", "WARNING: ruin analysis disabled for good"),
    ("relicrace.log", "free containers", "ruins: ownerless crates at the place (0 with owned>0 - ruin analysis is empty)", r"free containers (\d+)"),
    ("debug.log", "KO hold:", "post-knockout window: the defeated does not get up (bind/search/finish)"),
    ("debug.log", "KO release:", "post-knockout window: released (asks= - frequency of the core override)", r"asks=(\d+)"),
    ("debug.log", "via=native+timer", "T-001 A: the knockout window used both the native hook and the fallback timer"),
    ("debug.log", "via=timer", "T-001 A: the knockout window holds the core fallback lever knockoutForceTimer (no hook)"),
    ("debug.log", "; clock qpc", "T-001 D: KMM_Gov measures with the plugin's QPC timer (not the 1 ms os.clock)"),
    ("debug.log", ", by data ", "T-001 E: flight by the faction's run away ratio (data)"),
    ("debug.log", "state saved ", "T-001 G: the conductor wrote the state in parts (name= must match the save folder)"),
    ("debug.log", "loaded via index (", "T-001 G: the conductor read the state from the save's parts"),
    ("debug.log", "-> match", "T-001 G: the save name at write time matched the loaded one"),
    ("debug.log", "-> lag", "WARNING: T-001 G: the save name at write time lags (SaveManager.name) - look at the name check line"),
    ("stock.log", "slow quantum", "T-001 H: a stock quantum longer than 8 ms - which pass (scan/traders/sales)"),
    ("debug.log", "shelter: ", "T-003 shelter: a squad after flight looks for a town (-> town (type, distance) = targetTown only, the package is its own; has none / failed - the reason)"),
    ("debug.log", "shelter skip: ", "T-003 shelter: skips by reason (all not a shelter template - the squad template is read wrongly)"),
    ("debug.log", "shelter walk: ", "T-003 shelter: after 60-120 s the squad walks to the town (d0 -> d1, d1 < d0) and which package is on it"),
    ("debug.log", "back on its feet", "T-016 regroup: a squad that fled is on its feet again outside combat (package at flight -> now)"),
    ("debug.log", "not seen standing within", "T-016 regroup: a squad that fled did not get up within the window (left the zone, scattered or died)"),
    ("debug.log", "native call shelter_", "T-003 shelter: the engine call is switched off by the crash guard (the last session crashed in it)"),
    ("debug.log", "native gate open", "T-003 elite: the module opened the special squads lock (the faction is rich AND the player is its enemy; one lock)"),
    ("KenshiLua.log", "DUEL offer added", "duel: a challenge line added to rival leaders"),
    ("KenshiLua.log", "DUEL start", "duel: the challenge accepted, a fight to knockout"),
    ("KenshiLua.log", "DUEL end", "duel: outcome (win/defeat/kill/timeout)"),
    ("KenshiLua.log", "DUEL clear", "duel: the temporary enmity removed"),
    ("debug.log", "PROSPERITY probe", "prosperity: a notifySquadDefeated probe ok/FAIL"),
    ("debug.log", "PROSPERITY defeated:", "prosperity: a squad's defeat lowered the faction's prosperity in the core"),
    ("debug.log", "PROSPERITY no effect", "prosperity: the core call had no effect - the calls stopped"),
    ("deeds.log", "notifyCrimeWitnessed hook registered", "witnesses: the core callback is connected"),
    ("deeds.log", "crime seen:", "witnesses: the core spotted a crime of the player"),
    ("deeds.log", "witness:", "witnesses: a deed of the player seen/unseen (no witness - no rumour and no memory)"),
    ("nemesis.log", "appraise: app=", "a rival appraised the visible strength of the player's squad -> attack/parley/withdraw"),
    ("nemesis.log", "appraise: off until restart", "WARNING: the rival's strength appraisal is off"),
    ("recruitrace.log", "merc hired", "mercenary poaching: a rival hired guards (setContractJob)"),
    ("recruitrace.log", "contract FAIL", "mercenary poaching: the contract did not take"),
    ("recruitrace.log", "disabled", "WARNING: the race-for-people lever is off"),
    ("outlaws.log", "captive scan:", "captive interception: whether isCarryingSomething is readable (how many NPCs were checked)"),
    ("outlaws.log", "captive carried", "captive interception: a hunter carries a wanted man - a rumour"),
    ("outlaws.log", "captive taken", "captive interception: the player took a captive back from a hunter"),
    ("outlaws.log", "captive watch disabled", "WARNING: captive interception switched itself off with an error"),
    ("recruitrace.log", "race start", "recruit race: a rival has set eyes on the best recruit of a bar"),
    ("recruitrace.log", "recruit taken", "recruit race: a rival took the recruit away (setFaction)"),
    ("recruitrace.log", "recruit pool full", "recruit race: the pool is full, release waits for the squad to unload"),
    ("recruitrace.log", "squad stays temporary", "recruit race: the squad did not become permanent"),
    ("recruitrace.log", "recruit cancel by player", "recruit race: the player hired first"),
    ("recruitrace.log", "setFaction FAIL", "WARNING: setFaction did not work - the race is off (state/recruitrace.off)"),
    ("debug.log", ": pkg ok", "Traces squads: a vanilla AI package is set (the core leads to the goal)"),
    ("debug.log", "engine keeps the squad off-screen", "Traces squads: a caravan/refugees became permanent (live out of sight)"),
    ("debug.log", "native error:", "WARNING: an error in the core's leading of Traces squads"),
    ("siege.log", "squads in the world ", "T-003 siege: squads of earlier days are still in the world - only the missing ones are ordered"),
    ("debug.log", "persistent FAIL cap ext", "T-003 the ext pool is full on spawn: the module's squad stayed temporary"),
    ("debug.log", "persistent FAIL cap keep", "T-003 the keep pool is full on spawn: the hero's gang stayed temporary"),
    ("debug.log", "persistent pool ", "T-003 the persistent pool is full: the module's request rejected or withdrawn, no temporary squad"),
    ("debug.log", "native release ext:", "T-003 a module squad released on expiry (temporary again)"),
    ("debug.log", "native unkeep ", "T-003 the gang outlived the hero: from the keep pool to ext (will age)"),
    ("debug.log", "reused by the engine", "T-003 the platoon key is taken by the engine for another squad: not ours, counted as a miss"),
    ("debug.log", "campaign: base outcome", "base raid: campaign outcome (repelled/sacked/unattended)"),
    ("debug.log", "-> Traces raid", "base raid: the campaign did not start - the old spawn"),
    ("stock.log", "U3 starve", "town hunger: a production building stopped (vanilla STARVED)"),
    ("stock.log", "U3 restore", "town hunger: the building works again (abundance/the player left)"),
    ("stock.log", "U3 off", "WARNING: building hunger switched itself off with an error"),
    ("stock.log", "TRADE porter carried", "T-003 a porter carried a workshop item to a shop or caravan on foot"),
    ("stock.log", "TRADE porter did not reach", "T-003 a porter did not reach the trader in time (the item stayed with him)"),
    ("debug.log", "[KMM_Town] walk ", "WARNING: the order for a porter to walk failed (the walk step is paused)"),
    ("rumors.log", "journal echo ok", "journal: the first line of the day is shown on screen too (journal echo)"),
    ("rumors.log", "journal echo FAILED", "WARNING: journal: the on-screen display failed (the channel is off)"),
    ("debug.log", "hazard cell +", "Traces: a road hazard cell added (caravan losses)"),
    ("debug.log", "caravan wait:", "Traces: a caravan waits on a dangerous road"),
    ("debug.log", "caravan escort:", "Traces: a faction sends guards beside a caravan"),
    ("debug.log", "assassin order:", "Traces: a faction ordered an assassin (whom)"),
    ("debug.log", "assassin sent:", "Traces: an assassin sent after the target"),
    ("debug.log", "PAY PROBE:", "payment dialogue script: the first call arrived (PAY PROBE)"),
    ("debug.log", "wpn probe", "Traces: a weapon read probe (what the engine returned)"),
    ("debug.log", "wpn FAIL", "WARNING: Traces: a weapon was not issued or not returned (wpn FAIL)"),
    ("deeds.log", "hook call reached Lua", "a worker-thread hook reached Lua (Deeds)"),
    ("nemesis.log", "hook call reached Lua", "a worker-thread hook reached Lua (Nemesis)"),
    ("probe.log", "r12_recruiting said", "probe R12: the hiring line was said (hiring window, the join in the save)"),
    ("probe.log", "l13_bail said", "probe L13: the bail line was said (cage window, the freed one in the save)"),
    ("veterans.log", "on: subscribed", "T-003 veterans: the module listens to the conductor's fights"),
    ("veterans.log", "gates: ", "T-003 veterans: bar locks from traces.json (gates=)", r"gates: (\d+)"),
    ("veterans.log", "settled ", "T-003 veterans: survivors of a fight settled in the town pool"),
    ("veterans.log", "gate open", "T-003 veterans: the bar lock is open - the core seats a veteran squad in the bar"),
    ("veterans.log", "gate closed", "T-003 veterans: the town pool is empty - the lock is closed"),
    ("veterans.log", "ws_set refused", "WARNING: T-003 veterans: the plugin did not accept the bar lock"),
    ("veterans.log", "disabled until restart", "WARNING: veterans switched themselves off with an error"),
    ("probe.log", "PROBE hunters_near ok", "T-003 hunting world: hunter squads (hunter package) near the player at session start", r"hunters=(\d+)"),
    ("probe.log", "PROBE shelter_town ok", "T-003 shelter: the core's town search works (FactionWarMgr:getNearestTown, town type)"),
    ("probe.log", "PROBE veterans_gate ok", "T-003 veterans: the core asks the plugin about locks (hits>0 with an open lock - the lock acts on spawn)", r"hits=(\d+)"),
    ("fates.log", "persistent key", "T-003 fates: the hero's squad became permanent (lives out of sight)"),
    ("fates.log", "NOT persistent", "WARNING: T-003 fates: the hero's squad did not become permanent (Traces refused)"),
    ("fates.log", "left the persistent registry", "T-003 fates: the core lost the hero's squad out of sight - the hero fell"),
    ("fates.log", "world changed", "fates: the world changed, live squads reset"),
    ("fates.log", "deed bounty +", "fates: a rival's deed raised his bounty"),
    ("fates.log", "justice:", "fates: a rival caught, the bounty closed"),
    ("fates.log", "memory LT_", "fates: a rival remembered the player on meeting again"),
    ("fates.log", "link waits", "WARNING: the fates link with Outlaws is not active"),
    ("fates.log", "link idle", "WARNING: the fates link with Nemesis is not active"),
    ("herds.log", "data: ", "T-003 herds: the herds.json data is loaded"),
    ("herds.log", "herd of ", "T-003 herds: a herd came out onto a route (permanent squad)"),
    ("herds.log", "hunt of ", "T-003 herds: hunters after a herd (permanent squad)"),
    ("herds.log", "pred pack ", "T-003 herds: a predator pack went on the trail against a weak NPC squad"),
    ("herds.log", "disabled until restart", "WARNING: herds switched themselves off with an error"),
    ("predators.log", "ambush ", "T-003 road predators: an ambush went against a weak NPC squad near a nest (Assault target squad)"),
    ("predators.log", "soul echo: death", "echo of the fallen: deaths accumulate at the site of a slaughter"),
    ("predators.log", "soul echo spawned", "echo of the fallen: Soulbodies came to the slaughter site at night (permanent squad)"),
    ("debug.log", "elite gate ", "T-003 elite: the player's squad grew to a rank-and-file fighter of the faction - the elite lock may open (strength, not the calendar)"),
    ("debug.log", "native ext:base_raid", "base raid by the Traces fallback path: squads are permanent (persistent), the campaign did not start"),
    ("predators.log", "hold (package ", "ambush: the squad was given its own road-holding package (replaceAIPackage, KMM hold the road)"),
    ("predators.log", "hold ok key=", "ambush: the squad holds a stretch of road with the package (confirmed after an hour of play)"),
    ("predators.log", "hold drift key=", "ambush: the squad left the stretch under the holding package - back to addOrder"),
    ("predators.log", "hold FAIL key=", "ambush: the holding package did not take - the old addOrder"),
    ("predators.log", "squadjob ok", "ambush: the squad holds a stretch of road with a core job (addSquadJob, confirmed after an hour of play)"),
    ("predators.log", "squadjob drift", "ambush: the squad left the stretch - the job does not hold, back to addOrder"),
    ("predators.log", "squadjob release", "ambush: time is up, the squad returned to its own package"),
    ("predators.log", "squadjob FAIL", "ambush: the job did not take - the old addOrder"),
    ("predators.log", "disabled until restart", "WARNING: road predators switched themselves off with an error"),
    ("debug.log", "ext:fate", "T-003 fates: Traces gave the hero's squad a vanilla package/permanence"),
    ("outlaws.log", "signed on as a mercenary captain", "T-003 fates: a wanted man signed on as a mercenary captain (a hero)"),
    ("tempo.log", "RESTOCK shift", "shops: restocking sped up/slowed by the town's wealth"),
    ("tempo.log", "RESTOCK day", "shops: the day's summary (restamped>0 - vanilla resets the timer)"),
    ("tempo.log", "DISABLED restock", "WARNING: shop restock control switched itself off with an error"),
    ("debug.log", "pool outlaws ", "T-004 registry of permanent squads: the outlaws pool (used/ceiling) changed"),
    ("outlaws.log", "world changed", "the world changed: live squads and pick-up timers reset"),
    ("debug.log", "[KMM_Gov] summary:", "load: summary of the NPC snapshot (builds/s, cost, reuse)"),
    ("debug.log", "[KMM_Gov] modules:", "load by module: average/peak ms and the throttling share"),
    ("debug.log", "set:has unavailable", "load: the snapshot check is unavailable - the one-frame rule"),
    ("debug.log", "DIPLO_COND hook live", "dialogues: the core condition intercept works (lines by world state)"),
    ("debug.log", "DIPLO_COND fallback", "dialogues: the intercept does not work - Diplo went back to tokens"),
    ("debug.log", "DIPLO_WORLD town=", "dialogues: world flags for the player's town (hunger/siege/unrest/rival)"),
    ("debug.log", "DIPLO_COND stats:", "dialogues: condition intercept counters (calls/cond6/reserved)", r"DIPLO_COND stats: calls=(\d+)"),
    ("debug.log", "DIPLO_COND asked", "dialogues: the core asked for the reserved world condition code"),
    ("debug.log", "ws bridge ok", "WS bridge: the self-check passed, KMM world states answer from the core"),
    ("debug.log", "ws bridge fail", "WS bridge is silent: the data is vanilla"),
    ("debug.log", "bridge force read ok", "WS bridge: the faction strength read sees the player's squads"),
    ("debug.log", "bridge weak ", "WS bridge: a gang weakened or recovered (its squads and marauders by the data)"),
    ("debug.log", "bridge ripple:", "WS bridge: allies of a large faction heard about the player's attack"),
    ("debug.log", "(outlaws ", "T-004 a gang/rival became a permanent squad in the shared Traces registry (outlaws pool, lives out of sight)"),
    ("debug.log", "persistent FAIL cap outlaws", "T-004 the outlaws pool is full on spawn: the squad stayed temporary"),
    ("outlaws.log", "package ok", "a vanilla AI package was set for a gang (racket/vagrants/hunt)"),
    ("outlaws.log", "package FAIL", "a vanilla AI package was not set for a gang - look for the reason"),
    ("debug.log", "pool nemesis ", "T-004 registry of permanent squads: the nemesis pool (NPC brain) changed"),
    ("nemesis.log", "package ok", "a rival got a vanilla package of hunting the player"),
    ("debug.log", "CORESYNC steps=", "the world model syncs with the core: strength/prosperity/town owners"),
    ("debug.log", "CORESYNC town owner differs", "town owner mismatch: conductor model vs the core"),
    ("debug.log", "CORESYNC disabled until restart", "WARNING: the core sync switched itself off with an error - the model lives on its own"),
    ("debug.log", "TGM write OK", "town prices: a write into the native tradeGoodsMults table worked"),
    ("debug.log", "TGM write FAIL", "town prices: the write failed - the old trader multiplier works"),
    ("debug.log", "TGM town", "town prices changed because of stock (shortage/surplus/siege)"),
    ("debug.log", "TGM persist", "town prices: whether the engine keeps them in the save"),
    ("rumors.log", "VISIBILITY day=", "rumour visibility: the share of world events that reached the player (the last line below)", r"VISIBILITY day=\d+ events=\d+ shown=(\d+) merged=\d+ pct=[\d.]+ ready=[1-9]"),
    ("rumors.log", "VISIBILITY skipped", "rumours: the world journal was never read at save (the module is off or did not start)"),
    ("rumors.log", "told event=", "T-003 rumours: a resident told of a world event (Character:say)"),
    ("rumors.log", "told list taken from the conductor state", "rumours: the told list was taken from the conductor state after load (one place of saving)"),
    ("rumors.log", "told list moved into the conductor state", "rumours: the told list of an old save was moved into the conductor state (once)"),
    ("rumors.log", "journal: addMessage ok", "rumours: what was heard is written into the management window's message journal"),
    ("rumors.log", "smalltalk town=", "rumours: town small talk on entry (a resident spoke of the place)"),
    ("rumors.log", "merge kind=", "rumours: the noise of same-kind events merged into one rumour"),
    ("rumors.log", "disabled until restart", "WARNING: rumours switched themselves off with an error"),
    ("tempo.log", "TILL town", "till: the town's wealth is counted (pop/unrest/food/siege/prosperity)"),
    ("tempo.log", "TILL poor", "till: the trader of a poor town grew poorer - the player should look for another market"),
    ("tempo.log", "TILL probe", "till: the vanilla faction prosperity was read"),
    ("tempo.log", "DISABLED till", "WARNING: the traders' till switched itself off with an error - look at tempo.log"),
    ("KenshiLua.log", "world state loaded via", "the conductor loaded the world state from the save (KC.log -> KenshiLua.log)"),
    ("KenshiLua.log", "no v1 state", "the conductor did NOT find a state in the save (the first start is normal)"),
    ("debug.log", "TGM probe", "a read of the native town price table"),
    ("debug.log", "arrival ", "arrivals into a town"),
    ("debug.log", "campaign: triggerCampaign ok", "a native faction campaign started (FactionWarMgr:triggerCampaign)"),
    ("debug.log", "campaign: triggerCampaign FAIL", "WARNING: starting a native campaign was rejected with an error"),
    ("debug.log", "RELSYNC steps=", "relations: sync of the conductor model with the core (merged - deltas from deeds merged, diverged - a mismatch)"),
    ("debug.log", "RELSYNC first merge", "relations: the first vanilla delta (a player/NPC deed) merged into the model, not overwritten"),
    ("debug.log", "RELSYNC write mismatch", "WARNING: the core holds not what was written (relation range/clamping)"),
    ("debug.log", "relsync disabled", "WARNING: relation sync with the core switched off by an error - the write is absolute, as before Q5"),
    ("siege.log", "campaign fired", "siege: a native campaign started (Q4, FactionWarMgr:triggerCampaign)"),
    ("siege.log", "campaign bound", "siege: a CampaignInstance found in activeCampaigns (Q4)"),
    ("siege.log", "outcome from campaign", "siege: the outcome from the campaign phase VICTORY/RETREATING (Q4)"),
    ("siege.log", "campaign not started", "WARNING: the siege campaign did not appear in activeCampaigns (queue/world state)"),
    ("siege.log", "fallback roll", "siege: the outcome by a roll (the campaign is unavailable; the reason is in the line)"),
    ("outlaws.log", "spawned near player", "a wanted man's gang near the player"),
    ("outlaws.log", "native bounty ok", "native bounty on a leader: the core accepted it (getTotalBounty grew)"),
    ("outlaws.log", "native bounty FAIL", "WARNING: the native bounty did not land (the call failed/no faction/the sum did not grow)"),
    ("outlaws.log", "native bounty unverified", "native bounty: the call went through, the core's sum cannot be read"),
    ("outlaws.log", "deed bus subscribed", "deed bounties: the subscription to the deed bus accepted"),
    ("outlaws.log", "deed bounty +", "deed bounties: a gang's deed raised the leader's bounty (native ok/FAIL/later)"),
    ("outlaws.log", "deed bounty disabled", "WARNING: the deed -> bounty link switched off by an error"),
    ("outlaws.log", "hunt goal HUNT_BOUNTIES ok", "hunt: the vanilla goal HUNT_BOUNTIES was given to the round-up patrol"),
    ("outlaws.log", "hunt goal HUNT_BOUNTIES FAIL", "WARNING: addGoal(HUNT_BOUNTIES) was not accepted"),
    ("outlaws.log", "outlaw_epithet", "an earned nickname"),
    ("outlaws.log", "DISABLED forever", "the native call is disabled after a crash"),
    ("debug.log", "brawl:", "NPC vs NPC brawls (who hit whom, near which town)"),
    ("chronicle.log", "\tblack_market\t", "black market deals (vassals/markets 14.11)"),
    ("nemesis.log", "nemesis_born", "nemesis: a rival of the player was born (beaten and left alive / fled / an avenger)"),
    ("nemesis.log", "said:", "nemesis: a leader said a line to the player on meeting"),
    ("nemesis.log", "nemesis_dead", "nemesis: the rival died"),
    ("nemesis.log", "debt hooks registered", "debtors: the first aid/lockpick/shackle callbacks were accepted by the core"),
    ("nemesis.log", "debt_made", "debtors: the player healed or freed an NPC - a debt recorded"),
    ("nemesis.log", "debt_repaid", "debtors: a debtor came to help in a fight"),
    ("nemesis.log", "debt_word", "debtors: the debt was repaid with a good word (faction relation)"),
    ("nemesis.log", "nemesis_hunter:", "hunters: a named hunter got on the player's trail"),
    ("nemesis.log", "nemesis_hunter_beaten", "hunters: the player knocked a hunter down and left him alive"),
    ("nemesis.log", "nemesis_hunter_dead", "hunters: the hunter was killed, the warrant passes to a successor"),
    ("nemesis.log", "leader_fell:", "leaders: the player killed/shackled a town leader - a succession crisis in the world model"),
    ("nemesis.log", "banter:", "squad: a squad member commented on the player's deed"),
    ("nemesis.log", "ambient_", "squad: a line about the fight place / hunger / empty shelves / siege"),
    ("nemesis.log", "ambient disabled", "WARNING: the squad's world lines switched off by an error"),
    ("nemesis.log", "chronicle:", "chronicle: a major world event is written into the message journal (management window)"),
    ("nemesis.log", "ambient_scar:", "scars: a squad member remembered the place where he lay unconscious"),
    ("nemesis.log", "scars disabled", "WARNING: squad scars switched off by an error"),
    ("nemesis.log", "chronicle disabled", "WARNING: the journal chronicle is off (addMessage did not work)"),
    ("nemesis.log", "town_greet:", "the town greets: an owner's resident spoke of how things stand / the attitude to the player"),
    ("nemesis.log", "shop_talk:", "a trader spoke of the market (siege, shortage, prices) on opening trade"),
    ("nemesis.log", "greet disabled", "WARNING: \"the town greets\" switched off by an error"),
    ("nemesis.log", "hook trade disabled", "WARNING: the trade window hook switched off by an error"),
    ("nemesis.log", "captive:", "captives: the player shackled an NPC (the shackle callback worked)"),
    ("nemesis.log", "town_talk:", "the town remembers: a townsman spoke to the player about his deed nearby"),
    ("nemesis.log", "nemesis_rescue", "they come for their own: the captive's faction sent a squad to the player"),
    ("nemesis.log", "nemesis_title", "nickname: the world began to call the player by his deeds"),
    ("nemesis.log", "nemesis_warlord:", "warlord: a rival spared three times raised a dormant faction"),
    ("nemesis.log", "nemesis_company", "mercenary rivals: a company appeared / intercepted a bounty"),
    ("nemesis.log", "disabled until restart", "WARNING: a nemesis module/callback switched off because of an error - look at the line in nemesis.log"),
    ("nemesis.log", "remember: no native", "WARNING: rival memory is off - the KMM_Native plugin has no remember_lt"),
    ("nemesis.log", "remember: LT_", "core memory: a rival remembered the player (an LT tag through the plugin; failed - look at the reason)"),
    ("nemesis.log", "chronicle: addMessage ok", "chronicle: the line reached the message tab of the management window"),
    ("nemesis.log", "deeds: subscribed", "core deeds: nemesis is subscribed to the deed bus (KMM_Deeds)"),
    ("nemesis.log", "deed_owed:", "core deeds: a faction helped the player - the player owes (helper memory LT_FRIENDLY_AQUAINTANCE)"),
    ("nemesis.log", "aid_said:", "core deeds: the helper said a line to the player about the debt"),
    ("nemesis.log", "deed_town:", "the town remembers: a player deed against/for the town owner recorded (greet/town_talk will say it)"),
    ("nemesis.log", "deed_ingrate:", "core deeds: the player struck a faction he owed - ingratitude"),
    ("nemesis.log", "said_ev:", "vanilla line: sendDialogEvent worked instead of our line"),
    ("nemesis.log", "not answered by dialogue package", "vanilla line: the NPC's package has no line for the occasion - ours was said"),
    ("nemesis.log", "vanilla_ev failed", "WARNING: sendDialogEvent fails - the lines go as our own strings"),
    ("nemesis.log", "deeds disabled", "WARNING: the core deeds consumer in nemesis switched off by an error"),
    ("nemesis.log", "nemesis_npc_named", "NPC brain: an NPC got a nickname for victories over NPCs of other factions"),
    ("nemesis.log", "nemesis_npc_rise", "NPC brain: a famous NPC rose in rank (permanent squad / legend)"),
    ("nemesis.log", "nemesis_npc_fell", "NPC brain: a famous NPC fell, the glory went to the victor"),
    ("nemesis.log", "npc persistent ok", "NPC brain: the famous NPC's squad became a permanent engine squad"),
    ("nemesis.log", "npc bounty", "NPC brain: a bandit got a vanilla bounty for killed lawmen"),
    ("deeds.log", "affectRelations hook registered", "deeds: the FactionRelations::affectRelations callback was accepted by the core"),
    ("deeds.log", "bridge ripple calls are not deeds", "deeds: a KMM_Bridge relation wave was skipped, not counted against the player"),
    ("deeds.log", "first callback:", "deeds: the core called the callback (the line: event code, who > whom - check the a/b direction)"),
    ("deeds.log", "deed:", "deeds: a deed event went onto the conductor bus (who killed/captured/saved whom)"),
    ("deeds.log", "deed: captured npc ", "T-003 hunting world: NPCs took people of another faction captive (NPC vs NPC, not the player)"),
    ("deeds.log", "disabled until restart", "WARNING: the deed bus (or its callback) switched off by an error - look at deeds.log"),
    ("debug.log", "cohab floor ", "T-007 town neighbours: a daily relation floor >= 0 (cohab floor N pairs)"),
    ("debug.log", "tribes: ", "T-012 cannibal tribes: dynamics of relations/captures/chief death"),
    ("siege.log", "phase=", "T-013 siege: a siege phase transition (camp/press/storm/lift)"),
    ("debug.log", "off-world template keeps to remote zones", "T-013 off-world squad: neither goes nor is born within the walls of a civilian town"),
    ("debug.log", "gear by place: ", "T-013 gear by place: the squad template trimmed to the town's ceiling"),
]


TS = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")
OFFSETS = os.path.join(LOGS, "session_offsets.json")   # log sizes at the moment of previous reports: the session start for logs without timestamps
SPIKE = 5    # >= 5 identical lines in one second (tests gave batches of 5 and 26) - an offline test burst (B3 I9), does not count
FAIL_RX = re.compile(r"disabled until restart|DISABLED|unavailable|off until restart|FAIL\b|: OFF \(|failed, retry in|PAUSED\b")
# KMM_Gov health registry (2026-11-16): failure -> pause and retry instead of "disabled until restart"; forever - only OFF (noapi/crash).
# BROKEN: the old "disabled until restart" (a module without Gov) and "[KMM_Gov] health <key>: OFF (<reason>)".
# PAUSE: "<name> failed, retry in N s: <err>" (modules), "[KMM_Gov] health <key>: fail #n -> pause N s", "PAUSED <name> N s" (tempo.log).
# RECOVERED: "[KMM_Gov] health <key>: recovered after n fails".
REG_OFF = re.compile(r"disabled until restart|\bhealth (\S+): OFF \(")
REG_PAUSE = re.compile(r"\bhealth (\S+): fail #\d+ -> pause|(?:\] |^)([^\]]*?) failed, retry in \d+|\bPAUSED (\S+) \d+ s")
REG_RECOVER = re.compile(r"\bhealth (\S+): recovered after (\d+) fails")
REG_SUMMARY = "[KMM_Gov] health: "
_CACHE = {}


def log_path(name):
    """KenshiLua.log lies in the KenshiLua folder (3817000612/logs), the others - in C:\\KenshiModMap\\logs."""
    return LUALOG if name == "KenshiLua.log" else os.path.join(LOGS, name)


def _ts(l):
    try:
        return datetime.datetime.strptime(l[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _offsets():
    try:
        return json.load(open(OFFSETS, encoding="utf-8"))
    except Exception:
        return {}


def session_lines(name, t0):
    """(session lines, mode). Modes: ts - by timestamps; offset - a log without timestamps, from the size at the moment of the previous report (up to t0);
    approx - a log without timestamps, changed during the session, no exact start: the whole file (counted with "≈"); old - unchanged since the session start; none - no file.
    Bursts (>= SPIKE identical lines in one second) are thrown out, their count goes to _CACHE[(name, 'spikes')]."""
    key = (name, t0)
    if key in _CACHE:
        return _CACHE[key]
    path = log_path(name)
    try:
        raw = open(path, "rb").read()
        mtime = datetime.datetime.fromtimestamp(os.path.getmtime(path))
    except OSError:
        _CACHE[key] = ([], "none")
        return _CACHE[key]
    text = raw.decode("utf-8", "replace")
    lines = text.splitlines()
    stamped = sum(1 for l in lines[:400] if TS.match(l))
    if stamped * 2 >= min(len(lines), 400) and stamped:
        out, cur = [], None
        for l in lines:
            t = _ts(l) if TS.match(l) else None
            if t:
                cur = t
            if cur and (not t0 or cur >= t0):   # lines without a stamp (continuations) go with the last stamp
                out.append(l.rstrip())
        groups = collections.Counter(l[:19] + "|" + l[19:].strip() for l in out if TS.match(l))
        spikes = {k for k, v in groups.items() if v >= SPIKE} if name != "KenshiLua.log" else set()   # tests do not write KenshiLua.log
        if spikes:
            out = [l for l in out if not (TS.match(l) and l[:19] + "|" + l[19:].strip() in spikes)]
        _CACHE[(name, "spikes")] = sum(groups[k] for k in spikes)
        _CACHE[key] = (out, "ts")
        return _CACHE[key]
    if t0 and mtime < t0:
        _CACHE[key] = ([], "old")
        return _CACHE[key]
    hist = _offsets().get(name, [])
    best = None
    for when, size in hist:
        try:
            w = datetime.datetime.strptime(when, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        if t0 and w < t0 and size <= len(raw) and (best is None or w > best[0]):
            best = (w, size)
    if best:
        _CACHE[key] = ([l.rstrip() for l in raw[best[1]:].decode("utf-8", "replace").splitlines()], "offset")
    else:
        _CACHE[key] = ([l.rstrip() for l in lines], "approx")
    return _CACHE[key]


def window_lines(name, t0, t1):
    """Log lines with timestamps in the window [t0, t1); a log without timestamps cannot be laid into a window -> []."""
    lines, mode = session_lines(name, t0)
    if mode != "ts":
        return []
    out, cur = [], None
    for l in lines:
        cur = _ts(l) or cur
        if not (t1 and cur and cur >= t1):
            out.append(l)
    return out


def _kmm_logs():
    """Names of KMM logs in logs/ (without service ones)."""
    try:
        return sorted(f for f in os.listdir(LOGS) if f.endswith(".log") and not f.startswith(("_", "verify_fail_", "install")))
    except OSError:
        return []


def since(path, t0):
    """Compatibility: session lines of a log by path."""
    return session_lines(os.path.basename(path) if os.path.dirname(path) != os.path.dirname(LUALOG) else "KenshiLua.log", t0)[0]


def save_offsets():
    """Remember the sizes of logs without timestamps (taken by the next report as the start of a new session); the last 6 records are kept."""
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data = _offsets()
    for f in sorted(os.listdir(LOGS)):
        if f.endswith(".log") and not f.startswith(("_", "verify_fail_", "install")):
            try:
                data.setdefault(f, []).append([now, os.path.getsize(os.path.join(LOGS, f))])
                data[f] = data[f][-6:]
            except OSError:
                pass
    try:
        json.dump(data, open(OFFSETS, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    except OSError:
        pass


def marker_status(m, t0):
    """(icon, count, explanation). [+] confirmed, [!] BROKEN (an explicit refusal in the log), [0] lines exist but the value is 0 everywhere,
    [ ] no lines. ≈ - a log without timestamps: the whole file counted."""
    f, sub, what = m[:3]
    val = m[3] if len(m) > 3 else None
    ls, mode = session_lines(f, t0)
    hits = [l for l in ls if sub in l]
    n = len(hits)
    approx = "≈" if mode == "approx" else ""
    fail = "WARNING" in what or bool(FAIL_RX.search(sub))
    if not n:
        return " ", f"{approx}0", ""
    if what.startswith("PAUSE"):   # a failure with a retry (KMM_Gov registry): not BROKEN, separate
        return "~", f"{approx}{n}", " (failure -> pause and retry: " + hits[-1][-140:].strip() + ")"
    if fail:
        return "!", f"{approx}{n}", " BROKEN: " + hits[-1][-160:].strip()
    if val:
        vals = [int(x) for l in hits for x in re.findall(val, l) if x.isdigit()]
        if vals and max(vals) == 0:
            return "0", f"{approx}{n}", " (0 everywhere - there was a reason, no effect)"
    return "+", f"{approx}{n}", ""


def _reg_key(m):
    return re.sub(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} ", "", next((g for g in m.groups() if g), "?")).strip()[-60:]


def health_registry(t0, t1=None):
    """Mechanic failures per session over all KMM logs: BROKEN (OFF / until restart), PAUSE (a failure with a retry), RECOVERED.
    t1: the end of the window (only lines with timestamps before it)."""
    off, pause, rec, summ = [], {}, {}, None
    for f in _kmm_logs():
        for l in (window_lines(f, t0, t1) if t1 else session_lines(f, t0)[0]):
            if REG_SUMMARY in l:
                summ = l.strip()
                continue
            if REG_OFF.search(l):
                off.append(f"{f}: {l.strip()[:200]}")
                continue
            m = REG_RECOVER.search(l)
            if m:
                k = _reg_key(m)
                rec[k] = (rec.get(k, (0, ""))[0] + 1, l.strip())
                continue
            m = REG_PAUSE.search(l)
            if m:
                k = f"{f}:{_reg_key(m)}"
                pause[k] = (pause.get(k, (0, ""))[0] + 1, l.strip())
    out = [f"health registry: BROKEN {len(off)}, paused {len(pause)} mechanics (failures {sum(v[0] for v in pause.values())}), "
           f"recoveries {sum(v[0] for v in rec.values())}"]
    out += ["  BROKEN: " + x for x in off[:12]]
    out += [f"  PAUSE {k} x{n}: {l[-170:]}" for k, (n, l) in sorted(pause.items())[:15]]
    out += [f"  RECOVERED {k} x{n}" for k, (n, _) in sorted(rec.items())]
    if summ:
        out.append("  last registry summary: " + summ[:220])
    return out


def modules(t0):
    """Per KMM log: session lines, self-disables, errors, the last line; work markers; the crash guard of state/."""
    out = []
    names = _kmm_logs()
    silent, spikes = [], []
    for f in names:
        ls, mode = session_lines(f, t0)
        if _CACHE.get((f, "spikes")):
            spikes.append(f"{f} {_CACHE[(f, 'spikes')]}")
        if not ls:
            silent.append(f + (" (no timestamps, unchanged since the session start)" if mode == "old" else ""))
            continue
        cut = 20 if mode == "ts" else 0
        off = [l for l in ls if FAIL_RX.search(l) and not re.search(r"\bok\b", l)]
        err = [l for l in ls if re.search(r"(?i)\berror\b|traceback|attempt to", l)]
        tag = {"ts": "", "offset": " (no timestamps: since the previous report)", "approx": " (no timestamps: ≈ the whole file, the session start is unknown)"}[mode]
        out.append(f"{f}: {len(ls)} lines{tag}" + (f", FAILURES/DISABLES {len(off)}" if off else "") + (f", errors {len(err)}" if err else ""))
        for l in (off + err)[:3]:
            out.append("    ! " + l[cut:cut + 200])
        out.append("    last: " + ls[-1][cut:cut + 180])
    if silent:
        out.append("silent during the session: " + ", ".join(silent))
    if spikes:
        out.append("bursts thrown out (>= %d identical lines per second, looks like offline tests): %s" % (SPIKE, ", ".join(spikes)))
    broken = []
    for m in MARKERS:
        st, n, note = marker_status(m, t0)
        out.append(f"  [{st}] {m[2]}: {n}{note}")
        if st in ("!", "0"):
            broken.append(f"  [{st}] {m[0]}: {m[2]}{note}")
    vis = [l for l in session_lines("rumors.log", t0)[0] if "VISIBILITY day=" in l]
    if vis:
        mv = re.search(r"events=(\d+) shown=(\d+) merged=(\d+) pct=([\d.]+).*?types=(\S*)", vis[-1])
        if mv:
            out.append(f"rumour visibility (the last VISIBILITY): events {mv.group(1)}, reached {mv.group(2)} ({mv.group(4)}%), merged {mv.group(3)}; types={mv.group(5)[:200]}")
    if broken:
        out.insert(0, "BROKEN / NO EFFECT (%d):" % len(broken))
        for i, b in enumerate(broken):
            out.insert(1 + i, b)
    offs = sorted(glob.glob(os.path.join(STATE, "probe_*.off")))
    locks = sorted(glob.glob(os.path.join(STATE, "probe_*.lock")))
    out.append("crash guard: " + ("clean" if not (offs or locks) else ""))
    for p in offs:
        out.append("  DISABLED for good: " + os.path.basename(p) + " (" + open(p, encoding="utf-8", errors="replace").read()[:80] + ")")
    for p in locks:
        out.append("  lock HANGS (the game crashed during this call?): " + os.path.basename(p))
    return out


PROBE_LINE = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) PROBE (\S+) (ok|fail|absent|off) ?(.*)$")
PROBE_SUMM = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) PROBE summary ok=(\d+) fail=(\d+) absent=(\d+) pass=(\d+)(.*)$")


def probe_passes():
    """logs/probe.log (KMM_Probe) -> passes in order: {t, pass, res: {name: (status, value)}, summ, done}.
    A pass = probe lines up to its own summary line; an unfinished tail (the game closed/crashed in the middle of a pass) - done=False."""
    out, cur = [], {}
    try:
        lines = open(log_path("probe.log"), encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return []
    for l in lines:
        ms = PROBE_SUMM.match(l)
        if ms:
            out.append({"t": _ts(ms.group(1)), "pass": int(ms.group(5)), "res": cur, "done": True,
                        "summ": f"ok={ms.group(2)} fail={ms.group(3)} absent={ms.group(4)} pass={ms.group(5)}{ms.group(6)}"})
            cur = {}
            continue
        m = PROBE_LINE.match(l)
        if m:
            cur[m.group(2)] = (m.group(3), m.group(4).strip(), _ts(m.group(1)))
    if cur:
        t = max(v[2] for v in cur.values() if v[2]) if any(v[2] for v in cur.values()) else None
        out.append({"t": t, "pass": 0, "res": cur, "done": False, "summ": "unfinished"})
    return out


def _probe_merge(ps):
    """The last status of each probe over passes (pass 2 refines pass 1)."""
    res = {}
    for p in ps:
        for k, v in p["res"].items():
            res[k] = v
    return res


def probe_section(t0):
    """Section "Self-check": the result by session probes, fail and absent with a reason, comparison with the previous session."""
    ps = probe_passes()
    if not ps:
        return ["no probe.log: the self-check did not work (KMM_Probe is not installed or the game did not reach the world)"]
    if t0:
        cur = [p for p in ps if p["t"] and p["t"] >= t0]
        before = [p for p in ps if p["t"] and p["t"] < t0]
    else:   # no KenshiLua.log: the current session is from the last pass 1
        starts = [i for i, p in enumerate(ps) if p["pass"] == 1]
        i0 = starts[-1] if starts else 0
        cur, before = ps[i0:], ps[:i0]
    starts = [i for i, p in enumerate(before) if p["pass"] == 1]
    prev = before[starts[-1]:] if starts else before
    if not cur:
        return ["no self-check lines for the session (the session is shorter than start_s ~20 s after the characters appear, or the game crashed before the pass)"]
    res = _probe_merge(cur)
    n = {s: sorted(k for k, v in res.items() if v[0] == s) for s in ("ok", "fail", "absent", "off")}
    out = [f"result: ok={len(n['ok'])} fail={len(n['fail'])} absent={len(n['absent'])} off={len(n['off'])} (probes {len(res)}, passes {len(cur)}: "
           + "; ".join(f"{p['t'].strftime('%H:%M:%S') if p['t'] else '?'} {p['summ']}" for p in cur) + ")"]
    for k in n["fail"]:
        out.append(f"  [!] FAIL {k}: {res[k][1][:200]}")
    for k in n["absent"]:
        out.append(f"  [?] absent {k}: {res[k][1][:160]}")
    if n["off"]:
        out.append("  switched off by config (runtime_off): " + ", ".join(n["off"]))
    if prev:
        pr = _probe_merge(prev)
        broke = sorted(k for k, v in res.items() if k in pr and pr[k][0] == "ok" and v[0] not in ("ok", "off"))
        fixed = sorted(k for k, v in res.items() if k in pr and pr[k][0] != "ok" and v[0] == "ok")
        new = sorted(k for k in res if k not in pr)
        gone = sorted(k for k in pr if k not in res)
        t = prev[0]["t"].strftime("%Y-%m-%d %H:%M") if prev[0]["t"] else "?"
        out.append(f"comparison with the previous session ({t}): broke {len(broke)}, fixed {len(fixed)}, unchanged {len(res) - len(broke) - len(fixed) - len(new)}")
        for k in broke:
            out.append(f"  BROKE {k}: was ok ({pr[k][1][:70]}) -> {res[k][0]} {res[k][1][:110]}")
        for k in fixed:
            out.append(f"  FIXED {k}: was {pr[k][0]} ({pr[k][1][:70]}) -> ok {res[k][1][:90]}")
        if new:
            out.append("  new probes: " + ", ".join(new))
        if gone:
            out.append("  vanished from the log: " + ", ".join(gone))
    else:
        out.append("comparison with the previous session: no previous self-check in probe.log")
    offs = sorted(glob.glob(os.path.join(STATE, "probe_kmmprobe_*.off")))
    if offs:
        out.append("probes switched off by the crash guard for good (delete the file to enable): " + ", ".join(os.path.basename(p) for p in offs))
    return out


def driver_events(t0):
    """Video driver resets and Kenshi application crashes from the Windows log since t0 (the old mem.csv was not written since 13.11)."""
    since_t = (t0 or datetime.datetime.now() - datetime.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S")
    ps = ("$ErrorActionPreference='Stop'; $s=[datetime]'%s'; "
          "$e=@(Get-WinEvent -FilterHashtable @{LogName='System';StartTime=$s} -ErrorAction SilentlyContinue | "
          "Where-Object { $_.ProviderName -in 'Display','nvlddmkm','amdkmdag','amdwddmg','igfx' -or ($_.ProviderName -eq 'Microsoft-Windows-DxgKrnl' -and $_.Id -in 141,117) }); "
          "$e+=@(Get-WinEvent -FilterHashtable @{LogName='Application';StartTime=$s;Id=1000,1001} -ErrorAction SilentlyContinue | "
          "Where-Object { $_.Message -match 'kenshi' }); "
          "$e | Sort-Object TimeCreated | ForEach-Object { '{0:HH:mm:ss} {1} {2}' -f $_.TimeCreated,$_.ProviderName,$_.Id }" % since_t)
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True, timeout=60)
    except Exception as e:   # noqa: BLE001
        return [f"driver resets: the log was not read ({type(e).__name__})"]
    rows = [l.strip() for l in r.stdout.splitlines() if l.strip()]
    if r.returncode != 0 and not rows:
        return ["driver resets: the log was not read"]
    if not rows:
        return ["video driver resets and kenshi crashes in the Windows log: none"]
    return [f"Windows log (driver, kenshi crashes), {len(rows)} events:"] + ["  " + l for l in rows[:12]]


# --- campaign and build protections (27.11): the save vault, foreign mod drift, health ----------------------------------------
WORKSHOP = _kp.WORKSHOP
INSTALLED = os.path.join(ROOT, "rules", "installed_manifest.json")
MERGED = os.path.join(ROOT, "rules", "merged_manifest.json")
MOD_STAT = os.path.join(LOGS, "mod_stat.json")     # path -> [size, mtime_ns, md5]: when size and mtime are the same, md5 is not counted
TREND = os.path.join(LOGS, "trend.tsv")
TREND_HEAD = "date\tcampaign\tsave_bytes\tzone_files\tstate_bytes"


def vault_section():
    """A copy of the fresh campaign in backup/saves (tag session) at the start of the analysis; an error is printed, the analysis goes on."""
    import contextlib
    import io
    buf = io.StringIO()
    try:
        import release
        with contextlib.redirect_stdout(buf):
            release.vault()
    except Exception as e:   # noqa: BLE001
        buf.write(f"WARNING: campaign vault not copied ({type(e).__name__}: {e})\n")
    return [l for l in buf.getvalue().splitlines() if l.strip()]


def mod_sources(installed=None, merged=None, work=None):
    """-> [(name, path, expected md5)] of the Workshop mods the build is made of: installed_manifest (src workshop:ID)
    and merged_manifest (sources with paths)."""
    out, seen = [], set()
    try:
        for n, v in json.load(open(installed or INSTALLED, encoding="utf-8")).get("mods", {}).items():
            if str(v.get("src", "")).startswith("workshop:"):
                out.append((n, os.path.join(work or WORKSHOP, v["src"].split(":", 1)[1], n), v.get("md5")))
    except (OSError, ValueError):
        pass
    try:
        for v in json.load(open(merged or MERGED, encoding="utf-8")).get("sources", []):
            out.append((v.get("name") or os.path.basename(v.get("path", "")), v.get("path", ""), v.get("md5")))
    except (OSError, ValueError):
        pass
    res = []
    for n, p, m in out:
        k = (os.path.normcase(os.path.normpath(p)), m)
        if p and m and k not in seen:
            seen.add(k)
            res.append((n, p, m))
    return res


def _md5(path):
    import hashlib
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def foreign_mods_changed(sources=None, stat_path=None):
    """Foreign mods are checked against the install md5: size and mtime as last time -> the previous md5 without reading the file, otherwise md5
    again. Foreign files are only read. -> one line."""
    sources = mod_sources() if sources is None else sources
    stat_path = stat_path or MOD_STAT
    if not sources:
        return "foreign mods: the install manifests were not read, the check is impossible"
    try:
        cache = json.load(open(stat_path, encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    changed, missing = [], []
    for n, p, want in sources:
        try:
            st = os.stat(p)
            c = cache.get(p)
            if c and c[0] == st.st_size and c[1] == st.st_mtime_ns:
                got = c[2]
            else:
                got = _md5(p)
                cache[p] = [st.st_size, st.st_mtime_ns, got]
        except OSError:
            missing.append(n)
            continue
        if got != want:
            changed.append(n)
    try:
        json.dump(cache, open(stat_path, "w", encoding="utf-8"))
    except OSError:
        pass
    bits = []
    if changed:
        bits.append(f"foreign mods changed since the install: {len(changed)} ({', '.join(changed[:10])}{', ...' if len(changed) > 10 else ''})")
    else:
        bits.append(f"foreign mods: unchanged (checked {len(sources) - len(missing)})")
    if missing:
        bits.append(f"source unavailable: {len(missing)} ({', '.join(missing[:5])}{', ...' if len(missing) > 5 else ''})")
    return "; ".join(bits)


def _tree(path):
    """-> (bytes, files) of a folder; unreadable ones are skipped."""
    size = files = 0
    for d, _, fs in os.walk(path):
        for f in fs:
            try:
                size += os.path.getsize(os.path.join(d, f))
                files += 1
            except OSError:
                pass
    return size, files


def _conductor_bytes(path=None):
    """Size of the conductor state from the last line 'state saved ... bytes=N' of debug.log (the tail of the file is read)."""
    path = path or os.path.join(LOGS, "debug.log")
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 4_000_000))
            tail = f.read().decode("utf-8", "replace")
    except OSError:
        return None
    hits = re.findall(r"state saved .*? bytes=(\d+)", tail)
    return int(hits[-1]) if hits else None


def _latest_in(root):
    best, when = None, -1.0
    for d in os.listdir(root) if os.path.isdir(root) else []:
        q = os.path.join(root, d, "quick.save")
        if "kmm" not in d.lower() and os.path.isfile(q) and os.path.getmtime(q) > when:
            best, when = d, os.path.getmtime(q)
    return best


def trend_row(save_root=None, debug_log=None, now=None):
    """-> {date, campaign, save_bytes, zone_files, state_bytes} | None (no campaign)."""
    if save_root is None:
        import release
        save_root = release.SAVES
    name = _latest_in(save_root)
    if not name:
        return None
    size, _ = _tree(os.path.join(save_root, name))
    zones = 0
    zdir = os.path.join(save_root, name, "zone")
    if os.path.isdir(zdir):
        zones = sum(1 for f in os.listdir(zdir) if os.path.isfile(os.path.join(zdir, f)))
    return {"date": (now or datetime.datetime.now()).strftime("%Y-%m-%d %H:%M"), "campaign": name, "save_bytes": size,
            "zone_files": zones, "state_bytes": _conductor_bytes(debug_log)}


def trend_update(row, path=None, write=True):
    """Appends a line to logs/trend.tsv (write=False - comparison only). -> the previous line of the same campaign | None."""
    path = path or TREND
    prev = None
    try:
        for l in open(path, encoding="utf-8").read().splitlines()[1:]:
            c = l.split("\t")
            if len(c) >= 5 and c[1] == row["campaign"]:
                prev = {"date": c[0], "save_bytes": int(c[2]), "zone_files": int(c[3]), "state_bytes": int(c[4]) if c[4].isdigit() else None}
    except (OSError, ValueError):
        pass
    if write:
        try:
            new = not os.path.isfile(path)
            with open(path, "a", encoding="utf-8", newline="\n") as f:
                if new:
                    f.write(TREND_HEAD + "\n")
                f.write("\t".join("-" if row[k] is None else str(row[k]) for k in ("date", "campaign", "save_bytes", "zone_files", "state_bytes")) + "\n")
        except OSError:
            pass
    return prev


def _delta(now, before, unit=1, suffix=""):
    if now is None or before is None:
        return "?"
    d = (now - before) / unit
    return f"{d:+.1f}{suffix}" if unit != 1 else f"{int(d):+d}{suffix}"


def health_section(drv_lines, write=True, dumps_dir=None, save_root=None, trend_path=None):
    """Health in two lines: crashes (the game's crashDump, the plugin's crash_keep), driver resets, save growth between analyses."""
    dumps = sorted(glob.glob(os.path.join(dumps_dir or GAME_DIR, "crashDump*.zip")), key=os.path.getmtime)
    keeps = sorted(glob.glob(os.path.join(LOGS, "crash_keep", "*")))
    last_d = datetime.datetime.fromtimestamp(os.path.getmtime(dumps[-1])).strftime("%Y-%m-%d %H:%M") if dumps else "-"
    last_k = os.path.basename(keeps[-1])[:15] if keeps else "-"
    first = drv_lines[0] if drv_lines else ""
    m = re.search(r"(\d+) events", first)
    drv = "log not read" if "was not read" in first else (m.group(1) if m else "none")
    out = [f"crashes: crashDump {len(dumps)} (last {last_d}), crash_keep {len(keeps)} (last {last_k}); "
           f"driver events and kenshi crashes in the Windows log for the session: {drv}"]
    try:
        row = trend_row(save_root)
        if row is None:
            out.append("campaign save: not found")
        else:
            prev = trend_update(row, path=trend_path, write=write)
            st = row["state_bytes"]
            line = (f"campaign save \"{row['campaign']}\": {row['save_bytes'] / 1e6:.1f} MB, zone files {row['zone_files']}, "
                    f"conductor state {st if st is not None else '?'} bytes")
            if prev:
                line += (f"; since the analysis of {prev['date']}: {_delta(row['save_bytes'], prev['save_bytes'], 1e6, ' MB')}, "
                         f"zones {_delta(row['zone_files'], prev['zone_files'])}, conductor {_delta(st, prev['state_bytes'])} bytes")
            else:
                line += "; no earlier analyses in logs/trend.tsv"
            out.append(line)
    except Exception as e:   # noqa: BLE001
        out.append(f"campaign save: not measured ({type(e).__name__}: {e})")
    return out


_BRAWL = re.compile(r"brawl: (?P<a>.+?) hit (?P<b>.+?) near (?P<near>.+?) \(model rel [^)]*\)(?: in_town (?P<town>.+))?$")
_DEED_IN = re.compile(r"deed: \S+ \S+ (?P<a>[^>\s]+)>(?P<b>\S+) n=\d+ .* in_town (?P<town>.+)$")


def walls_fights(t0):
    """T-007: brawls inside walls (the brawl line in debug.log with in_town; the counting unit is pair x day x place) and deeds with in_town (deeds.log).
    The first session = the baseline, then it should fall."""
    lines = session_lines("debug.log", t0)[0] + session_lines("deeds.log", t0)[0]
    allb, inb = 0, collections.Counter()
    deeds = collections.Counter()
    for l in lines:
        m = _BRAWL.search(l)
        if m:
            allb += 1
            if m.group("town"):
                inb[(m.group("a").strip(), m.group("b").strip(), m.group("town").strip())] += 1
            continue
        m = _DEED_IN.search(l)
        if m:
            deeds[(m.group("a"), m.group("b"), m.group("town").strip())] += 1
    out = [f"brawls in total (pair x day x place): {allb}, inside walls: {sum(inb.values())}"]
    pairs, towns = collections.Counter(), collections.Counter()
    for (a, b, t), n in inb.items():
        pairs[(a, b)] += n
        towns[t] += n
    for (a, b), n in pairs.most_common(10):
        out.append(f"  pair {a} -> {b}: {n}")
    for t, n in towns.most_common(10):
        out.append(f"  town {t}: {n}")
    if deeds:
        out.append(f"deeds with in_town: {sum(deeds.values())} (" + ", ".join(f"{a}>{b} {t}" for (a, b, t), _ in deeds.most_common(5)) + ")")
    return out


SAVE_ROOT = _kp.SAVES
_COMBAT_KEYS = ("attack", "defence", "dodge")
_DAY_BRACKET = re.compile(r"\[day (\d+)\]")
_APPRAISE = re.compile(r"appraise: app=([\d.]+) own=([\d.]+) \(x(\d+)\) ratio=([\d.]+).*?-> (\w+) \(([^)]*)\)")
_BEATEN = re.compile(r"beaten: (.+?) went down to (.+)")
_GOV_THR = re.compile(r"\[KMM_Gov\] (\w+): throttle 1/(\d+) \(([^)]+)\)")
_GOV_MOD = re.compile(r"(\w+) avg ([\d.]+) peak ([\d.]+) ms thr (\d+)% 1/(\d+) def (\d+)")
_SLOW_Q = re.compile(r"slow quantum (\S+) ([\d.]+) ms \(peak ([\d.]+)")


def _session_saves(t0, save_root=None):
    """Saves of the session (quick.save changed after t0, without KMM_SMOKE), sorted by time."""
    root = save_root if save_root is not None else SAVE_ROOT
    dirs = []
    for d in os.listdir(root) if root and os.path.isdir(root) else []:
        if d == "KMM_SMOKE":
            continue
        q = os.path.join(root, d, "quick.save")
        if os.path.isfile(q):
            t = datetime.datetime.fromtimestamp(os.path.getmtime(q))
            if not t0 or t >= t0:
                dirs.append((t, d, os.path.join(root, d)))
    dirs.sort()
    return dirs


def _player_squad_stats(save_dir):
    """Combat skills of the player's squad (Nameless*.platoon -> STATS attack/defence/dodge): (fighters, mean, maximum) or None."""
    pdir = os.path.join(save_dir, "platoon")
    if not os.path.isdir(pdir):
        return None
    files = sorted(glob.glob(os.path.join(pdir, "Nameless*.platoon")))
    if not files:
        return None
    try:
        import kmod
    except Exception:
        return None
    scores = []
    for pf in files:
        try:
            m = kmod.read(pf, strict=False)
        except Exception:
            continue
        for it in m.items:
            if it.type_name == "STATS":
                vals = [float(it.values[k]) for k in _COMBAT_KEYS if isinstance(it.values.get(k), (int, float))]
                if vals:
                    scores.append(sum(vals) / len(vals))
    if not scores:
        return None
    return len(scores), sum(scores) / len(scores), max(scores)


def p4_rivals(t0, save_root=None):
    """T-013 P4: growth through rivals - the player's squad (session saves) against the rivals met per day (session logs)."""
    nem = session_lines("nemesis.log", t0)[0]
    outl = session_lines("outlaws.log", t0)[0]
    fat = session_lines("fates.log", t0)[0]
    chrn = session_lines("chronicle.log", t0)[0]

    days = []
    for l in outl + fat:
        m = _DAY_BRACKET.search(l)
        if m:
            days.append(int(m.group(1)))
    for l in chrn:
        parts = l.split("\t", 1)
        try:
            days.append(int(float(parts[0])))
        except (ValueError, IndexError):
            pass
    day_span = max(1, max(days) - min(days) + 1) if days else 1
    day_note = f"{day_span} ({min(days)}..{max(days)})" if days else "~1 (no day marks)"

    born = sum(1 for l in nem if "nemesis_born" in l)
    dead = sum(1 for l in nem if "nemesis_dead" in l)
    hunter = sum(1 for l in nem if "nemesis_hunter:" in l)
    outlaw_met = sum(1 for l in outl if "spawned near player" in l)
    fate_met = sum(1 for l in fat if "spawned near player" in l)
    mem_lt = sum(1 for l in fat if "memory LT_" in l) + sum(1 for l in nem if "remember: LT_" in l)
    beaten = sum(1 for l in nem if _BEATEN.search(l))

    apprs = []
    appr_dec = collections.Counter()
    appr_who = collections.Counter()
    for l in nem:
        m = _APPRAISE.search(l)
        if m:
            app_v, own_v, ratio_v = float(m.group(1)), float(m.group(2)), float(m.group(4))
            dec, who = m.group(5), m.group(6).split(",", 1)[0].strip()
            apprs.append((app_v, own_v, ratio_v, dec, who))
            appr_dec[dec] += 1
            if who:
                appr_who[who] += 1
    rematch = (sum(1 for l in chrn if any(k in l for k in ("\tnemesis_beat_again\t", "\tnemesis_contempt\t", "\tnemesis_withdrew\t")))
               + sum(1 for l in fat if "memory LT_" in l)
               + sum(v - 1 for v in appr_who.values() if v > 1))

    met = len(apprs) + hunter + outlaw_met + fate_met
    rate = met / day_span
    out = [f"encounters with rivals: {met} in total over {day_note} days ({rate:.2f}/day) - "
           f"appraise {len(apprs)}, hunters {hunter}, gangs {outlaw_met}, heroes {fate_met}; "
           f"born {born}, rematches {rematch}, LT memory {mem_lt}, killed {dead}, the player went down {beaten}"]
    if apprs:
        avg_app = sum(x[0] for x in apprs) / len(apprs)
        avg_own = sum(x[1] for x in apprs) / len(apprs)
        avg_r = sum(x[2] for x in apprs) / len(apprs)
        decs = ", ".join(f"{k} {v}" for k, v in appr_dec.most_common())
        out.append(f"  strength at the meeting (appraise): player avg {avg_app:.1f} vs rival avg {avg_own:.1f} (ratio {avg_r:.2f}; {decs})")

    saves = _session_saves(t0, save_root=save_root)
    if not saves:
        out.append("  player's squad: no saves for the session")
    else:
        st_a = _player_squad_stats(saves[0][2])
        st_b = _player_squad_stats(saves[-1][2]) if len(saves) > 1 else st_a
        if not st_a or not st_b:
            out.append(f"  player's squad: skills in the save {saves[-1][1]} not read")
        elif len(saves) > 1 and saves[0][1] != saves[-1][1]:
            da = st_b[1] - st_a[1]
            out.append(f"  player's squad ({saves[0][1]} -> {saves[-1][1]}): fighters {st_a[0]} -> {st_b[0]}, "
                       f"combat (atk/def/dodge) avg {st_a[1]:.1f} -> {st_b[1]:.1f} ({da:+.1f}), max {st_a[2]:.1f} -> {st_b[2]:.1f}")
        else:
            out.append(f"  player's squad ({saves[-1][1]}): fighters {st_b[0]}, "
                       f"combat (atk/def/dodge) avg {st_b[1]:.1f}, max {st_b[2]:.1f}")
    return out


def perf_section(t0):
    """T-013 performance: Stock and Traces throttling per session, the number of quanta > 8 ms, all passes > 16 ms by name."""
    dbg = session_lines("debug.log", t0)[0]
    stk = session_lines("stock.log", t0)[0]

    thr_cnt = collections.Counter()
    thr_max_n = collections.Counter()
    mod_peak = {}
    mod_thr_pct = collections.Counter()
    mod_gt8 = collections.Counter()
    for l in dbg:
        m = _GOV_THR.search(l)
        if m:
            mod, n = m.group(1), int(m.group(2))
            thr_cnt[mod] += 1
            if n > thr_max_n[mod]:
                thr_max_n[mod] = n
            continue
        if "[KMM_Gov] modules:" in l:
            for mm in _GOV_MOD.finditer(l):
                mod, pk, pct, n = mm.group(1), float(mm.group(3)), int(mm.group(4)), int(mm.group(5))
                if pk > mod_peak.get(mod, 0.0):
                    mod_peak[mod] = pk
                if pct > mod_thr_pct[mod]:
                    mod_thr_pct[mod] = pct
                if n > thr_max_n[mod]:
                    thr_max_n[mod] = n
                if pk > 8.0:
                    mod_gt8[mod] += 1

    q_cnt = collections.Counter()
    q_max_ms = {}
    q_max_pk = {}
    for l in stk:
        m = _SLOW_Q.search(l)
        if m:
            nm, ms, pk = m.group(1), float(m.group(2)), float(m.group(3))
            q_cnt[nm] += 1
            if ms > q_max_ms.get(nm, 0.0):
                q_max_ms[nm] = ms
            if pk > q_max_pk.get(nm, 0.0):
                q_max_pk[nm] = pk

    def _fmt_mod(mod):
        n = thr_max_n.get(mod, 1)
        pk = mod_peak.get(mod, 0.0)
        return f"{mod} {thr_cnt[mod]} (max 1/{n}, peak {pk:.2f} ms, thr {mod_thr_pct[mod]}%)"

    others = sorted(m for m in thr_cnt if m not in ("stock", "traces"))
    out = ["KMM_Gov throttling for the session: " + _fmt_mod("stock") + "; " + _fmt_mod("traces")
           + ("; others: " + ", ".join(f"{m} {thr_cnt[m]}" for m in others) if others else "")]

    q_total = sum(q_cnt.values())
    if q_total:
        by_p = ", ".join(f"{nm} x{c} (up to {q_max_ms[nm]:.1f} ms, peak {q_max_pk[nm]:.1f})" for nm, c in q_cnt.most_common())
        out.append(f"quanta > 8 ms (stock.log): {q_total} - {by_p}")
    else:
        out.append("quanta > 8 ms (stock.log): 0")
    if mod_gt8:
        out.append("KMM_Gov summary windows with a peak > 8 ms: " + ", ".join(f"{m} x{c} (peak {mod_peak[m]:.2f} ms)" for m, c in mod_gt8.most_common()))

    over16 = []
    for nm in sorted(q_cnt):
        if q_max_ms[nm] > 16.0 or q_max_pk[nm] > 16.0:
            over16.append(f"stock.{nm} ({q_max_ms[nm]:.1f} ms, peak {q_max_pk[nm]:.1f} ms)")
    for mod in sorted(mod_peak):
        if mod_peak[mod] > 16.0:
            over16.append(f"{mod} (peak {mod_peak[mod]:.2f} ms)")
    out.append("passes > 16 ms: " + (", ".join(over16) if over16 else "none"))
    return out


def world_by_saves(t0):
    """The engine world by the session saves: the earliest and the latest save, changed since the session start (tools/save_diff.py)."""
    dirs = _session_saves(t0)
    if not dirs:
        return ["no saves for the session"]
    args = [dirs[0][1], dirs[-1][1]] if len(dirs) > 1 and dirs[0][1] != dirs[-1][1] else [dirs[-1][1]]
    try:
        r = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(os.path.dirname(os.path.abspath(__file__)), "save_diff.py")] + args,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        return [(r.stdout or "").strip() or ("save_diff: " + (r.stderr or "").strip()[-300:])]
    except Exception as e:
        return [f"save_diff failed: {e}"]


def gear_freq_line():
    try:
        import gear_freq
        return gear_freq.latest_summary_line()
    except Exception as e:
        return f"gear_freq: error ({e})"


def runtime_off():
    try:
        f = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rules", "features.json"), encoding="utf-8"))
        off = f.get("runtime_off") or []
        return ["switched off by a switch (runtime_off), do not expect the markers of these modules: " + (", ".join(off) if off else "none")]
    except Exception as e:
        return [f"runtime_off not read: {e}"]


_ACC_POOL = re.compile(r"\bpool (own|ext|col|keep|outlaws|nemesis|recruit) (\d+)/(\d+)\b")
_ACC_OWN_PERSIST = re.compile(r"\bpersistent (?:ok|lost|orphan|released)\b")
_ACC_GATE_OK = re.compile(r"\bgate (.+?) ok d=(\d+)")
_ACC_GATE_FAIL = re.compile(r"\bgate (.+?) FAIL (.+?); radius point")
_ACC_COHAB = re.compile(r"\bcohab floor (\d+) pairs\b")
_ACC_KO_HOLD = re.compile(r"\bKO hold: .+? via=(\S+)")
_ACC_KO_REL = re.compile(
    r"\bKO release: .+? held=(-?\d+)s asks=(\d+) native=(-|\d+) via=(\S+) hook_calls=(-|\d+) hook_miss=(-|\d+) near=(-|\d+)"
)
# T-008 review S1: NPC sources really work = a LINK of an NPC or slave through the mine (operators/occupant) or his labour task,
# and a CHAIN that saw the operator set read or task links
_ACC_TRIBES = re.compile(r"\btribes: (?:.+?->.+? why=(?:raid|takeover|warlord dead)|.+? taken by |warlord of .+? dead)")
_ACC_SIEGE_PHASE = re.compile(r"\bsiege .+? phase=(camp|press|storm|lift)\b")
_ACC_BAR_RX = re.compile(r"bar\b|barman|bartender|surgeon|shopkeeper|tavern", re.I)
_ACC_RACKET_RX = re.compile(r"racket|outlaw", re.I)
_ACC_ELITE_GATE_RX = re.compile(r"elite.*gate|gate.*elite|kmm.*gate", re.I)
_ACC_MONSTER_RX = re.compile(r"fishman|mist\s*(?:ghoul|fiend|horror|mother)", re.I)
_ACC_SHEK_HIVE_RX = re.compile(r"shek|hive", re.I)
_ACC_PA_RX = re.compile(r"power\s*armou?r|astartes|terminator|mark\s*[ivx]+", re.I)
_ACC_CHILD_RACES = {"10-Young_Shek.mod"}
_ACC_WORN_SLOTS = {"armour", "legs", "shirt", "boots", "head", "belt", "neck", "gloves", "eyes", "eyes_eyes", "eyes_belts", "back", "hip"}


def _trim_ev(line, limit=150):
    s = re.sub(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\s+", "", str(line)).strip()
    return s if len(s) <= limit else s[: limit - 3] + "..."


def _load_town_coords():
    p = os.path.join(ROOT, "build", "KMM_Conductor", "conductor_world.json")
    try:
        data = json.load(open(p, encoding="utf-8"))
        out = []
        for t in (data.get("town_info") or {}).values():
            if isinstance(t, dict) and t.get("x") is not None and t.get("z") is not None:
                out.append((float(t["x"]), float(t["z"]), float(t.get("r") or 1500.0), str(t.get("name") or "")))
        return out
    except Exception:
        return []


def _scan_save_acceptance(save_dir):
    """Single read-only pass over one save for T-004/T-006/T-007/T-009/T-012/T-013 acceptance facts."""
    if not save_dir or not os.path.isfile(os.path.join(save_dir, "quick.save")):
        return None
    try:
        import kmod
    except Exception:
        return None
    try:
        qs = kmod.read(os.path.join(save_dir, "quick.save"), strict=False)
    except Exception:
        return None

    states = [it for it in qs.items if it.type_name == "GAMESTATE_FACTION"]
    castaway_start = False
    try:
        start_rules = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
        marker_name = start_rules["castaway_world"]["marker"]["name"]
        # the start sets the marker's relation to the player faction (204-gamedata.base) to 100; the player's own row
        # holds no relations, so the marker row is the only place to read it
        castaway_start = any(
            marker.name == marker_name
            and any(k.startswith("relationSID") and str(v) == "204-gamedata.base"
                    and marker.values.get(k.replace("relationSID", "relation")) == 100
                    for k, v in marker.values.items())
            for marker in states
        )
    except (OSError, KeyError, TypeError, ValueError):
        castaway_start = False

    cat = {}
    try:
        for x in json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8")).get("items", []):
            cat[x["sid"]] = x
    except Exception:
        pass
    towns = _load_town_coords()

    def _in_town(pos):
        if not (isinstance(pos, (list, tuple)) and len(pos) >= 3):
            return None
        px, pz = float(pos[0]), float(pos[2])
        for tx, tz, tr, tn in towns:
            if (px - tx) ** 2 + (pz - tz) ** 2 <= tr * tr:
                return tn or "town"
        return None

    platoons = {}
    persistent_total = 0
    persistent_non_res = 0
    racket_in, racket_out = 0, 0
    racket_in_ev = None
    elite_gate = 0
    column_patrols, column_patrol_ev = 0, None
    for it in qs.items:
        if it.type_name != "PLATOON":
            continue
        pid = it.values.get("platoon stringID") or it.name
        platoons[pid] = it
        is_per = bool(it.values.get("persistent"))
        is_res = bool(it.values.get("is resident"))
        if is_per:
            persistent_total += 1
            if not is_res:
                persistent_non_res += 1
        sq = str(it.values.get("squad template") or "")
        pkg = str(it.values.get("currentPackage") or "")
        pos = it.values.get("position")
        if ("5201" in pkg and re.search(r"column|siege|besieger", sq + " " + str(pid), re.I)
                and isinstance(pos, (list, tuple)) and len(pos) >= 3):
            px, pz = float(pos[0]), float(pos[2])
            nearest = min(
                ((math.sqrt((px - tx) ** 2 + (pz - tz) ** 2), tr, tn) for tx, tz, tr, tn in towns),
                default=None,
            )
            if nearest and nearest[0] > nearest[1]:
                column_patrols += 1
                column_patrol_ev = column_patrol_ev or f"{pid} ({sq}) {nearest[0]:.0f}m from {nearest[2]} (radius {nearest[1]:.0f}m)"
        if _ACC_ELITE_GATE_RX.search(sq) or _ACC_ELITE_GATE_RX.search(pid):
            pos = it.values.get("position")
            if is_res and isinstance(pos, (list, tuple)) and len(pos) >= 3:
                px, pz = float(pos[0]), float(pos[2])
                nearest = min(
                    ((math.sqrt((px - tx) ** 2 + (pz - tz) ** 2), tr) for tx, tz, tr, _ in towns),
                    default=None,
                )
                if nearest and nearest[0] <= nearest[1]:
                    elite_gate += 1
        if _ACC_RACKET_RX.search(sq) or "5504" in pkg:
            tn = _in_town(it.values.get("position"))
            if tn:
                racket_in += 1
                racket_in_ev = racket_in_ev or f"{pid} ({sq}) in {tn}"
            elif towns:
                racket_out += 1

    bar_overcap, bar_overcap_ev = 0, None
    relic_remote = 0
    runtime_town_overcap, runtime_town_ev = 0, None
    young_shek, young_shek_ev = 0, None
    shek_hive_ext = 0
    shek_hive_goggles = 0
    shek_hive_scarves = 0
    monster_hats, monster_hats_ev = 0, None
    castaway_bounties = []

    pdir = os.path.join(save_dir, "platoon")
    for pf in sorted(glob.glob(os.path.join(pdir, "*"))) if os.path.isdir(pdir) else []:
        pid = os.path.splitext(os.path.basename(pf))[0]
        pl = platoons.get(pid)
        is_player = pid.startswith("Nameless") or (pl is not None and pl.values.get("faction stringID") == "204-gamedata.base")
        sq = str(pl.values.get("squad template") or "") if pl is not None else ""
        is_bar = bool(_ACC_BAR_RX.search(sq) or _ACC_BAR_RX.search(pid))
        is_res = bool(pl.values.get("is resident")) if pl is not None else False
        town_hit = _in_town(pl.values.get("position")) if (pl is not None and not is_res and not is_player) else None
        try:
            pm = kmod.read(pf, strict=False)
        except Exception:
            continue

        races = []
        for it in pm.items:
            if it.type_name == "GAMESTATE_CHARACTER" and is_player and castaway_start:
                amt = it.values.get("amount0")
                if isinstance(amt, (int, float)) and amt > 0:
                    castaway_bounties.append((it.name or "pc", int(amt)))
            elif it.type_name == "CHARACTER_APPEARANCE":
                rrefs = (it.refs or {}).get("race") or []
                rsid = str(rrefs[0].target) if rrefs else ""
                if rsid:
                    races.append(rsid)
                    if rsid in _ACC_CHILD_RACES or "young_shek" in rsid.lower():
                        young_shek += 1
                        young_shek_ev = young_shek_ev or f"{pid}: race={rsid}"

        has_shek_hive = any(_ACC_SHEK_HIVE_RX.search(r) and not r.endswith(".base") for r in races)
        has_monster = any(_ACC_MONSTER_RX.search(r) for r in races)
        if is_player:
            continue
        for it in pm.items:
            if it.type_name != "INVENTORY_ITEM_STATE":
                continue
            sec = str(it.values.get("section") or "")
            if sec not in _ACC_WORN_SLOTS:
                continue
            sid = str(it.values.get("base data sid") or "")
            if not sid:
                continue
            info = cat.get(sid) or {}
            arms = str(info.get("arms") or "")
            nm = str(info.get("name") or sid)
            is_pa = bool(_ACC_PA_RX.search(nm)) or "KMM_Relics.mod" in sid
            is_over = (arms in ("RELIC", "T5")) or is_pa
            if is_bar and is_over:
                bar_overcap += 1
                bar_overcap_ev = bar_overcap_ev or f"{pid} ({sq}): {nm} [{arms or 'PA'}]"
            if not is_bar and arms == "RELIC":
                relic_remote += 1
            if town_hit and (arms == "RELIC" or is_pa):
                runtime_town_overcap += 1
                runtime_town_ev = runtime_town_ev or f"{pid} in {town_hit}: {nm} [{arms or 'PA'}]"
            if has_shek_hive and sec in ("eyes", "eyes_eyes", "eyes_belts", "neck"):
                low_nm = nm.lower()
                if "goggle" in low_nm and sec in ("eyes", "eyes_eyes", "eyes_belts"):
                    shek_hive_goggles += 1
                    shek_hive_ext += 1
                elif "scarf" in low_nm and sec == "neck":
                    shek_hive_scarves += 1
                    shek_hive_ext += 1
            if has_monster and sec == "head":
                monster_hats += 1
                monster_hats_ev = monster_hats_ev or f"{pid}: {nm}"

    gf = None
    gear_freq_error = None
    try:
        import gear_freq
        cat, excluded, wh_mods = gear_freq._load_catalog()
        raw = gear_freq.scan_save(save_dir, cat, excluded, wh_mods)
        gf = gear_freq.finalize(raw, cat, excluded)
    except Exception as e:
        gear_freq_error = str(e)

    return {
        "save": os.path.basename(save_dir),
        "persistent_total": persistent_total,
        "persistent_non_res": persistent_non_res,
        "bar_overcap": bar_overcap,
        "bar_overcap_ev": bar_overcap_ev,
        "relic_remote": relic_remote,
        "racket_in": racket_in,
        "racket_in_ev": racket_in_ev,
        "racket_out": racket_out,
        "column_patrols": column_patrols,
        "column_patrol_ev": column_patrol_ev,
        "young_shek": young_shek,
        "young_shek_ev": young_shek_ev,
        "shek_hive_ext": shek_hive_ext,
        "shek_hive_goggles": shek_hive_goggles,
        "shek_hive_scarves": shek_hive_scarves,
        "monster_hats": monster_hats,
        "monster_hats_ev": monster_hats_ev,
        "runtime_town_overcap": runtime_town_overcap,
        "runtime_town_ev": runtime_town_ev,
        "town_coords_available": bool(towns),
        "elite_gate": elite_gate,
        "castaway_bounties": sorted(castaway_bounties, key=lambda x: -x[1]),
        "castaway_start": castaway_start,
        "gear_freq": gf,
        "gear_freq_error": gear_freq_error,
    }


def _castaway_names():
    """Names of the start squad (rules/streams/fix.json survival_start members); the player may rename them in the creator."""
    try:
        d = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))
        return {m["char_name"] for m in d["survival_start"]["members"]}
    except (OSError, KeyError, TypeError, ValueError):
        return set()


def acceptance_signs(t0, save_root=None):
    """Acceptance of tasks T-004..T-013 (session logs + a fresh save): found / missing / contradicted and up to 3 evidence lines per task."""
    dbg = session_lines("debug.log", t0)[0]
    deeds = session_lines("deeds.log", t0)[0]
    outl = session_lines("outlaws.log", t0)[0]
    recr = session_lines("recruitrace.log", t0)[0]
    nem = session_lines("nemesis.log", t0)[0]
    siege = session_lines("siege.log", t0)[0]

    saves = _session_saves(t0, save_root=save_root)
    sv = _scan_save_acceptance(saves[-1][2]) if saves else None

    def _fmt_task(tid, title, items):
        # items: list of (status: "found"|"missing"|"contradicted", label, evidence_or_None)
        fnd = [x for x in items if x[0] == "found"]
        mis = [x for x in items if x[0] == "missing"]
        con = [x for x in items if x[0] == "contradicted"]
        tags = (
            [f"[!] {x[1]}" for x in con]
            + [f"[+] {x[1]}" for x in fnd]
            + [f"[ ] {x[1]}" for x in mis]
        )
        lines = [f"{tid} ({title}): found {len(fnd)}, missing {len(mis)}, contradicted {len(con)} — " + "; ".join(tags)]
        evs = []
        for status, label, evidence in items:
            if evidence:
                sym = {"found": "+", "missing": "?", "contradicted": "!"}[status]
                evs.append((sym, evidence))
            elif status == "missing":
                evs.append(("?", f"{label}: no matching log/save evidence in this session"))
        for sym, ev in evs[:3]:
            lines.append(f"  {sym} {ev}")
        return lines

    out = []

    # --- T-004: one persistent squad registry
    t4 = []
    pools = [l for l in dbg if _ACC_POOL.search(l)]
    t4.append(("found" if pools else "missing", f"pool <name> used/cap (x{len(pools)})", f"debug.log: {_trim_ev(pools[-1])}" if pools else None))
    cap_fails = [l for l in dbg if "persistent FAIL cap" in l]
    if len(cap_fails) >= 5:
        t4.append(("contradicted", f"persistent FAIL cap storm (x{len(cap_fails)})", f"debug.log: {_trim_ev(cap_fails[-1])}"))
    elif dbg:
        t4.append(("found", f"no persistent FAIL cap storm (x{len(cap_fails)})", f"debug.log: {_trim_ev(cap_fails[-1])}" if cap_fails else None))
    else:
        t4.append(("missing", "no persistent FAIL cap storm (debug.log silent)", None))
    own_p = (
        [("outlaws.log", l) for l in outl if _ACC_OWN_PERSIST.search(l)]
        + [("recruitrace.log", l) for l in recr if _ACC_OWN_PERSIST.search(l)]
        +         [("nemesis.log", l) for l in nem if _ACC_OWN_PERSIST.search(l)]
    )
    if own_p:
        t4.append(("contradicted", f"own persistent lines (x{len(own_p)})", f"{own_p[-1][0]}: {_trim_ev(own_p[-1][1])}"))
    elif outl or recr or nem:
        t4.append(("found", "no own persistent lines in module logs", None))
    else:
        t4.append(("missing", "module logs (outlaws/recruitrace/nemesis) silent", None))
    if sv:
        t4.append(("missing", "KMM persistent count equals Traces registry; killed named residents stay persistent",
                   f"save {sv['save']}: PLATOON persistent={sv['persistent_total']} (non-res={sv['persistent_non_res']}); scanner cannot associate these rows with Traces keys or a prior death"))
    else:
        t4.append(("missing", "KMM/Traces save registry comparison and killed-resident persistence (no session save)", None))
    out += _fmt_task("T-004", "single squad registry", t4)
    out += _fmt_task("T-005", "task file unavailable", [
        ("missing", "no T-005 task file exists in docs/tasks", "docs/tasks: no T-005*.md file")
    ])

    # --- T-006: gear by place and role
    t6 = []
    if sv:
        if sv["bar_overcap"] == 0:
            t6.append(("found", "bar/staff overcap=0", f"save {sv['save']}: bar/staff RELIC/T5/PA=0"))
        else:
            t6.append(("contradicted", f"bar/staff overcap (x{sv['bar_overcap']})", f"save {sv['save']}: {sv['bar_overcap_ev']}"))
        t6.append(("missing", "RELIC/T5/PA on remote-zone and elite carriers",
                   f"save {sv['save']}: non-bar RELIC={sv['relic_remote']} is not enough to distinguish remote/elite roles"))
        t6.append(("missing", "faction tier shares inside profile corridors",
                   f"save {sv['save']}: acceptance needs the role/place gear map; gear_freq has faction totals only"))
    else:
        t6.extend([
            ("missing", "bar/staff cap (no session save)", None),
            ("missing", "RELIC/T5/PA on remote-zone and elite carriers (no session save)", None),
            ("missing", "faction tier shares inside profile corridors (no session save)", None),
        ])
    out += _fmt_task("T-006", "gear by place and role", t6)

    # --- T-007: quiet towns
    t7 = []
    g_ok = [l for l in dbg if _ACC_GATE_OK.search(l)]
    g_fb = [l for l in dbg if _ACC_GATE_FAIL.search(l)]
    if g_ok:
        t7.append(("found", f"gate ok (x{len(g_ok)})", f"debug.log: {_trim_ev(g_ok[-1])}"))
    elif g_fb:
        t7.append(("found", f"gate fallback radius (x{len(g_fb)})", f"debug.log: {_trim_ev(g_fb[-1])}"))
    else:
        t7.append(("missing", "gate <town> ok/FAIL", None))
    wall_report = walls_fights(t0)
    wall_pairs = [l for l in wall_report if l.startswith("  pair ")]
    in_w = [("debug.log", l) for l in dbg if _BRAWL.search(l) and " in_town " in l] + [("deeds.log", l) for l in deeds if _DEED_IN.search(l)]
    if in_w and wall_pairs:
        t7.append(("found", f"session_report fights inside walls by pair (x{len(in_w)})", f"session_report: {wall_pairs[0].strip()}"))
    elif in_w:
        t7.append(("found", f"brawl/deed in_town (x{len(in_w)})", f"{in_w[-1][0]}: {_trim_ev(in_w[-1][1])}"))
    else:
        t7.append(("missing", "session_report fights-inside-walls pair counts", None))
    coh = [l for l in dbg if _ACC_COHAB.search(l)]
    t7.append(("found" if coh else "missing", f"cohab floor N pairs (x{len(coh)})", f"debug.log: {_trim_ev(coh[-1])}" if coh else None))
    if sv:
        if sv.get("column_patrols", 0):
            t7.append(("found", f"column/besieger patrols outside town radius (x{sv['column_patrols']})",
                       f"save {sv['save']}: {sv['column_patrol_ev']}"))
        else:
            t7.append(("missing", "column/besieger patrols beyond town radius in save", None))
        if not sv["town_coords_available"]:
            t7.append(("missing", "racket gangs outside town radius",
                       f"save {sv['save']}: town coordinates unavailable for this scan"))
        elif sv["racket_in"] > 0:
            t7.append(("contradicted", f"racket inside town (x{sv['racket_in']})", f"save {sv['save']}: {sv['racket_in_ev']}"))
        elif sv["racket_out"] > 0:
            t7.append(("found", f"racket outside town (x{sv['racket_out']})", f"save {sv['save']}: racket outside={sv['racket_out']}"))
        else:
            t7.append(("missing", "racket gangs in save (0)", None))
    else:
        t7.append(("missing", "column/besieger patrols, racket gangs, and cloned guard STATS (no session save)", None))
    t7.append(("missing", "guard squads use cloned STATS",
               f"save {sv['save']}: save scan does not compare guard STATS records to their source records" if sv else None))
    t7.append(("missing", "later-session pair counts below the first-session baseline",
               "session_report walls_fights has no saved prior-session baseline"))
    out += _fmt_task("T-007", "quiet towns", t7)

    # --- T-008: KO hold and Ore
    t8 = []
    ko_h = [l for l in dbg if _ACC_KO_HOLD.search(l)]
    ko_h_t = [l for l in ko_h if re.search(r"\btimer=[^ ]+->[^ ]+", l)]
    if ko_h_t:
        t8.append(("found", f"KO hold with timer (x{len(ko_h_t)})", f"debug.log: {_trim_ev(ko_h_t[-1])}"))
    elif ko_h:
        t8.append(("missing", "KO hold timer=before->after", f"debug.log: hold lines lack the requested timer field: {_trim_ev(ko_h[-1])}"))
    else:
        t8.append(("missing", "KO hold", None))
    ko_r_ok, ko_r_bad = [], []
    for l in dbg:
        if "KO hold disabled until restart" in l:
            ko_r_bad.append(l)
            continue
        m = _ACC_KO_REL.search(l)
        if not m:
            continue
        held, nat, via, hmiss = int(m.group(1)), m.group(3), m.group(4), m.group(6)
        nat_n = int(nat) if nat.isdigit() else -1
        miss_n = int(hmiss) if hmiss.isdigit() else 0
        if (nat_n == 0 and miss_n > 0) or (via.startswith("native-idle") and held >= 10):
            ko_r_bad.append(l)
        elif nat_n > 0 or (via in ("native", "native+timer", "timer") and held > 0):
            ko_r_ok.append(l)
    if ko_r_bad:   # T-016: the owner 26.11 — the knockout window is not important; a hook miss is information, not a fault
        t8.append(("found", f"KO release by the vanilla timer (hook idle x{len(ko_r_bad)}; not required, owner 26.11)", f"debug.log: {_trim_ev(ko_r_bad[-1])}"))
    elif ko_r_ok:
        t8.append(("found", f"KO release native/timer (x{len(ko_r_ok)})", f"debug.log: {_trim_ev(ko_r_ok[-1])}"))
    else:
        t8.append(("missing", "KO release hook_calls/native", None))
    out += _fmt_task("T-008", "KO hold (ore removed 26.11, T-016)", t8)

    # --- T-009: wardrobe and loot v2
    t9 = []
    gf = sv["gear_freq"] if sv else None
    if gf:
        excl_n = int((gf.get("clashes") or {}).get("excluded", 0))
        main_factions = [fd for fd in (gf.get("factions") or {}).values() if int(fd.get("npcs", 0)) >= 20]
        main_clashes = [(fn, fd) for fn, fd in (gf.get("factions") or {}).items()
                        if int(fd.get("npcs", 0)) >= 20 and fd.get("clashes")]
        cl_tot = sum(sum(fd.get("clashes", {}).values()) for _, fd in main_clashes)
        mono_n = len(gf.get("monotony_flags") or [])
        if excl_n == 0:
            t9.append(("found", "excluded worn=0", f"save {sv['save']}: gear_freq excluded=0"))
        else:
            t9.append(("contradicted", f"excluded worn (x{excl_n})", f"save {sv['save']}: gear_freq excluded={excl_n}"))
        if not main_factions:
            t9.append(("missing", "main-faction clashes (no faction with >=20 NPCs)", None))
        elif cl_tot == 0:
            t9.append(("found", f"main-faction clashes=0 (factions with >=20 NPCs: {len(main_factions)})",
                       f"save {sv['save']}: gear_freq main-faction clash flags=0"))
        else:
            fn, fd = main_clashes[-1]
            t9.append(("contradicted", f"main-faction clash flags (x{cl_tot})",
                       f"save {sv['save']}: {fn} clashes={fd.get('clashes')}"))
        if not main_factions:
            t9.append(("missing", "monotony <0.60 (no faction with >=20 NPCs)", None))
        elif mono_n == 0:
            t9.append(("found", "monotony <0.60", None))
        else:
            m0 = gf["monotony_flags"][0]
            t9.append(("contradicted", f"monotony >=0.60 (x{mono_n})", f"save {sv['save']}: {m0['faction']} {m0['slot']} {m0['monotony']*100:.0f}% {m0['item']}"))
    else:
        error = sv.get("gear_freq_error") if sv else None
        why = f"gear_freq scan failed: {error}" if error else "gear_freq scan unavailable"
        t9.extend([
            ("missing", f"catalog-excluded items ({why})", f"save {sv['save']}: {why}" if sv else None),
            ("missing", f"main-faction clashes ({why})", f"save {sv['save']}: {why}" if sv else None),
            ("missing", f"monotony <0.60 ({why})", f"save {sv['save']}: {why}" if sv else None),
        ])
    if gf:
        t9.append(("missing", "dead and shop loot originate from the faction loot group",
                   f"save {sv['save']}: gear_freq reports worn/carried items but not whether they came from shops or dead NPCs"))
    else:
        t9.append(("missing", "dead and shop loot originate from the faction loot group",
                   f"save {sv['save']}: gear_freq does not expose loot-source provenance" if sv else None))
    out += _fmt_task("T-009", "wardrobe and loot v2", t9)

    # --- T-010: duplicates one owner (runtime probes & guards)
    t10 = []
    # T-010 has no Acceptance section; don't infer acceptance from implementation details.
    t10.append(("missing", "task file defines no post-play Acceptance signs",
                "docs/tasks/T-010-duplicates-one-owner.md has no Acceptance section"))
    out += _fmt_task("T-010", "duplicates - one owner", t10)

    # --- T-011 has no Acceptance section; don't infer acceptance from implementation details.
    t11 = [("missing", "task file defines no post-play Acceptance signs",
            "docs/tasks/T-011-lore-fit.md has no Acceptance section")]
    out += _fmt_task("T-011", "conformity to lore", t11)

    # --- T-012: races, children, slots, cannibal tribes
    t12 = []
    trb = [l for l in dbg if _ACC_TRIBES.search(l)]
    t12.append(("found" if trb else "missing", f"tribes: dynamics (x{len(trb)})", f"debug.log: {_trim_ev(trb[-1])}" if trb else None))
    if sv:
        if sv["young_shek"] == 0:
            t12.append(("found", "no Young Shek in save", f"save {sv['save']}: Young Shek=0"))
        else:
            t12.append(("contradicted", f"Young Shek in save (x{sv['young_shek']})", f"save {sv['save']}: {sv['young_shek_ev']}"))
        if sv["shek_hive_goggles"] > 0:
            t12.append(("found", f"Shek/Hive mod race goggles (x{sv['shek_hive_goggles']})", f"save {sv['save']}: goggles={sv['shek_hive_goggles']}"))
        else:
            t12.append(("missing", "Shek/Hive mod races wearing goggles", None))
        if sv["shek_hive_scarves"] > 0:
            t12.append(("found", f"Shek/Hive mod race scarves (x{sv['shek_hive_scarves']})", f"save {sv['save']}: scarves={sv['shek_hive_scarves']}"))
        else:
            t12.append(("missing", "Shek/Hive mod races wearing scarves", None))
        if sv["monster_hats"] == 0:
            t12.append(("found", "no Fishman/Mist hats", None))
        else:
            t12.append(("contradicted", f"Fishman/Mist in hats (x{sv['monster_hats']})", f"save {sv['save']}: {sv['monster_hats_ev']}"))
    else:
        t12.append(("missing", "save race checks (no session save)", None))
    out += _fmt_task("T-012", "races, children, slots, tribes", t12)

    # --- T-013: blocks D, E, F and gaps
    t13 = []
    sph = [l for l in siege if _ACC_SIEGE_PHASE.search(l)]
    t13.append(("found" if sph else "missing", f"siege <town> phase= (x{len(sph)})", f"siege.log: {_trim_ev(sph[-1])}" if sph else None))
    if sv:
        if not sv["town_coords_available"]:
            t13.append(("missing", "no RELIC/PA in runtime squads inside towns",
                        f"save {sv['save']}: town coordinates unavailable for this scan"))
        elif sv["runtime_town_overcap"] == 0:
            t13.append(("found", "no RELIC/PA in runtime town squads", f"save {sv['save']}: runtime town RELIC/PA=0"))
        else:
            t13.append(("contradicted", f"runtime town RELIC/PA (x{sv['runtime_town_overcap']})", f"save {sv['save']}: {sv['runtime_town_ev']}"))
        if sv["elite_gate"] > 0:
            t13.append(("found", f"elite gate squads (x{sv['elite_gate']})", f"save {sv['save']}: elite gate squads={sv['elite_gate']}"))
        else:
            t13.append(("missing", "elite gate squads in save (0)", None))
        cb = sv["castaway_bounties"]
        if not sv["castaway_start"]:
            t13.append(("missing", "Castaway bounty split (Castaway start marker not active)",
                        f"save {sv['save']}: Castaways marker has no player relation=100"))
        else:
            names = _castaway_names()
            # a save may name its characters "0": then no name matches, and the start being the only one (playtest
            # 30.11), every bounty of the player squad counts
            mine = [x for x in cb if x[0] in names] or cb
            low = [x for x in mine if x[1] < 15000]
            if low:
                t13.append(("contradicted", f"Castaway start bounty below 15000 (x{len(low)})", f"save {sv['save']}: bounties={mine[:6]}"))
            elif mine:
                t13.append(("found", f"Castaway start bounties of {len(mine)} (each 15000 or more)", f"save {sv['save']}: bounties={mine[:6]}"))
            else:
                t13.append(("missing", "Castaway start bounties (no start character with a bounty)", f"save {sv['save']}: player bounties={cb[:6]}"))
    else:
        t13.append(("missing", "save D/E/Castaway checks (no session save)", None))
    out += _fmt_task("T-013", "blocks D/E/F and gaps", t13)

    return out



def _t014_save_scan(save_dir):
    """T-014 save facts (read-only): robot limbs on NPC squads (sids from data/catalog.json). The strongbox, the recovery party
    and the barge wreck are gone (26.11 lore check)."""
    if not save_dir or not os.path.isfile(os.path.join(save_dir, "quick.save")):
        return None
    try:
        import kmod
    except Exception:
        return None
    tn = lambda it: kmod.type_name(it.type) if isinstance(it.type, int) else str(it.type)  # noqa: E731
    limbs = set()
    try:
        limbs = {x["sid"] for x in json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8")).get("items", [])
                 if x.get("type") == "LIMB_REPLACEMENT"}
    except Exception:
        pass
    out = {"save": os.path.basename(os.path.normpath(save_dir)), "limbs": collections.Counter()}
    for f in glob.glob(os.path.join(save_dir, "platoon", "*.platoon")):
        try:
            m = kmod.read(f)
        except Exception:
            continue
        if any(tn(x) == "GAMESTATE_CHARACTER" and x.values.get("owner faction ID") == "204-gamedata.base" for x in m.items):
            continue
        for x in m.items:
            if tn(x) == "INVENTORY_ITEM_STATE" and x.values.get("base data sid") in limbs:
                out["limbs"][os.path.basename(f).rsplit("_", 1)[0]] += 1
    return out


# ---- 27.11: the world chronicle out of the player's sight and the check of what is installed (T-016, T-018, T-023); read only on saves and logs ----
_PLAYER_FID = "204-gamedata.base"   # the engine's player faction (Nameless); 10-gamedata.base is a bed
_CHR_FIGHT = ("raid", "attack_repelled", "caravan_lost", "slave_raid", "ally_help", "outlaw_manhunt", "deed")
_CHR_TAKE = ("settlement_founded", "fate_enslaved", "outlaw_captive_carried", "slaves_freed")
_CHR_RISEFALL = ("fate_death", "fate_rise", "fate_defect", "fate_wounded", "outlaw_rise", "outlaw_dead", "hunger_starved")
_CHR_PLAYER = ("attack_on_player", "player_raid")
_SHELTER_WALK = re.compile(r"shelter walk: (\S+) d0 (-?\d+) -> (-?\d+) to ")


def _top(counter, n=4):
    return ", ".join(f"{k} {v}" for k, v in counter.most_common(n)) or "-"


def _mod_sources():
    """mod file name -> path: workshop, installed mods, game data, then the build (for KMM_* that are not in the game)."""
    src = {}
    w = os.path.dirname(os.path.dirname(os.path.dirname(LUALOG)))
    for p in glob.glob(os.path.join(w, "*", "*.mod")) + glob.glob(os.path.join(GAME_DIR, "mods", "*", "*.mod")):
        src.setdefault(os.path.basename(p), p)
    for n in ("gamedata.base", "rebirth.mod", "Newwworld.mod", "Dialogue.mod"):
        src.setdefault(n, os.path.join(GAME_DIR, "data", n))
    for p in glob.glob(os.path.join(ROOT, "build", "KMM_*", "KMM_*.mod")):
        src.setdefault(os.path.basename(p), p)
    return src


def _template_names(sids):
    """squad template sid (in a save it is only a sid) -> name; only the mod files the save refers to are read (~3 s)."""
    cache = _CACHE.setdefault("tpl_names", {})
    need = {s for s in sids if s and s not in cache}
    if not need:
        return cache
    try:
        import kmod
    except Exception:
        return cache
    src = _mod_sources()
    by_file = collections.defaultdict(set)
    for s in need:
        by_file[s.split("-", 1)[-1]].add(s)
    for fn, group in by_file.items():
        p = src.get(fn)
        if not p or not os.path.isfile(p):
            continue
        try:
            sids_map = kmod.read(p, strict=False).by_sid()
        except Exception:
            continue
        for s in group:
            it = sids_map.get(s)
            if it is not None and it.type_name == "SQUAD_TEMPLATE":
                cache[s] = it.name or ""
    return cache


def _world_ref():
    try:
        return json.load(open(os.path.join(ROOT, "data", "world_ref.json"), encoding="utf-8"))
    except Exception:
        return {}


def _install_scan(save_dir):
    """A save for checking what is installed: gate squads, remains of fallen bosses, relics/T5/power armour of bar residents by town
    (worn and in pockets). The template name is taken from the mod data: the template sid in a save carries no names."""
    if not save_dir or not os.path.isfile(os.path.join(save_dir, "quick.save")):
        return None
    try:
        import kmod
        qs = kmod.read(os.path.join(save_dir, "quick.save"), strict=False)
    except Exception:
        return None
    pls = [it for it in qs.items if it.type_name == "PLATOON" and it.values.get("faction stringID") != _PLAYER_FID]
    names = _template_names({str(p.values.get("squad template") or "") for p in pls})
    wr = _world_ref()
    towns = wr.get("towns") or {}
    bar_names = {n for t in towns.values() for n in (t.get("bar") or [])}
    gate_towns = sorted({t["name"] for t in towns.values() if any(str(r).startswith("KMM Gate") for r in (t.get("residents") or []))})
    start_town = None
    sp = ((wr.get("starts") or {}).get("Castaway") or {}).get("pos")
    cands = [t for t in towns.values() if t.get("pos") and t.get("bar")]
    if sp and cands:
        start_town = min(cands, key=lambda t: (t["pos"][0] - sp[0]) ** 2 + (t["pos"][1] - sp[1]) ** 2)["name"]
    cat = {}
    try:
        for x in json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8")).get("items", []):
            cat[x["sid"]] = x
    except Exception:
        pass
    out = {"save": os.path.basename(os.path.normpath(save_dir)), "squads": len(pls), "named": 0, "gate_towns": gate_towns,
           "start_town": start_town, "gates": [], "remnants": [], "bar_squads": collections.Counter(),
           "bar_over": [], "have_world_ref": bool(towns)}
    for p in pls:
        key = p.values.get("platoon stringID") or p.name
        nm = names.get(str(p.values.get("squad template") or ""))
        if nm is None:
            continue
        out["named"] += 1
        tname = (towns.get(str(p.values.get("basetown") or "")) or {}).get("name") or "?"
        if nm.startswith("KMM Gate"):
            out["gates"].append((key, nm, tname))
        m = re.match(r"Remnants of (.+) \((\w+)\)$", nm)
        if m:
            out["remnants"].append((key, m.group(1), m.group(2)))
        if nm in bar_names:
            out["bar_squads"][tname] += 1
            pf = os.path.join(save_dir, "platoon", str(key) + ".platoon")
            try:
                items = kmod.read(pf, strict=False).items if os.path.isfile(pf) else []
            except Exception:
                items = []
            for it in items:
                if it.type_name != "INVENTORY_ITEM_STATE":
                    continue
                sid = str(it.values.get("base data sid") or "")
                info = cat.get(sid) or {}
                arms, iname = str(info.get("arms") or ""), str(info.get("name") or sid)
                if arms in ("RELIC", "T5") or _ACC_PA_RX.search(iname) or "KMM_Relics.mod" in sid:
                    out["bar_over"].append((tname, key, nm, iname, arms or "PA", str(it.values.get("section") or "")))
    return out


def _remnant_bosses():
    """names of bosses for which the build makes remains (templates "Remnants of X (...)" in KMM_Fix)."""
    try:
        import kmod
        p = _mod_sources().get("KMM_Fix.mod")
        return sorted({re.match(r"Remnants of (.+) \(", it.name).group(1) for it in kmod.read(p, strict=False).items
                       if it.type_name == "SQUAD_TEMPLATE" and (it.name or "").startswith("Remnants of ")})
    except Exception:
        return []


def _chronicle_unseen(t0):
    """Session chronicle without events with the player: (number of events, days, counters by group, raid pairs, death texts, reading mode)."""
    lines, mode = session_lines("chronicle.log", t0)
    cnt, pairs, days, deaths, rows = collections.Counter(), collections.Counter(), [], [], 0
    for l in lines:
        c = l.split("\t")
        if len(c) < 7:
            continue
        rows += 1
        try:
            days.append(float(c[0]))
        except ValueError:
            pass
        typ = c[2]
        cnt[typ] += 1
        if typ == "raid" and c[5] and c[6]:
            pairs[f"{c[5]}>{c[6]}"] += 1
        if typ in ("fate_death", "outlaw_dead"):
            deaths.append(c[-1] if c[-1] else " ".join(c[5:8]))
    return {"rows": rows, "days": (min(days), max(days)) if days else None, "cnt": cnt, "pairs": pairs, "deaths": deaths, "mode": mode}


def _unseen_core(t0, save_root=None):
    key = ("unseen", t0, save_root)
    if key in _CACHE:
        return _CACHE[key]
    res = {"chr": _chronicle_unseen(t0), "saves": [], "diff": None, "same": None}
    saves = _session_saves(t0, save_root=save_root)
    res["saves"] = [s[1] for s in saves]
    try:
        import save_diff as SD
        a = SD.Save(saves[0][2]) if len(saves) > 1 and saves[0][1] != saves[-1][1] else None
        b = SD.Save(saves[-1][2]) if saves else None
    except Exception as e:
        res["err"] = str(e)
        a = b = None
    if a and b:
        pa = {k: p for k, p in a.plat.items() if p.values.get("faction stringID") != _PLAYER_FID}
        pb = {k: p for k, p in b.plat.items() if p.values.get("faction stringID") != _PLAYER_FID}
        res["same"] = len(set(pa) & set(pb)) / max(1, min(len(pa), len(pb)))
        fa = collections.Counter(p.values.get("faction name") for p in pa.values())
        fb = collections.Counter(p.values.get("faction name") for p in pb.values())
        new, gone = set(pb) - set(pa), set(pa) - set(pb)
        delta = {f: fb.get(f, 0) - fa.get(f, 0) for f in set(fa) | set(fb) if f}
        names = {k: it.name for k, it in b.fac.items()}
        owners = []
        for k in set(a.town) & set(b.town):
            va, vb = a.town[k].values, b.town[k].values
            if va.get("faction") != vb.get("faction"):
                owners.append(f"{SD.town_name(b.town[k])}: {names.get(va.get('faction'), va.get('faction'))} -> {names.get(vb.get('faction'), vb.get('faction'))}")
            if not va.get("ded") and vb.get("ded"):
                owners.append(f"{SD.town_name(b.town[k])}: destroyed")

        def rels(it):
            return {v: it.values.get("relation" + k[11:]) for k, v in it.values.items() if k.startswith("relationSID")}
        war, peace = set(), set()
        for k in set(a.fac) & set(b.fac):
            ra, rb = rels(a.fac[k]), rels(b.fac[k])
            for sid, y in rb.items():
                x = ra.get(sid)
                if isinstance(x, (int, float)) and isinstance(y, (int, float)):
                    pr = tuple(sorted((str(names.get(k, k)), str(names.get(sid, sid)))))
                    if x > -50 >= y:
                        war.add(pr)
                    elif x <= -50 < y:
                        peace.add(pr)
        res["diff"] = {"a": os.path.basename(os.path.normpath(a.name)), "b": os.path.basename(os.path.normpath(b.name)), "n_a": len(pa), "n_b": len(pb),
                       "new": collections.Counter(pb[k].values.get("faction name") for k in new),
                       "gone": collections.Counter(pa[k].values.get("faction name") for k in gone),
                       "gone_persistent": sum(1 for k in gone if pa[k].values.get("persistent")),
                       "rise": sorted(((d, f) for f, d in delta.items() if d >= 3), reverse=True),
                       "fall": sorted((d, f) for f, d in delta.items() if d <= -3),
                       "extinct": sorted(f for f in fa if f and fb.get(f, 0) == 0),
                       "owners": owners, "war": sorted(war), "peace": sorted(peace)}
    _CACHE[key] = res
    return res


def world_unseen(t0, save_root=None):
    """The world chronicle out of the player's sight: what happened without the player between two saves of one campaign (session saves) and by the chronicle."""
    r = _unseen_core(t0, save_root=save_root)
    c, d = r["chr"], r["diff"]
    out = []
    if d:
        warn = "" if (r["same"] or 0) >= 0.3 else f" WARNING: only {100 * (r['same'] or 0):.0f} % of squads are common, the saves look like different campaigns"
        out.append(f"world chronicle out of the player's sight: saves {d['a']} -> {d['b']} (non-player squads {d['n_a']} -> {d['n_b']}){warn}")
        out.append(f"  squads: appeared {sum(d['new'].values())} ({_top(d['new'])}); vanished {sum(d['gone'].values())} ({_top(d['gone'])}), "
                   f"of them permanent {d['gone_persistent']} (the key may have changed - not necessarily a death)")
        out.append("  factions: grew " + (", ".join(f"{f} +{x}" for x, f in d["rise"][:4]) or "-") + "; fell "
                   + (", ".join(f"{f} {x}" for x, f in d["fall"][:4]) or "-") + "; without a single squad " + (", ".join(d["extinct"][:4]) or "-"))
        out.append("  town captures and falls: " + ("; ".join(d["owners"][:5]) or "none")
                   + f"; new enmities {len(d['war'])}" + (" (" + ", ".join(f"{x}/{y}" for x, y in d["war"][:2]) + ")" if d["war"] else "")
                   + f", reconciliations {len(d['peace'])}")
    else:
        why = r.get("err") or ("one save for the session: nothing to compare squads with" if r["saves"] else "no saves for the session")
        out.append(f"world chronicle out of the player's sight: {why}; only the chronicle below")
    if c["rows"]:
        cnt = c["cnt"]
        gr = lambda keys: sum(cnt[k] for k in keys)  # noqa: E731
        span = f"days {c['days'][0]:.0f}..{c['days'][1]:.0f}" if c["days"] else "days ?"
        mode = " (≈ a log without timestamps: the whole file)" if c["mode"] == "approx" else ""
        out.append(f"  chronicle ({c['rows']} events, {span}){mode}: fights {gr(_CHR_FIGHT)} (raids {cnt['raid']}, repelled {cnt['attack_repelled']}, "
                   f"slavers {cnt['slave_raid']}, caravans lost {cnt['caravan_lost']}, brawls {cnt['deed']}); "
                   f"raid pairs: {_top(c['pairs'], 3)}")
        out.append(f"  chronicle: captures and prisoners {gr(_CHR_TAKE)} (settlements founded {cnt['settlement_founded']}, enslaved {cnt['fate_enslaved']}, "
                   f"freed {cnt['slaves_freed']}); rises and falls: died {cnt['fate_death'] + cnt['outlaw_dead']}, "
                   f"rose {cnt['fate_rise'] + cnt['outlaw_rise']}, defected {cnt['fate_defect']}, starved {cnt['hunger_starved']}; "
                   f"treaties {cnt['treaty_signed']}; with the player (not counted) {gr(_CHR_PLAYER)}")
    else:
        out.append("  chronicle: no events for the session")
    return out


def install_signs(t0, dbg, save_root=None):
    """Check of what was installed on 27.11 (T-016, T-018, T-023): a list (status, caption, evidence). "passive" is visible in any game,
    "random" counts when the event happened."""
    items = []
    saves = _session_saves(t0, save_root=save_root)
    sc = _install_scan(saves[-1][2]) if saves else None
    if not sc:
        items += [("missing", "gate squad at a town with a gate (passive): no session save", None),
                  ("missing", "town bars without relics, T5 and power armour (passive): no session save", None)]
    elif not sc["named"]:
        items += [("missing", "gate squad, bars (passive): squad template names not read from the mod data", f"save {sc['save']}: squads {sc['squads']}, names 0")]
    else:
        gt = sc["gate_towns"]
        have = sorted({t for _, _, t in sc["gates"]})
        cover = [t for t in gt if t in have]
        ev = f"save {sc['save']}: " + (", ".join(f"{k} [{n}] in {t}" for k, n, t in sc["gates"][:3]) or "no KMM Gate squads") \
            + f"; towns with a gate by the data: {', '.join(gt[:6]) or '-'}"
        if sc["gates"]:
            items.append(("found", f"a live gate squad in the save (x{len(sc['gates'])}; towns with a gate by the data {len(gt)}, with a squad {len(cover)}) (passive)", ev))
        else:
            items.append(("missing", f"no gate squad in the save (by the data a gate in {len(gt)} towns, e.g. Flats Lagoon) (passive)", ev))
        nb, over = sum(sc["bar_squads"].values()), sc["bar_over"]
        st = sc["start_town"]
        if not nb:
            items.append(("missing", "bars: not a single bar squad recognised in the save (passive)", f"save {sc['save']}: the bar lists from data/world_ref.json found no squads"))
        elif over:
            by_t = collections.Counter(o[0] for o in over)
            items.append(("contradicted", f"relics/T5/power armour in bars (x{len(over)}; {_top(by_t)}) (passive)",
                          f"save {sc['save']}: " + "; ".join(f"{o[0]} {o[1]}: {o[3]} [{o[4]}, {o[5]}]" for o in over[:3])))
        else:
            items.append(("found", f"bars without relics, T5 and power armour, worn and in pockets (bar squads {nb} in {len(sc['bar_squads'])} towns; "
                          f"start {st}: {sc['bar_squads'].get(st, 0)}) (passive)", None))
    # remains of a fallen boss and a line on entering his land
    rem = sc["remnants"] if sc else []
    chr_ = _unseen_core(t0, save_root=save_root)["chr"]
    bosses = _remnant_bosses()
    dead_b = sorted({b for b in bosses for tx in chr_["deaths"] if b in tx})
    if rem:
        items.append(("found", f"remains of a fallen boss in the world (x{len(rem)}: {', '.join(sorted({r[1] for r in rem})[:4])}) (random)",
                      f"save {sc['save']}: " + ", ".join(f"{k} <- {b}" for k, b, _ in rem[:3])))
    elif dead_b:
        items.append(("missing", f"a boss died ({', '.join(dead_b[:3])}), no remains in the save (random)",
                      "chronicle: the death is named, but the save has no \"Remnants of\" templates; the faction may be in skip_factions or the squad will appear later"))
    else:
        items.append(("missing", f"no fallen bosses, no remains (random; bosses with remains in the data {len(bosses)})", None))
    items.append(("missing", "a line of the player's fighter on entering the land of a fallen boss (random): not measured, a dialogue has no log; a sign only in the game", None))
    # lost permanent squads: the reason is named
    lost = [l for l in dbg if "native lost " in l or "native orphan dropped " in l]
    unnamed = [l for l in lost if "native lost " in l and "faction lists hold" not in l]
    if unnamed:
        items.append(("contradicted", f"a lost permanent squad without a named reason (x{len(unnamed)} of {len(lost)}) (random)", f"debug.log: {_trim_ev(unnamed[-1])}"))
    elif lost:
        items.append(("found", f"a lost permanent squad with a named reason (x{len(lost)}) (random)", f"debug.log: {_trim_ev(lost[-1], 230)}"))
    else:
        items.append(("missing", "no lost permanent squads for the session (random)", None))
    # shelters
    sw = [l for l in dbg if _SHELTER_WALK.search(l)]
    sw_ok = [l for l in sw if int(_SHELTER_WALK.search(l).group(3)) < int(_SHELTER_WALK.search(l).group(2))]
    sh = [l for l in dbg if "] shelter: " in l]
    if sw_ok:
        items.append(("found", f"shelter: the squad came closer to the town (x{len(sw_ok)} of {len(sw)} checks) (random)", f"debug.log: {_trim_ev(sw_ok[-1], 200)}"))
    elif sh or sw:
        items.append(("missing", f"shelter requested (x{len(sh)}), the step to the town is not confirmed (checks {len(sw)}) (random)", f"debug.log: {_trim_ev((sw or sh)[-1], 200)}"))
    else:
        items.append(("missing", "no shelters during the session (random)", None))
    rg = [l for l in dbg if "] regroup: " in l]
    rg_ok = [l for l in rg if "back on its feet" in l]
    if rg_ok:
        items.append(("found", f"regroup after flight: the squad returned to action (x{len(rg_ok)}) (random)", f"debug.log: {_trim_ev(rg_ok[-1], 200)}"))
    else:
        items.append(("missing", f"no regroup after flight (regroup lines {len(rg)}) (random)", f"debug.log: {_trim_ev(rg[-1], 200)}" if rg else None))
    # captures
    trb = [l for l in dbg if _ACC_TRIBES.search(l)]
    d = _unseen_core(t0, save_root=save_root)["diff"]
    own = d["owners"] if d else []
    found_n = len(trb) + len(own) + chr_["cnt"]["settlement_founded"]
    if found_n:
        ev = (f"debug.log: {_trim_ev(trb[-1])}" if trb else None) or (f"saves: {own[0]}" if own else None)
        items.append(("found", f"a capture or an owner change (tribes x{len(trb)}, towns by saves x{len(own)}, settlements in the chronicle x{chr_['cnt']['settlement_founded']}) (random)", ev))
    else:
        items.append(("missing", "no captures during the session (random)", None))
    return items


# ---- ADR 0008: combat signs - the effective constants of the installed build and the state of people in a fresh save (read only) ----
_PLAYER_OWNER = "204-gamedata.base"
_BASE_FILES = ("gamedata.base", "rebirth.mod", "Newwworld.mod", "Dialogue.mod")


def _combat_rules():
    try:
        with open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8") as h:
            vc = json.load(h)["vanilla_combat"]
        if not (vc.get("enabled", True) and vc["constants"].get("enabled", True)):
            return {}   # the layer is off (ADR 0008 amendment 2): the mods' own values stand, nothing to compare
        return dict(vc["constants"]["values"])
    except (OSError, KeyError, TypeError, ValueError):
        return {}


def installed_constants(keys, game=None, work=None):
    """-> ({key: (value, mod, the last to set it)}, files read, [no file or not parsed]). None: no mods.cfg.
    Order as in the game: data files, then data/mods.cfg; only files where the name of one of the keys occurs are parsed."""
    import kmod
    game, work = game or GAME_DIR, work or WORKSHOP
    cfg = _read_lines(os.path.join(game, "data", "mods.cfg"))
    if cfg is None:
        return None
    shop = {}
    for p in glob.glob(os.path.join(work, "*", "*.mod")):
        shop.setdefault(os.path.basename(p).lower(), p)
    order = list(_BASE_FILES) + [l.strip() for l in cfg if l.strip() and l.strip() not in _BASE_FILES]
    needles = [k.encode("utf-8") for k in keys]
    values, read, absent = {}, 0, []
    for name in order:
        places = [os.path.join(game, "data", name), os.path.join(game, "mods", os.path.splitext(name)[0], name), shop.get(name.lower())]
        path = next((p for p in places if p and os.path.isfile(p)), None)
        if path is None:
            absent.append(name)
            continue
        try:
            with open(path, "rb") as h:
                raw = h.read()
            items = kmod.read(raw, strict=False).items if any(n in raw for n in needles) else []
        except Exception:
            absent.append(name)
            continue
        read += 1
        for it in items:
            if it.type_name == "CONSTANTS":
                values.update({k: (it.values[k], name) for k in keys if k in it.values})
    return values, read, absent


def combat_constants_lines(game=None, work=None):
    game = game or GAME_DIR
    out, rules = [], _combat_rules()
    got = installed_constants(sorted(rules), game=game, work=work) if rules else None
    if not rules:
        out.append("combat constants: the return to vanilla is off (ADR 0008, amendment 2), mod values are not compared")
    elif got is None:
        out.append("combat constants: not readable (no rules/streams/fix.json or data/mods.cfg)")
    else:
        values, read, absent = got
        out.append(f"combat constants of the installed build (files read {read}"
                   + (f", no file or not parsed {len(absent)}: {', '.join(absent[:3])}" if absent else "") + "):")
        for k, want in sorted(rules.items()):
            if k not in values:
                out.append(f"  [ ] {k}: not readable")
                continue
            v, mod = values[k]
            same = abs(float(v) - float(want)) < 1e-4
            out.append(f"  [{'+' if same else '!'}] {k} = {v:g} (set by {mod}; by the rule {want:g})")
    try:
        with open(os.path.join(game, "RE_Kenshi.ini"), encoding="utf-8-sig") as h:
            ini = json.load(h)
        slots, over = ini["AttackSlots"], ini["AttackSlotsOverride"]
    except (OSError, ValueError, KeyError, TypeError):
        return out + ["RE_Kenshi.ini: AttackSlots not readable"]
    acts = f"the plugin value {slots} applies" if over else "the data value applies (the plugin does not override)"
    return out + [f"  RE_Kenshi.ini: AttackSlots = {slots}, AttackSlotsOverride = {json.dumps(over)} -> {acts} "
                  "(set in the game, the build does not change it)"]


def _hand(values, prefix):
    return tuple(values.get(prefix + k) for k in ("TYPE", "C", "CS", "I", "S"))


def combat_save_scan(save_dir):
    """People of a save (read only): INSTANCE_COLLECTION links the character record and its MEDICAL_STATE.
    -> None without quick.save; counts - everyone not ours; own - the player's squad; carried - whom NPCs carry; fled - the squads' flight flag."""
    if not save_dir or not os.path.isfile(os.path.join(save_dir, "quick.save")):
        return None
    import kmod
    out = {"save": os.path.basename(os.path.normpath(save_dir)), "counts": collections.Counter(), "own": [],
           "carried": collections.Counter(), "own_carry_squads": set(), "fled": None, "bad_files": 0}
    people, carriers, own_files = {}, [], set()
    for pf in sorted(glob.glob(os.path.join(save_dir, "platoon", "*.platoon"))):
        try:
            items = kmod.read(pf, strict=False).items
        except Exception:
            out["bad_files"] += 1
            continue
        by = {it.sid: it for it in items}
        for col in (it for it in items if it.type_name == "INSTANCE_COLLECTION"):
            for ins in col.instances:
                recs = {by[s].type_name: by[s] for s in ins.states if s in by}
                ch, med = recs.get("GAMESTATE_CHARACTER"), recs.get("MEDICAL_STATE")
                if ch is None:
                    continue
                c, m = ch.values, med.values if med is not None else None
                faction = c.get("owner faction ID")
                people[_hand(c, "handle")] = faction
                if faction == _PLAYER_OWNER:
                    own_files.add(os.path.splitext(os.path.basename(pf))[0])
                    out["own"].append((str(c.get("name") or "?"), m))
                    continue
                n = out["counts"]
                n["chars"] += 1
                if m is None or "unconcious" not in m or "dead" not in m:
                    n["no_medical"] += 1
                else:
                    dead = bool(m["dead"])
                    n["dead"] += dead
                    for k in ("unconcious", "coma", "incapacitated"):
                        n[k] += bool(m.get(k)) and not dead
                if "carrying" in c:
                    n["carry_field"] += 1
                    if c["carrying"]:
                        carriers.append((os.path.basename(pf), faction, _hand(c, "carrying")))
    for squad, faction, hand in carriers:   # whom they carry is looked up among all people of the save, hence after the pass
        if hand not in people:
            out["carried"]["unknown"] += 1
        elif people[hand] == faction:
            out["carried"]["own"] += 1
            out["own_carry_squads"].add(squad)
        else:
            out["carried"]["other"] += 1
    try:
        qs = kmod.read(os.path.join(save_dir, "quick.save"), strict=False)
        pls = [p.values for p in qs.items if p.type_name == "PLATOON"]
        pls = [p for p in pls if p.get("faction stringID") != _PLAYER_OWNER and p.get("platoon stringID") not in own_files]
        if pls and all("runningAwayMode" in p for p in pls):
            run = [p for p in pls if p["runningAwayMode"] and not p.get("dead")]
            town = sum(1 for p in run if any(p.get("target town" + k) for k in ("C", "CS", "I", "S")))
            out["fled"] = (len(pls), len(run), town)
    except Exception:
        pass
    return out


def _own_health(name, m):
    if m is None or "blood" not in m:
        return f"    {name}: state not readable"
    parts = [i for i in range(32) if f"flesh{i}" in m]
    bandaged = sum(1 for i in parts if (m.get(f"bandage{i}") or 0) > 0)
    flags = [label for key, label in (("dead", "DEAD"), ("coma", "coma"), ("unconcious", "unconscious"),
                                      ("incapacitated", "incapacitated")) if m.get(key)]
    low = min((m[f"flesh{i}"] for i in parts), default=None)
    return (f"    {name}: blood {m['blood']:.0f}, bleeding {m.get('bleeding') or 0:.2f}, bandaged parts {bandaged} of {len(parts)}"
            + (f", worst part {low:.0f}" if low is not None else "") + (", " + ", ".join(flags) if flags else ""))


def combat_save_lines(save_dir, cap=12):
    r = combat_save_scan(save_dir)
    if r is None:
        return ["fresh save: not found"]
    n = r["counts"]
    when = datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(save_dir, "quick.save")))
    out = [f"fresh save {r['save']} ({when:%Y-%m-%d %H:%M})" + (f", squads not parsed {r['bad_files']}" if r["bad_files"] else "")]
    if n["chars"] > n["no_medical"]:
        out.append(f"  NPCs in the save {n['chars']}: unconscious {n['unconcious']} (in a coma {n['coma']}, incapacitated {n['incapacitated']}), "
                   f"dead {n['dead']}" + (f"; without a medical record {n['no_medical']}" if n["no_medical"] else ""))
    else:
        out.append("  unconscious and dead NPCs: not readable")
    if n["carry_field"]:
        c = r["carried"]
        out.append(f"  NPC squads carrying their own: {len(r['own_carry_squads'])} (carrying their own {c['own']} people, others' {c['other']}, "
                   f"unclear whom {c['unknown']})")
    else:
        out.append("  NPC squads carrying their own: not readable")
    if r["fled"]:
        total, run, town = r["fled"]
        out.append(f"  NPC squads with the flight flag: {run} of {total}; of them with a target town {town}"
                   + ("; whether they retreat to a town is not readable" if run and not town else ""))
    else:
        out.append("  NPC squads retreating to towns: not readable")
    own = sorted(r["own"], key=lambda x: (x[1] or {}).get("blood", 0))
    out.append(f"  player's squad: fighters {len(own)} (blood in units, the maximum is not stored in the save)" if own else "  player's squad: not readable")
    out += [_own_health(name, m) for name, m in own[:cap]]
    if len(own) > cap:
        out.append(f"    ... and {len(own) - cap} more")
    return out


def combat_section():
    out = []
    for label, fn in (("constants", combat_constants_lines),
                      ("save", lambda: combat_save_lines((_session_saves(None) or [(None, None, None)])[-1][2]))):
        try:
            out += fn()
        except Exception as e:   # noqa: BLE001 - one unreadable source does not bring the report down
            out.append(f"combat, {label}: not readable ({type(e).__name__}: {e})")
    return out


def wave_signs(t0, save_root=None):
    """T-014 / T-015 (wave 26.11): signs from the session logs and the newest session save. found / missing / contradicted."""
    out = []
    rum = session_lines("rumors.log", t0)[0]
    dbg = session_lines("debug.log", t0)[0]
    saves = _session_saves(t0, save_root=save_root)
    sv = _t014_save_scan(saves[-1][2]) if saves else None

    def fmt(tid, title, items, cap=4):
        tags = [("[!] " if st == "contradicted" else "[+] " if st == "found" else "[ ] ") + lab for st, lab, _ in items]
        lines = [f"{tid} ({title}): " + "; ".join(tags)]
        lines += [f"  {'+' if st == 'found' else '!' if st == 'contradicted' else '?'} {ev}" for st, _, ev in items if ev][:cap]
        return lines

    t14 = []
    if sv:
        lim = sv["limbs"]
        t14.append(("found" if lim else "missing", f"robot limbs in NPC squads (x{sum(lim.values())})",
                    ", ".join(f"{k} {v}" for k, v in lim.most_common(5)) or None))
    else:
        t14.append(("missing", "save checks (no session save)", None))
    out += fmt("T-014", "cyber", t14)

    t15 = []
    vis = [l for l in rum if "VISIBILITY day=" in l]
    if vis:
        m = re.search(r"pct=([\d.]+)(?: ready=(\d+))?", vis[-1])
        pct = float(m.group(1)) if m else 0.0
        rdy = int(m.group(2)) if m and m.group(2) else None   # T-016: pct over ready events; none ready yet = nothing to judge
        t15.append(("missing" if rdy == 0 else "found" if pct > 15 else "contradicted" if pct <= 5.6 else "missing",
                    f"rumors VISIBILITY pct={pct}" + (f" of {rdy} ready" if rdy is not None else ""),
                    "rumors.log: " + vis[-1].split("\t")[-1][:160]))
    else:
        t15.append(("missing", "rumors VISIBILITY line", None))
    road = [l for l in rum if "town=road" in l and "speaker=journal" not in l]
    roadj = [l for l in rum if "speaker=journal" in l]
    t15.append(("found" if road else "missing", f"road delivery spoken (x{len(road)}, journal only x{len(roadj)})",
                ("rumors.log: " + road[-1].split("\t")[-1][:160]) if road else None))
    nil_el = [l for l in dbg if re.search(r"elite .*(spawn (?:nil|failed)|no squad)", l)]
    el = [l for l in dbg if re.search(r"elite .+ spawned near ", l)]
    t15.append(("found" if el else "missing", f"elite spawned with a live squad (x{len(el)}, nil {len(nil_el)})", None))
    fh = [l for l in dbg if "first hour" in l and ("dropped" in l or "spawned" in l)]
    t15.append(("found" if fh else "missing", f"first-hour band spawned or dropped with a reason (x{len(fh)})", fh[-1].split("\t")[-1][:160] if fh else None))
    out += fmt("T-015", "world visibility and start", t15)
    # T-017: engine pointers do not outlive the tick; a session with a world reload must go on and show the epoch numbers
    closed = [m.group(1) for l in dbg for m in [re.search(r"load gate: closed .*epoch (\d+)", l)] if m]
    held = [l.split("held hands valid ", 1)[1].strip() for l in dbg if "held hands valid " in l]
    t17 = [("found" if closed else "missing", f"load gate closings with epochs ({len(closed)})", ("epochs " + ", ".join(closed[:8])) if closed else None),
           ("found" if held else "missing", f"held hands checked after a new epoch ({len(held)})", "; ".join(held[:3]) if held else None)]
    out += fmt("T-017", "engine pointers", t17)
    out += fmt("T-016/T-018/T-023", "check of what was installed on 27.11", install_signs(t0, dbg, save_root=save_root), cap=9)
    return out

def data_signs_section():
    """Passive signs of the data work and squad growth, from the newest save (tools/data_signs.py)."""
    try:
        import data_signs
        return data_signs.report(town_coords=_load_town_coords())
    except Exception as e:
        return [f"data signs: cannot read ({type(e).__name__}: {e})"]


def _newest_save_dir():
    try:
        import save_report
        return save_report.latest_save()
    except Exception:
        return None


def staff_overcap(save_dir=None):
    """P5 passive sign from the newest save: worn pieces of bar and town staff (squad template of a bar, barman, shopkeeper,
    surgeon, tavern, or a resident squad: shopkeepers, residents, guards) that are T5, RELIC, of lore group relic, or power
    armour (name, or a KMM_Relics piece). -> (staff characters read, worn pieces read, [(faction, squad, item, why)], save name)."""
    save_dir = save_dir or _newest_save_dir()
    if not save_dir or not os.path.isfile(os.path.join(save_dir, "quick.save")):
        return None
    try:
        import kmod
        qs = kmod.read(os.path.join(save_dir, "quick.save"), strict=False)
        cat = {x["sid"]: x for x in json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8")).get("items", [])}
    except Exception:
        return None
    staff = {}
    for it in qs.items:
        if it.type_name != "PLATOON":
            continue
        pid = it.values.get("platoon stringID") or it.name
        sq = str(it.values.get("squad template") or "")
        if it.values.get("faction stringID") == "204-gamedata.base":
            continue
        if bool(it.values.get("is resident")) or _ACC_BAR_RX.search(sq) or _ACC_BAR_RX.search(str(pid)):
            staff[str(pid)] = (str(it.values.get("faction stringID") or "?"), sq)
    hits, worn, chars = [], 0, 0
    for pid, (fac, sq) in staff.items():
        pf = os.path.join(save_dir, "platoon", pid + ".platoon")
        if not os.path.isfile(pf):
            continue
        try:
            pm = kmod.read(pf, strict=False)
        except Exception:
            continue
        chars += sum(1 for i in pm.items if i.type_name == "GAMESTATE_CHARACTER")
        for it in pm.items:
            if it.type_name != "INVENTORY_ITEM_STATE" or str(it.values.get("section") or "") not in _ACC_WORN_SLOTS:
                continue
            sid = str(it.values.get("base data sid") or "")
            if not sid:
                continue
            worn += 1
            info = cat.get(sid) or {}
            nm = str(info.get("name") or sid)
            why = None
            if info.get("arms") in ("RELIC", "T5") or info.get("tier") == "T5":
                why = str(info.get("arms") if info.get("arms") in ("RELIC", "T5") else "T5")
            elif "relic" in str(info.get("lore_group") or "").lower():
                why = "lore relic"
            elif _ACC_PA_RX.search(nm) or "KMM_Relics.mod" in sid:
                why = "power armour"
            if why:
                hits.append((fac, sq or pid, nm, why))
    return chars, worn, hits, os.path.basename(save_dir)


def staff_lines(res=None):
    res = res if res is not None else staff_overcap()
    if res is None:
        return None, ["staff gear: no readable save"]
    chars, worn, hits, name = res
    out = [f"staff gear (save {name}): {chars} staff characters, {worn} worn pieces read, over the cap (T5, RELIC, relic lore, power armour): {len(hits)}"]
    out += [f"    {fac} / {sq}: {nm} [{why}]" for fac, sq, nm, why in hits[:5]]
    return res, out


def _combat_by_char(pdir_files):
    """name -> mean of attack, defence, dodge, over the STATS records of the platoon files (a character's STATS follows its GAMESTATE_CHARACTER)."""
    import kmod
    out, name = {}, None
    for pf in pdir_files:
        try:
            m = kmod.read(pf, strict=False)
        except Exception:
            continue
        for it in m.items:
            if it.type_name == "GAMESTATE_CHARACTER":
                name = it.name
            elif it.type_name == "STATS":
                v = [float(it.values[k]) for k in _COMBAT_KEYS if isinstance(it.values.get(k), (int, float))]
                if v:
                    out[(os.path.basename(pf), name, len(out))] = sum(v) / len(v)
    return out


def _save_day(save_dir):
    """Game day (with hour) of a save: the CAMERA record of quick.save; None when unreadable."""
    try:
        import kmod
        for it in kmod.read(os.path.join(save_dir, "quick.save"), strict=False).items:
            if it.type_name == "CAMERA" and "time day" in it.values:
                return float(it.values["time day"]) + float(it.values.get("time hour") or 0) / 24.0
    except Exception:
        pass
    return None


def growth_section(save_root=None, cap=6):
    """R16 (ADR 0012 sign): combat skills of the player squad per game day, from the saves on disk in time order (the chain of
    the newest save: saves of the same campaign are told by shared character names), and the same for gang NPCs of the first
    and last save of the chain (population means: other individuals may be in the two). No game change."""
    root = save_root if save_root is not None else SAVE_ROOT
    try:
        import kmod
    except Exception:
        return ["growth: kmod unreadable"]
    rows = []
    for t, d, path in _session_saves(None, save_root=root):
        day = _save_day(path)
        files = sorted(glob.glob(os.path.join(path, "platoon", "Nameless*.platoon")))
        if day is None or not files:
            continue
        sc = _combat_by_char(files)
        names = set()
        for pf in files:
            try:
                names |= {i.name for i in kmod.read(pf, strict=False).items if i.type_name == "GAMESTATE_CHARACTER" and i.name}
            except Exception:
                pass
        if sc:
            rows.append((t, d, path, day, names, sum(sc.values()) / len(sc), max(sc.values()), len(sc)))
    if not rows:
        return ["growth: no save with a player squad and a game day"]
    chain = [rows[-1]]
    for r in reversed(rows[:-1]):
        if len(r[4] & chain[-1][4]) * 3 >= len(chain[-1][4]) * 2 and r[3] <= chain[0][3]:  # same campaign: two thirds of the newest names
            chain.insert(0, r)
    if len(chain) < 2:
        return [f"growth: one save only ({chain[0][1]}, day {chain[0][3]:.1f}, fighters {chain[0][7]}, mean {chain[0][5]:.1f}, max {chain[0][6]:.1f}); "
                "per-day growth needs two saves of one campaign"]
    out = [f"player squad combat (attack, defence, dodge mean), {len(chain)} saves of one campaign in time order:"]
    for r in chain[-cap:]:
        out.append(f"    {r[1]}: day {r[3]:.1f}, fighters {r[7]}, mean {r[5]:.1f}, max {r[6]:.1f}")
    a, b = chain[0], chain[-1]
    dd = b[3] - a[3]
    out.append(f"  growth {a[1]} -> {b[1]}: {b[5] - a[5]:+.2f} mean over {dd:.1f} days = {(b[5] - a[5]) / dd:+.3f} per day" if dd > 0
               else "  growth: both saves are on the same game day")
    gangs = []
    for r in (a, b):
        try:
            files = []
            qs = kmod.read(os.path.join(r[2], "quick.save"), strict=False)
            for it in qs.items:
                if it.type_name == "PLATOON" and not it.values.get("is resident") and it.values.get("faction stringID") != "204-gamedata.base" \
                        and _ACC_RACKET_RX.search(str(it.values.get("squad template") or "") + str(it.name or "")):
                    f = os.path.join(r[2], "platoon", str(it.values.get("platoon stringID") or it.name) + ".platoon")
                    if os.path.isfile(f):
                        files.append(f)
            sc = _combat_by_char(files[:40])
            gangs.append((len(sc), sum(sc.values()) / len(sc) if sc else None))
        except Exception:
            gangs.append((0, None))
    if gangs[0][0] >= 5 and gangs[1][0] >= 5 and dd > 0:
        out.append(f"  gang NPCs (racket/outlaw squads, up to 40 files, population mean): {gangs[0][1]:.1f} ({gangs[0][0]} fighters) -> "
                   f"{gangs[1][1]:.1f} ({gangs[1][0]}) = {(gangs[1][1] - gangs[0][1]) / dd:+.3f} per day; the player squad mean is {b[5]:.1f}")
    else:
        out.append(f"  gang NPCs: too few racket or outlaw fighters with skills in the two saves ({gangs[0][0]} and {gangs[1][0]}, need 5)")
    return out


# ADR 0007 pillar signs (docs/decisions/0007*.md). Reader: ("log", file, substring), ("data", data_signs row id start) or
# ("fn", name handled in _sign_hit). A sign with no reader says what to read; the game modules get no new lines.
PILLARS = [
    ("P1", "passive", "squads sit in towns, outposts, ruins", [("log", "siege.log", "squads in the world ")], ""),
    ("P1", "passive", "caravans on roads", [("log", "stock.log", "TRADE porter carried"), ("log", "debug.log", "caravan wait:"),
                                            ("log", "debug.log", "caravan escort:")], ""),
    ("P1", "passive", "stalls restocked, prices follow shortage", [("log", "tempo.log", "RESTOCK day"), ("log", "tempo.log", "TILL town")], ""),
    ("P1", "random", "NPC-vs-NPC fight or capture away from the player", [("log", "deeds.log", "deed: captured npc "),
                                                                          ("log", "debug.log", "-> Traces raid"), ("log", "siege.log", "campaign fired")], ""),
    ("P2", "passive", "hunter squads near roads", [("log", "probe.log", "PROBE hunters_near ok"), ("log", "herds.log", "hunt of "),
                                                   ("data", "road hunters")], ""),
    ("P2", "random", "NPC captured or carried by hunters", [("log", "outlaws.log", "captive carried"), ("log", "outlaws.log", "captive taken"),
                                                            ("data", "road captive")], ""),
    ("P2", "random", "ambush on a hot road", [("log", "predators.log", "ambush "), ("log", "debug.log", "hazard cell +")], ""),
    ("P3", "passive", "bar talk and chronicle lines", [("log", "rumors.log", "told event="), ("log", "rumors.log", "smalltalk town="),
                                                       ("log", "nemesis.log", "chronicle: addMessage ok")], ""),
    ("P3", "passive", "boss blueprints and WANTED posters in the data", [("data", "A07 poster"), ("data", "A11")], ""),
    ("P3", "random", "a boss dies, survivors, marauders or a revenge campaign follow", [("log", "nemesis.log", "leader_fell:"),
                                                                                       ("log", "nemesis.log", "nemesis_dead"), ("log", "siege.log", "campaign fired")], ""),
    ("P4", "passive", "named NPCs with rank and persistent squad (Nemesis)", [("log", "nemesis.log", "nemesis_born"),
                                                                              ("log", "nemesis.log", "nemesis_npc_named"), ("log", "nemesis.log", "npc persistent ok")], ""),
    ("P4", "passive", "elite guards at rich towns", [("log", "debug.log", "elite gate "), ("log", "debug.log", "native gate open")], ""),
    ("P4", "random", "a defeated rival meets the player again", [("log", "chronicle.log", "nemesis_beat_again"), ("log", "fates.log", "memory LT_"),
                                                                 ("fn", "rematch")], ""),
    ("P4", "random", "combat skills rise after strong fights", [("fn", "skills")], ""),
    ("P5", "passive", "bars and town staff wear no RELIC, T5 or power armour", [("fn", "staff")], ""),
    ("P5", "passive", "guards at gates", [("log", "veterans.log", "gate open"), ("log", "veterans.log", "settled ")], ""),
    ("P5", "random", "a raid or siege at the walls", [("log", "siege.log", "campaign fired"), ("log", "debug.log", "-> Traces raid")], ""),
    ("P5", "random", "a fight inside the walls only after a breakthrough", [("fn", "walls")],
     "the pairs inside are counted, whether a breakthrough came first is not read"),
]
# signs of docs/state.md "Passive signs to read next" that live only in the build report (stream counters) or in memory:
STATE_NO_READER = [
    ("town_folk_*, liv_bribe_*, liv_rank_*, cyber_robot_*, wild_age_*, night_skip_wanderer, base_raids_offers_enemy",
     "build-report counters (data), not a game sign: read in the build report"),
    ("war_held", "in-memory counter of Rumors (R.vstat); no log line carries it"),
    ("rel_vanilla_skip, pact_base_skip, wallet_skipped, caged_unfed, own_shift, ripple_clamped, sold_rel, rich_cats, base_fail, legendary_*",
     "in-memory stats of Conductor, Traces, Tempo, Bridge, Cut; no log line carries them"),
]


def _run_lines(f, run):
    ls, mode = session_lines(f, run["start"])
    if mode == "ts":
        return window_lines(f, run["start"], run["next"])
    return ls   # a log without time marks cannot be cut by launch: the whole window


def _sign_hit(rd, runs, ctx):
    """-> (seen per launch as a list of bools, evidence line)."""
    if rd[0] == "log":
        per, ev = [], ""
        for r in runs:
            h = [l for l in _run_lines(rd[1], r) if rd[2] in l]
            per.append(bool(h))
            if h:
                ev = h[-1][:170].strip()
        return per, (f"{rd[1]}: {ev}" if ev else "")
    if rd[0] == "data":
        got = [l for l in ctx["data"] if l.startswith(rd[1]) and ": seen" in l]
        return [bool(got)] * len(runs), ((got[0][:170] + " (newest save)") if got else "")
    if rd[1] == "rematch":
        m = re.search(r"rematches (\d+)", ctx["p4"][0]) if ctx["p4"] else None
        n = int(m.group(1)) if m else 0
        return [n > 0] * len(runs), (f"P4 section: rematches {n}" if n else "")
    if rd[1] == "skills":
        for l in ctx["p4"]:
            m = re.search(r"\(([+-][\d.]+)\), max", l)
            if m and float(m.group(1)) > 0:
                return [True] * len(runs), "P4 section: " + l.strip()[:170]
        return [False] * len(runs), ""
    if rd[1] == "staff":
        r = ctx.get("staff")
        ok = bool(r) and r[0] > 0 and not r[2]
        return [ok] * len(runs), (f"newest save {r[3]}: {r[0]} staff characters, {r[1]} worn pieces, none over the cap" if ok else "")
    if rd[1] == "walls":
        m = re.search(r"inside walls: (\d+)", ctx["walls"][0]) if ctx["walls"] else None
        n = int(m.group(1)) if m else 0
        return [n > 0] * len(runs), (f"walls section: {n} brawls inside" if n else "")
    return [False] * len(runs), ""


def sessions_count(runs):
    """Readiness criterion 1 (ADR 0007): per launch minutes, game days, crash, KMM Lua errors, in-session load."""
    out, rows = [], []
    for r in runs:
        mins = (r["last"] - r["start"]).total_seconds() / 60
        days = []
        for f in ("outlaws.log", "fates.log", "nemesis.log"):
            for l in _run_lines(f, r):
                m = _DAY_BRACKET.search(l)
                if m:
                    days.append(int(m.group(1)))
        span = (max(days) - min(days)) if days else 0
        crash = crash_evidence(r)[0].endswith("CRASH")
        errs = sum(1 for f in _kmm_logs() for l in window_lines(f, r["start"], r["next"]) if re.search(r"(?i)\berror\b|traceback|attempt to", l))
        loads = sum(1 for l in window_lines("KenshiLua.log", r["start"], r["next"]) if "world state loaded via" in l or "loaded via index" in l)
        rows.append((mins, span, crash, errs, loads))
        out.append(f"  launch {r['n']} {r['start']:%m-%d %H:%M}: {mins:.0f} min, game days {span}"
                   + (f" (day {min(days)}..{max(days)})" if days else " (no day marks)")
                   + f", crash {'YES' if crash else 'no'}, KMM errors {errs}, world loads {loads}")
    last = rows[-3:]
    if len(last) < 3:
        out.append(f"  criterion 1: {len(last)} launch(es) in the window, three ordinary sessions in a row are needed")
        return out
    yn = lambda b: "yes" if b else "NO"
    out.append(f"  criterion 1 over the last 3 launches: each >= 60 min {yn(all(x[0] >= 60 for x in last))}, "
               f"game days >= 30 ({sum(x[1] for x in last)}) {yn(sum(x[1] for x in last) >= 30)}, "
               f"no crash and no KMM error {yn(not any(x[2] or x[3] for x in last))}, an in-session load {yn(any(x[4] >= 2 for x in last))}"
               " (game days: [day N] marks of the Nemesis, Outlaws and Fates logs)")
    return out


def pillars_section(t0, runs, data_lines=None):
    """ADR 0007: per pillar every passive and random sign, seen or not, with its proof; criterion 1 (sessions) first."""
    runs = runs or [{"n": 1, "start": t0, "next": None, "last": t0, "bare": False}]
    out = ["sessions (ADR 0007 criterion 1):"] + sessions_count(runs)
    try:
        p4 = p4_rivals(t0)
    except Exception:
        p4 = []
    try:
        walls = walls_fights(t0)
    except Exception:
        walls = []
    staff, staff_out = staff_lines()
    ctx = {"data": data_lines if data_lines is not None else data_signs_section(), "p4": p4, "walls": walls, "staff": staff}
    out.append(f"pillar signs over {len(runs)} launch(es); a passive sign counts when seen in every one of the 3 sessions, "
               "a random one when seen once (criterion 2):")
    miss = []
    for pil, kind, label, readers, note in PILLARS:
        if not readers:
            out.append(f"  {pil} {kind} {label}: no reader ({note})")
            continue
        per, ev = None, ""
        for rd in readers:
            pr, e = _sign_hit(rd, runs, ctx)
            per = pr if per is None else [a or b for a, b in zip(per, pr)]
            ev = ev or e
        k = sum(per)
        if k:
            out.append(f"  {pil} {kind} {label}: seen {k}/{len(runs)} launches; {ev}" + (f" ({note})" if note else ""))
        else:
            if readers[0][1:] == ("staff",):
                out.append(f"  {pil} {kind} {label}: BROKEN or no save: pieces over the cap are listed under 'staff gear' below")
                miss.append(f"{pil} {label}")
                continue
            out.append(f"  {pil} {kind} {label}: not seen; reads: " + ", ".join(rd[1] + (" " + rd[2] if len(rd) > 2 else "") for rd in readers))
            miss.append(f"{pil} {label}")
    out += staff_out
    out.append("not seen: " + ("; ".join(miss) if miss else "none"))
    out.append("state.md signs with no log reader:")
    out += [f"  {a}: {b}" for a, b in STATE_NO_READER]
    out.append("state.md signs with a marker (module markers above): journal echo, hazard cell, caravan wait, caravan escort, "
               "assassin order, assassin sent, PAY PROBE, wpn probe, wpn FAIL, hook call reached Lua, PROBE r12_recruiting, PROBE l13_bail")
    return out


def main():
    vault_lines = vault_section()
    since_t = since_arg(sys.argv[1:]) or last_report_time()
    every = launches()
    sel, note = select_launches(every, since_t)
    t0 = sel[0]["start"] if sel else session_start()
    parts = [f"=== session report (start {t0}; {note}) ==="]
    for r in sel:
        parts += launch_section(r, len(every))
    if not sel:
        parts += ["--- health ---", run_tool("health.py").strip()]
    if len(sel) > 1:
        parts.append(f"The sections below cover all these runs together (since {t0:%Y-%m-%d %H:%M:%S}); "
                     "the KenshiLua.log lines in them are only of the live log (copies are analysed above, per run).")
    parts += ["--- self-check (logs/probe.log, KMM_Probe) ---"] + probe_section(t0)
    parts += ["--- module activity ---"] + activity(t0)
    inst, src = installed_time()
    parts += [f"--- modules: tries and obstacles since {'the install ' + format(inst, '%Y-%m-%d %H:%M:%S') + ' (' + src + ')' if inst else 'the start of the window (no install time)'} ---"]
    parts += module_section([r["start"] for r in every], inst or t0)
    parts += ["--- KMM modules (session logs, markers, crash guard) ---"] + modules(t0)
    parts += ["--- task acceptance (T-004..T-013) ---"] + acceptance_signs(t0)
    parts += ["--- wave 26.11 (T-014, T-015, T-017) and the check of what was installed on 27.11 (T-016, T-018, T-023) ---"] + wave_signs(t0)
    parts += ["--- brawls inside walls (T-007) ---"] + walls_fights(t0)
    parts += ["--- P4: growth through rivals (T-013) ---"] + p4_rivals(t0)
    parts += ["--- R16: growth of combat skills by saves (ADR 0012) ---"] + growth_section()
    parts += ["--- combat signs (ADR 0008): constants of the installed build and a fresh save ---"] + combat_section()
    parts += ["--- performance: Stock / Traces / quanta (T-013) ---"] + perf_section(t0)
    drv = driver_events(t0)
    parts += ["--- Windows log: driver and crashes ---"] + drv
    parts += ["--- health and protections (save vault, foreign mods, save growth) ---"] + vault_lines
    parts += [foreign_mods_changed()] + health_section(drv, write="--no-offsets" not in sys.argv)
    parts += ["--- NPC clothing (fresh save) ---", run_tool("save_report.py").strip(), gear_freq_line()]
    ds = data_signs_section()
    parts += ["--- data signs (newest save) ---"] + ds
    parts += ["--- pillars (ADR 0007) ---"] + pillars_section(t0, sel, ds)
    parts += ["--- world engine by session saves ---"] + runtime_off() + world_unseen(t0) + world_by_saves(t0)
    txt = "\n".join(parts)
    open(os.path.join(LOGS, "session_last.txt"), "w", encoding="utf-8").write(txt)
    if "--no-offsets" not in sys.argv:
        save_offsets()
    print(txt)


if __name__ == "__main__":
    main()
