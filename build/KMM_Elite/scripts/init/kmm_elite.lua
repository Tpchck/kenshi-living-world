-- KMM_Elite - elite guard of a rich faction near the player (step 1 of the offline build, 2026-11-12)
-- Every few seconds (GameWorld::charsUpdate tick, guarded) we check: the player's squad has grown to a rank-and-file fighter of the faction (review 2 R8), the player has characters,
-- a faction town is near (<= radius_max), the faction is alive, rich (wealth >= wealth_mult * wealth0) and knowing (know >= know_min, if the field exists),
-- the faction cooldown and the live squad limit allow it. Then an elite squad (template from stream ELITE) appears at its town and goes into the event elite_seen.
-- Data: kmm_elite_data.lua (tools/streams/elite.py). Does nothing at load; lazy start after the player's characters appear.
-- Fail-safe: the first error of a function disables only that function until the end of the session, the reason -> logs/debug.log.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays

local TAG = "[KMM_Elite] "
local SQUAD_TYPE = 52   -- itemType.SQUAD_TEMPLATE
local DEBUG_LOG = KMM_ROOT("C:/KenshiModMap/logs/debug.log")

local DATA, C, P, SIDS
local DISABLED = {}
local last_spawn = {}        -- fid -> game day of the last spawn
local t_poll, spawn_clock = -1000, -1000
local stats = { spawned = 0 }

local function log(msg) msg = TAG .. tostring(msg); if not (KenshiLua and pcall(function() KenshiLua.log(msg) end)) then print(msg) end end
local function dlog(msg)
  local ok, f = pcall(io.open, DEBUG_LOG, "a")
  if ok and f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Elite] ", tostring(msg), "\n"); f:close() end
  log(msg)
end
-- HEALTH (2026-11-15): a step refusal -> KMM_Gov core registry (key KMM_Elite.<step>): pause 1/5/30 min and retry, not "until restart".
-- DISABLED - permanent only (no Gov: old behaviour). off(nm) - the step does not work now (disabled or paused).
local function HG() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
local function off(nm)
  if DISABLED[nm] then return true end
  local g = HG(); if not g then return false end
  local ok, up = pcall(g.h_up, "KMM_Elite." .. nm)
  return ok and up == false
end
local function h_ok(nm) local g = HG(); if g then pcall(g.h_ok, "KMM_Elite." .. nm) end end
local function h_off(nm, why, kind) DISABLED[nm] = true; local g = HG(); if g and type(g.h_off) == "function" then pcall(g.h_off, "KMM_Elite." .. nm, why, kind) end end
local function fail(nm, err)   -- step refusal: pause in the registry (returns seconds), without Gov - until restart (nil)
  local g, p = HG(), nil
  if g then local ok, r = pcall(g.h_fail, "KMM_Elite." .. nm, err); if ok then p = r end end
  if type(p) == "number" then dlog(nm .. " failed, retry in " .. p .. " s: " .. tostring(err)); return p end
  if not DISABLED[nm] then DISABLED[nm] = true; dlog(nm .. " disabled until restart: " .. tostring(err)) end
  return nil
end
local function guarded(nm, fn)
  return function(...)
    if off(nm) then return end
    local ok, err, r2, r3 = pcall(fn, ...)
    if not ok then fail(nm, err); return end
    h_ok(nm)
    return err, r2, r3
  end
end

-- R1: attempts and the first failing gate go to the KMM_Gov module summary (one line per faction and gate in a session)
local function gov(fn, ...) local g = rawget(_G, "KMM_Gov"); if g and g[fn] then g[fn]("elite", ...) end end
local function gate(fid, cause, detail)
  local u = DATA and DATA.units and DATA.units[fid]
  gov("why", cause, u and u.name or fid, detail)
end

