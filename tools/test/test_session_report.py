"""Self-check of session_report (B3 I8): the markers do not lie.
1) every MARKERS marker occurs in the Lua sources (outside comment lines) of the modules that write to the given log;
   if the marker line goes only to KenshiLua.log (KC.log / a local log without a file write) while the marker is searched in another log - FAIL;
2) KenshiLua.log is read by the absolute path of the KenshiLua folder;
3) a log without timestamps changed during the session does not "go silent": counted with the sign ≈;
   with the sizes of the previous report only new lines are taken; an unchanged log -> silent;
4) a burst of identical lines in one second (an offline test) does not count; asks=0 in all lines -> [0].
python -I -X utf8 tools/test/test_session_report.py -> ALL OK / FAIL (exit code 1)."""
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


# --- 1. markers against the sources
SRC = {}
for p in glob.glob(BUILD + r"\KMM_*\scripts\**\*.lua", recursive=True):
    txt = open(p, encoding="utf-8", errors="replace").read()
    SRC[p] = (txt, "\n".join(l for l in txt.splitlines() if not l.lstrip().startswith("--")))


def writers(logname):
    if logname == "KenshiLua.log":   # all modules: KC.log and the local log() of each write there
        return list(SRC)
    if logname == "debug.log":
        return [p for p, (t, _) in SRC.items() if "debug.log" in t or "debug_log" in t or "KC.sub_log" in t]
    if logname == "chronicle.log":
        return [p for p, (t, _) in SRC.items() if "chronicle" in t or "KC.emit(" in t]   # KC.emit writes chronicle.log (Base)
    return [p for p, (t, _) in SRC.items() if logname in t or (logname == "probe.log" and "P.emit" in t)]   # dialogue probes emit through P.emit


def kenshilua_only(fn, txt):
    """The logger writes only to KenshiLua.log: the body contains KenshiLua.log and writes no file."""
    if fn == "KC.log":
        m = re.search(r"function KC\.log\(.*?\n\s*end\b|function KC\.log\(.*?\bend\n", "\n".join(t for t, _ in SRC.values()), re.S)
    else:
        m = re.search(r"local function " + re.escape(fn) + r"\(.*?(\n\s*end\b|\bend\n)", txt, re.S)
    if not m:
        return False
    body = m.group(0)
    return "KenshiLua.log" in body and not re.search(r"io\.open|append_file|dlog\(|:write\(", body)


def caller(line, pos):
    """The name of the logger with the marker string among its arguments: the last call before it, except string.format/tostring."""
    pre = re.sub(r'"(?:[^"\\]|\\.)*"' + "|" + r"'(?:[^'\\]|\\.)*'", '""', line[:pos])   # "player (" inside a string is not a call
    pre = re.split(r"[\"']", pre.replace('""', "\x01"))[0].replace("\x01", '""')   # an open string with the marker - cut off
    names = [m.group(1) for m in re.finditer(r"([\w.:]+)\s*\(", pre)]
    names = [n for n in names if n not in ("string.format", "tostring", "format", "S", "string.rep")]
    return names[-1] if names else None


WILD = chr(0)
LIT = re.compile(r'"((?:[^"\\]|\\.)*)"' + "|" + r"'((?:[^'\\]|\\.)*)'")
SPEC = re.compile(r"%[-+ #0]*\d*(?:\.\d+)?[sdfiqgxXc]")


def templates(code):
    """Code lines -> templates: the text of string literals as is, %-specifiers and code between literals - a substitution (WILD)."""
    out = []
    for l in code.splitlines():
        lits = list(LIT.finditer(l))
        if lits:
            t = WILD.join(SPEC.sub(WILD, (m.group(1) if m.group(1) is not None else m.group(2)).replace("\\t", "\t")) for m in lits)
            out.append(WILD + t + WILD)
    return out


