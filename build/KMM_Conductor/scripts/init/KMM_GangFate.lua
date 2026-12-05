-- KMM_GangFate (docs/decisions/0015, gang profile 0014): the one owner of what an organised faction becomes after a blow.
-- Levels (data "level"): gang and order (one chief: the 0014 machine; an order weighs outcomes by its kind), state (a chain
-- of named leaders: succession, regency, decline, fracture, broken; never vanishes), hive (a queen: captive or dead),
-- horde (no head: thinned or swelling by strength and food). States drive the conductor through its own functions.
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
local ST = { off = false, data = nil, by_ws = nil, chief = {}, heir = {}, lead = {}, dead = {}, last = -1e9, sync = -1e9, said = {}, t0 = nil, heard = false }

local VANISHED = { joined = true, extinct = true, slaughtered = true }
local SORDER = { "stay", "regency", "decline", "fracture", "broken" }
local HORDER = { "stay", "normal", "thinned", "swelling" }
local KIND_TEXT = {
  cult = { splinter = "%s have split into rival sects.", revived = "%s follow a new prophet: %s.", fallen = "%s have lost their prophet. The faithful wait for a sign." },
  guild = { starving = "%s are bankrupt. Their men sell their gear for food.", joined = "%s were taken over by %s." },
  movement = { slaughtered = "%s were crushed by their enemies. None are left.", revived = "%s rally behind a new leader: %s." },
}
local STEXT = {
  succession = "The head of %s has fallen. The lords fight over the succession.",
  regency = "%s: %s holds the chain of command now.",
  decline = "The garrisons of %s go hungry; their stores run low.",
  fracture = "%s lose provinces: a faction broke away.",
  broken = "%s have no chain of command left. Their armies only hold what they stand on.",
  restored = "The head of %s is free again and holds the realm.",
  regent_fell = "The regent of %s is gone too. The succession is open again.",
  captive = "The queen of the %s is held captive. The hive waits.",
  dead = "The queen of the %s is dead. The hive dies with her.",
  freed = "The queen of the %s is free again.",
  thinned = "%s grow fewer: hunger and losses thin their bands.",
  swelling = "%s swarm: fed and strong, their bands grow.",
  normal = "%s are back to their old numbers.",
}
local function level(g) return (g and g.level) or "gang" end
local function onechief(g) local l = level(g); return l == "gang" or l == "order" end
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
  local per = {}
  for fid, g in pairs(d.gangs) do
    n = n + 1
    per[level(g)] = (per[level(g)] or 0) + 1
    if g.down then ST.by_ws[g.down] = { fid = fid, what = "down" } end
    if g.free then ST.by_ws[g.free] = { fid = fid, what = "free" } end
    if g.dead then ST.by_ws[g.dead] = { fid = fid, what = "dead" } end
    for k, h in ipairs(g.heirs or {}) do ST.by_ws[h.down] = { fid = fid, what = "heir", k = k } end
    for k, l in ipairs(g.leaders or {}) do
      ST.by_ws[l.down] = { fid = fid, what = "ldown", k = k }
      ST.by_ws[l.free] = { fid = fid, what = "lfree", k = k }
    end
  end
  log(string.format("data: %d gangs (%d factions: gang %d, order %d, state %d, hive %d, horde %d)", per.gang or 0, n, per.gang or 0,
      per.order or 0, per.state or 0, per.hive or 0, per.horde or 0))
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
  elseif w.what == "ldown" or w.what == "lfree" then
    ST.lead[w.fid] = ST.lead[w.fid] or {}
    if w.what == "ldown" then ST.lead[w.fid][w.k] = value and "down" or "free" elseif value then ST.lead[w.fid][w.k] = "free" end
  elseif w.what == "dead" then
    ST.dead[w.fid] = value and true or nil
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
local function gdata(fid) local d = ST.data; return d and d.gangs and d.gangs[fid] end
function M.level(fid) local g = gdata(fid); return g and level(g) or nil end
function M.fate(fid) local r = rec(fid); return r and r.st or "ruled" end
-- no organised raid: a gang or order without a chief, a broken state, a hive without its queen; a horde has no chain to lose
function M.quiet(fid)
  local r = rec(fid)
  if r == nil then return false end
  local l = level(gdata(fid))
  if l == "state" then return r.st == "broken" elseif l == "hive" then return true elseif l == "horde" then return false end
  return r.st ~= "revived"