local function xz(v) if v then return v.x or v[1], v.z or v[3], v.y or v[2] or 0 end end
local function pc_xz()   -- positions of all player characters
  local out = {}
  pcall(function()
    for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      local x, z = xz(c:getPosition()); if x then out[#out + 1] = { x, z } end
    end
  end)
  return out
end
local function player_pos()
  local ok, x, z, y = pcall(function()
    for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do return xz(c:getPosition()) end
  end)
  if ok and x then return x, z, y end
end
local function dist(ax, az, bx, bz) return math.sqrt((ax - bx) ^ 2 + (az - bz) ^ 2) end

-- Spawn point out of sight: >= unseen_min (3500) from EVERY player character, <= unseen_max (6000) from the nearest. Up to 8 candidates near the town
-- (250..600 from it); if the town is closer than unseen_min - candidates on the side of the town opposite the player; no valid one -> nil (defer).
-- KenshiLua has no check whether a point is loaded (isLoaded/getHeight are object methods), only distance.
local function unseen_ok(x, z, pcs)
  if #pcs == 0 then return false end
  local mn, mx = (P and P.unseen_min) or 3500, (P and P.unseen_max) or 6000
  local near
  for _, p in ipairs(pcs) do
    local d = dist(x, z, p[1], p[2])
    if d < mn then return false end
    if not near or d < near then near = d end
  end
  return near <= mx
end
local function pick_point(town, pcs)
  local away
  if pcs[1] then
    local best
    for _, p in ipairs(pcs) do local d = dist(town.x, town.z, p[1], p[2]); if not best or d < best then best = d; away = math.atan2(town.z - p[2], town.x - p[1]) end end
  end
  for i = 1, 8 do
    local off = 250 + math.random() * 350
    local ang = math.random() * 2 * math.pi
    if i % 2 == 0 and away then ang = away + (math.random() - 0.5) * 1.6 end   -- even ones: away from the nearest player character
    local x, z = town.x + off * math.cos(ang), town.z + off * math.sin(ang)
    if unseen_ok(x, z, pcs) then return x, z end
  end
end

local function load_data()
  local ok, d = pcall(require, "kmm_elite_data")
  if ok and type(d) == "table" then return d end
  for _, p in ipairs({ "C:/Program Files (x86)/Steam/steamapps/common/Kenshi/mods/KMM_Elite/scripts/kmm_elite_data.lua",
                       KMM_ROOT("C:/KenshiModMap/build/KMM_Elite/scripts/kmm_elite_data.lua") }) do
    local f = loadfile(p)
    if f then local ok2, d2 = pcall(f); if ok2 and type(d2) == "table" then return d2 end end
  end
end

local function init()
  if DATA then return true end
  C = KMM_Conductor
  if not (C and C.state and C.day and C.towns) then return false end
  local d = load_data()
  if not d then error("kmm_elite_data.lua not found") end
  DATA, P = d, d.params or {}
  SIDS = {}
  for _, u in pairs(d.units or {}) do SIDS[u.squad] = true end
  return true
end

-- live elite squad: any non-dead character with our squad template (or a recent spawn - characters are not in the list yet)
local function elite_alive()
  if os.clock() - spawn_clock < (P.alive_grace or 40) then return true end
    -- PERF2: shared KMM_Gov snapshot (the squad template is cached in the record); isDead of a matched one is checked live. No Gov / error - the old walk.
  local g = rawget(_G, "KMM_Gov")
  if g and g.snapshot and P.use_snapshot ~= false then
    local oks, snap = pcall(g.snapshot, P.snap_ttl or 4)
    if oks and type(snap) == "table" and snap.list then
      for _, r in ipairs(snap.list) do
        local sid = r.tsid
        if sid and SIDS[sid] then
          local okd, dead = pcall(r.ch.isDead, r.ch)
          if okd and not dead then return true end
        end
      end
      return false
    end
  end
  local set = getGameWorld():getCharacterUpdateList()
  for ch in pairs(set) do
    local ok, sid = pcall(function() local ap = ch:getPlatoon(); local pl = ap and ap.me; local t = pl and pl.squadTemplate; return t and t.stringID end)
    if ok and sid and SIDS[sid] then
      local okd, dead = pcall(function() return ch:isDead() end)
      if okd and not dead then return true end
    end
  end
  return false
end

local function null_hand()   -- in game createRandomSquad requires a hand (nil -> "KenshiLua.hand expected", log 2026-11-12); there is no constructor.
    -- getCarryingObject/getMySlaveOwner return the hand BY VALUE (a copy) - it can be zeroed. getHandle() returns const& - do not touch it.
  for _, c in pairs(getPlayerInterface():getAllPlayerCharacters()) do
    for _, m in ipairs({ "getCarryingObject", "getMySlaveOwner" }) do
      local ok, h = pcall(function() return c[m](c) end)
      if ok and h then pcall(function() h:setNull() end); return h end
    end
  end
  return nil
end
local function spawn(fid, squad_sid, x, y, z, maxnum, target_town, town_sid)
  -- T-013: one owner of runtime spawns - KMM_Traces picks the template by place (capped variant `town_sid` inside the walls of a civilised
  -- town or when marching to one) and applies the off-world rule; without Traces the squad is made here as before.
  local tr = rawget(_G, "KMM_Traces")
  if tr and tr.spawn_place then return tr.spawn_place(fid, squad_sid, x, y, z, maxnum, target_town, town_sid) end
  local gw = getGameWorld()
  local fobj = gw.factionMgr:getFactionByStringID(fid)
  if not fobj then error("no faction object " .. tostring(fid)) end
  local gd = gw.gamedata:getData(squad_sid, SQUAD_TYPE)
  if not gd then error("no squad template " .. tostring(squad_sid)) end
  local nh = null_hand(); if nh == nil then error("no null hand") end
  return gw.theFactory:createRandomSquad(fobj, { x = x, y = y, z = z }, nil, maxnum or 5, nil, gd, nil, nil, nil, false,
                                         nh, target_town, 1.0, 2, false)
end

local function nearest_town_obj(fid, x, z)
  local ok, t = pcall(function()
    local f = getGameWorld().factionMgr:getFactionByStringID(fid)
    return f and f.warMgr and f.warMgr:getNearestTown({ x = x, y = 0, z = z })
  end)
  return ok and t or nil
end

-- LINKS2: elite is taken from the town's store: armour and metal shelves >= shelf_min of the norm (no store data - we do not interfere, as before)
local function shelf_ok(t)
  local lv = t.lv
  if type(lv) ~= "table" or lv.armor == nil or lv.metal == nil then return true end
  local mn = P.shelf_min or 0.8
  return lv.armor >= mn and lv.metal >= mn
end
local function nearest_own_town(fid, px, pz, towns)
  local best, bd
  for _, t in ipairs(towns) do
    if t.owner == fid and t.x and shelf_ok(t) then
      local d = dist(px, pz, t.x, t.z)
      if not bd or d < bd then best, bd = t, d end
    end
  end
  return best, bd
end

-- T-003 (P4): one gate. The data lock of the native squad is false by itself (no "player enemy" in it any more); the module
-- decides both halves: the faction is rich (wealth_mult of its start) AND the player is its enemy. The engine relation
-- (FactionRelations:isEnemy) first, the conductor relation (rel <= enemy_rel) when the engine call is not there.
local function player_enemy(fid)
  local cf = type(C.cfg) == "function" and C.cfg() or nil
  local pf = cf and cf.player_faction
  if not pf then return false end
  local ok, e = pcall(function()
    local fm = getGameWorld().factionMgr
    local fo, po = fm:getFactionByStringID(fid), fm:getFactionByStringID(pf)
    if not (fo and po and fo.relations) then return nil end
    return fo.relations:isEnemy(po)
  end)
  if ok and type(e) == "boolean" then return e end
  local okr, r = pcall(C.rel, fid, pf)
  return okr and type(r) == "number" and r <= (P.enemy_rel or -50)
end

-- T-003 review 2 R8 (P4: the player grows by meeting rivals): no calendar gate (min_years x 360 kept P4 asleep until day 720).
-- The elite of a faction comes when the player's squad has grown to its ordinary heavy soldier: the average (melee attack +
-- melee defence) / 2 of the living player characters (CharStats __meleeAttack (two underscores, CharStats.h:141) and _meleeDefence;
-- unreadable -> getOverallSkillLevel_0_100,
-- [game] in Nemesis worth) >= params.player_vs_base x units[fid].base_cs ("combat stats" of the faction's base fighter, from the
-- data stream). The same numbers as the balance note: player 16 at day 8 against base fighters 50 (Holy Nation) / 58 (United Cities).
local PL = { t = -1e9, noted = {}, seen = {} }
local function player_level()
  local now = os.clock()
  if PL.v and now >= PL.t and now - PL.t < (P.level_ttl_s or 30) then return PL.v, PL.how end
  local s, n, how = 0, 0, "melee"
  pcall(function()
    for _, pc in pairs(getPlayerInterface():getAllPlayerCharacters()) do
      if n >= 30 then break end
      local okd, dead = pcall(function() return pc:isDead() end)
      if not (okd and dead == true) then
        local ok, v = pcall(function() local st = pc:getStats(); return (st.__meleeAttack + st._meleeDefence) / 2 end)
        if not (ok and type(v) == "number") then
          ok, v = pcall(function() return pc:getStats():getOverallSkillLevel_0_100() end)
          how = "overall"
        end
        if ok and type(v) == "number" then s, n = s + v, n + 1 end
      end
    end
  end)
  PL.t, PL.v, PL.how = now, n > 0 and s / n or nil, how
  return PL.v, how
