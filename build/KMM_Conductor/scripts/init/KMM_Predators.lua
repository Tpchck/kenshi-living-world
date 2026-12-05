-- KMM_Predators (2026-11-13): predator-prey cycle on the roads. A hot stretch (caravans on the way + the player's road memory) attracts bandits
-- hostile to the owner of the nearest town: an ambush "nest" forms on the stretch. Caravans (record S.roads.tr, unseen) lose cargo passing the stretch
-- (C.road_lost + C.loot_add), after a few days the town owner sends a clearing patrol, the nest disappears, the stretch cools, the cycle moves elsewhere.
-- Visible: player near the nest -> KMM_Traces.request (bandit ambush, tier by nest strength); near a clearing -> the owner's patrol.
-- State: S.ext.predators = { v, last, nests = {[stretch key] = {...}}, cool = {[key] = day}, hist = {...<=12}, stat = {} } (< 4 KB).
-- All under pcall; an error switches the module off until restart. Lazy start, no work at load.
-- Y4: the ambush holds the stretch with the whole squad for a limited time through a core job (Blackboard:addSquadJob + movement centre), then the vanilla package;
-- core refusal -> the old addOrder (block "AMBUSH JOB" below).
-- T-003 (pillar P2, outside the walls is dangerous for everyone; returned from 44459e8^, where it was a no-op since 16.11):
-- the crash 0xC0000005 in ZoneSmell::periodicUpdate came after our ZoneSmell:addSmell; every smell path is gone from this file
-- (no ZoneSmell call at all: bus smell, nest smell, smell_retract, M.smell/M.smell_level for Herds). Vanilla predators come by
-- their own bloodsmell. What stays: hot road sections grow bandit nests in the far world, caravans lose cargo there, the host
-- town clears the nest. Visible part (concept rule 2): ambush and cleaning patrol squads are persistent (KMM_Traces.request
-- persist=true) and run vanilla AI. The ambush goes after the weakest loaded NPC squad on the section (KMM_Traces.prey, vanilla
-- "Assault target squad"); with no weak squad it holds the section through the engine squad job (Y4) as before. The patrol
-- keeps its template package and gets the engine order to patrol the nest. Soul echo (S1) counts deaths from the deed bus and
-- its squads are persistent too. Switch: runtime_off "predators". Log: logs/predators.log.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local M = {}
local DISABLED = false
local LOGP = KMM_ROOT("C:/KenshiModMap/logs/predators.log")
local CFGP = { max_nests = 6, daily_chance = 0.4, hit_radius = 7000, vis_radius = 45000, bandit_range = 140000, rel_max = -10,
               patrol_min = 4, patrol_span = 4, patrol_days = 3, max_age = 22, cool_days = 14, max_per_fid = 2, vis_gap = 900, vis_per_day = 1, tick_gap = 5,
               loss_base = 0.15, loss_per_power = 0.12, loss_cap = 0.6, min_score = 1.0, cell_cool = 0.4, prey_r = 7000, prey_n = 2, sdir = KMM_ROOT("C:/KenshiModMap/state/"),
                              squadjob = false, hold_package = "2-KMM_Behavior.mod", hold_h = 6, hold_pp = 1, sq_max = 9, sq_scan = 800, sq_retry_s = 30, sq_grace_d = 3, sq_verify_h = 1, sq_drift_r = 3000 }
M.P = CFGP
local RT = {}      -- runtime: {[key] = os.clock of the last Traces call}
local STARTED = false

local function dlog(msg) pcall(function() local f = io.open(LOGP, "a"); if f then f:write(tostring(msg), "\n"); f:close() end end) end
-- HEALTH (2026-11-15): refusals go into the KMM_Gov core registry (keys KMM_Predators.module|smell|echo|squadjob|centermove): pause 1/5/30 min
-- and retry instead of "until restart". Permanent only when the engine has no API (noapi) or the crash guard fired (crash). Without Gov: old behaviour.
local function HG() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
local function h_up(k) local g = HG(); if not g then return true end; local ok, r = pcall(g.h_up, k); return (not ok) or r ~= false end
local function h_ok(k) local g = HG(); if g then pcall(g.h_ok, k) end end
local function h_off(k, why, kind) local g = HG(); if g and type(g.h_off) == "function" then pcall(g.h_off, k, why, kind) end end
-- refusal: t[f] = true; registry pause -> t[f .. "_p"] = key, returns seconds; without Gov -> nil (until restart)
local function down(t, f, key, err)
  t[f] = true
  local g, p = HG(), nil
  if g then local ok, r = pcall(g.h_fail, key, err); if ok then p = r end end
  if type(p) == "number" then t[f .. "_p"] = key; return p end
  t[f .. "_p"] = nil
  return nil
end
-- true = off now; pause expired -> flag cleared (one attempt)
local function live(t, f)
  if not t[f] then return false end
  local key = t[f .. "_p"]
  if key and h_up(key) then t[f], t[f .. "_p"] = false, nil; return false end
  return true
end
local function forever(t, f, key, why, kind) t[f], t[f .. "_p"] = true, nil; h_off(key, why, kind) end
local function wlog(what, p, err) dlog(what .. (p and (" failed, retry in " .. p .. " s: ") or " disabled until restart: ") .. tostring(err)) end
local MOD = { off = false }
local function is_off() DISABLED = live(MOD, "off"); return DISABLED end
local function off(why) local p = down(MOD, "off", "KMM_Predators.module", why); DISABLED = true; wlog("predators", p, why) end
local function guarded(nm, fn) return function(...) if is_off() then return end; local ok, er = pcall(fn, ...); if not ok then off(nm .. ": " .. tostring(er)) end end end

-- native call crash guard (pcall does not catch a native crash): lock before the call, removed after success.
-- A lock at start = the previous session crashed on this call -> the method is disabled for good (.off).
local PROBE = {}
-- review 2 R3: one crash lock helper. With KMM_Gov loaded the probes go through KMM_Gov.probe_ok / probe_call (the same
-- state/probe_<x>.lock / .off files, shared with KMM_Town addOrder and KMM_Self shelter); without it the own copy below.
local function GP() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.probe_ok) == "function" and type(g.probe_call) == "function" then return g end end
local function probe_ok(x)
  local g = GP(); if g then return g.probe_ok(x) end
  local st = PROBE[x]
  if st == nil then
    local sd = CFGP.sdir; local lock, offp = sd .. "probe_" .. x .. ".lock", CFGP.sdir .. "probe_" .. x .. ".off"
    st = true
    pcall(function()
      local f = io.open(offp, "r")
      if f then f:close(); st = false; return end
      f = io.open(lock, "r")
      if f then
        f:close(); st = false
        local o = io.open(offp, "w"); if o then o:write("disabled: previous session crashed in ", x); o:close() end
        os.remove(lock)
        dlog("native method " .. x .. " DISABLED forever: previous session crashed during the call (state/probe_" .. x .. ".off)")
      end
    end)
    PROBE[x] = st
  end
  return st
end
local function probe_call(x, fn)
  if not probe_ok(x) then return false end
  local g = GP(); if g then return g.probe_call(x, fn) end
  local lock = CFGP.sdir .. "probe_" .. x .. ".lock"
  local first = not PROBE[x .. "#done"]
  if first then pcall(function() local f = io.open(lock, "w"); if f then f:write(tostring(os.time())); f:close() end end) end
  local ok, er = pcall(fn)
  if first then pcall(os.remove, lock); PROBE[x .. "#done"] = true end
  return ok, er
