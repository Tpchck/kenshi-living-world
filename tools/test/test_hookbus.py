"""Offline test of the KMM_Gov hook bus (G2): registration list, worker flags, count-only handlers, drain to the Conductor emit,
day line in debug.log, reset clears the snapshot cache. Stubs only; logs go to a temp folder.
python -I -X utf8 tools/test/test_hookbus.py -> OK"""
import ctypes
import os
import sys
import tempfile

sys.path.append(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
from paths import ROOT  # noqa: E402

DLL = r"C:\Program Files (x86)\Steam\steamapps\workshop\content\233860\3817000612\lua51.dll"
TMP = tempfile.mkdtemp(prefix="kmm_hb_").replace("\\", "/")
L = ctypes.CDLL(DLL)
L.luaL_newstate.restype = ctypes.c_void_p
for fn, at in [("luaL_openlibs", [ctypes.c_void_p]), ("luaL_loadstring", [ctypes.c_void_p, ctypes.c_char_p]),
               ("lua_pcall", [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int])]:
    getattr(L, fn).argtypes = at
L.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
L.lua_tolstring.restype = ctypes.c_char_p
st = L.luaL_newstate()
L.luaL_openlibs(st)
GOV = (ROOT + r"\build\KMM_Conductor\scripts\init\KMM_Gov.lua").replace("\\", "/")
CODE = r'''
local real_open = io.open
io.open = function(p, m) p = tostring(p):gsub("\\", "/"):gsub("^[A-Za-z]:/.-/logs/", "TMPDIR/"); return real_open(p, m) end
H = {}
Events = { on = function(n, f, o) H[n] = { f = f, wt = o and o.workerThread } end }
GOT = {}
KMM_Conductor = { emit = function(ev) GOT[#GOT + 1] = ev.type .. ":" .. ev.n .. (ev.hook and "" or "!nohook") end }
dofile("GOVPATH")
local G = KMM_Gov; G.cfg.hookbus.drain_s = 0
local R = {}
R.reg = G.hookbus_stats().registered
R.wt_ko = H["MedicalSystem::knockout"].wt == true
R.wt_day = H["GameWorld::dailyUpdates"].wt == nil
R.no_theft = H["Item::_NV_notifyTheftFrom"] == nil
H["MedicalSystem::knockout"].f(); H["MedicalSystem::knockout"].f(); H["Character::setPrisonMode"].f()
R.pend0 = G.hookbus_stats().pend.ko
R.emit_before = #GOT
local ran = 0
G.snapshot_reset = function() ran = ran + 1 end
G.run("x", function() end)   -- the drain runs from G.run
R.after = table.concat(GOT, ",")
H["GameWorld::resetGame"].f()
G.run("x", function() end)
R.reset_ran = ran
H["MedicalSystem::knockout"].f(); H["GameWorld::dailyUpdates"].f()
G.run("x", function() end)
R.total_ko = G.hookbus_stats().n.ko
R.days = G.hookbus_stats().days
local keys = {}
for k, v in pairs(R) do keys[#keys + 1] = k .. "=" .. tostring(v) end
table.sort(keys)
local f = io.open("TMPDIR/res.txt", "w"); f:write(table.concat(keys, "\n")); f:close()
'''.replace("TMPDIR", TMP).replace("GOVPATH", GOV)
if L.luaL_loadstring(st, CODE.encode()) or L.lua_pcall(st, 0, 0, 0):
    raise RuntimeError(L.lua_tolstring(st, -1, None).decode("utf-8", "replace"))
res = dict(l.split("=", 1) for l in open(TMP + "/res.txt", encoding="utf-8").read().split("\n"))
print(res)
fails = []


def check(c, m):
    if not c:
        fails.append(m)
        print("FAIL", m)


check(int(res["reg"]) >= 27, "registered the A1-A7 list (hot hooks off by default)")
check(res["wt_ko"] == "true" and res["wt_day"] == "true", "worker flag only where the reference supports it")
check(res["no_theft"] == "true", "theft left to Deeds")
check(res["pend0"] == "2" and res["emit_before"] == "0", "handlers only count")
check("hook_ko:2" in res["after"] and "hook_prison:1" in res["after"] and "!nohook" not in res["after"], "drain publishes one event per key")
check(res["reset_ran"] == "1", "resetGame clears the snapshot cache")
check(res["total_ko"] == "3" and res["days"] == "1", "totals and one day line")
log = open(TMP + "/debug.log", encoding="utf-8").read() if os.path.exists(TMP + "/debug.log") else ""
check("hookbus: registered" in log and "hookbus day: reset=1 prison=1 ko=3" in log, "log lines: " + log[-200:])
if fails:
    sys.exit(1)
print("OK")