end
local function strong_enough(fid, u)
  local lv, how = player_level()
  local need = (P.player_vs_base or 0.6) * (u.base_cs or 50)
  if not PL.seen[fid] then   -- review 3 S4: once per session the level, its source and the need, also below it
    PL.seen[fid] = true
    dlog(string.format("elite gate %s: player level %s (%s), need %.1f (%.2f x base fighter %s) -> %s", tostring(u.name),
         lv and string.format("%.1f", lv) or "unread", tostring(how), need, P.player_vs_base or 0.6, tostring(u.base_cs),
         (lv and lv >= need) and "open" or "below"))
  end
  if not lv or lv < need then
    stats.weak = (stats.weak or 0) + 1; PL.noted[fid] = nil
    gate(fid, lv and "player level below need" or "player level unread", string.format("level %s, need %.1f", lv and string.format("%.1f", lv) or "unread", need))
    return false
  end
  if not PL.noted[fid] then
    PL.noted[fid] = true
    dlog(string.format("elite gate %s: player level %.1f (%s) >= %.1f (%.2f x base fighter %s)", tostring(u.name), lv, tostring(how), need,
         P.player_vs_base or 0.6, tostring(u.base_cs)))
  end
  return true
end

local function eligible(fid, S, day)
  local f = S.F and S.F[fid]
  gov("tried")
  if not (f and f.alive) then gate(fid, "faction absent or dead"); return nil end
  if last_spawn[fid] and day < last_spawn[fid] then last_spawn[fid] = nil end   -- N1: an earlier save was loaded
  local w0 = f.wealth0 or 0
  local rich = string.format("wealth x%.2f of start, day %.0f", w0 > 0 and (f.wealth or 0) / w0 or 0, day)
  if not player_enemy(fid) then stats.not_enemy = (stats.not_enemy or 0) + 1; gate(fid, "player not an enemy", rich); return nil end
  if w0 <= 0 or (f.wealth or 0) < (P.wealth_mult or 1.5) * w0 then gate(fid, "wealth below need", rich); return nil end
  if f.know ~= nil then
    local kn, why = f.know, "know " .. tostring(f.know)
    -- a relic found and carried by the faction's champion (RelicRace state S.ext.relicrace.champ) adds params.elite.relic_know to its knowledge
    local okc, EP = pcall(function() return C.cfg().params.elite end)
    local rr = S.ext and S.ext.relicrace
    if okc and type(EP) == "table" and rr and rr.champ and rr.champ[fid] and (EP.relic_know or 0) > 0 then
      kn = kn + EP.relic_know; why = why .. string.format(" + relic %.2f", EP.relic_know)
      stats.relic_know = (stats.relic_know or 0) + 1
    end
    if kn < (P.know_min or 1.5) then gate(fid, "knowledge below need", why); return nil end
  end
  if last_spawn[fid] and day - last_spawn[fid] < (P.faction_cooldown_days or 20) then gate(fid, "faction cooldown"); return nil end
  return (f.wealth or 0) / w0
