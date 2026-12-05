"""Offline checks of KMM_Diplo (wave 3: vanilla relations, without the conductor model) on LuaJIT from KenshiLua (lua51.dll), without the game, ~1 s.
1) syntax: kmm_diplo.lua, the dialogue bridge dialogue/kmm_diplo_line.lua, the generated kmm_diplo_data.lua;
2) interest evaluation on scenarios (the pure function evaluate: relations, strength, threat, a common enemy, money, boredom);
3) runtime on stubs: "no characters" -> nothing; printing; a token conversation (offer -> token -> outcome -> message,
   cooldown); an API error -> only the function is disabled, the reason in debug.log; Lua does not write relations;
4) S4: the interception hot path (foreign conditions -> vanilla), the player's town: the owner is hostile (vanilla relations) / captured;
   an answer by condition without tokens; "not today" -> back to tokens; an interception error -> tokens; the speed of 200k checks;
5) X3: a duel challenge to the leaders of nearby seeker squads (KMM_Gov snapshot), coward/town/cooldown, victory/defeat/timeout,
   lifting the enmity from the whole squad, a save load;
6) the real config (rules/conductor.json as the starting vanilla relations): answers differ by faction.
python -I -X utf8 build/KMM_Diplo/_dev/test_diplo.py"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import paths as _kp  # noqa: E402
import ctypes
import json
import re
import sys
import tempfile
import time

DLL = _kp.LUA_DLL
B = (KMM_ROOT + r"\build")
MAIN = B + r"\KMM_Diplo\scripts\init\kmm_diplo.lua"
LINE = B + r"\KMM_Diplo\scripts\dialogue\kmm_diplo_line.lua"
DATA = B + r"\KMM_Diplo\scripts\kmm_diplo_data.lua"
TMP = tempfile.mkdtemp(prefix="kmm_diplo_").replace("\\", "/")

L = ctypes.CDLL(DLL)
L.luaL_newstate.restype = ctypes.c_void_p
for fn, at in [("luaL_openlibs", [ctypes.c_void_p]), ("luaL_loadstring", [ctypes.c_void_p, ctypes.c_char_p]),
               ("lua_pcall", [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]), ("lua_settop", [ctypes.c_void_p, ctypes.c_int])]:
    getattr(L, fn).argtypes = at
L.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
L.lua_tolstring.restype = ctypes.c_char_p


def new_state():
    st = L.luaL_newstate()
    L.luaL_openlibs(st)
    return st


def compile_only(st, code, name):
    if L.luaL_loadstring(st, code.encode("utf-8")):
        msg = L.lua_tolstring(st, -1, None).decode("utf-8", "replace")
        L.lua_settop(st, 0)
        return name + ": " + msg
    L.lua_settop(st, 0)
    return None


def run(st, code, name, ret=False):
    for _d in ("build", "rules", "data"): code = code.replace("C:/KenshiModMap/" + _d + "/", KMM_ROOT.replace("\\", "/") + "/" + _d + "/")
    if L.luaL_loadstring(st, code.encode("utf-8")) or L.lua_pcall(st, 0, 1 if ret else 0, 0):
        msg = L.lua_tolstring(st, -1, None).decode("utf-8", "replace")
        L.lua_settop(st, 0)
        raise RuntimeError(name + ": " + msg)
    if ret:
        v = L.lua_tolstring(st, -1, None)
        L.lua_settop(st, 0)
        return v.decode("utf-8", "replace") if v else ""


read = lambda p: open(p, encoding="utf-8").read()  # noqa: E731
FAILS, PASSES = [], []

# ---- 1. syntax ---------------------------------------------------------------------------------------------
st = new_state()
for name, src in [("kmm_diplo.lua", read(MAIN)), ("kmm_diplo_line.lua", read(LINE)), ("kmm_diplo_data.lua", read(DATA))]:
    e = compile_only(st, src, name)
    (FAILS if e else PASSES).append(e or f"syntax {name}")
src_main = read(MAIN)
# economy map 3 (30.11): the one allowed call into the model, crediting the cats the player paid to the taker
src_main = re.sub(r"-- ECONOMY MAP 3:.*?\n  end\n", "", src_main, count=1, flags=re.S)
for bad in ("KMM_Conductor", "add_rel", "player_sign", "KMM_Outlaws", "KMM_Nemesis", "KMM_Stock"):
    (FAILS if bad in src_main else PASSES).append(f"no conductor model in kmm_diplo.lua: {bad}")

# ---- 2-5. engine stubs ---------------------------------------------------------------------------------------
STUBS = r'''
local real_open = io.open
io.open = function(p, m) p = tostring(p):gsub("^C:/KenshiModMap/logs/", "TMPDIR/"); return real_open(p, m) end
package.path = "C:/KenshiModMap/build/KMM_Diplo/scripts/?.lua;" .. package.path
KenshiLua = { log = function(s) LOGS = (LOGS or "") .. s .. "\n" end }
Events = { h = {} }
function Events.on(n, f) Events.h[n] = Events.h[n] or {}; table.insert(Events.h[n], f) end
function FIRE(n, ...) for _, f in ipairs(Events.h[n] or {}) do f(...) end end
CLOCK = 0; os.clock = function() return CLOCK end
DAYS = 100
MSGS, PCS, MONEY = {}, {}, 3000
FAIL_GETDATA, FAIL_INV = false, false
-- vanilla relations: REL[a][b], the core's factions FX[fid] (none - the faction is not in the world)
REL, FX = {}, {}
function SETREL(a, b, v) REL[a] = REL[a] or {}; REL[b] = REL[b] or {}; REL[a][b] = v; REL[b][a] = v end
local function fac(fid) return { sid = fid, relations = { getFactionRelation = function(_, o) return (REL[fid] or {})[o.sid] or 0 end } } end
function CH(id, fid, x, z, player)
  local ch = { id = id, fid = fid, x = x, z = z, items = {}, player = player }
  local inv = {
    getItem = function(_, gd) if (ch.items[gd.sid] or 0) > 0 then return { sid = gd.sid } end end,
    addItem = function(_, item, n) ch.items[item.sid] = (ch.items[item.sid] or 0) + (n or 1); return true end,
    removeItemAutoDestroy = function(_, it, n) ch.items[it.sid] = (ch.items[it.sid] or 0) - (n or 1); return true end,
  }
  ch.getInventory = function() if FAIL_INV then error("getInventory exploded") end; return inv end
  ch.isPlayerCharacter = function() return player end
  ch.getFaction = function() return { getData = function() return { stringID = ch.fid } end } end
  ch.getPosition = function() return { x = ch.x, y = 0, z = ch.z } end
  ch.getOwnerships = function() return { getMoney = function() return MONEY end } end
  ch.getCurrentTownLocation = function() return nil end
  return ch
end
function TOWNOBJ(sid, owner) return { getGameData = function() return { stringID = sid } end, getFaction = function() return { getData = function() return { stringID = owner } end } end } end
GW = {
  gamedata = { getData = function(_, sid, t) if FAIL_GETDATA then error("getData exploded") end; return { sid = sid, stringID = sid } end },
  theFactory = { createItem = function(_, gd) return { sid = gd.sid } end },
  showPlayerAMessage_withLog = function(_, t) MSGS[#MSGS + 1] = t end,
  factionMgr = { getFactionByStringID = function(_, fid) if FX[fid] then return fac(fid) end end },
  getTimeStamp_inGameHours = function() return { getTotalDays = function() return DAYS end } end,
}
function getGameWorld() return GW end
function getPlayerInterface() return { getAllPlayerCharacters = function() return PCS end,
  getOwnerships = function() error("PlayerInterface has no getOwnerships (not bound)") end } end
'''.replace("TMPDIR", TMP)

# test factions: P - the player; WEAK is weak and threatened by ENEMY; BIG is strong and hostile; FRIEND is friendly and at enmity with ENEMY
WORLD = r'''
local data = require("kmm_diplo_data")
TD = {}
for k, v in pairs(data) do TD[k] = v end
TD.player_faction = "P"
TD.factions = { WEAK = { name = "Weaklings", strength = 6, near = { { "ENEMY", 50000 } } }, BIG = { name = "Big Empire", strength = 400, near = {} },
  FRIEND = { name = "Friends", strength = 60, near = { { "ENEMY", 60000 } } }, POOR = { name = "Poor Folk", strength = 40, near = {} },
  ENEMY = { name = "Enemy", strength = 300, near = {} }, RICH = { name = "Rich Monks", strength = 100, near = {} } }
TD.town_owner = { T1 = "WEAK" }
for _, f in ipairs({ "P", "WEAK", "BIG", "FRIEND", "POOR", "ENEMY", "RICH" }) do FX[f] = true end
SETREL("WEAK", "P", 0); SETREL("WEAK", "ENEMY", -60); SETREL("BIG", "P", -70); SETREL("FRIEND", "P", 50); SETREL("FRIEND", "ENEMY", -70)
SETREL("P", "ENEMY", -80); SETREL("POOR", "P", 10); SETREL("RICH", "P", 0)
'''

TESTS = r'''
local R = {}
local function OK(name, cond, info) R[#R + 1] = (cond and "PASS " or "FAIL ") .. name .. (info and (" | " .. tostring(info)) or "") end
local Dm = KMM_Diplo
local W = TD.world
local function line_of(role, kind, outcome, twin)
  for sid, m in pairs(TD.lines) do
    if m.role == role and (not kind or m.kind == kind) and (not outcome or m.outcome == outcome) and (twin == nil or (not twin == not m.twin)) then return sid end
  end
end
local function vrel(a, b) return (REL[a] or {})[b] or 0 end
local function ev(fid, kind, extra)
  local ctx = { pf = "P", rel = vrel, alive = function(f) return FX[f] ~= nil end, factions = TD.factions, nchars = 3, money = 3000, asked = 0, jitter = 0 }
  for k, v in pairs(extra or {}) do ctx[k] = v end
  return Dm.evaluate(TD.params, fid, kind, ctx)
end
-- 0. no characters -> nothing
Dm._set_data({ params = {}, counter_kinds = {} })
for i = 1, 20 do CLOCK = CLOCK + 1; FIRE("GameWorld::charsUpdate") end
OK("no player chars: idle", not Dm.ready() and #Dm.queue() == 0 and next(Dm.disabled()) == nil, tostring(Dm.ready()))
Dm._set_data(TD)
-- 1. wave 3 data: closed kinds are not offered, relations - by the line's effect
local kinds, dead_lines = {}, 0
for _, m in pairs(TD.lines) do if m.kind then kinds[m.kind] = true end end
OK("data: closed kinds absent from Lua map", not kinds.fealty and not kinds.submission and not kinds.renounce and not kinds.liege_tribute and not kinds.vassal_tribute)
OK("data: faction data and town owners", TD.factions and next(TD.factions) and TD.town_owner and TD.duel and TD.duel.prospectors)
-- 2. interest evaluation
local o, U, why = ev("WEAK", "nonaggression"); OK("weak+threatened accepts non-aggression", o == "accept", string.format("%s U=%.2f %s", o, U, why))
o, U, why = ev("WEAK", "tribute"); OK("weak pays tribute to stronger player", o == "accept", string.format("%s U=%.2f %s", o, U, why))
o, U, why = ev("BIG", "nonaggression"); OK("big hostile power refuses peace", o == "refuse", string.format("%s U=%.2f %s", o, U, why))
o, U, why = ev("BIG", "tribute"); OK("big power refuses tribute", o == "refuse", string.format("%s U=%.2f %s", o, U, why))
o, U, why = ev("FRIEND", "alliance"); OK("friend with common enemy → alliance", o == "accept", string.format("%s U=%.2f %s", o, U, why))
o, U, why = ev("ENEMY", "alliance"); OK("enemy refuses alliance", o == "refuse", string.format("%s U=%.2f %s", o, U, why))
o, U, why = ev("POOR", "trade", { money = 30000 }); OK("rich player → trade", o == "accept", string.format("%s U=%.2f %s", o, U, why))
local o2, U2 = ev("RICH", "trade", { money = 0 }); OK("poor player, neutral faction → no free trade", o2 ~= "accept", string.format("%s U=%.2f", o2, U2))
OK("counter is a priced middle ground", (function() for _, f in ipairs({ "RICH", "POOR", "FRIEND", "WEAK" }) do for _, k in ipairs({ "trade", "nonaggression", "alliance" }) do
  for _, m in ipairs({ 0, 3000, 10000 }) do local x = ev(f, k, { money = m }); if x == "counter_s" or x == "counter_l" then return true end end end end end)())
local _, Ua = ev("WEAK", "nonaggression"); local _, Ub = ev("WEAK", "nonaggression", { asked = 2 }); OK("pestering lowers interest", Ub < Ua, string.format("%.2f → %.2f", Ua, Ub))
SETREL("BIG", "P", 80); local ob = ev("BIG", "nonaggression"); SETREL("BIG", "P", -70)
OK("vanilla relation decides: friendly big power accepts peace", ob == "accept", ob)
o = ev("GHOST", "trade"); OK("unknown faction → refuse", o == "refuse")
FX.RICH = nil; o = ev("RICH", "trade", { money = 30000 }); FX.RICH = true; OK("faction gone from the world → refuse", o == "refuse")
o = ev("WEAK", "fealty"); OK("closed kind → refuse", o == "refuse")
-- 3. runtime: lazy start, printing, a token conversation (the interception is not live yet)
local pc = CH("pc1", "P", 0, 0, true); PCS = { pc, CH("pc2", "P", 9000, 0, true), CH("pc3", "P", 9000, 0, true) }
local npc = CH("envoy1", "WEAK", 100, 0, false)
for i = 1, 10 do CLOCK = CLOCK + 1; FIRE("GameWorld::charsUpdate") end
OK("lazy start after chars appear", Dm.ready())
OK("seal given once", (pc.items[TD.items.seal] or 0) == 1)
local DLG = { me = npc, getSpeaker = function() return pc end }
local function LN(sid) return { getStringID = function() return sid end } end
local rel0 = vrel("WEAK", "P")
Dm.on_line(DLG, LN(line_of("open")))
Dm.on_line(DLG, LN(line_of("propose", "nonaggression")))
OK("propose → accept token", (pc.items[TD.items.accept] or 0) == 1)
Dm.on_line(DLG, LN(line_of("commit", "nonaggression", "accept", false)))
OK("commit removes token, queues", (pc.items[TD.items.accept] or 0) == 0 and #Dm.queue() == 1)
CLOCK = CLOCK + 2; FIRE("GameWorld::charsUpdate")
OK("accept → message, relations untouched by Lua (data effect does it)", #Dm.queue() == 0 and (MSGS[#MSGS] or ""):find("agreed to the non%-aggression pact") and vrel("WEAK", "P") == rel0, MSGS[#MSGS])
local big = CH("envoy2", "BIG", 50, 0, false)
local DLG2 = { me = big, getSpeaker = function() return pc end }
Dm.on_line(DLG2, LN(line_of("open"))); Dm.on_line(DLG2, LN(line_of("propose", "tribute")))
OK("big → refuse token", (pc.items[TD.items.refuse] or 0) == 1)
Dm.on_line(DLG2, LN(line_of("commit", "tribute", "refuse", false))); CLOCK = CLOCK + 2; FIRE("GameWorld::charsUpdate")
local d0 = Dm.stats().decisions
Dm.on_line(DLG2, LN(line_of("open"))); Dm.on_line(DLG2, LN(line_of("propose", "tribute")))
OK("refusal remembered: asked again in cooldown → decision logged", Dm.stats().decisions == d0 + 1 and Dm.stats().by_outcome.refuse == 1)
Dm.on_line(DLG2, LN(line_of("close")))
OK("close removes tokens", (pc.items[TD.items.refuse] or 0) <= 0)
-- 3b. an API error -> only the dialogue is disabled, the tick works, the reason in debug.log
FAIL_INV = true
Dm.on_line(DLG, LN(line_of("open")))
OK("API error disables only 'dialogue'", Dm.disabled().dialogue == true and not Dm.disabled().apply and not Dm.disabled().tick)
FAIL_INV = false
CLOCK = CLOCK + 6; FIRE("GameWorld::charsUpdate")
OK("tick keeps running after dialogue failure", not Dm.disabled().tick and not Dm.disabled().world)
local f = io.open("C:/KenshiModMap/logs/debug.log", "r"); local dl = f and f:read("*a") or ""; if f then f:close() end
OK("reason in debug.log", dl:find("dialogue disabled until restart: .-getInventory exploded") ~= nil or dl:find("dialogue failed, retry") ~= nil)
Dm.disabled().dialogue = nil
-- 4. S4: interception and the player's town
OK("hook registered", Dm.hook().on and Events.h["Dialogue::_checkCondition"] ~= nil)
local HOOK = Events.h["Dialogue::_checkCondition"][1]
local function Q(code) return HOOK(nil, W.cond, 0, W.base + W.codes[code], nil, nil, false) end
OK("vanilla condition untouched", HOOK(nil, 2, 2, 100) == nil and HOOK(nil, W.cond, 0, 5) == nil and HOOK(nil, W.cond, 0, W.base + 500) == nil)
TOWN = TOWNOBJ("T1", "BIG")
pc.getCurrentTownLocation = function() return TOWN end
CLOCK = CLOCK + 5; FIRE("GameWorld::charsUpdate")
OK("owner hostile (vanilla relation) + captured (engine owner != data owner)", Q("owner_hostile") == true and Q("owner_captured") == true,
   (function() local t = {}; for k in pairs(Dm.disabled()) do t[#t + 1] = k end; return table.concat(t, ",") .. " | " .. (LOGS or ""):sub(-400) end)())
TOWN = TOWNOBJ("T1", "WEAK"); CLOCK = CLOCK + 5; FIRE("GameWorld::charsUpdate")
OK("own owner, neutral: flags off", Q("owner_hostile") == false and Q("owner_captured") == false)
TOWN = nil; CLOCK = CLOCK + 5; FIRE("GameWorld::charsUpdate")
OK("outside towns: town flags off", Q("owner_hostile") == false and Q("owner_captured") == false)
OK("dead world codes stay off", not Q("town_hungry") and not Q("town_siege") and not Q("player_title") and not Q("rival_here"))
OK("cond mode on (hook seen)", Dm.cond_mode())
local t0 = Dm.stats().tokens
Dm.on_line(DLG, LN(line_of("open")))
Dm.on_line(DLG, LN(line_of("propose", "nonaggression")))
local any = Q("dec_accept") or Q("dec_refuse") or Q("dec_counter_s") or Q("dec_counter_l")
OK("propose: decision by condition, no token", any and Dm.stats().tokens == t0, Dm.stats().tokens - t0)
Dm.on_line(DLG, LN(line_of("commit", "nonaggression", "accept", true)))
OK("commit (twin) queues and clears decision", #Dm.queue() >= 1 and not Q("dec_accept") and not Q("dec_refuse"))
CLOCK = CLOCK + 2; FIRE("GameWorld::charsUpdate")
Dm.on_line(DLG, LN(line_of("open"))); Dm.on_line(DLG, LN(line_of("propose", "trade"))); Dm.on_line(DLG, LN(line_of("deferred", "trade")))
OK("deferred after cond reply → tokens again", not Dm.cond_mode() and Dm.hook().fail == 1)
Dm.on_line(DLG, LN(line_of("open"))); Dm.on_line(DLG, LN(line_of("propose", "trade")))
OK("token mode gives token again", Dm.stats().tokens > t0)
Dm.on_line(DLG, LN(line_of("close")))
Dm.hook().fail = 0
-- player money: through a character; a dead one is skipped; the platoon - a fallback path
do
  local sp, sm = PCS, MONEY
  local dead = CH("pcd", "P", 0, 0, true); dead.isDead = function() return true end
  local alive = CH("pca", "P", 0, 0, true); MONEY = 4321
  PCS = { dead, alive }
  OK("money: Character:getOwnerships of a live player char", Dm._money() == 4321, Dm._money())
  local plat = CH("pcp", "P", 0, 0, true); plat.getOwnerships = function() error("no ownerships") end
  plat.getPlatoon = function() return { me = { getOwnerships = function() return { getMoney = function() return 777 end } end } } end
  PCS = { plat }
  OK("money: platoon ownerships fallback", Dm._money() == 777, Dm._money())
  PCS = {}
  OK("money: no player chars → 0", Dm._money() == 0)
  PCS, MONEY = sp, sm
end
-- world markers in debug.log (session_report reads debug.log)
local df = io.open("C:/KenshiModMap/logs/debug.log", "r"); local DL = df and df:read("*a") or ""; if df then df:close() end
OK("debug.log: DIPLO_WORLD / hook live / asked / stats", DL:find("DIPLO_WORLD town=T1 owner=BIG flags=owner_hostile,owner_captured", 1, true)
   and DL:find("DIPLO_COND hook live", 1, true) and DL:find("DIPLO_COND asked owner_hostile", 1, true) and DL:find("DIPLO_COND stats: calls=", 1, true), #DL)
-- 5. X3: duel
local HN = 0
local function FIGHTER(id, fid, x, z, player, skill)
  local c = CH(id, fid, x, z, player)
  HN = HN + 1; local h = "H" .. HN
  c.skill, c.dead, c.down, c.cleared, c.conv, c.lists, c.rethink = skill or 30, false, false, {}, {}, {}, 0
  c.hd = { toString = function() return h end, isValid = function() return not c.gone end, getCharacter = function() return c end }
  c.getHandle = function() if c.gone then error("dangling character") end; return c.hd end
  c.reThinkCurrentAIAction = function() c.rethink = c.rethink + 1 end
  c.isDead = function() if c.gone then error("dangling character") end; return c.dead end
  c.isDown = function() return c.down end
  c.isUnconcious = function() return false end
  c.getStats = function() return { getOverallSkillLevel_0_100 = function() return c.skill end } end
  c.getName = function() return id end
  c.clearTempEnemyStatus = function(_, other) c.cleared[#c.cleared + 1] = other.id end
  c.dialogue = { addConversation = function(_, gd, e) c.conv[#c.conv + 1] = tostring(gd.sid) .. "@" .. tostring(e)
                   c.lists[e] = c.lists[e] or { conversationChoices = {} }; table.insert(c.lists[e].conversationChoices, { data = gd }) end,
                 getConversationList = function(_, e) return c.lists[e] end }
  return c
end
local fpc = FIGHTER("pc1", "P", 0, 0, true, 40)
local fpc2 = FIGHTER("pc2", "P", 5000, 0, true, 20)
PCS = { fpc, fpc2 }
fpc.getCurrentTownLocation = function() return TOWN end
local TPL = TD.duel.prospectors[1] or "TPL1"
local RF = TD.duel.rival_factions[1]
local boss = FIGHTER("Grit", "WEAK", 300, 0, false, 55)
local mate = FIGHTER("Grit's mate", "WEAK", 320, 0, false, 30)
boss.getPlatoon = function() return { me = { getPlatoonStringID = function() return "pk3" end } } end
local coward = FIGHTER("Mole", "ENEMY", 200, 0, false, 10)
local hero = FIGHTER("Vera", "FRIEND", 500, 0, false, 35)
local far = FIGHTER("Far Away", "POOR", 90000, 0, false, 30)
local trader = FIGHTER("Trader Bob", "POOR", 700, 0, false, 30)
local other = FIGHTER("Not a prospector", "POOR", 750, 0, false, 30)
local function PL(ch) return { getSquadLeader = function() return ch end } end
SNAP = {
  { fid = "WEAK", pkey = "pk3", tsid = TPL, x = 300, z = 0, dead = false, pl = PL(boss), ch = boss },
  { fid = "WEAK", pkey = "pk3", tsid = TPL, x = 320, z = 0, dead = false, pl = PL(boss), ch = mate },
  { fid = "ENEMY", pkey = "pk8", tsid = TPL, x = 200, z = 0, dead = false, pl = PL(coward), ch = coward },
  { fid = "FRIEND", pkey = "pk7", tsid = TPL, x = 500, z = 0, dead = false, pl = PL(hero), ch = hero },
  { fid = "POOR", pkey = "pk2", tsid = TPL, x = 90000, z = 0, dead = false, pl = PL(far), ch = far },
  { fid = "POOR", pkey = "pk4", tsid = TPL, trader = true, x = 700, z = 0, dead = false, pl = PL(trader), ch = trader },
  { fid = "POOR", pkey = "pk6", tsid = "NOT_A_PROSPECTOR", x = 750, z = 0, dead = false, pl = PL(other), ch = other } }
KMM_Gov = { run = function(_, fn, ...) return fn(...) end, snapshot = function()
  local bp = {}; for _, r in ipairs(SNAP) do bp[r.pkey] = bp[r.pkey] or {}; table.insert(bp[r.pkey], r) end
  return { list = SNAP, by_pkey = bp } end }
local function T(n) for _ = 1, n do CLOCK = CLOCK + 1; FIRE("GameWorld::charsUpdate") end end
T(5); T(5)
local ev1 = tostring(W.duel_dialogue) .. "@" .. tostring((W.duel_events or { 1 })[1])
local function nd(c) local n = 0; for _, x in ipairs(c.conv) do if x == ev1 then n = n + 1 end end; return n end
OK("offer: prospector leaders near (once each)", nd(boss) == 1 and nd(coward) == 1 and nd(hero) == 1 and #far.conv == 0, table.concat({ nd(boss), nd(coward), nd(hero), #far.conv }, ","))
OK("offer: no traders, no other templates", #trader.conv == 0 and #other.conv == 0)
OK("duel_open on, answers off", Q("duel_open") == true and Q("duel_accept") == false and Q("duel_refuse") == false)
FIRE("PlayerInterface::loadFromSerialise"); T(5)
OK("save load: no duplicate addConversation", nd(boss) == 1 and nd(hero) == 1 and (LOGS or ""):find("DUEL offer kept: Grit already has it", 1, true))
local function TALK(n, role) for sid, m in pairs(TD.lines) do if m.role == role then Dm.on_line({ me = n, getSpeaker = function() return fpc end }, LN(sid)); return end end end
TALK(coward, "duel_ask")
OK("coward (much weaker) refuses", Q("duel_refuse") == true and Q("duel_accept") == false)
TALK(coward, "duel_refused")
OK("refusal clears answer codes", Q("duel_refuse") == false and Dm.duel() == nil)
TOWN = TOWNOBJ("T1", "WEAK")
TALK(hero, "duel_ask")
OK("in town: leader refuses", Q("duel_refuse") == true and (LOGS or ""):find("refuse, in town", 1, true)); TALK(hero, "duel_refused")
TOWN = nil
TALK(boss, "duel_ask")
OK("strong boss accepts", Q("duel_accept") == true)
TALK(boss, "duel_start")
local d = Dm.duel()
OK("duel started (faction, diff, handles, squad key)", d and d.fid == "WEAK" and d.diff == 15 and d.hn == boss.hd and d.hp == fpc.hd and d.pk == "pk3")
T(5)
OK("duel_open off while fighting", Q("duel_open") == false)
boss.down = true; T(1)
OK("win: temp enemy cleared both ways for the whole squad, duel closed", #boss.cleared == 2 and #mate.cleared == 2 and fpc.cleared[1] == "Grit" and Dm.duel() == nil
   and boss.rethink == 1 and mate.rethink == 1)
OK("win: player message", (MSGS[#MSGS] or ""):find("better fighter", 1, true), MSGS[#MSGS])
boss.down = false; T(5)
OK("duel_open again after the duel", Q("duel_open") == true)
TALK(boss, "duel_ask")
OK("cooldown: same leader refuses next time", Q("duel_refuse") == true); TALK(boss, "duel_refused")
DAYS = DAYS + 10
TALK(boss, "duel_ask"); OK("cooldown ends with engine days", Q("duel_accept") == true); TALK(boss, "duel_refused")
TALK(hero, "duel_ask"); TALK(hero, "duel_start")
fpc.down = true; T(1)
OK("loss: hostility kept during loot window", #hero.cleared == 0 and Dm.duel() ~= nil and (MSGS[#MSGS] or ""):find("purse emptied", 1, true))
T(TD.params.duel_loot_s + 2)
OK("loss: hostility cleared after loot window", #hero.cleared == 2 and Dm.duel() == nil)
fpc.down = false
DAYS = DAYS + 10
TALK(hero, "duel_ask"); TALK(hero, "duel_start")
T(TD.params.duel_timeout_s + 2)
OK("timeout: duel void", Dm.duel() == nil and Dm.duel_stats().void == 1)
DAYS = DAYS + 10
TALK(boss, "duel_ask"); TALK(boss, "duel_start")
boss.gone = true; T(1); boss.gone = false
OK("dangling leader: duel void, step alive", Dm.duel() == nil and not Dm.disabled().duel_step and Dm.duel_stats().void == 2)
DAYS = DAYS + 10
TALK(hero, "duel_ask"); TALK(hero, "duel_start")
OK("duel on before save load", Dm.duel() ~= nil)
hero.gone = true; fpc.gone = true
FIRE("PlayerInterface::loadFromSerialise"); T(2)
hero.gone = false; fpc.gone = false
OK("save load drops duel, no dangling access", Dm.duel() == nil and not Dm.disabled().duel_step)
-- an interception error -> only it is disabled, tokens
local bad = setmetatable({}, { __index = function() error("hook exploded") end })
local save = Dm.hook().asked; Dm.hook().asked = bad
HOOK(nil, W.cond, 0, W.base + W.codes.owner_hostile)
Dm.hook().asked = save
OK("hook error disables only 'cond' → tokens", Dm.disabled().cond == true and not Dm.cond_mode() and not Dm.disabled().tick)
local Lg = LOGS or ""
OK("markers: DUEL offer / ask / start / end / clear", Lg:find("DUEL offer added: Grit", 1, true) and Lg:find("DUEL ask Mole: diff -30 -> refuse, coward", 1, true)
   and Lg:find("DUEL start: Grit (faction WEAK)", 1, true) and Lg:find("DUEL end: Grit -> won", 1, true) and Lg:find("DUEL clear: temp enemy status cleared", 1, true))
local st = Dm.stats()
R[#R + 1] = string.format("INFO decisions=%d applied=%d tokens=%d", st.decisions, st.applied, st.tokens)
return table.concat(R, "\n")
'''

PERF = r'''
local Dm = KMM_Diplo
local W = TD.world
local N = 0
for i = 1, 200000 do if Dm._check(nil, (i % 3 == 0) and W.cond or 23, 0, (i % 2 == 0) and (W.base + 1) or 1) ~= nil then N = N + 1 end end
return tostring(N)
'''

# real config: the starting relations of rules/conductor.json as vanilla, the distribution of answers - not "always yes/no"
REAL = r'''
local data = require("kmm_diplo_data")
local cnt, kinds = {}, { "nonaggression", "trade", "alliance", "tribute" }
for _, k in ipairs(kinds) do cnt[k] = { accept = 0, counter_s = 0, counter_l = 0, refuse = 0 } end
local pf = data.player_faction
local function rel(a, b) return ((RREL[a] or {})[b]) or 0 end
for fid in pairs(data.factions) do
  for _, k in ipairs(kinds) do
    local o = KMM_Diplo.evaluate(data.params, fid, k, { pf = pf, rel = rel, alive = function() return true end, factions = data.factions, nchars = 4, money = 2000, asked = 0, jitter = 0 })
    cnt[k][o] = cnt[k][o] + 1
  end
end
local out = {}
for _, k in ipairs(kinds) do local c = cnt[k]; out[#out + 1] = string.format("%s: accept %d, counter %d/%d, refuse %d", k, c.accept, c.counter_s, c.counter_l, c.refuse) end
return table.concat(out, ";")
'''


def lua_lit(v):
    if isinstance(v, dict):
        return "{" + ", ".join("[%s] = %s" % (lua_lit(k), lua_lit(x)) for k, x in v.items()) + "}"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return repr(v)
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


cj = __import__("sys").path.insert(0, (KMM_ROOT + r"\tools\build")) or __import__("conductor_data").load()
RREL = {fid: dict(f.get("rel") or {}) for fid, f in cj["factions"].items()}
for a, d in list(RREL.items()):
    for b, v in d.items():
        RREL.setdefault(b, {})[a] = v

st = new_state()
try:
    run(st, STUBS, "stubs")
    run(st, read(MAIN), "kmm_diplo.lua")
    run(st, WORLD, "world")
    out = run(st, TESTS, "tests", ret=True)
    t = time.perf_counter()
    n = run(st, PERF, "perf", ret=True)
    dt = time.perf_counter() - t
    out += "\n" + ("PASS" if dt < 1.0 else "FAIL") + f" hot path: 200k checks in {dt * 1000:.0f} ms (answered {n})"
    run(st, "RREL = " + lua_lit(RREL), "real rel")
    real = run(st, REAL, "real config", ret=True).split(";")
    print("start-of-world answers to a 4-character player band (all factions, start relations as vanilla):")
    for ln in real:
        print("  ", ln)
    nums = {ln.split(":")[0]: [int(x) for x in re.findall(r"\d+", ln)] for ln in real}
    vary = 0 < nums["nonaggression"][0] < sum(nums["nonaggression"]) and nums["alliance"][0] < sum(nums["alliance"]) // 2
    out += "\n" + ("PASS" if vary else "FAIL") + " real config: answers vary by faction (not a fixed script)"
except RuntimeError as e:
    out = "FAIL runtime: " + str(e)
for ln in out.splitlines():
    (FAILS if ln.startswith("FAIL") else PASSES).append(ln)
for p in PASSES:
    print("PASS" if not p.startswith(("PASS", "INFO")) else "", p)
for f_ in FAILS:
    print("FAIL", f_)
print(f"\n{len([p for p in PASSES if not p.startswith('INFO')])} passed, {len(FAILS)} failed; logs in {TMP}")
sys.exit(1 if FAILS else 0)
