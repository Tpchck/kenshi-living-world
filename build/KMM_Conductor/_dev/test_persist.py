"""PERSIST-2: the fallback world state state/last.kmmstate with a party fingerprint. Offline test of KMM_Conductor.lua on LuaJIT from KenshiLua (lua51.dll) with game API stubs.
python -I -X utf8 build/KMM_Conductor/_dev/test_conductor.py
The paths C:/KenshiModMap/logs/ inside the script are redirected to a temp folder - the real logs are not touched."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes
import os
import tempfile

DLL = _lh.DLL
SCRIPT = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init\KMM_Conductor.lua")
TMP = tempfile.mkdtemp(prefix="kmm_persist_").replace("\\", "/")

L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st, settop=True, rc_in_message=True)


STUBS = f"""
TMP = "{TMP}"
local real_open = io.open
io.open = function(p, m) p = tostring(p):gsub("^C:/KenshiModMap/logs/", TMP .. "/"):gsub("^C:/KenshiModMap/state/", TMP .. "/"); return real_open(p, m) end; local __rr = os.remove; os.remove = function(p) p = tostring(p):gsub("^C:/KenshiModMap/state/", TMP .. "/"); return __rr(p) end
KenshiLua = {{ log = function(s) LOGS[#LOGS+1] = s end }}
LOGS = {{}}
Events = {{ h = {{}} }}
function Events.on(n, f) Events.h[n] = f end
DAY = 0
CALLS = {{}}
local function mkchar(sid, name)
  local c = {{ sid = sid, dead = false }}
  function c:getGameData() return {{ stringID = self.sid }} end
  function c:isPlayerCharacter() return false end
  function c:isDead() return self.dead end
  function c:declareDead() self.dead = true; CALLS[#CALLS+1] = "declareDead " .. self.sid end
  function c:getHandle() return "hand:" .. self.sid end
  function c:setChainedMode(on, owner) CALLS[#CALLS+1] = "setChainedMode " .. tostring(on) .. " " .. self.sid end
  function c:uniqueStateUpdate() end
  return c
end
MKCHAR = mkchar
LOADED = {{}}
local world = {{ factionMgr = {{}} }}
function world:getTimeStamp_inGameHours() return {{ getTotalDays = function() return DAY end }} end
function world.factionMgr:getFactionByStringID(sid) return {{ getFactionSize = function() return 40 end }} end
function world:getCharacterUpdateList() local s = {{}}; for _, c in ipairs(LOADED) do s[c] = true end; return s end
function getGameWorld() return world end
"""
run(STUBS, "stubs")
for _f in sorted(__import__("glob").glob(SCRIPT.replace("KMM_Conductor.lua", "KMM_Conductor*.lua"))): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])  # compilation + registration
run("""
local tick = Events.h["GameWorld::charsUpdate"]
local save, load = Events.h["PlayerInterface::serialise"], Events.h["PlayerInterface::loadFromSerialise"]
local N, FAILS = 0, {}
local function check(c, w) N = N + 1; if not c then FAILS[#FAILS + 1] = w end end
local real_clock = os.clock; local fake = 0
os.clock = function() fake = fake + 10; return fake end
math.randomseed(7)
PARTY = {}
local function mkpc(n) return { getName = function() return n end, getPosition = function() return { x = 0, y = 0, z = 0 } end } end
function getPlayerInterface() return { getAllPlayerCharacters = function() local t = {}; for i, n in ipairs(PARTY) do t[i] = mkpc(n) end; return t end } end
PARTY = { "Beep", "Ruka", "Hamut" }
for i = 0, 80 do DAY = i * 0.25; tick() end
local S1 = KMM_Conductor.state()
local ev1 = #S1.events
check(ev1 > 0, "world produced events: " .. ev1)
save(nil, { sdata = {} })   -- save: a write to sdata + last.kmmstate
local f = io.open(TMP .. "/last.kmmstate", "r"); check(f ~= nil, "last.kmmstate written"); if f then f:close() end
-- 1) a load where sdata is empty (as in the game 13.11): a new world, then on the first tick with a party - the state from the last file
local broken = { sdata = setmetatable({}, { __index = function() return nil end }) }
load(nil, broken)
check(#KMM_Conductor.state().events == 0, "fresh world right after failed load")
PARTY = {}
DAY = 20.1; tick()
check(#KMM_Conductor.state().events <= 1, "waits while party not loaded")
PARTY = { "Hamut", "Beep", "Ruka", "NewGuy" }
DAY = 20.2; tick()
check(#KMM_Conductor.state().events >= ev1, "adopted last-file state for same party: " .. #KMM_Conductor.state().events .. "/" .. ev1)
-- 2) another party: we do not take it
load(nil, broken)
PARTY = { "Alice", "Bob" }
DAY = 20.3; tick()
check(#KMM_Conductor.state().events < ev1, "other playthrough not adopted")
-- 3) a state "from the future" (an earlier save of the same party was loaded): we do not take it
load(nil, broken)
PARTY = { "Beep", "Ruka", "Hamut" }
DAY = 3; tick()
check(#KMM_Conductor.state().events < ev1, "future state not adopted for an earlier save")
-- 4) a normal load from sdata does not touch the last file
local gd = { sdata = {} }; save(nil, gd)
load(nil, gd); DAY = 20.4; tick()
local okl = false; for _, s in ipairs(LOGS) do if s:find("world state loaded via index", 1, true) then okl = true end end
check(okl, "regular sdata load still works")
-- 5) SAVE-PARTS (2026-11-18): in the game an sdata string is read no longer than 4095 bytes - the state goes in parts by index
local KEY = "kmm_conductor_state"
local function trunc_gd()
  local store = {}
  return { store = store, sdata = setmetatable({}, { __index = function(_, k) local v = store[k]; if type(v) == "string" then return v:sub(1, 4095) end; return v end,
                                                       __newindex = function(_, k, v) store[k] = v end }) }
end
local function logged(p) for _, s in ipairs(LOGS) do if s:find(p, 1, true) then return s end end end
SAVENAME = "SlotA"
SaveManager = { getSingleton = function() return { name = SAVENAME, currentGame = "OtherGame" } end }
local g5 = trunc_gd(); save(nil, g5)
local n5, tok5 = #KMM_Conductor.state().events, KMM_Conductor.state().tok
check(type(tok5) == "string" and tok5 ~= "", "save tag set")
check(g5.store[KEY] == "", "whole key no longer written")
check(#(g5.store[KEY .. ".1"] or "") == 4000 and (g5.store[KEY .. ".idx"] or ""):find("tok=" .. tok5, 1, true), "parts of 4000 bytes and index with tag")
local fo = io.open(TMP .. "/OtherGame.kmmstate", "r"); check(fo == nil, "no file under the previously loaded game name"); if fo then fo:close() end
LOGS = {}
load(nil, g5)
check(logged("world state loaded via index (") and #KMM_Conductor.state().events == n5, "state read back from parts despite 4095-byte reads: " .. tostring(logged("world state")))
-- 6) the parts are unreadable, the file under the save's name is from another save (the mark is wrong): we do not take it, nor the last file
local g6 = trunc_gd(); g6.store[KEY .. ".idx"] = "p1;n=2;len=8000;tok=zzz"
LOGS = {}
load(nil, g6)
check(logged("belongs to another save") and logged("no v1 state"), "file with another tag rejected")
PARTY = { "Beep", "Ruka", "Hamut" }
DAY = 21; tick()
check(#KMM_Conductor.state().events < n5, "last.kmmstate with another tag not adopted")
-- 7) the parts are unreadable, the file has its own mark: we take it
local g7 = trunc_gd(); g7.store[KEY .. ".idx"] = "p1;n=2;len=8000;tok=" .. tok5
LOGS = {}
load(nil, g7)
check(logged("world state loaded via file:SlotA") and #KMM_Conductor.state().events == n5, "own file accepted by tag")
-- 8) a save before SAVE-PARTS (the whole key, read truncated to 4095 bytes): the file is taken only if it starts with these bytes
local function rd(p) local f = io.open(p, "r"); local s = f and f:read("*a"); if f then f:close() end; return s end
local function wr(p, s) local f = io.open(p, "w"); f:write(s); f:close() end
local full = rd(TMP .. "/SlotA.kmmstate")
check(full and #full > 4095, "state longer than a 4095-byte read: " .. tostring(full and #full))
local g8 = trunc_gd(); g8.store[KEY] = full
LOGS = {}
load(nil, g8)
check(logged("world state loaded via file:SlotA (prefix ok)"), "old save: own file accepted by prefix: " .. tostring(logged("world state")))
local other = full:gsub("^{", '{["zz"]=1,', 1)
wr(TMP .. "/SlotA.kmmstate", other); wr(TMP .. "/last.kmmstate", other)
LOGS = {}
load(nil, g8)
check(logged("does not match this save (prefix)") and logged("no v1 state"), "old save: file of another save rejected")
PARTY = { "Beep", "Ruka", "Hamut" }
DAY = 22; tick()
check(logged("last.kmmstate: does not match this save (prefix)"), "old save: last.kmmstate of another save rejected")
-- 9) T-001 G: a ~650 KB state (as in a campaign) there and back through parts reading 4095 bytes at a time; signs in debug.log
local S9 = KMM_Conductor.state()
S9._t001 = {}
for i = 1, 3200 do S9._t001[i] = string.format("%05d", i) .. string.rep("abcdefghij", 20) end
local g9 = trunc_gd()
SAVENAME = "SlotB"
save(nil, g9)
local n9, len9 = (g9.store[KEY .. ".idx"] or ""):match("n=(%d+);len=(%d+)")
check(tonumber(len9 or 0) >= 640000 and tonumber(n9 or 0) == math.ceil(tonumber(len9 or 0) / 4000), "650 KB state split into 4000-byte parts: " .. tostring(g9.store[KEY .. ".idx"]))
KMM_Conductor.state()._t001 = nil
LOGS = {}
SaveManager = { getSingleton = function() return { name = "SlotB", currentGame = "SlotB" } end }
load(nil, g9)
local S9b = KMM_Conductor.state()
check(type(S9b._t001) == "table" and #S9b._t001 == 3200 and S9b._t001[3200] == "03200" .. string.rep("abcdefghij", 20), "650 KB state read back whole")
local dbg = rd(TMP .. "/debug.log") or ""
check(dbg:find("state saved " .. tostring(n9) .. " parts tag=", 1, true) and dbg:find("name=SlotB currentGame=OtherGame", 1, true), "debug.log: state saved with name and currentGame")
check(dbg:find("loaded via index (" .. tostring(n9) .. " parts) tag=", 1, true), "debug.log: loaded via index")
check(dbg:find("name check: currentGame=SlotB file tag=", 1, true) and dbg:find("-> match", 1, true), "debug.log: name check match")
SaveManager = { getSingleton = function() return { name = "SlotB", currentGame = "SlotA" } end }
load(nil, g9)
dbg = rd(TMP .. "/debug.log") or ""
check(dbg:find("-> lag", 1, true), "debug.log: name check lag when the file under currentGame has another tag")
S9b._t001 = nil
os.clock = real_clock
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
""", "test")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_getfield(st, -10002, b"RESULT")
r = L.lua_tolstring(st, -1, None).decode()
print(r)
raise SystemExit(0 if r.startswith("OK") else 1)
