"""Poisoned-handle replay (26.11 crash: a Lua Platoon:getSquadLeader on a Platoon freed by a second in-session reload).
Loads every runtime script under the engine stubs, runs a world, then simulates a load twice (KMM_Gov.quiet = the load gate
closes and the world epoch advances). At each load every Platoon, Character and Building stub still reachable from a module
(its globals, upvalues, event handlers) turns into a poisoned stub: any field or method access records a touch and raises.
Then the world is rebuilt with new objects and every module ticks. A touch fails the test, naming the holder (module and
field path of the kept object) and the file:line that used it. Handles (HAND) resolve to nil once their object is poisoned.
python -I -X utf8 tools/test/test_handle_replay.py -> OK, exit code 1 on a touch. Writes only to a temp folder."""
import ctypes
import glob
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import lua_harness as lh  # noqa: E402

TMP = tempfile.mkdtemp(prefix="kmm_hr_").replace("\\", "/")
L, st = lh.open_lua()
run = lh.runner(L, st)
L.luaL_loadbuffer.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p]


def run_named(code, chunk):
    """Like run, but the chunk is named so a Lua traceback shows the file."""
    code = lh._own_tree(code)
    b = code.encode("utf-8")
    rc = L.luaL_loadbuffer(st, b, len(b), ("=" + chunk).encode()) or L.lua_pcall(st, 0, 0, 0)
    if rc:
        msg = L.lua_tolstring(st, -1, None)
        L.lua_settop(st, 0)
        raise RuntimeError(chunk + ": " + (msg.decode("utf-8", "replace") if msg else "?"))


run(lh.stubs(TMP), "stubs")

PRELUDE = r'''
TAGS = setmetatable({}, { __mode = "k" })   -- engine stub -> kind
TOUCH, TOUCHN = {}, 0
local function tag(o, kind) if type(o) == "table" then TAGS[o] = kind end; return o end
do   -- tag the stubs the way the engine would hand them out (every call a fresh or cached object)
  local mk, pf = MKCH, PLATOON
  function MKCH(nm, fid, x, z, opt)
    local c = mk(nm, fid, x, z, opt); tag(c, "Character")
    local gp = c.getPlatoon; c.getPlatoon = function(self) return tag(gp(self), "Platoon") end
    return c
  end
  function PLATOON(key, tsid) return tag(pf(key, tsid), "Platoon") end
  local ofac = FAC
  function FAC(id)
    local fresh = FACS[id] == nil
    local f = ofac(id)
    if fresh then
      local gn = f.warMgr.getNearestTown
      f.warMgr.getNearestTown = function(self, p) return tag(gn(self, p), "Building") end
    end
    return f
  end
  local og = getGameWorld
  function getGameWorld()
    local w = og(); local cr = w.theFactory.createRandomSquad
    w.theFactory.createRandomSquad = function(...) return tag(cr(...), "Platoon") end
    local base = w.getCharacterUpdateList
    w.getCharacterUpdateList = function(self) return SET_WITH_HAS(base(self)) end   -- the engine's set has has()
    return w
  end
end
'''
run(PRELUDE, "prelude")

LOADED, SKIPPED = [], []
for p in sorted(glob.glob(os.path.join(ROOT, "build", "KMM_*", "scripts", "init", "*.lua"))):
    try:
        run_named(open(p, encoding="utf-8").read(), os.path.basename(p))
        LOADED.append(os.path.basename(p))
    except RuntimeError as e:
        SKIPPED.append(str(e)[:120])

