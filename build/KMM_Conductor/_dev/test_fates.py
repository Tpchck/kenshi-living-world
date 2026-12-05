"""Offline test KMM_Fates (T-003): heroes live in the far world (seed 20..40, 200 days of fates), a hero's band appears once
as a persistent squad (keep pool of KMM_Traces), the model does not kill a hero whose band lives, the band lost by the engine
ends the hero, the leader's death near the player ends the hero; keys() gives Diplo the band keys.
python -I -X utf8 build/KMM_Conductor/_dev/test_fates.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import glob, sys, tempfile  # noqa: E401

B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_fates_").replace("\\", "/")
L, st = _lh.open_lua()
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261113)", "seed")
for _f in sorted(glob.glob(B + r"\KMM_Conductor*.lua")):
    run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(open(B + r"\KMM_Gov.lua", encoding="utf-8").read(), "KMM_Gov.lua")   # T-017: live squads are resolved through its snapshot
run(open(B + r"\KMM_Fates.lua", encoding="utf-8").read(), "KMM_Fates.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
local TP = C.cfg().params.traces
TP.first_hour_traces = 0; TP.max_per_day = 1000; TP.max_queue = 1000; TP.arrive_enabled = false
TP.ext_per_day = 1000; TP.ext_per_tag = 1000; TP.wx_ext_reject = 0   -- the shared ext budget and the weather are not what this test checks
TP.bounty = { enabled = false }
TP.nat_step_seconds = 1e9   -- the stub factions do not list our platoons: no registry walk (the band would look lost)
local pf = C.cfg().player_faction
C.cfg().params.fates = { watch_s = 1e9 }
local F, T = KMM_Fates, KMM_Traces
-- platoons with a leader for createRandomSquad
MADE = {}
local old = getGameWorld
getGameWorld = function()
  local w = old()
  local orig = w.theFactory.createRandomSquad
  w.theFactory.createRandomSquad = function(self, f, pos, ...)
    local r = orig(self, f, pos, ...)
    local leader = { name = "Nameless Raider", dead = false }
    function leader:setName(n) self.name = n end
    function leader:getName() return self.name end
    function leader:isDead() return self.dead end
    local pl = { isDead = false, persist = false, key = "fk" .. (#MADE + 1) }
    function pl:getSquadLeader() return leader end
    function pl:getPlatoonStringID() return self.key end
    function pl:setPersistentSquad(v) self.persist = v end
    function pl:isPersistentSquad() return self.persist end
    function pl:getActivePlatoon() return { setName = function() end } end
    IN_WORLD(pl, leader, f.id, pos)
    MADE[#MADE + 1] = { pl = pl, leader = leader, x = pos.x, z = pos.z, fid = f.id }
    return pl
  end
  return w
end
PCS = {}; CHARS = {}
local pc = MKCH("PC1", pf or "player", 0, 0, { player = true, platoon = "player_squad" })
PCS[1] = pc; CHARS[1] = pc
local function tick(day) DAYV = day; CLOCK = CLOCK + 100; FIRE("GameWorld::charsUpdate", {}) end
local function evcount(prefix) local n = 0; for _, e in ipairs(C.state().events) do if tostring(e.type):sub(1, #prefix) == prefix then n = n + 1 end end; return n end
local function nh() local n = 0; for _ in pairs(F.state().H) do n = n + 1 end; return n end
local function ser(t, d)
  d = d or 0; if type(t) ~= "table" then return tostring(t) end
  local o = {}; for k, v in pairs(t) do o[#o + 1] = tostring(k) .. "=" .. ser(v, d + 1) end; return "{" .. table.concat(o, ",") .. "}"
end
-- 1) seeding
tick(500)
check(F.state() and nh() >= 20 and nh() <= 40, "seeded 20..40 heroes: " .. tostring(F.state() and nh()))
local ok_fields = true
for _, h in ipairs(F.heroes()) do if not (h.n and h.f and h.r and h.t and h.t >= 0 and h.t <= 3 and h.x and h.rep) then ok_fields = false end end
check(ok_fields, "hero fields complete")
check(next(F.disabled()) == nil, "module enabled")
-- 2) far simulation of 200 game days (the core runs the days itself; the module takes up to 3 days per tick)
for d = 501, 700 do tick(d) end
check(next(F.disabled()) == nil, "still enabled after 200 days")
check(nh() >= 20 and nh() <= 40, "hero count kept 20..40: " .. nh())
local st = F.stats()
check(st.deaths > 0 and st.rise > 0, "deaths and rises happened: d=" .. st.deaths .. " r=" .. st.rise)
check(st.wound > 0 and st.slave > 0 and (st.defect + st.camp) > 0, "wound/slave/defect-or-camp: " .. st.wound .. "/" .. st.slave .. "/" .. st.defect .. "/" .. st.camp)
check(evcount("fate_") >= 5, "fate_* events in chronicle: " .. evcount("fate_"))
local maxt = 0; for _, h in ipairs(F.heroes()) do if h.t > maxt then maxt = h.t end end
check(maxt >= 1, "someone reached T1+")
local sz = #ser(C.state().ext.fates)
check(sz < 20000, "state size < 20KB: " .. sz)
local le = C.state().events[#C.state().events]
local txt; for i = #C.state().events, 1, -1 do local e = C.state().events[i]; if tostring(e.type):sub(1, 5) == "fate_" then txt = e; break end end
check(txt and txt.text and #txt.text > 10 and txt.leader_name, "event has text + leader_name: " .. tostring(txt and txt.text))
-- LuaJIT orders pairs() anew in every process, so the fixed seed still builds another world in every run. The Traces queue holds
-- the backlog of the simulated days: a leftover "fate" job refuses the picked hero (one waiting ext job per tag) and any number of
-- other jobs may be spawned first, one per tick. A meeting is therefore checked on a queue of fate jobs only.
local function backlog(all) local q = T.queue(); for j = #q, 1, -1 do if all or not (q[j].kind == "ext" and q[j].tag == "fate") then table.remove(q, j) end end end
local function meet_ticks(n) for i = 1, n do CLOCK = CLOCK + 80; backlog(false); FIRE("GameWorld::charsUpdate", {}) end end
local function meetable(h)   -- alive, no band yet, a squad template in the game, not hostile (a hostile band is not kept)
  return h.st == "a" and not h.pk and F._M.tier_sid(F._M.world(C, C.state(), math.floor(DAYV)), h.f, h.t) ~= nil
    and not F._M.hostile(C, F._M.cfg(), h)
end
-- 3) materialisation: the player is near a hero, the other heroes are far
local hs = F.heroes()
local hero
for _, h in ipairs(hs) do if meetable(h) then hero = h; break end end
for _, h in ipairs(hs) do if h ~= hero then h.x = (h.x or 0) + 9e6 end end
hero.sp = -1000
F._M.live = {}; F._M.pend = nil; backlog(true)
PCS = {}; CHARS = {}
pc = MKCH("PC1", pf or "player", hero.x + 300, hero.z + 300, { player = true, platoon = "player_squad" })
PCS[1] = pc; CHARS[1] = pc
local base = (T.stats().by_tag or {}).fate or 0
local function fate_n() return ((T.stats().by_tag or {}).fate or 0) - base end
local function mine() for i = #MADE, 1, -1 do local m = MADE[i]; if m.leader.name == hero.n then return m end end end
for i = 1, 40 do backlog(false); tick(700); if fate_n() > 0 then break end; CLOCK = CLOCK + 80 end
meet_ticks(40)
check(fate_n() == 1, "hero squad requested once: " .. fate_n())
local made = mine()
check(made ~= nil, "leader renamed to hero name " .. hero.n)
meet_ticks(60)
check(fate_n() == 1, "cooldown holds: " .. fate_n())
check(made and made.pl.persist == true and hero.pk == made.pl.key, "T-003: hero band is persistent, key kept: " .. tostring(hero.pk))
check(F.keys()[hero.pk] == hero.n, "keys(): platoon key -> hero name (Diplo duel)")
F._M.live = {}; hero.sp = -1000   -- the player comes back after the watch window: the kept band is still in the world
meet_ticks(40)
check(fate_n() == 1, "T-003: no second squad while the kept band lives: " .. fate_n())
local w0 = hero.w
for d = 701, 760 do tick(d) end
check(F.state().H["h" .. hero.i] and hero.st == "a", "T-003: the model does not kill or enslave a hero with a living band")
-- 4) the engine lost the band out of sight -> the hero falls
local _, REG = T.native()
for i = #REG, 1, -1 do if REG[i].k == hero.pk then table.remove(REG, i) end end
local ev1 = F.stats().deaths   -- the chronicle is a ring (MAX_EVENTS): count deaths, not lines
for i = 1, 3 do CLOCK = CLOCK + 80; FIRE("GameWorld::charsUpdate", {}) end
check(not F.state().H["h" .. hero.i] and F.stats().deaths == ev1 + 1, "T-003: band gone from the registry -> hero fell")
-- 5) death of a leader near the player (the second hero)
for _, h in ipairs(F.heroes()) do if meetable(h) then hero = h; break end end
hero.x, hero.z, hero.sp = pc.x or 0, pc.z or 0, -1000
for _, h in ipairs(F.heroes()) do if h ~= hero and (h.x or 0) < 5e6 then h.x = (h.x or 0) + 9e6 end end
F._M.live = {}; F._M.pend = nil; backlog(true)
PCS = {}; CHARS = {}
pc = MKCH("PC1", pf or "player", hero.x + 300, hero.z + 300, { player = true, platoon = "player_squad" })
PCS[1] = pc; CHARS[1] = pc
meet_ticks(60)
made = mine()
local nd = F.stats().slain
if not made then made = { leader = {} } end
local ev0 = evcount("fate_death")
made.leader.dead = true
for i = 1, 5 do CLOCK = CLOCK + 80; FIRE("GameWorld::charsUpdate", {}) end
check(F.stats().slain == nd + 1, "slain recorded")
check(evcount("fate_death") >= ev0 and not F.state().H["h" .. hero.i], "hero removed from fates after leader death")
do   -- review S2: the band outlives its hero -> it leaves the keep pool and ages out with the module squads (ext)
  local _, REG2 = T.native(); local e
  for _, x in ipairs(REG2) do if made.pl and x.k == made.pl.key then e = x end end
  check(e ~= nil and e.keep == nil and e.pool == "ext", "S2: dead hero's band is unkept: " .. tostring(e and e.pool) .. "/" .. tostring(e and e.keep))
end
check(nh() >= 20, "hero replaced: " .. nh())
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
''', "test")
L.lua_getfield(st, -10002, b"RESULT")
r = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
