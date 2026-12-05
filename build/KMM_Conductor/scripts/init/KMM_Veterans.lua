-- KMM_Veterans: veterans of real battles sit in the town's bar (pillar P3: the world remembers what happened in it).
-- Returned in T-003 (deleted in a4f55e1): one owner. The module decides WHO enters: survivors of the conductor's battles
-- (raid, attack_repelled, town_captured, siege_lifted, siege_progress) settle in the town's pool S.ext.veterans (at most
-- pool_max per town, they age out after max_age days or leave by chance). The data EXECUTES: per bar town the traces
-- stream made an own world state "KMM veterans in <town>" (false by its data) and a copy of the faction's veteran squad
-- (one-armed / cripple templates) gated by it in the town's "bar squads". While the pool of a town is not empty the
-- module opens that state through KMM_Native.ws_set; the engine spawns the bar squad itself (no Lua spawn, no second
-- spawn path). The map town -> state comes from traces.json "veteran_ws".
-- Native overrides are not saved: the gates are re-synced from the pool after every load (ws_get differs -> ws_set).
-- Switch: rules/features.json runtime_off "veterans" (KMM_Gov). Log: logs/veterans.log. Lua 5.1, everything under pcall.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local M = rawget(_G, "KMM_Veterans") or {}
rawset(_G, "KMM_Veterans", M)
M.cfg = M.cfg or {
  enabled = true, pool_max = 6, max_age = 45, leave_chance = 0.04,   -- leave chance per record per day
  tick_gap = 5, sync_gap = 30, emit_gap = 8, max_emits_day = 2,
  chance = { raid = 0.5, attack_repelled = 0.6, town_captured = 0.8, siege_lifted = 0.6, siege_progress = 0.15 },
  log = KMM_ROOT("C:/KenshiModMap/logs/veterans.log"),
}
local CF = M.cfg
M.stats = M.stats or { added = 0, aged = 0, open = 0, closed = 0, gates = 0, no_gate = 0, refused = 0 }
local ST = { off = false, sub = nil, last = 0, sync = -1e9, gates = nil, said = {} }

local function log(msg)
  pcall(function()
    local f = io.open(CF.log, "a")
    if f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Veterans] ", tostring(msg), "\n"); f:close() end
  end)
end
M.log = log
-- R1: attempts and rejections go to the KMM_Gov module summary; `who` (the battle) writes one line per battle and cause
local function gov(fn, ...) local g = rawget(_G, "KMM_Gov"); if g and g[fn] then g[fn]("veterans", ...) end end
local function C() return rawget(_G, "KMM_Conductor") end
local function N() local n = rawget(_G, "KMM_Native"); if type(n) == "table" and type(n.ws_set) == "function" then return n end end
-- HEALTH: failures go to the KMM_Gov registry (pause and retry); without Gov the module stays off until restart.
local function HG() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
local function fail(nm, e)
  local g, p = HG(), nil
  if g then local ok, r = pcall(g.h_fail, "KMM_Veterans.module", e); if ok then p = r end end
  ST.off = true; ST.retry = type(p) == "number" and p or nil
  log(nm .. (ST.retry and (" failed, retry in " .. ST.retry .. " s: ") or " disabled until restart: ") .. tostring(e))
end
local function is_off()
  if not ST.off then return false end
  local g = HG()
  if ST.retry and g then
    local ok, up = pcall(g.h_up, "KMM_Veterans.module")
    if ok and up ~= false then ST.off, ST.retry = false, nil; return false end
  end
  return true
end
local function guard(nm, fn, ...)
  if is_off() then return nil end
  local ok, a = pcall(fn, ...)
  if not ok then fail(nm, a); return nil end
  local g = HG(); if g then pcall(g.h_ok, "KMM_Veterans.module") end
  return a
end

function M.slot()
  local c = C(); local S = c and c.state and c.state()
  if not S then return nil end
  S.ext = S.ext or {}
  local x = S.ext.veterans
  if type(x) ~= "table" then x = { v = 1, towns = {}, em = {}, emd = { -1, 0 }, last = -1, n = 0 }; S.ext.veterans = x end
  x.towns = x.towns or {}; x.em = x.em or {}; x.emd = x.emd or { -1, 0 }; x.last = x.last or -1
  return x