run_named(r'''
function WORLD(first)
  local C = KMM_Conductor
  C.cfg().params.runtime_off = {}; if KMM_Gov then KMM_Gov._off = nil end
  local O, T, NM = KMM_Outlaws, KMM_Traces, KMM_Nemesis
  local pf = C.cfg().player_faction
  if first then
    C.reset()
    local TP = C.cfg().params.traces
    TP.first_hour_traces = 0; TP.max_per_day = 1000; TP.max_queue = 1000; TP.arrive_enabled = false
    TP.bounty = { enabled = false }
    C.cfg().params.outlaws = { watch_s = 1e9, sdir = TMPDIR_LUA, spawn_p = 1, cd_h = 0, native_bounty = false }
    C.cfg().params.nemesis = { rival_p_spared = 1, rival_p_fled = 0, avenger_p = 1, cooldown_days = 0, follow_p = 1, say_delay_s = 1, linger_s = 30, ambient = false, company = false }
    MADE = {}
    local old = getGameWorld
    getGameWorld = function()   -- spawned squads: a leader with two members, in the engine's character list
      local w = old()
      w.theFactory.createRandomSquad = function(self, f, pos, ...)
        local key = "made_" .. (#MADE + 1)
        local leader = MKCH("Some Raider " .. key, f.id, pos.x, pos.z, { platoon = key, leader = true })
        leader.said, leader.mem = {}, {}
        leader.crimes = { unfairAddToBounty = function() end, getTotalBounty = function() return 0 end }
        function leader:setName(n) self.nm = n end
        function leader:say(s) self.said[#self.said + 1] = s end
        local pl = PLATOON(key)
        function pl:getActivePlatoon() return { setName = function() end } end
        pl.isDead = false
        local ms = { leader }
        for i = 2, 3 do ms[i] = MKCH("Raider" .. i .. key, f.id, pos.x + 20 * i, pos.z, { platoon = key }) end
        CHARS = CHARS or {}
        for _, m in ipairs(ms) do CHARS[#CHARS + 1] = m end
        MADE[#MADE + 1] = { pl = pl, leader = leader, fid = f.id }
        TAGS[pl] = "Platoon"
        return pl
      end
      return w
    end
    local RR = KMM_RelicRace
    if RR and RR.P then local P = RR.P; P.start_s = 0; P.check_s = 0; P.first_gap = { 0, 0 }; P.gap = { 2, 3 }; P.vis_chance = 1; P.vis_cd = 0; P.champ_spawn_cd = 1; P.ref2 = 1; P.ref3 = 1; P.vis_r = 400000; P.max_days = 8; P.sdir = TMPDIR_LUA end
    CharacterPerceptionTags_LongTerm = { LT_DEFEATED_MY_SQUAD_ONCE = 7, LT_KILLED_MY_FRIEND = 9 }
    KMM_Native = KMM_Native or { has_memory = function() return true end, remember_lt = function() return true end }
  end
  local D = O._M.data(C)
  if first then
    local RGN = {}; for nm in pairs(D.regions) do RGN[#RGN + 1] = nm end; table.sort(RGN)
    for _, nm in ipairs(RGN) do local r = D.regions[nm]; if #r.towns > 0 and #r.gangs > 0 then TOWN, GANG = r.towns[1], r.gangs[1]; break end end
  end
  local S = C.state()
  -- the player's squad: two members, the leader changes with each load
  LEADER_NO = (LEADER_NO or 0) + 1
  local p1 = MKCH("Beep", pf or "player", TOWN.x + 500, TOWN.z + 500, { player = true, platoon = "player_squad", leader = LEADER_NO % 2 == 1 })
  local p2 = MKCH("Boop", pf or "player", TOWN.x + 520, TOWN.z + 500, { player = true, platoon = "player_squad", leader = LEADER_NO % 2 == 0 })
  PCS = { p1, p2 }; CHARS = { p1, p2 }
  PC = p1
  -- squads of several factions near the player, a leader and members each
  local fk = {}; for fid in pairs(S.F) do fk[#fk + 1] = fid end; table.sort(fk)
  local n = 0
  for _, fid in ipairs(fk) do
    if n < 6 and S.F[fid].alive and not S.F[fid].player and fid ~= pf then
      n = n + 1
      for i = 1, 3 do CHARS[#CHARS + 1] = MKCH("npc" .. n .. "_" .. i, fid, TOWN.x + 700 + 60 * n, TOWN.z + 600 + 20 * i, { platoon = "sq" .. n .. "_" .. LEADER_NO, leader = i == 1, combat = n == 1 and i == 1 }) end
    end
  end
  -- a trader and a bandit leader for the first hits
  CHARS[#CHARS + 1] = MKCH("trader", GANG, TOWN.x + 600, TOWN.z + 600, { platoon = "traders1" })
  BANDIT = MKCH("Hungry Bandit" .. LEADER_NO, GANG, TOWN.x + 800, TOWN.z + 800, { down = true, platoon = "hb" .. LEADER_NO, leader = true })
  CHARS[#CHARS + 1] = BANDIT
  PICK = PICK or GANG
end
function DRIVE()   -- nemesis path as test_nemesis does it: spared -> rival born -> its squad spawns next to the player
  local NM, O = KMM_Nemesis, KMM_Outlaws
  local function step(n, dt, dd) for i = 1, n do CLOCK = CLOCK + dt; DAYV = DAYV + (dd or 0.0005); pcall(FIRE, "GameWorld::charsUpdate", {}) end end
  for i = 1, 3 do pcall(NM.on_player_hit, BANDIT, PC) end
  step(2, 50); BANDIT.isDown = function() return false end; step(3, 50)
  local r1 = NM.rivals()[1]
  if r1 then
    local px, pz = PC:getPosition().x, PC:getPosition().z
    for _, o in ipairs(O.wanted()) do if o ~= r1 then o.x = (o.x or 0) + 9e6 end end
    r1.x, r1.z, r1.sp = px + 300, pz + 300, -1000
    O._M.live = {}; O._M.pend = nil
    for i = 1, 40 do step(1, 80); if next(O._M.live) then break end end
  end
  step(120, 80, 0.25)   -- days pass: relic expeditions, champions, heroes, caravans
end
function TICKS(n, dt, dday)
  for i = 1, n do CLOCK = CLOCK + dt; DAYV = DAYV + dday; pcall(FIRE, "GameWorld::charsUpdate", {}) end
end
-- who holds what: walk from the module globals and the event handlers (their upvalues are the modules' locals)
function HOLDERS()
  local held, seen = {}, {}
  local function src(f) local i = debug.getinfo(f, "S"); return (i and i.source or "?"):gsub("^=", "") end
  local function walk(v, path, mod, depth)
    local tv = type(v)
    if tv ~= "table" and tv ~= "function" then return end
    if seen[v] or depth > 12 then return end
    seen[v] = true
    if tv == "table" then
      if TAGS[v] then held[v] = { path = path, mod = mod }; return end
      if v == TAGS or v == _G or v == package then return end
      for k, x in pairs(v) do
        local ks = (type(k) == "string" or type(k) == "number") and tostring(k) or type(k)
        if type(k) == "table" and TAGS[k] then held[k] = { path = path .. "{key}", mod = mod } end
        walk(x, path .. "." .. ks, mod, depth + 1)
      end
      local mt = getmetatable(v); if type(mt) == "table" then walk(mt, path .. ".<mt>", mod, depth + 1) end
    else
      if mod == nil or mod == "KMM_C_INT" then mod = src(v) end   -- a subscriber of the conductor: the file that defines it
      for i = 1, 60 do
        local n, x = debug.getupvalue(v, i)
        if not n then break end
        walk(x, path .. "^" .. n, mod, depth + 1)
      end
    end
  end
  for name, v in pairs(_G) do
    if type(name) == "string" and name:find("^KMM_") and type(v) == "table" and name ~= "KMM_TEST" then walk(v, name, name, 0) end
  end
  for ev, list in pairs(Events.h) do for i, f in ipairs(list) do walk(f, "handler[" .. ev .. "#" .. i .. "]", nil, 0) end end
  return held
end
function POISON(load_no)
  CHARS, PCS, PLATOONS = {}, {}, {}   -- the test world itself lets go of its objects; only the modules' own references remain
  collectgarbage(); collectgarbage()
  local held, n, nheld = HOLDERS(), 0, 0
  for o, kind in pairs(TAGS) do
    if rawget(o, "gone") then goto skip end   -- poisoned at an earlier load
    local h = held[o]; n = n + 1; if h then nheld = nheld + 1; KEPT = KEPT or {}; KEPT[#KEPT + 1] = load_no .. " " .. kind .. " " .. tostring(h.mod) .. " " .. h.path end
    local where = h and h.path or "(only a closure of a handle or the stubs)"
    local mod = h and h.mod or "?"
    for k in pairs(o) do rawset(o, k, nil) end
    local function hit(_, key)
      local tb = debug.traceback("", 2); local site = tb:match("([%w_]+%.lua:%d+)") or "?"
      for l in tb:gmatch("[^\n]+") do local s = l:match("([%w_]+%.lua:%d+)"); if s and s:find("^[Kk][Mm][Mm]") then site = s; break end end
      TOUCHN = TOUCHN + 1
      TOUCH[#TOUCH + 1] = { load = load_no, kind = kind, mod = mod, path = where, key = tostring(key), site = site }
      error("poisoned " .. kind .. " touched: " .. tostring(key), 2)
    end
    setmetatable(o, { __index = hit, __newindex = hit })
    rawset(o, "gone", true)   -- a handle to it resolves to nil
    ::skip::
  end
  return n, nheld
end
-- T-017 suspects: a duel at the load (Diplo X3), a cut under way (Cut kill and walk hands), a caged NPC (Tempo)
function SCEN_INIT()
  local C = KMM_Conductor
  local P = C.cfg().params
  P.guard = P.guard or {}; P.guard.debug_log = TMPDIR_LUA .. "scen_debug.log"
  local f = io.open(TMPDIR_LUA .. "settings.cfg", "w"); f:write("Dismemberment=1\n"); f:close()
  P.cut = P.cut or {}
  for k, v in pairs({ enabled = true, chance_harvest = 1, chance_maim = 1, arm_share = 0, settings_cfg = TMPDIR_LUA .. "settings.cfg", scan_s = 1, retry_s = 1,
                      faction_class = { kmm_bandit = "bandit", kmm_hunter = "hunter" }, say = false }) do P.cut[k] = v end
  SCENLOG = {}
  local fdat = loadfile("C:/KenshiModMap/build/KMM_Diplo/scripts/kmm_diplo_data.lua")
  DD = fdat and fdat() or nil
  DUEL_SIDS = {}
  if DD then for sid, m in pairs(DD.lines) do if m.role == "duel_ask" or m.role == "duel_start" then DUEL_SIDS[m.role] = sid end end end
end
function DECK(c, o)
  o = o or {}
  local no = function() return false end
  c.isWithThePlayer, c.isAnimal, c.isATrader, c.isLawEnforcement = no, no, no, no
  c.isBeingCarried, c.isKidnapped, c.isChainedMode = no, no, no
  c.amSomeoneWhoNeedsToEatToLive = function() return true end
  c.isSlave = function() return 0 end
  c.getRace = function() return {} end
  c.inSomething = o.cage and 2 or 0
  c.isDown = function() return c.ko or false end
  c.isUnconcious = function() return c.ko or false end
  c.isInCombatMode = function() return c.fighting or false end
  c.getStats = function() return { getOverallSkillLevel_0_100 = function() return o.skill or 40 end, calculateHungerMult = function() return 1 end } end
  c.crimes = { getTotalBounty = function() return o.bounty or 0 end }
  c.med = { hunger = o.hunger or 150, blood = 100, currentBleedRate = 0, robotLimbs = { getState = function() return 0 end },
            getMaxBlood = function() return 100 end, isProbablyDying = no, isInBloodlossTrauma = no, amputate = function() end }
  c.getMedical = function() return c.med end
  c.getInventory = function() return { getAllItems = function() return {} end, hasItemFunction = function() return o.kit or false end, addItem = function() end, equipItem = function() end } end
  c.getCarryingObject = function() return { isValid = no } end
  c.addOrder = function() c.orders = (c.orders or 0) + 1 end
  c.getMovementDirection = function() return { x = 0, y = 0, z = 0 } end
  c.say = function() end
  c.dialogue = { addConversation = function() end, getConversationList = function() return nil end }
  local pl = c:getPlatoon().me
  pl.getBlackboard = function() return { runAway = function() end, hasContractJob = no, getCurrentPackage = function() error("no package") end } end
  pl.getOwnerships = function() return { getMoney = function() return o.money or 5000 end } end
  c.getPlatoon = function() return { me = pl, getIsTrader = no } end
  return c
end
function SCEN()
  local px, pz = PC:getPosition().x, PC:getPosition().z
  for _, p in ipairs(PCS) do DECK(p, { skill = 40 }) end
  local n = LEADER_NO
  local function mk(nm, fid, dx, dz, o, opt) local c = MKCH(nm .. n, fid, px + dx, pz + dz, opt); CHARS[#CHARS + 1] = c; return DECK(c, o) end
  -- Tempo: a caged captive (not down), read twice with game hours between
  local cap = mk("Caged", "kmm_vict", 400, -200, { cage = true, hunger = 120 }, { platoon = "cg" .. n })
  TICKS(48, 1.0, 0.05)   -- the cursor reaches him once per ~18 ticks and reads him again with game hours in between
  -- Cut harvest: a poor bandit squad beat a victim, a free cutter stands within cut_r: the kill order and its hands
  local hv = mk("HarvV", "kmm_vict", 300, 300, { bounty = 500 }, { platoon = "hv" .. n })
  local hv2 = mk("HarvV2", "kmm_vict", 310, 300, {}, { platoon = "hv" .. n }); hv2.fighting = true
  local hw1 = mk("HarvW1", "kmm_bandit", 330, 300, { money = 100 }, { platoon = "hw" .. n, leader = true }); hw1.fighting = true
  local hw2 = mk("HarvW2", "kmm_bandit", 340, 300, { money = 100 }, { platoon = "hw" .. n })
  hv.lastGuyWhoDefeatedMe = hw1:getHandle()
  -- Cut maim: a hunter squad beat a skilled bountied victim, the cutter with a kit stands far: the walk order and its hands
  local mv = mk("MaimV", "kmm_vict", -300, 300, { bounty = 20000, skill = 90 }, { platoon = "mv" .. n })
  local mv2 = mk("MaimV2", "kmm_vict", -310, 300, {}, { platoon = "mv" .. n }); mv2.fighting = true
  local mw1 = mk("MaimW1", "kmm_hunter", -330, 300, { skill = 20, money = 100 }, { platoon = "mw" .. n, leader = true }); mw1.fighting = true
  local mw2 = mk("MaimW2", "kmm_hunter", -300, 560, { skill = 20, kit = true, money = 100 }, { platoon = "mw" .. n })
  mv.lastGuyWhoDefeatedMe = mw1:getHandle()
  -- Diplo: a prospector leader near the player
  local TPL = DD and DD.duel and DD.duel.prospectors and DD.duel.prospectors[1] or "TPL"
  local dl = mk("Duelist", "kmm_vict", 500, 100, { skill = 70 }, { platoon = "du" .. n, tsid = TPL, leader = true })
  TICKS(10, 1.0, 0.02)
  hv.ko, mv.ko = true, true
  TICKS(10, 1.0, 0.02)
  local C, Dm = KMM_Cut, KMM_Diplo
  local okw = 0; for _ in pairs(C._M.walk) do okw = okw + 1 end
  local okk = 0; for _ in pairs(C._M.kill) do okk = okk + 1 end
  local line = function(sid) return { getStringID = function() return sid end } end
  local dlg = { me = dl, getSpeaker = function() return PC end }
  local ds0 = Dm.duel_stats() or {}
  if DUEL_SIDS.duel_ask then pcall(Dm.on_line, dlg, line(DUEL_SIDS.duel_ask)) end
  if DUEL_SIDS.duel_start then pcall(Dm.on_line, dlg, line(DUEL_SIDS.duel_start)) end
  TICKS(3, 1.0, 0.02)
  local ds = Dm.duel_stats() or {}
  local hg = KMM_Tempo._hg
  SCENLOG[#SCENLOG + 1] = string.format("cut: walk %d kill %d harvest_order %s amputate %s treat_order %s candidates %s skips %s; diplo: offers %s asks %s starts %s duel %s; tempo: visited %s caged_unfed %s",
    okw, okk, tostring(C.stats().harvest_order), tostring(C.stats().amputate), tostring(C.stats().treat_order), tostring(C.stats().candidates),
    (function() local t = {}; for k, v in pairs(C._M.skips) do t[#t + 1] = k .. "=" .. v end; return table.concat(t, "|") end)(),
    tostring(ds.offers), tostring(ds.asks), tostring(ds.starts), tostring(Dm.duel() ~= nil), tostring(hg.stats.visited), tostring(hg.stats.caged_unfed))
  local nst = 0; for _ in pairs(hg.st) do nst = nst + 1 end
  SCENLOG[#SCENLOG + 1] = "tempo diag: cal " .. tostring(hg.cal) .. " errs " .. tostring(hg.errs) .. " last_err " .. tostring(hg.last_err) .. " cal_err " .. tostring(hg.cal_err) .. " st " .. nst .. " tick " .. tostring(hg.tick) .. " cursor " .. tostring(hg.cursor) .. " caged st " .. (function() local e = hg.st["h_Caged" .. n]; return e and ("t=" .. tostring(e.t) .. " seen=" .. tostring(e.seen) .. " caged=" .. tostring(e.caged) .. " cage_t=" .. tostring(e.cage_t)) or "none" end)() .. " visits_total " .. tostring(hg.visits_total) .. " h_now " .. tostring(getGameWorld():getTimeStamp_inGameHours():getTotalHours())
end

''', "helpers")