def fits(stem, t):
    """stem is a substring of some substitution of the template t, and the template literal covers at least half of stem (at least 3 characters)."""
    n, m, best = len(stem), len(t), -1
    for j0 in range(m):
        if t[j0] != WILD and t[j0] != stem[0]:
            continue
        cur, j = {0: 0}, j0
        while j < m and cur:
            nxt = {}
            for i, c in cur.items():
                if t[j] == WILD:
                    for k in range(i, n + 1):   # the substitution eats stem[i:k]
                        nxt[k] = max(nxt.get(k, -1), c)
                elif stem[i] == t[j]:
                    nxt[i + 1] = max(nxt.get(i + 1, -1), c + 1)
            if n in nxt:
                best = max(best, nxt[n])
            cur = {i: c for i, c in nxt.items() if i < n}
            j += 1
    return best >= max(3, (n + 1) // 2)


def in_source(stem, p):
    """A marker in the source: verbatim; by the string template (format / ..); or in parts - the string is assembled in a helper
    (CA.log adds "campaign: ", y2_fail(what) - "PROSPERITY " .. what): every word of the marker is in the file's literals."""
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
    check(bool(found), f"marker [{f}] \"{stem}\" is in the sources of the modules that write this log ({len(ws)} files)")
    if found and f != "KenshiLua.log":
        calls = []
        for p in found:
            for l in SRC[p][1].splitlines():
                i = l.find(stem)
                if i >= 0:
                    calls.append((p, caller(l, i)))
        calls = [(p, c) for p, c in calls if c]   # the line is not in a call (a return/scenario table) - not a log write
        only_lua = bool(calls) and all(kenshilua_only(c, SRC[p][0]) for p, c in calls)
        check(not only_lua, f"marker [{f}] \"{stem}\" is written not only to KenshiLua.log ({sorted({c for _, c in calls if c})[:3]})")
    if rest:
        check(re.compile(rest[0]).groups == 1, f"marker \"{stem}\": the value regex has one group")

# --- 2. path of KenshiLua.log
check(os.path.isabs(S.LUALOG) and S.LUALOG.lower().endswith(r"3817000612\logs\kenshilua.log"), "KenshiLua.log: an absolute path in the KenshiLua folder")
check(S.log_path("KenshiLua.log") == S.LUALOG and S.log_path("debug.log") == os.path.join(S.LOGS, "debug.log"), "log_path: KenshiLua.log and logs/*")

# --- 3-4. analysis in a temporary folder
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
check(mode == "old" and not ls, f"a log without timestamps, unchanged since the session start -> silent ({mode})")
open(os.path.join(tmp, "chronicle.log"), "w", encoding="utf-8").write("1.0\t1\tblack_market\ta\tb\n")
S._CACHE.clear()
st, n, _ = S.marker_status(M[("chronicle.log", "\tblack_market\t")], t0)
check(st == "+" and n.startswith("≈"), f"a log without timestamps, changed in the session: the whole file with the sign ≈ ({st} {n})")
st, n, _ = S.marker_status(M[("debug.log", "override registered at load")], t0)
check(st == "+" and n == "1", f"a burst of 26 lines per second is thrown out, the real line remained ({st} {n})")
st, n, note = S.marker_status(M[("debug.log", "KO release:")], t0)
check(st == "0" and n == "1", f"KO release asks=0 in the session -> [0], a line before the session does not count ({st} {n}{note})")
out = S.modules(t0)
check(any("chronicle.log" in l and "no timestamps" in l for l in out) and not any(l.startswith("silent during") and "chronicle.log" in l for l in out),
      "chronicle.log is in the modules section, not in \"silent\"")
# with the sizes of the previous report only new lines are taken
size = os.path.getsize(os.path.join(tmp, "chronicle.log"))
json.dump({"chronicle.log": [[ts(t0 - datetime.timedelta(minutes=10)), size]]}, open(S.OFFSETS, "w", encoding="utf-8"))
open(os.path.join(tmp, "chronicle.log"), "a", encoding="utf-8").write("2.0\t2\tblack_market\tc\td\n")
S._CACHE.clear()
ls, mode = S.session_lines("chronicle.log", t0)
check(mode == "offset" and ls == ["2.0\t2\tblack_market\tc\td"], f"a log without timestamps + the previous report's size -> only new lines ({mode} {ls})")
st, n, _ = S.marker_status(M[("chronicle.log", "\tblack_market\t")], t0)
check(st == "+" and n == "1", f"a deal before the session does not count ({st} {n})")

# --- 5. KMM_Probe self-check: the line format matches the source, the section prints fail/absent, the result, broke/fixed
PSRC = open(os.path.join(BUILD, r"KMM_Conductor\scripts\init\KMM_Probe.lua"), encoding="utf-8").read()
check('" PROBE " .. name .. " " .. st .. " "' in PSRC and "PROBE summary ok=%d fail=%d absent=%d pass=%d" in PSRC and "logs/probe.log" in PSRC,
      "KMM_Probe writes \"PROBE <name> <status> <value>\" and a summary into logs/probe.log - the format that session_report parses")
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
check(sec[0].startswith("result: ok=3 fail=0 absent=1"), f"result by the last status of each probe (pass 2 refines 1): {sec[0][:60]}")
check("[?] absent item_value" in txt and "FAIL update_list" not in txt, "absent with a reason; a fail fixed by pass 2 does not hang")
check("FIXED smell" in txt and "broke 0, fixed 1" in txt, "comparison with the previous session: smell was fixed")
open(os.path.join(tmp, "probe.log"), "w", encoding="utf-8").write("\n".join(pl[:9]) + "\n")
sec = S.probe_section(t0)
txt = "\n".join(sec)
check("[!] FAIL update_list: n=40 has(player)=false" in txt and "BROKE update_list" in txt, "a fail is printed and goes into \"broke\"")
open(os.path.join(tmp, "probe.log"), "w", encoding="utf-8").write("\n".join(pl[:4]) + "\n")
check("no self-check lines for the session" in S.probe_section(t0)[0], "no passes in the session -> said outright")
os.remove(os.path.join(tmp, "probe.log"))
check("no probe.log" in S.probe_section(t0)[0], "no probe.log -> said outright")

# --- 6. KMM_Gov health registry: OFF -> BROKEN, pauses and recoveries separately, the old "disabled until restart" is BROKEN too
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
check(hr[0].startswith("health registry: BROKEN 2, paused 3 mechanics (failures 4), recoveries 1"), f"registry summary: {hr[0]}")
check("BROKEN: debug.log" in txt and "OFF (noapi)" in txt and "disabled until restart" in txt, "OFF and the old \"disabled until restart\" -> BROKEN")
check("PAUSE debug.log:haul x2" in txt and "PAUSE debug.log:KMM_Town.haul x1" in txt and "PAUSE tempo.log:restock x1" in txt, "pauses by mechanic separately, with the failure count")
check("RECOVERED KMM_Town.haul x1" in txt and "last registry summary" in txt, "recoveries and the KMM_Gov summary separately")
st, _, _ = S.marker_status(M[("debug.log", ": OFF (")], t0)
check(st == "!", f"marker OFF -> [!] BROKEN ({st})")
for key in (("debug.log", "-> pause"), ("tempo.log", "PAUSED")):
    st, _, note = S.marker_status(M[key], t0)
    check(st == "~" and "pause and retry" in note, f"marker {key[1]} -> [~] pause, not BROKEN ({st})")
st, _, _ = S.marker_status(M[("debug.log", "recovered after")], t0)
check(st == "+", f"marker recovered after -> [+] ({st})")
out = S.modules(t0)
blk = []
if out and out[0].startswith("BROKEN"):
    for l in out[1:]:
        if not l.startswith("  ["):
            break
        blk.append(l)
check(any("OFF (" in l for l in blk) and not any("[~]" in l for l in blk), f"OFF is in the BROKEN block of the modules section, pauses do not get there ({len(blk)} lines)")
check(any(l.startswith("  [~]") and "-> pause" in l for l in out), "pauses are visible in the markers as [~]")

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
check("5 in total over 2 (1..2) days (2.50/day)" in p4_txt, f"P4: encounter count and rate per day: {p4[0]}")
check("appraise 2, hunters 1, gangs 1, heroes 1" in p4_txt and "born 1, rematches 3, LT memory 1" in p4_txt, f"P4: event breakdown: {p4[0]}")
check("player avg 45.0 vs rival avg 62.5 (ratio 0.73" in p4_txt, f"P4: appraise strength estimate: {p4_txt}")
check("no saves for the session" in p4_txt, "P4: does not fail without saves")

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
check("stock 1 (max 1/2, peak 6.95 ms, thr 15%)" in pf_txt and "traces 2 (max 1/4, peak 21.45 ms, thr 10%)" in pf_txt, f"perf: Stock/Traces throttling: {pf[0]}")
check("quanta > 8 ms (stock.log): 4" in pf_txt and "scan x2" in pf_txt and "sales x1" in pf_txt and "traders x1" in pf_txt, f"perf: quanta > 8 ms: {pf_txt}")
check("passes > 16 ms: stock.scan (16.1 ms, peak 32.6 ms), traces (peak 21.45 ms)" in pf_txt, f"perf: passes > 16 ms by name: {pf[-1]}")
open(os.path.join(tmp, "debug.log"), "w", encoding="utf-8").write(f"{pt} [KMM_Gov] modules: stock avg 0.01 peak 3.00 ms thr 0% 1/1 def 0; traces avg 0.01 peak 4.00 ms thr 0% 1/1 def 0; clock qpc\n")
open(os.path.join(tmp, "stock.log"), "w", encoding="utf-8").write(f"{pt}\tslow quantum traders 8.5 ms (peak 8.5, clock qpc)\n")
S._CACHE.clear()
pf_ok = "\n".join(S.perf_section(t0))
check("passes > 16 ms: none" in pf_ok, f"perf: without passes > 16 ms -> none: {pf_ok}")

# --- 9. acceptance of tasks T-004..T-013 (found / missing / contradicted, <= 3 evidence lines per task)
at = ts(t0 + datetime.timedelta(minutes=25))
for fn in ("debug.log", "deeds.log", "ore.log", "outlaws.log", "recruitrace.log", "nemesis.log",
           "siege.log", "rumors.log", "chronicle.log", "relicrace.log", "probe.log"):
    p = os.path.join(tmp, fn)
    if os.path.exists(p):
        os.remove(p)

# 9a. runtime formats from the modules and positive/negative acceptance signs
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
    check(len(hdr) == 1, f"acceptance {tid}: one summary line")
    if hdr:
        i0 = hdr[0]
        evs = []
        for l in acc[i0 + 1:]:
            if re.match(r"^T-\d{3} ", l):
                break
            evs.append(l)
        check(len(evs) <= 3, f"acceptance {tid}: at most 3 evidence lines ({len(evs)})")
        if tid == "T-004":
            check("contradicted 1" in acc[i0], "T-004 mismatch: KMM_Nemesis npc persistent ok is quoted as contradictory")
        else:
            check("contradicted 0" in acc[i0], f"acceptance {tid} positive: contradicted 0 ({acc[i0][:90]})")
check("pool outlaws 3/12" in acc_txt and "gate Heng ok d=1820" in acc_txt and "cohab floor 4 pairs" in acc_txt, "acceptance: quotes the T-004/T-007 lines")
check("KO release: Dust Boss" in acc_txt, "acceptance: quotes KO T-008 (ore removed 26.11, T-016)")
check("tribes: Bone Eater-Blood Reaver 15->7 why=raid" in acc_txt and "siege Heng phase=camp" in acc_txt, "acceptance: quotes T-012/T-013")
check("npc persistent ok Krell" in acc_txt and "asks=5 native=5" in acc_txt, "acceptance: exact runtime formats of T-004/T-008")
check("T-005 (task file unavailable)" in acc_txt and "has no Acceptance section" in acc_txt, "acceptance: gaps in the files of T-005/T-010/T-011")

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

# 9b. a negative pass (contradicted): a storm cap, foreign persistent lines, KO native-idle/miss, Ore nodes=0, T-011 text leaks, violations in the save
open(os.path.join(tmp, "debug.log"), "w", encoding="utf-8").write("\n".join(
    [f"{ts(t0 + datetime.timedelta(minutes=26, seconds=i))} [KMM_Traces] native ext:x: persistent FAIL cap outlaws 12" for i in range(6)] + [
        f"{at} [KMM_Self] KO release: Guard why=timeout held=28s asks=0 native=0 via=native-idle hook_calls=40 hook_miss=12 near=0 (override calls=0 miss_me=0 miss_key=0)",
    ]
) + "\n")
open(os.path.join(tmp, "outlaws.log"), "w", encoding="utf-8").write(f"{at} persistent ok Skeda\n")
open(os.path.join(tmp, "ore.log"), "w", encoding="utf-8").write(f"{at} CHAIN task_other=100 idle=50 tasks=31:50 learned=- nodes=0 mines=0 linked=0 workers=0 at_node=0\n")
open(os.path.join(tmp, "rumors.log"), "w", encoding="utf-8").write(f"{at} told event=1 text=A band of 5007288-Soulbody.mod hit the The Hub (KMM Patrol).\n")
open(os.path.join(tmp, "relicrace.log"), "w", encoding="utf-8").write(f"{at} A squad found a relic\n")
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
    check("contradicted 0" not in line, f"acceptance {tid} negative: a contradiction caught ({line[:90]})")
S._scan_save_acceptance = orig_scan
S._session_saves = orig_saves

# 10. T-019: each run after the previous report with its own window, health and crash traces; what was overwritten is called lost
run_dir = tempfile.mkdtemp(prefix="kmm_srlaunch_")
S.LOGS = S.STATE = run_dir
S.OFFSETS = os.path.join(run_dir, "session_offsets.json")
S.GAME_DIR = os.path.join(run_dir, "game")
S.LUALOG = os.path.join(run_dir, "lua", "KenshiLua.log")
os.makedirs(S.GAME_DIR)
os.makedirs(os.path.dirname(S.LUALOG))
S.run_tool = lambda script: "HEALTH " + script
A = datetime.datetime(2026, 11, 26, 22, 39, 20)    # run 1: crashed at A+24 min
B = datetime.datetime(2026, 11, 26, 23, 3, 51)     # run 2: a restart 16 s after the crash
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
      f"runs: two windows, the start of the last is the process start from kenshi.log ({[(r['start'], r['last']) for r in runs]})")
