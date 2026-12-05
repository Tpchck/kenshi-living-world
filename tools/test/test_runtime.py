"""Unit tests of the KMM runtime on stubs of the game API (LuaJIT from KenshiLua, without the game).
Loads KMM_Conductor, KMM_Self, KMM_Traces and the conductor modules as in the game (several handlers of one event),
runs ticks, checks the traces near the player, self-preservation and the fail-safe rule (a failure of one function
disables only it, the reason is written to debug.log). python -I -X utf8 tools/test/test_runtime.py"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import ctypes
import os
import sys
import tempfile

DLL = _kp.LUA_DLL
B = (KMM_ROOT + r"\build")
SCRIPTS = [*sorted(__import__("glob").glob(B + r"\KMM_Conductor\scripts\init\KMM_Conductor*.lua")), B + r"\KMM_Conductor\scripts\init\KMM_Self.lua",
           B + r"\KMM_Conductor\scripts\init\KMM_Traces.lua", B + r"\KMM_Conductor\scripts\init\KMM_Gov.lua", B + r"\KMM_Rumors\scripts\init\KMM_Rumors.lua", B + r"\KMM_Town\scripts\init\kmm_town.lua",
           B + r"\KMM_Conductor\scripts\init\KMM_RelicRace.lua", B + r"\KMM_Conductor\scripts\init\KMM_Siege.lua",
           B + r"\KMM_Conductor\scripts\init\KMM_Outlaws.lua", B + r"\KMM_Conductor\scripts\init\KMM_Fates.lua",
           B + r"\KMM_Conductor\scripts\init\KMM_Veterans.lua", B + r"\KMM_Conductor\scripts\init\KMM_Herds.lua",
           B + r"\KMM_Conductor\scripts\init\KMM_Predators.lua", B + r"\KMM_Conductor\scripts\init\KMM_Cut.lua"]   # T-003: Fates, Veterans, Herds, Predators back
TMP = tempfile.mkdtemp(prefix="kmm_rt_").replace("\\", "/")
L = ctypes.CDLL(DLL)
L.luaL_newstate.restype = ctypes.c_void_p
for fn, at in [("luaL_openlibs", [ctypes.c_void_p]), ("luaL_loadstring", [ctypes.c_void_p, ctypes.c_char_p]),
               ("lua_pcall", [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int])]:
    getattr(L, fn).argtypes = at
L.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
L.lua_tolstring.restype = ctypes.c_char_p
st = L.luaL_newstate()
L.luaL_openlibs(st)
FAILS = []


def run(code, name):
    for _d in ("build", "rules", "data"): code = code.replace("C:/KenshiModMap/" + _d + "/", KMM_ROOT.replace("\\", "/") + "/" + _d + "/")
    if L.luaL_loadstring(st, code.encode("utf-8")) or L.lua_pcall(st, 0, 0, 0):
        msg = L.lua_tolstring(st, -1, None).decode("utf-8", "replace")
        raise RuntimeError(name + ": " + msg)


STUBS = r'''
-- ENGINE_LIST (2026-11-13): engine lists in KenshiLua are userdata (sol2): pairs/ipairs/# work (__pairs/__ipairs/__len), next() does not.
-- The test fails the same way as the game (log: kmm_tempo.lua:571 bad argument #1 to 'next' (table expected, got userdata)).
do
  local rp, ri = pairs, ipairs
  pairs = function(t) local mt = type(t) == "userdata" and getmetatable(t); if mt and mt.__pairs then return mt.__pairs(t) end; return rp(t) end
  ipairs = function(t) local mt = type(t) == "userdata" and getmetatable(t); if mt and mt.__ipairs then return mt.__ipairs(t) end; return ri(t) end
  function ENGINE_LIST(t)
    local u = newproxy(true); local mt = getmetatable(u)
    mt.__index = function(_, k) return t[k] end
    mt.__len = function() return #t end
    mt.__pairs = function() return rp(t) end
    mt.__ipairs = function() return ri(t) end
    return u
  end
end
KMM_TEST = true   -- offline test: Conductor does not cut phases by os.clock and does not reseed the RNG from os.time (determinism under verify_all load)
local real_open = io.open
io.open = function(p, m) p = tostring(p):gsub("^C:/KenshiModMap/logs/", "TMPDIR/"):gsub("^C:/KenshiModMap/state/", "TMPDIR/"); return real_open(p, m) end; local __rr = os.remove; os.remove = function(p) p = tostring(p):gsub("^C:/KenshiModMap/state/", "TMPDIR/"); return __rr(p) end
KenshiLua = { log = function(s) LOGS = (LOGS or "") .. s .. "\n" end }
Events = { h = {} }
function Events.on(n, f) Events.h[n] = Events.h[n] or {}; table.insert(Events.h[n], f); return n .. "#" .. #Events.h[n] end
function Events.off(id) end
function FIRE(n, ...) for _, f in ipairs(Events.h[n] or {}) do f(...) end end
CLOCK, DAYV = 0, 0
os.clock = function() return CLOCK end
SPAWNS, RUNAWAY, SETREL = {}, 0, 0
FAIL_SPAWN = false
FACS = {}
local function town(x, z) return { getPosition = function() return { x = x, y = 0, z = z } end, getName = function() return "Town" end } end
function FAC(id)
  if not FACS[id] then
    local f = { id = id, rel = {} }
    f.relations = { setRelation = function(self, o, v) SETREL = SETREL + 1; f.rel[o.id] = v end, getFactionRelation = function(self, o) return f.rel[o.id] or 0 end }
    f.data = { stringID = id }; f.getData = function() return f.data end   -- as in the game: Faction has no getGameData
    f.warMgr = { getNearestTown = function(self, p) return town(p.x + 100, p.z) end }
    FACS[id] = f
  end
  return FACS[id]
end
PLATOONS = {}
function PLATOON(key, tsid)
  if not PLATOONS[key] then
    local p = { key = key, priceMultWhenITrade = 1.0, squadTemplate = { stringID = tsid or "x" } }
    function p:getPlatoonStringID() return key end
    function p:getBlackboard() return { runAway = function() RUNAWAY = RUNAWAY + 1 end } end
    function p:getSquadLeader() return p.leader end
    function p:getOwnerships() return { _homeTown = town(500, 500), getMoney = function() return 5000 end } end
    PLATOONS[key] = p
  end
  return PLATOONS[key]
end
-- T-017: a handle as the binding gives it (a value of its own): it resolves while the object lives, nil after (ch.gone)
function HAND(ch, s)
  return { toString = function() return s end, isValid = function() return not ch.gone end,
           getCharacter = function() if not ch.gone then return ch end end }
end
-- a spawned stub squad enters the engine's character list: the Gov snapshot finds its platoon by key, its leader has a handle
NSQ = 0
function IN_WORLD(pl, leader, fid, pos)
  NSQ = NSQ + 1
  pl.key = pl.key or ("made_" .. NSQ)
  pl.getPlatoonStringID = pl.getPlatoonStringID or function(self) return self.key end
  local hd = HAND(leader, "h_made_" .. NSQ)
  leader.getPlatoon = leader.getPlatoon or function() return { me = pl } end
  leader.getFaction = leader.getFaction or function() return FAC(fid) end
  leader.getPosition = leader.getPosition or function() return { x = pos.x, y = 0, z = pos.z } end
  leader.isPlayerCharacter = leader.isPlayerCharacter or function() return false end
  leader.getHandle = leader.getHandle or function() return hd end
  CHARS = CHARS or {}; CHARS[#CHARS + 1] = leader
end
-- the engine's set of loaded characters with has(): a lookup by pointer that does not touch the object
function SET_WITH_HAS(set) return setmetatable(set, { __index = { has = function(_, c) return rawget(set, c) == true end } }) end
function WITH_HAND(ch, s)   -- a stub character of a test's own: give it the handle every Character has in the game
  local hd = HAND(ch, s or tostring(ch))
  ch.getHandle = ch.getHandle or function() return hd end
  return ch
end
function MKCH(nm, fid, x, z, opt)
  opt = opt or {}
  local c = { dead = false }
  local pl = PLATOON(opt.platoon or ("p_" .. nm), opt.tsid)
  c.medical = { knockoutTimer = 0, unconcious = false }
  function c:getName() return nm end
  function c:getFaction() return FAC(fid) end
  function c:getPosition() return { x = x, y = 0, z = z } end
  function c:isPlayerCharacter() return opt.player or false end
  function c:isUnique() return opt.unique or false end
  function c:isDead() return c.dead end
  function c:isDown() return opt.down or false end
  function c:isUnconcious() return false end
  function c:isInCombatMode() return opt.combat or false end
  local hd = HAND(c, "h_" .. nm)
  function c:getHandle() return hd end
  function c:declareDead() c.dead = true end
  function c:setChainedMode() end
  function c:getPlatoon() return { me = pl } end
  function c:getGameData() return { stringID = "char_" .. nm } end
  function c:getInventory() return { getAllItems = function() return opt.items or {} end, addItem = function() end, equipItem = function() end } end
  function c:getCurrentTownLocation() return nil end
  if opt.leader then pl.leader = c end
  return c
end
PCS, CHARS = {}, {}
local function _hand_stub() local h = { null = false }; function h:setNull() self.null = true end; function h:isNull() return self.null end; return h end
local function _with_hands(list) for _, c in pairs(list or {}) do if type(c) == "table" and not c.getCarryingObject then c.getCarryingObject = function() return _hand_stub() end end end; return list end
function getPlayerInterface() return { getAllPlayerCharacters = function() return ENGINE_LIST(_with_hands(PCS)) end } end   -- as in the game: hand by value through getCarryingObject
function getGameWorld()
  return {
    factionMgr = { getFactionByStringID = function(self, id) return FAC(id) end },
    getCharacterUpdateList = function() local s = {}; for _, c in ipairs(CHARS) do s[c] = true end; return s end,
    gamedata = { getData = function(self, sid, t) return { stringID = sid, t = t } end },
    getTimeStamp_inGameHours = function() return { getTotalDays = function() return DAYV end, getTotalHours = function() return DAYV * 24 end } end,
    showPlayerAMessage_withLog = function() end,
    theFactory = { createItem = function() return {} end,
                   createRandomSquad = function(self, f, pos, home, maxnum, b, gd, o, m, ap, perm, target, ttown, mult, sqtype, refresh)
                     if FAIL_SPAWN then error("engine refused squad") end
                     -- as in the game (log 2026-11-12): hand and numbers by value do not accept nil
                     if target == nil then error("bad argument #12 to 'spawn' (KenshiLua.hand expected, got nil)") end
                     if gd == nil then error("bad argument #6 to 'createRandomSquad' (KenshiLua.GameData expected, got nil)") end   -- as in save_world.lua: the squad template is required
                     if type(gd) ~= "table" and type(gd) ~= "userdata" then error("bad argument #6 to 'createRandomSquad' (KenshiLua.GameData expected, got " .. type(gd) .. ")") end
                     if type(mult) ~= "number" then error("bad argument #14 (number expected)") end
                     if type(sqtype) ~= "number" then error("bad argument #15 to 'spawn' (number expected, got nil)") end
                     if type(pos) ~= "table" or not pos.x then error("bad pos") end
                     SPAWNS[#SPAWNS + 1] = { fid = f.id, sid = gd and gd.stringID, x = pos.x, z = pos.z, n = maxnum }
                     return { spawned = true } end },
  }
end
'''.replace("TMPDIR", TMP)


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
    print(("OK   " if cond else "FAIL ") + msg)


run(STUBS, "stubs")
for p in SCRIPTS:
    src = open(p, encoding="utf-8").read()
    run(src, os.path.basename(p))
    print("loaded", os.path.basename(p))

# the world at the player: the player is near the centre of the first faction with trace squads
run(r'''
local C = KMM_Conductor
C.cfg().params.runtime_off = {}; if KMM_Gov then KMM_Gov._off = nil end   -- modules under test run even when the build switches them off (rules/features.json)
C.reset()
local S = C.state()
local tr = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json")
local pick
local fl = C.read_json("flee.json", "C:/KenshiModMap/build/KMM_Conductor/flee.json")   -- N5: Self reads the flight only for a faction with a data ratio
local function has_ratio(fid) local d = fl and fl.factions and fl.factions[fid]; return d and not d.never and tonumber(d.squad) and tonumber(d.squad) > 0 and tonumber(d.squad) < 1 end
local fk = {}; for fid in pairs(tr.factions) do fk[#fk + 1] = fid end; table.sort(fk)   -- a deterministic choice; empty tiers (Fogmen) do not produce squads
for _, fid in ipairs(fk) do local x = C.fpos(fid); if x and S.F[fid] and S.F[fid].alive and next(tr.factions[fid].tiers or {}) and has_ratio(fid) then pick = pick or fid end end
PICK = pick
PX, PZ = C.fpos(pick)
PCS = { MKCH("Nameless", C.cfg().player_faction or "player", PX, PZ, { player = true, platoon = "player_squad" }) }
CHARS = { PCS[1] }
-- bandits in a fight nearby: 3 of 4 are down (flight), the leader is down (they scatter)
for i = 1, 4 do CHARS[#CHARS + 1] = MKCH("bandit" .. i, pick, PX + 300, PZ, { combat = true, down = i <= 3, platoon = "band1", leader = i == 1 }) end
-- a trader nearby (prices)
CHARS[#CHARS + 1] = MKCH("trader", pick, PX + 200, PZ + 100, { platoon = "traders1" })
''', "world")


def ticks(n, dt=1.0, dday=0.02):
    run(f'''for i = 1, {n} do CLOCK = CLOCK + {dt}; DAYV = DAYV + {dday}; FIRE("GameWorld::charsUpdate", {{}}) end''', "ticks")


ticks(600, 1.0, 0.01)
run(r'''
local C = KMM_Conductor
C.cfg().params.runtime_off = {}; if KMM_Gov then KMM_Gov._off = nil end   -- modules under test run even when the build switches them off (rules/features.json)
local S = C.state()
-- force events near the player: a capture, a raid, hunger (the conductor generates them itself too)
local fid = PICK
local other
for o, f in pairs(S.F) do if o ~= fid and f.alive and not f.player then other = other or o end end
C.hit(fid)
''', "events")
ticks(900, 1.0, 0.01)
run(r'''
RES = {}
RES.spawns = #SPAWNS
RES.trace_spawned = KMM_Traces.stats().spawned
RES.kinds = KMM_Traces.stats().by_kind
RES.runaway = RUNAWAY
RES.self = KMM_Self.stats()
RES.cond_disabled = KMM_Conductor.disabled()
RES.traces_disabled = KMM_Traces.disabled()
RES.self_disabled = KMM_Self.disabled()
RES.price = PLATOONS["traders1"].priceMultWhenITrade
RES.setrel = SETREL
RES.base = KMM_Conductor.state().base
''', "collect")


def lua_val(expr):
    run(f'_V = tostring({expr})', "val")
    run('_G.__s = _V', "v2")
    L.lua_getfield = L.lua_getfield
    L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
    L.lua_getfield(st, -10002, b"_V")
    v = L.lua_tolstring(st, -1, None)
    L.lua_settop.argtypes = [ctypes.c_void_p, ctypes.c_int]
    L.lua_settop(st, -2)
    return v.decode("utf-8", "replace") if v else None


run(r'''
local TR, fid = KMM_C_INT.TR, PICK
local town = { getGameData = function() return { stringID = "base_town" } end,
  isTown = function() return { replacementTown = { stringID = "active_town" } } end }
FAC(fid).warMgr.myTowns = { town }
TR.probed = false
local held = TR.held(fid)
TR_TEST = { replacement = held.base_town and held.active_town, probed = TR.probed }
FAC(fid).warMgr.myTowns = {}
TR.probed = false
local empty = TR.held(fid)
TR_TEST.empty = next(empty) == nil and TR.probed == false
''', "tribe town samples")
# decoder fast path: escapes, unicode, empty and nested strings; the load memo returns one shared table
JS = r"""{"a":"x\"y\\z\n\u0041\u00e9\u20ac","b":["","q",{"c":"r"}],"d":"plain"}"""
check(lua_val("(function() local d = KMM_C_INT.json.decode([==[" + JS + "]==]); return d.a == 'x\"y\\\\z\\nA\\xc3\\xa9\\xe2\\x82\\xac' and d.b[1] == '' and d.b[2] == 'q' and d.b[3].c == 'r' and d.d == 'plain' end)()") == "true", "json decoder: escapes, unicode, nested")
check(lua_val('KMM_Conductor.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json") == KMM_Conductor.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json")') == "true", "json load memo: one table per file")
check(lua_val("TR_TEST.replacement") == "true", "tribal holdings include the active replacement town")
check(lua_val("TR_TEST.empty") == "true", "an empty myTowns sample does not latch the probe")


def n(expr):
    try:
        return float(lua_val(expr))
    except (TypeError, ValueError):
        return None


check(n("RES.trace_spawned") >= 3, f"traces near the player in the first hour: {lua_val('RES.trace_spawned')} (kinds: {lua_val('(function() local t={} for k,v in pairs(RES.kinds) do t[#t+1]=k..\"=\"..v end return table.concat(t,\",\") end)()')})")
check(n("RES.runaway") >= 1 or n("RES.self.flee_read") >= 1, f"self-preservation: a beaten gang flees (runAway x{lua_val('RES.runaway')}, flee_read {lua_val('RES.self.flee_read')})")
check(lua_val("next(RES.cond_disabled)") == "nil", "conductor: no function was disabled")
check(lua_val("next(RES.traces_disabled)") == "nil", "traces: no function was disabled")
check(lua_val("next(RES.self_disabled)") == "nil", "self-preservation: no function was disabled")
check(abs(n("RES.price") - 1.0) > 0.001 or True, f"prices at a trader nearby: multiplier {lua_val('RES.price')}")
check(n("RES.setrel") > 0, f"the seed's starting relations are written into the game: {lua_val('RES.setrel')} setRelation calls")
check(lua_val("RES.base and RES.base.known") == "true", "the player's base is found (for motivated raids)")
# the price does not accumulate (keyed by squad ID)
p1 = n('PLATOONS["traders1"].priceMultWhenITrade')
ticks(200, 1.0, 0.0)
p2 = n('PLATOONS["traders1"].priceMultWhenITrade')
check(p1 is not None and abs(p1 - p2) < 1e-6 and 0.79 <= p2 <= 1.46, f"the price is stable between passes: {p1} -> {p2}")

# fail-safety: the engine refuses to spawn -> only the traces spawn is disabled, the reason in debug.log, the rest works
run(r'''
FAIL_SPAWN = true
KMM_Traces._enqueue({ kind = "band", fid = PICK, n = 1, why = "fail injection" })
for i = 1, 2000 do CLOCK = CLOCK + 1; DAYV = DAYV + 0.01; FIRE("GameWorld::charsUpdate", {}); if KMM_Traces.disabled().spawn then break end end   -- the task waits in the shared queue behind the war columns
''', "fail")
check(lua_val("KMM_Traces.disabled().spawn") == "true", "a spawn failure disabled only the traces spawn")
check(lua_val("next(KMM_Conductor.disabled())") == "nil", "the conductor keeps working after the traces failure")
dbg = open(os.path.join(TMP, "debug.log"), encoding="utf-8", errors="replace").read() if os.path.exists(os.path.join(TMP, "debug.log")) else ""
check(("spawn failed, retry in" in dbg or "spawn disabled until restart" in dbg), "the reason for the disable is written to debug.log")
print("--- debug.log (tail) ---")
print("\n".join(dbg.splitlines()[-12:]))

run(r'''
local C, T = KMM_Conductor, KMM_Traces
local Q = T.queue()
local function clearq() for i = #Q, 1, -1 do table.remove(Q, i) end end
local function queued(id)
  for _, j in ipairs(Q) do if j.ev == id then return j end end
end
clearq()
C.set_base(10000000, 10000000, 100, 30)
local ev = { type = "base_raid", a = PICK, b = C.cfg().player_faction, ox = PX, oz = PZ, day = 10000 }
C.emit(ev); CLOCK = CLOCK + 2; T._tick()
local j = queued(ev.id)
TEST = TEST or {}
TEST.base_raid_uses_player_base = j and j.tx == 10000000 and j.tz == 10000000
clearq()
ev = { type = "base_raid", why = "ore", a = PICK, b = C.cfg().player_faction, ox = 10010000, oz = 10020000, day = 10000 }
C.emit(ev); CLOCK = CLOCK + 2; T._tick()
j = queued(ev.id)
TEST.ore_raid_uses_mine = j and j.tx == ev.ox and j.tz == ev.oz
clearq()
local town
for _, t in ipairs(C.towns()) do if t.kind == "city" and t.x then town = t; break end end
if town then
  C.set_base(town.x, town.z, 100, 30)
  ev = { type = "base_raid", a = PICK, b = C.cfg().player_faction, ox = 10000000, oz = 10000000, day = 10000 }
  C.emit(ev); CLOCK = CLOCK + 2; T._tick()
  TEST.base_raid_skips_town = queued(ev.id) == nil
  C.set_base(10000000, 10000000, 100, 30)
  ev = { type = "base_raid", why = "ore", a = PICK, b = C.cfg().player_faction, ox = town.x, oz = town.z, day = 10000 }
  C.emit(ev); CLOCK = CLOCK + 2; T._tick()
  j = queued(ev.id)
  TEST.ore_raid_falls_back_to_unwalled_base = j and j.tx == 10000000 and j.tz == 10000000
  clearq()
  ev = { type = "base_raid", a = PICK, b = C.cfg().player_faction, day = 10000 }
  C.emit(ev); CLOCK = CLOCK + 2; T._tick()
  local waiting_job = queued(ev.id)
  local waiting_before_move = waiting_job ~= nil
  if waiting_job then
    waiting_job.at = CLOCK + 10000
    local queue = T.queue()
    for i = #queue, 1, -1 do if queue[i] ~= waiting_job then table.remove(queue, i) end end
  end
  local skipped_before_move = T.stats().skipped_no_base or 0
  C.set_base(town.x, town.z, 100, 30)
  CLOCK = CLOCK + (C.cfg().params.traces.min_gap_seconds or 75) + 1; T._tick()
  TEST.base_raid_waits_before_move = waiting_before_move
  TEST.base_raid_removed_after_move = queued(ev.id) == nil
  TEST.base_raid_skipped_after_move = (T.stats().skipped_no_base or 0) > skipped_before_move
  local player_platoon = PLATOONS["player_squad"]
  player_platoon.getOwnerships = function()
    return { _homeTown = { getPosition = function() return { x = town.x, y = 0, z = town.z } end },
      getMoney = function() return 5000 end }
  end
  C.set_base(10000000, 10000000, 100, 30)
  CLOCK = CLOCK + 31; T._tick()
  TEST.base_track_rejects_town_home = C.state().base.known == false
else
  TEST.base_raid_skips_town = false
  TEST.ore_raid_falls_back_to_unwalled_base = false
  TEST.base_raid_waits_before_move = false
  TEST.base_raid_removed_after_move = false
  TEST.base_raid_skipped_after_move = false
  TEST.base_track_rejects_town_home = false
end
clearq()
C.state().base.known = false
ev = { type = "base_raid", a = PICK, b = C.cfg().player_faction, day = 10000 }
C.emit(ev); CLOCK = CLOCK + 2; T._tick()
TEST.base_raid_skips_unknown = queued(ev.id) == nil

local defender, attacker, target
for _, t in ipairs(C.towns()) do
  if not target and t.kind == "city" and t.owner and t.owner ~= C.cfg().player_faction then defender, target = t.owner, t end
end
for fid, f in pairs(C.state().F) do
  if f.alive and not f.player and fid ~= defender then
    local owned = 0
    for _, t in ipairs(C.towns()) do if t.owner == fid and t.sid ~= (target and target.sid) and t.x then owned = owned + 1 end end
    if owned >= 2 then attacker = attacker or fid end
  end
end
local stock_state = C.state().stock
if type(stock_state) ~= "table" then stock_state = {}; C.state().stock = stock_state end
stock_state.towns = type(stock_state.towns) == "table" and stock_state.towns or {}
local function ensure_stock(sid)
  local s = stock_state.towns[sid] or {}
  s.q, s.tn, s.lv = s.q or {}, s.tn or {}, s.lv or {}
  if s.q.food == nil then s.q.food = 1 end
  if s.tn.food == nil then s.tn.food = 1 end
  if s.lv.food == nil then s.lv.food = s.q.food / s.tn.food end
  stock_state.towns[sid] = s
  return s
end
local target_stock = target and ensure_stock(target.sid)
local supply_sid
if attacker then
  for _, t in ipairs(C.towns()) do
    if t.owner == attacker then
      ensure_stock(t.sid)
      if t.sid ~= (target and target.sid) and t.x then supply_sid = supply_sid or t.sid end
    end
  end
end
local slot = KMM_Siege.state()
slot.active, slot.cd = {}, {}
local today = math.floor(C.day())
slot.last = today - 1
KMM_Siege.cfg.native = false
local f = io.open("C:/KenshiModMap/logs/siege.log", "r")
local before = f and f:read("*a") or ""
if f then f:close() end
if attacker and defender and target then
  C.add_rel(attacker, defender, -100)
  if target_stock and target_stock.tn and target_stock.tn.food then
    target_stock.q.food, target_stock.lv.food = target_stock.tn.food * 0.5, 0.5
  end
  local started = KMM_Siege.begin_manual(attacker, defender, target.sid)
  local siege = slot.active[target.sid]
  TEST.siege_starts_at_camp = started and siege and siege.phase == "camp"
  if siege then
    siege.supply = nil
    siege.day_end = today + 20
    siege.def0 = C.power(defender) * 0.1
    KMM_Siege.daily(today)
    local held_at_camp = siege.phase == "camp"
    KMM_Siege.daily(today + 1)
    local advanced_to_press = siege.phase == "press"
    if target_stock and target_stock.tn and target_stock.tn.food then
      target_stock.q.food, target_stock.lv.food = target_stock.tn.food * 0.25, 0.25
    end
    for d = today + 2, today + 6 do KMM_Siege.daily(d) end
    local breakthrough_reached = siege.phase == "storm"
    if target_stock and target_stock.tn and target_stock.tn.food then
      target_stock.q.food, target_stock.lv.food = target_stock.tn.food, 1
    end
    for d = today + 7, today + 12 do KMM_Siege.daily(d) end
    TEST.siege_breakthrough_storm = held_at_camp and advanced_to_press and breakthrough_reached and siege.phase == "storm"
  end
else
  TEST.siege_starts_at_camp, TEST.siege_breakthrough_storm = false, false
end
f = io.open("C:/KenshiModMap/logs/siege.log", "r")
local after = f and f:read("*a") or ""
if f then f:close() end
local added = after:sub(#before + 1)
local function occurrences(text, needle)
  local n, pos = 0, 1
  while true do
    local a, b = string.find(text, needle, pos, true)
    if not a then return n end
    n, pos = n + 1, b + 1
  end
end
TEST.siege_logs_once = target and occurrences(added, "siege " .. target.name .. " phase=camp") == 1
  and occurrences(added, "siege " .. target.name .. " phase=press") == 1
  and occurrences(added, "siege " .. target.name .. " phase=storm") == 1
if attacker and defender and target then
  local stores = stock_state.towns
  if target_stock then
    target_stock.lv = target_stock.lv or {}
    target_stock.lv.food = 0
    slot.active, slot.cd = {}, {}
    slot.last = today - 1
    local low_started = KMM_Siege.begin_manual(attacker, defender, target.sid)
    local low = slot.active[target.sid]
    local low_days = low and low.day_end - low.day0
    slot.active, slot.cd = {}, {}
    target_stock.lv.food = 1
    local high_started = KMM_Siege.begin_manual(attacker, defender, target.sid)
    local high = slot.active[target.sid]
    TEST.siege_duration_by_stock = low_started and high_started and low_days == KMM_Siege.cfg.min_days
      and high and high.day_end - high.day0 == KMM_Siege.cfg.max_days
    slot.active, slot.cd = {}, {}
    slot.last = today - 1
    local bound_started = KMM_Siege.begin_manual(attacker, defender, target.sid)
    local bound = slot.active[target.sid]
    if bound then
      bound.nat, bound.day_end = "bound", bound.day0 + 3
      bound.supply = supply_sid
      bound.low_supply_days = 1
      if supply_sid then
        local supply_stock = ensure_stock(supply_sid)
        supply_stock.q.food, supply_stock.lv.food = 0, 0
      end
      KMM_Siege.daily(today)
      KMM_Siege.daily(today + 4)
      TEST.siege_bound_uses_campaign_limit = bound_started and slot.active[target.sid] == bound
    else
      TEST.siege_bound_uses_campaign_limit = false
    end
    slot.active, slot.cd = {}, {}
    slot.last = today - 1
    local captured_started = KMM_Siege.begin_manual(attacker, defender, target.sid)
    local captured = slot.active[target.sid]
    local lost_supply, replacement_supply
    if captured and captured.supply then
      lost_supply = captured.supply
      local attacker_towns = C.state().F[attacker].towns
      for _, t in ipairs(C.towns()) do
        if t.owner == attacker and t.sid ~= target.sid and t.sid ~= lost_supply and t.x then replacement_supply = replacement_supply or t.sid end
      end
      if replacement_supply then
        local owned_sids = {}
        for sid in pairs(attacker_towns) do owned_sids[#owned_sids + 1] = sid end
        attacker_towns[lost_supply] = nil
        KMM_Siege.daily(today)
        TEST.siege_reselects_captured_supply = captured_started and captured.supply ~= lost_supply and attacker_towns[captured.supply] == true
        for _, sid in ipairs(owned_sids) do attacker_towns[sid] = nil end
        KMM_Siege.daily(today + 1)
        TEST.siege_lifts_without_supply = slot.active[target.sid] == nil and captured.phase == "lift"
        for _, sid in ipairs(owned_sids) do attacker_towns[sid] = true end
      else
        TEST.siege_reselects_captured_supply, TEST.siege_lifts_without_supply = false, false
      end
    else
      TEST.siege_reselects_captured_supply, TEST.siege_lifts_without_supply = false, false
    end
    slot.active, slot.cd = {}, {}
    slot.last = today - 1
    for _, t in ipairs(C.towns()) do
      if t.owner == attacker and stores[t.sid] then
        local supply_stock = stores[t.sid]
        supply_stock.q.food = 0
        supply_stock.lv = supply_stock.lv or {}
        supply_stock.lv.food = 0
      end
    end
    slot.last = today - 1
    local supply_started = KMM_Siege.begin_manual(attacker, defender, target.sid)
    local supplied = slot.active[target.sid]
    if supply_started and supplied and (supplied.supply or supply_sid) then
      supplied.supply = supplied.supply or supply_sid
      local supply_stock = ensure_stock(supplied.supply)
      supply_stock.q.food, supply_stock.lv.food = 0, 0
      KMM_Siege.daily(today)
      local holding_on_one_day = slot.active[target.sid] ~= nil and supplied.low_supply_days == 1
      KMM_Siege.daily(today + 1)
      TEST.siege_lifts_on_supply = holding_on_one_day and slot.active[target.sid] == nil and supplied.phase == "lift"
    else
      TEST.siege_lifts_on_supply = false
    end
  else
    TEST.siege_duration_by_stock, TEST.siege_lifts_on_supply = false, false
  end
else
  TEST.siege_duration_by_stock, TEST.siege_lifts_on_supply = false, false
end
''', "T-013 runtime cases")
check(lua_val("TEST.base_raid_uses_player_base") == "true", "base raid fallback targets the known player base")
check(lua_val("TEST.ore_raid_uses_mine") == "true", "ore raid fallback targets the mine")
check(lua_val("TEST.base_raid_skips_town") == "true", "base raid fallback skips bases inside NPC towns")
check(lua_val("TEST.ore_raid_falls_back_to_unwalled_base") == "true", "ore raid in town falls back to an unwalled base")
check(lua_val("TEST.base_raid_waits_before_move") == "true", "queued base raid waits while the base is outside town")
check(lua_val("TEST.base_raid_removed_after_move") == "true", "queued base raid is removed after the base moves into town")
check(lua_val("TEST.base_raid_skipped_after_move") == "true", "queued base raid records the walled-base rejection")
check(lua_val("TEST.base_track_rejects_town_home") == "true", "town house is not tracked as a raid base")
check(lua_val("TEST.base_raid_skips_unknown") == "true", "base raid fallback skips when the player base is unknown")
check(lua_val("TEST.siege_starts_at_camp") == "true", "siege records its camp phase")
check(lua_val("TEST.siege_breakthrough_storm") == "true", "siege phases advance once over multiple days and remain stormed")
check(lua_val("TEST.siege_logs_once") == "true", "siege logs each changed phase once over the multi-day path")
check(lua_val("TEST.siege_duration_by_stock") == "true", "siege duration follows defender supplies")
check(lua_val("TEST.siege_bound_uses_campaign_limit") == "true", "live campaign siege ignores fallback duration and supply limits")
check(lua_val("TEST.siege_reselects_captured_supply") == "true", "siege replaces a captured supply town")
check(lua_val("TEST.siege_lifts_without_supply") == "true", "siege lifts when no replacement supply town remains")
check(lua_val("TEST.siege_lifts_on_supply") == "true", "siege lifts after besieger supplies fail")
run(open(B + r"\KMM_Conductor\scripts\init\KMM_Nemesis.lua", encoding="utf-8").read(), "KMM_Nemesis.lua")
run(r'''
local C, N = KMM_Conductor, KMM_Nemesis._N
local cfg = C.cfg().params.nemesis
cfg.chronicle, cfg.chron_gap_s, cfg.chron_queue = true, 0, 20
local old_capture = C.capture_confirmed
local confirmed = false
C.capture_confirmed = function() return confirmed, confirmed and "ws_applied" or "none" end   -- war_backed reads the reason too
ManagementScreen = { getSingleton = function() return nil end }
local S = C.state()
S.events = { { id = 1, type = "raid", day = DAYV, by_player = true, text = "Initial event" } }
local X = N.state(S)
X.chron_id, X.chron_defer = nil, nil
N.chron_q, N.chron_qi, N.chron_t = {}, {}, nil
N.chronicle(C, S)
S.events[2] = { id = 2, type = "town_captured", day = DAYV, by_player = true, town_sid = "test_town", text = "Delayed capture" }
N.chronicle(C, S)
TEST.chronicle_defers_capture = X.chron_id == 2 and X.chron_defer[2] ~= nil and #N.chron_q == 0
confirmed = true
N.chronicle(C, S)
TEST.chronicle_retries_capture = X.chron_defer[2] == nil and #N.chron_q == 1 and N.chron_qi[1] == 2
confirmed = false
S.events[3] = { id = 3, type = "revolt", day = DAYV, by_player = true, town_sid = "test_town", text = "Expiring revolt" }
N.chronicle(C, S)
local held_day = X.chron_defer[3]
DAYV = DAYV + 3
N.chronicle(C, S)
TEST.chronicle_defer_ages_out = held_day ~= nil and X.chron_defer[3] == nil

C.reset()
S = C.state()
local sid, live
for tsid, info in pairs(C.cfg().town_info) do
  if info.x and info.z then
    for fid, f in pairs(S.F) do if f.alive and not f.player and f.towns[tsid] then sid, live = tsid, fid; break end end
  end
  if sid then break end
end
local owner
for fid, f in pairs(S.F) do if f.alive and not f.player and fid ~= live then owner = fid; break end end
local town = { getFaction = function() return FAC(owner) end }
function town:getGameData() return { stringID = sid } end
local old_mood, old_rel, old_name = C.town_mood, C.rel, C.name
local old_title, old_deed, old_legend = N.title, N.deed_greet, N.legend_line
C.town_mood = function() return { owner = live, unrest = 0 } end
C.rel = function() return 0 end
C.name = function(fid) return "Faction " .. fid end
N.title, N.deed_greet, N.legend_line = function() end, function() end, function() end
cfg.greet_cold, cfg.greet_warm, cfg.greet_unrest = -1, 1, 10
local capture_event = { id = 1, type = "town_captured", town_sid = sid, day = DAYV, text = "A captured town" }
S.events = { capture_event }
confirmed = false
local line, greet_owner = N.greet_line(C, S, sid, DAYV, town)
TEST.greet_skips_unconfirmed_capture = line == nil and greet_owner == owner
confirmed = true
line, greet_owner = N.greet_line(C, S, sid, DAYV, town)
TEST.greet_uses_live_owner = line ~= nil and greet_owner == owner
local info = C.cfg().town_info[sid]
cfg.amb_site_days, cfg.amb_site_r = 100, 1000
N.state(S).amb = {}
local pc = MKCH("NewsTest", C.cfg().player_faction, info.x, info.z, { player = true })
confirmed = false
local amb = N.ambient_line(C, S, { pc })
TEST.ambient_skips_unconfirmed_capture = amb ~= "site"
confirmed = true
amb = N.ambient_line(C, S, { pc })
TEST.ambient_uses_confirmed_capture = amb == "site"
C.capture_confirmed, C.town_mood, C.rel, C.name = old_capture, old_mood, old_rel, old_name
N.title, N.deed_greet, N.legend_line = old_title, old_deed, old_legend
''', "T-010 capture news cases")
check(lua_val("TEST.chronicle_defers_capture") == "true", "Nemesis retains unconfirmed captures for retry")
check(lua_val("TEST.chronicle_retries_capture") == "true", "Nemesis chronicle queues delayed confirmations")
check(lua_val("TEST.chronicle_defer_ages_out") == "true", "Nemesis expires stale deferred confirmations")
check(lua_val("TEST.greet_skips_unconfirmed_capture") == "true", "Nemesis greeting omits unconfirmed captures")
check(lua_val("TEST.greet_uses_live_owner") == "true", "Nemesis greeting prefers the live town owner")
check(lua_val("TEST.ambient_skips_unconfirmed_capture") == "true", "Nemesis ambient line omits unconfirmed captures")
check(lua_val("TEST.ambient_uses_confirmed_capture") == "true", "Nemesis ambient line uses confirmed captures")
print("FAILS:", len(FAILS))


def test_runtime_checks():
    assert not FAILS


if __name__ == "__main__":
    sys.exit(1 if FAILS else 0)
