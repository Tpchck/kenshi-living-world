"""Offline test of KMM_Elite on LuaJIT from KenshiLua (lua51.dll) with stubs of the game API and the conductor. Without the game, < 5 s.
python -I -X utf8 build/KMM_Elite/_dev/test_elite.py   (first: python -I -X utf8 tools/streams/elite.py --check --write)"""
import ctypes
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))).replace("\\", "/")   # this repository (or a worktree of it), no literal

import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
import paths as _kp  # noqa: E402
DLL = _kp.LUA_DLL
SCRIPT = ROOT + "/build/KMM_Elite/scripts/init/kmm_elite.lua"
SCRIPTS_DIR = ROOT + "/build/KMM_Elite/scripts"

L = ctypes.CDLL(DLL)
L.luaL_newstate.restype = ctypes.c_void_p
L.luaL_openlibs.argtypes = [ctypes.c_void_p]
L.luaL_loadstring.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
L.luaL_loadfile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
L.lua_pcall.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
L.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
L.lua_tolstring.restype = ctypes.c_char_p
L.lua_settop.argtypes = [ctypes.c_void_p, ctypes.c_int]
L.lua_close.argtypes = [ctypes.c_void_p]

STUBS = r"""
TMP = "%(tmp)s"
EVENTS, API = {}, { pi = 0, scan = 0, spawn = 0 }
BREAK_SPAWN = false
local real_open = io.open
io.open = function(p, m) p = tostring(p):gsub("^C:/KenshiModMap/logs/", TMP .. "/"):gsub("^C:/KenshiModMap/state/", TMP .. "/"); return real_open(p, m) end; local __rr = os.remove; os.remove = function(p) p = tostring(p):gsub("^C:/KenshiModMap/state/", TMP .. "/"); return __rr(p) end
function read_tmp(name) local f = real_open(TMP .. "/" .. name, "r"); if not f then return "" end; local s = f:read("*a"); f:close(); return s end
CLOCK, DAY = 100, 800
os.clock = function() return CLOCK end
math.random = function() return 0 end
package.path = "%(scripts)s/?.lua;" .. package.path
KenshiLua = { log = function(s) end }
Events = { h = {} }
function Events.on(name, f) Events.h[name] = f; return 1 end
DATA = dofile("%(scripts)s/kmm_elite_data.lua")
FID, U = next(DATA.units)
FID2, U2 = nil, nil
for f, u in pairs(DATA.units) do if f ~= FID then FID2, U2 = f, u end end
SPAWNS, CHARS = {}, {}
local gd = {}
local gw = { theFactory = {}, gamedata = {}, factionMgr = {} }
function gw.gamedata:getData(sid, ty) gd[sid] = gd[sid] or { stringID = sid }; return gd[sid] end
ENEMY = {}   -- T-003: fid -> false = the player is not its enemy (FactionRelations:isEnemy of the stub)
ACTIVE = {}   -- T-015 L2 review: fid -> loaded platoons of the faction (native path: the squad is spawned by the data, the module only looks)
function gw.factionMgr:getFactionByStringID(f)
  return { id = f, getActivePlatoons = function() return ACTIVE[f] or {} end, warMgr = { getNearestTown = function() return { town = true } end },
           relations = { isEnemy = function(_, other) return other.id == "pf" and ENEMY[f] ~= false end } }
end
function gw.theFactory:createRandomSquad(fobj, pos, a, n, b, tmpl, c, d, e, f, tgt, town, g, h, i)
  API.spawn = API.spawn + 1
  if BREAK_SPAWN then error("createRandomSquad: binding changed") end
  SPAWNS[#SPAWNS + 1] = { fid = fobj.id, pos = pos, tmpl = tmpl.stringID, n = n, town = town }
  return {}
end
function gw:getCharacterUpdateList() API.scan = API.scan + 1; local s = {}; for _, c in ipairs(CHARS) do s[c] = true end; return s end
function getGameWorld() return gw end
PCS = {}
local function _hand_stub() local h = { null = false }; function h:setNull() self.null = true end; function h:isNull() return self.null end; return h end
local function _with_hands(list) for _, c in pairs(list or {}) do if type(c) == "table" and not c.getCarryingObject then c.getCarryingObject = function() return _hand_stub() end end end; return list end
local pi = { getAllPlayerCharacters = function() return _with_hands(PCS) end }
function getPlayerInterface() API.pi = API.pi + 1; return pi end
PLV = 60   -- T-003 review 2 R8: (melee attack + defence) / 2 of the player characters
function mkchar(x, z, sid, dead)
  local c = {}
  function c:getStats() return { __meleeAttack = PLV, _meleeDefence = PLV } end   -- review 3 S4: two underscores in CharStats.h
  function c:getPosition() return { x = x, y = 0, z = z } end
  function c:isDead() return dead or false end
  function c:getPlatoon() return { me = { squadTemplate = { stringID = sid } } } end
  return c
end
TOWNX, TOWNZ = 4500, 0
STATE = { F = {} }
STATE.F[FID] = { alive = true, wealth = 300, wealth0 = 100, know = 2 }
if FID2 then STATE.F[FID2] = { alive = true, wealth = 100, wealth0 = 100, know = 2 } end
KMM_Conductor = {
  emit = function(ev) EVENTS[#EVENTS + 1] = ev end,
  state = function() return STATE end,
  cfg = function() return { player_faction = "pf" } end,
  day = function() return DAY end,
  towns = function() return { { sid = "t1", name = "Testville", owner = FID, x = TOWNX, z = TOWNZ } } end,
}
function TICK(n, dclock)
  for _ = 1, n do CLOCK = CLOCK + (dclock or 6); Events.h["GameWorld::charsUpdate"]({}) end
end
function assert_eq(a, b, msg) if a ~= b then error(msg .. ": expected " .. tostring(b) .. ", got " .. tostring(a), 2) end end
"""


