"""Offline test of KMM_Conductor.lua on LuaJIT from KenshiLua (lua51.dll) with game API stubs.
python -I -X utf8 build/KMM_Conductor/_dev/test_conductor.py
The paths C:/KenshiModMap/logs/ inside the script are redirected to a temporary folder; the real logs are not touched."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes
import os
import tempfile

DLL = _lh.DLL
SCRIPT = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init\KMM_Conductor.lua")
TMP = tempfile.mkdtemp(prefix="kmm_cond_").replace("\\", "/")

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
  c.isOnScreen = false
  c.pos = {{ x = 0, y = 0, z = 0 }}
  function c:getPosition() return self.pos end
  function c:lineOfSightCheck(pc) return self.los or 0 end
  return c
end
MKCHAR = mkchar
LOADED = {{}}
local world = {{ factionMgr = {{}} }}
function world:getTimeStamp_inGameHours() return {{ getTotalDays = function() return DAY end }} end
function world.factionMgr:getFactionByStringID(sid) return {{ getFactionSize = function() return 40 end }} end
function world:getCharacterUpdateList() local s = {{}}; for _, c in ipairs(LOADED) do s[c] = true end; return s end
function getGameWorld() return world end
PLAYER = {{ getPosition = function() return {{ x = 100000, y = 0, z = 0 }} end }}
function getPlayerInterface() return {{ getAllPlayerCharacters = function() return {{ PLAYER }} end }} end
"""
run(STUBS, "stubs")
for _f in sorted(__import__("glob").glob(SCRIPT.replace("KMM_Conductor.lua", "KMM_Conductor*.lua"))): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run("""
local tick = Events.h["GameWorld::charsUpdate"]
local fake = 0
os.clock = function() return fake end
math.randomseed(778)
for i = 0, 360 * 4 do DAY = i * 0.25; fake = fake + 3; tick() end   -- 360 game days
local S = KMM_Conductor.state()
R_EVENTS = #S.events
local pend = {}
for sid in pairs(S.pending) do pend[#pend+1] = sid end
R_PENDING = #pend
assert(#pend >= 2, "need >=2 pending for scenario test, got " .. #pend)
-- 1) the leader is on screen at load: do not apply
local a = MKCHAR(pend[1]); a.isOnScreen = true
LOADED = { a }; fake = fake + 3; tick(); fake = fake + 3; tick()
R_VISIBLE_KEPT = S.pending[pend[1]] ~= nil and 1 or 0
-- he is still loaded, left the screen, but the window (15 s) has passed: do not apply
a.isOnScreen = false; fake = fake + 30; tick()
R_LATE_KEPT = S.pending[pend[1]] ~= nil and 1 or 0
-- unloaded and loaded again, hidden: apply
LOADED = {}; fake = fake + 3; tick()
LOADED = { a }; fake = fake + 3; tick()
R_RELOAD_APPLIED = S.pending[pend[1]] == nil and 1 or 0
-- 2) a second leader near the player (distance < min_distance): do not apply; far and out of sight: apply
local b = MKCHAR(pend[2]); b.pos = { x = 99500, y = 0, z = 0 }
LOADED = { b }; fake = fake + 3; tick()
R_NEAR_KEPT = S.pending[pend[2]] ~= nil and 1 or 0
LOADED = {}; fake = fake + 3; tick()
b.pos = { x = 0, y = 0, z = 0 }; LOADED = { b }; fake = fake + 3; tick()
R_FAR_APPLIED = S.pending[pend[2]] == nil and 1 or 0
""", "scenario")
run('io.stdout:write(string.format("events_360d=%d pending=%d visible_kept=%d late_kept=%d reload_applied=%d near_kept=%d far_applied=%d" .. string.char(10), '
    'R_EVENTS, R_PENDING, R_VISIBLE_KEPT, R_LATE_KEPT, R_RELOAD_APPLIED, R_NEAR_KEPT, R_FAR_APPLIED)); io.stdout:flush()', "print")
run('for _, s in ipairs(LOGS) do if s:find("config") or s:find("loaded") or s:find("failed") then io.stdout:write(s, string.char(10)) end end; io.stdout:flush()', "logs")
