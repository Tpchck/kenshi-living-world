"""Офлайн-тест KMM_Rumors.lua (LuaJIT из KenshiLua): список рассказанного живёт в сейве, сброс при новой игре, источник — журнал дирижёра."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import ctypes, tempfile
DLL = r"C:\Program Files (x86)\Steam\steamapps\workshop\content\233860\3817000612\lua51.dll"
SCRIPT = _kp_os.path.join(KMM_ROOT, "build", "KMM_Rumors", "scripts", "init", "KMM_Rumors.lua")
TMP = tempfile.mkdtemp(prefix="kmm_rum_").replace("\\", "/")
L = ctypes.CDLL(DLL)
L.luaL_newstate.restype = ctypes.c_void_p
for fn, at in [("luaL_openlibs", [ctypes.c_void_p]), ("luaL_loadstring", [ctypes.c_void_p, ctypes.c_char_p]),
               ("lua_pcall", [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]), ("lua_settop", [ctypes.c_void_p, ctypes.c_int])]:
    getattr(L, fn).argtypes = at
L.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]; L.lua_tolstring.restype = ctypes.c_char_p
st = L.luaL_newstate(); L.luaL_openlibs(st)
def run(code, name):
    rc = L.luaL_loadstring(st, code.encode("utf-8")) or L.lua_pcall(st, 0, 0, 0)
    if rc:
        raise RuntimeError(name + ": " + L.lua_tolstring(st, -1, None).decode("utf-8", "replace"))
run(f'''
local real_open = io.open
io.open = function(p, m) p = tostring(p):gsub("^C:/KenshiModMap/logs/", "{TMP}/"):gsub("^C:/KenshiModMap/state/", "{TMP}/"); return real_open(p, m) end; local __rr = os.remove; os.remove = function(p) p = tostring(p):gsub("^C:/KenshiModMap/state/", "{TMP}/"); return __rr(p) end
Events = {{ h = {{}} }}
function Events.on(n, f) Events.h[n] = f; return n end
function Events.off() end
HOURS = 100
function getGameWorld() return {{ getTimeStamp_inGameHours = function() return {{ getTotalHours = function() return HOURS end }} end }} end
function getPlayerInterface() return {{ getAllPlayerCharacters = function() return {{}} end }} end
JOURNAL = {{ events = {{ {{ id = 1, day = 2, type = "leader_killed", town_name = "Bark", attacker = "X", defender = "Y", leader_name = "L", status = "pending" }} }} }}
KMM_Conductor = {{ state = function() return JOURNAL end }}
''', "stubs")
run(open(SCRIPT, encoding="utf-8").read(), "KMM_Rumors.lua")
run(r'''
local R = KMM_Rumors
local tick = Events.h["GameWorld::charsUpdate"]
local fake = 0; os.clock = function() fake = fake + 100; return fake end
Events.h["PlayerInterface::serialise"](nil, { sdata = {} })   -- T-003: a save before any read of the journal: no zero metric
do local f = io.open("C:/KenshiModMap/logs/rumors.log", "r"); local s = f and f:read("*a") or ""; if f then f:close() end
   assert(s:find("VISIBILITY skipped", 1, true) and not s:find("VISIBILITY day=", 1, true), "save before a read wrote a zero VISIBILITY line") end
tick()
assert(R.order[1] == "1" and R.events["1"].town == "Bark", "conductor journal not used")
R.told["1|Bark"] = true
local gd = { sdata = {} }
Events.h["PlayerInterface::serialise"](nil, gd)
-- review 2 R2: the told list lives in the conductor state (ext.rumors, saved by the conductor), the old sdata key is emptied
assert(JOURNAL.ext and JOURNAL.ext.rumors and JOURNAL.ext.rumors.told == R.told and JOURNAL.ext.rumors.told["1|Bark"], "told not in the conductor state")
assert(gd.sdata["kmm_rumors_told"] == "", "old key not emptied: " .. tostring(gd.sdata["kmm_rumors_told"]))
R.told = {}
Events.h["PlayerInterface::loadFromSerialise"](nil, gd)
R.fn.bind()
assert(R.told["1|Bark"], "told not restored")
JOURNAL.ext.rumors = nil   -- another save: its conductor state has no lists (this stub keeps one state table)
Events.h["PlayerInterface::loadFromSerialise"](nil, { sdata = {} })
R.fn.bind()
assert(next(R.told) == nil, "told not reset for save without key")
R.told["1|Bark"] = true; HOURS = 500; tick(); HOURS = 10; tick()
assert(next(R.told) == nil, "told not reset when time went back")
io.stdout:write("rumors world test OK" .. string.char(10)); io.stdout:flush()
''', "test")