class Lua:
    def __init__(self, tmp):
        self.st = L.luaL_newstate()
        L.luaL_openlibs(self.st)
        self.run(STUBS % {"tmp": tmp, "scripts": SCRIPTS_DIR}, "stubs")

    def run(self, code, name="chunk"):
        rc = L.luaL_loadstring(self.st, code.encode("utf-8")) or L.lua_pcall(self.st, 0, 0, 0)
        if rc:
            msg = L.lua_tolstring(self.st, -1, None)
            L.lua_settop(self.st, 0)
            raise AssertionError(f"{name}: {msg.decode('utf-8', 'replace') if msg else rc}")

    def close(self):
        L.lua_close(self.st)


def compile_only(path):
    st = L.luaL_newstate()
    rc = L.luaL_loadfile(st, path.encode("utf-8"))
    msg = L.lua_tolstring(st, -1, None) if rc else None
    L.lua_close(st)
    if rc:
        raise AssertionError(f"syntax {path}: {msg.decode('utf-8', 'replace')}")


SETUP = "dofile(SCRIPT_PATH)\nP = mkchar(0, 0, 'player'); PCS = { P }\n"

TESTS = {
    "load_has_no_side_effects": """
dofile(SCRIPT_PATH)
assert_eq(API.pi, 0, "getPlayerInterface on load"); assert_eq(API.scan, 0, "scan on load"); assert_eq(#EVENTS, 0, "events on load")
assert(Events.h["GameWorld::charsUpdate"], "no tick handler")
""",
    "no_player_chars_nothing": """
dofile(SCRIPT_PATH)
TICK(50)
assert_eq(API.spawn, 0, "spawn without characters"); assert_eq(API.scan, 0, "scan without characters"); assert_eq(#EVENTS, 0, "events without characters")
""",
    "weak_player_nothing": SETUP + """
PLV = 20
TICK(50)
assert_eq(API.spawn, 0, "spawn with a weak player squad"); assert_eq(#EVENTS, 0, "events with a weak squad")
DAY = 30; PLV = 60; CLOCK = CLOCK + 100; TICK(10)
assert_eq(API.spawn, 1, "R8: no calendar gate, the grown squad meets the elite on day 30")
assert(read_tmp("debug.log"):find("elite gate .*player level 20.0 %(melee%), need %d+%.%d .*%-> below"), "S4: the level is logged also below the need")
assert(read_tmp("debug.log"):find("elite gate .*player level 60.0 %(melee%) >= "), "marker elite gate open")
""",
    "rich_knowing_faction_spawns_once": SETUP + """
TICK(30)
assert_eq(API.spawn, 1, "exactly one spawn"); assert_eq(#EVENTS, 1, "one event")
local s = SPAWNS[1]
assert_eq(s.fid, FID, "faction"); assert_eq(s.tmpl, U.squad, "squad template")
assert(math.sqrt((s.pos.x - TOWNX) ^ 2 + (s.pos.z - TOWNZ) ^ 2) <= 700, "the point is far from the town")
assert(math.sqrt(s.pos.x ^ 2 + s.pos.z ^ 2) <= 6000 + 700, "the point is far from the player")
assert_eq(EVENTS[1].type, "elite_seen", "event type"); assert_eq(EVENTS[1].a, FID, "a"); assert_eq(EVENTS[1].town_name, "Testville", "town")
""",
    "poor_faction_nothing": SETUP + """
STATE.F[FID].wealth = 140
TICK(30); assert_eq(API.spawn, 0, "poor faction")
STATE.F[FID].wealth = 300; STATE.F[FID].know = 1.0
TICK(30); assert_eq(API.spawn, 0, "unlearned faction")
STATE.F[FID].know = nil
TICK(30); assert_eq(API.spawn, 1, "without know - only by wealth")
""",
    "not_player_enemy_nothing": SETUP + """
-- T-003 one gate: a rich faction that is not the player's enemy keeps its elite home
ENEMY[FID] = false
TICK(30); assert_eq(API.spawn, 0, "not an enemy of the player"); assert_eq(#EVENTS, 0, "events without enmity")
assert((KMM_Elite.stats().not_enemy or 0) > 0, "a refusal by enmity is not counted")
ENEMY[FID] = nil
TICK(30); assert_eq(API.spawn, 1, "enemy of the player and rich: spawn")
""",
    "dead_or_far_nothing": SETUP + """
STATE.F[FID].alive = false; TICK(30); assert_eq(API.spawn, 0, "dead faction")
STATE.F[FID].alive = true; TOWNX = 9000; TICK(30); assert_eq(API.spawn, 0, "town farther than 6000")
""",
    "cooldown_and_alive_limit": SETUP + """
TICK(30); assert_eq(API.spawn, 1, "first")
CLOCK = CLOCK + 1000
CHARS = { mkchar(100, 0, U.squad, false) }
DAY = DAY + 30; TICK(30); assert_eq(API.spawn, 1, "a live squad blocks")
CHARS = { mkchar(100, 0, U.squad, true) }
DAY = DAY - 25 + 0; TICK(30); assert_eq(API.spawn, 1, "cooldown 20 days (5 passed)")
DAY = DAY + 20; TICK(30); assert_eq(API.spawn, 2, "after the cooldown and the squad death")
""",
    "spawn_error_is_caught_and_not_counted": SETUP + """
-- T-015 L2: pcall around the spawn; a failed spawn spends no shelf, sets no cooldown, emits no event
BREAK_SPAWN = true
TICK(30)
assert(API.spawn >= 1, "the spawn was attempted")
assert(not KMM_Elite.disabled().tick, "the tick must not be disabled")
assert_eq(KMM_Elite.stats().spawned, 0, "no spawn counted")
assert_eq((KMM_Elite.stats().spawn_nil or 0) > 0, true, "failure counted")
assert_eq(#EVENTS, 0, "no event on error")
local tried = API.spawn
BREAK_SPAWN = false
TICK(30); assert_eq(API.spawn, tried + 1, "no cooldown after a failed spawn: the next tick spawns")
assert_eq(#EVENTS, 1, "event after the real spawn")
""",
    "traces_nil_spawn_spends_nothing": SETUP + """
-- T-015 L2: KMM_Traces.spawn_place returns nil (off-world template / inside the walls): no spend, no cooldown, no elite_seen
local spent, calls = 0, 0
KMM_Conductor.stock_spend = function() spent = spent + 1 end
KMM_Conductor.towns = function() return { { sid = "t1", name = "Testville", owner = FID, x = TOWNX, z = TOWNZ, lv = { armor = 1, metal = 1 } } } end
rawset(_G, "KMM_Traces", { spawn_place = function() calls = calls + 1; return nil, nil, "offworld" end })
TICK(30)
assert(calls >= 1, "spawn_place not called")
assert_eq(spent, 0, "shelf spent on a nil spawn"); assert_eq(#EVENTS, 0, "elite_seen on a nil spawn"); assert_eq(KMM_Elite.stats().spawned, 0, "spawned counted")
local c0 = calls
TICK(30); assert(calls > c0, "no cooldown after nil: the next tick tries again")
rawset(_G, "KMM_Traces", { spawn_place = function() calls = calls + 1; return {}, nil end })
TICK(30)
assert_eq(#EVENTS, 1, "event after a real squad"); assert_eq(spent, 2, "shelf spent after a real squad (armor + metal)")
""",
    "native_gate_reports_only_a_seen_squad": SETUP + """
-- T-015 L2 review: with the plugin the data spawns the squad: the gate opening spends no shelf and emits nothing; the first sighting does, once
local WS, spent = {}, 0
rawset(_G, "KMM_Native", { is_available = function() return true end, ws_set = function(sid, on) WS[sid] = on; return true end })
KMM_Conductor.stock_spend = function() spent = spent + 1 end
KMM_Conductor.towns = function() return { { sid = "t1", name = "Testville", owner = FID, x = TOWNX, z = TOWNZ, lv = { armor = 1, metal = 1 } } } end
TICK(10)
assert_eq(WS[U.wes], true, "the gate is opened"); assert_eq(API.spawn, 0, "no Lua spawn with the plugin")
assert_eq(#EVENTS, 0, "no elite_seen at the gate"); assert_eq(spent, 0, "no shelf spend at the gate"); assert_eq(KMM_Elite.stats().spawned, 0, "not counted at the gate")
CLOCK = CLOCK + 100
ACTIVE[FID] = { { squadTemplate = { stringID = "other" } } }
TICK(10); assert_eq(#EVENTS, 0, "a foreign squad is not the elite")
ACTIVE[FID] = { { squadTemplate = { stringID = U.uniq } } }
CLOCK = CLOCK + 100; TICK(10)
assert_eq(#EVENTS, 1, "elite_seen when the squad is seen"); assert_eq(EVENTS[1].a, FID, "a"); assert_eq(EVENTS[1].town_name, "Testville", "town")
assert_eq(spent, 2, "shelf spent when the squad is seen (armor + metal)"); assert_eq(KMM_Elite.stats().spawned, 1, "counted once")
CLOCK = CLOCK + 100; TICK(30); assert_eq(#EVENTS, 1, "no second event for the same gate"); assert_eq(spent, 2, "no second spend")
""",
    "native_gate_without_a_squad_costs_nothing": SETUP + """
local WS, spent = {}, 0
rawset(_G, "KMM_Native", { is_available = function() return true end, ws_set = function(sid, on) WS[sid] = on; return true end })
KMM_Conductor.stock_spend = function() spent = spent + 1 end
KMM_Conductor.towns = function() return { { sid = "t1", name = "Testville", owner = FID, x = TOWNX, z = TOWNZ, lv = { armor = 1, metal = 1 } } } end
TICK(10); assert_eq(WS[U.wes], true, "the gate is opened")
DAY = DAY + 2.5; CLOCK = CLOCK + 100; TICK(10)
assert_eq(WS[U.wes], false, "the gate is closed after gate_open_days")
DAY = DAY + 1; CLOCK = CLOCK + 100; TICK(10)
assert_eq(#EVENTS, 0, "no elite_seen without a squad"); assert_eq(spent, 0, "no shelf spend without a squad")
assert((KMM_Elite.stats().unseen or 0) == 1, "the unseen gate is counted")
assert(read_tmp("debug.log"):find("no squad seen", 1, true), "the unseen gate is logged")
""",
    "unseen_all_spawns_far_from_every_pc": SETUP + """
-- two player characters: one near a town on the other side; all spawns >= 3500 from EACH and <= 6000 from the nearest
local total = 0
for _, tx in ipairs({ 4200, 5000, 5900 }) do
  for k = 1, 30 do
    TOWNX = tx; PCS = { mkchar(0, 0, 'player'), mkchar(-2500, 300, 'player') }
    SPAWNS = {}; API.spawn = 0; CLOCK = CLOCK + 5000; DAY = DAY + 30; CHARS = {}
    TICK(40)
    for _, s in ipairs(SPAWNS) do
      total = total + 1
      local nearest = 1e9
      for _, p in ipairs(PCS) do
        local d = math.sqrt((s.pos.x - p:getPosition().x) ^ 2 + (s.pos.z - p:getPosition().z) ^ 2)
        assert(d >= 3500, "spawn closer than 3500 to a player character: " .. d)
        if d < nearest then nearest = d end
      end
      assert(nearest <= 6000, "spawn farther than 6000: " .. nearest)
    end
  end
end
assert(total >= 20, "too few spawns in the check: " .. total)
""",
    "city_closer_than_min_spawns_opposite_or_defers": SETUP + """
TOWNX = 3300; local n = 0
for k = 1, 60 do
  SPAWNS = {}; API.spawn = 0; CLOCK = CLOCK + 5000; DAY = DAY + 30; CHARS = {}
  TICK(40)
  for _, s in ipairs(SPAWNS) do
    n = n + 1
    assert(s.pos.x > TOWNX, "from the player side")
    assert(math.sqrt(s.pos.x ^ 2 + s.pos.z ^ 2) >= 3500, "closer than 3500")
  end
end
TOWNX = 1000; SPAWNS = {}; API.spawn = 0; CLOCK = CLOCK + 5000; DAY = DAY + 60; CHARS = {}
TICK(60); assert_eq(API.spawn, 0, "town 1000 from the player: no valid point - no spawn")
assert((KMM_Elite.stats().deferred or 0) > 0, "postponed is not counted")
TOWNX = 4500; DAY = DAY + 60; TICK(60); assert_eq(API.spawn, 1, "later, when valid, the spawn happens")
""",
}


def main():
    res = []
    for p in (SCRIPT, SCRIPTS_DIR + "/kmm_elite_data.lua"):
        compile_only(p)
    res.append(("syntax", True, ""))
    for name, code in TESTS.items():
        tmp = tempfile.mkdtemp(prefix="kmm_elite_")
        lua = Lua(tmp.replace("\\", "/"))
        try:
            lua.run(f'SCRIPT_PATH = "{SCRIPT}"\n' + code, name)
            res.append((name, True, ""))
        except AssertionError as e:
            res.append((name, False, str(e)))
        finally:
            lua.close()
    ok = sum(1 for r in res if r[1])
    for n, good, msg in res:
        print(("OK   " if good else "FAIL ") + n + ("" if good else "  - " + msg))
    print(f"{ok}/{len(res)}")
    sys.exit(0 if ok == len(res) else 1)


if __name__ == "__main__":
    main()