put(S.OFFSETS, json.dumps({"debug.log": [[ts(A - datetime.timedelta(hours=1)), 0]]}))
sel, _ = S.select_launches(runs, S.last_report_time())
check(len(sel) == 2, "runs: after the previous report both are taken, a restart does not hide the played window")
check(S.select_launches(runs, runs[1]["start"])[0] == runs[1:] and S.select_launches(runs, B + datetime.timedelta(days=1))[0] == runs[1:]
      and S.select_launches(runs, None)[0] == runs[1:], "runs: the boundary cuts off old ones; without new ones and without a report - the last")
check(S.since_arg(["--since", "2026-11-26 22:00"]) == datetime.datetime(2026, 11, 26, 22, 0)
      and S.since_arg(["--since=2026-11-26"]) == datetime.datetime(2026, 11, 26) and S.since_arg(["--no-offsets"]) is None,
      "--since is parsed")
one, two = "\n".join(S.launch_section(runs[0], 2)), "\n".join(S.launch_section(runs[1], 2))
check("crash: CRASH" in one and "crashDump1.0.65_x64.zip" in one and "code 0xC0000374" in one and "(empty)" in one,
      "run 1: a crash with three traces")
lost = next((l for l in one.splitlines() if l.startswith("LOST (")), "")
check(all(n in lost for n in ("KenshiLua.log", "kenshi.log", "RE_Kenshi_log.txt")), "run 1: overwritten logs are called lost")
check("BROKEN 1" in one and "ok=47" in one and "HEALTH" not in one, "run 1: its own health from the window logs, without the last run's health")
check("crash: no crash records" in two and "LOST" not in two and "HEALTH health.py" in two and "BROKEN 0" in two,
      "run 2: no crash, a foreign failure and dump are not attributed")