end

local function try_spawn(px, pz, py)
  local day = C.day()
  local S = C.state()
  if not S then return false end
  local towns = C.towns()
  local cand
  for fid, u in pairs(DATA.units) do
    local r = eligible(fid, S, day)
    if r and strong_enough(fid, u) then
      local t, d = nearest_own_town(fid, px, pz, towns)
      if t and d <= (P.radius_max or 6000) then
        if not cand or r > cand.r then cand = { fid = fid, u = u, t = t, r = r } end
      else gate(fid, "no stocked own town in reach") end
    end
  end
  if not cand then return false end
  if elite_alive() then gate(cand.fid, "an elite squad is already out"); return false end
  local sx, sz = pick_point(cand.t, pc_xz())
  if not sx then stats.deferred = (stats.deferred or 0) + 1; gate(cand.fid, "no unseen spawn point"); return false end   -- no valid point out of sight: later, not closer
  if math.random() > (P.chance or 0.1) then gov("why", "chance roll"); return false end
  -- T-015 L2: a nil squad (off-world template, point inside the walls, no template) is not a spawn: no shelf spend, no cooldown, no event
  local oks, sq, _, why = pcall(spawn, cand.fid, cand.u.squad, sx, py, sz, P.squad_size or 5, nearest_town_obj(cand.fid, sx, sz), cand.u.town_squad)
  if not oks or sq == nil or sq == false then
    stats.spawn_nil = (stats.spawn_nil or 0) + 1
    gate(cand.fid, "spawn refused", tostring(oks and why or sq))
    if stats.spawn_nil <= 10 then dlog(string.format("elite %s not spawned: %s", tostring(cand.u.name), tostring(oks and (why or "no squad") or sq))) end
    return false
  end
  last_spawn[cand.fid] = day
  if type(C.stock_spend) == "function" and type(cand.t.lv) == "table" then   -- LINKS2: the squad's gear is written off the town's shelves
    local lo, hi = (P.shelf_spend or { 0.05, 0.08 })[1], (P.shelf_spend or { 0.05, 0.08 })[2]
    local okx, e1 = pcall(function() C.stock_spend(cand.t.sid, "armor", lo + (hi - lo) * math.random()); C.stock_spend(cand.t.sid, "metal", lo + (hi - lo) * math.random()) end)
    if not okx then dlog("stock_spend failed: " .. tostring(e1)) end
    stats.spent = (stats.spent or 0) + 1
  end
  spawn_clock = os.clock()
  stats.spawned = stats.spawned + 1
  gov("did")
  C.emit({ type = "elite_seen", a = cand.fid, town_name = cand.t.name, town_sid = cand.t.sid, unit = cand.u.name })
  dlog(string.format("elite %s spawned near %s (wealth x%.2f, day %.0f)", tostring(cand.u.name), tostring(cand.t.name), cand.r, day))
  return true
