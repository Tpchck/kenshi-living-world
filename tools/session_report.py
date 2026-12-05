"""Отчёт после игровой сессии (только чтение, игру не запускает): одна команда вместо ручного разбора.
python tools\\session_report.py   -> печать + logs\\session_last.txt
Отчёт берёт все запуски после прошлого отчёта: у каждого окно, здоровье и следы краша. Переписанные логи берутся из копий
плагина (logs/crash_keep/<дата_время>/, logs/exit_keep/1..3/) и из crashDump zip (kenshi.log, kenshi_info.log); чего нет
нигде, названо потерянным. Остальные разделы считаются с начала первого из этих запусков.
Разделы: запуски; health (логи, краши, отключения модулей); самопроверка (KMM_Probe: fail/absent, итог, сравнение с прошлой сессией); активность модулей по debug.log/chronicle за последнюю сессию;
признаки боя (боевые константы и AttackSlots
установленной сборки, люди свежего сейва); журнал Windows (драйвер, крэши kenshi); одежда NPC по свежему сейву (save_report).
Маркеры: [+] подтверждено, [!] СЛОМАНО (явный отказ в логе), [0] строки есть, но значение везде 0, [ ] строк нет; ≈ — лог без меток
времени посчитан целиком. Логи без меток (chronicle) режутся по размеру на момент прошлого отчёта (logs/session_offsets.json).
Всплески >= 5 одинаковых строк в секунду (офлайн-тесты) в счёт не идут. Маркеры сверяет с исходниками tools/test/test_session_report.py.
  --since "ГГГГ-ММ-ДД ЧЧ:ММ"   запуски с этого времени (вместо «после прошлого отчёта»)
  --since install             все запуски после последней установки (stamp rules/installed_manifest.json, иначе снимок backup/releases)
Раздел «модули с последней установки» (строки KMM_Gov «mod»/«why» из debug.log) всегда берёт окно установки.
  --no-offsets   не записывать размеры логов (повторный разбор той же сессии)"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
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
GAME_DIR = r"C:\Program Files (x86)\Steam\steamapps\common\Kenshi"
LUALOG = r"C:\Program Files (x86)\Steam\steamapps\workshop\content\233860\3817000612\logs\KenshiLua.log"
PY = [sys.executable, "-I", "-X", "utf8"]


def run_tool(script):
    r = subprocess.run(PY + [os.path.join(ROOT, "tools", script)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (r.stdout or "") + (r.stderr or "")


def session_start():
    """Начало последней сессии = время первой строки KenshiLua.log (лог пишется заново при каждом запуске)."""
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
            rest.append(f"{label}: нет файла")
            continue
        where = _place(t, run)
        if where == "in":
            size = os.path.getsize(path)
            note = f"{os.path.basename(path)} {t:%Y-%m-%d %H:%M:%S}, {size} байт" + (" (пустой)" if not size else "")
            if label.endswith(".txt"):
                note += ": " + _first_line(path)[:200]
            found.append(f"{label}: {note}")
        elif where == "later" and label.endswith(".txt") and kept_txt:
            rest.append(f"{label}: перезаписан позже, запись этого запуска — в копии crash_keep")
        elif where == "later":
            lost.append(f"{label}: ПОТЕРЯНО — перезаписан позже ({t:%Y-%m-%d %H:%M:%S}), падал ли этот запуск, по нему не узнать")
        else:
            rest.append(f"{label}: в этом окне не писался (последний {t:%Y-%m-%d %H:%M:%S})")
    verdict = "КРАШ" if found else "неизвестно (записи перезаписаны)" if lost else "записей о краше нет"
    return [f"краш: {verdict}"] + ["  " + x for x in found + lost + rest]


WORKER_DEAF = re.compile(r"worker thread.*(no handler|none is registered)", re.I)


def worker_deaf(lines):
    """Lines of KenshiLua.log that say an event was raised on a worker thread and no handler is registered for it."""
    return [l for l in lines if WORKER_DEAF.search(l)]


def lua_summary(lines):
    """Short reading of one KenshiLua.log."""
    err = [l for l in lines if "[ERROR]" in l or "[ERR]" in l]
    off = [l for l in lines if "disabled until restart" in l]
    out = [f"    строк {len(lines)}, ошибок [ERROR] {len(err)}, отключений до перезапуска {len(off)}, "
           f"предупреждений [WARN] {sum('[WARN]' in l for l in lines)}"]
    out += ["    ! " + l.strip()[:200] for l in (err + [x for x in off if x not in err])[:5]]
    out += ["    ERROR worker-thread event with no handler (register it with { workerThread = true }): " + l.strip()[:200] for l in worker_deaf(lines)]
    if lines:
        out.append("    последняя: " + lines[-1].strip()[:200])
    return out


ENGINE_CRASH = re.compile(r"access violation|unhandled|assertion|fatal|crash dump|stack trace|0xC0000|RenderingAPIException|887a000[56]|"
                          r"blitToMemory failed|purecall|device (hung|removed)", re.I)   # 30.11: a GPU hang shows only as these


def engine_summary(lines):
    """Short reading of one kenshi.log (the crash signs of tools/health.py)."""
    bad = [l for l in lines if ENGINE_CRASH.search(l)]
    out = [f"    строк {len(lines)}, до {lines[-1][:8] if lines else '?'}, признаков краша {len(bad)}"]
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
            src, lines = "ещё держит этот запуск (следующий его не переписал)", _read_lines(path)
        else:
            copy = next((c["files"][name] for c in copies if name in c["files"]), None)   # an exit copy is the whole log
            if copy:
                src, lines = "копия " + _shown(copy), _read_lines(copy)
            elif name == "kenshi.log" and dump_of(run):
                lines = _zip_lines(dump_of(run), name)
                if lines is not None:
                    src = "из " + os.path.basename(dump_of(run)) + " (там же kenshi_info.log)"
        if src is None:
            (lost if where == "later" else missing).append(name)
            continue
        out.append(f"{name}: {src}")
        if summary and lines is not None:
            out += summary(lines)
    if lost:
        out.append("ПОТЕРЯНО (перезаписано более поздним запуском, копии нет): " + ", ".join(lost)
                   + " — что было только в них, для этого окна неизвестно")
    if missing:
        out.append("в этом окне не писались или их нет: " + ", ".join(missing))
    return live_lua, out


def launch_section(run, total):
    """One launch: window, crash evidence, health."""
    t0, t1 = run["start"], run["next"]
    mins = (run["last"] - t0).total_seconds() / 60
    out = [f"--- запуск {run['n']}/{total}: {t0:%Y-%m-%d %H:%M:%S} .. {run['last']:%Y-%m-%d %H:%M:%S} (строки логов за {mins:.0f} мин"
           + (f"; следующий запуск {t1:%H:%M:%S}" if t1 else "; последний запуск") + ") ---"]
    if run["bare"]:
        out.append("строк логов KMM нет: запуск закончился до загрузки скриптов")
    out += crash_evidence(run)
    has_lua, notes = game_logs(run)
    out += notes
    if not t1:   # health.py reads whatever the truncated logs hold: that is the latest launch
        if not has_lua:
            out.append("в health ниже KenshiLua.log — не этого запуска")
        out.append(run_tool("health.py").strip())
    out += health_registry(t0, t1)
    err = [f"{f}: {l.strip()[:200]}" for f in _kmm_logs() for l in window_lines(f, t0, t1)
           if re.search(r"(?i)\berror\b|traceback|attempt to", l)]
    out.append(f"строки с ошибками в логах KMM за окно: {len(err)}")
    out += ["    ! " + x for x in err[:5]]
    ps = [p for p in probe_passes() if p["t"] and p["t"] >= t0 and (not t1 or p["t"] < t1)]
    out.append("самопроверка за окно: " + ("; ".join(f"{p['t']:%H:%M:%S} {p['summ']}" for p in ps[-4:]) if ps else "проходов нет"))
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
            sys.exit("--since install: времени установки нет (rules/installed_manifest.json, backup/releases)")
        return t
    try:
        return datetime.datetime.fromisoformat(val.strip())
    except ValueError:
        sys.exit(f"--since: не разобрать «{val}», нужно \"ГГГГ-ММ-ДД ЧЧ:ММ\"")


def select_launches(runs, since):
    """-> (launches with anything at or after `since`, note). Without a bound, or when nothing is that new: the latest one."""
    if not runs:
        return [], "запусков в логах не найдено"
    if since is None:
        return runs[-1:], "прошлого отчёта нет: показан последний запуск"
    sel = [r for r in runs if r["last"] >= since or r["start"] >= since]
    if not sel:
        return runs[-1:], f"запусков после {since:%Y-%m-%d %H:%M:%S} нет: показан последний"
    return sel, f"запуски после {since:%Y-%m-%d %H:%M:%S}: {len(sel)}"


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
        return ["сводок модулей в окне нет (KMM_Gov пишет их через 5 минут игры и при сохранении)"]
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
                line = f"{name} [{runs[-1]['state']}]: запусков {len(runs)}, попыток {tries}, успехов {ok}"
                if last:
                    line += f"; последняя помеха: {last}"
                if causes:
                    line += "; помехи: " + ", ".join(f"{k} {v}" for k, v in causes.most_common(6))
                out.append(line)
                if runs[-1]["stats"] not in ("", "all 0"):
                    out.append("    счётчики последнего запуска: " + runs[-1]["stats"][:260])
        else:
            out.append(f"{name}: сводки нет, только строки why")
        out += ["    why " + x[:200] for x in why.get(name, [])[-whys:]]
    if idle:
        out.append("без попыток, помех и счётчиков: " + ", ".join(idle))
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
    out.append("debug.log за сессию: " + (", ".join(f"{k} x{v}" for k, v in tags.most_common(14)) or "пусто"))
    out += health_registry(t0)
    if os.path.exists(os.path.join(LOGS, "chronicle.log")):   # T-001 F: только строки этой сессии (лог без меток режется по смещению)
        cl, cmode = session_lines("chronicle.log", t0)
        kinds = collections.Counter(l.split("\t")[2] for l in cl if l.count("\t") >= 3)
        out.append("хроника мира за сессию (типы событий" + (", ≈ весь файл" if cmode == "approx" else "") + "): "
                   + (", ".join(f"{k} {v}" for k, v in kinds.most_common(12)) or "пусто"))
    lua = "\n".join(session_lines("KenshiLua.log", t0)[0])
    out.append(f"KenshiLua: реплик диалогового моста {lua.count('DialogueScriptBridge: Triggered')}, решений дипломатии {lua.count('[KMM_Diplo] decision')}, "
               f"ошибок {len(re.findall(r'(?i)\berror\b|attempt to|bad argument', lua))}")
    return out


STATE = os.path.join(ROOT, "state")
# что должно появиться в логах, если модуль реально работает в игре (файл, подстрока, смысл)
MARKERS = [
    ("debug.log", ": OFF (", "ВНИМАНИЕ: реестр здоровья выключил механику навсегда (noapi/crash) — смотреть строку"),
    ("debug.log", "-> pause", "ПАУЗА: реестр здоровья — отказ механики, пауза и повтор (не навсегда)"),
    ("tempo.log", "PAUSED", "ПАУЗА: темп лавок — отказ шага, пауза реестра"),
    ("debug.log", "recovered after", "реестр здоровья: механика восстановилась после паузы"),
    ("debug.log", "health: ok", "реестр здоровья: сводка KMM_Gov (есть механики не в ok)"),
    ("probe.log", "PROBE summary", "самопроверка: проход завершён (итог ok/fail/absent — раздел «Самопроверка»)"),
    ("probe.log", "PROBE internal fail", "ВНИМАНИЕ: модуль самопроверки выключился ошибкой"),
    ("debug.log", "override registered at load", "побеждённый лежит: перехват ядра зарегистрирован при загрузке"),
    ("debug.log", "override calls=", "побеждённый лежит: сколько раз ядро спросило (calls>0 и asks>0 — окно работает)", r"override calls=(\d+)"),
    ("debug.log", "dropped:", "след Traces отменён: игрок ушёл от места планирования"),
    ("debug.log", "hookbus day:", "шина хуков Gov: сутки со счётчиками уведомлений движка (hookbus day: name=n)"),
    ("debug.log", "herald said:", "глашатай: житель сказал игроку о событии мира (ok=)"),
    ("debug.log", "PACE: player squad down", "темп: отряд игрока лёг — враждебные встречи ждут"),
    ("nemesis.log", "beaten:", "побеждённый: персонаж игрока лёг — кто победил (соперник из этого или нет)"),
    ("nemesis.log", "-> contempt", "соперник презрел слабый отряд игрока без добычи (ушёл, не напал)"),
    ("debug.log", "PROSPERITY disabled forever", "ВНИМАНИЕ: вызов процветания уронил игру в прошлый раз — выключен навсегда"),
    ("relicrace.log", "ruinloot probe", "руины: проба переноса/удаления лута из ящиков ok/FAIL"),
    ("relicrace.log", "ruinloot moved", "руины: искатели вынесли лут — он у лидера (убей и забери)"),
    ("relicrace.log", "ruinloot removed", "руины: экспедиция вскрыла руины — ящики беднеют"),
    ("relicrace.log", "DISABLED forever", "ВНИМАНИЕ: разбор руин выключен навсегда"),
    ("relicrace.log", "free containers", "руины: ящиков без хозяина у места (0 при owned>0 — разбор руин пуст)", r"free containers (\d+)"),
    ("debug.log", "KO hold:", "окно после нокаута: побеждённый не встаёт (связать/обыскать/добить)"),
    ("debug.log", "KO release:", "окно после нокаута: отпущен (asks= — частота override ядра)", r"asks=(\d+)"),
    ("debug.log", "via=native+timer", "T-001 A: окно нокаута использовало и нативный хук, и запасной таймер"),
    ("debug.log", "via=timer", "T-001 A: окно нокаута держит запасной рычаг ядра knockoutForceTimer (хука нет)"),
    ("debug.log", "; clock qpc", "T-001 D: KMM_Gov меряет таймером QPC плагина (не os.clock 1 мс)"),
    ("debug.log", ", by data ", "T-001 E: бегство по run away ratio фракции (данные)"),
    ("debug.log", "state saved ", "T-001 G: дирижёр записал состояние частями (name= должно совпасть с папкой сейва)"),
    ("debug.log", "loaded via index (", "T-001 G: дирижёр прочитал состояние из частей сейва"),
    ("debug.log", "-> match", "T-001 G: имя сейва в момент записи совпало с загруженным"),
    ("debug.log", "-> lag", "ВНИМАНИЕ: T-001 G: имя сейва в момент записи отстаёт (SaveManager.name) — смотреть строку name check"),
    ("stock.log", "slow quantum", "T-001 H: квант склада дольше 8 мс — какой проход (scan/traders/sales)"),
    ("debug.log", "shelter: ", "T-003 укрытие: отряд после бегства ищет город (-> город (тип, дистанция) = только targetTown, пакет свой; has none / failed — причина)"),
    ("debug.log", "shelter skip: ", "T-003 укрытие: пропуски по причине (все not a shelter template — шаблон отряда читается неверно)"),
    ("debug.log", "shelter walk: ", "T-003 укрытие: через 60-120 с отряд идёт к городу (d0 -> d1, d1 < d0) и какой пакет на нём"),
    ("debug.log", "back on its feet", "T-016 перегруппировка: бежавший отряд снова на ногах вне боя (пакет при бегстве -> сейчас)"),
    ("debug.log", "not seen standing within", "T-016 перегруппировка: бежавший отряд не встал за окно (ушёл из зоны, рассеян или погиб)"),
    ("debug.log", "native call shelter_", "T-003 укрытие: вызов движка выключен крэш-сторожем (прошлая сессия упала в нём)"),
    ("debug.log", "native gate open", "T-003 элита: модуль открыл замок special squads (фракция богата И игрок её враг; один замок)"),
    ("KenshiLua.log", "DUEL offer added", "поединок: лидерам-конкурентам добавлена реплика вызова"),
    ("KenshiLua.log", "DUEL start", "поединок: вызов принят, бой до нокаута"),
    ("KenshiLua.log", "DUEL end", "поединок: исход (победа/поражение/убийство/таймаут)"),
    ("KenshiLua.log", "DUEL clear", "поединок: временная вражда снята"),
    ("debug.log", "PROSPERITY probe", "процветание: проба notifySquadDefeated ok/FAIL"),
    ("debug.log", "PROSPERITY defeated:", "процветание: разгром отряда снизил процветание фракции в ядре"),
    ("debug.log", "PROSPERITY no effect", "процветание: вызов ядра без эффекта — вызовы прекращены"),
    ("deeds.log", "notifyCrimeWitnessed hook registered", "свидетели: колбэк ядра подключён"),
    ("deeds.log", "crime seen:", "свидетели: ядро засекло преступление игрока"),
    ("deeds.log", "witness:", "свидетели: дело игрока seen/unseen (без свидетеля — нет слуха и памяти)"),
    ("nemesis.log", "appraise: app=", "соперник оценил видимую силу отряда игрока -> attack/parley/withdraw"),
    ("nemesis.log", "appraise: off until restart", "ВНИМАНИЕ: оценка силы соперником выключена"),
    ("recruitrace.log", "merc hired", "перекупка наёмников: конкурент нанял охрану (setContractJob)"),
    ("recruitrace.log", "contract FAIL", "перекупка наёмников: контракт не встал"),
    ("recruitrace.log", "disabled", "ВНИМАНИЕ: рычаг гонки за людьми выключен"),
    ("outlaws.log", "captive scan:", "перехват пленника: читается ли isCarryingSomething (сколько NPC проверено)"),
    ("outlaws.log", "captive carried", "перехват пленника: охотник несёт разыскиваемого — слух"),
    ("outlaws.log", "captive taken", "перехват пленника: игрок отбил пленника у охотника"),
    ("outlaws.log", "captive watch disabled", "ВНИМАНИЕ: перехват пленника выключился ошибкой"),
    ("recruitrace.log", "race start", "гонка за рекрутом: конкурент положил глаз на лучшего рекрута бара"),
    ("recruitrace.log", "recruit taken", "гонка за рекрутом: конкурент увёл рекрута (setFaction)"),
    ("recruitrace.log", "recruit pool full", "гонка за рекрутом: пул заполнен, освобождение ждёт выгрузки отряда"),
    ("recruitrace.log", "squad stays temporary", "гонка за рекрутом: отряд не стал постоянным"),
    ("recruitrace.log", "recruit cancel by player", "гонка за рекрутом: игрок нанял первым"),
    ("recruitrace.log", "setFaction FAIL", "ВНИМАНИЕ: setFaction не сработал — гонка выключена (state/recruitrace.off)"),
    ("debug.log", ": pkg ok", "отряды Traces: ванильный пакет ИИ поставлен (ядро ведёт к цели)"),
    ("debug.log", "engine keeps the squad off-screen", "отряды Traces: караван/беженцы стали постоянными (живут вне видимости)"),
    ("debug.log", "native error:", "ВНИМАНИЕ: ошибка в ведении отрядов Traces ядром"),
    ("siege.log", "squads in the world ", "T-003 осада: отряды прошлых дней ещё в мире — заказаны только недостающие"),
    ("debug.log", "persistent FAIL cap ext", "T-003 пул ext полон при спавне: отряд модуля остался временным"),
    ("debug.log", "persistent FAIL cap keep", "T-003 пул keep полон при спавне: банда героя осталась временной"),
    ("debug.log", "persistent pool ", "T-003 пул постоянных полон: заявка модуля отклонена или снята, временного отряда нет"),
    ("debug.log", "native release ext:", "T-003 отряд модуля отпущен по сроку (снова временный)"),
    ("debug.log", "native unkeep ", "T-003 банда пережила героя: из пула keep в ext (состарится)"),
    ("debug.log", "reused by the engine", "T-003 ключ платуна занят движком под другой отряд: не наш, считаем промахом"),
    ("debug.log", "campaign: base outcome", "рейд на базу: исход кампании (repelled/sacked/unattended)"),
    ("debug.log", "-> Traces raid", "рейд на базу: кампания не пошла — старый спавн"),
    ("stock.log", "U3 starve", "голод города: производственная постройка остановлена (ванильный STARVED)"),
    ("stock.log", "U3 restore", "голод города: постройка снова работает (изобилие/уход игрока)"),
    ("stock.log", "U3 off", "ВНИМАНИЕ: голод построек выключился ошибкой"),
    ("stock.log", "TRADE porter carried", "T-003 носильщик донёс вещь мастерской до лавки или каравана ногами"),
    ("stock.log", "TRADE porter did not reach", "T-003 носильщик не дошёл до торговца за срок (вещь осталась у него)"),
    ("debug.log", "[KMM_Town] walk ", "ВНИМАНИЕ: приказ носильщику идти упал (шаг walk на паузе)"),
    ("rumors.log", "journal echo ok", "журнал: первая строка дня показана и на экране (journal echo)"),
    ("rumors.log", "journal echo FAILED", "ВНИМАНИЕ: журнал: показ на экране не прошёл (канал выключен)"),
    ("debug.log", "hazard cell +", "Traces: клетка опасности дороги добавлена (потери каравана)"),
    ("debug.log", "caravan wait:", "Traces: караван ждёт на опасной дороге"),
    ("debug.log", "caravan escort:", "Traces: фракция шлёт охрану рядом с караваном"),
    ("debug.log", "assassin order:", "Traces: фракция заказала убийцу (кому)"),
    ("debug.log", "assassin sent:", "Traces: убийца отправлен за целью"),
    ("debug.log", "PAY PROBE:", "диалоговый скрипт платы: первый вызов дошёл (PAY PROBE)"),
    ("debug.log", "wpn probe", "Traces: проба чтения оружия (что вернул движок)"),
    ("debug.log", "wpn FAIL", "ВНИМАНИЕ: Traces: оружие не выдано или не возвращено (wpn FAIL)"),
    ("deeds.log", "hook call reached Lua", "хук на рабочем потоке дошёл до Lua (Deeds)"),
    ("nemesis.log", "hook call reached Lua", "хук на рабочем потоке дошёл до Lua (Nemesis)"),
    ("probe.log", "r12_recruiting said", "проба R12: реплика найма сказана (окно найма, вступление в сейве)"),
    ("probe.log", "l13_bail said", "проба L13: реплика выкупа сказана (окно клетки, освобождённый в сейве)"),
    ("veterans.log", "on: subscribed", "T-003 ветераны: модуль слушает бои дирижёра"),
    ("veterans.log", "gates: ", "T-003 ветераны: замков баров из traces.json (gates=)", r"gates: (\d+)"),
    ("veterans.log", "settled ", "T-003 ветераны: выжившие после боя осели в пуле города"),
    ("veterans.log", "gate open", "T-003 ветераны: замок бара открыт — ядро сажает отряд ветеранов в бар"),
    ("veterans.log", "gate closed", "T-003 ветераны: пул города опустел — замок закрыт"),
    ("veterans.log", "ws_set refused", "ВНИМАНИЕ: T-003 ветераны: плагин не принял замок бара"),
    ("veterans.log", "disabled until restart", "ВНИМАНИЕ: ветераны выключились ошибкой"),
    ("probe.log", "PROBE hunters_near ok", "T-003 охотничий мир: охотничьи отряды (пакет охотника) около игрока при старте сессии", r"hunters=(\d+)"),
    ("probe.log", "PROBE shelter_town ok", "T-003 укрытие: поиск города ядром работает (FactionWarMgr:getNearestTown, тип города)"),
    ("probe.log", "PROBE veterans_gate ok", "T-003 ветераны: ядро спрашивает плагин о замках (hits>0 при открытом замке — замок действует на спавн)", r"hits=(\d+)"),
    ("fates.log", "persistent key", "T-003 судьбы: отряд героя стал постоянным (живёт вне видимости)"),
    ("fates.log", "NOT persistent", "ВНИМАНИЕ: T-003 судьбы: отряд героя не стал постоянным (Traces отказал)"),
    ("fates.log", "left the persistent registry", "T-003 судьбы: ядро потеряло отряд героя вне видимости — герой пал"),
    ("fates.log", "world changed", "судьбы: смена мира, живые отряды сброшены"),
    ("fates.log", "deed bounty +", "судьбы: дело конкурента подняло его награду"),
    ("fates.log", "justice:", "судьбы: конкурент пойман, награда закрыта"),
    ("fates.log", "memory LT_", "судьбы: конкурент запомнил игрока при повторной встрече"),
    ("fates.log", "link waits", "ВНИМАНИЕ: связка судеб с Outlaws не активна"),
    ("fates.log", "link idle", "ВНИМАНИЕ: связка судеб с Nemesis не активна"),
    ("herds.log", "data: ", "T-003 стада: данные herds.json загружены"),
    ("herds.log", "herd of ", "T-003 стада: стадо вышло к маршруту (постоянный отряд)"),
    ("herds.log", "hunt of ", "T-003 стада: охотники за стадом (постоянный отряд)"),
    ("herds.log", "pred pack ", "T-003 стада: стая хищников по следу пошла на слабый NPC-отряд"),
    ("herds.log", "disabled until restart", "ВНИМАНИЕ: стада выключились ошибкой"),
    ("predators.log", "ambush ", "T-003 хищники дорог: засада пошла на слабый NPC-отряд у гнезда (Assault target squad)"),
    ("predators.log", "soul echo: death", "эхо павших: смерти копятся у места бойни"),
    ("predators.log", "soul echo spawned", "эхо павших: Soulbodies пришли к месту бойни ночью (постоянный отряд)"),
    ("debug.log", "elite gate ", "T-003 элита: отряд игрока дорос до рядового бойца фракции — замок элиты может открыться (сила, не календарь)"),
    ("debug.log", "native ext:base_raid", "рейд на базу запасным путём Traces: отряды постоянные (persistent), кампания не встала"),
    ("predators.log", "hold (package ", "засада: отряду дан свой пакет удержания дороги (replaceAIPackage, KMM hold the road)"),
    ("predators.log", "hold ok key=", "засада: отряд держит участок дороги пакетом (подтверждено через час игры)"),
    ("predators.log", "hold drift key=", "засада: отряд ушёл с участка при пакете удержания — возврат addOrder"),
    ("predators.log", "hold FAIL key=", "засада: пакет удержания не встал — старый addOrder"),
    ("predators.log", "squadjob ok", "засада: отряд держит участок дороги нарядом ядра (addSquadJob, подтверждено через час игры)"),
    ("predators.log", "squadjob drift", "засада: отряд ушёл с участка — наряд не держит, возврат addOrder"),
    ("predators.log", "squadjob release", "засада: срок вышел, отряд вернулся к своему пакету"),
    ("predators.log", "squadjob FAIL", "засада: наряд не встал — старый addOrder"),
    ("predators.log", "disabled until restart", "ВНИМАНИЕ: хищники дорог выключились ошибкой"),
    ("debug.log", "ext:fate", "T-003 судьбы: Traces поставил отряду героя ванильный пакет/постоянство"),
    ("outlaws.log", "signed on as a mercenary captain", "T-003 судьбы: разыскиваемый нанялся капитаном наёмников (герой)"),
    ("tempo.log", "RESTOCK shift", "лавки: пополнение ускорено/замедлено по богатству города"),
    ("tempo.log", "RESTOCK day", "лавки: сводка за день (restamped>0 — ваниль переставляет таймер)"),
    ("tempo.log", "DISABLED restock", "ВНИМАНИЕ: управление пополнением лавок выключилось ошибкой"),
    ("debug.log", "pool outlaws ", "T-004 реестр постоянных отрядов: пул outlaws (занято/потолок) изменился"),
    ("outlaws.log", "world changed", "смена мира: живые отряды и таймеры подхвата сброшены"),
    ("debug.log", "[KMM_Gov] summary:", "нагрузка: сводка снимка NPC (сборки/с, стоимость, переиспользование)"),
    ("debug.log", "[KMM_Gov] modules:", "нагрузка по модулям: средняя/пик мс и доля троттлинга"),
    ("debug.log", "set:has unavailable", "нагрузка: проверка снимка недоступна — правило одного кадра"),
    ("debug.log", "DIPLO_COND hook live", "диалоги: перехват условий ядра работает (реплики по состоянию мира)"),
    ("debug.log", "DIPLO_COND fallback", "диалоги: перехват не работает — Diplo вернулся к жетонам"),
    ("debug.log", "DIPLO_WORLD town=", "диалоги: флаги мира для города игрока (голод/осада/беспорядки/соперник)"),
    ("debug.log", "DIPLO_COND stats:", "диалоги: счётчики перехвата условий (calls/cond6/reserved)", r"DIPLO_COND stats: calls=(\d+)"),
    ("debug.log", "DIPLO_COND asked", "диалоги: ядро спросило зарезервированный код условия мира"),
    ("debug.log", "ws bridge ok", "Р-мост: самопроверка прошла, состояния мира KMM отвечают из ядра"),
    ("debug.log", "ws bridge fail", "Р-мост молчит: данные ванильные"),
    ("debug.log", "bridge force read ok", "Р-мост: чтение силы фракций видит отряды игрока"),
    ("debug.log", "bridge weak ", "Р-мост: банда ослабла или оправилась (её отряды и мародёры по данным)"),
    ("debug.log", "bridge ripple:", "Р-мост: союзники большой фракции услышали о нападении игрока"),
    ("debug.log", "(outlaws ", "T-004 банда/соперник стали постоянным отрядом в общем реестре Traces (пул outlaws, живёт вне видимости)"),
    ("debug.log", "persistent FAIL cap outlaws", "T-004 пул outlaws полон при спавне: отряд остался временным"),
    ("outlaws.log", "package ok", "банде задан ванильный пакет ИИ (рэкет/бродяги/охота)"),
    ("outlaws.log", "package FAIL", "ванильный пакет ИИ банде не задан — смотреть причину"),
    ("debug.log", "pool nemesis ", "T-004 реестр постоянных отрядов: пул nemesis (мозг NPC) изменился"),
    ("nemesis.log", "package ok", "соперник получил ванильный пакет охоты на игрока"),
    ("debug.log", "CORESYNC steps=", "модель мира сверяется с ядром: сила/процветание/владельцы городов"),
    ("debug.log", "CORESYNC town owner differs", "расхождение владельца города: модель дирижёра vs ядро"),
    ("debug.log", "CORESYNC disabled until restart", "ВНИМАНИЕ: сверка с ядром выключилась ошибкой — модель живёт сама"),
    ("debug.log", "TGM write OK", "цены города: запись в родную таблицу tradeGoodsMults сработала"),
    ("debug.log", "TGM write FAIL", "цены города: запись не прошла — работает старый множитель торговца"),
    ("debug.log", "TGM town", "цены города изменились от склада (дефицит/избыток/осада)"),
    ("debug.log", "TGM persist", "цены города: сохраняет ли движок их в сейве"),
    ("rumors.log", "VISIBILITY day=", "заметность слухов: доля событий мира, дошедших до игрока (последняя строка ниже)", r"VISIBILITY day=\d+ events=\d+ shown=(\d+) merged=\d+ pct=[\d.]+ ready=[1-9]"),
    ("rumors.log", "VISIBILITY skipped", "слухи: при сохранении журнал мира ни разу не читался (модуль выключен или не стартовал)"),
    ("rumors.log", "told event=", "T-003 слухи: житель рассказал о событии мира (Character:say)"),
    ("rumors.log", "told list taken from the conductor state", "слухи: рассказанное взято из состояния дирижёра после загрузки (одно место сохранения)"),
    ("rumors.log", "told list moved into the conductor state", "слухи: рассказанное старого сейва перенесено в состояние дирижёра (один раз)"),
    ("rumors.log", "journal: addMessage ok", "слухи: услышанное записано в журнал сообщений окна управления"),
    ("rumors.log", "smalltalk town=", "слухи: мелочь города при входе (житель сказал о месте)"),
    ("rumors.log", "merge kind=", "слухи: шум однотипных событий слит в один слух"),
    ("rumors.log", "disabled until restart", "ВНИМАНИЕ: слухи выключились ошибкой"),
    ("tempo.log", "TILL town", "касса: богатство города посчитано (pop/беспорядки/еда/осада/процветание)"),
    ("tempo.log", "TILL poor", "касса: торговец бедного города обеднел — игроку искать другой рынок"),
    ("tempo.log", "TILL probe", "касса: ванильное процветание фракции прочитано"),
    ("tempo.log", "DISABLED till", "ВНИМАНИЕ: касса торговцев выключилась ошибкой — смотреть tempo.log"),
    ("KenshiLua.log", "world state loaded via", "дирижёр загрузил состояние мира из сейва (KC.log -> KenshiLua.log)"),
    ("KenshiLua.log", "no v1 state", "дирижёр НЕ нашёл состояние в сейве (первый запуск — норма)"),
    ("debug.log", "TGM probe", "чтение родной таблицы цен города"),
    ("debug.log", "arrival ", "приходящие в город"),
    ("debug.log", "campaign: triggerCampaign ok", "родная кампания фракции запущена (FactionWarMgr:triggerCampaign)"),
    ("debug.log", "campaign: triggerCampaign FAIL", "ВНИМАНИЕ: запуск родной кампании отклонён ошибкой"),
    ("debug.log", "RELSYNC steps=", "отношения: сверка модели дирижёра с ядром (merged — дельты от дел влиты, diverged — расхождение)"),
    ("debug.log", "RELSYNC first merge", "отношения: первая ванильная дельта (дело игрока/NPC) влита в модель, а не затёрта"),
    ("debug.log", "RELSYNC write mismatch", "ВНИМАНИЕ: ядро держит не то, что записали (диапазон/обрезка relation)"),
    ("debug.log", "relsync disabled", "ВНИМАНИЕ: сверка отношений с ядром выключена ошибкой — запись абсолютная, как до Q5"),
    ("siege.log", "campaign fired", "осада: запущена родная кампания (Q4, FactionWarMgr:triggerCampaign)"),
    ("siege.log", "campaign bound", "осада: найден CampaignInstance в activeCampaigns (Q4)"),
    ("siege.log", "outcome from campaign", "осада: исход из фазы кампании VICTORY/RETREATING (Q4)"),
    ("siege.log", "campaign not started", "ВНИМАНИЕ: кампания осады не появилась в activeCampaigns (очередь/world state)"),
    ("siege.log", "fallback roll", "осада: исход броском (кампания недоступна; причина в строке)"),
    ("outlaws.log", "spawned near player", "банда разыскиваемого у игрока"),
    ("outlaws.log", "native bounty ok", "родная награда на главаре: ядро приняло (getTotalBounty вырос)"),
    ("outlaws.log", "native bounty FAIL", "ВНИМАНИЕ: родная награда не легла (вызов упал/нет фракции/сумма не выросла)"),
    ("outlaws.log", "native bounty unverified", "родная награда: вызов прошёл, сумму ядра не прочитать"),
    ("outlaws.log", "deed bus subscribed", "награды по делам: подписка на шину дел принята"),
    ("outlaws.log", "deed bounty +", "награды по делам: дело банды подняло награду главаря (native ok/FAIL/later)"),
    ("outlaws.log", "deed bounty disabled", "ВНИМАНИЕ: связка дел -> награда выключена ошибкой"),
    ("outlaws.log", "hunt goal HUNT_BOUNTIES ok", "охота: патрулю облавы дана ванильная цель HUNT_BOUNTIES"),
    ("outlaws.log", "hunt goal HUNT_BOUNTIES FAIL", "ВНИМАНИЕ: addGoal(HUNT_BOUNTIES) не принят"),
    ("outlaws.log", "outlaw_epithet", "заслуженное прозвище"),
    ("outlaws.log", "DISABLED forever", "нативный вызов отключён после краша"),
    ("debug.log", "brawl:", "драки NPC против NPC (кто кого бил, у какого города)"),
    ("chronicle.log", "\tblack_market\t", "сделки чёрных рынков (вассалы/рынки 14.11)"),
    ("nemesis.log", "nemesis_born", "немезис: родился соперник игрока (избит и оставлен жить / сбежал / мститель)"),
    ("nemesis.log", "said:", "немезис: главарь сказал игроку реплику при встрече"),
    ("nemesis.log", "nemesis_dead", "немезис: соперник погиб"),
    ("nemesis.log", "debt hooks registered", "должники: колбэки первой помощи/взлома/оков приняты ядром"),
    ("nemesis.log", "debt_made", "должники: игрок вылечил или освободил NPC — долг записан"),
    ("nemesis.log", "debt_repaid", "должники: должник пришёл на помощь в бою"),
    ("nemesis.log", "debt_word", "должники: долг вернули доброй молвой (отношение фракции)"),
    ("nemesis.log", "nemesis_hunter:", "охотники: именной охотник вышел на след игрока"),
    ("nemesis.log", "nemesis_hunter_beaten", "охотники: игрок уложил охотника и оставил жить"),
    ("nemesis.log", "nemesis_hunter_dead", "охотники: охотник убит, ордер у преемника"),
    ("nemesis.log", "leader_fell:", "лидеры: игрок убил/заковал лидера города — кризис наследования в модели мира"),
    ("nemesis.log", "banter:", "отряд: свой персонаж отозвался о деле игрока"),
    ("nemesis.log", "ambient_", "отряд: реплика о месте боя / голоде / пустых прилавках / осаде"),
    ("nemesis.log", "ambient disabled", "ВНИМАНИЕ: реплики отряда о мире выключены ошибкой"),
    ("nemesis.log", "chronicle:", "хроника: крупное событие мира записано в журнал сообщений (окно управления)"),
    ("nemesis.log", "ambient_scar:", "шрамы: свой вспомнил место, где лежал без сознания"),
    ("nemesis.log", "scars disabled", "ВНИМАНИЕ: шрамы отряда выключены ошибкой"),
    ("nemesis.log", "chronicle disabled", "ВНИМАНИЕ: хроника в журнале выключена (addMessage не сработал)"),
    ("nemesis.log", "town_greet:", "город встречает: житель хозяина сказал о положении дел / отношении к игроку"),
    ("nemesis.log", "shop_talk:", "торговец сказал о рынке (осада, дефицит, цены) при открытии торговли"),
    ("nemesis.log", "greet disabled", "ВНИМАНИЕ: «город встречает» выключен ошибкой"),
    ("nemesis.log", "hook trade disabled", "ВНИМАНИЕ: хук окна торговли выключен ошибкой"),
    ("nemesis.log", "captive:", "пленники: игрок заковал NPC (колбэк оков сработал)"),
    ("nemesis.log", "town_talk:", "город помнит: горожанин заговорил с игроком о его деле рядом"),
    ("nemesis.log", "nemesis_rescue", "за своими приходят: фракция пленника выслала отряд к игроку"),
    ("nemesis.log", "nemesis_title", "прозвище: мир стал звать игрока по его делам"),
    ("nemesis.log", "nemesis_warlord:", "варлорд: трижды пощажённый соперник поднял спящую фракцию"),
    ("nemesis.log", "nemesis_company", "наёмники-соперники: компания появилась / перехватила награду"),
    ("nemesis.log", "disabled until restart", "ВНИМАНИЕ: модуль/колбэк немезиса выключился из-за ошибки — смотреть строку в nemesis.log"),
    ("nemesis.log", "remember: no native", "ВНИМАНИЕ: память соперника выключена — плагин KMM_Native без remember_lt"),
    ("nemesis.log", "remember: LT_", "память ядра: соперник запомнил игрока (LT-тег через плагин; failed — смотреть причину)"),
    ("nemesis.log", "chronicle: addMessage ok", "хроника: строка дошла до вкладки сообщений окна управления"),
    ("nemesis.log", "deeds: subscribed", "дела ядра: немезис подписан на шину deed (KMM_Deeds)"),
    ("nemesis.log", "deed_owed:", "дела ядра: фракция помогла игроку — игрок должен (память помощника LT_FRIENDLY_AQUAINTANCE)"),
    ("nemesis.log", "aid_said:", "дела ядра: помощник сказал игроку реплику о долге"),
    ("nemesis.log", "deed_town:", "город помнит: дело игрока против/за хозяина города записано (скажут greet/town_talk)"),
    ("nemesis.log", "deed_ingrate:", "дела ядра: игрок ударил фракцию, которой был должен — неблагодарность"),
    ("nemesis.log", "said_ev:", "ванильная реплика: sendDialogEvent сработал вместо нашей строки"),
    ("nemesis.log", "not answered by dialogue package", "ванильная реплика: у пакета NPC нет строки на повод — сказана наша"),
    ("nemesis.log", "vanilla_ev failed", "ВНИМАНИЕ: sendDialogEvent падает — реплики идут нашими строками"),
    ("nemesis.log", "deeds disabled", "ВНИМАНИЕ: потребитель дел ядра в немезисе выключен ошибкой"),
    ("nemesis.log", "nemesis_npc_named", "мозг NPC: NPC получил прозвище за победы над NPC чужих фракций"),
    ("nemesis.log", "nemesis_npc_rise", "мозг NPC: прославленный NPC поднялся в ранге (постоянный отряд / легенда)"),
    ("nemesis.log", "nemesis_npc_fell", "мозг NPC: прославленный NPC пал, слава ушла победителю"),
    ("nemesis.log", "npc persistent ok", "мозг NPC: отряд прославленного NPC стал постоянным отрядом движка"),
    ("nemesis.log", "npc bounty", "мозг NPC: разбойник получил ванильную награду за голову за убитых законников"),
    ("deeds.log", "affectRelations hook registered", "дела: колбэк FactionRelations::affectRelations принят ядром"),
    ("deeds.log", "bridge ripple calls are not deeds", "дела: волна отношений KMM_Bridge пропущена, не засчитана игроку"),
    ("deeds.log", "first callback:", "дела: ядро вызвало колбэк (строка: код события, кто > кому — проверить направление a/b)"),
    ("deeds.log", "deed:", "дела: событие deed ушло в шину дирижёра (кто кого убил/пленил/спас)"),
    ("deeds.log", "deed: captured npc ", "T-003 охотничий мир: NPC взяли в плен людей другой фракции (NPC против NPC, не игрок)"),
    ("deeds.log", "disabled until restart", "ВНИМАНИЕ: шина дел (или её колбэк) выключилась ошибкой — смотреть deeds.log"),
    ("debug.log", "cohab floor ", "T-007 соседи по городу: ежедневный пол отношений >= 0 (cohab floor N pairs)"),
    ("debug.log", "tribes: ", "T-012 племена каннибалов: динамика отношений/захватов/смерти вождя"),
    ("siege.log", "phase=", "T-013 осада: переход фазы осады (camp/press/storm/lift)"),
    ("debug.log", "off-world template keeps to remote zones", "T-013 внемировой отряд: не идёт и не рождается в стенах гражданского города"),
    ("debug.log", "gear by place: ", "T-013 снаряжение по месту: шаблон отряда урезан под потолок города"),
]


TS = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")
OFFSETS = os.path.join(LOGS, "session_offsets.json")   # размеры логов на момент прошлых отчётов: начало сессии для логов без меток
SPIKE = 5    # >= 5 одинаковых строк в одну секунду (тесты давали пачки по 5 и 26) — всплеск офлайн-теста (B3 И9), в счёт не идёт
FAIL_RX = re.compile(r"disabled until restart|DISABLED|unavailable|off until restart|FAIL\b|: OFF \(|failed, retry in|PAUSED\b")
# реестр здоровья KMM_Gov (2026-11-16): отказ -> пауза и повтор вместо «disabled until restart»; навсегда — только OFF (noapi/crash).
# СЛОМАНО: старое «disabled until restart» (модуль без Gov) и «[KMM_Gov] health <ключ>: OFF (<reason>)».
# ПАУЗА: «<имя> failed, retry in N s: <err>» (модули), «[KMM_Gov] health <ключ>: fail #n -> pause N s», «PAUSED <имя> N s» (tempo.log).
# ВОССТАНОВЛЕНО: «[KMM_Gov] health <ключ>: recovered after n fails».
REG_OFF = re.compile(r"disabled until restart|\bhealth (\S+): OFF \(")
REG_PAUSE = re.compile(r"\bhealth (\S+): fail #\d+ -> pause|(?:\] |^)([^\]]*?) failed, retry in \d+|\bPAUSED (\S+) \d+ s")
REG_RECOVER = re.compile(r"\bhealth (\S+): recovered after (\d+) fails")
REG_SUMMARY = "[KMM_Gov] health: "
_CACHE = {}


def log_path(name):
    """KenshiLua.log лежит в папке KenshiLua (3817000612/logs), остальные — в C:\\KenshiModMap\\logs."""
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
    """(строки сессии, режим). Режимы: ts — по меткам времени; offset — лог без меток, с размера на момент прошлого отчёта (до t0);
    approx — лог без меток, изменён в сессии, точного начала нет: весь файл (счёт с «≈»); old — не менялся с начала сессии; none — нет файла.
    Всплески (>= SPIKE одинаковых строк в одну секунду) выбрасываются, их число — в _CACHE[(name, 'spikes')]."""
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
            if cur and (not t0 or cur >= t0):   # строки без метки (продолжения) идут с последней меткой
                out.append(l.rstrip())
        groups = collections.Counter(l[:19] + "|" + l[19:].strip() for l in out if TS.match(l))
        spikes = {k for k, v in groups.items() if v >= SPIKE} if name != "KenshiLua.log" else set()   # KenshiLua.log тесты не пишут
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
    """Строки лога с метками времени в окне [t0, t1); лог без меток в окно не разложить -> []."""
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
    """Имена логов KMM в logs/ (без служебных)."""
    try:
        return sorted(f for f in os.listdir(LOGS) if f.endswith(".log") and not f.startswith(("_", "verify_fail_", "install")))
    except OSError:
        return []


def since(path, t0):
    """Совместимость: строки сессии лога по пути."""
    return session_lines(os.path.basename(path) if os.path.dirname(path) != os.path.dirname(LUALOG) else "KenshiLua.log", t0)[0]


def save_offsets():
    """Запомнить размеры логов без меток (берутся следующим отчётом как начало новой сессии); хранится 6 последних записей."""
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
    """(значок, счёт, пояснение). [+] подтверждено, [!] СЛОМАНО (явный отказ в логе), [0] строки есть, но значение везде 0,
    [ ] строк нет. ≈ — лог без меток времени: посчитан весь файл."""
    f, sub, what = m[:3]
    val = m[3] if len(m) > 3 else None
    ls, mode = session_lines(f, t0)
    hits = [l for l in ls if sub in l]
    n = len(hits)
    approx = "≈" if mode == "approx" else ""
    fail = "ВНИМАНИЕ" in what or bool(FAIL_RX.search(sub))
    if not n:
        return " ", f"{approx}0", ""
    if what.startswith("ПАУЗА"):   # отказ с повтором (реестр KMM_Gov): не СЛОМАНО, а отдельно
        return "~", f"{approx}{n}", " (отказ -> пауза и повтор: " + hits[-1][-140:].strip() + ")"
    if fail:
        return "!", f"{approx}{n}", " СЛОМАНО: " + hits[-1][-160:].strip()
    if val:
        vals = [int(x) for l in hits for x in re.findall(val, l) if x.isdigit()]
        if vals and max(vals) == 0:
            return "0", f"{approx}{n}", " (везде 0 — повод был, эффекта нет)"
    return "+", f"{approx}{n}", ""


def _reg_key(m):
    return re.sub(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} ", "", next((g for g in m.groups() if g), "?")).strip()[-60:]


def health_registry(t0, t1=None):
    """Отказы механик за сессию по всем логам KMM: СЛОМАНО (OFF / до перезапуска), ПАУЗА (отказ с повтором), ВОССТАНОВЛЕНО.
    t1: конец окна (только строки с метками времени до него)."""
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
    out = [f"реестр здоровья: СЛОМАНО {len(off)}, на паузе {len(pause)} механик (отказов {sum(v[0] for v in pause.values())}), "
           f"восстановлений {sum(v[0] for v in rec.values())}"]
    out += ["  СЛОМАНО: " + x for x in off[:12]]
    out += [f"  ПАУЗА {k} x{n}: {l[-170:]}" for k, (n, l) in sorted(pause.items())[:15]]
    out += [f"  ВОССТАНОВЛЕНО {k} x{n}" for k, (n, _) in sorted(rec.items())]
    if summ:
        out.append("  последняя сводка реестра: " + summ[:220])
    return out


def modules(t0):
    """По каждому логу KMM: строк за сессию, самоотключения, ошибки, последняя строка; маркеры работы; крэш-сторож state/."""
    out = []
    names = _kmm_logs()
    silent, spikes = [], []
    for f in names:
        ls, mode = session_lines(f, t0)
        if _CACHE.get((f, "spikes")):
            spikes.append(f"{f} {_CACHE[(f, 'spikes')]}")
        if not ls:
            silent.append(f + (" (без меток, не менялся с начала сессии)" if mode == "old" else ""))
            continue
        cut = 20 if mode == "ts" else 0
        off = [l for l in ls if FAIL_RX.search(l) and not re.search(r"\bok\b", l)]
        err = [l for l in ls if re.search(r"(?i)\berror\b|traceback|attempt to", l)]
        tag = {"ts": "", "offset": " (без меток: с прошлого отчёта)", "approx": " (без меток времени: ≈ весь файл, начала сессии не знаем)"}[mode]
        out.append(f"{f}: {len(ls)} строк{tag}" + (f", ОТКАЗОВ/ОТКЛЮЧЕНИЙ {len(off)}" if off else "") + (f", ошибок {len(err)}" if err else ""))
        for l in (off + err)[:3]:
            out.append("    ! " + l[cut:cut + 200])
        out.append("    последняя: " + ls[-1][cut:cut + 180])
    if silent:
        out.append("молчали за сессию: " + ", ".join(silent))
    if spikes:
        out.append("отброшены всплески (>= %d одинаковых строк в секунду, похоже на офлайн-тесты): %s" % (SPIKE, ", ".join(spikes)))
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
            out.append(f"заметность слухов (последняя VISIBILITY): событий {mv.group(1)}, дошло {mv.group(2)} ({mv.group(4)}%), слито {mv.group(3)}; types={mv.group(5)[:200]}")
    if broken:
        out.insert(0, "СЛОМАНО / БЕЗ ЭФФЕКТА (%d):" % len(broken))
        for i, b in enumerate(broken):
            out.insert(1 + i, b)
    offs = sorted(glob.glob(os.path.join(STATE, "probe_*.off")))
    locks = sorted(glob.glob(os.path.join(STATE, "probe_*.lock")))
    out.append("крэш-сторож: " + ("чисто" if not (offs or locks) else ""))
    for p in offs:
        out.append("  ОТКЛЮЧЁН навсегда: " + os.path.basename(p) + " (" + open(p, encoding="utf-8", errors="replace").read()[:80] + ")")
    for p in locks:
        out.append("  ВИСИТ lock (игра упала во время этого вызова?): " + os.path.basename(p))
    return out


PROBE_LINE = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) PROBE (\S+) (ok|fail|absent|off) ?(.*)$")
PROBE_SUMM = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) PROBE summary ok=(\d+) fail=(\d+) absent=(\d+) pass=(\d+)(.*)$")


def probe_passes():
    """logs/probe.log (KMM_Probe) -> проходы по порядку: {t, pass, res: {имя: (статус, значение)}, summ, done}.
    Проход = строки проб до своей строки summary; незавершённый хвост (игра закрыта/упала посреди прохода) — done=False."""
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
        out.append({"t": t, "pass": 0, "res": cur, "done": False, "summ": "незавершён"})
    return out


def _probe_merge(ps):
    """Последний статус каждой пробы по проходам (проход 2 уточняет проход 1)."""
    res = {}
    for p in ps:
        for k, v in p["res"].items():
            res[k] = v
    return res


def probe_section(t0):
    """Раздел «Самопроверка»: итог по пробам сессии, fail и absent с причиной, сравнение с прошлой сессией."""
    ps = probe_passes()
    if not ps:
        return ["probe.log нет: самопроверка не работала (KMM_Probe не установлен или игра не дошла до мира)"]
    if t0:
        cur = [p for p in ps if p["t"] and p["t"] >= t0]
        before = [p for p in ps if p["t"] and p["t"] < t0]
    else:   # нет KenshiLua.log: текущая сессия — от последнего прохода 1
        starts = [i for i, p in enumerate(ps) if p["pass"] == 1]
        i0 = starts[-1] if starts else 0
        cur, before = ps[i0:], ps[:i0]
    starts = [i for i, p in enumerate(before) if p["pass"] == 1]
    prev = before[starts[-1]:] if starts else before
    if not cur:
        return ["за сессию строк самопроверки нет (сессия короче start_s ~20 с после появления персонажей, или игра упала до прохода)"]
    res = _probe_merge(cur)
    n = {s: sorted(k for k, v in res.items() if v[0] == s) for s in ("ok", "fail", "absent", "off")}
    out = [f"итог: ok={len(n['ok'])} fail={len(n['fail'])} absent={len(n['absent'])} off={len(n['off'])} (проб {len(res)}, проходов {len(cur)}: "
           + "; ".join(f"{p['t'].strftime('%H:%M:%S') if p['t'] else '?'} {p['summ']}" for p in cur) + ")"]
    for k in n["fail"]:
        out.append(f"  [!] FAIL {k}: {res[k][1][:200]}")
    for k in n["absent"]:
        out.append(f"  [?] absent {k}: {res[k][1][:160]}")
    if n["off"]:
        out.append("  выключены конфигом (runtime_off): " + ", ".join(n["off"]))
    if prev:
        pr = _probe_merge(prev)
        broke = sorted(k for k, v in res.items() if k in pr and pr[k][0] == "ok" and v[0] not in ("ok", "off"))
        fixed = sorted(k for k, v in res.items() if k in pr and pr[k][0] != "ok" and v[0] == "ok")
        new = sorted(k for k in res if k not in pr)
        gone = sorted(k for k in pr if k not in res)
        t = prev[0]["t"].strftime("%Y-%m-%d %H:%M") if prev[0]["t"] else "?"
        out.append(f"сравнение с прошлой сессией ({t}): сломалось {len(broke)}, починилось {len(fixed)}, без изменений {len(res) - len(broke) - len(fixed) - len(new)}")
        for k in broke:
            out.append(f"  СЛОМАЛОСЬ {k}: было ok ({pr[k][1][:70]}) -> {res[k][0]} {res[k][1][:110]}")
        for k in fixed:
            out.append(f"  ПОЧИНИЛОСЬ {k}: было {pr[k][0]} ({pr[k][1][:70]}) -> ok {res[k][1][:90]}")
        if new:
            out.append("  новые пробы: " + ", ".join(new))
        if gone:
            out.append("  пропали из лога: " + ", ".join(gone))
    else:
        out.append("сравнение с прошлой сессией: прошлой самопроверки в probe.log нет")
    offs = sorted(glob.glob(os.path.join(STATE, "probe_kmmprobe_*.off")))
    if offs:
        out.append("пробы выключены крэш-сторожем навсегда (удалить файл — включить): " + ", ".join(os.path.basename(p) for p in offs))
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
        return [f"сбросы драйвера: журнал не прочитан ({type(e).__name__})"]
    rows = [l.strip() for l in r.stdout.splitlines() if l.strip()]
    if r.returncode != 0 and not rows:
        return ["сбросы драйвера: журнал не прочитан"]
    if not rows:
        return ["сбросы видеодрайвера и крэши kenshi в журнале Windows: нет"]
    return [f"журнал Windows (драйвер, крэши kenshi), {len(rows)} событий:"] + ["  " + l for l in rows[:12]]


# --- защиты кампании и сборки (27.11): кладовая сейва, расхождения чужих модов, здоровье ----------------------------------------
WORKSHOP = r"C:\Program Files (x86)\Steam\steamapps\workshop\content\233860"
INSTALLED = os.path.join(ROOT, "rules", "installed_manifest.json")
MERGED = os.path.join(ROOT, "rules", "merged_manifest.json")
MOD_STAT = os.path.join(LOGS, "mod_stat.json")     # path -> [size, mtime_ns, md5]: когда размер и mtime те же, md5 не считается
TREND = os.path.join(LOGS, "trend.tsv")
TREND_HEAD = "date\tcampaign\tsave_bytes\tzone_files\tstate_bytes"


def vault_section():
    """Копия свежей кампании в backup/saves (тег session) в начале разбора; ошибка печатается, разбор идёт дальше."""
    import contextlib
    import io
    buf = io.StringIO()
    try:
        import release
        with contextlib.redirect_stdout(buf):
            release.vault()
    except Exception as e:   # noqa: BLE001
        buf.write(f"ВНИМАНИЕ: кладовая кампании не скопирована ({type(e).__name__}: {e})\n")
    return [l for l in buf.getvalue().splitlines() if l.strip()]


def mod_sources(installed=None, merged=None, work=None):
    """-> [(имя, путь, ожидаемый md5)] Workshop-модов, на которых собрана сборка: installed_manifest (src workshop:ID)
    и merged_manifest (sources с путями)."""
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
    """Чужие моды сверяются с md5 установки: размер и mtime как в прошлый раз -> прошлый md5 без чтения файла, иначе md5
    заново. Чужие файлы только читаются. -> одна строка."""
    sources = mod_sources() if sources is None else sources
    stat_path = stat_path or MOD_STAT
    if not sources:
        return "чужие моды: манифесты установки не прочитаны, сверка невозможна"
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
        bits.append(f"чужие моды изменились с установки: {len(changed)} ({', '.join(changed[:10])}{', ...' if len(changed) > 10 else ''})")
    else:
        bits.append(f"чужие моды: без изменений (сверено {len(sources) - len(missing)})")
    if missing:
        bits.append(f"источник недоступен: {len(missing)} ({', '.join(missing[:5])}{', ...' if len(missing) > 5 else ''})")
    return "; ".join(bits)


def _tree(path):
    """-> (байт, файлов) папки; нечитаемое пропускается."""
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
    """Размер состояния дирижёра из последней строки 'state saved ... bytes=N' debug.log (читается хвост файла)."""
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
    """-> {date, campaign, save_bytes, zone_files, state_bytes} | None (кампании нет)."""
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
    """Дописывает строку в logs/trend.tsv (write=False — только сравнение). -> прошлая строка той же кампании | None."""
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
    """Здоровье в двух строках: падения (crashDump игры, crash_keep плагина), сбросы драйвера, рост сейва между разборами."""
    dumps = sorted(glob.glob(os.path.join(dumps_dir or GAME_DIR, "crashDump*.zip")), key=os.path.getmtime)
    keeps = sorted(glob.glob(os.path.join(LOGS, "crash_keep", "*")))
    last_d = datetime.datetime.fromtimestamp(os.path.getmtime(dumps[-1])).strftime("%Y-%m-%d %H:%M") if dumps else "-"
    last_k = os.path.basename(keeps[-1])[:15] if keeps else "-"
    first = drv_lines[0] if drv_lines else ""
    m = re.search(r"(\d+) событий", first)
    drv = "журнал не прочитан" if "не прочитан" in first else (m.group(1) if m else "нет")
    out = [f"падения: crashDump {len(dumps)} (последний {last_d}), crash_keep {len(keeps)} (последний {last_k}); "
           f"события драйвера и крэши kenshi в журнале Windows за сессию: {drv}"]
    try:
        row = trend_row(save_root)
        if row is None:
            out.append("сейв кампании: не найден")
        else:
            prev = trend_update(row, path=trend_path, write=write)
            st = row["state_bytes"]
            line = (f"сейв «{row['campaign']}»: {row['save_bytes'] / 1e6:.1f} МБ, файлов зон {row['zone_files']}, "
                    f"состояние дирижёра {st if st is not None else '?'} байт")
            if prev:
                line += (f"; с разбора {prev['date']}: {_delta(row['save_bytes'], prev['save_bytes'], 1e6, ' МБ')}, "
                         f"зоны {_delta(row['zone_files'], prev['zone_files'])}, дирижёр {_delta(st, prev['state_bytes'])} байт")
            else:
                line += "; прошлых разборов в logs/trend.tsv нет"
            out.append(line)
    except Exception as e:   # noqa: BLE001
        out.append(f"сейв кампании: не измерен ({type(e).__name__}: {e})")
    return out


_BRAWL = re.compile(r"brawl: (?P<a>.+?) hit (?P<b>.+?) near (?P<near>.+?) \(model rel [^)]*\)(?: in_town (?P<town>.+))?$")
_DEED_IN = re.compile(r"deed: \S+ \S+ (?P<a>[^>\s]+)>(?P<b>\S+) n=\d+ .* in_town (?P<town>.+)$")


def walls_fights(t0):
    """T-007: драки внутри стен (строка brawl в debug.log с in_town; единица счёта - пара x день x место) и дела с in_town (deeds.log).
    Первая сессия = база, дальше должно падать."""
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
    out = [f"драк всего (пара x день x место): {allb}, внутри стен: {sum(inb.values())}"]
    pairs, towns = collections.Counter(), collections.Counter()
    for (a, b, t), n in inb.items():
        pairs[(a, b)] += n
        towns[t] += n
    for (a, b), n in pairs.most_common(10):
        out.append(f"  пара {a} -> {b}: {n}")
    for t, n in towns.most_common(10):
        out.append(f"  город {t}: {n}")
    if deeds:
        out.append(f"дел с in_town: {sum(deeds.values())} (" + ", ".join(f"{a}>{b} {t}" for (a, b, t), _ in deeds.most_common(5)) + ")")
    return out


SAVE_ROOT = os.path.expandvars(r"%LOCALAPPDATA%\kenshi\save")
_COMBAT_KEYS = ("attack", "defence", "dodge")
_DAY_BRACKET = re.compile(r"\[day (\d+)\]")
_APPRAISE = re.compile(r"appraise: app=([\d.]+) own=([\d.]+) \(x(\d+)\) ratio=([\d.]+).*?-> (\w+) \(([^)]*)\)")
_BEATEN = re.compile(r"beaten: (.+?) went down to (.+)")
_GOV_THR = re.compile(r"\[KMM_Gov\] (\w+): throttle 1/(\d+) \(([^)]+)\)")
_GOV_MOD = re.compile(r"(\w+) avg ([\d.]+) peak ([\d.]+) ms thr (\d+)% 1/(\d+) def (\d+)")
_SLOW_Q = re.compile(r"slow quantum (\S+) ([\d.]+) ms \(peak ([\d.]+)")


def _session_saves(t0, save_root=None):
    """Сейвы сессии (quick.save изменён после t0, без KMM_SMOKE), отсортированные по времени."""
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
    """Боевые навыки отряда игрока (Nameless*.platoon -> STATS attack/defence/dodge): (бойцов, среднее, максимум) или None."""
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
    """T-013 P4: рост через соперников — отряд игрока (сейвы сессии) против встреченных соперников в день (логи сессии)."""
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
    day_note = f"{day_span} ({min(days)}..{max(days)})" if days else "~1 (меток дня нет)"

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
    out = [f"встречи с соперниками: всего {met} за {day_note} дн. ({rate:.2f}/день) — "
           f"appraise {len(apprs)}, охотники {hunter}, банды {outlaw_met}, герои {fate_met}; "
           f"родилось {born}, повторных {rematch}, память LT {mem_lt}, убито {dead}, игрок ложился {beaten}"]
    if apprs:
        avg_app = sum(x[0] for x in apprs) / len(apprs)
        avg_own = sum(x[1] for x in apprs) / len(apprs)
        avg_r = sum(x[2] for x in apprs) / len(apprs)
        decs = ", ".join(f"{k} {v}" for k, v in appr_dec.most_common())
        out.append(f"  сила при встрече (appraise): игрок ср. {avg_app:.1f} vs соперник ср. {avg_own:.1f} (ratio {avg_r:.2f}; {decs})")

    saves = _session_saves(t0, save_root=save_root)
    if not saves:
        out.append("  отряд игрока: сейвов за сессию нет")
    else:
        st_a = _player_squad_stats(saves[0][2])
        st_b = _player_squad_stats(saves[-1][2]) if len(saves) > 1 else st_a
        if not st_a or not st_b:
            out.append(f"  отряд игрока: навыки в сейве {saves[-1][1]} не прочитаны")
        elif len(saves) > 1 and saves[0][1] != saves[-1][1]:
            da = st_b[1] - st_a[1]
            out.append(f"  отряд игрока ({saves[0][1]} -> {saves[-1][1]}): бойцов {st_a[0]} -> {st_b[0]}, "
                       f"бой (atk/def/dodge) ср. {st_a[1]:.1f} -> {st_b[1]:.1f} ({da:+.1f}), макс {st_a[2]:.1f} -> {st_b[2]:.1f}")
        else:
            out.append(f"  отряд игрока ({saves[-1][1]}): бойцов {st_b[0]}, "
                       f"бой (atk/def/dodge) ср. {st_b[1]:.1f}, макс {st_b[2]:.1f}")
    return out


def perf_section(t0):
    """T-013 производительность: троттлинг Stock и Traces за сессию, число квантов > 8 мс, все проходы > 16 мс поимённо."""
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
        return f"{mod} {thr_cnt[mod]} (макс 1/{n}, пик {pk:.2f} мс, thr {mod_thr_pct[mod]}%)"

    others = sorted(m for m in thr_cnt if m not in ("stock", "traces"))
    out = ["троттлинг KMM_Gov за сессию: " + _fmt_mod("stock") + "; " + _fmt_mod("traces")
           + ("; прочие: " + ", ".join(f"{m} {thr_cnt[m]}" for m in others) if others else "")]

    q_total = sum(q_cnt.values())
    if q_total:
        by_p = ", ".join(f"{nm} x{c} (до {q_max_ms[nm]:.1f} мс, пик {q_max_pk[nm]:.1f})" for nm, c in q_cnt.most_common())
        out.append(f"кванты > 8 мс (stock.log): {q_total} — {by_p}")
    else:
        out.append("кванты > 8 мс (stock.log): 0")
    if mod_gt8:
        out.append("окна сводки KMM_Gov с пиком > 8 мс: " + ", ".join(f"{m} x{c} (пик {mod_peak[m]:.2f} мс)" for m, c in mod_gt8.most_common()))

    over16 = []
    for nm in sorted(q_cnt):
        if q_max_ms[nm] > 16.0 or q_max_pk[nm] > 16.0:
            over16.append(f"stock.{nm} ({q_max_ms[nm]:.1f} мс, пик {q_max_pk[nm]:.1f} мс)")
    for mod in sorted(mod_peak):
        if mod_peak[mod] > 16.0:
            over16.append(f"{mod} (пик {mod_peak[mod]:.2f} мс)")
    out.append("проходы > 16 мс: " + (", ".join(over16) if over16 else "нет"))
    return out


def world_by_saves(t0):
    """Мир движка по сейвам сессии: самый ранний и самый поздний сейв, изменённые после начала сессии (tools/save_diff.py)."""
    dirs = _session_saves(t0)
    if not dirs:
        return ["сейвов за сессию нет"]
    args = [dirs[0][1], dirs[-1][1]] if len(dirs) > 1 and dirs[0][1] != dirs[-1][1] else [dirs[-1][1]]
    try:
        r = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(os.path.dirname(os.path.abspath(__file__)), "save_diff.py")] + args,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        return [(r.stdout or "").strip() or ("save_diff: " + (r.stderr or "").strip()[-300:])]
    except Exception as e:
        return [f"save_diff не отработал: {e}"]


def gear_freq_line():
    try:
        import gear_freq
        return gear_freq.latest_summary_line()
    except Exception as e:
        return f"gear_freq: ошибка ({e})"


def runtime_off():
    try:
        f = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rules", "features.json"), encoding="utf-8"))
        off = f.get("runtime_off") or []
        return ["выключено рубильником (runtime_off), маркеры этих модулей не ждать: " + (", ".join(off) if off else "нет")]
    except Exception as e:
        return [f"runtime_off не прочитан: {e}"]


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
    """Приёмка задач T-004..T-013 (логи сессии + свежий сейв): found / missing / contradicted и до 3 строк-доказательств на задачу."""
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
    out += _fmt_task("T-004", "единый реестр отрядов", t4)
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
    out += _fmt_task("T-006", "снаряжение по месту и роли", t6)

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
    wall_pairs = [l for l in wall_report if l.startswith("  пара ")]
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
    out += _fmt_task("T-007", "тихие города", t7)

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
    out += _fmt_task("T-008", "KO hold (руда снята 26.11, T-016)", t8)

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
    out += _fmt_task("T-009", "гардероб и лут v2", t9)

    # --- T-010: duplicates one owner (runtime probes & guards)
    t10 = []
    # T-010 has no Acceptance section; don't infer acceptance from implementation details.
    t10.append(("missing", "task file defines no post-play Acceptance signs",
                "docs/tasks/T-010-duplicates-one-owner.md has no Acceptance section"))
    out += _fmt_task("T-010", "дубли — один хозяин", t10)

    # --- T-011 has no Acceptance section; don't infer acceptance from implementation details.
    t11 = [("missing", "task file defines no post-play Acceptance signs",
            "docs/tasks/T-011-lore-fit.md has no Acceptance section")]
    out += _fmt_task("T-011", "соответствие лору", t11)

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
    out += _fmt_task("T-012", "расы, дети, слоты, племена", t12)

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
    out += _fmt_task("T-013", "блоки D/E/F и пробелы", t13)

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


# ---- 27.11: летопись мира вне глаз игрока и сверка установленного (T-016, T-018, T-023); только чтение сейвов и логов ----
_PLAYER_FID = "204-gamedata.base"   # the engine's player faction (Nameless); 10-gamedata.base is a bed
_CHR_FIGHT = ("raid", "attack_repelled", "caravan_lost", "slave_raid", "ally_help", "outlaw_manhunt", "deed")
_CHR_TAKE = ("settlement_founded", "fate_enslaved", "outlaw_captive_carried", "slaves_freed")
_CHR_RISEFALL = ("fate_death", "fate_rise", "fate_defect", "fate_wounded", "outlaw_rise", "outlaw_dead", "hunger_starved")
_CHR_PLAYER = ("attack_on_player", "player_raid")
_SHELTER_WALK = re.compile(r"shelter walk: (\S+) d0 (-?\d+) -> (-?\d+) to ")


def _top(counter, n=4):
    return ", ".join(f"{k} {v}" for k, v in counter.most_common(n)) or "-"


def _mod_sources():
    """имя файла мода -> путь: мастерская, установленные моды, data игры, затем сборка (для KMM_*, которых нет в игре)."""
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
    """sid шаблона отряда (в сейве это только sid) -> имя; читаются лишь те файлы модов, на которые ссылается сейв (~3 с)."""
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
    """Сейв для сверки установленного: отряды ворот, остатки павших боссов, реликты/Т5/силовая броня у жителей баров по городам
    (надето и в карманах). Имя шаблона берётся из данных модов: sid шаблона в сейве имён не несёт."""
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
    """имена боссов, для которых сборка делает остатки (шаблоны «Remnants of X (...)» в KMM_Fix)."""
    try:
        import kmod
        p = _mod_sources().get("KMM_Fix.mod")
        return sorted({re.match(r"Remnants of (.+) \(", it.name).group(1) for it in kmod.read(p, strict=False).items
                       if it.type_name == "SQUAD_TEMPLATE" and (it.name or "").startswith("Remnants of ")})
    except Exception:
        return []


def _chronicle_unseen(t0):
    """Хроника сессии без событий с игроком: (число событий, дни, счётчики по группам, пары набегов, тексты смертей, режим чтения)."""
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
                owners.append(f"{SD.town_name(b.town[k])}: разрушен")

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
    """Летопись мира вне глаз игрока: что произошло без игрока между двумя сейвами одной кампании (сейвы сессии) и по хронике."""
    r = _unseen_core(t0, save_root=save_root)
    c, d = r["chr"], r["diff"]
    out = []
    if d:
        warn = "" if (r["same"] or 0) >= 0.3 else f" ВНИМАНИЕ: общих отрядов лишь {100 * (r['same'] or 0):.0f} %, сейвы похожи на разные кампании"
        out.append(f"летопись мира вне глаз игрока: сейвы {d['a']} -> {d['b']} (отрядов не игрока {d['n_a']} -> {d['n_b']}){warn}")
        out.append(f"  отряды: появилось {sum(d['new'].values())} ({_top(d['new'])}); пропало {sum(d['gone'].values())} ({_top(d['gone'])}), "
                   f"из них постоянных {d['gone_persistent']} (ключ мог смениться — не обязательно гибель)")
        out.append("  фракции: выросли " + (", ".join(f"{f} +{x}" for x, f in d["rise"][:4]) or "-") + "; упали "
                   + (", ".join(f"{f} {x}" for x, f in d["fall"][:4]) or "-") + "; без единого отряда " + (", ".join(d["extinct"][:4]) or "-"))
        out.append("  захваты и падения городов: " + ("; ".join(d["owners"][:5]) or "нет")
                   + f"; новые вражды {len(d['war'])}" + (" (" + ", ".join(f"{x}/{y}" for x, y in d["war"][:2]) + ")" if d["war"] else "")
                   + f", примирения {len(d['peace'])}")
    else:
        why = r.get("err") or ("сейв один за сессию: отряды сравнивать не с чем" if r["saves"] else "сейвов за сессию нет")
        out.append(f"летопись мира вне глаз игрока: {why}; ниже только хроника")
    if c["rows"]:
        cnt = c["cnt"]
        gr = lambda keys: sum(cnt[k] for k in keys)  # noqa: E731
        span = f"дни {c['days'][0]:.0f}..{c['days'][1]:.0f}" if c["days"] else "дни ?"
        mode = " (≈ лог без меток времени: весь файл)" if c["mode"] == "approx" else ""
        out.append(f"  хроника ({c['rows']} событий, {span}){mode}: бои {gr(_CHR_FIGHT)} (набеги {cnt['raid']}, отбито {cnt['attack_repelled']}, "
                   f"рабовладельцы {cnt['slave_raid']}, караванов потеряно {cnt['caravan_lost']}, драки {cnt['deed']}); "
                   f"пары набегов: {_top(c['pairs'], 3)}")
        out.append(f"  хроника: захваты и пленные {gr(_CHR_TAKE)} (поселений основано {cnt['settlement_founded']}, в рабство {cnt['fate_enslaved']}, "
                   f"освобождено {cnt['slaves_freed']}); подъёмы и падения: погибло {cnt['fate_death'] + cnt['outlaw_dead']}, "
                   f"выросло {cnt['fate_rise'] + cnt['outlaw_rise']}, ушло {cnt['fate_defect']}, умерло с голоду {cnt['hunger_starved']}; "
                   f"договоров {cnt['treaty_signed']}; с игроком (не в счёт) {gr(_CHR_PLAYER)}")
    else:
        out.append("  хроника: событий за сессию нет")
    return out


def install_signs(t0, dbg, save_root=None):
    """Сверка установленного 27.11 (T-016, T-018, T-023): список (статус, подпись, доказательство). «пассивный» виден в любой игре,
    «случайный» засчитывается, когда событие произошло."""
    items = []
    saves = _session_saves(t0, save_root=save_root)
    sc = _install_scan(saves[-1][2]) if saves else None
    if not sc:
        items += [("missing", "отряд ворот у города с воротами (пассивный): нет сейва сессии", None),
                  ("missing", "бары городов без реликтов, Т5 и силовой брони (пассивный): нет сейва сессии", None)]
    elif not sc["named"]:
        items += [("missing", "отряд ворот, бары (пассивный): имена шаблонов отрядов не прочитаны из данных модов", f"save {sc['save']}: отрядов {sc['squads']}, имён 0")]
    else:
        gt = sc["gate_towns"]
        have = sorted({t for _, _, t in sc["gates"]})
        cover = [t for t in gt if t in have]
        ev = f"save {sc['save']}: " + (", ".join(f"{k} [{n}] в {t}" for k, n, t in sc["gates"][:3]) or "отрядов KMM Gate нет") \
            + f"; города с воротами по данным: {', '.join(gt[:6]) or '-'}"
        if sc["gates"]:
            items.append(("found", f"живой отряд ворот в сейве (x{len(sc['gates'])}; городов с воротами по данным {len(gt)}, с отрядом {len(cover)}) (пассивный)", ev))
        else:
            items.append(("missing", f"отряда ворот в сейве нет (по данным ворота в {len(gt)} городах, напр. Flats Lagoon) (пассивный)", ev))
        nb, over = sum(sc["bar_squads"].values()), sc["bar_over"]
        st = sc["start_town"]
        if not nb:
            items.append(("missing", "бары: ни одного бар-отряда не опознано в сейве (пассивный)", f"save {sc['save']}: списки баров из data/world_ref.json не нашли отрядов"))
        elif over:
            by_t = collections.Counter(o[0] for o in over)
            items.append(("contradicted", f"в барах реликты/Т5/силовая броня (x{len(over)}; {_top(by_t)}) (пассивный)",
                          f"save {sc['save']}: " + "; ".join(f"{o[0]} {o[1]}: {o[3]} [{o[4]}, {o[5]}]" for o in over[:3])))
        else:
            items.append(("found", f"бары без реликтов, Т5 и силовой брони, надето и в карманах (бар-отрядов {nb} в {len(sc['bar_squads'])} городах; "
                          f"стартовый {st}: {sc['bar_squads'].get(st, 0)}) (пассивный)", None))
    # остатки павшего босса и реплика при входе в его край
    rem = sc["remnants"] if sc else []
    chr_ = _unseen_core(t0, save_root=save_root)["chr"]
    bosses = _remnant_bosses()
    dead_b = sorted({b for b in bosses for tx in chr_["deaths"] if b in tx})
    if rem:
        items.append(("found", f"остатки павшего босса в мире (x{len(rem)}: {', '.join(sorted({r[1] for r in rem})[:4])}) (случайный)",
                      f"save {sc['save']}: " + ", ".join(f"{k} <- {b}" for k, b, _ in rem[:3])))
    elif dead_b:
        items.append(("missing", f"босс погиб ({', '.join(dead_b[:3])}), остатков в сейве нет (случайный)",
                      "хроника: смерть названа, а сейв не содержит шаблонов «Remnants of»; фракция может быть в skip_factions или отряд появится позже"))
    else:
        items.append(("missing", f"павших боссов нет, остатков нет (случайный; боссов с остатками в данных {len(bosses)})", None))
    items.append(("missing", "реплика бойца игрока при входе в край павшего босса (случайный): не измеряется, у диалога нет лога; признак только в игре", None))
    # потерянные постоянные отряды: причина названа
    lost = [l for l in dbg if "native lost " in l or "native orphan dropped " in l]
    unnamed = [l for l in lost if "native lost " in l and "faction lists hold" not in l]
    if unnamed:
        items.append(("contradicted", f"потерянный постоянный отряд без названной причины (x{len(unnamed)} из {len(lost)}) (случайный)", f"debug.log: {_trim_ev(unnamed[-1])}"))
    elif lost:
        items.append(("found", f"потерянный постоянный отряд с названной причиной (x{len(lost)}) (случайный)", f"debug.log: {_trim_ev(lost[-1], 230)}"))
    else:
        items.append(("missing", "потерянных постоянных отрядов за сессию нет (случайный)", None))
    # укрытия
    sw = [l for l in dbg if _SHELTER_WALK.search(l)]
    sw_ok = [l for l in sw if int(_SHELTER_WALK.search(l).group(3)) < int(_SHELTER_WALK.search(l).group(2))]
    sh = [l for l in dbg if "] shelter: " in l]
    if sw_ok:
        items.append(("found", f"укрытие: отряд дошёл ближе к городу (x{len(sw_ok)} из {len(sw)} проверок) (случайный)", f"debug.log: {_trim_ev(sw_ok[-1], 200)}"))
    elif sh or sw:
        items.append(("missing", f"укрытие запрошено (x{len(sh)}), шаг к городу не подтверждён (проверок {len(sw)}) (случайный)", f"debug.log: {_trim_ev((sw or sh)[-1], 200)}"))
    else:
        items.append(("missing", "укрытий за сессию не было (случайный)", None))
    rg = [l for l in dbg if "] regroup: " in l]
    rg_ok = [l for l in rg if "back on its feet" in l]
    if rg_ok:
        items.append(("found", f"сбор после бегства: отряд вернулся к делу (x{len(rg_ok)}) (случайный)", f"debug.log: {_trim_ev(rg_ok[-1], 200)}"))
    else:
        items.append(("missing", f"сбора после бегства нет (строк regroup {len(rg)}) (случайный)", f"debug.log: {_trim_ev(rg[-1], 200)}" if rg else None))
    # захваты
    trb = [l for l in dbg if _ACC_TRIBES.search(l)]
    d = _unseen_core(t0, save_root=save_root)["diff"]
    own = d["owners"] if d else []
    found_n = len(trb) + len(own) + chr_["cnt"]["settlement_founded"]
    if found_n:
        ev = (f"debug.log: {_trim_ev(trb[-1])}" if trb else None) or (f"сейвы: {own[0]}" if own else None)
        items.append(("found", f"захват или смена владельца (племена x{len(trb)}, города по сейвам x{len(own)}, поселений в хронике x{chr_['cnt']['settlement_founded']}) (случайный)", ev))
    else:
        items.append(("missing", "захватов за сессию не было (случайный)", None))
    return items


# ---- ADR 0008: признаки боя — действующие константы установленной сборки и состояние людей в свежем сейве (только чтение) ----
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
    """-> ({ключ: (значение, мод, задавший последним)}, файлов прочитано, [без файла или не разобраны]). None: нет mods.cfg.
    Порядок как в игре: файлы data, затем data/mods.cfg; разбираются только файлы, где встречается имя одного из ключей."""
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
        out.append("боевые константы: возврат к ванили выключен (ADR 0008, поправка 2), значения модов не сверяются")
    elif got is None:
        out.append("боевые константы: не читаются (нет rules/streams/fix.json или data/mods.cfg)")
    else:
        values, read, absent = got
        out.append(f"боевые константы установленной сборки (прочитано файлов {read}"
                   + (f", без файла или не разобрано {len(absent)}: {', '.join(absent[:3])}" if absent else "") + "):")
        for k, want in sorted(rules.items()):
            if k not in values:
                out.append(f"  [ ] {k}: не читается")
                continue
            v, mod = values[k]
            same = abs(float(v) - float(want)) < 1e-4
            out.append(f"  [{'+' if same else '!'}] {k} = {v:g} (задал {mod}; по правилу {want:g})")
    try:
        with open(os.path.join(game, "RE_Kenshi.ini"), encoding="utf-8-sig") as h:
            ini = json.load(h)
        slots, over = ini["AttackSlots"], ini["AttackSlotsOverride"]
    except (OSError, ValueError, KeyError, TypeError):
        return out + ["RE_Kenshi.ini: AttackSlots не читается"]
    acts = f"действует значение плагина {slots}" if over else "действует значение данных (плагин не переопределяет)"
    return out + [f"  RE_Kenshi.ini: AttackSlots = {slots}, AttackSlotsOverride = {json.dumps(over)} -> {acts} "
                  "(настраивается в игре, сборка не меняет)"]


def _hand(values, prefix):
    return tuple(values.get(prefix + k) for k in ("TYPE", "C", "CS", "I", "S"))


def combat_save_scan(save_dir):
    """Люди сейва (только чтение): INSTANCE_COLLECTION связывает записи персонажа и его MEDICAL_STATE.
    -> None без quick.save; counts — все не свои; own — отряд игрока; carried — кого несут NPC; fled — флаг бегства отрядов."""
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
    for squad, faction, hand in carriers:   # кого несут, ищется среди всех людей сейва, поэтому после прохода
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
        return f"    {name}: состояние не читается"
    parts = [i for i in range(32) if f"flesh{i}" in m]
    bandaged = sum(1 for i in parts if (m.get(f"bandage{i}") or 0) > 0)
    flags = [label for key, label in (("dead", "МЁРТВ"), ("coma", "кома"), ("unconcious", "без сознания"),
                                      ("incapacitated", "недееспособен")) if m.get(key)]
    low = min((m[f"flesh{i}"] for i in parts), default=None)
    return (f"    {name}: кровь {m['blood']:.0f}, кровотечение {m.get('bleeding') or 0:.2f}, перевязано частей {bandaged} из {len(parts)}"
            + (f", худшая часть {low:.0f}" if low is not None else "") + (", " + ", ".join(flags) if flags else ""))


def combat_save_lines(save_dir, cap=12):
    r = combat_save_scan(save_dir)
    if r is None:
        return ["свежий сейв: не найден"]
    n = r["counts"]
    when = datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(save_dir, "quick.save")))
    out = [f"свежий сейв {r['save']} ({when:%Y-%m-%d %H:%M})" + (f", не разобрано отрядов {r['bad_files']}" if r["bad_files"] else "")]
    if n["chars"] > n["no_medical"]:
        out.append(f"  NPC в сейве {n['chars']}: без сознания {n['unconcious']} (в коме {n['coma']}, недееспособны {n['incapacitated']}), "
                   f"мёртвых {n['dead']}" + (f"; без медзаписи {n['no_medical']}" if n["no_medical"] else ""))
    else:
        out.append("  NPC без сознания и мёртвые: не читается")
    if n["carry_field"]:
        c = r["carried"]
        out.append(f"  отрядов NPC, несущих своих: {len(r['own_carry_squads'])} (несут своих {c['own']} чел., чужих {c['other']}, "
                   f"кого несут неясно {c['unknown']})")
    else:
        out.append("  отряды NPC, несущие своих: не читается")
    if r["fled"]:
        total, run, town = r["fled"]
        out.append(f"  отряды NPC с флагом бегства: {run} из {total}; из них с целевым городом {town}"
                   + ("; отступают ли в город, не читается" if run and not town else ""))
    else:
        out.append("  отступление отрядов NPC в города: не читается")
    own = sorted(r["own"], key=lambda x: (x[1] or {}).get("blood", 0))
    out.append(f"  отряд игрока: бойцов {len(own)} (кровь в единицах, максимум в сейве не записан)" if own else "  отряд игрока: не читается")
    out += [_own_health(name, m) for name, m in own[:cap]]
    if len(own) > cap:
        out.append(f"    ... и ещё {len(own) - cap}")
    return out


def combat_section():
    out = []
    for label, fn in (("константы", combat_constants_lines),
                      ("сейв", lambda: combat_save_lines((_session_saves(None) or [(None, None, None)])[-1][2]))):
        try:
            out += fn()
        except Exception as e:   # noqa: BLE001 - один нечитаемый источник не роняет отчёт
            out.append(f"бой, {label}: не читается ({type(e).__name__}: {e})")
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
    out += fmt("T-014", "кибер", t14)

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
    out += fmt("T-015", "видимость мира и старт", t15)
    # T-017: engine pointers do not outlive the tick; a session with a world reload must go on and show the epoch numbers
    closed = [m.group(1) for l in dbg for m in [re.search(r"load gate: closed .*epoch (\d+)", l)] if m]
    held = [l.split("held hands valid ", 1)[1].strip() for l in dbg if "held hands valid " in l]
    t17 = [("found" if closed else "missing", f"load gate closings with epochs ({len(closed)})", ("epochs " + ", ".join(closed[:8])) if closed else None),
           ("found" if held else "missing", f"held hands checked after a new epoch ({len(held)})", "; ".join(held[:3]) if held else None)]
    out += fmt("T-017", "указатели движка", t17)
    out += fmt("T-016/T-018/T-023", "сверка установленного 27.11", install_signs(t0, dbg, save_root=save_root), cap=9)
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
        m = re.search(r"повторных (\d+)", ctx["p4"][0]) if ctx["p4"] else None
        n = int(m.group(1)) if m else 0
        return [n > 0] * len(runs), (f"P4 section: rematches {n}" if n else "")
    if rd[1] == "skills":
        for l in ctx["p4"]:
            m = re.search(r"\(([+-][\d.]+)\), макс", l)
            if m and float(m.group(1)) > 0:
                return [True] * len(runs), "P4 section: " + l.strip()[:170]
        return [False] * len(runs), ""
    if rd[1] == "staff":
        r = ctx.get("staff")
        ok = bool(r) and r[0] > 0 and not r[2]
        return [ok] * len(runs), (f"newest save {r[3]}: {r[0]} staff characters, {r[1]} worn pieces, none over the cap" if ok else "")
    if rd[1] == "walls":
        m = re.search(r"внутри стен: (\d+)", ctx["walls"][0]) if ctx["walls"] else None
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
        crash = crash_evidence(r)[0].endswith("КРАШ")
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
    parts = [f"=== отчёт сессии (начало {t0}; {note}) ==="]
    for r in sel:
        parts += launch_section(r, len(every))
    if not sel:
        parts += ["--- health ---", run_tool("health.py").strip()]
    if len(sel) > 1:
        parts.append(f"Разделы ниже — по всем этим запускам вместе (с {t0:%Y-%m-%d %H:%M:%S}); "
                     "строки KenshiLua.log в них — только живого лога (копии разобраны выше, по запускам).")
    parts += ["--- самопроверка (logs/probe.log, KMM_Probe) ---"] + probe_section(t0)
    parts += ["--- активность модулей ---"] + activity(t0)
    inst, src = installed_time()
    parts += [f"--- модули: попытки и помехи с {'установки ' + format(inst, '%Y-%m-%d %H:%M:%S') + ' (' + src + ')' if inst else 'начала окна (времени установки нет)'} ---"]
    parts += module_section([r["start"] for r in every], inst or t0)
    parts += ["--- модули KMM (логи за сессию, маркеры, крэш-сторож) ---"] + modules(t0)
    parts += ["--- приёмка задач (T-004..T-013) ---"] + acceptance_signs(t0)
    parts += ["--- волна 26.11 (T-014, T-015, T-017) и сверка установленного 27.11 (T-016, T-018, T-023) ---"] + wave_signs(t0)
    parts += ["--- драки внутри стен (T-007) ---"] + walls_fights(t0)
    parts += ["--- P4: рост через соперников (T-013) ---"] + p4_rivals(t0)
    parts += ["--- R16: рост боевых навыков по сейвам (ADR 0012) ---"] + growth_section()
    parts += ["--- признаки боя (ADR 0008): константы установленной сборки и свежий сейв ---"] + combat_section()
    parts += ["--- производительность: Stock / Traces / кванты (T-013) ---"] + perf_section(t0)
    drv = driver_events(t0)
    parts += ["--- журнал Windows: драйвер и крэши ---"] + drv
    parts += ["--- здоровье и защиты (кладовая сейва, чужие моды, рост сейва) ---"] + vault_lines
    parts += [foreign_mods_changed()] + health_section(drv, write="--no-offsets" not in sys.argv)
    parts += ["--- одежда NPC (свежий сейв) ---", run_tool("save_report.py").strip(), gear_freq_line()]
    ds = data_signs_section()
    parts += ["--- data signs (newest save) ---"] + ds
    parts += ["--- pillars (ADR 0007) ---"] + pillars_section(t0, sel, ds)
    parts += ["--- мир движка по сейвам сессии ---"] + runtime_off() + world_unseen(t0) + world_by_saves(t0)
    txt = "\n".join(parts)
    open(os.path.join(LOGS, "session_last.txt"), "w", encoding="utf-8").write(txt)
    if "--no-offsets" not in sys.argv:
        save_offsets()
    print(txt)


if __name__ == "__main__":
    main()