put(os.path.join(run_dir, "crash.txt"), f"{sec_(B, 30)} crash (access violation)\n", B + datetime.timedelta(seconds=30))
one, two = "\n".join(S.launch_section(runs[0], 2)), "\n".join(S.launch_section(runs[1], 2))
check("logs/crash.txt: LOST" in one and "crash (access violation)" in two and "crash: CRASH" in two,
      "crash.txt overwritten by a later crash: for the earlier run the record is called lost")
os.remove(os.path.join(run_dir, "crash.txt"))
os.remove(os.path.join(run_dir, "crash.dmp"))
put(os.path.join(S.GAME_DIR, "crashDump1.0.65_x64.zip"), "zip", B + datetime.timedelta(seconds=30))
check("crash: unknown" in "\n".join(S.launch_section(runs[0], 2)), "only a late dump: whether the earlier run crashed is unknown")
put(os.path.join(S.GAME_DIR, "kenshi.log"), "23:30:00: Creating resource group General\n", B + datetime.timedelta(minutes=27))
S._CACHE.clear()
runs = S.launches()
check(len(runs) == 3 and runs[2]["bare"] and "before the scripts loaded" in "\n".join(S.launch_section(runs[2], 3)),
      "a process without KMM lines is a separate run")

# 11. T-019: the plugin's copies (logs/exit_keep, logs/crash_keep) and the crashDump zip are read; without them a log is called lost
put(os.path.join(S.GAME_DIR, "kenshi.log"), "23:03:40: Creating resource group General\n", B - datetime.timedelta(seconds=6))
zip_path = os.path.join(S.GAME_DIR, "crashDump1.0.65_x64.zip")
with zipfile.ZipFile(zip_path, "w") as z:
    z.writestr("kenshi.log", "22:39:13: Creating resource group General\n23:03:30: Unhandled exception 0xC0000005\n")
    z.writestr("kenshi_info.log", "info\n")
