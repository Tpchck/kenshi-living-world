-- KMM_Stock v1 (2026-11-12) - runtime of town stores (DESIGN "Material world"). The model - scripts/kmm_stock_model.lua.
--
-- Safe path (as KMM_Ore v2):
--   * at load - only functions, the table _G.KMM_Stock and one handler of the shared tick GameWorld::charsUpdate; no I/O, no game API;
--   * a lazy start: the conductor is published (_G.KMM_Conductor), the player has characters, a delay (seconds + polls + game time);
--   * the store lives in the conductor state (S.stock) and is saved with it in gameData.sdata - there is no save of its own;
--   * once per game day - M.day (catching up missed days in portions), stock_* events -> the conductor bus (KMM_Conductor.emit);
--   * materialization only near the player: the nearest shops/stores and traders once per revisit_days, a limit of buildings and operations per pass,
--     items are added only if there is room (hasRoomForItem, destroyOnFail), goods are written off the town's store;
--   * each function under a guard: the first error disables only it until the end of the session, the reason -> logs/debug.log; it does not go outward.
-- Relics, the "divine", Crafting Redux and the Relics tree are not put into shops (lists kmm_stock_items.lua, tools/streams/stock.py).
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays

local TAG = "[KMM_Stock] "
local VERSION = "v1"

local DEFAULTS = {
  enabled = true,
  debug_log = KMM_ROOT("C:/KenshiModMap/logs/debug.log"), log_path = KMM_ROOT("C:/KenshiModMap/logs/stock.log"),
  start_delay_seconds = 10, start_delay_polls = 10, start_delay_hours = 0.05, poll_seconds = 1.0,
  max_days_per_tick = 2, max_gap_days = 60,
    -- T-001 H (the Stock peak of 52-79 ms per call, 17-18.11): the pass over buildings (up to 3 buildings, 12 operations) went in one frame. Now the pass is the same,
    -- but one building per quantum (the rest - in the following frames, as with traders); one sphere query per pass. slow_ms - a sign in stock.log.
  materialize = true, scan_seconds = 6, scan_radius = 1800, max_objects = 60, max_buildings_per_pass = 3,
  -- T-015 (frame peaks 13-32.6 ms on 24.11 from up to 12 createItem in one building): 4 operations per pass; a building or trader
  -- that used the whole budget is not marked visited, so the next pass (scan_seconds) goes on filling it.
  max_ops_per_pass = 4, revisit_days = 1, slow_ms = 8,
  scan_walk = 15,   -- R9: buildings looked at in one quantum; a walk over houses before the first shop was one unbounded quantum
  continue_filling = true,   -- T-015: off = the old single visit a day with every refusal counted (perf comparison tests)
  traders = true, max_traders_per_pass = 2,
  native_refresh = true,        -- NATIVE: before our handout to a trader - the native ActivePlatoon:refreshInventory(false) (by vendors refresh time), under a crash guard
  storage = true, storage_cats = { "food", "metal", "scrap", "med" },
    -- the runtime does not put weapons on shelves (createItem WEAPON without a manufacturer; shop weapons - from the traders' lists under the gear guard)
  remove_when_short = true,
  units_per_item = { food = 1, med = 1, drugs = 1, lux = 1, metal = 1, scrap = 1, weapons = 1, armor = 1 },   -- 1 item = 1 unit (as in TOWN)
  slots = { shop = 10, storage = 6, trader = 8 },
  deficit = 0.2,
  -- shelves get only the surplus above shelf_reserve of the town norm (playtest 2026-11-17: restocking dozens of Heng shops and
  -- traders took the town food from 0.77 to 0.05 of norm in four minutes, residents starved and all 17 food buildings stopped);
  -- 0.4: a city settles near 0.5 of norm (offline model), residents go hungry only at an empty store, shelves empty below 0.3
  shelf_reserve = 0.4,
  player_sales = true, sale_seconds = 8, sale_radius = 300, sale_max_items = 60, sale_emit_min = 5, sale_max_objects = 20,
  use_snapshot = true, snap_ttl = 4,   -- PERF2: the NPC walk through KMM_Gov.snapshot (no Gov / error - own walk)
  day_chunk = 40, trade_log = true, trade_log_max = 1500,   -- TRADE: the store day in portions of day_chunk towns per frame; TRADE lines in stock.log (no more than trade_log_max per session)
  rot_apply = true, rot_away_radius = 4500, rot_apply_ops = 8,   -- TOWNLIFE: shop rotation (the model - M.rot_try); the player farther than rot_away_radius from the town; items per pass
  relic_forge = true, relic_seconds = 30, relic_names = { ["Relic AI Core"] = true }, relic_sids = {},
    -- R1: category price for native town prices (Town.tradeGoodsMults through KMM_Traces): empty x(1+def), norm x1, overflow (level 3) x(1-2*glut);
    -- a siege values equipment and food, contraband - by item (cat_items, M.price_for); limits min..max; cat_max - items of a category per town
  -- short: a caravan lost on the way to the town marks S.stock.towns[t].short[cat] = last day; while it lives the category costs x more (soft, inside min..max)
  -- racket: a gang shaking down the town, or the holder of its turf (KMM_Outlaws, one record: racket = last day, racket_g = who takes the money) marks S.stock.towns[t]; while it lives the listed categories cost x more (inside min..max)
  tgm = { def = 0.6, glut = 0.15, glut_lv = 2.5, min = 0.6, max = 1.8, cat_max = 40, siege = { weapons = 1.3, armor = 1.25, med = 1.25, food = 1.15 }, short = { enabled = true, x = 1.3 },
    racket = { enabled = true, x = 1.1, cats = { food = true, metal = true, lux = true } } },
}

local cfg, M, ITEMS
local DISABLED = {}
local RT = { jobs = {}, nlog = 0, dctx = nil, t_poll = 0, ready = false, polls = 0, seen_clock = nil, seen_day = nil, S = nil, t_scan = 0,
             visited = {}, nvisited = 0, snap = {}, nsnap = 0, rebase_town = {}, t_sale = 0, t_relic = 0,
             stats = { days = 0, added = 0, removed = 0, buildings = 0, traders = 0, events = 0, sales = 0, sold_items = 0, relic = 0 } }

---------------------------------------------------------------------------------------------- log and guard
local function append(path, line)
  local ok, f = pcall(io.open, path, "a")
  if ok and f then f:write(line, "\n"); f:close(); return true end
  return false
end
local function klog(msg)
  msg = TAG .. tostring(msg)
  if not (KenshiLua and pcall(function() KenshiLua.log(msg) end)) then print(msg) end
end
local function slog(msg) append((cfg and cfg.log_path) or DEFAULTS.log_path, os.date("%Y-%m-%d %H:%M:%S") .. "\t" .. tostring(msg)) end
local function tlog(msg)   -- TRADE: a rare line about a real visible trade event (<= 1 per event, a ceiling per session)
  if not (cfg and cfg.trade_log) or RT.nlog >= (cfg.trade_log_max or 1500) then return end
  RT.nlog = RT.nlog + 1
  slog("TRADE " .. tostring(msg))
end
local function dlog(msg)
  append((cfg and cfg.debug_log) or DEFAULTS.debug_log, os.date("%Y-%m-%d %H:%M:%S") .. " [KMM_Stock] " .. tostring(msg))
  klog(msg)
end
-- HEALTH (2026-11-15): a step refusal -> KMM_Gov core registry (key KMM_Stock.<step>): pause 1/5/30 min and retry, not "until restart".
-- DISABLED - permanent only (no Gov: old behaviour). off(nm) - the step does not work now (disabled or paused).
local function HG() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
local function off(nm)
  if DISABLED[nm] then return true end
  local g = HG(); if not g then return false end
  local ok, up = pcall(g.h_up, "KMM_Stock." .. nm)
  return ok and up == false
end
local function h_ok(nm) local g = HG(); if g then pcall(g.h_ok, "KMM_Stock." .. nm) end end
local function h_off(nm, why, kind) DISABLED[nm] = true; local g = HG(); if g and type(g.h_off) == "function" then pcall(g.h_off, "KMM_Stock." .. nm, why, kind) end end
local function fail(nm, err)   -- step refusal: pause in the registry (returns seconds), without Gov - until restart (nil)
  local g, p = HG(), nil
  if g then local ok, r = pcall(g.h_fail, "KMM_Stock." .. nm, err); if ok then p = r end end
  if type(p) == "number" then dlog(nm .. " failed, retry in " .. p .. " s: " .. tostring(err)); return p end
  if not DISABLED[nm] then DISABLED[nm] = true; dlog(nm .. " disabled until restart: " .. tostring(err)) end
  return nil
end
local function guarded(nm, fn)
  return function(...)
    if off(nm) then return end
    local ok, a, b = pcall(fn, ...)
    if not ok then fail(nm, a); return nil end
    h_ok(nm)
    return a, b
  end
end
local function game_day()
  local ok, d = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalDays() end)
  if ok and type(d) == "number" then return d end
  return nil