end
function M.state() return M.slot() end
function M.disabled() return is_off() end

-- town sid -> own state sid (traces.json "veteran_ws", written by the traces stream)
function M.gates()
  if ST.gates == nil then
    local c = C()
    local d = c and c.read_json and c.read_json("traces.json", KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/traces.json"))
    ST.gates = (type(d) == "table" and type(d.veteran_ws) == "table") and d.veteran_ws or false
    local n = 0
    if ST.gates then for _ in pairs(ST.gates) do n = n + 1 end end
    M.stats.gates = n
    log("gates: " .. n .. " bar towns with an own veterans state" .. (ST.gates and "" or " (traces.json has no veteran_ws)"))
  end
  return ST.gates or nil
end

function M._set_gates(g) ST.gates = g end   -- offline tests only

local function tinfo(sid)
  for _, t in ipairs(C().towns()) do if t.sid == sid then return t end end
end
local KIND = { raid = "a raid", attack_repelled = "a repelled attack", town_captured = "the fall of the town",
               siege_lifted = "the siege", siege_progress = "the siege" }

-- a veteran settles in the town's pool (far world record; the bar squad comes from the data once the gate opens)
function M.add(sid, kind, day)
  local c, x = C(), M.slot()
  local battle = tostring(kind) .. " at " .. tostring(sid) .. " day " .. tostring(day)
  if not (x and sid and c) then gov("why", "no conductor state or town", battle); return false end
  local t = tinfo(sid)
  if not (t and t.owner and t.owner ~= c.cfg().player_faction) then
    gov("why", (not t and "town unknown") or (not t.owner and "town without owner") or "player town", battle)
    return false
  end
  local g = M.gates()
  if not (g and g[sid]) then M.stats.no_gate = M.stats.no_gate + 1; gov("why", "no bar state in this town", battle); return false end   -- no bar in this town: nobody settles
  local p = x.towns[sid]
  if not p then p = {}; x.towns[sid] = p end
  if #p >= CF.pool_max then table.remove(p, 1) end
  p[#p + 1] = { d = day, k = kind }
  x.n = (x.n or 0) + 1; M.stats.added = M.stats.added + 1
  gov("did")
  log(string.format("settled %s (%s) after %s, pool %d", tostring(t.name), sid, kind, #p))
  if x.emd[1] ~= day then x.emd = { day, 0 } end
  if (x.em[sid] or -99) + CF.emit_gap <= day and x.emd[2] < CF.max_emits_day then
    x.em[sid] = day; x.emd[2] = x.emd[2] + 1
    c.emit({ type = "veteran_settled", fid = t.owner, town_sid = sid, town_name = t.name,
             text = string.format("In the bar of %s sit veterans of %s. Some of them will not fight again.", t.name, KIND[kind] or "old battles") })
  end
  ST.sync = -1e9   -- open the gate on the next tick
  return true
end

-- R7: the model's field battles (every "raid", most "attack_repelled") name two factions and no town: their survivors go
-- home, to a bar town held by the other side of the fight (b), else by a. nil = neither holds a town with a bar state.
function M.home_town(ev)
  local c, g = C(), M.gates()
  if not (c and g) then return nil end
  local pf = c.cfg().player_faction
  local towns = c.towns()
  for _, side in ipairs({ "b", "a" }) do
    local fid = ev[side]
    if fid and fid ~= pf then
      local L = {}
      for _, t in ipairs(towns) do if t.owner == fid and g[t.sid] then L[#L + 1] = t.sid end end
      table.sort(L)
      if #L > 0 then return L[math.random(1, #L)] end
    end
  end
  return nil
end

local function on_event(ev)
  if is_off() or not CF.enabled or not (ev and ev.type) then return end
  local c = C(); if not c then return end
  local p = CF.chance[ev.type]
  if not p then return end
  gov("tried")
  if math.random() > p then gov("why", "chance roll", ev.type .. " at " .. tostring(ev.town_sid) .. " event " .. tostring(ev.id)); return end
  local sid = ev.town_sid
  if not sid then sid = guard("home", M.home_town, ev) end
  if not sid then gov("why", "field battle, no bar town of either side", ev.type .. " event " .. tostring(ev.id)); return end
  guard("add", M.add, sid, ev.type, math.floor(c.day() or 0))
end

-- aging: records leave the pool
function M.daily(day)
  local x = M.slot()
  if not x then return end
  local keys = {}
  for k in pairs(x.towns) do keys[#keys + 1] = k end
  table.sort(keys)
  for _, sid in ipairs(keys) do
    local p = x.towns[sid]
    for i = #p, 1, -1 do
      if day - (p[i].d or day) > CF.max_age or math.random() < CF.leave_chance then table.remove(p, i); M.stats.aged = M.stats.aged + 1 end
    end
    if #p == 0 then x.towns[sid] = nil; log("pool empty: " .. sid) end
  end
  x.last = day
end

-- gates follow the pools: open while a town keeps veterans, closed otherwise (only own states, only on change)
function M.sync()
  local n, g, x = N(), M.gates(), M.slot()
  if not (n and g and x) then return 0 end
  local keys = {}
  for sid in pairs(g) do keys[#keys + 1] = sid end
  table.sort(keys)
  local changed = 0
  for _, sid in ipairs(keys) do
    local ws = g[sid]
    local want = x.towns[sid] ~= nil and #x.towns[sid] > 0
    local okg, cur = pcall(n.ws_get, ws)
    if not okg then cur = nil end
    if (cur == true) ~= want then   -- no override = the data default (closed)
      local oks, set = pcall(n.ws_set, ws, want)
      if oks and set then
        changed = changed + 1
        if want then M.stats.open = M.stats.open + 1 else M.stats.closed = M.stats.closed + 1 end
        if want or cur == true then log(string.format("gate %s %s (%s)", want and "open" or "closed", sid, ws)) end
      elseif not ST.said[ws] then
        ST.said[ws] = true; M.stats.refused = M.stats.refused + 1
        log("ws_set refused for " .. tostring(ws) .. " (" .. sid .. "): not an own state or no plugin")
      end
    end
  end
  return changed
end

local function tick()
  if is_off() or not CF.enabled then return end
  local c = C()
  if not (c and c.state and c.state() and c.subscribe) then return end
  if not ST.sub then
    ST.sub = {}
    local keys = {}
    for ty in pairs(CF.chance) do keys[#keys + 1] = ty end
    table.sort(keys)
    for _, ty in ipairs(keys) do ST.sub[#ST.sub + 1] = c.subscribe(ty, on_event) end
    log("on: subscribed to " .. table.concat(keys, ","))
  end
  local day = math.floor(c.day() or 0)
  local x = M.slot()
  if x and day > x.last then M.daily(day); ST.sync = -1e9 end
  local now = os.clock()
  -- review N2: a load clears every plugin override (KMM_Conductor_World ws sync: ws_clear_all): the gates are set again at once and
  -- once more on the next tick, whichever of the two modules runs first in that frame
  local ep = 0   -- T-017: the world epoch of the load gate
  pcall(function() ep = rawget(_G, "KMM_Gov").epoch() end)
  if ST.S ~= c.state() or ST.E ~= ep then ST.S, ST.E = c.state(), ep; ST.again = 2 end
  if (ST.again or 0) > 0 then ST.again = ST.again - 1; ST.sync = -1e9 end
  if now - ST.sync >= CF.sync_gap then ST.sync = now; M.sync() end
end

M._tick = function() return guard("tick", tick) end

function M.guarded()
  local now = os.clock()
  if now - ST.last < CF.tick_gap then return end
  ST.last = now
  local ok, e = pcall(function()
    local G = rawget(_G, "KMM_Gov")
    if G and G.run then return G.run("veterans", M._tick) end
    return M._tick()
  end)
  if not ok then fail("handler", e) end
end

if rawget(_G, "Events") and Events.on and not M._hooked then
  M._hooked = true
  pcall(Events.on, "GameWorld::charsUpdate", M.guarded)
end
