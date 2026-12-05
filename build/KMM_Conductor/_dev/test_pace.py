"""Offline test PACE (one pace of the visible, KMM_Traces): story over background priority, «long unseen» first, a pause between hostile encounters, the EXT limit with a concession for the rare/drought. python -I -X utf8 build/KMM_Conductor/_dev/test_pace.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_pace_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261113)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
local TP = C.cfg().params.traces
TP.first_hour_traces = 0; TP.max_per_day = 1000; TP.max_queue = 30; TP.arrive_enabled = false; TP.bounty = { enabled = false }
TP.ext_per_day = 4; TP.ext_per_tag = 1; TP.hostile_gap_seconds = 240; TP.min_gap_seconds = 75; TP.stale_days = 3; TP.drought_seconds = 900
local pf = C.cfg().player_faction
local T = KMM_Traces
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json").factions
local FID; for fid, e in pairs(tr) do if e.tiers and e.tiers.T0 then FID = fid; break end end
PCS = {}; CHARS = {}
local pc = MKCH("PC1", pf or "player", 0, 0, { player = true, platoon = "player_squad" })
PCS[1] = pc; CHARS[1] = pc
local function pump(n, dt) for i = 1, n do CLOCK = CLOCK + (dt or 5); FIRE("GameWorld::charsUpdate", {}) end end
DAYV = 10; C.state().last_day = 10
pump(3)
local ORDER = {}
local function job(tag, extra)
  local j = { tag = tag, fid = FID, sid = tr[FID].tiers.T0, n = 1, size = 2, from_x = 2000, from_z = 2000, on_spawn = function() ORDER[#ORDER + 1] = tag end }
  if extra then for k, v in pairs(extra) do j[k] = v end end
  j.kind = "ext"; j.why = tag; j.ev = 0
  return j
end
-- 1) story before background, even if the background came first
T._enqueue(job("herd")); T._enqueue(job("outlaw"))
pump(40, 5)
check(ORDER[1] == "outlaw", "story before ambient: " .. tostring(ORDER[1]))
check(ORDER[2] == "herd", "ambient after: " .. tostring(ORDER[2]))
-- 2) long unseen first (both background: herd was just there, refugees_x was not)
ORDER = {}
CLOCK = CLOCK + 600
T._enqueue(job("herd")); T._enqueue(job("caravan_x"))
pump(40, 5)
check(ORDER[1] == "caravan_x", "stale tag first: " .. tostring(ORDER[1]))
-- 3) pause between hostile ones: after an outlaw an ambush waits, a peaceful one passes
ORDER = {}
CLOCK = CLOCK + 600
T._enqueue(job("outlaw"))
pump(20, 5)
check(ORDER[1] == "outlaw", "hostile #1 spawned")
T._enqueue(job("predator_ambush")); T._enqueue(job("herd"))
pump(24, 5)   -- 120 c: the min_gap pause is enough for a peaceful one but not for a hostile one (240 s)
check(ORDER[2] == "herd" and ORDER[3] == nil, "ambient passes during hostile gap, ambush waits: " .. table.concat(ORDER, ","))
pump(30, 5)
check(ORDER[3] == "predator_ambush", "ambush after gap: " .. table.concat(ORDER, ","))
check((T.pace().waited_host or 0) > 0, "waited counter")
-- 4) EXT-limit: 4 per day; beyond that only a «long unseen» tag, up to +2
DAYV = 20; C.state().last_day = 20
CLOCK = CLOCK + 2000; pump(2)
local function req(tag) return T.request(job(tag)) end
local acc = 0
for _, t in ipairs({ "a1", "a2", "a3", "a4" }) do if req(t) then acc = acc + 1 end end
check(acc == 4, "4 ext accepted: " .. acc)
pump(200, 5)
check(req("a1") == false, "same tag twice a day rejected")
T._enqueue(job("fresh")); pump(40, 5)   -- «fresh» seen today (not through EXT)
check(req("fresh") == false, "5th, seen today -> rejected")
check(req("never_seen_1") == true, "5th, never seen -> allowed (rare bonus)")
check(req("never_seen_2") == true, "6th, never seen -> allowed")
check(req("never_seen_3") == false, "7th -> hard cap (ext_bonus 2)")
-- 5) class counters
local n = T.pace().n
check((n.story or 0) >= 2 and (n.ambient or 0) >= 2 and (n.hostile or 0) >= 1, "class counters: s=" .. tostring(n.story) .. " a=" .. tostring(n.ambient) .. " h=" .. tostring(n.hostile))
check(next(T.disabled()) == nil, "nothing disabled")
-- PACE2: new tags (rival, hunt, debtor)
local c1, h1 = T.pace_class({ tag = "nemesis" }); check(c1 == "story" and h1, "nemesis: story, hostile")
local c2, h2 = T.pace_class({ kind = "bounty_hunt", why = "bounty" }); check(c2 == "story" and h2, "bounty hunt: story, hostile")
local c3 = T.pace_class({ tag = "debt" }); check(c3 == "critical", "debt: critical (helps in the fight now)")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
'''.replace("TMPDIR", TMP), "test")
run("")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_getfield(st, -10002, b"RESULT")
r = L.lua_tolstring(st, -1, None).decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