# positive control: a module that keeps a Platoon across the load and calls it on its tick must be caught
CANARY = os.environ.get("KMM_HR_CANARY", "1") == "1"
if CANARY:
    run_named(r'''
KMM_Canary = { keep = nil }
Events.on("GameWorld::charsUpdate", function()
  local ch = CHARS and CHARS[2]
  if not KMM_Canary.keep and ch then KMM_Canary.keep = ch:getPlatoon() end
  if KMM_Canary.keep and not KMM_Canary.stop then KMM_Canary.keep:getSquadLeader() end
end)
''', "KMM_Canary.lua")
run_named("TMPDIR_LUA = '%s/'" % TMP, "tmpdir")
run_named("WORLD(true); SCEN_INIT()", "world1")
run_named("TICKS(300, 1.0, 0.01); DRIVE(); TICKS(300, 1.0, 0.01)", "ticks0")
run_named("local n = 0; for _ in pairs(KMM_Outlaws.state().L) do n = n + 1 end; local live = 0; for _ in pairs(KMM_Outlaws._M.live) do live = live + 1 end; WSTAT = 'outlaws ' .. n .. ' live ' .. live .. ' spawned squads ' .. #MADE .. ' rivals ' .. #KMM_Nemesis.rivals() .. ' spawns ' .. #SPAWNS .. ' cand ' .. (function() local n = 0; for _ in pairs(KMM_Nemesis._N.cand or {}) do n = n + 1 end; return n end)()", "wstat")
for i in (1, 2):
    run_named("SCEN()", "scen%d" % i)
    run_named("KMM_Gov.quiet('test load %d'); local a, b = POISON(%d); POISONED_N = (POISONED_N or 0) + a; HELD_N = (HELD_N or 0) + b" % (i, i), "poison%d" % i)
    run_named("WORLD(false); CLOCK = CLOCK + 30; TICKS(200, 1.0, 0.01); DRIVE(); TICKS(200, 1.0, 0.01)", "ticks%d" % i)