end
function M.gone(fid)
  local r = rec(fid)
  if r == nil then return false end
  local l = level(gdata(fid))
  if l == "hive" then return r.st == "dead" elseif l == "state" or l == "horde" then return false end
  return VANISHED[r.st] == true
end
-- docs/decisions/0015: the states whose fracture wakes this faction as a splinter (data: splinter_of)
function M.splinter_of(fid) local g = gdata(fid); return g and type(g.splinter_of) == "table" and g.splinter_of or {} end
-- may the conductor wake it as a splinter? not with its own fate fallen (no chief) or vanished
function M.splinter_ok(fid)
  if rec(fid) == nil then return true end
  return not (M.gone(fid) or M.quiet(fid))
end
-- a woken splinter of a state whose fracture still holds: its own fate gives it no second chief meanwhile
function M.fracture_holds(fid)
  for _, p in ipairs(M.splinter_of(fid)) do
    local r = rec(p)
    if r and r.st == "fracture" and level(gdata(p)) == "state" then return true end
  end
  return false
end
-- the conductor leaves the crisis of a faction with a record to its fate (KC.fate_holds)
function M.holds(fid) return level(gdata(fid)) == "state" and rec(fid) ~= nil end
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
    revived = (x.used[fid] or 0) < #(g.heirs or {}) and not M.fracture_holds(fid) and M.holds_world(fid),
    starving = g.starving_ok == true,
    splinter = g.splinter_ok == true,
    joined = (g.host or "") ~= "" and d.gangs[g.host] ~= nil and (not host or host.st == "revived"),
    extinct = true,
    slaughtered = g.slaughter_ok == true,
  }
  local km = (d.params.kinds or {})[g.kind or ""] or {}
  local out = {}
  for _, name in ipairs(ORDER) do
    local w = (base[name] or 0) * (can[name] and mult[name] or 0) * (km[name] or 1)
    if w > 0 then out[#out + 1] = { name, w } end
  end
  return out
end

local function say(fid, kind, key, extra)
  local d, c = ST.data, C()
  local g = d.gangs[fid]
  local t = (KIND_TEXT[g.kind or ""] or {})[key or kind] or TEXT[key or kind]
  pcall(function()
    c.emit({ type = "gang_" .. kind, a = fid, text = string.format(t, g.name, extra) })
  end)
end
local function tell(fid, st, extra)
  local d, c = ST.data, C()
  pcall(function() c.emit({ type = "fate_" .. st, a = fid, text = string.format(STEXT[st], d.gangs[fid].name, extra) }) end)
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

local function pick(list)
  local total = 0
  for _, e in ipairs(list) do total = total + e[2] end
  local out = "stay"
  if total > 0 then
    local at = math.random() * total
    for _, e in ipairs(list) do out = e[1]; at = at - e[2]; if at <= 0 then break end end
  end
  return out
end
local function model(fid) local x, S = M.slot(); return S and S.F and S.F[fid] end
local function cut(f, sm, wm) if f then if sm then f.strength = (f.strength or 0) * sm end; if wm then f.wealth = (f.wealth or 0) * wm end end end

-- state: blows b (leaders down, towns lost, heavy losses) and free lieutenants l
function M.blows(fid)
  local g, c = gdata(fid), C()
  local P = ST.data.params.state or {}
  local lead, nd, nl = ST.lead[fid] or {}, 0, 0
  for k = 1, #(g.leaders or {}) do
    if lead[k] == "down" then nd = nd + 1 elseif k > 1 then nl = nl + 1 end
  end
  local f, lost = model(fid), 0
  pcall(function()
    local t0 = #((c.cfg().factions[fid] or {}).towns or {})
    local now = 0
    for _ in pairs(f.towns or {}) do now = now + 1 end
    if t0 > 0 then lost = clamp((t0 - now) / t0 / (P.towns_lost_full or 0.5), 0, 1) end
  end)
  local heavy = (f and (f.strength0 or 0) > 0 and (f.strength or 0) < 0.5 * f.strength0) and 1 or 0
  return clamp((nd + lost + heavy) / (P.blows_full or 4), 0, 1), nl, nd
end
function M.state_weights(fid, r, k)
  local g, P = gdata(fid), ST.data.params.state or {}
  local b, l = M.blows(fid)
  local base = (P.base or {})[r.st] or {}
  local shards = false
  pcall(function() local list = (C().cfg().shards or {})[fid]; shards = type(list) == "table" and #list > 0 end)
  local mult = { stay = 1, regency = (0.2 + math.min(1, l / 2)) * (0.3 + k.s), decline = (1.2 - k.f) * (0.6 + b),
                 fracture = (0.3 + b) * (1.2 - k.s), broken = (0.1 + b) * (1.3 - k.s) }
  local can = { stay = true, regency = l > 0, decline = true, fracture = shards, broken = l == 0 or b >= 0.75 }
  local out = {}
  for _, name in ipairs(SORDER) do
    local w = (base[name] or 0) * (can[name] and mult[name] or 0)
    if w > 0 then out[#out + 1] = { name, w } end
  end
  return out
end
local function drain(fid, st)
  local P, c, f = ST.data.params.state or {}, C(), model(fid)
  local plan = (P.stock_drain or {})[st]
  if not (plan and f and c.stock_spend) then return end
  for t in pairs(f.towns or {}) do for cat, share in pairs(plan) do pcall(c.stock_spend, t, cat, share) end end
end
-- C4: true only when this record starts the succession itself: a state-level faction whose chain leader (g.leaders) has this sid
function M.owns_leader(fid, sid)
  local g = gdata(fid)
  if not (g and level(g) == "state" and sid ~= nil) then return false end
  for _, l in ipairs(g.leaders or {}) do if l.sid == sid then return true end end
  return false
end
-- docs/decisions/0015: a fallen gang revives only while it still holds something in world state (a town, money or a living squad)
function M.holds_world(fid)
  local f = model(fid)
  if not f then return false end
  local P = (rawget(_G, "KMM_Conductor") or {}).P
  local cw = ((P and P.economy) or {}).collapse_wealth or 25   -- the same threshold as the conductor's own collapse test
  if (f.wealth or 0) >= cw then return true end
  local n = rawget(_G, "KMM_Native")
  if type(n) == "table" and n.getFactionForce then
    local ok, ff = pcall(n.getFactionForce, fid)
    if ok and type(ff) == "table" and (tonumber(ff.squads) or 0) > 0 then return true end
  end
  return false
end
local function state_enter(fid, r, st, day)
  local P, c, f, g = ST.data.params.state or {}, C(), model(fid), gdata(fid)
  r.st, r.since, r.next = st, day, day + between(P.roll_days or { 10, 30 })
  cut(f, (P.strength_mult or {})[st], (P.wealth_mult or {})[st])
  if st == "regency" then
    local lead = ST.lead[fid] or {}
    for k = 2, #(g.leaders or {}) do if lead[k] ~= "down" then r.regent = k; break end end
    local name = r.regent and g.leaders[r.regent].name or "a lieutenant"
    pcall(c.end_succession, fid, string.format(STEXT.regency, g.name, name))
    ST.sync = -1e9
    return
  elseif st == "fracture" then
    local okp, who = pcall(c.split, fid, P.split_share or 0.25, "as the realm frays")
    if not (okp and who) then r.st = "decline" end
  elseif st == "decline" or st == "broken" then
    drain(fid, st)
  end
  if r.st ~= "fracture" then tell(fid, r.st) end
  ST.sync = -1e9
end
local function state_step(fid, g, r, day, x)
  local lead = ST.lead[fid] or {}
  local P = ST.data.params.state or {}
  local c = C()
  if not r then
    if lead[1] == "down" then
      r = { st = "succession", since = day, next = day + between(P.first_days or { 3, 10 }) }
      x.g[fid] = r
      M.stats.fell = M.stats.fell + 1; ST.sync = -1e9
      log(string.format("leader down: %s (%s), succession since day %d", g.name, tostring(g.leaders[1].name), math.floor(day)))
      pcall(c.succession, fid, tostring(g.leaders[1].name) .. " fell", g.leaders[1].sid)
      tell(fid, "succession")
      gov("did")
    end
    return
  end
  for k = 2, #(g.leaders or {}) do   -- every fallen lieutenant is one more blow to the crisis
    if lead[k] == "down" then pcall(c.succession, fid, tostring(g.leaders[k].name) .. " fell", g.leaders[k].sid) end
  end
  if lead[1] == "free" then
    x.g[fid] = nil
    M.stats.restored = M.stats.restored + 1; ST.sync = -1e9
    log("head free again: " .. g.name .. " is ruled as before")
    pcall(c.end_succession, fid, string.format(STEXT.restored, g.name))
    local f = model(fid)
    if f and f.strength0 then f.strength = math.max(f.strength or 0, (P.restored_floor or 0.7) * f.strength0) end
    return
  end
  if r.st == "regency" and r.regent and lead[r.regent] == "down" then
    log("regent down: " .. g.name)
    r.regent = nil; r.st = "succession"; r.next = day + between(P.first_days or { 3, 10 })
    pcall(c.succession, fid, "the regent fell", "regent:" .. tostring(day))
    tell(fid, "regent_fell"); ST.sync = -1e9
    return
  end
  if day < (r.next or day) then return end
  gov("tried")
  local k = M.factors(fid)
  local to = pick(M.state_weights(fid, r, k))
  M.stats.rolls = M.stats.rolls + 1
  local b = M.blows(fid)
  log(string.format("fate %s: %s -> %s (strength %.2f, food %.2f, blows %.2f, day %d)", g.name, r.st, to == "stay" and r.st or to, k.s, k.f, b, math.floor(day)))
  if to == "stay" or to == r.st then r.next = day + between(P.roll_days or { 10, 30 }); return end
  state_enter(fid, r, to, day)
end
local function hive_step(fid, g, r, day, x)
  local chief, dead = ST.chief[fid], ST.dead[fid]
  local f = model(fid)
  if dead and (not r or r.st ~= "dead") then
    x.g[fid] = { st = "dead", since = day }
    if f then f.strength = (f.strength or 0) * 0.1; f.alive = false; f.fate_gone = true end
    log("queen dead: " .. g.name); tell(fid, "dead"); ST.sync = -1e9; gov("did")
  elseif not r and chief == "down" and not dead then
    x.g[fid] = { st = "captive", since = day }
    cut(f, 0.7, 0.8)
    log("queen captive: " .. g.name); tell(fid, "captive"); ST.sync = -1e9; gov("did")
  elseif r and r.st == "captive" and chief == "free" then
    x.g[fid] = nil
    log("queen free: " .. g.name); tell(fid, "freed"); ST.sync = -1e9
  end
end
function M.horde_weights(fid, r, k)
  local P = ST.data.params.horde or {}
  local base = (P.base or {})[r.st] or {}
  local g = gdata(fid)
  local mult = { stay = 1, normal = 1, thinned = (1.2 - k.s) * (1.2 - k.f), swelling = (k.s > 0.8 and k.f > 0.6) and k.s * k.f or 0 }
  local can = { stay = true, normal = true, thinned = g.thin_ok == true, swelling = g.swell_ok == true }
  local out = {}
  for _, name in ipairs(HORDER) do
    local w = (base[name] or 0) * (can[name] and mult[name] or 0)
    if w > 0 then out[#out + 1] = { name, w } end
  end
  return out
end
-- the hungry land presses a horde of the starving: the food deficit of the factions around its camp becomes its own food_def, which the
-- conductor already reads as need (goal pick, waylay motive): more raids and road robbery. The fate state "swelling" is untouched (fed and strong).
function M.raid_food(fid, P)
  local RF = P.raid_food
  if type(RF) ~= "table" then return end
  local on = false
  for _, q in ipairs(RF.factions or {}) do if q == fid then on = true end end
  if not on then return end
  pcall(function()
    local c = C(); local _, S = M.slot()
    local f = S and S.F and S.F[fid]
    local near = f and c.cfg().factions[fid] and c.cfg().factions[fid].near
    if not (f and f.alive and near) then return end
    local sum, n = 0, 0
    for _, e in ipairs(near) do
      local o = S.F[e[1]]
      if o and o.alive and not o.player and o.lvl and (e[2] or 1e9) <= (RF.radius or 40000) then sum = sum + (o.food_def or 0); n = n + 1 end
    end
    if n == 0 then return end
    local reg = sum / n
    if reg > (f.food_def or 0) then
      f.food_def = reg
      M.stats.raid_push = (M.stats.raid_push or 0) + 1
    end
  end)
end
local function horde_step(fid, g, r, day, x)
  local P = ST.data.params.horde or {}
  M.raid_food(fid, P)
  if not r then r = { st = "normal", since = day, next = day + between(P.first_days or { 14, 30 }) }; x.g[fid] = r end
  if day < (r.next or day) then return end
  local k = M.factors(fid)
  local to = pick(M.horde_weights(fid, r, k))
  M.stats.rolls = M.stats.rolls + 1
  r.next = day + between(P.roll_days or { 14, 30 })
  if to == "stay" or to == r.st then return end
  log(string.format("fate %s: %s -> %s (strength %.2f, food %.2f, day %d)", g.name, r.st, to, k.s, k.f, math.floor(day)))
  r.st, r.since = to, day
  cut(model(fid), (P.strength_mult or {})[to], nil)
  tell(fid, to); ST.sync = -1e9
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
    local lv = level(g)
    if lv == "state" then state_step(fid, g, r, day, x)
    elseif lv == "hive" then hive_step(fid, g, r, day, x)
    elseif lv == "horde" then horde_step(fid, g, r, day, x)
    elseif not r then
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
local function wanted(g, r)
  local lv = level(g)
  if lv == "state" then return { "broken" }, { broken = r ~= nil and r.st == "broken" } end
  if lv == "hive" then return {}, {} end
  if lv == "horde" then return { "thin", "swell" }, { thin = r ~= nil and r.st == "thinned", swell = r ~= nil and r.st == "swelling" } end
  local want = {}
  for key, v in pairs(r and FLAGS[r.st] or {}) do want[key] = v end
  want.second = r ~= nil and r.st == "revived" and r.heir == 2
  return RESERVED, want
end
local function apply(n, fid, g, r)
  local keys, want = wanted(g, r)
  local changed = 0
  for _, key in ipairs(keys) do
    local sid = g[key]
    if sid then
      local v = want[key] == true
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
  ST.chief, ST.heir, ST.lead, ST.dead, ST.heard, ST.t0, ST.sync, ST.last = {}, {}, {}, {}, false, nil, -1e9, -1e9
  ST.said.silent = nil
end

local function tick()
  if ST.off or not CF.enabled then return end
  local c = C()
  if not (c and c.state and c.state() and M.data()) then return end
  local now = os.time()
  if not ST.t0 then ST.t0 = now end
  -- 30.11: only the rare down and dead states run a script (a run costs the main thread ~0.55 s), so silence after a load
  -- is normal: every chief counts as free until his down state is heard
  if not ST.heard and now - ST.t0 >= CF.silent_after then
    once("silent", "no chief down state heard since load: every chief counts as free")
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
  pcall(Events.on, "PlayerInterface::loadFromSerialise", function() pcall(M.reset_world); pcall(function() rawget(_G, "KMM_Gov").world_loaded_by_event("gangfate") end) end)
  local WLs = rawget(_G, "KMM_WorldLoaded") or { subs = {}, ev = {}, n = 0 }; rawset(_G, "KMM_WorldLoaded", WLs)   -- R1: shared list, called by KMM_Gov once per world epoch
  WLs.subs[#WLs.subs + 1] = { name = "gangfate", fn = function() pcall(M.reset_world) end }   -- R1
end
