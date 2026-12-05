"""Offline test of KMM_Gov on lua51.dll from KenshiLua. python -I -X utf8 build/KMM_Conductor/_dev/test_gov.py"""
import ctypes, sys, tempfile
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
import paths as _kp  # noqa: E402
DLL = _kp.LUA_DLL
GOV = __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))).replace("\\", "/") + "/build/KMM_Conductor/scripts/init/KMM_Gov.lua"
L = ctypes.CDLL(DLL)
L.luaL_newstate.restype = ctypes.c_void_p
for n, a in (("luaL_openlibs", [ctypes.c_void_p]), ("luaL_loadstring", [ctypes.c_void_p, ctypes.c_char_p]),
             ("lua_pcall", [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]),
             ("lua_tolstring", [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]), ("lua_close", [ctypes.c_void_p])):
    getattr(L, n).argtypes = a
L.lua_tolstring.restype = ctypes.c_char_p
tmp = tempfile.mkdtemp().replace("\\", "/")
st = L.luaL_newstate(); L.luaL_openlibs(st)
CODE = r"""
local real_open = io.open
io.open = function(p, m) p = tostring(p):gsub("^C:/KenshiModMap/logs/", "%(tmp)s/"); return real_open(p, m) end
CLOCK = 0; os.clock = function() return CLOCK end
local R = {}
local function check(c, m) if not c then R[#R+1] = "FAIL " .. m end end
-- module without Gov
local calls = 0
local function mod() calls = calls + 1; return "x" end
check(_G.KMM_Gov == nil, "gov absent")
check(mod() == "x" and calls == 1, "no gov works")
dofile("%(gov)s")
check(type(KMM_Gov.run) == "function" and type(KMM_Gov.stats) == "function", "api")
-- switched off by config: works before the conductor, the tick is not called with runtime_off, the others go on
local offn = 0
KMM_Gov.run("gone", function() offn = offn + 1 end)
check(offn == 1 and KMM_Gov.off("gone") == false, "no conductor yet: module runs")
KMM_Conductor = { cfg = function() return { params = { runtime_off = { gone = true } } } end }
for i = 1, 5 do KMM_Gov.run("gone", function() offn = offn + 1 end) end
check(offn == 1 and KMM_Gov.off("gone") == true and KMM_Gov.off("fast") == false, "runtime_off: tick not called, n=" .. offn)
KMM_Conductor = nil
-- a fast one is not touched
local fast = 0
for i = 1, 100 do KMM_Gov.run("fast", function() fast = fast + 1; CLOCK = CLOCK + 0.0001 end) end
check(fast == 100 and KMM_Gov.stats().fast.n == 1, "fast untouched")
-- a slow one is throttled (3 ms per call > 0.6 ms)
local slow = 0
local function sl() slow = slow + 1; CLOCK = CLOCK + 0.003 end
for i = 1, 200 do KMM_Gov.run("slow", sl) end
local s = KMM_Gov.stats().slow
check(s.n == 8, "slow throttled to 8, n=" .. tostring(s.n))
check(slow < 100 and s.skipped > 0, "slow skipped, ran=" .. slow)
-- recovery: now fast
local function sf() CLOCK = CLOCK + 0.00005 end
for i = 1, 3000 do KMM_Gov.run("slow", sf) end
check(KMM_Gov.stats().slow.n == 1, "slow recovered n=" .. tostring(KMM_Gov.stats().slow.n))
-- peaks: 3 in a row >8 ms at a low average
for i = 1, 20 do KMM_Gov.run("pk", function() CLOCK = CLOCK + 0.00001 end) end
for i = 1, 3 do KMM_Gov.run("pk", function() CLOCK = CLOCK + 0.01 end) end
check(KMM_Gov.stats().pk.n == 2, "peak throttle n=" .. tostring(KMM_Gov.stats().pk.n))
-- LOAD GATE: while the engine loads/imports the save and settle_s after it - ticks are skipped; a stuck flag is ignored
local LOADING = true
getGameWorld = function() return { isLoadingFromASaveGame = function() return LOADING end } end
local lg = 0
CLOCK = CLOCK + 1; KMM_Gov.run("lg", function() lg = lg + 1 end)
check(lg == 0 and KMM_Gov.busy(), "loading: tick skipped")
LOADING = false; CLOCK = CLOCK + 3; KMM_Gov.run("lg", function() lg = lg + 1 end)
check(lg == 0, "settle after loading: tick skipped")
CLOCK = CLOCK + 10; KMM_Gov.run("lg", function() lg = lg + 1 end)
check(lg == 1 and not KMM_Gov.busy(), "after settle: tick runs")
KMM_Gov.quiet("save loaded"); CLOCK = CLOCK + 0.5; KMM_Gov.run("lg", function() lg = lg + 1 end)
check(lg == 1, "save load event: tick skipped")
CLOCK = CLOCK + 10; LOADING = true
for i = 1, 200 do CLOCK = CLOCK + 1; KMM_Gov.run("lg", function() lg = lg + 1 end) end
check(lg > 1 and not KMM_Gov.busy(), "stuck flag ignored after stuck_s, ran=" .. lg)
getGameWorld = nil
-- return values and errors of fn are passed through
local a, b = KMM_Gov.run("ret", function(x, y) return x + y, "k" end, 2, 3)
check(a == 5 and b == "k", "returns")
check(not pcall(KMM_Gov.run, "err", function() error("boom") end), "error propagates")
-- a broken Gov does not break the modules
KMM_Gov._s = nil; KMM_Gov.cfg = nil
local n0 = calls
check(KMM_Gov.run("m", mod) == "x" and calls == n0 + 1, "broken gov: fn still called")
-- (02.12 review: G.run reads os.clock plainly for the trace drain; a throwing os.clock is not a case any more)
-- log
local f = real_open("%(tmp)s/debug.log", "r"); local log = f and f:read("*a") or ""; if f then f:close() end
check(log:find("%[KMM_Gov%] slow: throttle") ~= nil, "log line")
check(log:find("load gate: closed") ~= nil and log:find("load gate: open") ~= nil and log:find("flag ignored") ~= nil, "load gate log lines")
R_OUT = #R == 0 and "OK" or table.concat(R, "; ")
"""
code = CODE.replace("%(tmp)s", tmp).replace("%(gov)s", GOV)
bad = L.luaL_loadstring(st, code.encode()) or L.lua_pcall(st, 0, 0, 0)
if bad:
    print("LUA ERROR:", L.lua_tolstring(st, -1, None).decode("utf-8", "replace")); sys.exit(1)
L.luaL_loadstring(st, b"return R_OUT"); L.lua_pcall(st, 0, 1, 0)
out = L.lua_tolstring(st, -1, None).decode()
print("test_gov:", out); sys.exit(0 if out == "OK" else 1)
