"""Offline test KMM_Nemesis: the world's memory of the player: one beaten and left alive / who fled becomes a rival with an encounter nickname, an avenger of the killed, pursuit across regions, an encounter with a line and the core's native memory, repeated mercy, death. python -I -X utf8 build/KMM_Conductor/_dev/test_nemesis.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "../../../tools")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702  (T-002 step 11)
import ctypes, re, sys, tempfile

DLL = _lh.DLL
B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
TMP = tempfile.mkdtemp(prefix="kmm_outlaws_").replace("\\", "/")
L, st = _lh.open_lua(DLL)


run = _lh.runner(L, st)


run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261113)", "seed")
for _f in sorted(__import__("glob").glob(B + r"\KMM_Conductor*.lua")): run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
run(open(B + r"\KMM_Traces.lua", encoding="utf-8").read(), "KMM_Traces.lua")
run(open(B + r"\KMM_Gov.lua", encoding="utf-8").read(), "KMM_Gov.lua")   # T-017: live squads are resolved through its snapshot
run(open(B + r"\KMM_Outlaws.lua", encoding="utf-8").read(), "KMM_Outlaws.lua")
run(open(B + r"\KMM_Nemesis.lua", encoding="utf-8").read(), "KMM_Nemesis.lua")
run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end
local C = KMM_Conductor
C.reset()
local TP = C.cfg().params.traces
TP.first_hour_traces = 0; TP.max_per_day = 1000; TP.max_queue = 1000; TP.arrive_enabled = false
TP.bounty = { enabled = false }
-- the spawn gates of the shared budget (daily ext cap, per-tag cap, storm reject, hostile gap) are random or real-clock bound: the test is about Nemesis, not the pace
TP.ext_per_day = 1000; TP.ext_per_tag = 1000; TP.wx_ext_reject = 0; TP.hostile_gap_seconds = 0
local pf = C.cfg().player_faction
C.cfg().params.outlaws = { watch_s = 1e9, sdir = "TMPDIR/", spawn_p = 1, cd_h = 0, native_bounty = false }
C.cfg().params.nemesis = { rival_p_spared = 1, rival_p_fled = 0, avenger_p = 1, cooldown_days = 0, follow_p = 1, say_delay_s = 1, linger_s = 30, ambient = false, company = false }
local O, T, NM = KMM_Outlaws, KMM_Traces, KMM_Nemesis
MADE = {}
local old = getGameWorld
getGameWorld = function()
  local w = old()
  w.theFactory.createRandomSquad = function(self, f, pos, ...)
    local leader = { name = "Some Raider", dead = false, said = {}, mem = {} }
    leader.crimes = { unfairAddToBounty = function() end, getTotalBounty = function() return 0 end }
    function leader:setName(n) self.name = n end
    function leader:getName() return self.name end
    function leader:isDead() return self.dead end
    function leader:isDown() return self.down or false end
    function leader:say(s) self.said[#self.said + 1] = s end
    function leader:rememberCharacter(who, tag) self.lua_mem = true end   -- P4: the ambiguous Lua method must not be called
    function leader:getFaction() return FAC(f.id) end
    function leader:getPosition() return { x = pos.x, y = 0, z = pos.z } end
    local pl = { isDead = false }
    function pl:getSquadLeader() return leader end
    function pl:getActivePlatoon() return { setName = function() end } end
    IN_WORLD(pl, leader, f.id, pos)
    MADE[#MADE + 1] = { pl = pl, leader = leader, x = pos.x, z = pos.z, fid = f.id }
    return pl
  end
  if not w.factionMgr then w.factionMgr = {} end
  if not w.factionMgr.getFactionByStringID then w.factionMgr.getFactionByStringID = function(self, sid) return { id = sid } end end
  return w
end
CharacterPerceptionTags_LongTerm = { LT_DEFEATED_MY_SQUAD_ONCE = 7, LT_KILLED_MY_FRIEND = 9 }
KMM_Native = { has_memory = function() return true end,   -- P4: the core's long memory through the plugin (remember_lt)
  remember_lt = function(npc, who, tag) npc.mem[#npc.mem + 1] = tag; return true end }
local function tick(day) DAYV = day; CLOCK = CLOCK + 100; FIRE("GameWorld::charsUpdate", {}) end
local function evs(ty) local n, last = 0, nil; for _, e in ipairs(C.state().events) do if e.type == ty then n = n + 1; last = e end end; return n, last end
local D = O._M.data(C)
-- town and the region's gang
local rg, town, gang
local RGN = {}; for nm in pairs(D.regions) do RGN[#RGN + 1] = nm end; table.sort(RGN)   -- fixed order: pairs() order is not stable
for _, nm in ipairs(RGN) do local r = D.regions[nm]; if #r.towns > 0 and #r.gangs > 0 then rg, town, gang = nm, r.towns[1], r.gangs[1]; break end end
check(rg and town and gang, "region with town and gang")
PCS = {}; CHARS = {}
local pc = MKCH("Beep", pf or "player", town.x + 500, town.z + 500, { player = true, platoon = "player_squad" })
PCS[1] = pc; CHARS[1] = pc
tick(500)
local nw0 = 0; for _ in pairs(O.state().L) do nw0 = nw0 + 1 end
check(nw0 >= 5, "outlaws seeded: " .. nw0)
-- 1) beaten and left alive -> rival
local v = MKCH("Hungry Bandit", gang, town.x + 800, town.z + 800, { down = true })
for i = 1, 3 do NM.on_player_hit(v, pc) end
check(next(NM._N.cand) ~= nil, "candidate recorded")
CLOCK = CLOCK + 50; tick(500.2)
check((evs("nemesis_born")) == 0, "still lying next to the player: undecided")
function v:isDown() return false end   -- got up and left
CLOCK = CLOCK + 50; tick(500.3)
local nb, eb = evs("nemesis_born")
check(nb == 1 and eb and eb.deed == "spared", "rival born after being spared: " .. nb)
local r1 = NM.rivals()[1]
check(r1 and r1.pg and r1.pg.gen and not r1.n:find("Hungry Bandit") and r1.ek == "grudge", "generic name replaced, grudge epithet: " .. tostring(r1 and r1.n))
local wt1 = NM._N.where(D, town.x + 800, town.z + 800)
check(r1 and wt1 and r1.pg.place == wt1.name, "place of the deed remembered (nearest town): " .. tostring(r1 and r1.pg.place))
-- 2) leader killed -> avenger
local v2 = MKCH("Grand Tusk", gang, town.x + 900, town.z + 900, {})
NM.on_player_hit(v2, pc); NM.on_player_hit(v2, pc); v2.dead = true
CLOCK = CLOCK + 5; tick(501)
local na, ea = evs("nemesis_born")
local av; for _, r in ipairs(NM.rivals()) do if r.pg.deed == "avenger" then av = r end end
check(av and av.pg.dead == "Grand Tusk" and av.n:find("Oathsworn"), "avenger sworn for the dead: " .. tostring(av and av.n))
-- 2b) T-010 (2): the revenge for this boss is a faction campaign in the data -> no avenger of our own
NM._N.revenge_set = { ["Owned Boss"] = "synergy" }
local nb2 = #NM.rivals()
local v2b = MKCH("Owned Boss", gang, town.x + 950, town.z + 950, {})
NM.on_player_hit(v2b, pc); NM.on_player_hit(v2b, pc); v2b.dead = true
CLOCK = CLOCK + 5; tick(501.5)
local av2; for _, r in ipairs(NM.rivals()) do if r.pg.deed == "avenger" and r.pg.dead == "Owned Boss" then av2 = r end end
check(av2 == nil and #NM.rivals() == nb2 and (NM._N.skipped_avenger or 0) == 1, "T-010: no avenger for a boss whose revenge is in the data")
NM._N.revenge_set = nil
-- 3) rival limit
C.cfg().params.nemesis.max_rivals = 2
local v3 = MKCH("Other Thug", gang, town.x, town.z, { down = true })
NM.on_player_hit(v3, pc); NM.on_player_hit(v3, pc)
CLOCK = CLOCK + 5; tick(501.4); function v3:isDown() return false end
CLOCK = CLOCK + 50; tick(501.5)
check(#NM.rivals() == 2, "max_rivals respected: " .. #NM.rivals())
-- 4) pursuit: the player went to another region
local rg2, town2
for _, nm in ipairs(RGN) do local r = D.regions[nm]; if nm ~= rg and #r.towns > 0 then rg2, town2 = nm, r.towns[1]; break end end
PCS[1] = MKCH("Beep", pf or "player", town2.x + 300, town2.z + 300, { player = true, platoon = "player_squad" }); CHARS = { PCS[1] }
for d = 502, 504 do tick(d) end
check(r1.r == rg2 and r1.hr == rg2, "rival follows the player to " .. tostring(rg2) .. ": " .. tostring(r1.r))
check((evs("nemesis_trail")) >= 1, "trail rumor emitted")
-- 5) encounter: spawn near the player, name, line, native memory
for _, o in ipairs(O.wanted()) do if o ~= r1 then o.x = (o.x or 0) + 9e6 end end
r1.x, r1.z, r1.sp = town2.x + 600, town2.z + 600, -1000
O._M.live = {}; O._M.pend = nil
local m0 = #MADE
local function mine() for i = #MADE, m0 + 1, -1 do if MADE[i].leader.name == r1.n then return MADE[i] end end end
for i = 1, 40 do
  for _, o in ipairs(O.wanted()) do if o ~= r1 and (o.x or 0) < 5e6 then o.x = (o.x or 0) + 9e6 end end   -- new locals also farther away
  CLOCK = CLOCK + 80; tick(504.5); if mine() then break end
end
local mk = mine()
check(#MADE > m0 and mk.leader.name == r1.n, "rival squad spawned, leader named " .. r1.n)
check((evs("nemesis_return")) >= 1, "nemesis_return event: " .. evs("nemesis_return"))
for i = 1, 3 do CLOCK = CLOCK + 5; FIRE("GameWorld::charsUpdate", {}) end
check(mk and #mk.leader.said == 1 and mk.leader.said[1]:find(r1.pg.place, 1, true), "leader taunts with the place: " .. tostring(mk and mk.leader.said[1]))
check(mk and mk.leader.mem[1] == 7 and not mk.leader.lua_mem, "native memory LT_DEFEATED_MY_SQUAD_ONCE via plugin, no Lua rememberCharacter")
-- 6) knocked down again and left alive -> grows
local t0, n0 = r1.t, r1.n
mk.leader.down = true
NM.on_player_hit(mk.leader, PCS[1]); NM.on_player_hit(mk.leader, PCS[1])
CLOCK = CLOCK + 5; tick(504.9); mk.leader.down = false
CLOCK = CLOCK + 50; tick(505)
check(r1.pg.met == 2 and r1.t >= math.min(3, t0 + 1) and r1.n ~= n0, "spared again: met 2, tier up, new epithet " .. r1.n)
-- 7) killed for good
NM.on_player_hit(mk.leader, PCS[1]); NM.on_player_hit(mk.leader, PCS[1])
check(mk.leader.name == r1.n, "live leader renamed in place: " .. tostring(mk.leader.name))
mk.leader.dead = true
CLOCK = CLOCK + 5; tick(505.5)
local nd_, ed_ = evs("nemesis_dead")
check(nd_ == 1 and ed_.by_player == true and not O.state().L["o" .. r1.i], "nemesis_dead by player, removed: " .. evs("nemesis_dead") .. " rivals " .. #NM.rivals() .. " outlaw_dead " .. evs("outlaw_dead"))
local navg = 0; for _, r in ipairs(NM.rivals()) do if r.pg.dead == r1.n then navg = navg + 1 end end
check(navg == 0, "no avenger sworn for the rival himself")
-- 8) NPC brain: an NPC beats an NPC of another faction -> nickname, rank, permanent squad, core reward, the fallen one's fame passes on
local S = C.state()
local og; for _, nm in ipairs(RGN) do local r = D.regions[nm]; for _, g in ipairs(r.gangs) do if not og and S.F[g] and not O.lawful(g) then og = g end end end
local FIDS = {}; for fid in pairs(S.F) do FIDS[#FIDS + 1] = fid end; table.sort(FIDS)
local law; for _, fid in ipairs(FIDS) do if fid ~= og and fid ~= pf and O.lawful(fid) then law = fid; break end end
check(og and law, "outlaw gang and lawful faction for the NPC brain: " .. tostring(og) .. " / " .. tostring(law))
local gang = og
PLTS = {}   -- fid -> platoons the stub faction lists (the registry finds the squad by key there)
local oldw = getGameWorld
getGameWorld = function()
  local w = oldw()
  w.factionMgr = { getFactionByStringID = function(self, sid)
    local f = FAC(sid)
    f.getActivePlatoons = function() return PLTS[sid] or {} end
    f.getUnloadedPlatoons = function() return {} end
    return f end }
  return w
end
local NPK = 0
local function HCH(nm, fid, x, z)
  local c = MKCH(nm, fid, x, z, {})
  c.nm = nm
  local h = { toString = function() return "H|" .. tostring(c) end, isValid = function() return true end, getCharacter = function() return c end }
  NPK = NPK + 1
  local plt = { pers = false, key = "npcplt_" .. NPK }
  PLTS[fid] = PLTS[fid] or {}; PLTS[fid][#PLTS[fid] + 1] = plt
  function plt:getPlatoonStringID() return self.key end
  function plt:isPersistentSquad() return self.pers end
  function plt:setPersistentSquad(v) self.pers = v end
  function c:getHandle() return h end
  function c:getName() return c.nm end
  function c:setName(n) c.nm = n end
  function c:isDown() return c.down or false end
  function c:getPlatoon() return plt end
  c.plt = plt
  c.crimes = { unfairAddToBounty = function(self, fo, amt) c.bty = (c.bty or 0) + amt end }
  return c
end
local px, pz = town2.x + 300, town2.z + 300
local champ = HCH("Hungry Bandit", gang, px + 100, pz)
local function fight(victim, kill)
  NM.on_npc_hit(victim, champ)
  if kill then victim.dead = true else victim.down = true end
  CLOCK = CLOCK + 10; FIRE("GameWorld::charsUpdate", {})
end
for i = 1, 2 do fight(HCH("Guard " .. i, law, px + 120, pz), false) end
check(champ.nm == "Hungry Bandit", "two wins: still nameless")
fight(HCH("Guard 3", law, px + 120, pz), true)
local R = NM.npcs()
local key, rec = next(R)
check(rec and champ.nm ~= "Hungry Bandit" and rec.n == champ.nm and rec.w == 3 and rec.r == 1, "third win: named " .. tostring(champ.nm))
check((evs("nemesis_npc_named")) == 1, "chronicle: npc named")
check((champ.bty or 0) == 400, "kill of a lawful man by an outlaw: engine bounty " .. tostring(champ.bty))
for i = 4, 8 do fight(HCH("Guard " .. i, law, px + 120, pz), false) end
check(rec.r == 2 and champ.plt.pers == true and rec.pk == champ.plt.key and T.persistent(rec.pk), "rank 2 at 8 wins: squad persistent in the registry (pool nemesis)")
local nused, ncap = T.pool_free("nemesis")
check(nused == 1 and ncap == 6, "T-004: pool nemesis 1/6 (" .. tostring(nused) .. "/" .. tostring(ncap) .. ")")
-- T-004: a squad that was persistent before (town residents) is marked "own" and never released by us
local town_c = HCH("Resident", gang, px + 100, pz); town_c.plt.pers = true
local own_rec = { n = "Resident", f = gang, w = 1, k = 0, r = 2 }
NM._N.npc_persist(S, town_c, own_rec)
check(own_rec.pk == "own" and town_c.plt.pers == true and nused == 1, "already persistent squad: marker own, no registry entry")
NM._N.npc_unpersist(own_rec)
check(town_c.plt.pers == true and own_rec.pk == "own", "own marker: unpersist does not release")
check((evs("nemesis_npc_rise")) == 1, "chronicle: npc rise")
-- the same faction is not a victory; the player is not an NPC fight
NM.on_npc_hit(HCH("Brother", gang, px, pz), champ)
check(next(NM._N.nf) == nil, "same faction hit ignored")
-- the famed one was killed by another NPC: fame passes on, the squad is released
local rival = HCH("Big Sword", law, px + 50, pz)
local champ2 = champ
champ = rival
champ2.dead = true
NM.on_npc_hit(champ2, rival)
CLOCK = CLOCK + 10; FIRE("GameWorld::charsUpdate", {})
check(R[key] == nil and champ2.plt.pers == false and (evs("nemesis_npc_fell")) == 1, "famed NPC fell: removed, squad released, chronicle")
local rr = R[law .. "|Big Sword"]
check(rr and rr.w == 1 + 2 * 2 and rival.nm == "Big Sword" and rr.e, "fame passes to the winner, named NPC keeps his name: " .. tostring(rr and rr.w))
check(next(NM.disabled()) == nil, "nemesis alive after the NPC brain")
check(next(NM.disabled()) == nil and next(O.disabled()) == nil, "modules still enabled")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL: " .. table.concat(FAILS, "; "))
'''.replace("TMPDIR", TMP), "test")
run("")
L.lua_getfield.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p]
L.lua_getfield(st, -10002, b"RESULT")
r = L.lua_tolstring(st, -1, None).decode()
print(r)
sys.exit(0 if r.startswith("OK") else 1)