# read the touches back through a file in TMP (no new ctypes accessors)
out = os.path.join(TMP, "touch.txt").replace("\\", "/")
run_named(r'''
local f = io.open("%s", "w")
local seen = {}
for _, t in ipairs(TOUCH) do
  local k = t.mod .. "|" .. t.path .. "|" .. t.key .. "|" .. t.site
  if not seen[k] then seen[k] = true; f:write(string.format("load %%d  module %%s  held in %%s  (%%s)  .%%s  used at %%s\n", t.load, t.mod, t.path, t.kind, t.key, t.site)) end
end
f:write("WSTAT " .. tostring(WSTAT) .. "\n")
f:write("POISONED " .. (POISONED_N or 0) .. " HELD " .. (HELD_N or 0) .. "\n")
for _, k in ipairs(KEPT or {}) do f:write("KEPT " .. k .. "\n") end
for _, l in ipairs(SCENLOG or {}) do f:write("SCEN " .. l .. "\n") end
f:write("TOTAL " .. TOUCHN .. "\n")
f:close()
''' % out, "report")
lines = open(out, encoding="utf-8").read().splitlines()
total = int(lines[-1].split()[1])
kept = [x for x in lines if x.startswith("KEPT ")]
scen = [x for x in lines if x.startswith("SCEN ")]
lines = [x for x in lines if not x.startswith("SCEN ")]
lines = [x for x in lines if not x.startswith("KEPT ")]
wstat = [x for x in lines if x.startswith("WSTAT ")]
lines = [x for x in lines if not x.startswith("WSTAT ")]
counts = lines[-2]
fails = lines[:-2]
print(chr(10) + "world before the loads:", wstat[0][6:])
for x in scen:
    print("before load:", x[5:])
