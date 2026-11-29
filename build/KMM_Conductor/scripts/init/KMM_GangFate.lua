-- KMM_GangFate (docs/decisions/0014): the one owner of what a bandit gang becomes after its chief.
-- The engine tells: the data states "chief is down" and "chief is free" run scripts/worldstate/kmm_gang_*.lua (KenshiLua
-- world state bridge: on every change, and after every load for states already true), which call on_ws here.
-- This module only rolls the fate over game days, keeps it in the conductor's save slot S.ext.gangfate and opens the gang's
-- reserved world states through KMM_Native.ws_set. Everything the player meets is data (tools/streams/gang_fates.py):
-- squads, successors, raids. No spawn, no order, no new engine write.
--   fates: headless -> starving / splinter / revived / joined / extinct / slaughtered; no record = ruled (vanilla).
--   others ask: quiet(fid) = no chief (no organised raid), gone(fid) = the gang is no more, refuses(fid, hostile).
-- Silent engine or no plugin: every reserved state stays false and a leaderless gang just stays headless (data only).
-- Native overrides are not saved: they are set again from the records after every load.
-- Switch: rules/features.json runtime_off "gangfate" (KMM_Gov). Log: logs/debug.log. Lua 5.1, everything under pcall.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local M = rawget(_G, "KMM_GangFate") or {}
rawset(_G, "KMM_GangFate", M)
M.cfg = M.cfg or { enabled = true, tick_gap = 5, sync_gap = 30, silent_after = 120, log = KMM_ROOT("C:/KenshiModMap/logs/debug.log") }
local CF = M.cfg
M.stats = M.stats or { fell = 0, rolls = 0, restored = 0, set = 0, refused = 0, heard = 0 }
-- what the engine said in this world (cleared by a load): chief[fid] = "down" | "free", heir[sid] = true
local ST = { off = false, data = nil, by_ws = nil, chief = {}, heir = {}, last = -1e9, sync = -1e9, said = {}, t0 = nil, heard = false }

local VANISHED = { joined = true, extinct = true, slaughtered = true }
local FLAGS = { headless = {}, starving = { starving = true }, splinter = { splinter = true }, revived = { led = true },
                joined = { gone = true, joined = true }, extinct = { gone = true }, slaughtered = { gone = true, slaughtered = true } }
local RESERVED = { "led", "gone", "starving", "slaughtered", "splinter", "joined", "second" }
local ORDER = { "stay", "headless", "revived", "starving", "splinter", "joined", "extinct", "slaughtered" }
local TEXT = {
  fallen = "%s have no chief now. Nobody gives the orders.",
  headless = "%s found something to eat, but still no chief.",
  heir_fell = "The new chief of %s is gone too.",
  starving = "%s are starving. Their men trade gear for food.",
  splinter = "%s have split into small bands.",
  revived = "%s have a new chief: %s.",
  joined = "What is left of %s now follows %s.",
  extinct = "%s are no more. The last of them drifted away.",
  slaughtered = "%s were cut down by their enemies. None are left.",
  restored = "The old chief of %s walks free and holds them again.",
}

local function log(msg)
  msg = "[KMM_GangFate] " .. tostring(msg)
  if KenshiLua then pcall(function() KenshiLua.log(msg) end) end
  pcall(function()
    local f = io.open(CF.log, "a")
    if f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " ", msg, "\n"); f:close() end
  end)
end
local function gov(fn, ...) local g = rawget(_G, "KMM_Gov"); if g and g[fn] then g[fn]("gangfate", ...) end end
local function C() return rawget(_G, "KMM_Conductor") end
local function N() local n = rawget(_G, "KMM_Native"); if type(n) == "table" and type(n.ws_set) == "function" then return n end end
local function once(key, msg) if not ST.said[key] then ST.said[key] = true; log(msg) end end

