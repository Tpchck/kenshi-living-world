"""Самопроверка session_report (B3 И8): маркеры не врут.
1) каждый маркер MARKERS встречается в исходниках Lua (вне строк-комментариев) модулей, которые пишут в указанный лог;
   если строка маркера уходит только в KenshiLua.log (KC.log / local log без записи в файл), а маркер ищется в другом логе — FAIL;
2) KenshiLua.log читается по абсолютному пути папки KenshiLua;
3) лог без меток времени, изменённый в сессии, не «молчит»: счёт со значком ≈;
   с записью размеров прошлого отчёта берутся только новые строки; не менявшийся лог -> молчит;
4) всплеск одинаковых строк в одну секунду (офлайн-тест) в счёт не идёт; asks=0 во всех строках -> [0].
python -I -X utf8 tools/test/test_session_report.py -> ALL OK / FAIL (код 1)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import datetime
import glob
import json
import os
import re
import sys
import tempfile
import zipfile

sys.path.insert(0, (KMM_ROOT + r"\tools"))
import session_report as S  # noqa: E402

BUILD = (KMM_ROOT + r"\build")
FAILS = []


def check(c, m):
    print(("OK   " if c else "FAIL ") + m)
    if not c:
        FAILS.append(m)


# --- 1. маркеры против исходников
SRC = {}
for p in glob.glob(BUILD + r"\KMM_*\scripts\**\*.lua", recursive=True):
    txt = open(p, encoding="utf-8", errors="replace").read()
    SRC[p] = (txt, "\n".join(l for l in txt.splitlines() if not l.lstrip().startswith("--")))


def writers(logname):
    if logname == "KenshiLua.log":   # все модули: KC.log и local log() каждого пишут туда
        return list(SRC)
    if logname == "debug.log":
        return [p for p, (t, _) in SRC.items() if "debug.log" in t or "debug_log" in t or "KC.sub_log" in t]
    if logname == "chronicle.log":
        return [p for p, (t, _) in SRC.items() if "chronicle" in t or "KC.emit(" in t]   # KC.emit пишет chronicle.log (Base)
    return [p for p, (t, _) in SRC.items() if logname in t or (logname == "probe.log" and "P.emit" in t)]   # dialogue probes emit through P.emit


def kenshilua_only(fn, txt):
    """Логгер пишет только в KenshiLua.log: тело содержит KenshiLua.log и не пишет файл."""
    if fn == "KC.log":
        m = re.search(r"function KC\.log\(.*?\n\s*end\b|function KC\.log\(.*?\bend\n", "\n".join(t for t, _ in SRC.values()), re.S)
    else:
        m = re.search(r"local function " + re.escape(fn) + r"\(.*?(\n\s*end\b|\bend\n)", txt, re.S)
    if not m:
        return False
    body = m.group(0)
    return "KenshiLua.log" in body and not re.search(r"io\.open|append_file|dlog\(|:write\(", body)


def caller(line, pos):
    """Имя логгера, в аргументах которого стоит строка маркера: последний вызов перед ней, кроме string.format/tostring."""
    pre = re.sub(r'"(?:[^"\\]|\\.)*"' + "|" + r"'(?:[^'\\]|\\.)*'", '""', line[:pos])   # «player (» внутри строки — не вызов
    pre = re.split(r"[\"']", pre.replace('""', "\x01"))[0].replace("\x01", '""')   # открытая строка с маркером — отрезать
    names = [m.group(1) for m in re.finditer(r"([\w.:]+)\s*\(", pre)]
    names = [n for n in names if n not in ("string.format", "tostring", "format", "S", "string.rep")]
    return names[-1] if names else None


WILD = chr(0)
LIT = re.compile(r'"((?:[^"\\]|\\.)*)"' + "|" + r"'((?:[^'\\]|\\.)*)'")
SPEC = re.compile(r"%[-+ #0]*\d*(?:\.\d+)?[sdfiqgxXc]")


def templates(code):
    """Строки кода -> шаблоны: текст строковых литералов как есть, %-спецификаторы и код между литералами — подстановка (WILD)."""
    out = []
    for l in code.splitlines():
        lits = list(LIT.finditer(l))
        if lits:
            t = WILD.join(SPEC.sub(WILD, (m.group(1) if m.group(1) is not None else m.group(2)).replace("\\t", "\t")) for m in lits)
            out.append(WILD + t + WILD)
    return out


def fits(stem, t):
    """stem — подстрока какой-то подстановки шаблона t, и литералом шаблона покрыто не меньше половины stem (минимум 3 знака)."""
    n, m, best = len(stem), len(t), -1
    for j0 in range(m):
        if t[j0] != WILD and t[j0] != stem[0]:
            continue
        cur, j = {0: 0}, j0
        while j < m and cur:
            nxt = {}
            for i, c in cur.items():
                if t[j] == WILD:
                    for k in range(i, n + 1):   # подстановка съедает stem[i:k]
                        nxt[k] = max(nxt.get(k, -1), c)
                elif stem[i] == t[j]:
                    nxt[i + 1] = max(nxt.get(i + 1, -1), c + 1)
            if n in nxt:
                best = max(best, nxt[n])
            cur = {i: c for i, c in nxt.items() if i < n}
            j += 1
    return best >= max(3, (n + 1) // 2)


def in_source(stem, p):
    """Маркер в исходнике: дословно; по шаблону строки (format / ..); или по частям — строка собирается в помощнике
    (CA.log добавляет «campaign: », y2_fail(what) — «PROSPERITY » .. what): каждое слово маркера есть в литералах файла."""
    code = SRC[p][1]
    if stem in code or any(fits(stem, t) for t in templates(code) if stem[:3] in t):
        return True
    lits = " ".join(t.replace(WILD, " ") for t in templates(code))
    words = [w for w in re.findall(r"[A-Za-z_]{3,}", stem)]
    return bool(words) and all(re.search(r"(?<![A-Za-z_])" + re.escape(w) + r"(?![A-Za-z_])", lits) for w in words)


for f, sub, what, *rest in S.MARKERS:
    stem = sub.strip("\t ")
    ws = writers(f)
    found = [p for p in ws if in_source(stem, p)]
    check(bool(found), f"маркер [{f}] «{stem}» есть в исходниках модулей, пишущих этот лог ({len(ws)} файлов)")
    if found and f != "KenshiLua.log":
        calls = []
        for p in found:
            for l in SRC[p][1].splitlines():
                i = l.find(stem)
                if i >= 0:
                    calls.append((p, caller(l, i)))
        calls = [(p, c) for p, c in calls if c]   # строка не в вызове (return/таблица сценария) — не запись лога
        only_lua = bool(calls) and all(kenshilua_only(c, SRC[p][0]) for p, c in calls)
        check(not only_lua, f"маркер [{f}] «{stem}» пишется не только в KenshiLua.log ({sorted({c for _, c in calls if c})[:3]})")
    if rest:
        check(re.compile(rest[0]).groups == 1, f"маркер «{stem}»: регекс значения с одной группой")

# --- 2. путь KenshiLua.log
check(os.path.isabs(S.LUALOG) and S.LUALOG.lower().endswith(r"3817000612\logs\kenshilua.log"), "KenshiLua.log: абсолютный путь в папке KenshiLua")
check(S.log_path("KenshiLua.log") == S.LUALOG and S.log_path("debug.log") == os.path.join(S.LOGS, "debug.log"), "log_path: KenshiLua.log и logs/*")

# --- 3-4. разбор на временной папке
tmp = tempfile.mkdtemp(prefix="kmm_srtest_")
S.LOGS, S.OFFSETS = tmp, os.path.join(tmp, "session_offsets.json")
now = datetime.datetime.now().replace(microsecond=0)
t0 = now - datetime.timedelta(hours=1)
old = now - datetime.timedelta(hours=3)
ts = lambda d: d.strftime("%Y-%m-%d %H:%M:%S")  # noqa: E731
open(os.path.join(tmp, "chronicle.log"), "w", encoding="utf-8").write("1.0\t1\tblack_market\ta\tb\n")
os.utime(os.path.join(tmp, "chronicle.log"), (old.timestamp(), old.timestamp()))
dbg = [f"{ts(old)} [KMM_Self] KO release: x asks=3 (override calls=3)"]
dbg += [f"{ts(now - datetime.timedelta(minutes=5))} [KMM_Self] KO hold: override registered at load"] * 26
dbg += [f"{ts(now - datetime.timedelta(minutes=4))} [KMM_Self] KO hold: override registered at load",
        f"{ts(now - datetime.timedelta(minutes=3))} [KMM_Self] KO release: b2 why=timeout held=30s asks=0 (override calls=0 miss_me=0)"]
open(os.path.join(tmp, "debug.log"), "w", encoding="utf-8").write("\n".join(dbg) + "\n")
S._CACHE.clear()
M = {(m[0], m[1]): m for m in S.MARKERS}
ls, mode = S.session_lines("chronicle.log", t0)
check(mode == "old" and not ls, f"лог без меток, не менялся с начала сессии -> молчит ({mode})")
open(os.path.join(tmp, "chronicle.log"), "w", encoding="utf-8").write("1.0\t1\tblack_market\ta\tb\n")
S._CACHE.clear()
st, n, _ = S.marker_status(M[("chronicle.log", "\tblack_market\t")], t0)
check(st == "+" and n.startswith("≈"), f"лог без меток, изменён в сессии: весь файл со значком ≈ ({st} {n})")
st, n, _ = S.marker_status(M[("debug.log", "override registered at load")], t0)
check(st == "+" and n == "1", f"всплеск 26 строк в секунду отброшен, реальная строка осталась ({st} {n})")
st, n, note = S.marker_status(M[("debug.log", "KO release:")], t0)
check(st == "0" and n == "1", f"KO release asks=0 в сессии -> [0], строка до сессии не в счёт ({st} {n}{note})")
out = S.modules(t0)
check(any("chronicle.log" in l and "без меток" in l for l in out) and not any(l.startswith("молчали") and "chronicle.log" in l for l in out),
      "chronicle.log в разделе модулей, а не в «молчали»")
# с размерами прошлого отчёта берутся только новые строки
size = os.path.getsize(os.path.join(tmp, "chronicle.log"))
json.dump({"chronicle.log": [[ts(t0 - datetime.timedelta(minutes=10)), size]]}, open(S.OFFSETS, "w", encoding="utf-8"))
open(os.path.join(tmp, "chronicle.log"), "a", encoding="utf-8").write("2.0\t2\tblack_market\tc\td\n")
S._CACHE.clear()
ls, mode = S.session_lines("chronicle.log", t0)
check(mode == "offset" and ls == ["2.0\t2\tblack_market\tc\td"], f"лог без меток + размер прошлого отчёта -> только новые строки ({mode} {ls})")
st, n, _ = S.marker_status(M[("chronicle.log", "\tblack_market\t")], t0)
check(st == "+" and n == "1", f"сделка до сессии не считается ({st} {n})")

# --- 5. самопроверка KMM_Probe: формат строк совпадает с исходником, раздел печатает fail/absent, итог, сломалось/починилось
PSRC = open(os.path.join(BUILD, r"KMM_Conductor\scripts\init\KMM_Probe.lua"), encoding="utf-8").read()
check('" PROBE " .. name .. " " .. st .. " "' in PSRC and "PROBE summary ok=%d fail=%d absent=%d pass=%d" in PSRC and "logs/probe.log" in PSRC,
      "KMM_Probe пишет «PROBE <имя> <статус> <значение>» и summary в logs/probe.log — тот формат, что разбирает session_report")
S.STATE = tmp
prev_t, cur_t = t0 - datetime.timedelta(days=1), t0 + datetime.timedelta(minutes=2)
pl = [f"{ts(prev_t)} PROBE money ok money=0 via=Character:getMoney",
      f"{ts(prev_t)} PROBE smell fail ZoneMap.zoneSmell = nil at the player",
      f"{ts(prev_t)} PROBE update_list ok n=40 has(player)=true",
      f"{ts(prev_t)} PROBE summary ok=2 fail=1 absent=0 pass=1 ms=1.0 slow=smell:0.4",
      f"{ts(cur_t)} PROBE money ok money=10 via=Character:getMoney",
      f"{ts(cur_t)} PROBE smell ok zoneSmell ok addSmell=yes level=0.00",
      f"{ts(cur_t)} PROBE update_list fail n=40 has(player)=false (expected true)",
      f"{ts(cur_t)} PROBE item_value absent no items on player characters",
      f"{ts(cur_t)} PROBE summary ok=2 fail=1 absent=1 pass=1 ms=1.0 slow=smell:0.4",
      f"{ts(cur_t + datetime.timedelta(minutes=5))} PROBE update_list ok n=41 has(player)=true",
      f"{ts(cur_t + datetime.timedelta(minutes=5))} PROBE summary ok=1 fail=0 absent=0 pass=2 ms=0.5 slow=update_list:0.5"]
open(os.path.join(tmp, "probe.log"), "w", encoding="utf-8").write("\n".join(pl) + "\n")
sec = S.probe_section(t0)
txt = "\n".join(sec)
check(sec[0].startswith("итог: ok=3 fail=0 absent=1"), f"итог по последнему статусу каждой пробы (проход 2 уточняет 1): {sec[0][:60]}")
check("[?] absent item_value" in txt and "FAIL update_list" not in txt, "absent с причиной; fail, починенный проходом 2, не висит")
check("ПОЧИНИЛОСЬ smell" in txt and "сломалось 0, починилось 1" in txt, "сравнение с прошлой сессией: smell починился")
open(os.path.join(tmp, "probe.log"), "w", encoding="utf-8").write("\n".join(pl[:9]) + "\n")
sec = S.probe_section(t0)
txt = "\n".join(sec)
check("[!] FAIL update_list: n=40 has(player)=false" in txt and "СЛОМАЛОСЬ update_list" in txt, "fail печатается и попадает в «сломалось»")
open(os.path.join(tmp, "probe.log"), "w", encoding="utf-8").write("\n".join(pl[:4]) + "\n")
check("за сессию строк самопроверки нет" in S.probe_section(t0)[0], "проходов в сессии нет -> сказано прямо")
os.remove(os.path.join(tmp, "probe.log"))
check("probe.log нет" in S.probe_section(t0)[0], "нет probe.log -> сказано прямо")

# --- 6. реестр здоровья KMM_Gov: OFF -> СЛОМАНО, паузы и восстановления отдельно, старое «disabled until restart» тоже СЛОМАНО
h = ts(t0 + datetime.timedelta(minutes=10))
reg = [f"{h} [KMM_Town] haul failed, retry in 60 s: carrier addItem failed",
       f"{ts(t0 + datetime.timedelta(minutes=11))} [KMM_Town] haul failed, retry in 300 s: carrier addItem failed",
       f"{h} [KMM_Gov] health KMM_Town.haul: fail #1 -> pause 60 s: carrier addItem failed",
       f"{ts(t0 + datetime.timedelta(minutes=12))} [KMM_Gov] health KMM_Town.haul: recovered after 2 fails",
       f"{h} [KMM_Gov] health KMM_Ore.scan: OFF (noapi): no lektor",
       f"{h} [KMM_Elite] spawn disabled until restart: boom",
       f"{h} [KMM_Gov] health: ok 5, pause 1 [KMM_Town.haul], off 1 [KMM_Ore.scan]"]
open(os.path.join(tmp, "debug.log"), "w", encoding="utf-8").write("\n".join(reg) + "\n")
open(os.path.join(tmp, "tempo.log"), "w", encoding="utf-8").write(f"{h} PAUSED restock 60 s: boom\n")
S._CACHE.clear()
hr = S.health_registry(t0)
txt = "\n".join(hr)
check(hr[0].startswith("реестр здоровья: СЛОМАНО 2, на паузе 3 механик (отказов 4), восстановлений 1"), f"сводка реестра: {hr[0]}")
check("СЛОМАНО: debug.log" in txt and "OFF (noapi)" in txt and "disabled until restart" in txt, "OFF и старое «disabled until restart» -> СЛОМАНО")
check("ПАУЗА debug.log:haul x2" in txt and "ПАУЗА debug.log:KMM_Town.haul x1" in txt and "ПАУЗА tempo.log:restock x1" in txt, "паузы по механикам отдельно, с числом отказов")
check("ВОССТАНОВЛЕНО KMM_Town.haul x1" in txt and "последняя сводка реестра" in txt, "восстановления и сводка KMM_Gov отдельно")
st, _, _ = S.marker_status(M[("debug.log", ": OFF (")], t0)
check(st == "!", f"маркер OFF -> [!] СЛОМАНО ({st})")
for key in (("debug.log", "-> pause"), ("tempo.log", "PAUSED")):
    st, _, note = S.marker_status(M[key], t0)
    check(st == "~" and "пауза и повтор" in note, f"маркер {key[1]} -> [~] пауза, не СЛОМАНО ({st})")
st, _, _ = S.marker_status(M[("debug.log", "recovered after")], t0)
check(st == "+", f"маркер recovered after -> [+] ({st})")
out = S.modules(t0)
blk = []
if out and out[0].startswith("СЛОМАНО"):
    for l in out[1:]:
        if not l.startswith("  ["):
            break
        blk.append(l)
check(any("OFF (" in l for l in blk) and not any("[~]" in l for l in blk), f"OFF — в блоке СЛОМАНО раздела модулей, паузы туда не попадают ({len(blk)} строк)")
check(any(l.startswith("  [~]") and "-> pause" in l for l in out), "паузы видны в маркерах как [~]")

# --- 7. T-013 step 5: P4 sign reader (player squad vs rivals met per day)
if os.path.exists(S.OFFSETS):
    os.remove(S.OFFSETS)
p4t = ts(t0 + datetime.timedelta(minutes=15))
open(os.path.join(tmp, "nemesis.log"), "w", encoding="utf-8").write("\n".join([
    f"{p4t} nemesis_born: Krell Ironjaw survived near Hub",
    f"{p4t} nemesis_hunter: Yoth Black Seal, hunter of United Cities, is on the trail of the Nameless again.",
    f"{p4t} appraise: app=42.0 own=65.0 (x5) ratio=0.65 seen=6 hidden=0 down=0 broken=false rbroken=false -> attack (Krell Ironjaw, 120m)",
    f"{p4t} appraise: app=48.0 own=60.0 (x5) ratio=0.80 seen=6 hidden=0 down=0 broken=false rbroken=false -> parley (Krell Ironjaw, 90m)",
    f"{p4t} beaten: Ruby went down to Beak Thing (51812-rebirth.mod) leader",
]) + "\n")
open(os.path.join(tmp, "outlaws.log"), "w", encoding="utf-8").write("\n".join([
    f"{p4t} [day 1] outlaw_new: Skeda",
    f"{p4t} [day 2] spawned near player: Skeda",
]) + "\n")
open(os.path.join(tmp, "fates.log"), "w", encoding="utf-8").write("\n".join([
    f"{p4t} [day 2] squad of Zenis (mercenary T0) spawned near player",
    f"{p4t} [day 2] memory LT_RIVAL on Zenis",
]) + "\n")
open(os.path.join(tmp, "chronicle.log"), "w", encoding="utf-8").write("1.5\t1\tnemesis_beat_again\ta\tb\n2.4\t2\tblack_market\tc\td\n")
S._CACHE.clear()
p4 = S.p4_rivals(t0, save_root=os.path.join(tmp, "no_saves"))
p4_txt = "\n".join(p4)
check("всего 5 за 2 (1..2) дн. (2.50/день)" in p4_txt, f"P4: счёт встреч и темп в день: {p4[0]}")
check("appraise 2, охотники 1, банды 1, герои 1" in p4_txt and "родилось 1, повторных 3, память LT 1" in p4_txt, f"P4: разбивка событий: {p4[0]}")
check("игрок ср. 45.0 vs соперник ср. 62.5 (ratio 0.73" in p4_txt, f"P4: оценка сил appraise: {p4_txt}")
check("сейвов за сессию нет" in p4_txt, "P4: без сейвов не падает")

# --- 8. T-013 step 5: performance report (Stock/Traces throttles, quantum > 8 ms, passes > 16 ms named)
pt = ts(t0 + datetime.timedelta(minutes=20))
open(os.path.join(tmp, "debug.log"), "w", encoding="utf-8").write("\n".join([
    f"{pt} [KMM_Gov] stock: throttle 1/2 (avg 0.61 ms > 0.60 ms)",
    f"{pt} [KMM_Gov] traces: throttle 1/2 (avg 0.69 ms > 0.60 ms)",
    f"{pt} [KMM_Gov] traces: throttle 1/4 (avg 1.12 ms > 0.60 ms)",
    f"{pt} [KMM_Gov] modules: stock avg 0.026 peak 6.95 ms thr 15% 1/2 def 2; traces avg 0.026 peak 21.45 ms thr 10% 1/4 def 16; clock qpc",
]) + "\n")
open(os.path.join(tmp, "stock.log"), "w", encoding="utf-8").write("\n".join([
    f"{pt}\tslow quantum scan 14.5 ms (peak 19.9, clock qpc)",
    f"{pt}\tslow quantum scan 16.1 ms (peak 32.6, clock qpc)",
    f"{pt}\tslow quantum sales 15.1 ms (peak 15.1, clock qpc)",
    f"{pt}\tslow quantum traders 9.0 ms (peak 9.0, clock qpc)",
]) + "\n")
S._CACHE.clear()
pf = S.perf_section(t0)
pf_txt = "\n".join(pf)
check("stock 1 (макс 1/2, пик 6.95 мс, thr 15%)" in pf_txt and "traces 2 (макс 1/4, пик 21.45 мс, thr 10%)" in pf_txt, f"perf: троттлинг Stock/Traces: {pf[0]}")
check("кванты > 8 мс (stock.log): 4" in pf_txt and "scan x2" in pf_txt and "sales x1" in pf_txt and "traders x1" in pf_txt, f"perf: кванты > 8 мс: {pf_txt}")
check("проходы > 16 мс: stock.scan (16.1 мс, пик 32.6 мс), traces (пик 21.45 мс)" in pf_txt, f"perf: проходы > 16 мс поимённо: {pf[-1]}")
open(os.path.join(tmp, "debug.log"), "w", encoding="utf-8").write(f"{pt} [KMM_Gov] modules: stock avg 0.01 peak 3.00 ms thr 0% 1/1 def 0; traces avg 0.01 peak 4.00 ms thr 0% 1/1 def 0; clock qpc\n")
open(os.path.join(tmp, "stock.log"), "w", encoding="utf-8").write(f"{pt}\tslow quantum traders 8.5 ms (peak 8.5, clock qpc)\n")
S._CACHE.clear()
pf_ok = "\n".join(S.perf_section(t0))
check("проходы > 16 мс: нет" in pf_ok, f"perf: без проходов > 16 мс -> нет: {pf_ok}")

# --- 9. приёмка задач T-004..T-013 (found / missing / contradicted, <= 3 строки-доказательства на задачу)
at = ts(t0 + datetime.timedelta(minutes=25))
for fn in ("debug.log", "deeds.log", "ore.log", "outlaws.log", "recruitrace.log", "nemesis.log",
           "siege.log", "rumors.log", "chronicle.log", "relicrace.log", "probe.log"):
    p = os.path.join(tmp, fn)
    if os.path.exists(p):
        os.remove(p)

# 9a. runtime-форматы из модулей и положительные/отрицательные acceptance-signs
open(os.path.join(tmp, "debug.log"), "w", encoding="utf-8").write("\n".join([
    f"{at} [KMM_Traces] pool outlaws 3/12",
    f"{at} [KMM_Traces] gate Heng ok d=1820 radius=1500",
    f"{at} [KMM_Conductor] brawl: United Cities hit Tech Hunters near Heng (model rel -10) in_town Heng",
    f"{at} [KMM_Conductor] cohab floor 4 pairs",
    f"{at} [KMM_Self] KO hold: Dust Boss (11-gamedata.base) by Ruka why=knockout limit=30s via=native+timer timer=2.0->30.0 key=abc123",
    f"{at} [KMM_Self] KO release: Dust Boss why=timeout held=30s asks=5 native=5 via=native+timer hook_calls=12 hook_miss=0 near=0 (override calls=5 miss_me=0 miss_key=0)",
    f"{at} [KMM_Traces] bounty hunt of United Cities skipped: 2 living hunter squads already near the player",
    f"{at} [KMM_Traces] native held read (first): imprisoned=true anyCaptured=false leader=ok UseStuffState=0 inSomething=false(-) isChained=false kidnapped=false -> imprisoned",
    f"{at} [KMM_Conductor] tribes: Bone Eater-Blood Reaver 15->7 why=raid",
    f"{at} [KMM_Traces] gear by place: 123-gamedata.base capped template (spawn Heng)",
]) + "\n")
open(os.path.join(tmp, "nemesis.log"), "w", encoding="utf-8").write(f"{at} npc persistent ok Krell (key 99-1)\n")
open(os.path.join(tmp, "ore.log"), "w", encoding="utf-8").write("\n".join([
    f"{at} KMM_Ore v3 active: world=W1 nodes in state=2 source=conductor write_level=true templates=14",
    f"{at} LINK worker=Ruka who=npc via=task:221 field=subject faction=12-gamedata.base -> node=2056-gamedata.base@1000,0 class=mine res=iron",
    f"{at} CHAIN ok=10 tasks=87:10 learned=- nodes=2 mines=1 linked=1 workers=1 at_node=1 player=0 npc=1 slave=0 via=task:16 npc_tasks=221:16 api=operators:read,snap:ok",
]) + "\n")
open(os.path.join(tmp, "siege.log"), "w", encoding="utf-8").write(f"{at} [KMM_Siege] siege Heng phase=camp\n")
open(os.path.join(tmp, "rumors.log"), "w", encoding="utf-8").write(f"{at} told event=12 text=United Cities marched on Bast.\n")
open(os.path.join(tmp, "chronicle.log"), "w", encoding="utf-8").write("2.0\t2\trelic_found\tTech Hunters\tExpedition found a relic.\n")
open(os.path.join(tmp, "probe.log"), "w", encoding="utf-8").write("\n".join([
    f"{at} PROBE faction_relations ok reads=3 sample=[0/0] delta=1 abs=0 skip=0 aligned=3",
    f"{at} PROBE town_owners ok checked=4 towns=12 fac_ok=1 repl_ok=1",
]) + "\n")
S._CACHE.clear()
orig_scan = S._scan_save_acceptance
orig_saves = S._session_saves
S._session_saves = lambda t0_, save_root=None: [(now, "test_save", tmp)]
S._scan_save_acceptance = lambda d: {
    "save": "test_save", "persistent_total": 12, "persistent_non_res": 5,
    "bar_overcap": 0, "bar_overcap_ev": None, "relic_remote": 4,
    "racket_in": 0, "racket_in_ev": None, "racket_out": 2,
    "column_patrols": 1, "column_patrol_ev": "War Column (KMM): 1820m from Heng (radius 1500m)",
    "young_shek": 0, "young_shek_ev": None, "shek_hive_ext": 6,
    "shek_hive_goggles": 3, "shek_hive_scarves": 3,
    "monster_hats": 0, "monster_hats_ev": None,
    "runtime_town_overcap": 0, "runtime_town_ev": None, "town_coords_available": True, "elite_gate": 3,
    "castaway_bounties": [("Horus", 30000), ("Fulgrim", 18000), ("Recruit", 800)], "castaway_start": True,
    "gear_freq": {"clashes": {}, "clash_total": 0, "monotony_flags": [], "factions": {"United Cities": {"npcs": 30, "clashes": {}}}},
}
acc = S.acceptance_signs(t0)
acc_txt = "\n".join(acc)
for tid in ("T-004", "T-005", "T-006", "T-007", "T-008", "T-009", "T-010", "T-011", "T-012", "T-013"):
    hdr = [i for i, l in enumerate(acc) if l.startswith(tid + " ")]
    check(len(hdr) == 1, f"приёмка {tid}: одна сводная строка")
    if hdr:
        i0 = hdr[0]
        evs = []
        for l in acc[i0 + 1:]:
            if re.match(r"^T-\d{3} ", l):
                break
            evs.append(l)
        check(len(evs) <= 3, f"приёмка {tid}: не более 3 строк-доказательств ({len(evs)})")
        if tid == "T-004":
            check("contradicted 1" in acc[i0], "T-004 mismatch: KMM_Nemesis npc persistent ok is quoted as contradictory")
        else:
            check("contradicted 0" in acc[i0], f"приёмка {tid} позитив: contradicted 0 ({acc[i0][:90]})")
check("pool outlaws 3/12" in acc_txt and "gate Heng ok d=1820" in acc_txt and "cohab floor 4 pairs" in acc_txt, "приёмка: цитирует строки T-004/T-007")
check("KO release: Dust Boss" in acc_txt, "приёмка: цитирует KO T-008 (руда снята 26.11, T-016)")
check("tribes: Bone Eater-Blood Reaver 15->7 why=raid" in acc_txt and "siege Heng phase=camp" in acc_txt, "приёмка: цитирует T-012/T-013")
check("npc persistent ok Krell" in acc_txt and "asks=5 native=5" in acc_txt, "приёмка: точные runtime-форматы T-004/T-008")
check("T-005 (task file unavailable)" in acc_txt and "has no Acceptance section" in acc_txt, "приёмка: пробелы в файлах T-005/T-010/T-011")

# Additional log readers: native+timer, bridge ripple exclusion, and recruit pool handoff.
open(os.path.join(tmp, "debug.log"), "a", encoding="utf-8").write(f"{at} [KMM_Self] KO release: Dust Boss via=native+timer\n")
open(os.path.join(tmp, "deeds.log"), "w", encoding="utf-8").write(f"{at} bridge ripple calls are not deeds: skipped\n")
open(os.path.join(tmp, "recruitrace.log"), "w", encoding="utf-8").write(
    f"{at} recruit pool full, waiting for released squads to unload\n{at} squad stays temporary Kang: cap\n")
S._CACHE.clear()
for logname, marker in (
    ("debug.log", "via=native+timer"),
    ("deeds.log", "bridge ripple calls are not deeds"),
    ("recruitrace.log", "recruit pool full"),
    ("recruitrace.log", "squad stays temporary"),
):
    status, _, _ = S.marker_status(M[(logname, marker)], t0)
    check(status == "+", f"session_report reads [{logname}] {marker}")

# 9b. негативный проход (contradicted): шторм cap, чужие persistent-строки, KO native-idle/miss, Ore nodes=0, утечки текста T-011, нарушения в сейве
open(os.path.join(tmp, "debug.log"), "w", encoding="utf-8").write("\n".join(
    [f"{ts(t0 + datetime.timedelta(minutes=26, seconds=i))} [KMM_Traces] native ext:x: persistent FAIL cap outlaws 12" for i in range(6)] + [
        f"{at} [KMM_Self] KO release: Guard why=timeout held=28s asks=0 native=0 via=native-idle hook_calls=40 hook_miss=12 near=0 (override calls=0 miss_me=0 miss_key=0)",
    ]
) + "\n")
open(os.path.join(tmp, "outlaws.log"), "w", encoding="utf-8").write(f"{at} persistent ok Skeda\n")
open(os.path.join(tmp, "ore.log"), "w", encoding="utf-8").write(f"{at} CHAIN task_other=100 idle=50 tasks=31:50 learned=- nodes=0 mines=0 linked=0 workers=0 at_node=0\n")
open(os.path.join(tmp, "rumors.log"), "w", encoding="utf-8").write(f"{at} told event=1 text=A band of 5007288-Soulbody.mod hit the The Hub (KMM Patrol).\n")
open(os.path.join(tmp, "relicrace.log"), "w", encoding="utf-8").write(f"{at} Отряд нашёл реликвию\n")
open(os.path.join(tmp, "probe.log"), "w", encoding="utf-8").write(f"{at} PROBE town_owners fail TownBase:getFaction unreadable\n")
S._scan_save_acceptance = lambda d: {
    "save": "bad_save", "persistent_total": 10, "persistent_non_res": 2,
    "bar_overcap": 2, "bar_overcap_ev": "Bar_1: Power Armour [RELIC]", "relic_remote": 0,
    "racket_in": 1, "racket_in_ev": "Outlaws_1 in Heng", "racket_out": 0,
    "column_patrols": 0, "column_patrol_ev": None,
    "young_shek": 1, "young_shek_ev": "Shek_1: race=10-Young_Shek.mod", "shek_hive_ext": 0,
    "shek_hive_goggles": 0, "shek_hive_scarves": 0,
    "monster_hats": 1, "monster_hats_ev": "Fish_1: Straw Hat",
    "runtime_town_overcap": 1, "runtime_town_ev": "Traces_1 in Heng: Relic Sword [RELIC]", "town_coords_available": True, "elite_gate": 0,
    "castaway_bounties": [("Horus", 25000), ("Angron", 1500)], "castaway_start": True,
    "gear_freq": {"clashes": {"excluded": 3}, "clash_total": 3, "monotony_flags": [{"faction": "Bandits", "slot": "weapon", "monotony": 0.9, "item": "Iron Club"}],
                  "factions": {"United Cities": {"npcs": 30, "clashes": {"foreign_culture": 3}}}},
}
S._CACHE.clear()
acc_bad = "\n".join(S.acceptance_signs(t0))
for tid in ("T-004", "T-006", "T-007", "T-009", "T-012", "T-013"):   # T-008: KO miss is information, ore retired (T-016)
    line = next(l for l in acc_bad.splitlines() if l.startswith(tid + " "))
    check("contradicted 0" not in line, f"приёмка {tid} негатив: противоречие поймано ({line[:90]})")
S._scan_save_acceptance = orig_scan
S._session_saves = orig_saves

# 10. T-019: каждый запуск после прошлого отчёта со своим окном, здоровьем и следами краша; переписанное названо потерянным
run_dir = tempfile.mkdtemp(prefix="kmm_srlaunch_")
S.LOGS = S.STATE = run_dir
S.OFFSETS = os.path.join(run_dir, "session_offsets.json")
S.GAME_DIR = os.path.join(run_dir, "game")
S.LUALOG = os.path.join(run_dir, "lua", "KenshiLua.log")
os.makedirs(S.GAME_DIR)
os.makedirs(os.path.dirname(S.LUALOG))
S.run_tool = lambda script: "HEALTH " + script
A = datetime.datetime(2026, 11, 26, 22, 39, 20)    # запуск 1: упал в A+24 мин
B = datetime.datetime(2026, 11, 26, 23, 3, 51)     # запуск 2: перезапуск через 16 с после краша
crash = datetime.datetime(2026, 11, 26, 23, 3, 35)


def put(path, text, when=None):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    if when:
        os.utime(path, (when.timestamp(), when.timestamp()))


def sec_(base, n):
    return ts(base + datetime.timedelta(seconds=n))


put(os.path.join(run_dir, "deeds.log"), f"{sec_(A, 9)} affectRelations hook registered\n{sec_(B, 4)} affectRelations hook registered\n")
put(os.path.join(run_dir, "debug.log"), "\n".join([
    f"{sec_(A, 12)} [KMM_Self] KO hold: override registered at load",
    f"{sec_(A, 600)} [KMM_Gov] health shelter: OFF (crash)",
    f"{sec_(A, 1450)} [KMM_Gov] load gate: open",
    f"{sec_(B, 7)} [KMM_Self] KO hold: override registered at load"]) + "\n")
put(os.path.join(run_dir, "probe.log"), f"{sec_(A, 500)} PROBE summary ok=47 fail=0 absent=0 pass=1 ms=1.0\n")
put(S.LUALOG, f"{ts(B)}.480 [LOG] KenshiLua logger initialized\n", B + datetime.timedelta(seconds=9))
put(os.path.join(S.GAME_DIR, "kenshi.log"), "23:03:40: Creating resource group General\n", B - datetime.timedelta(seconds=6))
put(os.path.join(S.GAME_DIR, "RE_Kenshi_log.txt"), "0.000 RE_Kenshi: RE_Kenshi 0.3.5\n", B + datetime.timedelta(seconds=10))
put(os.path.join(S.GAME_DIR, "crashDump1.0.65_x64.zip"), "zip", crash)
put(os.path.join(run_dir, "crash.txt"), f"{ts(crash)} crash (heap corruption) code 0xC0000374\nstack\n", crash)
put(os.path.join(run_dir, "crash.dmp"), "", crash)
S._CACHE.clear()
runs = S.launches()
check(len(runs) == 2 and runs[0]["start"] == A + datetime.timedelta(seconds=9) and runs[1]["start"] == B - datetime.timedelta(seconds=11)
      and runs[0]["next"] == runs[1]["start"] and runs[0]["last"] == A + datetime.timedelta(seconds=1450),
      f"запуски: два окна, начало последнего — старт процесса из kenshi.log ({[(r['start'], r['last']) for r in runs]})")
put(S.OFFSETS, json.dumps({"debug.log": [[ts(A - datetime.timedelta(hours=1)), 0]]}))
sel, _ = S.select_launches(runs, S.last_report_time())
check(len(sel) == 2, "запуски: после прошлого отчёта берутся оба, перезапуск не прячет сыгранное окно")
check(S.select_launches(runs, runs[1]["start"])[0] == runs[1:] and S.select_launches(runs, B + datetime.timedelta(days=1))[0] == runs[1:]
      and S.select_launches(runs, None)[0] == runs[1:], "запуски: граница отсекает старые; без новых и без отчёта — последний")
check(S.since_arg(["--since", "2026-11-26 22:00"]) == datetime.datetime(2026, 11, 26, 22, 0)
      and S.since_arg(["--since=2026-11-26"]) == datetime.datetime(2026, 11, 26) and S.since_arg(["--no-offsets"]) is None,
      "--since разбирается")
one, two = "\n".join(S.launch_section(runs[0], 2)), "\n".join(S.launch_section(runs[1], 2))
check("краш: КРАШ" in one and "crashDump1.0.65_x64.zip" in one and "code 0xC0000374" in one and "(пустой)" in one,
      "запуск 1: краш с тремя следами")
lost = next((l for l in one.splitlines() if l.startswith("ПОТЕРЯНО (")), "")
check(all(n in lost for n in ("KenshiLua.log", "kenshi.log", "RE_Kenshi_log.txt")), "запуск 1: переписанные логи названы потерянными")
check("СЛОМАНО 1" in one and "ok=47" in one and "HEALTH" not in one, "запуск 1: своё здоровье из логов окна, без health последнего")
check("краш: записей о краше нет" in two and "ПОТЕРЯНО" not in two and "HEALTH health.py" in two and "СЛОМАНО 0" in two,
      "запуск 2: без краша, чужой отказ и дамп не приписаны")
put(os.path.join(run_dir, "crash.txt"), f"{sec_(B, 30)} crash (access violation)\n", B + datetime.timedelta(seconds=30))
one, two = "\n".join(S.launch_section(runs[0], 2)), "\n".join(S.launch_section(runs[1], 2))
check("logs/crash.txt: ПОТЕРЯНО" in one and "crash (access violation)" in two and "краш: КРАШ" in two,
      "crash.txt переписан поздним крашем: у раннего запуска запись названа потерянной")
os.remove(os.path.join(run_dir, "crash.txt"))
os.remove(os.path.join(run_dir, "crash.dmp"))
put(os.path.join(S.GAME_DIR, "crashDump1.0.65_x64.zip"), "zip", B + datetime.timedelta(seconds=30))
check("краш: неизвестно" in "\n".join(S.launch_section(runs[0], 2)), "только поздний дамп: падал ли ранний запуск — неизвестно")
put(os.path.join(S.GAME_DIR, "kenshi.log"), "23:30:00: Creating resource group General\n", B + datetime.timedelta(minutes=27))
S._CACHE.clear()
runs = S.launches()
check(len(runs) == 3 and runs[2]["bare"] and "до загрузки скриптов" in "\n".join(S.launch_section(runs[2], 3)),
      "процесс без строк KMM — отдельный запуск")

# 11. T-019: копии плагина (logs/exit_keep, logs/crash_keep) и crashDump zip читаются; без них лог назван потерянным
put(os.path.join(S.GAME_DIR, "kenshi.log"), "23:03:40: Creating resource group General\n", B - datetime.timedelta(seconds=6))
zip_path = os.path.join(S.GAME_DIR, "crashDump1.0.65_x64.zip")
with zipfile.ZipFile(zip_path, "w") as z:
    z.writestr("kenshi.log", "22:39:13: Creating resource group General\n23:03:30: Unhandled exception 0xC0000005\n")
    z.writestr("kenshi_info.log", "info\n")
os.utime(zip_path, (crash.timestamp(), crash.timestamp()))
S._CACHE.clear()
runs = S.launches()
one = "\n".join(S.launch_section(runs[0], 2))
lost = next((l for l in one.splitlines() if l.startswith("ПОТЕРЯНО (")), "")
check("kenshi.log: из crashDump1.0.65_x64.zip" in one and "признаков краша 1" in one and "Unhandled exception" in one,
      "запуск 1: kenshi.log прочитан из crashDump zip")
check("KenshiLua.log" in lost and "RE_Kenshi_log.txt" in lost and " kenshi.log" not in lost, f"запуск 1: потеряно только то, чего нет нигде ({lost})")
keep_exit = os.path.join(run_dir, "exit_keep", "2")
keep_crash = os.path.join(run_dir, "crash_keep", crash.strftime("%Y%m%d_%H%M%S"))
for d in (keep_exit, keep_crash):
    os.makedirs(d)
put(os.path.join(keep_crash, "crash.txt"), f"{ts(crash)} crash (access violation) kept\n")
put(os.path.join(keep_crash, "kenshi.log"), "22:39:13: Creating resource group General\n23:03:35: from the crash copy\n")
put(os.path.join(keep_exit, "KenshiLua.log"), f"{ts(A)}.480 [LOG] KenshiLua logger initialized\n{sec_(A, 700)}.000 [ERROR] boom in the played window\n"
    f"{sec_(A, 701)}.000 [WARN] careful\n")
put(os.path.join(run_dir, "crash.txt"), f"{sec_(B, 30)} crash (later one)\n", B + datetime.timedelta(seconds=30))
S._CACHE.clear()
runs = S.launches()
check(len(runs) == 2 and runs[0]["start"] == A, f"копия KenshiLua.log даёт начало запуска ({[r['start'] for r in runs]})")
one, two = "\n".join(S.launch_section(runs[0], 2)), "\n".join(S.launch_section(runs[1], 2))
check("KenshiLua.log: копия logs/exit_keep/2/KenshiLua.log" in one and "ошибок [ERROR] 1" in one and "boom in the played window" in one
      and "предупреждений [WARN] 1" in one, "запуск 1: ошибки Lua из копии exit_keep")
check(f"logs/crash_keep/{crash:%Y%m%d_%H%M%S}" in one and "crash (access violation) kept" in one and "краш: КРАШ" in one
      and "logs/crash.txt: ПОТЕРЯНО" not in one and "from the crash copy" not in two and "kept" not in two, "запуск 1: краш из crash_keep, чужому окну не приписан")
check(f"kenshi.log: копия logs/crash_keep/{crash:%Y%m%d_%H%M%S}/kenshi.log" in one, "запуск 1: копия kenshi.log берётся раньше zip")
lost = next((l for l in one.splitlines() if l.startswith("ПОТЕРЯНО (")), "")
check(lost.split(":", 1)[-1].split("—")[0].strip() == "RE_Kenshi_log.txt", f"запуск 1: потерян только RE_Kenshi_log.txt ({lost})")
check("boom in the played window" not in two, "копия раннего запуска не показана у позднего")

# 12. R1: install time and the module summaries over every launch since it
man = os.path.join(run_dir, "installed_manifest.json")
rel = os.path.join(run_dir, "releases")
os.makedirs(os.path.join(rel, "20261125_010203_pre_install"))
os.makedirs(os.path.join(rel, "20261126_200000_pre_install"))
check(S.installed_time(man, rel) == (datetime.datetime(2026, 11, 26, 20, 0), "backup/releases"), "install time: newest release snapshot without a manifest")
put(man, json.dumps({"stamp": "20261126_220000"}))
check(S.installed_time(man, rel) == (datetime.datetime(2026, 11, 26, 22, 0), "rules/installed_manifest.json"), "install time: manifest stamp first")
keep_installed, S.INSTALLED = S.INSTALLED, man
check(S.since_arg(["--since", "install"]) == datetime.datetime(2026, 11, 26, 22, 0), "--since install reads the install stamp")
S.INSTALLED = keep_installed
G = "[KMM_Gov] "
put(os.path.join(run_dir, "debug.log"), "\n".join([
    f"{sec_(A, -7200)} {G}mod elite: on | tries 999 ok 9 | why before install=999",
    f"{sec_(A, 300)} {G}mod elite: on, ticks 5 skipped 0 | tries 10 ok 0 | last wealth below need | why wealth below need=10",
    f"{sec_(A, 600)} {G}mod elite: on, ticks 9 skipped 0 | tries 30 ok 0 | last wealth below need | why wealth below need=30 | stats weak=2",
    f"{sec_(A, 600)} {G}mod siege: not loaded | tries - ok -",
    f"{sec_(A, 610)} {G}why elite Guard: wealth below need (wealth x1.10 of start, day 3)",
    f"{sec_(A, 900)} {G}mods unchanged (timer): elite",
    f"{sec_(B, 300)} {G}mod elite: on, ticks 4 skipped 0 | tries 5 ok 1 | last chance roll | why chance roll=4; wealth below need=1"]) + "\n")
S._CACHE.clear()
mods = "\n".join(S.module_section([A, B], A - datetime.timedelta(seconds=60)))
check("elite [on]: запусков 2, попыток 35, успехов 1; последняя помеха: chance roll; помехи: wealth below need 31, chance roll 4" in mods
      and "999" not in mods, f"modules: the latest line of each launch is added up, lines before the install are out ({mods})")
check("why Guard: wealth below need" in mods and "siege [not loaded]" in mods, "modules: why lines and modules without attempts are named")
S._CACHE.clear()
check("сводок модулей в окне нет" in S.module_section([A], B + datetime.timedelta(days=2))[0], "modules: an empty window says so")
# the Gov side writes the lines session_report reads
sys.path.insert(0, (KMM_ROOT + r"\tools\test"))
import lua_harness as _lh  # noqa: E402

L, st = _lh.open_lua()
run = _lh.runner(L, st)
gov_log = os.path.join(run_dir, "gov.log").replace("\\", "/")
gov_src = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init\KMM_Gov.lua").replace("\\", "/")
run(f'''
dofile("{gov_src}")
local G = KMM_Gov
G.cfg.debug_log = "{gov_log}"
G.cfg.why_lines = 2
KMM_Elite = {{ stats = function() return {{ weak = 3, spawned = 0 }} end }}
KMM_Cut = {{ stats = function() return {{ candidates = 4, amputate = 1 }} end, _M = {{ skips = {{ ["amputate: chance"] = 3 }}, skip_last = "amputate: chance" }} }}
KMM_Limbs = {{ stats = nil }}
KMM_Fates = {{ stats = function() error("boom") end }}
G.tried("elite"); G.tried("elite"); G.did("elite")
G.why("elite", "wealth below need", "Guard", "x1.1"); G.why("elite", "wealth below need", "Guard", "x1.2")
G.why("elite", "a;b|c=d", "Other"); G.why("elite", "faction cooldown", "Third")
G.mod_report("timer")
G.mod_report("save")   -- inside mod_gap: nothing
MS_t = G._mods.t; G._mods.t = MS_t - 100
G.mod_report("save")
''', "gov")
got = open(gov_log, encoding="utf-8").read().splitlines()
whys_ = [l for l in got if " why " in l and "[KMM_Gov] why " in l]
check(len(whys_) == 2 and "why elite Guard: wealth below need (x1.1)" in whys_[0] and "a b c d" in whys_[1], f"Gov why: once per subject and cause, bounded ({whys_})")
body = {m.group(1): S._mod_body(m.group(2)) for m in (S.GOV_MOD.match(l) for l in got) if m}
check(body["elite"]["tries"] == 2 and body["elite"]["ok"] == 1 and body["elite"]["last"] == "faction cooldown"
      and body["elite"]["why"]["wealth below need"] == 2 and body["elite"]["stats"] == "weak=3", f"Gov mod line: elite ({body.get('elite')})")
check(body["cut"]["tries"] == 4 and body["cut"]["ok"] == 1 and body["cut"]["why"] == {"amputate: chance": 3} and body["cut"]["last"] == "amputate: chance",
      f"Gov mod line: the skip counters of Cut are reused ({body.get('cut')})")
check(body["siege"]["state"] == "not loaded" and body["fates"]["state"] == "on, counters unread", "Gov mod line: absent and failing modules are named")
check(sum(1 for l in got if S.GOV_MOD.match(l)) == len(body) and sum("mods unchanged (save): conductor" in l for l in got) == 1,
      "Gov mod lines: a second pass within the gap writes nothing, a later one only names unchanged modules")
run('G = KMM_Gov; G.cfg.report_s = 1; G.run("elite", function() end); G._rep.t = os.clock() - 5; G.tried("elite"); G.run("elite", function() end)', "gov report")
got = open(gov_log, encoding="utf-8").read()
check("[KMM_Gov] modules: elite" in got and "mod elite: on, ticks 2 skipped 0 | tries 3 ok 1" in got, "Gov summary carries the module lines")

# worker-thread warning of KenshiLua.log -> an error line (lessons 30.11, W2)
_w = ["[WARN] Event 'Foo::bar' raised on a game worker thread; none is registered", "[INFO] fine line"]
_o = S.lua_summary(_w)
check(any("ERROR worker-thread event with no handler" in l and "Foo::bar" in l for l in _o), "worker thread warning -> ERROR line with the event name")
check(not any("ERROR worker-thread" in l for l in S.lua_summary(_w[1:])), "a normal line gives no worker-thread error")
print("ALL OK" if not FAILS else "FAIL %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