print("scripts loaded: %d, not loaded: %s" % (len(LOADED), SKIPPED or "none"))
for ln in fails:
    print("FAIL:", ln)
print(counts.lower(), "(objects poisoned over both loads, of them found in a module)")
# per module: an object kept across a load, directly or only inside a handle stub (a handle is a value in the game), and touches after it
MODS = ["Outlaws", "Fates", "GangFate", "Nemesis", "RelicRace", "Diplo", "Cut", "Traces", "Tempo", "Gov", "Self", "Conductor"]
print("per module (direct = the module table holds the engine object itself; handle = only through a handle stub closure):")
for m in MODS:
    mine = [k.split(" ", 4) for k in kept]
    direct = [k[4] for k in mine if m.lower() in k[3].lower() and not ("getCharacter^" in k[4] or "isValid^" in k[4])]
    viahd = [k for k in mine if m.lower() in k[3].lower() and ("getCharacter^" in k[4] or "isValid^" in k[4])]
    tch = [ln for ln in fails if m.lower() in ln.lower() and "KMM_Canary" not in ln]
    print("  %-10s kept direct %d, via handle %d, touched after the load: %d%s" % (m, len(direct), len(viahd), len(tch), ("  e.g. " + direct[0]) if direct else ""))
for k in kept:
    print("kept across a load:", k[5:])
print("touches of a poisoned object: %d (%d distinct)" % (total, len(fails)))
if CANARY and not any("KMM_Canary" in ln for ln in fails):
    print("FAIL: the replay did not catch its own canary (the test cannot see a stale object)")
    sys.exit(1)
fails = [ln for ln in fails if "KMM_Canary" not in ln]
if fails:
    sys.exit(1)
print("OK")
