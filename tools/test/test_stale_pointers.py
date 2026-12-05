"""T-017 guard: no engine object is used after the engine freed it.

A freeable stub counts every field read, field write or method call made on an object after it was freed. In the game each of
these can be an access violation, and pcall does not catch it. A handle is a value: asking it never touches the object.
Case A: the engine drops a persistent outlaw gang (the Traces registry reports it lost), the load gate stays open.
Case B: an in-session world reload: every object is freed, the load gate closes without loadFromSerialise and the conductor
state table keeps its identity. KMM_Outlaws, KMM_Fates, KMM_Nemesis, KMM_RelicRace and kmm_diplo each hold something first.
Case C: a second reload while a duel is on.
Expected: no touch in any module; the lost gang's key is released and the same outlaw can be requested again.
python -I -X utf8 tools/test/test_stale_pointers.py -> OK."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "test")); import lua_harness as _lh  # noqa: E402,E702
import glob, sys, tempfile  # noqa: E401

B = (KMM_ROOT + r"\build\KMM_Conductor\scripts\init")
# the modules under test read tables the build writes (not in git): say so instead of failing later on a nil table
_miss = [n for n in ("conductor.json", "relicrace.json") if not _kp_os.path.exists(_kp_os.path.join(KMM_ROOT, "build", "KMM_Conductor", n))]
if _miss:
    sys.exit("FAIL: build/KMM_Conductor lacks %s; build first (tools/build/kmm_build.py --write all)" % ", ".join(_miss))
TMP = tempfile.mkdtemp(prefix="kmm_stale_").replace("\\", "/")
L, st = _lh.open_lua()
run = _lh.runner(L, st)
run(_lh.stubs(TMP), "stubs")
run("math.randomseed(20261127)", "seed")
for _f in sorted(glob.glob(B + r"\KMM_Conductor*.lua")):
    run(open(_f, encoding="utf-8").read(), _f.split("\\")[-1])
for _n in ("KMM_Gov", "KMM_Traces", "KMM_Outlaws", "KMM_Fates", "KMM_Nemesis", "KMM_RelicRace"):
    run(open(B + "\\" + _n + ".lua", encoding="utf-8").read(), _n + ".lua")
run(open(KMM_ROOT + r"\build\KMM_Diplo\scripts\init\kmm_diplo.lua", encoding="utf-8").read(), "kmm_diplo.lua")

run(r'''
N, FAILS = 0, {}
function check(c, what) N = N + 1; if not c then FAILS[#FAILS + 1] = what end end

---------------------------------------------------------------- freeable engine objects
local TOUCHED = {}   -- owner -> { count, first few "object.member" }
local function note(owner, what)
  local t = TOUCHED[owner] or { n = 0, w = {} }
  TOUCHED[owner] = t
  t.n = t.n + 1
  if #t.w < 4 then t.w[#t.w + 1] = what end
end
local WORLD
local function new_world() WORLD = { chars = {}, squads = {}, objs = {} } end
new_world()
local function OBJ(owner, label, real)
  local life = { freed = false }
  local p = setmetatable({}, {
    __index = function(_, k) if life.freed then note(owner, label .. "." .. tostring(k)) end; return real[k] end,
    __newindex = function(_, k, v) if life.freed then note(owner, label .. "." .. tostring(k)) end; real[k] = v end })
  WORLD.objs[#WORLD.objs + 1] = life
  return p, life
end
local NH = 0
local function CHAR(owner, name, fid, x, z, opt)
  opt = opt or {}
  NH = NH + 1
  local key = "hand" .. NH
  local real = { name = name, bty = {}, said = {}, items = {} }
  local c, life = OBJ(owner, name, real)
  local hd = { toString = function() return key end, isValid = function() return not life.freed end,
               getCharacter = function() if not life.freed then return c end end }
  real.crimes = OBJ(owner, name .. ".crimes", { unfairAddToBounty = function(_, _, amt) real.bty[#real.bty + 1] = amt end,
    getTotalBounty = function() local s = 0; for _, v in ipairs(real.bty) do s = s + v end; return s end,
    getBountyRecognitionThreshold = function() return 500 end })
  local inv = OBJ(owner, name .. ".inventory", {
    addItem = function(_, it) real.items[#real.items + 1] = it; return true end, equipItem = function() end,
    getItem = function(_, gd) for _, it in ipairs(real.items) do if it.gd.stringID == gd.stringID then return it end end end,
    removeItemAutoDestroy = function(_, x) for i, it in ipairs(real.items) do if it == x then table.remove(real.items, i); return end end end,
    getAllItems = function() return real.items end })
  function real:getHandle() return hd end
  function real:getName() return self.name end
  function real:setName(n) self.name = n end
  function real:getFaction() return FAC(fid) end
  function real:getPosition() return { x = x, y = 0, z = z } end
  function real:isPlayerCharacter() return opt.player or false end
  function real:isDead() return false end
  function real:isDown() return false end
  function real:isUnconcious() return false end
  function real:isAnimal() return false end
  function real:isUnique() return false end
  function real:isInCombatMode() return false end
  function real:getInventory() return inv end
  function real:getPlatoon() return self.ap end
  function real:getCurrentTownLocation() return nil end
  function real:getStats() return { getOverallSkillLevel_0_100 = function() return opt.skill or 30 end } end
  function real:say(line) self.said[#self.said + 1] = line end
  function real:sayALine() end
  function real:clearTempEnemyStatus() end
  function real:reThinkCurrentAIAction() end
  real.dialogue = { addConversation = function() end, getConversationList = function() return nil end }
  WORLD.chars[#WORLD.chars + 1] = c
  return c, hd
end
local NSQ = 0
local function SQUAD(owner, fid, tsid, members)   -- members: characters of this squad, the first one leads
  NSQ = NSQ + 1
  local key = "squad_" .. NSQ
  local real = { isDead = false, imprisoned = false, priceMultWhenITrade = 1, speedOverride = 0, squadTemplate = { stringID = tsid }, pers = false }
  local pl = OBJ(owner, "platoon " .. key, real)
  local ap = OBJ(owner, "activeplatoon " .. key, { me = pl, setName = function() end, isAnyoneCaptured = function() return false end, getIsTrader = function() return false end })
  local board = OBJ(owner, "blackboard " .. key, { replaceAIPackage = function() end, getCurrentAIPackageName = function() return "pkg" end, runAway = function() end })
  function real:getPlatoonStringID() return key end
  function real:getSquadLeader() return members[1] end
  function real:getActivePlatoon() return ap end
  function real:getBlackboard() return board end
  function real:getPosition() return members[1]:getPosition() end
  function real:getCharacterCount() return #members end
  function real:getSquadSize() return #members end
  function real:setPersistentSquad(v) self.pers = v end
  function real:isPersistentSquad() return self.pers end
  for _, c in ipairs(members) do c.ap = ap end
  WORLD.squads[fid] = WORLD.squads[fid] or {}
  table.insert(WORLD.squads[fid], pl)
  return pl, key
end
local function free_squad(fid, pl, from)   -- the engine drops one squad: it leaves the faction list and the live set, then its memory goes
  local list = WORLD.squads[fid]
  for i = #list, 1, -1 do if list[i] == pl then table.remove(list, i) end end
  for i = #WORLD.chars, 1, -1 do if i > from then table.remove(WORLD.chars, i) end end
  for i = from + 1, #WORLD.objs do WORLD.objs[i].freed = true end
end
local function free_world() for _, life in ipairs(WORLD.objs) do life.freed = true end; new_world() end

---------------------------------------------------------------- the engine world
local FRAME, LOADING = 0, false
local gw0 = getGameWorld
getGameWorld = function()
  local w = gw0()
  w.getCharacterUpdateList = function()
    local set = {}
    for _, c in ipairs(WORLD.chars) do set[c] = true end
    return setmetatable(set, { __index = { has = function(_, c) return rawget(set, c) == true end } })
  end
  w.getTimeStamp = function() return FRAME end
  w.isLoadingFromASaveGame = function() return LOADING end
  w.factionMgr = { getFactionByStringID = function(_, sid)
    local f = FAC(sid)
    f.getActivePlatoons = function() return WORLD.squads[sid] or {} end
    f.getUnloadedPlatoons = function() return {} end
    return f end }
  w.gamedata = { getData = function(_, sid, t) return { stringID = sid, t = t } end }
  w.theFactory.createItem = function(_, gd) return { gd = gd } end
  w.showPlayerAMessage_withLog = function() end
  return w
end
local function tick(step) FRAME = FRAME + 1; CLOCK = CLOCK + (step or 40); FIRE("GameWorld::charsUpdate", {}) end
local function ticks(n, step) for _ = 1, n do tick(step) end end
local function player(x, z)
  local pc = CHAR("player", "Beep", KMM_Conductor.cfg().player_faction or "player", x, z, { player = true, skill = 40 })
  SQUAD("player", KMM_Conductor.cfg().player_faction or "player", "player_tpl", { pc })
  PCS, CHARS = { pc }, WORLD.chars
  return pc
end
local function touches(owner)
  local t = TOUCHED[owner]
  if not t then return 0, "" end
  return t.n, t.n .. " touches: " .. table.concat(t.w, ", ")
end
local OWNERS = { "outlaws", "fates", "nemesis", "relicrace", "diplo", "player" }
local function no_touch(case)
  for _, o in ipairs(OWNERS) do local n, why = touches(o); check(n == 0, case .. " " .. o .. ": freed objects used (" .. why .. ")") end
  TOUCHED = {}
end
local REQ = {}
local function capture(job) REQ[#REQ + 1] = job; return true end

---------------------------------------------------------------- setup
local C = KMM_Conductor
C.reset()
local pf = C.cfg().player_faction or "player"
local TP = C.cfg().params.traces
TP.first_hour_traces = 0; TP.arrive_enabled = false; TP.bounty = { enabled = false }; TP.max_per_day = 0
C.cfg().params.outlaws = { watch_s = 300, find_s = 10, sdir = "TMPDIR/", spawn_p = 1, cd_h = 0, adopt_s = 1e9, b1 = false, cap = false }
C.cfg().params.fates = { watch_s = 1e9, spawn_p = 0, cd_h = 0, deed_bounty = false }
C.cfg().params.nemesis = { say_delay_s = 200, linger_s = 1, ambient = false, company = false, greet = false, town_talk = false, scars = false,
                           rescue = false, debts = false, rival_p_spared = 0, rival_p_fled = 0, rival_p_beat = false, avenger_p = 0, first_rival_p = 0 }
-- Diplo gets its data before the first tick, so that its start (dialogue hook, prospector templates) uses it
local codes = { owner_hostile = 1, owner_captured = 2, duel_open = 3, duel_accept = 4, duel_refuse = 5, dec_accept = 6, dec_refuse = 7,
                dec_counter_s = 8, dec_counter_l = 9 }
KMM_Diplo._set_data({ player_faction = pf, factions = { [pf] = { name = "Nameless", strength = 1 }, weak = { name = "Weak Men", strength = 1 } },
  params = { start_delay_seconds = 0, give_seal = false, token_ttl_seconds = 60, world_refresh_seconds = 1, duel_ask_ttl_s = 600 },
  items = { seal = "seal", accept = "tk_a", refuse = "tk_r", counter_s = "tk_s", counter_l = "tk_l" },
  world = { codes = codes, cond = 6, base = 1000, duel_dialogue = "duel_dialogue", duel_events = { 1 } },
  lines = { open = { role = "open" }, ask = { role = "duel_ask" }, prop = { role = "propose", kind = "trade" },
            commit = { role = "commit", kind = "trade", outcome = "refuse" }, start = { role = "duel_start" } },
  duel = { prospectors = { "tpl_seekers" }, rival_factions = {} } })
DAYV = 500
player(0, 0)
ticks(3, 50)
local S = C.state()
local OM, FM, NM = KMM_Outlaws._M, KMM_Fates._M, KMM_Nemesis
local D = OM.data(C)
local O = OM.O(S)
local hero
for _, o in ipairs(KMM_Outlaws.wanted()) do if o.st == "a" and OM.tier_sid(D, o.g, o.t) then hero = o; break end end
check(hero ~= nil, "setup: a wanted outlaw")
for k, o in pairs(O.L) do if o ~= hero then O.L[k] = nil end end
C.cfg().params.outlaws.count = 1
O.q = {}
local hid = "o" .. hero.i
free_world(); player(hero.x + 300, hero.z + 300); TOUCHED = {}
local TR = KMM_Traces
local stub_T = { request = capture, near = function() return true end, window = function() return 1e9 end }
local function outlaw_gang()   -- request -> persistent squad in the registry -> on_spawn, as Traces does it
  REQ = {}; hero.sp = -1000; OM.pend = nil
  OM.vis(C, O, D, OM.cfg(), stub_T)
  if not (REQ[1] and REQ[1].tag == "outlaw") then return nil end
  local from = #WORLD.objs
  local nchars = #WORLD.chars
  local boss = CHAR("outlaws", "Gang Boss " .. NH, hero.g, hero.x + 400, hero.z + 400)
  local mate = CHAR("outlaws", "Gang Hand " .. NH, hero.g, hero.x + 410, hero.z + 400)
  local pl = SQUAD("outlaws", hero.g, "tpl_gang", { boss, mate })
  local key = TR.claim(pl, hero.g, "ext:outlaw", "outlaws")
  tick(1)
  REQ[1].on_spawn({ pl }, hero.x, hero.z, { key })
  return pl, key, from, nchars, boss
end

---------------------------------------------------------------- A: the registry loses a live gang, no load gate
local pl, key, from, nchars, boss = outlaw_gang()
check(pl ~= nil and key ~= nil and KMM_Outlaws.live()[hid] ~= nil and hero.pk == key, "A setup: a persistent gang is live")
check(boss ~= nil and boss.name == hero.n, "A setup: the leader carries the outlaw's name")
ticks(2, 11)
check(KMM_Outlaws.live()[hid] ~= nil and O.L[hid] == hero, "A: a loaded gang stays live")
free_squad(hero.g, pl, from); for i = #WORLD.chars, nchars + 1, -1 do table.remove(WORLD.chars, i) end
TOUCHED = {}
for _ = 1, 4 do CLOCK = CLOCK + 100; TR._native_step() end
check(not TR.persistent(key), "A setup: the registry reported the platoon lost")
ticks(12, 40)
no_touch("A")
check(O.L[hid] == hero and hero.pk == nil, "A: the lost key is released (pk " .. tostring(hero.pk) .. ")")
check(KMM_Outlaws.live()[hid] == nil, "A: no live entry stays frozen")
local gpl = outlaw_gang()
check(gpl ~= nil, "A: the same outlaw can come back (requested again)")

---------------------------------------------------------------- B: every module holds something, then the world is reloaded
check(KMM_Outlaws.live()[hid] ~= nil, "B setup: outlaws hold a live gang")
-- Fates
C.cfg().params.fates.spawn_p = 1
local F = KMM_Fates.state()
local W = FM.world(C, S, F.day)
REQ = {}; FM.pend = nil
FM.vis(C, F, W, FM.cfg(), { request = capture, near = function() return true end, persistent = function() return true end })
local fjob = REQ[1]
check(fjob ~= nil and fjob.tag == "fate", "B setup: a hero band is requested")
local fboss = CHAR("fates", "Hero Lead", fjob.fid, 100, 100)
local fpl, fkey = SQUAD("fates", fjob.fid, "tpl_hero", { fboss })
tick(1)
fjob.on_spawn({ fpl }, 0, 0, { fkey })
C.cfg().params.fates.spawn_p = 0
check(next(KMM_Fates.live()) ~= nil, "B setup: fates hold a live band")
-- Nemesis: a queued line, an appraisal and a fight candidate
local speaker = CHAR("nemesis", "Old Rival", "rivals", 200, 200)
SQUAD("nemesis", "rivals", "tpl_rival", { speaker })
local victim = CHAR("nemesis", "Beaten Man", "rivals", 220, 200)
SQUAD("nemesis", "rivals", "tpl_victim", { victim })
NM.on_spawn({ i = 9001, n = "Old Rival", st = "a", g = "rivals", t = 1, b = 100, pg = { deed = "spared", place = "Squin", met = 1, day = 0 } }, speaker)
for _ = 1, 4 do NM.on_player_hit(victim, PCS[1]) end
check(#NM._N.said >= 1 and next(NM._N.cand) ~= nil, "B setup: nemesis holds a queued line and a candidate")
-- RelicRace: a champion set out
ticks(3, 50)
local R = S.ext.relicrace
local rj = C.read_json("relicrace.json", "ROOTDIR/build/KMM_Conductor/relicrace.json")
local cfid
for f, v in pairs(S.F) do if v.alive and not v.player and f ~= pf and C.fpos(f) then if not cfid or f < cfid then cfid = f end end end
local champ = { relic = rj.relics[1].sid, since = 500, untl = 100000, spawns = 0, last = -99, fails = 0, site = "Ruin", issued = 0 }
R.champ[cfid] = champ
local saved = { TR.request, TR.near, TR.tier_pick, math.random }
TR.request, TR.near, TR.tier_pick, math.random = capture, function() return true end, function() return 0 end, function(a, b) if a then return b and a or 1 end return 0 end
REQ = {}
KMM_RelicRace.visible_champ(C, R, 500, cfid, champ)
math.random = saved[4]
local cjob = REQ[1]
check(cjob ~= nil and cjob.tag == "relic_champ", "B setup: a champion squad is requested")
local cboss = CHAR("relicrace", "Champion", cfid, 300, 300)
local cpl = SQUAD("relicrace", cfid, "tpl_champ", { cboss })
tick(1)
if cjob then cjob.on_spawn({ cpl }, 0, 0, {}) end
check(KMM_RelicRace.rt.champ[cfid] ~= nil, "B setup: relicrace holds a champion")
-- Diplo: an open talk, an envoy token and a duel request waiting for its answer
local function seeker(nm)
  local c = CHAR("diplo", nm, "weak", PCS[1]:getPosition().x + 200, PCS[1]:getPosition().z, { skill = 35 })
  SQUAD("diplo", "weak", "tpl_seekers", { c })
  return c
end
local function SAY(sid, me, other)
  KMM_Diplo.on_line({ me = me, getSpeaker = function() return other end }, { getStringID = function() return sid end })
end
local leader = seeker("Seeker Chief")
ticks(4, 3)
SAY("open", PCS[1], leader)
SAY("prop", PCS[1], leader)
SAY("ask", PCS[1], leader)
check(KMM_Diplo.stats().tokens >= 1, "B setup: diplo gave an envoy token")
check(KMM_Diplo.world()[codes.duel_accept] == true, "B setup: a duel was asked and accepted")
check(next(KMM_Diplo.disabled()) == nil, "B setup: diplo runs")
TOUCHED = {}

-- the reload: every object dies, the gate closes on the engine's flag, no loadFromSerialise, the same state table
local ground = PCS[1]:getPosition()
local px, pz = ground.x, ground.z
free_world()
player(px, pz)
LOADING = true; ticks(2, 1)
LOADING = false; ticks(2, 20)
check(C.state() ~= S, "B: no loadFromSerialise, the epoch path gave the conductor a new state table (R1)")
SAY("commit", nil, nil)   -- a dialogue line with no speakers: the talk of the old world must not supply them
SAY("start", nil, nil)
ticks(12, 40)
TR.near = function() return true end
local keep_req = TR.request
TR.request = capture
KMM_RelicRace.visible_champ(C, R, 501, cfid, champ)
KMM_RelicRace.dig_dest(R, { dfid = cfid }, { sid = "ruin", x = px, z = pz })
TR.request, TR.near, TR.tier_pick = keep_req, saved[2], saved[3]
NM._tick(); KMM_Outlaws._tick(); KMM_Fates._tick(); KMM_Diplo._tick()
no_touch("B")
check(KMM_Outlaws.live()[hid] == nil and next(KMM_Fates.live()) == nil, "B: live entries of the old world are gone")
check(next(NM._N.cand) == nil, "B: fight candidates of the old world are gone")
check(KMM_Diplo.duel() == nil, "B: no duel from the old request")

---------------------------------------------------------------- C: a duel is on when the world is reloaded
local leader2 = seeker("Second Chief")
ticks(4, 3)
SAY("open", PCS[1], leader2); SAY("ask", PCS[1], leader2); SAY("start", PCS[1], leader2)
check(KMM_Diplo.duel() ~= nil, "C setup: a duel is on")
local void0 = KMM_Diplo.duel_stats().void
local g2 = PCS[1]:getPosition()
local qx, qz = g2.x, g2.z
TOUCHED = {}
free_world(); player(qx, qz)
LOADING = true; ticks(2, 1)
LOADING = false; ticks(2, 20)
ticks(6, 2)
no_touch("C")
check(KMM_Diplo.duel() == nil and KMM_Diplo.duel_stats().void == void0, "C: the duel is dropped with the old world, no outcome counted")

---------------------------------------------------------------- D: the load flag once stuck (gate ignores it), a later load still starts a new epoch
LOADING = true; ticks(10, 40)   -- far past stuck_s: from here the gate no longer waits for the flag
LOADING = false; ticks(2, 20)
local e_before = KMM_Gov.epoch()
LOADING = true; ticks(2, 1)
LOADING = false; ticks(2, 20)
check(KMM_Gov.epoch() == e_before + 1, "D: a load after a stuck flag advances the epoch once (" .. tostring(e_before) .. " -> " .. tostring(KMM_Gov.epoch()) .. ")")

---------------------------------------------------------------- the marks in debug.log
local fh = io.open("TMPDIR/debug.log", "r"); local log = fh and fh:read("*a") or ""; if fh then fh:close() end
local e1 = log:match("load gate: closed %(engine loading%) epoch (%d+)")
check(e1 ~= nil, "debug.log: the closed line carries the epoch")
local seen, last, grows = 0, 0, true
for e in log:gmatch("load gate: closed %([^%)]*%) epoch (%d+)") do seen = seen + 1; grows = grows and tonumber(e) > last; last = tonumber(e) end
check(seen >= 2 and grows, "debug.log: a growing epoch on every closed line (" .. seen .. ")")
check(log:find("epoch %d+: held hands valid 0/%d+") ~= nil, "debug.log: the first held handle of a new epoch is reported")
RESULT = #FAILS == 0 and ("OK " .. N) or ("FAIL " .. #FAILS .. "/" .. N .. ":\n  " .. table.concat(FAILS, "\n  "))
'''.replace("TMPDIR", TMP).replace("ROOTDIR", KMM_ROOT.replace("\\", "/")), "stale pointers")
L.lua_getfield(st, -10002, b"RESULT")
res = (L.lua_tolstring(st, -1, None) or b"no RESULT").decode("utf-8", "replace")
print(res)

# the lint rule of the same class (tools/build/lua_lint.py, held_ptr): what it must catch and what it must let pass
_kp_sys.path.append(_kp_os.path.join(KMM_ROOT, "tools", "build"))
import lua_lint  # noqa: E402

CATCH = ["local M = {}\nfunction M.f(pl) local lv = { pl = pl, t = 0 } M.live[1] = lv end",   # a record field
         "local N = { cand = {} }\nfunction N.f(ch) N.cand[1] = ch end",                      # a write by the value's name
         "local M = { rt = {} }\nfunction M.f(x) M.rt.leader = x.boss end",                   # a write by the field's name
         "local Q = {}\nfunction f(leader) Q[#Q + 1] = { who = leader } end"]                 # another field, a pointer value
PASS = ["local M = {}\nfunction M.f(pl) local g = { pl = pl }   -- ptr: frame (scratch)\nend",
        "local M = { live = {} }\nfunction M.f(k, h) M.live[k] = { key = k, hd = h } end",
        "function f(rec) local p = {}\n p.pl = rec.pl end",                                   # a table local to the call
        "local M = {}\nfunction M.f(pl) M.n = pl and 1 or 0\n M.pc = nil end"]
rule = getattr(lua_lint, "held_pointers", None)
missed = [s for s in CATCH if not (rule and rule("t.lua", lua_lint.tokens(s), s))]
noisy = [s for s in PASS if rule and rule("t.lua", lua_lint.tokens(s), s)]
for s in missed:
    print("FAIL lint held_ptr misses: " + s.replace("\n", " | "))
for s in noisy:
    print("FAIL lint held_ptr flags: " + s.replace("\n", " | "))
if not (missed or noisy):
    print("OK lint held_ptr %d caught, %d passed" % (len(CATCH), len(PASS)))
sys.exit(0 if res.startswith("OK") and not (missed or noisy) else 1)