os.utime(zip_path, (crash.timestamp(), crash.timestamp()))
S._CACHE.clear()
runs = S.launches()
one = "\n".join(S.launch_section(runs[0], 2))
lost = next((l for l in one.splitlines() if l.startswith("LOST (")), "")
check("kenshi.log: from crashDump1.0.65_x64.zip" in one and "crash signs 1" in one and "Unhandled exception" in one,
      "run 1: kenshi.log read from the crashDump zip")
check("KenshiLua.log" in lost and "RE_Kenshi_log.txt" in lost and " kenshi.log" not in lost, f"run 1: only what is nowhere is lost ({lost})")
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
check(len(runs) == 2 and runs[0]["start"] == A, f"the KenshiLua.log copy gives the run start ({[r['start'] for r in runs]})")
one, two = "\n".join(S.launch_section(runs[0], 2)), "\n".join(S.launch_section(runs[1], 2))
check("KenshiLua.log: copy logs/exit_keep/2/KenshiLua.log" in one and "errors [ERROR] 1" in one and "boom in the played window" in one
      and "warnings [WARN] 1" in one, "run 1: Lua errors from the exit_keep copy")
check(f"logs/crash_keep/{crash:%Y%m%d_%H%M%S}" in one and "crash (access violation) kept" in one and "crash: CRASH" in one
      and "logs/crash.txt: LOST" not in one and "from the crash copy" not in two and "kept" not in two, "run 1: the crash from crash_keep, not attributed to a foreign window")
check(f"kenshi.log: copy logs/crash_keep/{crash:%Y%m%d_%H%M%S}/kenshi.log" in one, "run 1: the kenshi.log copy is taken before the zip")
lost = next((l for l in one.splitlines() if l.startswith("LOST (")), "")
check(lost.split(":", 1)[-1].split(" - ")[0].strip() == "RE_Kenshi_log.txt", f"run 1: only RE_Kenshi_log.txt is lost ({lost})")
check("boom in the played window" not in two, "the earlier run's copy is not shown for the later one")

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
check("elite [on]: runs 2, tries 35, successes 1; last obstacle: chance roll; obstacles: wealth below need 31, chance roll 4" in mods
      and "999" not in mods, f"modules: the latest line of each launch is added up, lines before the install are out ({mods})")
check("why Guard: wealth below need" in mods and "siege [not loaded]" in mods, "modules: why lines and modules without attempts are named")
S._CACHE.clear()
check("no module summaries in the window" in S.module_section([A], B + datetime.timedelta(days=2))[0], "modules: an empty window says so")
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