function M.data()
  if ST.data == nil then
    local c = C()
    if not (c and c.read_json) then return nil end
    local d = c.read_json("gang_fates.json", KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/gang_fates.json"))
    if type(d) == "table" and d.enabled and type(d.gangs) == "table" and type(d.params) == "table" then
      M._set_data(d)
    else
      ST.data = false
      log("no gang_fates.json: gang fates off")
    end
  end
  return ST.data or nil
end

function M._set_data(d)
  ST.data, ST.by_ws = d, {}
  local n = 0
  for fid, g in pairs(d.gangs) do
    n = n + 1
    if g.down then ST.by_ws[g.down] = { fid = fid, what = "down" } end
    if g.free then ST.by_ws[g.free] = { fid = fid, what = "free" } end
    for k, h in ipairs(g.heirs or {}) do ST.by_ws[h.down] = { fid = fid, what = "heir", k = k } end
  end
  log(string.format("data: %d gangs", n))
end

-- from the world state scripts: only remembers; the tick decides (a script may run before the conductor has its state)
function M.on_ws(sid, value)
  if type(sid) ~= "string" then return false end
  M.data()
  local w = ST.by_ws and ST.by_ws[sid]
  if not w then return false end
  M.stats.heard = M.stats.heard + 1
  if not ST.heard then ST.heard = true; log("world state scripts heard (first: " .. sid .. " = " .. tostring(value) .. ")") end
  if w.what == "heir" then
    ST.heir[sid] = value and true or nil
  elseif w.what == "down" then
    ST.chief[w.fid] = value and "down" or "free"
  elseif value then
    ST.chief[w.fid] = "free"
  end
  ST.last = -1e9
  return true
end

function M.slot()
  local c = C(); local S = c and c.state and c.state()
  if not S then return nil end
  S.ext = S.ext or {}
  local x = S.ext.gangfate
  if type(x) ~= "table" then x = { v = 1, g = {}, used = {} }; S.ext.gangfate = x end
  x.g = x.g or {}; x.used = x.used or {}
  return x, S
end

local function rec(fid)
  local ok, r = pcall(function() local x = M.slot(); return x and x.g[fid] end)
  return ok and r or nil
end
function M.fate(fid) local r = rec(fid); return r and r.st or "ruled" end
function M.quiet(fid) local r = rec(fid); return r ~= nil and r.st ~= "revived" end
function M.gone(fid) local r = rec(fid); return r ~= nil and VANISHED[r.st] == true end
-- may this faction send this squad? a vanished gang sends nothing, a leaderless one nothing hostile
function M.refuses(fid, hostile)
  if M.gone(fid) then return true end
  return hostile == true and M.quiet(fid)
end

local function clamp(v, lo, hi) if v < lo then return lo elseif v > hi then return hi end return v end
local function between(r) local lo, hi = r[1], r[2]; return lo + math.random() * (hi - lo) end

-- strength, food, money, enemies of a gang, each 0..1 (0.5 when nothing can be read)
function M.factors(fid)
  local c = C(); local x, S = M.slot()
  local f = S and S.F and S.F[fid]
  local s, food, money, foes = nil, 0.5, 0.5, 0
  local parts = {}
  if f then parts[#parts + 1] = clamp((f.strength or 0) / ((f.strength or 0) + 70), 0, 1) end
  local n = rawget(_G, "KMM_Native")
  if type(n) == "table" and n.getFactionForce then
    local ok, ff = pcall(n.getFactionForce, fid)
    if ok and type(ff) == "table" then
      local alive, dead = tonumber(ff.squads) or 0, tonumber(ff.dead_squads) or 0
      if alive + dead > 0 then parts[#parts + 1] = alive / (alive + dead) end
    end
  end
  if #parts > 0 then s = 0; for _, v in ipairs(parts) do s = s + v end; s = s / #parts end
  if f then
    local towns = 0
    for _ in pairs(f.towns or {}) do towns = towns + 1 end
    food = (towns == 0) and 0.3 or clamp(1 - (f.hunger or 0), 0, 1)
    money = clamp((f.wealth or 0) / ((f.wealth or 0) + 400), 0, 1)
  end
  pcall(function()
    local P = ST.data.params
    local cfg = c.cfg()
    local near = cfg.factions[fid] and cfg.factions[fid].near
    local mine = c.power(fid)
    for _, e in ipairs(near or {}) do
      local o = e[1]
      local F = S.F[o]
      if F and F.alive and not F.player and (e[2] or 0) <= (P.enemy_radius or 60000) and c.rel(fid, o) <= -30 and c.power(o) > mine then foes = foes + 1 end
    end
    foes = foes / (P.enemy_full or 6)
  end)
  return { s = s or 0.5, f = food, m = money, e = clamp(foes, 0, 1) }
end

-- the weighted choices of a leaderless gang: -> { {name, weight}, ... } in a fixed order
function M.weights(fid, r, k)
  local d, x = ST.data, M.slot()
  local g = d.gangs[fid]
  local base = d.params.base[r.st] or {}
  local mult = {
    stay = 1, headless = 0.5 + k.f,
    revived = (0.3 + k.s) * (0.3 + k.m),
    starving = (1.2 - k.f) * (1.2 - k.m),
    splinter = 0.3 + k.s,
    joined = 1.2 - k.s,
    extinct = (1.5 - k.s) * (1.5 - k.f),
    slaughtered = (0.2 + 1.6 * k.e) * (1.2 - k.s),
  }
  local host = g.host and g.host ~= "" and d.gangs[g.host] and x.g[g.host]
  local can = {
    stay = true, headless = true,
    revived = (x.used[fid] or 0) < #(g.heirs or {}),
    starving = g.starving_ok == true,
    splinter = g.splinter_ok == true,
    joined = (g.host or "") ~= "" and d.gangs[g.host] ~= nil and (not host or host.st == "revived"),
    extinct = true,
    slaughtered = g.slaughter_ok == true,
  }
  local out = {}
  for _, name in ipairs(ORDER) do
    local w = (base[name] or 0) * (can[name] and mult[name] or 0)
    if w > 0 then out[#out + 1] = { name, w } end
  end
  return out
end

local function say(fid, kind, key, extra)
  local d, c = ST.data, C()
  local name = d.gangs[fid].name
  pcall(function()
    c.emit({ type = "gang_" .. kind, a = fid, text = string.format(TEXT[key or kind], name, extra) })
  end)
end

local function enter(fid, r, st, day)
  local x, S = M.slot()
  local P = ST.data.params
  local f = S and S.F and S.F[fid]
  local old = r.st
  r.st, r.since = st, day
  r.next = day + between(st == "headless" and old == "revived" and P.first_days or P.roll_days)
  if f then
    if P.strength_mult[st] then f.strength = (f.strength or 0) * P.strength_mult[st] end
    if P.wealth_mult[st] then f.wealth = (f.wealth or 0) * P.wealth_mult[st] end
    if VANISHED[st] then f.alive = false; f.fate_gone = true end
    if st == "revived" then f.alive = true; f.strength = math.max(f.strength or 0, (P.revived_floor or 0.6) * (f.strength0 or 0)) end
  end
  ST.sync = -1e9
end

function M.roll(fid, r, day)
  local k = M.factors(fid)
  local list = M.weights(fid, r, k)
  local total = 0
  for _, e in ipairs(list) do total = total + e[2] end
  local pick = "stay"
  if total > 0 then
    local at = math.random() * total
    for _, e in ipairs(list) do
      pick = e[1]
      at = at - e[2]
      if at <= 0 then break end
    end
  end
  M.stats.rolls = M.stats.rolls + 1
  local g = ST.data.gangs[fid]
  log(string.format("fate %s: %s -> %s (strength %.2f, food %.2f, money %.2f, enemies %.2f, day %d)", g.name, r.st,
      pick == "stay" and r.st or pick, k.s, k.f, k.m, k.e, math.floor(day)))
  if pick == "stay" or pick == r.st then r.next = day + between(ST.data.params.roll_days); return r.st end
  local x = M.slot()
  if pick == "revived" then
    x.used[fid] = (x.used[fid] or 0) + 1
    r.heir = x.used[fid]
    enter(fid, r, pick, day)
    say(fid, pick, nil, g.heirs[r.heir].name)
  elseif pick == "joined" then
    enter(fid, r, pick, day)
    say(fid, pick, nil, ST.data.gangs[g.host].name)
  else
    enter(fid, r, pick, day)
    say(fid, pick)
  end
  return r.st
end

-- records follow what the engine said, then time: a pure function of (records, engine truth, day), safe to run again
function M.step(day)
  local d, x = M.data(), M.slot()
  if not (d and x) then return end
  local keys = {}
  for fid in pairs(d.gangs) do keys[#keys + 1] = fid end
  table.sort(keys)
  for _, fid in ipairs(keys) do
    local g, r, chief = d.gangs[fid], x.g[fid], ST.chief[fid]
    if not r then
      if chief == "down" then
        r = { st = "headless", since = day, next = day + between(d.params.first_days) }
        x.g[fid] = r
        M.stats.fell = M.stats.fell + 1; ST.sync = -1e9
        log(string.format("chief down: %s, headless since day %d", g.name, math.floor(day)))
        say(fid, "headless", "fallen")
        gov("did")
      end
    elseif chief == "free" and not VANISHED[r.st] then
      x.g[fid] = nil
      M.stats.restored = M.stats.restored + 1; ST.sync = -1e9
      log("chief free again: " .. g.name .. " is ruled as before")
      say(fid, "restored")
      M.clear(fid)
    elseif r.st == "revived" and r.heir and g.heirs[r.heir] and ST.heir[g.heirs[r.heir].down] then
      log("successor down: " .. g.name .. " (" .. tostring(g.heirs[r.heir].name) .. ")")
      enter(fid, r, "headless", day)
      say(fid, "headless", "heir_fell")
    elseif r.st == "joined" then
      local h = x.g[g.host]
      if h and VANISHED[h.st] then r.st = "extinct"; ST.sync = -1e9; log(g.name .. " went down with their hosts"); say(fid, "extinct") end
    elseif not VANISHED[r.st] and r.st ~= "revived" and day >= (r.next or day) then
      gov("tried")
      M.roll(fid, r, day)
    end
  end
end

-- reserved states of one gang -> what its record asks for; only own sids, only on change
local function apply(n, fid, g, r)
  local want = r and FLAGS[r.st] or {}
  local changed = 0
  for _, key in ipairs(RESERVED) do
    local sid = g[key]
    if sid then
      local v = want[key] == true
      if key == "second" then v = r ~= nil and r.st == "revived" and r.heir == 2 end
      local okg, cur = pcall(n.ws_get, sid)
      if not okg then cur = nil end
      if (cur == true) ~= v then
        local oks, set = pcall(n.ws_set, sid, v)
        if oks and set then
          changed = changed + 1; M.stats.set = M.stats.set + 1
        else
          M.stats.refused = M.stats.refused + 1
          once(sid, "ws_set refused for " .. sid .. " (" .. g.name .. " " .. key .. "): no plugin or no hook")
        end
      end
    end
  end
  return changed
end

function M.sync()
  local n, d, x = N(), M.data(), M.slot()
  if not (n and d and x) then return 0 end
  local changed = 0
  for fid, g in pairs(d.gangs) do changed = changed + apply(n, fid, g, x.g[fid]) end
  return changed
end
function M.clear(fid)
  local n, d = N(), M.data()
  if n and d and d.gangs[fid] then apply(n, fid, d.gangs[fid], nil) end
end

function M.reset_world()   -- a loaded save: what the engine said belongs to the old world
  ST.chief, ST.heir, ST.heard, ST.t0, ST.sync, ST.last = {}, {}, false, nil, -1e9, -1e9
  ST.said.silent = nil
end

local function tick()
  if ST.off or not CF.enabled then return end
  local c = C()
  if not (c and c.state and c.state() and M.data()) then return end
  local now = os.time()
  if not ST.t0 then ST.t0 = now end
  -- every living chief makes his "free" state true after a load: total silence means the engine bridge does not run
  if not ST.heard and now - ST.t0 >= CF.silent_after then
    once("silent", "world state scripts silent: no chief state heard; a leaderless gang stays headless (data only)")
    gov("why", "no chief state heard from the engine")
  end
  M.step(c.day() or 0)
  -- a load clears every plugin override (conductor ws sync): set again at once and once more on the next tick
  local ep = 0
  pcall(function() ep = rawget(_G, "KMM_Gov").epoch() end)
  if ST.S ~= c.state() or ST.E ~= ep then ST.S, ST.E = c.state(), ep; ST.again = 2 end
  if (ST.again or 0) > 0 then ST.again = ST.again - 1; ST.sync = -1e9 end
  if now - ST.sync >= CF.sync_gap then ST.sync = now; M.sync() end
end

local function guard(fn, ...)
  local ok, e = pcall(fn, ...)
  if not ok then ST.off = true; log("disabled until restart: " .. tostring(e)) end
  return ok
end
M._tick = function() return guard(tick) end
function M.disabled() return ST.off end

function M.guarded()
  local now = os.time()
  if now - ST.last < CF.tick_gap then return end
  ST.last = now
  local ok, e = pcall(function()
    local G = rawget(_G, "KMM_Gov")
    if G and G.busy and G.busy() then ST.last = -1e9; return end
    if G and G.run then return G.run("gangfate", M._tick) end
    return M._tick()
  end)
  if not ok then ST.off = true; log("handler failed, disabled until restart: " .. tostring(e)) end
end

if rawget(_G, "Events") and Events.on and not M._hooked then
  M._hooked = true
  pcall(Events.on, "GameWorld::charsUpdate", M.guarded)
  pcall(Events.on, "PlayerInterface::loadFromSerialise", function() pcall(M.reset_world) end)
end