end
-- order to a loaded squad: kind "hold" = HOLD_POSITION at the point, "patrol" = PATROL_TOWN at the point
local function order_squad(pls, x, z, kind)
  if not (rawget(_G, "TaskType") and pls) then return 0 end
  local tt = kind == "hold" and TaskType.HOLD_POSITION or TaskType.PATROL_TOWN
  if not tt then return 0 end
  local n = 0
  for _, pl in ipairs(pls) do
    local okl, leader = pcall(function() return pl:getSquadLeader() end)
    if okl and leader and type(leader) ~= "string" then
      if probe_call("addOrder", function() leader:addOrder(nil, tt, nil, false, true, { x = x, y = 0, z = z }) end) then n = n + 1 end
    end
  end
  return n
end
M.order_squad = order_squad
local function C_() return rawget(_G, "KMM_Conductor") end
local function T_() return rawget(_G, "KMM_Traces") end


-- T-003: no smell block (ZoneSmell:addSmell crashed ZoneSmell::periodicUpdate, 16.11). The deed bus feeds only the soul echo.
local function player_xyz()
  local ok, x, y, z, ch = pcall(function()
    for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local p = c:getPosition()
      if p then return p.x, p.y or 0, p.z, c end
    end
  end)
  if ok and x then return x, y, z, ch end
end
local function fobj(fid)
  if not fid then return nil end
  local ok, f = pcall(function() return getGameWorld().factionMgr:getFactionByStringID(fid) end)
  if ok and f and type(f) ~= "string" then return f end
end
-- number from rules/conductor.json params.predators, otherwise CFGP
function M.pp(k)
  local C = C_()
  local ok, v = pcall(function() return C.cfg().params.predators[k] end)
  if ok and v ~= nil then return v end
  return CFGP[k]
end
local EC   -- S1 echo of the fallen (below): count of deaths by place from the deed bus
local BUS = { sub = false }
local function on_bus_g(ev)   -- an error disables only the echo, not the module
  if is_off() then return end
  if EC and not live(EC, "off") then
    local oke, ee = pcall(EC.note, ev)
    if not oke then wlog("soul echo", down(EC, "off", "KMM_Predators.echo", ee), ee) end
  end
end
local function bus_subscribe(C)
  if BUS.sub or not C.subscribe then return end
  BUS.sub = true
  local ok = pcall(C.subscribe, "deed", on_bus_g)
  dlog("echo bus subscribed: " .. (ok and "deed" or "FAIL"))
end

-- Y4 (2026-11-15): AMBUSH JOB THROUGH THE CORE. A spawned ambush holds the road stretch with the whole squad for a limited time:
-- Blackboard:addSquadJob(SQUAD_LEADER and SQUAD_1, HOLD_POSITION, leader handle, TP_URGENT, 1, TARGET_SELF/TARGET_LEADER, TEE_REMOVE_WHOLE_SQUADS,
-- start hour, end hour) + on the leader AI:setCenterOfMovement(nest point) and setManuveringFreedomLevel(STAY_CLOSE).
-- Job registry (review batch7 M3) is in the save: C.state().ext.pred_sq = { { k = platoon key, f = fid, p = package, t0, till, x, z, cm, cx/cy/cz, mv }, ... }
-- (strings and numbers, no pointers between ticks). The engine writes board jobs into the save (Blackboard::_serialiseJobList), so the job is always
-- removed: by term (hold_h + hold_pp*power game hours), ceiling sq_max, clock rollback; records from a save (after a load or world change) - at the first
-- time the squad is found. Squad not found (unloaded) - retry every sq_retry_s until sq_grace_d days have passed after the term.
-- Removal (M4): clearAllTheJobs always; replaceAIPackage(the package at spawn, otherwise the current one at removal time); for the leader - the previous movement centre and
-- freedom level (AI.centerOfMovement / AI.ordersMovement, read before the job), if unreadable - the centre at the leader and ROAM_FAR.
-- Probe (M5): registration (more jobs on the board) -> "squadjob registered"; no growth or the call failed -> "squadjob FAIL", job switched off until
-- restart, ambush the old way (addOrder HOLD_POSITION). Work: after sq_verify_h hours the leader is within sq_drift_r of the point -> "squadjob ok",
-- left -> "squadjob drift" and addOrder to this squad; two departures without confirmed work -> job switched off until restart.
-- Player deeds without witnesses (deed.witnessed == false, Y1) do not call an ambush: the ambush comes only from the nest (visible), smell is a physical trail.
-- ? units of startTime/endTime (we take the hour of day 0..23, like the FCS package task schedule); ? stability of the platoon key across a save;
-- ? members other than the leader stay at the centre through the squad job (they cannot be listed from Lua: characterHandles is lightuserdata).
local SQ = { off = false, cm_off = false, tick_off = false, live = {}, S = nil,
             fresh = setmetatable({}, { __mode = "k" }), try = setmetatable({}, { __mode = "k" }), vt = setmetatable({}, { __mode = "k" }),
             st = { reg = 0, work = 0, drift = 0, fail = 0, skip = 0, fb = 0, rel = 0, gone = 0, drop = 0, load = 0 } }
local function enum(path, nm, dflt)   -- an enum value from the KenshiLua tables (EnumsReference) or a fallback number
  local ok, v = pcall(function() local t = _G; for part in path:gmatch("[^.]+") do t = t[part] end; return t[nm] end)
  return (ok and type(v) == "number") and v or dflt