end

local g_spawn = guarded("spawn", try_spawn)

-- NATIVE (2026-11-13): the squad is a native UNIQUE_SQUAD_TEMPLATE in FACTION."special squads" (the engine spawns and respawns it by replacement time).
-- T-003: the lock is false by data; the module decides (eligible: wealth AND enmity with the player) and opens it with KMM_Native.ws_set for
-- gate_open_days days, then closes it. The override is not saved: after a load the lock is closed again. No plugin - the old spawn (same eligible).
local open_day = {}   -- fid -> day the lock was opened
local function native_on()
  if not (P and P.native_special ~= false) then return false end
  local N = rawget(_G, "KMM_Native")
  if not (N and N.ws_set and N.is_available) then return false end
  local ok, a = pcall(N.is_available)
  return ok and a == true
end
-- T-015 L2 review: the gate is only a permission; the squad is spawned by the data (the engine) and this module reports it. The shelf is spent and elite_seen
-- is emitted when a platoon with the unique template of the faction's elite is first seen (Gov snapshot first, then the faction's active platoons),
-- not when the gate opens: a gate that opens and closes with no squad costs the town nothing and tells the player nothing.
local pending = {}   -- fid -> { u, t, r, day, nx }: the gate was opened, the squad is not seen yet
local function uniq_seen(fid, u)
  if not u.uniq then return false end
  local g = rawget(_G, "KMM_Gov")
  if g and g.snapshot and P.use_snapshot ~= false then
    local oks, snap = pcall(g.snapshot, P.snap_ttl or 4)
    if oks and type(snap) == "table" and snap.list then
      for _, r in ipairs(snap.list) do
        if r.tsid == u.uniq then
          local okd, dead = pcall(r.ch.isDead, r.ch)
          if okd and not dead then return true end
        end
      end
    end
  end
  local ok, lst = pcall(function() return getGameWorld().factionMgr:getFactionByStringID(fid):getActivePlatoons() end)
  if not (ok and lst) then return false end
  local n = 0
  pcall(function() n = #lst end)
  for i = 1, math.min(n, P.scan_max or 1500) do
    local okp, hit = pcall(function()
      local pl = lst[i]
      local t = pl and pl.squadTemplate
      return t and t.stringID == u.uniq and pl.isDead ~= true
    end)
    if okp and hit then return true end
  end
  return false
end
local function settle_pending(day)
  for fid, w in pairs(pending) do
    if day < w.day then pending[fid] = nil   -- N1: an earlier save was loaded
    elseif os.clock() >= w.nx then
      w.nx = os.clock() + (P.seen_poll_s or 15)
      local t, u = w.t, w.u
      if uniq_seen(fid, u) then
        pending[fid] = nil
        if type(C.stock_spend) == "function" and type(t.lv) == "table" then
          local lo, hi = (P.shelf_spend or { 0.05, 0.08 })[1], (P.shelf_spend or { 0.05, 0.08 })[2]
          local okx, e1 = pcall(function() C.stock_spend(t.sid, "armor", lo + (hi - lo) * math.random()); C.stock_spend(t.sid, "metal", lo + (hi - lo) * math.random()) end)
          if not okx then dlog("stock_spend failed: " .. tostring(e1)) end
          stats.spent = (stats.spent or 0) + 1
        end
        stats.spawned = stats.spawned + 1
        gov("did")
        C.emit({ type = "elite_seen", a = fid, town_name = t.name, town_sid = t.sid, unit = u.name })
        dlog(string.format("elite %s seen near %s (the gate opened on day %.0f, wealth x%.2f, now day %.0f)", tostring(u.name), tostring(t.name), w.day, w.r, day))
      elseif day - w.day >= (P.gate_open_days or 2) + (P.seen_wait_days or 1) then
        pending[fid] = nil
        stats.unseen = (stats.unseen or 0) + 1
        gate(fid, "gate opened, squad never seen")
        dlog(string.format("elite %s: the gate opened on day %.0f, no squad seen in %.0f days: no event, no shelf spend", tostring(u.name), w.day, day - w.day))
      end
    end
  end
end
local function native_step(px, pz)
  local N = KMM_Native
  local day = C.day()
  local S = C.state()
  if not S then return false end
  local towns = C.towns()
  settle_pending(day)
  for fid, u in pairs(DATA.units) do
    if u.wes then
      local od = open_day[fid]
      if od and day < od then open_day[fid], od = nil, nil end   -- N1: an earlier save was loaded (the ws_set override is not saved: the lock is closed)
      if od then
        if day - od >= (P.gate_open_days or 2) then
          if N.ws_set(u.wes, false) then open_day[fid] = nil end
        end
      else
        local r = eligible(fid, S, day)
        local go = r and strong_enough(fid, u)
        if go and math.random() > (P.chance or 0.1) then go = false; gov("why", "chance roll") end
        if go then
          local t = nearest_own_town(fid, px, pz, towns)
          local opened = t and N.ws_set(u.wes, true)
          if not opened then gate(fid, t and "plugin refused the gate" or "no stocked own town") end
          if opened then
            open_day[fid] = day; last_spawn[fid] = day
            pending[fid] = { u = u, t = t, r = r, day = day, nx = os.clock() }
            stats.opened = (stats.opened or 0) + 1
            dlog(string.format("elite %s native gate open (%s, wealth x%.2f, day %.0f): the squad is reported when it is seen", tostring(u.name), tostring(t.name), r, day))
          end
        end
      end
    end
  end
  return true
end
local g_native = guarded("native", native_step)

local function tick()
  local now = os.clock()
  if now - t_poll < (P and P.poll_seconds or 5) then return end
  t_poll = now
  local px, pz, py = player_pos()
  if not px then return end   -- no player characters (menu, loading) - nothing
  if not init() then return end
  if native_on() then g_native(px, pz); return end
  if P.legacy_if_no_native ~= false then g_spawn(px, pz, py) end
end

if Events and Events.on then Events.on("GameWorld::charsUpdate", guarded("tick", function(...) if _G.KMM_Gov then return KMM_Gov.run("elite", tick, ...) else return tick(...) end end)) end

KMM_Elite = {
  stats = function() return stats end,
  disabled = function() return DISABLED end,
  last_spawn = function() return last_spawn end,
}

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_Elite ~= nil then rawset(_G, "KMM_Elite", KMM_Elite) end
