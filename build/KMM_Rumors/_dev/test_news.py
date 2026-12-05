"""Offline test KMM_Rumors NEWS: rumours delayed by distance, big events faster, heralds (Traces travellers) bring news at once,
near-first order, backward compatibility of the told list. python -I -X utf8 build/KMM_Rumors/_dev/test_news.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, glob, os, re, sys, tempfile  # noqa: E401,F401

B = (KMM_ROOT + r"\build")
TMP = tempfile.mkdtemp(prefix="kmm_news_").replace("\\", "/")
L, st = _lh.open_lua()
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261113)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor\scripts\init\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Rumors\scripts\init\KMM_Rumors.lua", encoding="utf-8").read(), "KMM_Rumors.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C, R = KMM_Conductor, KMM_Rumors
local hs = Events.h["GameWorld::charsUpdate"]; Events.h["GameWorld::charsUpdate"] = { hs[#hs] }   -- Rumors tick only: the conductor does not breed its own events
C.reset()
C.war_backed = nil   -- events here carry no mark in the save; the war news gate is checked in test_q5_relsync
R.CFG.SMALLTALK_ON = false   -- B1 V4 town small talk is checked by test_visibility.py; here only rumours
local TI = C.cfg().town_info
local function dist(a, b) return math.sqrt((a.x - b.x) ^ 2 + (a.z - b.z) ^ 2) end
-- the player stands in town A; B is near (<12k, but >0), F is far (>100k)
local A, Bn, Fr
local sids = {}; for sid in pairs(TI) do sids[#sids + 1] = sid end; table.sort(sids)   -- deterministic: town A that has a neighbour at 3-12k and a far one >110k
for _, sa in ipairs(sids) do
  local IA = TI[sa]
  if IA.x and IA.kind == "city" then
    local a0, b0, f0 = { sid = sa, x = IA.x, z = IA.z }, nil, nil
    for _, sid in ipairs(sids) do
      local I = TI[sid]
      if I.x and sid ~= sa then
        local d = dist(a0, I)
        if not b0 and d > 3000 and d < 12000 then b0 = { sid = sid, x = I.x, z = I.z, d = d } end
        if not f0 and d > 110000 then f0 = { sid = sid, x = I.x, z = I.z, d = d } end
      end
    end
    if b0 and f0 then A, Bn, Fr = a0, b0, f0; break end
  end
end
check(A and Bn and Fr, "towns picked")
local talk_owner
for fid, f in pairs(C.state().F) do if f.alive and not f.player then talk_owner = fid; break end end
local owner_opts = R.fn.small(nil, nil, nil, { getFaction = function() return FAC(talk_owner) end })
local owner_option = false
for _, opt in ipairs(owner_opts) do if opt[1] == "owner" then owner_option = true end end
check(owner_option, "smalltalk can name the live town owner without a town SID")
SAID = {}
local town = { getName = function() return "TownA" end }
local pc = MKCH("PC1", "player", A.x, A.z, { player = true })
local npc = MKCH("Barman", "x", A.x + 100, A.z, {})
npc.data = { name = "barman" }
function npc:say(t) SAID[#SAID + 1] = t end
function pc:getCurrentTownLocation() return town end
function npc:getCurrentTownLocation() return town end
PCS = { pc }; CHARS = { pc, npc }

local function reset_state() R.told, R.townLastHour, R.heard, R.lastHours, R.forms = {}, {}, {}, nil, {}; SAID = {} end   -- forms: yearly form accounting, own for each scenario
local function setevents(list)
  local S = C.state(); S.events = {}
  for i, e in ipairs(list) do e.id = i; S.events[#S.events + 1] = e end
  R.lastCheck = -1e9
end
local function tick() CLOCK = CLOCK + 100; R.lastCheck = -1e9; FIRE("GameWorld::charsUpdate", {}) end
local function at(day) DAYV = day end

-- 0. parameters / calibration
local dnear = R.news.delay({ type = "raid" }, Bn.x, Bn.z, A.x, A.z)
local dfar, dd = R.news.delay({ type = "raid" }, Fr.x, Fr.z, A.x, A.z)
local dbig = R.news.delay({ type = "faction_split" }, Fr.x, Fr.z, A.x, A.z)
check(dnear > 0 and dnear < 1, "neighbour < 1 day: " .. dnear)
check(dfar > 5 and dfar <= R.CFG.NEWS_MAX_DAYS, "far one 5..7 days: " .. dfar)
check(dbig < dfar, "big one is faster")
check(R.news.delay({ type = "raid" }, A.x, A.z, A.x, A.z) == 0, "own town 0 days")
local dnc = R.news.delay({ type = "raid" }, nil, nil, A.x, A.z)
check(dnc == R.CFG.NEWS_NOCOORD_DAYS, "no coordinates: common delay")

-- 1. a near one is available at once (the same day as the event, plus a delay in hours), a far one is not
reset_state()
setevents({ { type = "raid", day = 10, town_sid = A.sid, a = nil, b = nil, attacker = "Raiders", defender = "Folk", town_name = "Here" },
            { type = "raid", day = 10, town_sid = Fr.sid, attacker = "FarRaiders", defender = "FarFolk", town_name = "Faraway" } })
at(10.0); tick()
check(#SAID == 1 and SAID[1]:find("Raiders", 1, true), "near one told at once: " .. tostring(SAID[1]))
at(10.0 + 2.5); R.townLastHour = {}; tick()    -- the far one is still on the way (2.5 days < 7)
check(#SAID == 1, "far one has not arrived after 2.5 days")
at(10.0 + dfar - 0.2); R.townLastHour = {}; tick()
check(#SAID == 1, "far one has not arrived 0.2 days before due")
at(10.0 + dfar + 0.05); R.townLastHour = {}; tick()
check(#SAID == 2, "far one arrived after ~" .. dfar .. " days")

-- 2. a big event travels faster than an ordinary one over the same distance
reset_state()
setevents({ { type = "faction_split", day = 20, town_sid = Fr.sid, attacker = "Dead", defender = "", town_name = "Faraway" } })
at(20 + dbig - 0.1); tick(); check(#SAID == 0, "big one: early")
at(20 + dbig + 0.05); tick(); check(#SAID == 1 and dbig < dfar, "big one: arrived before the ceiling")

-- 3. herald: a traveller near the player from a far town -> news at once
reset_state()
setevents({ { type = "raid", day = 30, town_sid = Fr.sid, attacker = "FarRaiders", defender = "FarFolk", town_name = "Faraway" } })
at(30.05); tick(); check(#SAID == 0, "without a herald the far one is silent")
TRAV = { { kind = "refugees", fid = "x", from = Fr.sid, to = A.sid, sx = Fr.x, sz = Fr.z, lx = A.x + 500, lz = A.z } }
rawset(_G, "KMM_Traces", { travelers = function() return TRAV end })
R.townLastHour = {}; tick()
check(#SAID == 1 and SAID[1]:find("FarRaiders", 1, true), "herald brought the far news at once: " .. tostring(SAID[1]))
check(SAID[1]:find("Newcomers", 1, true), "with the travellers mark")
check(R.heard["1"], "heard is marked")
-- a herald far from the player does not count
reset_state()
setevents({ { type = "raid", day = 40, town_sid = Fr.sid, attacker = "FarRaiders", defender = "FarFolk", town_name = "Faraway" } })
TRAV[1].lx = A.x + 50000
at(40.05); tick(); check(#SAID == 0 and not next(R.heard), "a far traveller is not a herald")
-- a herald from another region does not bring news not about his place
TRAV[1].lx = A.x + 500; TRAV[1].from = A.sid; TRAV[1].sx = A.x; TRAV[1].sz = A.z
tick(); check(#SAID == 0, "a traveller from a neighbouring place does not know far news")
-- a broken Traces does not drop the module
rawset(_G, "KMM_Traces", { travelers = function() error("boom") end })
tick(); check(not R.disabled, "a travelers error does not disable the module")
rawset(_G, "KMM_Traces", nil)

-- 4. order: near before far (both already available)
reset_state()
setevents({ { type = "raid", day = 50, town_sid = Fr.sid, attacker = "FarRaiders", defender = "FarFolk", town_name = "Faraway" },
            { type = "raid", day = 50, town_sid = Bn.sid, attacker = "NearRaiders", defender = "NearFolk", town_name = "Nearby" } })
at(50 + 8); tick()
check(#SAID == 1 and SAID[1]:find("Near", 1, true), "near one first: " .. tostring(SAID[1]))
R.townLastHour = {}; tick()
check(#SAID == 2 and SAID[2]:find("Far", 1, true), "then the far one")

-- 5. save: heard is written as separate "@id" lines; the old format is read; repeated load
reset_state()
R.told["1|TownA"] = true; R.heard["2"] = true   -- the id is in the conductor journal (section 4): saving prunes only the vanished
-- review 2 R2: the lists live in the conductor state (C.state().ext.rumors), the old sdata key is emptied
R.fn.bind()
local gd = { sdata = {} }
FIRE("PlayerInterface::serialise", nil, gd)
local ER = (C.state().ext or {}).rumors or {}
check(ER.told == R.told and ER.heard == R.heard and ER.told["1|TownA"] and ER.heard["2"], "saved in the conductor state")
check(gd.sdata.kmm_rumors_told == "", "old sdata key is empty")
FIRE("PlayerInterface::loadFromSerialise", nil, gd)
R.fn.bind()
check(R.told["1|TownA"] and R.heard["2"] and C.state().ext.rumors.told == R.told, "restored from the conductor state")
C.state().ext.rumors.heard = { [1234567] = true }; R.boundS = nil   -- review 3 N3: a number key of an earlier build
R.fn.bind()
check(R.heard["1234567"] and R.heard[1234567] == nil, "heard: one kind of key (string)")
local gd2 = { sdata = { kmm_rumors_told = "1|TownA\n2|TownB" } }      -- an old save without heard and without ext.rumors
FIRE("PlayerInterface::loadFromSerialise", nil, gd2)
check(R.fn.bind() == "moved", "old save: the list moves to the conductor state")
check(R.told["1|TownA"] and R.told["2|TownB"] and next(R.heard) == nil and C.state().ext.rumors.told == R.told, "old save is read")
check(not R.told["@2"], "heard did not get into told")
R.fn.bind(); C.state().ext.rumors = nil
FIRE("PlayerInterface::serialise", nil, gd2)
check(C.state().ext.rumors and C.state().ext.rumors.told == R.told, "ext.rumors restored at the save")

-- 6. T-010 (20): capture news vs Reactive World towns
reset_state(); R.capSkip = nil; R.vstat.cap_skip = 0
local fids = {}; for fid, f in pairs(C.state().F) do if f.alive and not f.player then fids[#fids + 1] = fid end end; table.sort(fids)
local FA, FB = fids[1], fids[2]
-- 6a. KMM_Native active, town has no LINKN variant (Reactive World town): capture news is suppressed
rawset(_G, "KMM_Native", { available = true, ws_set = function() return true end, ws_clear = function() end, ws_clear_all = function() end })
C.ws_reset()
C.ws_inject({ v = 1, own = 1, F = { FA }, W = { "900001-KMM_Elite.mod" }, N = {}, T = { [Bn.sid] = { { o = 1, c = { 1, 1 } } } } })
C.advance(60)
-- A.sid is NOT in LUT.T (simulates Reactive World town) -> capture news suppressed
setevents({ { type = "town_captured", day = 60, town_sid = A.sid, town_name = "RWTown", a = FA, b = FB, attacker = "AttA", defender = "DefB" } })
at(60.05); tick()
check(#SAID == 0 and (R.vstat.cap_skip or 0) == 1, "RW town without LINKN variant: capture news suppressed (said=" .. #SAID .. " skip=" .. tostring(R.vstat.cap_skip) .. ")")
-- 6b. Bn.sid IS in LUT.T and LINKN applied it -> capture news IS told
for fid, f in pairs(C.state().F) do f.towns[Bn.sid] = nil end
C.state().F[FA].towns[Bn.sid] = true
C.advance(61)
check(C.ws_applied()[Bn.sid] == FA, "LINKN applied variant for Bn.sid")
reset_state(); R.capSkip = nil
setevents({ { type = "town_captured", day = 61, town_sid = Bn.sid, town_name = "LinknTown", a = FA, b = FB, attacker = "AttA", defender = "DefB" } })
at(62.0); tick()
check(#SAID == 1 and SAID[1]:find("AttA", 1, true), "LINKN-applied capture IS told: " .. tostring(SAID[1]))
-- 6c. CORESYNC engine owner confirms RW town capture -> told; contradicts -> suppressed
C.coresync().town_owner = { [A.sid] = FA }
reset_state(); R.capSkip = nil
setevents({ { type = "town_captured", day = 63, town_sid = A.sid, town_name = "RWTown", a = FA, b = FB, attacker = "AttA", defender = "DefB" } })
at(63.05); tick()
check(#SAID == 1 and SAID[1]:find("AttA", 1, true), "engine myTowns confirms RW town capture -> told")
C.coresync().town_owner = { [A.sid] = FB }
reset_state(); R.capSkip = nil
setevents({ { type = "town_captured", day = 64, town_sid = A.sid, town_name = "RWTown", a = FA, b = FB, attacker = "AttA", defender = "DefB" } })
at(64.05); tick()
check(#SAID == 0, "engine myTowns contradicts capture -> suppressed")
rawset(_G, "KMM_Native", nil); C.ws_reset(); C.coresync().town_owner = {}

-- 7. 02.12 Traces news: road_wait, road_escort, assassin_* are told, with faction and place filled; an assassin line never names a target
for _, ty in ipairs({ "road_wait", "road_escort", "assassin_avenge", "assassin_bounty", "assassin_rival" }) do
  check(R.fn.tellable({ type = ty, a = FA }) == true, "tellable " .. ty)
end
local nfilled = 0
for i = 1, 40 do
  R.forms = {}
  local s1 = R.fn.compose({ type = "road_wait", town = "WaitTown", att = "AttA", def = "", a = FA, id = "w" .. i }, 0, 1000, "n", 1, "default", 10 + i * 10)
  if s1 then nfilled = nfilled + 1; check(s1:find("AttA", 1, true) and not s1:find("%%"), "road_wait line filled: " .. s1) end
  local s2 = R.fn.compose({ type = "assassin_avenge", town = "", att = "AttA", def = "", leader = "VictimName", a = FA, id = "x" .. i }, 0, 1000, "n", 1, "default", 10 + i * 10)
  if s2 then check(s2:find("AttA", 1, true) and not s2:find("VictimName", 1, true) and not s2:find("%%"), "assassin line safe: " .. s2) end
end
check(nfilled > 0, "road_wait composed at least once")
-- assassin outcome: named only for an NPC target killed or down; the player target is "a stranger"
for _, r in ipairs({ "killed", "down", "wiped", "gave_up" }) do check(R.fn.tellable({ type = "assassin_done", result = r, a = FA }) == true, "tellable assassin_done " .. r) end
check(R.fn.tellable({ type = "assassin_done", result = "bogus", a = FA }) == false, "unknown result not told")
local nn, np = 0, 0
for i = 1, 40 do
  R.forms = {}
  local sa = R.fn.compose({ type = "assassin_done", result = "killed", att = "AttA", leader = "NpcName", a = FA, id = "d" .. i }, 0, 1000, "n", 1, "default", 10 + i * 10)
  if sa then nn = nn + 1; check(sa:find("NpcName", 1, true) and sa:find("AttA", 1, true) and not sa:find("%%"), "named outcome: " .. sa) end
  local sb = R.fn.compose({ type = "assassin_done", result = "killed", att = "AttA", leader = "", a = FA, id = "e" .. i }, 0, 1000, "n", 1, "default", 10 + i * 10)
  if sb then np = np + 1; check(sb:find("stranger", 1, true) and not sb:find("%%"), "player outcome unnamed: " .. sb) end
end
check(nn > 0 and np > 0, "outcome lines composed")

io.write(string.format("checks=%d fails=%d\n", N, #FAILS))
for _, f in ipairs(FAILS) do io.write("FAIL: " .. f .. "\n") end
FAILED = #FAILS
''', "test")
run("if FAILED ~= 0 then error('news test failed') end", "result")
print("OK")
