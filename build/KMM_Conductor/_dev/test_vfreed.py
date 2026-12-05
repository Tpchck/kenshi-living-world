"""Offline test Traces vfreed (slaves_freed -> a column of the freed + an escort). Based on test_traces_visible.
python -I -X utf8 build/KMM_Conductor/_dev/test_traces_visible.py -> "OK n checks", exit code 1 on failure. Stubs are from tools/test/test_runtime.py."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes
import os
import re
import sys
import tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_vis_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


stubs = _lh.stubs(TMP)
run(stubs, "stubs")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
function ticks(n) for i = 1, n do CLOCK = CLOCK + 1; DAYV = DAYV + 0.001; FIRE("GameWorld::charsUpdate", {}) end end
function vs() local t = 0; for k, v in pairs(KMM_Traces.stats().by_kind) do if k:sub(1, 1) == "v" then t = t + v end end; return t end
local C = KMM_Conductor
C.reset()
C.cfg().params.traces.first_hour_traces = 0; C.cfg().params.traces.arrive_enabled = false
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json")
check(next(tr.live_caravans or {}) ~= nil, "traces.json: live_caravans present")
-- a town with a faction that has a live caravan and refugees
local T, TX, TZ, OWN
for sid, I in pairs(C.cfg().town_info) do
  for fid, f in pairs(C.state().F) do
    if f.alive and f.towns[sid] and tr.live_caravans[fid] and tr.factions[fid] and tr.factions[fid].refugees and I.x then T, TX, TZ, OWN = sid, I.x, I.z, fid end
  end
  if T then break end
end
check(T ~= nil, "a town for the test was found")
PCS = { MKCH("Nameless", C.cfg().player_faction or "player", TX + 2500, TZ, { player = true, platoon = "player_squad" }) }
CHARS = { PCS[1] }
ticks(5)   -- initialisation, subscription
local s0 = vs()
-- slaves_freed nearby -> a column of the freed (the liberator's refugees) + an escort T0, both to the liberator's town
local n0 = #SPAWNS
C.emit({ type = "slaves_freed", a = OWN, b = OWN, town_sid = T, text = "test" })
ticks(5)
check(vs() == s0 + 1 and (KMM_Traces.stats().by_kind.vfreed or 0) == 1, "slaves_freed: one visible vfreed spawn (" .. tostring(vs() - s0) .. ")")
local rsid = tr.factions[OWN] and tr.factions[OWN].refugees
local got_ref, got_esc = false, false
for k = n0 + 1, #SPAWNS do local sp = SPAWNS[k]; if sp.sid == rsid then got_ref = true elseif sp.sid then got_esc = true end end
check(got_ref, "the column is the liberator's refugees template")
check(got_esc, "there is an escort (" .. tostring(#SPAWNS - n0) .. " spawns)")
C.emit({ type = "slaves_freed", a = OWN, b = OWN, town_sid = T, text = "test2" })
ticks(5)
check((KMM_Traces.stats().by_kind.vfreed or 0) == 1, "the 60 s limit holds the second")
print(N .. " checks, fails: " .. #FAILS)
for _, f in ipairs(FAILS) do print("FAIL " .. f) end
if #FAILS > 0 then error("FAILS " .. #FAILS) end
''', "tests")
print("OK")