end
local function sq_jobs(board)   -- number of squad jobs on the board or nil (fields are not read)
  local ok, n = pcall(function() return #board.squadJobs + #board.squadJobs2 + #board.leaderJobs end)
  if ok and type(n) == "number" then return n end
end
-- registry of the current world; a new C.state() table (load/world change) -> its records from the save are "not ours": removed when first found
local function sq_list(C)
  local S = C.state(); if not S then return nil end
  S.ext = S.ext or {}
  local ep = 0   -- T-017: the world epoch of the load gate
  pcall(function() ep = rawget(_G, "KMM_Gov").epoch() end)
  if SQ.S ~= S or SQ.E ~= ep then
    SQ.S, SQ.E = S, ep; SQ.fresh, SQ.try, SQ.vt = setmetatable({}, { __mode = "k" }), setmetatable({}, { __mode = "k" }), setmetatable({}, { __mode = "k" })
    local q, ok = S.ext.pred_sq, {}
    if type(q) == "table" then
      for _, r in ipairs(q) do
        if type(r) == "table" and type(r.k) == "string" and type(r.t0) == "number" and type(r.till) == "number" then ok[#ok + 1] = r end
      end
    end
    S.ext.pred_sq = ok
    if #ok > 0 then dlog(string.format("squadjob: world loaded with %d holds from the save -> release when each squad is found", #ok)) end
  end
  if type(S.ext.pred_sq) ~= "table" then S.ext.pred_sq = {} end
  SQ.live = S.ext.pred_sq
  return SQ.live
end
-- T-003 review 2 R1: the engine reuses platoon keys "<Faction>_<N>": a row keeps the squad template sid (ts) and a platoon is
-- ours only with the same template (as NAT.find in Traces); a row without ts (an older save) matches nothing, so a foreign squad
-- is never cleared, its hold just ends at its hour and the row goes after sq_grace_d.
local function plat_tsid(pl) local ok, s = pcall(function() local tp = pl.squadTemplate; return tp and tp.stringID end); return ok and type(s) == "string" and s ~= "" and s or nil end
local function sq_find(fid, key, ts, loose)   -- the loaded platoon of a faction by key and template (<= sq_scan) or nil
  if not ts and not loose then return nil end   -- loose: only a liveness count (soul echo), a row without the template matches by key
  local fo = fobj(fid); if not fo then return nil end
  local ok, lst = pcall(function() return fo:getActivePlatoons() end)
  if not (ok and lst) then return nil end
  local n = 0
  pcall(function() n = #lst end)
  for i = 1, math.min(n, CFGP.sq_scan or 800) do
    local okp, pl = pcall(function() return lst[i] end)
    if okp and pl then
      local okk, k = pcall(function() return pl:getPlatoonStringID() end)
      if okk and k == key and (ts == nil or plat_tsid(pl) == ts) then return pl end
    end
  end
end
local function leader_ai(pl)   -- the leader and his AI (or nil)
  local okl, leader = pcall(function() return pl:getSquadLeader() end)
  if not (okl and leader and type(leader) ~= "string") then return nil end
  local oka, ai = pcall(function() return leader:getAI() end)
  if oka and ai and type(ai) ~= "string" then return leader, ai end
  return leader, nil
end
-- remove the job from a loaded squad: true; squad not found -> false (no engine calls)
function SQ.release(r, why)
  local pl = sq_find(r.f, r.k, r.ts)
  if not pl then return false end
  local parts = {}
  local okb, board = pcall(function() return pl:getBlackboard() end)
  if okb and board and type(board) ~= "string" then
    if r.m ~= "pkg" then   -- a package hold added no squad jobs: nothing to clear
      local okc = probe_call("clearJobs", function() board:clearAllTheJobs() end)
      parts[#parts + 1] = "jobs " .. (okc and "cleared" or "FAIL")
    end
    local gd, src
    if r.p then
      pcall(function() gd = getGameWorld().gamedata:getData(r.p, enum("itemType", "AI_PACKAGE", 72)) end)
      src = r.p
    end
    if not gd and r.m ~= "pkg" then   -- review 3 S3: in package mode the current package is the hold package itself, never "current"
      pcall(function() gd = board:getCurrentPackage().packageData end)
      src = "current" .. (r.p and (" (" .. r.p .. " no data)") or "")
    end
    if gd and type(gd) ~= "string" then
      local okr = probe_call("pred_pkg", function() board:replaceAIPackage(gd) end)
      parts[#parts + 1] = "pkg " .. src .. (okr and " ok" or " FAIL")
    else parts[#parts + 1] = "pkg unknown" end
  else parts[#parts + 1] = "no blackboard" end
  if r.cm and not live(SQ, "cm_off") then
    local leader, ai = leader_ai(pl)
    if ai then
      local cen, how
      if type(r.cx) == "number" and type(r.cz) == "number" then cen, how = { x = r.cx, y = r.cy or 0, z = r.cz }, "saved"
      else
        pcall(function() local p = leader:getPosition(); if p and p.x then cen = { x = p.x, y = p.y or 0, z = p.z } end end)
        how = cen and "leader" or "?"
      end
      local mv = (type(r.mv) == "number") and r.mv or enum("AI.AIManuverabilityOrders", "ROAM_FAR", 2)
      local okf = probe_call("centerMove", function()
        if cen then ai:setCenterOfMovement(cen) end
        ai:setManuveringFreedomLevel(mv)
      end)
      parts[#parts + 1] = string.format("center %s move %d%s %s", how, mv, type(r.mv) == "number" and "" or " (ROAM_FAR)", okf and "ok" or "FAIL")
    else parts[#parts + 1] = "center: no ai" end
  end
  SQ.st.rel = SQ.st.rel + 1
  dlog(string.format("squadjob release key=%s (%s): %s", r.k, why, table.concat(parts, "; ")))
  return true
end
-- -> "ok" | "skip" (squad not ready: fallback without disabling) | "fail" (API: job disabled until restart), reason
-- T-003 review 2 R7: addSquadJob never ran in game (no "squadjob ok" line). The road is held by a vanilla lever that works in game:
-- replaceAIPackage(hold_package) = own AI_PACKAGE "KMM hold the road" of stream behavior (vanilla looting patrol with the leader goal
-- Hold position, off-screen NONE); release gives the package of the spawn back (row p). The squad job path stays only behind
-- params squadjob = true (to be set after a "squadjob ok" line). Row mode m = "pkg" | "job".
function SQ.hold(pl, x, z, hours, fid, C)
  if live(SQ, "off") then return "skip", "off" end
  local job = CFGP.squadjob == true
  local okl, leader = pcall(function() return pl:getSquadLeader() end)
  if not (okl and leader and type(leader) ~= "string") then return "skip", "no leader" end
  local okb, board = pcall(function() return pl:getBlackboard() end)
  if not (okb and board and type(board) ~= "string") then return "skip", "no blackboard" end
  local okk, key = pcall(function() return pl:getPlatoonStringID() end)
  if not (okk and type(key) == "string" and key ~= "") then return "skip", "no platoon key" end
  local okh, h = pcall(function() return leader:getHandle() end)
  if not (okh and h) then return "skip", "no leader handle" end
  local ts = plat_tsid(pl)
  if not ts then return "skip", "no squad template" end
  local list = sq_list(C); if not list then return "skip", "no state" end
  local psid
  pcall(function() local s = board:getCurrentPackage().packageData.stringID; if type(s) == "string" and s ~= "" then psid = s end end)
  if not job and not psid then return "skip", "no current package" end   -- review 3 S3: nothing to give back -> no package hold
  local y = 0
  pcall(function() y = leader:getPosition().y or 0 end)
  local _, ai = leader_ai(pl)
  local cx, cy, cz, mv   -- the leader's previous movement (before the job) - for removal
  if ai then
    pcall(function() local c = ai.centerOfMovement; if c and type(c.x) == "number" and type(c.z) == "number" then cx, cy, cz = c.x, c.y or 0, c.z end end)
    pcall(function() local m = ai.ordersMovement; if type(m) == "number" then mv = m end end)
  end
  local d = C.day()
  local h0 = math.floor((d % 1) * 24) % 24
  local h1 = (h0 + math.max(1, math.ceil(hours))) % 24
  local n0, n1
  if not job then
    local gd
    pcall(function() gd = getGameWorld().gamedata:getData(CFGP.hold_package, enum("itemType", "AI_PACKAGE", 72)) end)
    if not gd or type(gd) == "string" then return "skip", "no hold package " .. tostring(CFGP.hold_package) end
    local okr, er = probe_call("pred_pkg", function() board:replaceAIPackage(gd) end)
    if not okr then
      SQ.st.fail = SQ.st.fail + 1
      local why = tostring(er or "probe off (state/probe_pred_pkg.off)")
      dlog(string.format("hold FAIL key=%s fid=%s: replaceAIPackage %s: %s -> addOrder fallback", key, tostring(fid), tostring(CFGP.hold_package), why))
      return "fail", why
    end
  end
  local tt, pri, tee = enum("TaskType", "HOLD_POSITION", 30), enum("taskPriority", "TP_URGENT", 3), enum("TaskEndEvent", "TEE_REMOVE_WHOLE_SQUADS", 2)
  if job then n0 = sq_jobs(board) end
  local ok, er = true, nil
  if job then ok, er = probe_call("squadJob", function()
    board:addSquadJob(enum("SquadMemberType", "SQUAD_LEADER", 2), tt, h, pri, 1.0, enum("TaskTargetType", "TARGET_SELF", 1), tee, h0, h1)
    board:addSquadJob(enum("SquadMemberType", "SQUAD_1", 0), tt, h, pri, 1.0, enum("TaskTargetType", "TARGET_LEADER", 2), tee, h0, h1)
  end) end
  n1 = (job and ok) and sq_jobs(board) or nil
  if job and (not ok or (n0 and n1 and n1 <= n0)) then
    SQ.st.fail = SQ.st.fail + 1
    local why = ok and string.format("jobs on board %d -> %d (not registered)", n0, n1) or tostring(er or "probe off (state/probe_squadJob.off)")
    local p
    if not probe_ok("squadJob") then forever(SQ, "off", "KMM_Predators.squadjob", why, "crash") else p = down(SQ, "off", "KMM_Predators.squadjob", why) end
    dlog(string.format("squadjob FAIL key=%s fid=%s: %s -> squad jobs %s, addOrder fallback", key, tostring(fid), why,
         p and ("paused " .. p .. " s") or "off until restart"))
    return "fail", why
  end
  if job then h_ok("KMM_Predators.squadjob") end
  local cm = "off"
  if not live(SQ, "cm_off") then
    if ai then
      local okc, ec = probe_call("centerMove", function()
        ai:setCenterOfMovement({ x = x, y = y, z = z })
        ai:setManuveringFreedomLevel(enum("AI.AIManuverabilityOrders", "STAY_CLOSE", 1))
      end)
      if okc then cm = "ok"; h_ok("KMM_Predators.centermove")
      else
        if probe_ok("centerMove") then down(SQ, "cm_off", "KMM_Predators.centermove", ec)
        else forever(SQ, "cm_off", "KMM_Predators.centermove", "crash lock state/probe_centerMove.off", "crash") end
        cm = "FAIL " .. tostring(ec or "probe off")
      end
    else cm = "no ai" end
  end
  local r = { k = key, f = fid, ts = ts, m = job and "job" or "pkg", p = psid, t0 = d, till = d + hours / 24, x = x, z = z, cm = (cm == "ok") or nil,
              cx = cx, cy = cy, cz = cz, mv = mv }
  list[#list + 1] = r; SQ.fresh[r] = true
  while #list > (CFGP.sq_max or 9) do   -- ceiling: the oldest job is removed, not forgotten
    local old = table.remove(list, 1); SQ.st.drop = SQ.st.drop + 1
    if not SQ.release(old, "cap") then dlog("squadjob: cap " .. tostring(CFGP.sq_max) .. ", squad " .. tostring(old.k) .. " not loaded - hold left to its end hour") end
  end
  SQ.st.reg = SQ.st.reg + 1
  dlog(string.format("%s registered key=%s fid=%s hold=%.1fh hours %d-%d jobs=%s->%s center=%s prev=%s pkg=%s", job and "squadjob" or "hold (package " .. tostring(CFGP.hold_package) .. ")",
       key, tostring(fid), hours, h0, h1, tostring(n0 or "-"), tostring(n1 or "-"), cm, (cx and string.format("%d,%d", math.floor(cx), math.floor(cz)) or "?") .. "/" .. tostring(mv or "?"),
       tostring(psid or "?")))
  return "ok"
end
-- work check: the leader is at the point after sq_verify_h hours -> "ok"; left -> addOrder (fallback) to this squad
local function sq_verify(r, pl, d)
  local leader = leader_ai(pl)
  local x, z
  if leader then pcall(function() local p = leader:getPosition(); x, z = p.x, p.z end) end
  if type(x) ~= "number" or type(z) ~= "number" then return end
  local dd = math.sqrt((x - r.x) ^ 2 + (z - r.z) ^ 2)
  local hh = (d - r.t0) * 24
  if dd <= (CFGP.sq_drift_r or 3000) then
    r.v = "ok"; SQ.st.work = SQ.st.work + 1
    dlog(string.format("%s ok key=%s fid=%s: leader %.0f from the point after %.1fh (%s holds)", r.m == "pkg" and "hold" or "squadjob", r.k, tostring(r.f), dd, hh,
         r.m == "pkg" and "package" or "job"))
  else
    r.v = "drift"; SQ.st.drift = SQ.st.drift + 1
    local n = order_squad({ pl }, r.x, r.z, "hold"); SQ.st.fb = SQ.st.fb + 1
    dlog(string.format("%s drift key=%s fid=%s: leader %.0f from the point after %.1fh -> addOrder HOLD_POSITION %d/1", r.m == "pkg" and "hold" or "squadjob",
         r.k, tostring(r.f), dd, hh, n))
    if SQ.st.drift >= 2 and SQ.st.work == 0 and not SQ.off then
      local why = "jobs register but do not hold (" .. SQ.st.drift .. " drifts, 0 ok)"
      local p = down(SQ, "off", "KMM_Predators.squadjob", why)
      dlog("squadjob: " .. why .. " -> squad jobs " .. (p and ("paused " .. p .. " s") or "off until restart") .. ", addOrder")
    end
  end
end
-- review 3 S3: the ambush squads are persistent squads of Traces (T.request persist): registered = alive or not lost yet
local function sq_alive(k)
  local T = rawget(_G, "KMM_Traces")
  if not (T and T.persistent) then return false end
  local ok, has = pcall(T.persistent, k)
  return ok and has == true
end
function SQ.tick(C)
  local list = sq_list(C)
  if not list or #list == 0 then return end
  local d, now, keep = C.day(), os.clock(), {}
  local gap, grace = CFGP.sq_retry_s or 30, CFGP.sq_grace_d or 3
  for _, r in ipairs(list) do
    local fresh, drop = SQ.fresh[r], false
    local t = SQ.try[r]   -- retry of removal (squad not found) no more often than gap
    local due = not t or now - t >= gap or now < t
    local why = fresh and "time" or "load"
    if d < r.t0 then   -- clock rollback: remove now, if not found - forget (package job: wait, see below)
      if SQ.release(r, "clock") then drop = true; SQ.st.drop = SQ.st.drop + 1
      elseif r.m == "pkg" then r.t0, r.till = d, d; SQ.fresh[r] = true   -- review 3 S3: the hold package stays on the squad until it is given back
      else drop = true; SQ.st.drop = SQ.st.drop + 1; dlog("squadjob: clock went back, squad " .. r.k .. " not loaded - hold dropped") end
    elseif d >= r.till or not fresh then
      if due then
        SQ.try[r] = now
        if SQ.release(r, why) then
          drop = true; if not fresh then SQ.st.load = SQ.st.load + 1 end
        elseif r.m == "pkg" and sq_alive(r.k) then   -- review 3 S3: a package hold is kept until the squad is found or Traces says dead/lost
          if not r.w then r.w = true; dlog(string.format("hold release key=%s (%s): squad not loaded - kept until found (persistent squad of Traces)", r.k, why)) end
        elseif d > r.till + grace then
          drop = true; SQ.st.gone = SQ.st.gone + 1
          dlog(string.format("squadjob release key=%s (%s): squad gone (unloaded/dead) %d days past the end, nothing to undo", r.k, why, grace))
        elseif not r.w then
          r.w = true
          dlog(string.format("squadjob release key=%s (%s): squad not loaded - retry when found, until day %.1f", r.k, why, r.till + grace))
        end
      end
    elseif not r.v and d >= r.t0 + (CFGP.sq_verify_h or 1) / 24 and (not SQ.vt[r] or now - SQ.vt[r] >= gap or now < SQ.vt[r]) then
      SQ.vt[r] = now
      local pl = sq_find(r.f, r.k, r.ts)
      if pl then sq_verify(r, pl, d) end
    end
    if not drop then keep[#keep + 1] = r end
  end
  for i = #list, 1, -1 do list[i] = nil end
  for i, r in ipairs(keep) do list[i] = r end
end
-- C6: the one "pack after prey" sequence (prey lookup, assault package, log, request). Callers keep their own cooldown and bookkeeping.
-- spec = { x, z, r, n, skip = {fid=true}, job = Traces job (without target_handle/pkg), need_prey = bool, say = function(info) -> log text }
-- returns ok, prey_handle, info; with need_prey and no weak prey nothing is requested (ok nil, prey nil).
function M.beast_pack(spec)
  local T = T_(); if not (T and T.request and spec and spec.job) then return nil end
  local ph, info
  if T.prey then local okp, a1, a2 = pcall(T.prey, spec.x, spec.z, spec.r, spec.n, spec.skip); if okp then ph, info = a1, a2 end end
  if not ph and spec.need_prey then return nil end
  if ph then
    spec.job.target_handle, spec.job.pkg = ph, "assault"
    if spec.say then local oks, txt = pcall(spec.say, info); if oks and txt then dlog(txt) end end
  end
  return T.request(spec.job), ph, info
end
-- on_spawn of an ambush: a core job for every squad, whoever did not accept - the old addOrder
function M.ambush_hold(pls, x, z, hours, fid)
  local C = C_(); if not (C and C.day and C.state) then return order_squad(pls, x, z, "hold") end
  local fb, why = {}, nil
  for _, pl in ipairs(pls or {}) do
    local okc, res, w = pcall(SQ.hold, pl, x, z, hours, fid, C)
    if not okc then
      SQ.st.fail = SQ.st.fail + 1
      local p = down(SQ, "off", "KMM_Predators.squadjob", res)
      dlog("squadjob FAIL (error): " .. tostring(res) .. " -> squad jobs " .. (p and ("paused " .. p .. " s") or "off until restart")); res, w = "fail", res
    end
    if res ~= "ok" then fb[#fb + 1] = pl; why = w; if res == "skip" then SQ.st.skip = SQ.st.skip + 1 end end
  end
  if #fb > 0 then
    local n = order_squad(fb, x, z, "hold")
    SQ.st.fb = SQ.st.fb + #fb
    dlog(string.format("squadjob fallback addOrder %d/%d squads (%s)", n, #fb, tostring(why)))
  end
end
M.sq = SQ

local function slot(C)
  local S = C.state(); if not S then return nil end
  S.ext = S.ext or {}
  local e = S.ext.predators
  if type(e) ~= "table" then e = {}; S.ext.predators = e end
  e.v = e.v or 1; e.last = e.last or -1; e.nests = type(e.nests) == "table" and e.nests or {}
  e.cool = type(e.cool) == "table" and e.cool or {}; e.hist = type(e.hist) == "table" and e.hist or {}
  e.stat = type(e.stat) == "table" and e.stat or {}
  return e
end
local function stat(e, k, n) e.stat[k] = (e.stat[k] or 0) + (n or 1) end
local function hist(e, day, kind, text) e.hist[#e.hist + 1] = { d = math.floor(day), k = kind, t = text }; while #e.hist > 12 do table.remove(e.hist, 1) end end
local function dist(ax, az, bx, bz) return math.sqrt((ax - bx) ^ 2 + (az - bz) ^ 2) end
local function seg_dist(px, pz, ax, az, bx, bz)
  local dx, dz = bx - ax, bz - az
  local l2 = dx * dx + dz * dz
  local t = l2 > 0 and math.max(0, math.min(1, ((px - ax) * dx + (pz - az) * dz) / l2)) or 0
  return dist(px, pz, ax + dx * t, az + dz * t)
end
local function ncount(t) local n = 0; for _ in pairs(t) do n = n + 1 end; return n end
local function key_of(a, b) if a > b then a, b = b, a end return a .. "|" .. b end

local function towns_map(C)
  local m, list = {}, C.towns() or {}
  for _, t in ipairs(list) do if t.x and t.z then m[t.sid] = t end end
  return m, list
end
local function nearest_town(list, x, z, owned)
  local best, bd
  for _, t in ipairs(list) do
    if t.x and (not owned or t.owner) then local d = dist(x, z, t.x, t.z); if not bd or d < bd then best, bd = t, d end end
  end
  return best, bd
end

local TRF
local function traces_json(C)
  if TRF == nil then TRF = C.read_json("traces.json", "C:/KenshiModMap/build/KMM_Conductor/traces.json") or false end
  return TRF
end

-- stretch candidates: town pairs; score = number of caravans on the way + route heat
local function candidates(C, e, tm, list)
  local out, seen = {}, {}
  local function add(a, b, sc)
    if a == b or not (tm[a] and tm[b]) then return end
    local k = key_of(a, b)
    if e.nests[k] or (e.cool[k] and e.cool[k] > C.day()) then return end
    local o = seen[k]
    if o then o.score = o.score + sc; return end
    o = { key = k, a = a, b = b, score = sc }; seen[k] = o; out[#out + 1] = o
  end
  local rs = C.road_state and C.road_state()
  for _, tr in pairs(rs and rs.tr or {}) do
    if tr.k == "caravan" and tr.from and tr.to and not tr.vis and tm[tr.from] and tm[tr.to] then
      add(tr.from, tr.to, 1 + C.road_route_heat(tm[tr.from].x, tm[tr.from].z, tm[tr.to].x, tm[tr.to].z) * 0.25)
    end
  end
  local cell = ((C.cfg().params or {}).roads or {}).cell or 8000
  local g = C.road_grid() or {}
  for i = 1, math.min(3, #g) do
    local cx, cz = tostring(g[i].key):match("^(-?%d+):(-?%d+)$")
    if cx and g[i].w >= 1.5 then
      local x, z = (tonumber(cx) + 0.5) * cell, (tonumber(cz) + 0.5) * cell
      local best, second
      for _, t in ipairs(list) do
        if t.x then
          local d = dist(x, z, t.x, t.z)
          if not best or d < best.d then second = best; best = { t = t, d = d } elseif not second or d < second.d then second = { t = t, d = d } end
        end
      end
      if best and second then add(best.t.sid, second.t.sid, g[i].w * 0.3) end
    end
  end
  table.sort(out, function(p, q) if p.score ~= q.score then return p.score > q.score end return p.key < q.key end)
  return out
end

local function pick_bandit(C, e, nx, nz, owner)
  local tr = traces_json(C); if not tr then return nil end
  local per = {}
  for _, n in pairs(e.nests) do per[n.fid] = (per[n.fid] or 0) + 1 end
  local best, bd
  for fid, c in pairs(C.cfg().factions or {}) do
    if c.arch == "bandit" and tr.factions[fid] and C.alive(fid) and fid ~= owner and (per[fid] or 0) < CFGP.max_per_fid and C.rel(fid, owner) <= CFGP.rel_max then
      local fx, fz = C.fpos(fid)
      if fx then local d = dist(fx, fz, nx, nz); if d <= CFGP.bandit_range and (not bd or d < bd or (d == bd and fid < best)) then best, bd = fid, d end end
    end
  end
  return best
end

local function found(C, e, day, tm, list)
  if ncount(e.nests) >= CFGP.max_nests then return end
  if math.random() >= CFGP.daily_chance then return end
  for _, c in ipairs(candidates(C, e, tm, list)) do
    if c.score < CFGP.min_score then break end
    local A, B = tm[c.a], tm[c.b]
    local f = 0.35 + math.random() * 0.3
    local nx, nz = A.x + (B.x - A.x) * f, A.z + (B.z - A.z) * f
    local near = (dist(nx, nz, A.x, A.z) <= dist(nx, nz, B.x, B.z)) and A or B
    local owner = near.owner
    local bf = owner and pick_bandit(C, e, nx, nz, owner)
    if bf then
      e.nests[c.key] = { a = c.a, b = c.b, x = nx, z = nz, fid = bf, owner = owner, power = 1, born = day, loot = 0, raids = 0,
                         pw = CFGP.patrol_min + math.floor(math.random() * CFGP.patrol_span) }
      stat(e, "nests")
      local bname = (C.name_known or C.name)(bf)   -- no faction name: the nest stays, the news is not told (T-011 A1)
      local txt = string.format("A band%s has taken the road between %s and %s.", bname and (" of " .. bname) or "", A.name or A.sid, B.name or B.sid)
      hist(e, day, "nest", txt)
      if bname then C.emit({ type = "predator_nest", a = bf, b = owner, town_sid = near.sid, town_name = near.name, text = txt }) else stat(e, "nest_untold") end
      return
    end
  end
end

-- exit wave 3: a far robbery leaves a wrecked-caravan trace. Traces kind "waylay" (queued until the cell loads): robbers of the nest
-- fall on the victim's caravan between its towns. Traces rejected -> counter, the number path above stays.
local function waylay_trace(C, e, n, victim, A, B, cnt)
  local T = T_(); if not (T and T.request) then return end
  local ok, acc = pcall(T.request, { tag = "waylay", fid = n.fid, to_fid = victim, from_x = n.x, from_z = n.z, to_x = (A.x + B.x) / 2, to_z = (A.z + B.z) / 2, tsid = (A.owner == victim and A.sid) or (B.owner == victim and B.sid) or nil,   -- ptr: key (faction ids)
                                     cargo = cnt, why = "predator_raid" })
  if ok and acc then stat(e, "waylay_queued"); dlog(string.format("acted waylay: %s ambushed a %s caravan near %s", tostring(n.fid), tostring(victim), tostring(n.a)))
  else stat(e, "waylay_rejected") end
end

local function raids(C, e, n, day, tm)
  local rs = C.road_state(); if not rs then return end
  local A, B = tm[n.a], tm[n.b]; if not (A and B) then return end
  local ids = {}
  for id, tr in pairs(rs.tr or {}) do
    if tr.k == "caravan" and not tr.vis and tr.f ~= n.fid and tm[tr.from] and tm[tr.to] then
      local f, t = tm[tr.from], tm[tr.to]
      if seg_dist(n.x, n.z, f.x, f.z, t.x, t.z) <= CFGP.hit_radius then ids[#ids + 1] = id end
    end
  end
  table.sort(ids)
  for _, id in ipairs(ids) do
    local tr = rs.tr[id]
    local p = math.min(CFGP.loss_cap, CFGP.loss_base + CFGP.loss_per_power * n.power)
    if tr and math.random() < p then
      local cat, cnt, victim = tr.c, tr.n or 0, tr.f
      if C.road_lost(id) then
        if cat and cnt > 0 then pcall(C.loot_add, n.fid, cat, cnt, victim) end
        n.loot = n.loot + cnt; n.raids = n.raids + 1; n.power = math.min(4, n.power + 0.25)
        stat(e, "caravans_lost"); stat(e, "cargo_lost", cnt)
        pcall(waylay_trace, C, e, n, victim, A, B, cnt)
        if not n.said or day - n.said >= 3 then
          n.said = day
          local txt = string.format("%s %s caravans between %s and %s.", C.name(n.fid), (C.verb and C.verb(n.fid, "ambushes", "ambush") or "ambush"), A.name or n.a, B.name or n.b)
          C.emit({ type = "predator_raid", a = n.fid, b = victim, town_sid = n.a, town_name = A.name, cat = cat, n = cnt, text = txt })   -- ptr: key (faction id)
        end
      end
    end
  end
end

local function cool_grid(C, n)
  pcall(function()
    local rs = C.road_state(); local cell = ((C.cfg().params or {}).roads or {}).cell or 8000
    local k = math.floor(n.x / cell) .. ":" .. math.floor(n.z / cell)
    local g = rs and rs.grid and rs.grid[k]
    if g and g.w then g.w = g.w * CFGP.cell_cool end
  end)
end

local function finish(C, e, k, n, day, tm, how)
  e.nests[k] = nil
  e.cool[k] = day + CFGP.cool_days
  cool_grid(C, n)
  local A, B = tm[n.a], tm[n.b]
  local an, bn = (A and A.name) or n.a, (B and B.name) or n.b
  local txt
  if how == "cleared" then
    stat(e, "cleared")
    txt = string.format("The patrol of %s cleared the road between %s and %s of %s.", C.name(n.owner), an, bn, C.name(n.fid))
    hist(e, day, "cleared", txt)
    C.emit({ type = "predator_cleared", a = n.owner, b = n.fid, town_sid = n.a, town_name = an, text = txt })
  else
    stat(e, "moved_on")
    txt = string.format("%s moved on from the road between %s and %s.", C.name(n.fid), an, bn)
    hist(e, day, "moved", txt)
    C.emit({ type = "predator_gone", a = n.fid, b = n.owner, town_sid = n.a, town_name = an, text = txt })
  end
  -- cooldown grid keys cleanup
  for ck, cv in pairs(e.cool) do if cv < day - 1 then e.cool[ck] = nil end end
end

local function step_day(C, e, day)
  local tm, list = towns_map(C)
  local keys = {}
  for k in pairs(e.nests) do keys[#keys + 1] = k end
  table.sort(keys)
  for _, k in ipairs(keys) do
    local n = e.nests[k]
    if not (C.alive(n.fid)) then finish(C, e, k, n, day, tm, "gone")
    else
      raids(C, e, n, day, tm)
      local age = day - n.born
      if not n.patrol and age >= n.pw and n.owner and C.alive(n.owner) then
        n.patrol = day
        local txt = string.format("%s %s a patrol to clear the road between %s and %s.", C.name(n.owner), (C.verb and C.verb(n.owner, "sends", "send") or "sends"), (tm[n.a] or {}).name or n.a, (tm[n.b] or {}).name or n.b)
        hist(e, day, "patrol", txt)
        C.emit({ type = "predator_patrol", a = n.owner, b = n.fid, town_sid = n.a, town_name = (tm[n.a] or {}).name, text = txt })
      end
      if n.patrol and day - n.patrol >= CFGP.patrol_days then
        if math.random() < math.max(0.35, 0.9 - 0.15 * n.power) then finish(C, e, k, n, day, tm, "cleared")
        else n.patrol = nil; n.pw = age + 2 + math.floor(math.random() * 3); n.power = math.min(4, n.power + 0.5); stat(e, "patrol_failed") end
      elseif age >= CFGP.max_age then finish(C, e, k, n, day, tm, "gone") end
    end
  end
  found(C, e, day, tm, list)
end

local function visible(C, e)
  local T = T_(); if not T or not T.request or not T.near then return end
  local now = os.clock()
  local tm, list = towns_map(C)
  for k, n in pairs(e.nests) do
    if T.near(n.x, n.z, CFGP.vis_radius) then
      local pat = n.patrol and C.alive(n.owner)
      local rk = (pat and "p" or "a") .. k
      local dk = rk .. "#" .. math.floor(C.day())
      if (not RT[rk] or now - RT[rk] >= CFGP.vis_gap) and (RT[dk] or 0) < CFGP.vis_per_day then
        RT[rk] = now; RT[dk] = (RT[dk] or 0) + 1
        for kk in pairs(RT) do if type(kk) == "string" and kk:find("#", 1, true) and not kk:find("#" .. math.floor(C.day()), 1, true) then RT[kk] = nil end end
        local ok
        if pat then
          local ot = nearest_town(list, n.x, n.z, true)
          ok = T.request({ tag = "predator_patrol", fid = n.owner, shift = 0, n = 1, size = 4, from_x = ot and ot.x or n.x, from_z = ot and ot.z or n.z,
                           to_fid = n.owner, to_x = n.x, to_z = n.z, persist = true,   -- T-003 rule 2: persistent, template package + engine order
                           on_spawn = function(pls) order_squad(pls, n.x, n.z, "patrol") end })
        else
          local sh = (n.power >= 3 and 1) or (n.power >= 2 and 0) or -1
          -- T-003 P2: the ambush goes after the weakest loaded NPC squad on the section (not the player); none -> it holds the road
          local job = { tag = "predator_ambush", fid = n.fid, shift = sh, n = math.min(3, 1 + math.floor(n.power / 2)), size = math.min(6, 3 + math.floor(n.power)),
                        from_x = n.x, from_z = n.z, to_fid = n.owner, to_x = n.x, to_z = n.z, persist = true }
          job.on_spawn = function(pls) if not job.target_handle then M.ambush_hold(pls, n.x, n.z, CFGP.hold_h + CFGP.hold_pp * (n.power or 1), n.fid) end end
          ok = M.beast_pack({ x = n.x, z = n.z, r = M.pp("prey_r") or 7000, n = M.pp("prey_n") or 2, skip = { [n.fid] = true }, job = job,
                              say = function(pinfo) return string.format("ambush %s goes after %s squad %s (%d/%d standing, %d from the nest)", tostring(k), tostring(pinfo and pinfo.fid),
                                        tostring(pinfo and pinfo.pkey), pinfo and pinfo.standing or -1, pinfo and pinfo.n or -1, pinfo and pinfo.d or -1) end })
        end
        if ok then stat(e, pat and "vis_patrol" or "vis_ambush") end
        return
      end
    end
  end
end

-- S1 (2026-11-15): ECHO OF THE FALLEN. Soulbodies (Soul World) are not a random biome spawn (stream relics cuts their weights x0.3) but an echo of battle:
-- deaths from the bus (deed killed/executed/killed_enemy, ev.n, point ev.x/z = the player) pile up per echo_cell cell over the last echo_win
-- game days; at night (core hour of day: GameWorld:getTimeStamp_inGameHours():getTotalHours() mod 24, verified in code GameWorld.h) at a place with
-- >= echo_n deaths (cell and neighbours), when the player is within echo_rmin..echo_rmax of it - one KMM_Traces.request (tag "soul_echo",
-- weak template Faint/Weak, n=1, small size, from the side of the place) and a core order PATROL_TOWN at the place: they wander among the dead. A place - once per
-- echo_site_cool days; live groups <= echo_live (a record lives echo_live_d days or while the squad is found), per night <= echo_night_max,
-- echo_gap real seconds between requests. T-003: the squad is permanent for the task term (Traces ext pool), then the core releases it by term.
-- The faction is not in the game (mod off) - silently off (one log line). Event predator_soul_echo -> rumours (Rumors). No bounties or enmity.
-- State: S.ext.predators.echo = { c = {[cell] = {x, z, h = {{d, n}...}}} (<= echo_cells), done = {[cell] = day}, nk, nn, live = {{k, d}} }.
-- predators.log markers: "soul echo: death", "soul echo request", "soul echo spawned", "soul echo off".
EC = { off = false, chk = 0, chk_t = -1e9, ready = false, last = -1e9, pend = nil, n_note = 0 }
for k, v in pairs({ echo = true, echo_fid = "5007288-Soulbody.mod", echo_sids = { "5007709-Soulbody.mod", "5007715-Soulbody.mod" }, echo_cell = 1500,
                    echo_win = 1.0, echo_n = 4, echo_h0 = 20, echo_h1 = 5, echo_rmin = 2000, echo_rmax = 5000, echo_size = 3, echo_gap = 600,
                    echo_night_max = 2, echo_live = 1, echo_live_d = 0.4, echo_pend_s = 300, echo_site_cool = 3, echo_cells = 12 }) do
  if CFGP[k] == nil then CFGP[k] = v end
end
EC.KIND = { killed = true, executed = true, killed_enemy = true }
EC.TXT = { "People avoid the field near %s after dark. Something pale walks among the dead.",
           "Near %s the dead do not lie quiet. Pale shapes were seen where the blood was spilled.",
           "Travellers swear glowing figures stood over the bodies near %s. Nobody went back to look." }
function EC.slot(e)
  local s = e.echo
  if type(s) ~= "table" then s = {}; e.echo = s end
  s.c = type(s.c) == "table" and s.c or {}; s.done = type(s.done) == "table" and s.done or {}
  s.live = type(s.live) == "table" and s.live or {}; s.nk = s.nk or -1; s.nn = s.nn or 0
  return s
end
function EC.cell(x, z) local c = CFGP.echo_cell; return math.floor(x / c), math.floor(z / c) end
function EC.note(ev)
  if CFGP.echo == false or type(ev) ~= "table" or ev.type ~= "deed" or not EC.KIND[ev.kind] then return end
  local C = C_(); if not (C and C.day and C.state and C.state()) then return end
  local e = slot(C); if not e then return end
  local x, z = ev.x, ev.z
  if not (x and z) then local px, _, pz = player_xyz(); x, z = px, pz end
  if not (x and z) then return end
  local s, d = EC.slot(e), C.day()
  local cx, cz = EC.cell(x, z)
  local k = cx .. ":" .. cz
  local c = s.c[k]
  if not c then
    local n, od = 0, nil
    for k2, v in pairs(s.c) do n = n + 1; local t = v.h[#v.h] and v.h[#v.h].d or -1e9; if not od or t < od[2] then od = { k2, t } end end
    if n >= CFGP.echo_cells and od then s.c[od[1]] = nil end
    c = { h = {} }; s.c[k] = c
  end
  c.x, c.z = x, z
  local n = math.max(1, math.floor(tonumber(ev.n) or 1))
  c.h[#c.h + 1] = { d = d, n = n }
  while #c.h > 16 do table.remove(c.h, 1) end
  EC.n_note = EC.n_note + 1
  if EC.n_note <= 40 then dlog(string.format("soul echo: death %s x%d at %d,%d cell %s", tostring(ev.kind), n, math.floor(x), math.floor(z), k)) end
end
function EC.hours(C)   -- core game hours (otherwise conductor day x24)
  local ok, h = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalHours() end)
  if ok and type(h) == "number" then return h end
  return C.day() * 24
end
function EC.check(C, now)   -- faction and templates in the game? true / false (switch off) / nil (retry later)
  if EC.ready then return true end
  if now - EC.chk_t < 60 and now >= EC.chk_t then return nil end
  EC.chk_t = now; EC.chk = EC.chk + 1
  local f = fobj(CFGP.echo_fid)
  local sids = {}
  if f then
    for _, sid in ipairs(CFGP.echo_sids or {}) do
      local ok, gd = pcall(function() return getGameWorld().gamedata:getData(sid, enum("itemType", "SQUAD_TEMPLATE", 52)) end)
      if ok and gd and type(gd) ~= "string" then sids[#sids + 1] = sid end
    end
  end
  if f and #sids > 0 then
    EC.ready, EC.sids = true, sids
    dlog(string.format("soul echo ready: faction %s, %d templates", tostring(CFGP.echo_fid), #sids))
    return true
  end
  if EC.chk >= 3 then
    forever(EC, "off", "KMM_Predators.echo", tostring(CFGP.echo_fid) .. " not in game data", "noapi")
    dlog(string.format("soul echo off: %s not in game (faction %s, templates %d) - no echoes", tostring(CFGP.echo_fid), f and "ok" or "missing", #sids))
    return false
  end
end
function EC.alive(s, d, now)   -- live echo groups: record younger than echo_live_d and the squad is found (or the key was not read); waiting for the spawn
  local keep, n = {}, 0
  for _, r in ipairs(s.live) do
    if type(r) == "table" and type(r.d) == "number" and d - r.d < CFGP.echo_live_d and d >= r.d then
      if not r.k or sq_find(CFGP.echo_fid, r.k, r.ts, true) then keep[#keep + 1] = r; n = n + 1 end
    end
  end
  s.live = keep
  if EC.pend and now - EC.pend < CFGP.echo_pend_s and now >= EC.pend then n = n + 1 else EC.pend = nil end
  return n
end
function EC.spawned(pls, site)
  EC.pend = nil
  local C = C_(); local e = C and slot(C); if not e then return end
  local s, d = EC.slot(e), C.day()
  local n = order_squad(pls, site.x, site.z, "patrol")
  local keys = {}
  for _, pl in ipairs(pls or {}) do
    local ok, k = pcall(function() return pl:getPlatoonStringID() end)
    s.live[#s.live + 1] = { k = (ok and type(k) == "string" and k ~= "") and k or nil, d = d, ts = plat_tsid(pl) }   -- R1: template of the squad
    keys[#keys + 1] = ok and tostring(k) or "?"
  end
  while #s.live > 4 do table.remove(s.live, 1) end
  local _, list = towns_map(C)
  local t = nearest_town(list, site.x, site.z)
  local where = (t and (t.name or t.sid)) or "the old battlefield"
  local txt = string.format(EC.TXT[math.random(#EC.TXT)], where)
  stat(e, "soul_echo"); hist(e, d, "soul_echo", txt)
  C.emit({ type = "predator_soul_echo", a = CFGP.echo_fid, x = site.x, z = site.z, n = site.n, town_sid = t and t.sid, town_name = t and t.name, text = txt })
  dlog(string.format("soul echo spawned: %d squad(s) [%s] at %d,%d (%d dead) order %d/%d near %s", #(pls or {}), table.concat(keys, ","),
       math.floor(site.x), math.floor(site.z), site.n, n, #(pls or {}), where))
end
function EC.step(C, e)
  if live(EC, "off") or CFGP.echo == false then return end
  local T = T_(); if not (T and T.request) then return end
  local s, d, now = EC.slot(e), C.day(), os.clock()
    -- old deaths and place marks
  for k, c in pairs(s.c) do
    local h = {}
    for _, r in ipairs(c.h or {}) do if type(r) == "table" and type(r.d) == "number" and d - r.d <= CFGP.echo_win and d >= r.d then h[#h + 1] = r end end
    if #h == 0 then s.c[k] = nil else c.h = h end
  end
  for k, dd in pairs(s.done) do if type(dd) ~= "number" or d - dd > CFGP.echo_site_cool or d < dd then s.done[k] = nil end end
  if not next(s.c) then return end
  local hh = EC.hours(C)
  local hr = hh % 24
  if not (hr >= CFGP.echo_h0 or hr < CFGP.echo_h1) then return end
  local nk = math.floor((hh - CFGP.echo_h1) / 24)   -- 20:00 of day d and 03:00 of day d+1 - one night
  if s.nk ~= nk then s.nk, s.nn = nk, 0 end
  if s.nn >= CFGP.echo_night_max or (now - EC.last < CFGP.echo_gap and now >= EC.last) then return end
  local okc = EC.check(C, now); if not okc then return end
  local px, _, pz = player_xyz(); if not px then return end
    -- place: cell + neighbours, sum of deaths >= echo_n, place not marked, player in the ring
  local best
  for k, c in pairs(s.c) do
    local cx, cz = k:match("^(-?%d+):(-?%d+)$")
    cx, cz = tonumber(cx), tonumber(cz)
    if cx and c.x then
      local sum, used = 0, false
      for ix = cx - 1, cx + 1 do
        for iz = cz - 1, cz + 1 do
          local kk = ix .. ":" .. iz
          if s.done[kk] then used = true end
          for _, r in ipairs((s.c[kk] or {}).h or {}) do sum = sum + (r.n or 1) end
        end
      end
      local dd = dist(px, pz, c.x, c.z)
      if not used and sum >= CFGP.echo_n and dd >= CFGP.echo_rmin and dd <= CFGP.echo_rmax and (not best or sum > best.n or (sum == best.n and k < best.k)) then
        best = { k = k, x = c.x, z = c.z, n = sum, dd = dd }
      end
    end
  end
  if not best then return end
  if EC.alive(s, d, now) >= CFGP.echo_live then return end
  local sid = EC.sids[(best.n >= 2 * CFGP.echo_n and #EC.sids >= 2) and 2 or 1]
  local site = best
  EC.last = now
  local ok = T.request({ tag = "soul_echo", fid = CFGP.echo_fid, sid = sid, n = 1, size = CFGP.echo_size, from_x = site.x, from_z = site.z,
                         persist = true,   -- T-003 rule 2: persistent for the task window, released by age like other module squads
                         on_spawn = function(pls) EC.spawned(pls, site) end })
  if ok then
    s.done[site.k] = d; s.nn = s.nn + 1; EC.pend = now; stat(e, "soul_echo_req")
    dlog(string.format("soul echo request: %s at %d,%d (%d dead, player %.0f away, hour %.1f, night %d/%d)", sid, math.floor(site.x), math.floor(site.z),
         site.n, site.dd, hr, s.nn, CFGP.echo_night_max))
  else
    EC.last = now - CFGP.echo_gap + 60   -- Traces refused (limits/storm): retry in a minute
    stat(e, "soul_echo_busy")
  end
end
M.ec = EC

local LASTT = -1000
local function tick()
  if is_off() then return end
  local now = os.clock()
  if now - LASTT < CFGP.tick_gap then return end
  LASTT = now
  local ok, err = pcall(function()
    local C = C_(); if not (C and C.state and C.state() and C.day and C.road_state) then return end
    local e = slot(C); if not e then return end
    local d = C.day()
    local di = math.floor(d)
    if e.last < 0 then e.last = di end
    if di > e.last then
      local from = (di - e.last > 3) and di or e.last + 1
      for day = from, di do step_day(C, e, day) end
      e.last = di
    elseif di < e.last then e.last = di end
    bus_subscribe(C)
    if not live(SQ, "tick_off") then   -- Y4: remove expired jobs and jobs from a save; an error pauses only the jobs (records stay in the save)
      local oks, es = pcall(SQ.tick, C)
      if not oks then
        local p = down(SQ, "tick_off", "KMM_Predators.squadjob_tick", es); down(SQ, "off", "KMM_Predators.squadjob", es)
        dlog("squadjob FAIL (tick): " .. tostring(es) .. " -> squad jobs " .. (p and ("paused " .. p .. " s") or "off until restart"))
      end
    end
    visible(C, e)
    if not live(EC, "off") then   -- S1: an error pauses only the echo
      local oke, ee = pcall(EC.step, C, e)
      if not oke then wlog("soul echo", down(EC, "off", "KMM_Predators.echo", ee), ee) end
    end
  end)
  if not ok then off(err) else h_ok("KMM_Predators.module") end
end
M.tick = tick
M.step = function(day) local C = C_(); local e = C and slot(C); if e then step_day(C, e, day or C.day()) end end   -- offline test
M.slot = function() local C = C_(); return C and slot(C) end
M.disabled = function() return DISABLED end
M.rt = RT

if rawget(_G, "Events") and Events.on and not STARTED then
  STARTED = true
  pcall(Events.on, "GameWorld::charsUpdate", guarded("predators", function()
    local G = rawget(_G, "KMM_Gov")
    if G and G.run then return G.run("predators", tick) end
    tick()
  end))
end
KMM_Predators = M

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_Predators ~= nil then rawset(_G, "KMM_Predators", KMM_Predators) end