end
local function clamp(x, a, b) if x < a then return a elseif x > b then return b end return x end

---------------------------------------------------------------------------------------------- config and modules (lazy)
local function load_cfg()
  local c = {}
  for k, v in pairs(DEFAULTS) do c[k] = v end
  local ok, user = pcall(require, "stock_config")
  if ok and type(user) == "table" then for k, v in pairs(user) do c[k] = v end end
  cfg = c
  local okM, m = pcall(require, "kmm_stock_model")
  if not (okM and type(m) == "table" and m.day) then error("kmm_stock_model not loaded: " .. tostring(m)) end
  M = m
  M.rot_log = function(msg) tlog(msg) end   -- "shop rotated in <town>: <was> -> <became>", <= 1 per event
  local okI, it = pcall(require, "kmm_stock_items")
  ITEMS = (okI and type(it) == "table") and it or nil
  M.items = ITEMS or false   -- the model reads goods and law from the same table
  if not ITEMS then klog("kmm_stock_items not loaded — materialization off: " .. tostring(it)) end
end

---------------------------------------------------------------------------------------------- conductor
local function conductor() local C = rawget(_G, "KMM_Conductor"); if type(C) == "table" and C.state then return C end end
local function ccfg() local C = conductor(); local ok, v = pcall(function() return C and C.cfg and C.cfg() end); return ok and v or nil end

local function tname(tsid) local I = (ccfg() or {}).town_info; return (I and I[tsid] and I[tsid].name) or tostring(tsid) end

local function world_epoch() local g = rawget(_G, "KMM_Gov"); local ok, e = pcall(function() return g.epoch() end); return ok and e or 0 end   -- T-017: world epoch of the load gate
local function ensure_stock(S)
  local CF = ccfg() or {}
  local had = type(S.stock) == "table" and S.stock.v == M.VERSION and S.stock.towns ~= nil   -- the store came from the save (or already lived in this session)
  if type(S.stock) ~= "table" or S.stock.v ~= M.VERSION then S.stock = {} end
  local ep = world_epoch()
  if RT.S ~= S or RT.E ~= ep or not S.stock.towns then
    M.init(S.stock, S, CF)
    RT.S, RT.E = S, ep
    RT.dctx, RT.sc_pass, RT.tr_pass = nil, nil, nil   -- a state or world change (save load): we drop what was not finished
    RT.visited, RT.nvisited = {}, 0
    slog(string.format("KMM_Stock %s active: towns=%d last_day=%.0f source=%s", VERSION,
      (function() local n = 0; for _ in pairs(S.stock.towns) do n = n + 1 end; return n end)(), S.stock.last_day or -1,
      had and "save/session" or "new (not in save)"))
  end
  return S.stock
end

local function emit(ev)
  RT.stats.events = RT.stats.events + 1
  local C = conductor()
  if C and C.emit then return C.emit(ev) end
end

-- TRADE: the daily calculation in portions (M.day_begin / day_step by day_chunk towns per frame / day_end_part in parts), so that one call
-- does not exceed the Gov budget. The day start is in the poll, the continuation in the following frames (pump). Days are caught up one at a time.
local function model_step(S, day)
  local st = ensure_stock(S)
  if RT.dctx then return end
  local d = math.floor(day)
  local last = st.last_day or -1
  local nxt
  if last < 0 then nxt = d
  else
    if d - last > cfg.max_gap_days then st.last_day = d - cfg.max_gap_days; last = st.last_day end
    if last < d then nxt = last + 1 end
  end
  if not nxt then return end
  local ev0 = RT.stats.events
  local ctx = M.day_begin(st, S, nxt, emit)
  if ctx then ctx.ev0, ctx.frames, ctx.t0 = ev0, 1, os.clock(); RT.dctx, RT.dph, RT.dend = ctx, "towns", 0 end
end
local g_model = guarded("model", model_step)
local function day_advance()   -- one quantum of the day; called from pump by frames
  local c = RT.dctx
  c.frames = c.frames + 1
  if RT.dph == "towns" then
    if M.day_step(c, cfg.day_chunk) then RT.dph, RT.dend = "end", 0 end
  else
    RT.dend = RT.dend + 1
    if M.day_end_part(c, RT.dend) then
      RT.dctx = nil
      RT.stats.days = RT.stats.days + 1
      local st = RT.S and RT.S.stock
      tlog(string.format("stock day %d computed: towns=%d frames=%d bus_events=%d added=%d removed=%d sales=%d last_day=%d", c.day, c.n, c.frames,
        RT.stats.events - (c.ev0 or 0), RT.stats.added, RT.stats.removed, RT.stats.sales, st and st.last_day or -1))
    end
  end
end
local g_dayadv = guarded("model", function() return day_advance() end)

