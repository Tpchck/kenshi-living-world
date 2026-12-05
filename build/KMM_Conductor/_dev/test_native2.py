"""Offline test native2: BNT.law_of (Faction.myLawEnforcementFaction -> the client's police), KMM_Outlaws.law, the crash guard probe_bounty_add (a lock at start -> .off for good). python -I -X utf8 build/KMM_Conductor/_dev/test_native2.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_native2_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261113)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(open(B + r"\KMM_Outlaws.lua", encoding="utf-8").read(), "KMM_Outlaws.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
C.cfg().params.outlaws = { sdir = "TMPDIR/" }
local T = KMM_Traces
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json").factions
local A, LAW
local keys = {}; for fid in pairs(tr) do keys[#keys + 1] = fid end; table.sort(keys)   -- a stable order; the police is a live faction
for _, fid in ipairs(keys) do if not A then A = fid elseif not LAW and fid ~= A and not (C.alive and C.alive(fid) == false) then LAW = fid end end
local function F(sid, law) local f = { id = sid, data = { stringID = sid } }; function f:getData() return self.data end; f.myLawEnforcementFaction = law; return f end
local old = getGameWorld
getGameWorld = function()
  local w = old()
  w.factionMgr = { getFactionByStringID = function(self, sid)
    if sid == A then return F(A, F(LAW)) end
    if sid == "nolaw" then return F("nolaw", nil) end
    if sid == "foreign" then return F("foreign", F("not_in_traces")) end
    return F(sid) end }
  return w
end
FIRE("GameWorld::charsUpdate", {})
local B = T.bounty()
check(B and B.law_of, "Traces exposes bounty().law_of")
check(B.law_of(A) == LAW, "law_of -> law enforcement faction: " .. tostring(B.law_of(A)))
check(B.law_of("nolaw") == "nolaw", "no law faction -> self")
check(B.law_of("foreign") == "foreign", "law faction unknown to traces.json -> self")
local M = KMM_Outlaws._M
check(M.law(A) == LAW, "Outlaws.law uses Traces law_of")
-- crash guard: the previous session crashed (the lock stayed) -> the call is disabled for good, the function is not called
local f = io.open("TMPDIR/probe_bounty_add.lock", "w"); f:write("1"); f:close()
local called = false
check(M.probe_call("bounty_add", function() called = true end) == false and not called, "stale lock -> method disabled, not called")
local off = io.open("TMPDIR/probe_bounty_add.off", "r")
check(off ~= nil, ".off written"); if off then off:close() end
M.PROBE = {}
check(M.probe_call("bounty_add", function() called = true end) == false and not called, ".off persists after restart")
-- a clean call: the lock is removed after success
local n = 0
check(M.probe_call("other_x", function() n = n + 1 end) == true and n == 1, "clean probe call runs")
local lk = io.open("TMPDIR/probe_other_x.lock", "r")
check(lk == nil, "lock removed after success"); if lk then lk:close() end
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
'''.replace("TMPDIR", TMP), "test")
run("")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_getfield(st, -10002, b"RESULT")
r = L.lua_tolstring(st, -1, None).decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