---------------------------------------------------------------------------------------------- player and surroundings
local function player_chars()
  local ok, list = pcall(function()
    local pi = getPlayerInterface()
    if not pi then return nil end
    local all = pi:getAllPlayerCharacters()
    if not all then return nil end
    local out = {}
    for _, c in pairs(all) do if c then out[#out + 1] = c end end
    return out
  end)
  if ok then return list end
  return nil   -- main menu / loading - "not ready", not an error
end
local function install_away()
  if M.away then return end
  M.away = function(tsid)   -- we rotate a shop only when no player character is near the town (the player does not see the change)
    local ok, res = pcall(function()
      local I = (ccfg() or {}).town_info
      I = I and I[tsid]
      local pcs = player_chars()
      if not (I and I.x and pcs and #pcs > 0) then return false end
      local r2 = cfg.rot_away_radius ^ 2
      for i = 1, math.min(#pcs, 12) do
        local p = pcs[i]:getPosition()
        if (p.x - I.x) ^ 2 + (p.z - I.z) ^ 2 < r2 then return false end
      end
      return true
    end)
    return ok and res or false
  end
end

local function gd_of(o)   -- in game: Faction has no getGameData (log 2026-11-12), the data is in the field data; RootObjectBase/Town have getGameData
  if not o then return nil end
  local ok, gd = pcall(function() return o.data end)
  if ok and gd then return gd end
  ok, gd = pcall(function() return o:getGameData() end)
  if ok and gd then return gd end
  ok, gd = pcall(function() return o:getData() end)
  return ok and gd or nil
end
local function fid_of(obj) local f = obj:getFaction(); local gd = gd_of(f); return gd and gd.stringID end
local function raw_building(o) return o:getHandle():getBuilding() end   -- without closures in the tick (PERF2)
local function raw_key(obj) return obj:getHandle():toString() end
local function as_building(o)   -- getObjectsWithinSphere gives a RootObject: isAShop/getInventory exist only in Building -> a cast through a handle (read only)
  local ok, b = pcall(raw_building, o)
  return ok and b or nil
end
local function key_of(obj)
  local ok, k = pcall(raw_key, obj)
  if ok and type(k) == "string" and k ~= "" then return k end
  return tostring(obj)
end
local function tsid_of(t) local gd = gd_of(t); return gd and gd.stringID end
local function town_of_building(b) return tsid_of(b:getTown()) end
local function town_of_char(ch) return tsid_of(ch:getCurrentTownLocation()) end
local function town_sid(obj)   -- API: a building (getTown) or any world object (getCurrentTownLocation)
  local okb, isb = pcall(function() return obj.getTown ~= nil end)   -- Character has no getTown (save_replay: ~60 thousand extra errors in 8 days)
  local ok, t = false, nil
  if okb and isb then ok, t = pcall(function() return obj:getTown() end) end
  if ok and t then return tsid_of(t) end
  return tsid_of(obj:getCurrentTownLocation())
end

---------------------------------------------------------------------------------------------- items
local REV   -- sid -> category (by the kmm_stock_items lists)
local function reverse()
  if REV then return REV end
  REV = {}
  for c, tiers in pairs(ITEMS.goods or {}) do for _, l in ipairs(tiers) do for _, s in ipairs(l) do REV[s] = c end end end
  for _, l in ipairs(ITEMS.weapons or {}) do for _, s in ipairs(l) do REV[s] = "weapons" end end
  for _, row in pairs(ITEMS.weapons_culture or {}) do for _, l in ipairs(row) do for _, s in ipairs(l) do REV[s] = "weapons" end end end
  for _, row in pairs(ITEMS.armour or {}) do for _, l in ipairs(row) do for _, s in ipairs(l) do REV[s] = "armor" end end end
  return REV
end

local function tier_of(S, fid)   -- 1..4 (T0..T3) by the conductor's tier shift (wealth, metal hunger)
  local C = conductor()
  local sh = 0
  if C and C.tier_shift and fid then local ok, v = pcall(C.tier_shift, fid); if ok and tonumber(v) then sh = v end end
  return clamp(2 + sh, 1, 4)
end

local function pick_sid(S, fid, cat)
  local tier = tier_of(S, fid)
  local list, ty
  if cat == "armor" then
    local CF = ccfg()
    local fname = CF and CF.factions and CF.factions[fid] and CF.factions[fid].name
    local row = fname and ITEMS.armour[fname]
    list = row and (row[tier] ~= nil and #row[tier] > 0 and row[tier] or row[math.max(1, tier - 1)])
    ty = ITEMS.type.ARMOUR
  elseif cat == "weapons" then
    local CF = ccfg()
    local fname = CF and CF.factions and CF.factions[fid] and CF.factions[fid].name
    local row = fname and ITEMS.weapons_culture[fname]
    list = (row and row[tier] and #row[tier] > 0) and row[tier] or ITEMS.weapons[tier]
    ty = ITEMS.type.WEAPON
  else
    -- the town's law: never an item the owner's culture bans or never spawns; the nearest tier with an allowed one, downwards first
    local g = ITEMS.goods[cat]
    if g then
      local at = clamp(tier - 1, 1, #g)
      local function allowed(i)
        local out = {}
        for _, sid in ipairs(g[i]) do if M.stockable(fid, sid) then out[#out + 1] = sid end end
        if #out > 0 then return out end
      end
      for i = at, 1, -1 do list = allowed(i); if list then break end end
      for i = at + 1, #g do if list then break end; list = allowed(i) end
    end
    ty = ITEMS.type.ITEM
  end
  if not list or #list == 0 then return nil end
  return list[math.random(#list)], ty
end

local function create_into(inv, sid, ty)
  local gw = getGameWorld()
  local gd = gw.gamedata:getData(sid, ty)
  if not gd then return false end
  if not inv:hasRoomForItem(gd) then return false, "full" end
  local item = gw.theFactory:createItem(gd, nil, nil, nil, -1, nil)
  if not item then return false end
  return inv:addItem(item, 1, false, true) and true or false   -- destroyOnFail: no items on the ground
end

-- filling/emptying of one inventory by the town store. kind: shop | storage | trader. Returns the number of operations.
local function work_inventory(S, inv, tsid, kind, budget)
  local st = S.stock
  local s = st.towns[tsid]
  if not s or budget <= 0 then return 0 end
  local rev = reverse()
  local have, items = {}, {}
  for _, it in ipairs(inv:getAllItems()) do
    if not it.isEquipped then
      local gd = it:getGameData()
      local c = gd and rev[gd.stringID]
      if c then have[c] = (have[c] or 0) + (it.quantity or 1); items[c] = items[c] or {}; table.insert(items[c], it) end
    end
  end
  local cats = {}
  if kind == "storage" then for _, c in ipairs(cfg.storage_cats) do cats[#cats + 1] = c end
  else for c in pairs(have) do cats[#cats + 1] = c end end   -- a shop trades in what it traded in: the specialization stays
  table.sort(cats)
  local ops = 0
  local slots = cfg.slots[kind] or 6
  for _, c in ipairs(cats) do
    if ops >= budget then break end
    local r = M.level(st, tsid, c) or 0
    local target = math.floor(slots * clamp(r, 0, 2) + 0.5)
    local h = have[c] or 0
    local reserve = cfg.shelf_reserve or 0.4
    if h < target and r > math.max(cfg.deficit, reserve) and c ~= "weapons" then
      local units = cfg.units_per_item[c] or 1
      local spare = math.floor((r - reserve) * (M.T(st, s, c) or 0) / units)   -- surplus over the reserve, in items
      for _ = 1, math.min(target - h, budget - ops, spare) do
        if (s.q[c] or 0) < units then break end
        local sid, ty = pick_sid(S, s.owner, c)
        if not sid then break end
        local ok, why = create_into(inv, sid, ty)
        if why ~= "full" or not cfg.continue_filling then ops = ops + 1 end   -- T-015: a full inventory is a refusal checked before any engine write, not an operation
        if not ok then break end
        M.take(st, tsid, c, units)
        RT.rebase_town[tsid] = true
        RT.stats.added = RT.stats.added + 1
      end
    elseif h > target and r < cfg.deficit * 1.5 and cfg.remove_when_short and items[c] then
      for _, it in ipairs(items[c]) do   -- a shortage in the town: shelves empty out (only items from our lists, not worn)
        if ops >= budget or h <= target then break end
        local n = math.min(it.quantity or 1, h - target)
        inv:removeItemAutoDestroy(it, n)
        M.add(st, tsid, c, n * (cfg.units_per_item[c] or 1))   -- the goods go back to the town store (residents eat them), not into thin air
        RT.rebase_town[tsid] = true
        h = h - n; ops = ops + 1
        RT.stats.removed = RT.stats.removed + n
      end
    end
  end
  return ops
end

-- TOWNLIFE: a deferred change of a shop's specialization (the decision was taken by the model while the player was not nearby). The real shop of the town at the first
-- entry of the player into the radius: our items of the old category return to the town store, the new category is added by the store level.
-- The vanilla assortment of the shop and its owner do not change (Lua cannot do this); the runtime does not put weapons.
local function apply_rot(S, inv, tsid, budget)
  if not cfg.rot_apply then return 0 end
  local st = S.stock
  local p = M.rot_pending(st, tsid)
  if not p then return 0 end
  local day = game_day() or 0
  if day - p.day > (M.DEFAULTS.rot_pending_days or 6) then M.rot_done(st, tsid); return 0 end
  budget = math.min(budget, cfg.rot_apply_ops or 8)
  local rev, ops, a0, r0 = reverse(), 0, RT.stats.added, RT.stats.removed
  for _, it in ipairs(inv:getAllItems()) do
    if ops >= budget then break end
    if not it.isEquipped then
      local gd = it:getGameData()
      if gd and rev[gd.stringID] == p.from then
        local n = it.quantity or 1
        inv:removeItemAutoDestroy(it, n)
        M.add(st, tsid, p.from, n * (cfg.units_per_item[p.from] or 1))
        ops = ops + 1; RT.stats.removed = RT.stats.removed + n
      end
    end
  end
  local s = st.towns[tsid]
  if s and p.to ~= "weapons" then
    local r = M.level(st, tsid, p.to) or 0
    local target = math.floor((cfg.slots.shop or 10) * clamp(r, 0, 2) + 0.5)
    local units = cfg.units_per_item[p.to] or 1
    for _ = 1, target do
      if ops >= budget or (s.q[p.to] or 0) < units then break end
      local sid, ty = pick_sid(S, s.owner, p.to)
      if not sid then break end
      ops = ops + 1
      if not create_into(inv, sid, ty) then break end
      M.take(st, tsid, p.to, units)
      RT.stats.added = RT.stats.added + 1
    end
  end
  RT.rebase_town[tsid] = true
  M.rot_done(st, tsid)
  tlog(string.format("shop restocked after rotation in %s: %s -> %s (+%d -%d)", tname(tsid), p.from, p.to, RT.stats.added - a0, RT.stats.removed - r0))
  return ops
end

---------------------------------------------------------------------------------------------- passes near the player
-- T-001 H: a storage crate - Inventory::isAContainer or Building:getFunctionStuff (StorageBuilding); isAContainer is not true for building crates
-- in game (probe 22.11: containers=0 on 2424 buildings), the town store did not reach the shelves
local function is_storage(b, inv)
  if inv:isAContainer() then return true end
  local ok, fs = pcall(function() return b:getFunctionStuff() end)
  if not (ok and fs ~= nil) then return false end
  local okp, pb = pcall(function() return b:getProductionBuilding() end)   -- ProductionBuilding is also a StorageBuilding: workbenches and farms are not a store
  return okp and pb == nil
end
local BUF
local function nearby_buildings(pc)
  if not BUF then BUF = lektor.new("RootObject*") end   -- one buffer per session (ContainersReference: do not allocate in the tick)
  BUF:clear()
  getGameWorld():getObjectsWithinSphere(BUF, pc:getPosition(), cfg.scan_radius, 0, cfg.max_objects, nil)   -- 0 = itemType.BUILDING
  local out = {}
  for _, o in ipairs(BUF) do local b = as_building(o); if b then out[#out + 1] = b end end
  return out
end

-- T-001 H: a pass = the list of buildings of one sphere query (handles, not pointers: a building may unload between frames) and a shared budget;
-- the first quantum of a pass - only the sphere query (T-018 6); then per quantum - up to the first processed building, the rest of the pass in RT.sc_pass (pump queues scan again).
local function scan(S, pcs, day)
  if not (cfg.materialize and ITEMS) then RT.sc_pass = nil; return end
  local pc = pcs[1]
  local pf = (ccfg() or {}).player_faction
  local P = RT.sc_pass
  RT.sc_pass = nil
  if not P then
    local hs = {}
    for _, b in ipairs(nearby_buildings(pc)) do local okh, h = pcall(function() return b:getHandle() end); if okh and h then hs[#hs + 1] = h end end
    P = { hs = hs, i = 1, budget = cfg.max_ops_per_pass, nb = 0 }
    RT.what.scan = "sphere query, " .. #hs .. " buildings"
    if #hs > 0 then RT.sc_pass = P; return end   -- T-018 6: the sphere query is one quantum, the first building the next (a pass was one 20..34 ms hitch)
  end
  local budget, nb = P.budget, P.nb
  local walked, step = 0, cfg.scan_walk or 15
  while P.i <= #P.hs do
    if walked >= step then RT.sc_pass = { hs = P.hs, i = P.i, budget = budget, nb = nb }; RT.what.scan = "walk of " .. walked; return end
    walked = walked + 1
    RT.what.scan = "walk of " .. walked
    local h = P.hs[P.i]
    P.i = P.i + 1
    if nb >= cfg.max_buildings_per_pass or budget <= 0 then break end
    local okb, b = pcall(function() if h.isValid and not h:isValid() then return nil end; return h:getBuilding() end)   -- unloaded - skip
    if not (okb and b) then b = nil end
    if b then
    local k = key_of(b)
    if RT.nvisited > 3000 then RT.visited, RT.nvisited = {}, 0 end
    if day - (RT.visited[k] or -1e9) >= cfg.revisit_days then
      if not RT.visited[k] then RT.nvisited = RT.nvisited + 1 end
      RT.visited[k] = day
      local fid = b:hasFaction() and fid_of(b) or nil
      if fid ~= pf then
        local tsid = town_of_building(b)
        local inv = tsid and S.stock.towns[tsid] and b:getInventory()
        if inv then
          local kind = b:isAShop() and "shop" or (cfg.storage and is_storage(b, inv) and "storage") or nil
          if kind then
            local a0, r0 = RT.stats.added, RT.stats.removed
            if kind == "shop" and not off("rot_apply") then   -- TOWNLIFE: its own protection - an error disables only the rotation, not the store
              local okr, o = pcall(apply_rot, S, inv, tsid, budget)
              if okr then budget = budget - (o or 0); h_ok("rot_apply") else fail("rot_apply", o) end
            end
            budget = budget - work_inventory(S, inv, tsid, kind, budget)
            if RT.stats.added > a0 or RT.stats.removed > r0 then
              tlog(string.format("restock %s in %s: +%d -%d (stock food=%.2f metal=%.2f)", kind, tname(tsid), RT.stats.added - a0, RT.stats.removed - r0,
                M.level(S.stock, tsid, "food") or -1, M.level(S.stock, tsid, "metal") or -1))
            end
            if cfg.continue_filling and budget <= 0 and (RT.stats.added > a0 or RT.stats.removed > r0) then RT.visited[k] = nil end   -- T-015: progress cut by the budget: the next pass goes on here
            nb = nb + 1
            RT.what.scan = string.format("walk of %d, filled a %s: +%d -%d", walked, kind, RT.stats.added - a0, RT.stats.removed - r0)
            RT.stats.buildings = RT.stats.buildings + 1
            if P.i <= #P.hs and nb < cfg.max_buildings_per_pass and budget > 0 then RT.sc_pass = { hs = P.hs, i = P.i, budget = budget, nb = nb }; return end
          end
        end
      end
    end
    end
  end
end
local g_scan = guarded("materialize", scan)

-- shared snapshot of loaded NPCs (PERF2): KMM_Gov.snapshot(ttl); no Gov / error -> nil, and nearby_npcs goes by the old walk
local function gov_snap()
  local g = rawget(_G, "KMM_Gov")
  if not (g and g.snapshot) or cfg.use_snapshot == false then return nil end
  local ok, snap = pcall(g.snapshot, cfg.snap_ttl or 4)
  if ok and type(snap) == "table" and snap.list then return snap end
  return nil
end
-- returns a list of characters and (if there was a snapshot) a table ch -> snapshot record (cache trader/town/fid without repeated API calls)
local function nearby_npcs(pc, r)
  local px, pz
  local p = pc:getPosition(); px, pz = p.x, p.z
  local out = {}
  local snap = gov_snap()
  if snap then
    local R, r2 = {}, r * r
    for _, rec in ipairs(snap.list) do
      if not rec.dead and (rec.x - px) ^ 2 + (rec.z - pz) ^ 2 <= r2 and not rec.unique then out[#out + 1] = rec.ch; R[rec.ch] = rec end
    end
    return out, R
  end
  for ch in pairs(getGameWorld():getCharacterUpdateList()) do
    if not ch:isPlayerCharacter() and not ch:isDead() and not ch:isUnique() then
      local q = ch:getPosition()
      if (q.x - px) ^ 2 + (q.z - pz) ^ 2 <= r * r then out[#out + 1] = ch end
    end
  end
  return out
end
-- the snapshot may be stale up to ttl: before acting on a character - a live isDead check
local function npc_alive(ch, R)
  if not (R and R[ch]) then return true end
  local ok, d = pcall(ch.isDead, ch)
  return ok and not d
end
-- S5: whether a squad is a trading one is a property of the platoon: a cache by platoon key per session (instead of getIsTrader on every NPC in every pass);
-- the value is also put into the snapshot record (rawset) - Traces does not request it again in the same frame
local PKT, npkt = {}, 0
local function rec_trader(rec)
  local v = rawget(rec, "trader")
  if v ~= nil then return v end
  local k = rec.pkey
  if k and k ~= "" and PKT[k] ~= nil then v = PKT[k]; rawset(rec, "trader", v); return v end
  v = rec.trader
  if k and k ~= "" then
    if npkt >= 2000 then PKT, npkt = {}, 0 end
    if PKT[k] == nil then npkt = npkt + 1 end
    PKT[k] = v
  end
  return v
end
local function npc_trader(ch, R)
  local rec = R and R[ch]
  if rec then return rec_trader(rec) and true or false end
  local pl = ch:getPlatoon()
  return (pl and pl:getIsTrader()) and true or false
end
local function npc_town_sid(ch, R)
  local rec = R and R[ch]
  if rec then return tsid_of(rec.town or nil) end
  return town_of_char(ch)
end
local function npc_fid(ch, R)
  local rec = R and R[ch]
  if rec then return rec.fid end
  return fid_of(ch)
end

-- NATIVE: native call crash guard (pcall does not catch an engine crash): lock before the first call; a lock at start = the previous session crashed -> .off for good
local PROBE = {}
local PDIR = KMM_ROOT("C:/KenshiModMap/state/")
local function probe_ok(x)
  if PROBE[x] == nil then
    local st = true
    pcall(function()
      local f = io.open(PDIR .. "probe_" .. x .. ".off", "r")
      if f then f:close(); st = false; return end
      f = io.open(PDIR .. "probe_" .. x .. ".lock", "r")
      if f then
        f:close(); st = false
        local o = io.open(PDIR .. "probe_" .. x .. ".off", "w"); if o then o:write("disabled: previous session crashed in ", x); o:close() end
        os.remove(PDIR .. "probe_" .. x .. ".lock")
      end
    end)
    PROBE[x] = st
  end
  return PROBE[x]
end
local function probe_call(x, fn)
  if not probe_ok(x) then return false end
  local lock = PDIR .. "probe_" .. x .. ".lock"
  local first = not PROBE[x .. "#done"]
  if first then pcall(function() local f = io.open(lock, "w"); if f then f:write(tostring(os.time())); f:close() end end) end
  local ok = pcall(fn)
  if first then pcall(os.remove, lock); PROBE[x .. "#done"] = true end
  return ok
end
-- vanilla itself refreshes a trader's shop once per vendors refresh time (SQUAD_TEMPLATE); we ask it to do so BEFORE our handout (the method checks the term itself),
-- so that vanilla fills the base, and the store only finishes "what and how much" and the following vanilla cycle does not wipe out the fresh handout.
local function native_refresh(ch)
  if not cfg.native_refresh or off("native_refresh") then return false end
  local ok, done = pcall(function()
    local ap = ch:getPlatoon()
    if not (ap and ap.refreshInventory) then return false end
    return probe_call("refreshInventory", function() ap:refreshInventory(false) end)
  end)
  if not ok then fail("native_refresh", done); return false end
  h_ok("native_refresh")
  if done then RT.stats.native = (RT.stats.native or 0) + 1 end
  return done
end

-- FPS 2026-11-18: one trader per quantum; the rest of the pass (max_traders_per_pass, the shared budget max_ops_per_pass) -
-- by the next beat (pump queues traders again). The frame peak is one restock, not two.
local function traders(S, pcs, day)
  if not (cfg.traders and cfg.materialize and ITEMS) then RT.tr_pass = nil; return end
  local P = RT.tr_pass or { left = cfg.max_traders_per_pass, budget = cfg.max_ops_per_pass }
  RT.tr_pass = nil
  local budget, n = P.budget, 0
  local list, R = nearby_npcs(pcs[1], cfg.scan_radius)
  for _, ch in ipairs(list) do
    if n >= P.left or budget <= 0 then break end
    if n >= 1 then RT.tr_pass = { left = P.left - n, budget = budget }; break end   -- one more candidate: the next quantum
    if npc_trader(ch, R) and npc_alive(ch, R) then
            -- test 2026-11-13: getIsTrader is true for all members of a trading squad (caravan guards) -> ~30 restocks in 1.5 min in Mongrel.
            -- The key is the squad: one squad character is restocked per revisit_days (the first met), guards do not carry goods.
      local rec = R and R[ch]
      local okp, pid = true, rec and rec.pkey   -- S5: the platoon key is already in the snapshot record
      if not (pid and pid ~= "") then
        okp, pid = pcall(function() local ap = ch:getPlatoon(); local me = ap and (ap.me or ap); return me and me:getPlatoonStringID() end)   -- ActivePlatoon -> .me (Platoon), as in Gov (save_replay 2026-11-13)
      end
      local k = (okp and type(pid) == "string" and pid ~= "") and ("pl:" .. pid) or key_of(ch)
      if day - (RT.visited[k] or -1e9) >= cfg.revisit_days then
        RT.visited[k] = day
        local tsid = npc_town_sid(ch, R)
        if tsid and S.stock.towns[tsid] then
          local a0, r0 = RT.stats.added, RT.stats.removed
          native_refresh(ch)
          budget = budget - work_inventory(S, ch:getInventory(), tsid, "trader", budget)
          if cfg.continue_filling and budget <= 0 and (RT.stats.added > a0 or RT.stats.removed > r0) then RT.visited[k] = nil end   -- T-015: progress cut by the budget: the next pass goes on here
          if RT.stats.added > a0 or RT.stats.removed > r0 then
            tlog(string.format("restock trader in %s: +%d -%d", tname(tsid), RT.stats.added - a0, RT.stats.removed - r0))
          end
          n = n + 1
          RT.stats.traders = RT.stats.traders + 1
        end
      end
    end
  end
end
local g_traders = guarded("traders", traders)


---------------------------------------------------------------------------------------------- player sales and the relic forge
local function counts_of(inv)   -- by category; and by item for the goods that some culture bans
  local rev, have, bad = reverse(), {}, {}
  for _, it in ipairs(inv:getAllItems()) do
    if not it.isEquipped then
      local gd = it:getGameData()
      local sid = gd and gd.stringID
      local c = sid and rev[sid]
      if c then
        have[c] = (have[c] or 0) + (it.quantity or 1)
        if M.illegal_somewhere(sid) then bad[sid] = (bad[sid] or 0) + (it.quantity or 1) end
      end
    end
  end
  return have, bad
end
local function near_player(pcs, obj, r)
  local q = obj:getPosition()
  for i = 1, math.min(#pcs, 6) do
    local p = pcs[i]:getPosition()
    if (p.x - q.x) ^ 2 + (p.z - q.z) ^ 2 <= r * r then return true end
  end
  return false
end
-- inventory snapshot of a trader/shop: growth of our items without our restock and with the player within trade radius = a player sale.
-- Conservative: our restock and the vanilla restock (a jump > sale_max_items or without the player nearby) reset the snapshot, not count.
local function sale_check(S, pcs, obj, key, tsid, fid, pf)
  local st = S.stock
  local s = st.towns[tsid]
  if not s or fid == pf then return end
  local have, bad = counts_of(obj:getInventory())
  local prev = RT.snap[key]
  local now = os.clock()
  RT.snap[key] = { c = have, i = bad }
  RT.snap_t = RT.snap_t or {}
  local pt = RT.snap_t[key]; RT.snap_t[key] = now
  if prev and (not pt or now - pt > cfg.sale_seconds * 3) then prev = nil end   -- an old snapshot (the player left) - do not compare
  if not prev then RT.nsnap = RT.nsnap + 1; return end
  if RT.rebase_town[tsid] then return end
  if not near_player(pcs, obj, cfg.sale_radius) then return end
  local total, add = 0, {}
  for c, n in pairs(have) do local d = n - (prev.c[c] or 0); if d > 0 then add[c] = d; total = total + d end end
  -- CONTRA: new items that the town owner's law bans, counted per item (a swap inside one category keeps the category count)
  local rev, sids, hot, nhot = reverse(), {}, {}, 0
  for sid in pairs(bad) do sids[#sids + 1] = sid end
  table.sort(sids)
  for _, sid in ipairs(sids) do
    local d = bad[sid] - (prev.i[sid] or 0)
    local okc, ill = pcall(M.illegal, st, s.owner, sid)
    if d > 0 and okc and ill then
      local c = rev[sid]
      hot[c] = hot[c] or { item = sid, n = 0 }
      hot[c].n = hot[c].n + d; nhot = nhot + d
    end
  end
  if (total == 0 and nhot == 0) or total > cfg.sale_max_items or nhot > cfg.sale_max_items then return end
  for _, c in ipairs(KMM_Stock.CATS) do   -- sale of the illegal for the owner: the guards may catch
    local h = hot[c]
    if h then
      local CC = (ccfg() or {}).params
      CC = CC and CC.contra or {}
      local dday = math.floor(game_day() or 0)
      RT.caught = RT.caught or {}
      if (RT.caught[tsid] or -1) < dday and math.random() < (CC.caught or 0.25) * (CC.caught_yield or 0.5) then
        RT.caught[tsid] = dday
        local I = (ccfg() or {}).town_info
        emit({ type = "contraband_caught", town_sid = tsid, town_name = I and I[tsid] and I[tsid].name or tsid, cat = c, item = h.item, n = h.n, a = s.owner })
      end
    end
  end
  for c, d in pairs(add) do
    local lvl = M.level(st, tsid, c) or 1
    M.add(st, tsid, c, d * (cfg.units_per_item[c] or 1))
    RT.stats.sales = RT.stats.sales + 1; RT.stats.sold_items = RT.stats.sold_items + d
    tlog(string.format("player sold %d x %s in %s (shelf was %.2f)", d, c, tname(tsid), lvl))
    if d >= cfg.sale_emit_min or lvl < cfg.deficit * 1.5 then
      local I = (ccfg() or {}).town_info
      emit({ type = "player_sold", town_sid = tsid, town_name = I and I[tsid] and I[tsid].name or tsid, cat = c, n = d, a = s.owner, added = true })
    end
  end
end
-- FPS 2026-11-18: sales - two quanta in different frames: shop buildings (sales) and NPC traders by snapshot (sales_npc)
local function sales(S, pcs, day)
  if not (cfg.player_sales and ITEMS) then return end
  local pf = (ccfg() or {}).player_faction
  if RT.nsnap > 400 then RT.snap, RT.snap_t, RT.nsnap = {}, {}, 0 end
  local seen = {}
  for i = 1, math.min(#pcs, 3) do
    if not BUF then BUF = lektor.new("RootObject*") end
    BUF:clear()
    getGameWorld():getObjectsWithinSphere(BUF, pcs[i]:getPosition(), cfg.sale_radius, 0, cfg.sale_max_objects, nil)
    local list = {}
    for _, o in ipairs(BUF) do local bb = as_building(o); if bb then list[#list + 1] = bb end end
    for _, b in ipairs(list) do
      local k = "b:" .. key_of(b)
      if not seen[k] and b:isAShop() then
        seen[k] = true
        local fid = b:hasFaction() and fid_of(b) or nil
        local tsid = town_of_building(b)
        if tsid and b:getInventory() then sale_check(S, pcs, b, k, tsid, fid, pf) end
      end
    end
  end
  RT.sales_npc = true   -- NPC traders - the next quantum (pump queues sales_npc)
end
local function sales_npc(S, pcs, day)
  if not (cfg.player_sales and ITEMS) then RT.rebase_town = {}; return end
  local pf = (ccfg() or {}).player_faction
  local seen = {}
  local list, R = nearby_npcs(pcs[1], cfg.sale_radius + 10)
  for _, ch in ipairs(list) do
    if npc_trader(ch, R) and npc_alive(ch, R) then
      local k = "c:" .. key_of(ch)
      local tsid = npc_town_sid(ch, R)
      if not seen[k] and tsid then seen[k] = true; sale_check(S, pcs, ch, k, tsid, npc_fid(ch, R), pf) end
    end
  end
  RT.rebase_town = {}
end
local g_sales = guarded("player_sales", sales)
local g_sales_npc = guarded("player_sales", sales_npc)

local function is_relic(it)
  local gd = it:getGameData()
  if not gd then return false end
  return (cfg.relic_names[gd.name] or cfg.relic_sids[gd.stringID]) and true or false
end
local function relic(S, pcs, day)
  if not cfg.relic_forge then return end
  S.stock.flags = S.stock.flags or {}
  if S.stock.flags.player_relic_forge then return end
  for i = 1, math.min(#pcs, 40) do
    local inv = pcs[i]:getInventory()
    if inv then
      for _, it in ipairs(inv:getAllItems()) do
        if is_relic(it) then
          S.stock.flags.player_relic_forge = day
          RT.stats.relic = RT.stats.relic + 1
          local gd = it:getGameData()
          emit({ type = "player_relic_forge", item = gd.stringID, a = (ccfg() or {}).player_faction })
          return
        end
      end
    end
  end
end
local g_relic = guarded("relic_forge", relic)

---------------------------------------------------------------------------------------------- tick
local function reset_ready() RT.ready, RT.polls, RT.seen_clock, RT.seen_day = false, 0, nil, nil end

-- TRADE: heavy passes are queued and executed one per call (quanta by frames), so that one tick call does not stack up
-- model + scan + traders + sales + buy and does not blow the Gov budget. Order: the unfinished store day, then the queue.
local JOBS = { scan = function(S, pcs, day) g_scan(S, pcs, day) end, traders = function(S, pcs, day) g_traders(S, pcs, day) end,
               sales = function(S, pcs, day) g_sales(S, pcs, day) end, relic = function(S, pcs, day) g_relic(S, pcs, day) end,
               sales_npc = function(S, pcs, day) g_sales_npc(S, pcs, day) end }
local function push_job(nm) for _, x in ipairs(RT.jobs) do if x == nm then return end end; RT.jobs[#RT.jobs + 1] = nm end
-- S5: NPC passes (traders/sales/buy) take the shared Gov snapshot; in game it lives one frame, and a pass in its own frame = its own rebuild.
-- So they wait for the first frame of the shared beat floor(os.clock() / SNAP_BEAT) (the same beat as Traces/Self) and all go in it together:
-- one rebuild for three modules instead of three to five. Passes without NPCs (scan/relic) still go one per frame.
local SNAP_BEAT = 3
local STAMP, stamp_t = nil, -1e9
local function stamp_mode()   -- true: there is a frame stamp getTimeStamp (game); an offline stub without it - the old schedule (check once per 10 s)
  if STAMP then return true end
  local now = os.clock()
  if now - stamp_t < 10 and now >= stamp_t then return false end
  stamp_t = now
  local ok, v = pcall(function() return getGameWorld():getTimeStamp() end)
  STAMP = (ok and type(v) == "number") or nil
  return STAMP == true
end
-- FPS 2026-11-18: NPC passes still go together in the first frame of the beat (a shared snapshot and one has() check per frame),
-- but lighter: a trader - one per beat (traders queues itself again), shop buildings (sales) - a separate frame outside the beat.
local NPC_JOB = { traders = true, sales_npc = true, buy = true }
RT.slow, RT.slow_t, RT.what = {}, {}, {}
local QF
local function qclock()   -- T-001: quantum timer - the plugin's QPC (KMM_Native.clock_fn), otherwise os.clock
  if QF then return QF end
  local n = rawget(_G, "KMM_Native")
  local ok, f = pcall(function() return type(n) == "table" and type(n.clock_fn) == "function" and n.clock_fn() or nil end)
  if ok and type(f) == "function" then QF = f; return f end
  return os.clock
end
local function pump(bf)   -- true if a quantum was executed; bf - the first frame of the snapshot beat
  if (RT.sc_pass or RT.tr_pass) and (RT.S ~= (conductor() and conductor().state()) or RT.E ~= world_epoch()) then
    RT.sc_pass, RT.tr_pass = nil, nil   -- T-017 review: a pass holds building handles; a new world epoch drops it before any call on them
  end
  if RT.dctx then
    if off("model") or RT.S ~= (conductor() and conductor().state()) or RT.E ~= world_epoch() then RT.dctx = nil
    else g_dayadv(); return true end
  end
  local pick
  if not stamp_mode() then local nm = table.remove(RT.jobs, 1); pick = nm and { nm }   -- offline without a frame stamp: one by one, as before
  elseif bf then
    pick = {}
    for i = #RT.jobs, 1, -1 do if NPC_JOB[RT.jobs[i]] then table.insert(pick, 1, table.remove(RT.jobs, i)) end end
    if #pick == 0 then pick = nil end
  end
  if not pick and stamp_mode() then
    for i, nm in ipairs(RT.jobs) do if not NPC_JOB[nm] then pick = { table.remove(RT.jobs, i) }; break end end
  end
  if not pick then return false end
  local S = RT.S
  local pcs = player_chars()
  local day = game_day()
  if not (S and S.stock and S.stock.towns and pcs and #pcs > 0 and day) then return false end
  for _, nm in ipairs(pick) do
    local f = qclock()
    local t0 = f()
    JOBS[nm](S, pcs, day)
    local ms = (f() - t0) * 1000
    local q = RT.slow[nm]
    if ms > (q or 0) then RT.slow[nm] = ms end
    if ms >= (cfg.slow_ms or 8) and os.clock() - (RT.slow_t[nm] or -1e9) >= 300 then   -- a sign: <= 1 line per pass per 5 min
      RT.slow_t[nm] = os.clock()
      slog(string.format("slow quantum %s %.1f ms (peak %.1f, clock %s)%s", nm, ms, RT.slow[nm], f == os.clock and "os.clock" or "qpc",
           RT.what[nm] and (" - " .. RT.what[nm]) or ""))
    end
  end
  if RT.sc_pass then   -- T-001 H: the pass over buildings is not finished - the next building by the next quantum
    push_job("scan")
    if not stamp_mode() then table.insert(RT.jobs, 1, table.remove(RT.jobs)) end
  end
  if RT.tr_pass then   -- the traders pass is not finished: the next trader - in the next beat (offline - the next quantum)
    push_job("traders")
    if not stamp_mode() then table.insert(RT.jobs, 1, table.remove(RT.jobs)) end
  end
  if RT.sales_npc then   -- shops are processed: NPC traders - in the nearest beat window (shared snapshot), offline - the next quantum
    RT.sales_npc = nil; push_job("sales_npc")
    if not stamp_mode() then table.insert(RT.jobs, 1, table.remove(RT.jobs)) end
  end
  return true
end

local function tick()
  local t = os.clock()
  local beat = math.floor(t / SNAP_BEAT)
  local bf = beat ~= RT.beat
  RT.beat = beat
  if RT.ready and (RT.dctx or RT.jobs[1]) and pump(bf) then return end
  if t - RT.t_poll < ((cfg and cfg.poll_seconds) or 1) then return end
  RT.t_poll = t
  if not cfg then load_cfg(); install_away() end
  if not cfg.enabled then return end
  local C = conductor()
  if not C then return end
  local pcs = player_chars()
  if not pcs or #pcs == 0 then if RT.ready or RT.seen_clock then reset_ready() end; RT.jobs, RT.dctx = {}, nil; return end
  local day = game_day()
  if not day then return end
  if not RT.ready then   -- a lazy start: characters exist for N polls, M seconds, and game time has started
    RT.polls = RT.polls + 1
    if not RT.seen_clock then RT.seen_clock, RT.seen_day = t, day; return end
    if RT.polls < cfg.start_delay_polls or t - RT.seen_clock < cfg.start_delay_seconds
       or (day - RT.seen_day) * 24 < cfg.start_delay_hours then return end
    RT.ready = true
  end
  local S = C.state()
  if type(S) ~= "table" or type(S.F) ~= "table" then return end
  g_model(S, day)
  if off("model") or not (S.stock and S.stock.towns) then return end
  if t - RT.t_scan >= cfg.scan_seconds then RT.t_scan = t; push_job("scan"); push_job("traders") end
  if t - RT.t_sale >= cfg.sale_seconds then RT.t_sale = t; push_job("sales") end
  if t - RT.t_relic >= cfg.relic_seconds then RT.t_relic = t; push_job("relic") end
end
local g_tick = guarded("tick", tick)

---------------------------------------------------------------------------------------------- public API (_G.KMM_Stock, for TOWN)
local function stock_ready()
  local C = conductor()
  local S = C and C.state()
  if type(S) == "table" and type(S.stock) == "table" and S.stock.towns and M then return S.stock, S end
end
local function safe(nm, fn) local g = guarded("api_" .. nm, fn); return function(...) return g(...) end end

-- R1: category prices by the town store: { x = {cat = multiplier}, siege = bool, sig = "basket of levels" } (sig changes on a deficit/surplus/siege)
local function price_x(st, tsid)
  local s = st.towns[tsid]
  if not s then return nil end
  local G = cfg.tgm or DEFAULTS.tgm
  local sieged = (s.siege or -1) >= (st.last_day or 0)
  local SH = G.short or DEFAULTS.tgm.short
  local shorts = type(s.short) == "table" and s.short or nil
  local RK = G.racket or DEFAULTS.tgm.racket
  local racket = false   -- gang racket mark: alive up to its last day, then dropped
  if s.racket ~= nil then
    if type(s.racket) == "number" and s.racket >= (st.last_day or 0) then racket = RK.enabled ~= false
    else s.racket, s.racket_by, s.racket_g, s.racket_turf = nil, nil, nil, nil end
  end
  local x, sig = {}, {}
  for _, c in ipairs(KMM_Stock.CATS) do
    local lv = M.level(st, tsid, c)
    if lv then
      local sh = false   -- lost-caravan mark: alive up to its last day; an expired one is dropped (the sig then changes and the price is rewritten)
      if shorts and shorts[c] ~= nil then
        if type(shorts[c]) == "number" and shorts[c] >= (st.last_day or 0) then sh = SH.enabled ~= false
        else shorts[c] = nil; if next(shorts) == nil then s.short = nil; shorts = nil end end
      end
      local v = (lv < 1) and (1 + (G.def or 0.6) * (1 - math.max(lv, 0))) or (1 - (G.glut or 0.15) * (math.min(lv, 3) - 1))
      if sieged then v = v * ((G.siege or {})[c] or 1) end
      if sh then v = v * (tonumber(SH.x) or 1.3) end
      if racket and (RK.cats or DEFAULTS.tgm.racket.cats)[c] then v = v * (tonumber(RK.x) or 1.1) end
      x[c] = clamp(v, G.min or 0.6, G.max or 1.8)
      sig[#sig + 1] = c .. ((lv < (cfg.deficit or 0.2)) and "d" or (lv > (G.glut_lv or 2.5)) and "g" or "n") .. (sh and "!" or "")   -- "!" = lost-caravan mark alive
    end
  end
  -- contraband is priced per item (cat_items), not here; the sig names an owner whose law bans goods, so a new owner rewrites prices
  local law = M.bans_goods(s.owner) and ("|B:" .. s.owner) or ""
  return { x = x, siege = sieged, sig = table.concat(sig, ",") .. (sieged and "|S" or "") .. (racket and "|R" or "") .. law }
end
-- R1: items of a category for town prices: { {sid, itemType, contraband multiplier by the owner's law}, ... } (the owner's culture first, without repeats, <= tgm.cat_max); a cache by owner; read only
local CATI = {}
local function cat_items(fid, cat)
  local key = cat .. "|" .. tostring(fid)
  if CATI[key] then return CATI[key] end
  local G = cfg.tgm or DEFAULTS.tgm
  local cap, out, seen = G.cat_max or 40, {}, {}
  local function add(tiers, ty) for _, l in ipairs(tiers or {}) do for _, sid in ipairs(l) do
    if #out < cap and not seen[sid] then seen[sid] = true; out[#out + 1] = { sid, ty, M.price_for(nil, fid, sid) } end
  end end end
  local CF = ccfg()
  local fname = CF and CF.factions and CF.factions[fid] and CF.factions[fid].name
  if cat == "weapons" then add(fname and ITEMS.weapons_culture[fname], ITEMS.type.WEAPON); add(ITEMS.weapons, ITEMS.type.WEAPON)
  elseif cat == "armor" then add(fname and ITEMS.armour[fname], ITEMS.type.ARMOUR)
  else add(ITEMS.goods[cat], ITEMS.type.ITEM) end
  CATI[key] = out
  return out
end

KMM_Stock = KMM_Stock or {}
KMM_Stock.version = VERSION
KMM_Stock.CATS = { "food", "metal", "weapons", "armor", "med", "drugs", "lux", "scrap" }
KMM_Stock.day_edge = function() RT.t_poll = -1e9 end   -- hookbus day edge (Gov, via Conductor Runtime): the next tick polls the day now; the poll gap stays as fallback
-- level of a town category: share of the norm (0..3; < 0.2 deficit, > 2.5 overflow) or nil
KMM_Stock.level = safe("level", function(tsid, cat) local st = stock_ready(); return st and M.level(st, tsid, cat) end)
-- town stock: { q = {cat = units}, T = norm, owner = fid, city = bool, siege = bool } or nil (a copy)
KMM_Stock.stock = safe("stock", function(tsid)
  local st, S = stock_ready(); local s = st and st.towns[tsid]
  if not s then return nil end
  local q = {}; for k, v in pairs(s.q) do q[k] = v end
  return { q = q, T = M.T(st, s), owner = s.owner, city = s.city, siege = (s.siege or -1) >= (st.last_day or 0) }
end)
-- write off / add units (TOWN: a porter took to a shop, a caravan took away, a master put a product). Returns the actual amount.
KMM_Stock.take = safe("take", function(tsid, cat, units) local st = stock_ready(); return st and M.take(st, tsid, cat, units) or 0 end)
-- C1: the one spend rule (units; the level falls at once). Conductor stock_spend, Tempo meals and Town forward here: Stock is the only writer of the store.
KMM_Stock.spend = safe("spend", function(tsid, cat, units) local st = stock_ready(); return st and M.spend(st, tsid, cat, units) or 0 end)
KMM_Stock.add = safe("add", function(tsid, cat, units) local st = stock_ready(); return st and M.add(st, tsid, cat, units) or 0 end)
-- a product of the visible chain was delivered (TOWN): + to the store and into the daily credit of the model's workshops (without double counting)
KMM_Stock.made = safe("made", function(tsid, cat, units) local st = stock_ready(); return st and M.made(st, tsid, cat, units) or 0 end)
-- which item of a category (armour; weapons - no) to forge for a town by the owner's tier: sid, itemType or nil (without side effects)
KMM_Stock.pick_item = safe("pick_item", function(tsid, cat)
  local st, S = stock_ready(); local s = st and st.towns[tsid]
  if not (s and ITEMS) or cat ~= "armor" then return nil end
  return pick_sid(S, s.owner, cat)
end)
-- what a town workshop is producing now: { making = "weapons"|"armor"|"idle"|"no_metal", rate = units/day }
KMM_Stock.workshop = safe("workshop", function(tsid)
  local st = stock_ready(); local s = st and st.towns[tsid]
  if not s then return nil end
  return { making = s.ws or "idle", rate = s.ws_rate or 0 }
end)
-- one real item of a category into an inventory (a workshop crate, a shop, a porter's load) with a write-off from the store;
-- true on success; false if there is no room/stock. Weapons - no.
KMM_Stock.put_item = safe("put_item", function(inv, tsid, cat)
  local st, S = stock_ready(); local s = st and st.towns[tsid]
  if not (s and ITEMS and inv) or cat == "weapons" then return false end
  local units = cfg.units_per_item[cat] or 1
  if (s.q[cat] or 0) < units then return false end
  local sid, ty = pick_sid(S, s.owner, cat)
  if not sid or not create_into(inv, sid, ty) then return false end
  M.take(st, tsid, cat, units); RT.stats.added = RT.stats.added + 1
  RT.rebase_town[tsid] = true   -- our item in a town shop: the next sales snapshot is taken anew
  return true
end)
-- ROBBERY: the category of an item by its sid (the kmm_stock_items lists) or by itemType (2 weapon, 3 armour); nil - unknown (the runtime decides: scrap/lux by price)
KMM_Stock.item_cat = safe("item_cat", function(sid, ty)
  if not ITEMS then local okI, data = pcall(require, "kmm_stock_items"); if okI and type(data) == "table" then ITEMS = data end end
  local c = ITEMS and sid and reverse()[sid]
  if c then return c end
  if ty == 2 then return "weapons" elseif ty == 3 then return "armor" end
  return nil
end)
-- the one law (model): share 0..1 of a category's goods (or 0/1 for an item sid) banned for the faction; fid nil: banned by anyone
KMM_Stock.banned_share = safe("banned_share", function(fid, x) return M and M.banned_share(fid, x) or 0 end)
KMM_Stock.town_of = safe("town_of", function(obj) return obj and town_sid(obj) end)
-- R1 (native town prices, KMM_Traces): category prices by the store and items of a category for Town.tradeGoodsMults
KMM_Stock.price_x = safe("price_x", function(tsid) local st = stock_ready(); return st and price_x(st, tsid) end)
KMM_Stock.cat_items = safe("cat_items", function(tsid, cat)
  local st = stock_ready(); local s = st and st.towns[tsid]
  if not (s and ITEMS) then return nil end
  return cat_items(s.owner, cat)
end)
KMM_Stock.ready = function() return RT.ready and stock_ready() ~= nil end
KMM_Stock.disabled = function() return DISABLED end
KMM_Stock.stats = function()   -- KMM_Gov reads this: wary = towns made wary by a theft (model metric, lives in the save)
  local ok, st = pcall(stock_ready)
  if ok and st and type(st.metrics) == "table" then RT.stats.wary = st.metrics.theft_wary or 0 end
  return RT.stats
end
KMM_Stock.status = function()
  local t = {}; for k in pairs(DISABLED) do t[#t + 1] = k end
  local s = RT.stats
  return string.format("%s ready=%s days=%d added=%d removed=%d buildings=%d traders=%d events=%d disabled=%s", VERSION,
    tostring(RT.ready), s.days, s.added, s.removed, s.buildings, s.traders, s.events, table.concat(t, ","))
end
KMM_Stock._rt = RT

if KMM_Stock._handler and Events and Events.off then pcall(Events.off, KMM_Stock._handler) end   -- a reload does not duplicate
if Events and Events.on then KMM_Stock._handler = Events.on("GameWorld::charsUpdate", guarded("handler", function(...) if _G.KMM_Gov then return KMM_Gov.run("stock", g_tick, ...) else return g_tick(...) end end)) end
_G.KMM_Stock = KMM_Stock
