-- KMM_Stock model - abstract town stores of the conductor (DESIGN "Material world"). A pure model: no game API.
--
-- Contract with the conductor (INTEG):
--   local M = dofile(".../kmm_stock_model.lua")   -- or loadfile; the module returns the table M
--   M.init(stock, cstate, cfg)                    -- stock = cstate.stock (lives inside the conductor state S, saved in sdata)
--   M.day(stock, cstate, day, emit)               -- once per game day; emit(ev) - the conductor bus, ev.type = "stock_*"
-- Reads from S: F[fid].{towns, alive, wealth, wealth0, strength, last_war, mode, hunger, stress, player, relic},
--   ore[t].{R, R0, mine, flow}, metal_price, ore_crisis, treaties (type "trade"), events (id, type, a, b, town_sid), free.
-- Writes only to stock (and events through emit). Does NOT change the conductor state (wealth, strength).
-- The store is abstract units by category; T = the normal level of a town (100 x size). Relics, the "divine",
-- Crafting Redux and the Relics tree (KMM_Tech) are never among the categories - the store neither produces nor keeps them.

local M = { VERSION = 1 }

M.CATS = { "food", "metal", "weapons", "armor", "med", "drugs", "lux", "scrap" }
local CATS = M.CATS

-- default parameters (cfg.stock may override any key)
M.DEFAULTS = {
  unit_T = 100,                 -- the normal level of a category for a town of size 1
  size_city = { [2] = 1.0, [5] = 1.4, [6] = 0.8, [7] = 1.6 },
  size_holding = 0.35, size_village = 0.45,
    -- norms of holdings (farms, camps, outposts) by category, a share of the norm of a town of the same size: few luxuries and medicines there
  holding_norm = { food = 1, metal = 0.6, weapons = 0.6, armor = 0.6, med = 0.5, drugs = 0.5, lux = 0.25, scrap = 0.6 },
  holding_market = 0.8, holding_workshop = 0.5, med_holding = 0.008, lux_holding = 0.004,
  deficit = 0.2, overflow = 2.5, hard_cap = 3.0,    -- shares of T
  spoil = { food = 0.02, med = 0.004, drugs = 0.006, metal = 0, weapons = 0.002, armor = 0.002, lux = 0.001, scrap = 0 },
    -- consumption (share of T per day) by the population/garrison
  eat = { food = 0.05, weapons = 0.012, armor = 0.010, med = 0.012, drugs = 0.012, lux = 0.02, metal = 0, scrap = 0 },
    -- production (share of T per day, before multipliers)
  food_city = 0.038, food_village = 0.11, food_holding = 0.05,
  ore_to_metal = 0.0012,        -- metal from the node's ore output (conductor ore units -> store units)
  smelt = 0.02,                 -- share of scrap into metal per day (only while metal is below the norm; in an ore crisis x crisis_smelt)
    -- the conductor's ore crisis: a faction's metal is cut by its "metal hunger" (S.F.stress), in the first year of the crisis - panic
    -- (stocks are hidden, metal purchases fall), then a partial recovery (conductor mines, remelting)
  stress_metal = 0.6, crisis_panic = 0.6, crisis_panic_days = 300, crisis_after = 0.85, crisis_import = 0.5, crisis_smelt = 2.0,
  ws_metal_boost = 0.9,         -- workshop pace x clamp(0.7 + boost*(metal/norm), 0.7, 1.7): an inflow of metal (also from the player) speeds up forging
  workshop = 0.035,             -- workshop power (share of T) x the faction's knowledge
  -- town production (kmm_stock_items.production): own buildings add up to prod_boost (full at prod_full buildings); a good
  -- the town's traders do not sell and its buildings do not make is produced at prod_floor; no data keeps the base rate
  prod_boost = 0.5, prod_full = 10, prod_floor = 0.7,
  med_city = 0.016, lux_city = 0.012, drugs_role = 0.05, turf_supply = 0.6, turf_war_own = 0.5, turf_war_take = 0.25, scrap_city = 0.005, scrap_from_wear = 0.3,
  market_out = 0.04, market_in = 0.035,             -- sales of surplus / purchases at the market (to T)
  caravan_rate = 0.06, trade_rate = 0.04, caravan_loss_war = 0.08, war_days = 20, siege_days = 6,
  plunder_share = { 0.45, 0.7 }, plunder_carry = 0.4, raid_take = { 0.08, 0.18 }, owner_change_loss = 0.15,
  event_cooldown = 45, caravan_lost_take = 0.06, caravan_cut_days = 12,
  theft_wary = { days = { 8, 14 }, take = 0.05, cats = { "metal", "weapons", "armor", "med", "drugs", "lux" } },   -- a theft in a town: short marks (price x tgm.short.x) and a trim of the shelves
    -- TOWNLIFE: shop rotation (a change of specialization of a non-unique shop once per rot_min_days..+rot_jitter days, when the player is not in the town)
  rot_enabled = true, rot_min_days = 2, rot_jitter = 1, rot_tries = 12, rot_pending_days = 6,
  rot_cap_guild = 0.25, rot_cap_spec = 0.30,   -- ceilings of the guild/specialization share among non-unique shops (design criterion 0.25/0.35, a margin at the check)
}

local function P(stock, k) local c = stock.cfg; if c and c[k] ~= nil then return c[k] end; return M.DEFAULTS[k] end
local function clamp(x, a, b) if x < a then return a elseif x > b then return b end return x end

---------------------------------------------------------------------------------------------- reference tables
-- LAW (CONTRA): one source - the trade culture of the faction (ITEMS_CULTURE "illegal goods" and "forbidden items", per item),
-- written into kmm_stock_items.law by tools/streams/stock.py. A category of the model is contraband for a faction when its
-- culture bans any good in it; the banned share (banned goods / goods of the category) is what has no open production or
-- trade, is confiscated, has the contraband demand (contra.demand) and is supplied by smugglers. The legal rest trades normally.
-- cfg.params.contra.legal (the conductor puts it in P) holds demand factors only: { pat = <Lua pattern on "fid name">, <cat> = factor }.
M.CONTRA = {
  inflow = 0.3, demand = 0.5, confiscate = 0.012, trig = 0.25, delivery = 0.5, cooldown = 45, gap = 8, price = 1.5,
  legal = { { pat = "Shek", lux = 0.5 } },
}
local IS_CAT = {}
for _, c in ipairs(CATS) do IS_CAT[c] = true end
M.items = nil   -- the kmm_stock_items table (goods, law, production); the runtime hands it in, nil = require on first use, false = none
local function item_data()
  if M.items == nil then
    local ok, d = pcall(require, "kmm_stock_items")
    M.items = (ok and type(d) == "table") and d or false
  end
  return M.items or nil
end
local function culture_of(fid)
  local D = item_data()
  local L = D and D.law
  local c = L and fid and L.faction[fid]
  return c and L.culture[c] or nil
end
local function item_illegal(fid, sid)
  local c = culture_of(fid)
  return (c and c.illegal[sid]) and true or false
end
-- banned(fid, cat) -> share 0..1 of the category's goods that are illegal for the faction (fid nil: for any culture), their sids
local function banned(fid, cat)
  if fid and not culture_of(fid) then return 0, {} end
  local D = item_data()
  local out, n = {}, 0
  for _, l in ipairs((D and D.goods and D.goods[cat]) or {}) do
    for _, sid in ipairs(l) do
      n = n + 1
      local ill = false
      if fid then ill = item_illegal(fid, sid)
      else for _, c in pairs((D.law and D.law.culture) or {}) do if c.illegal[sid] then ill = true; break end end end
      if ill then out[#out + 1] = sid end
    end
  end
  if n == 0 then return 0, out end
  return #out / n, out
end
local function CT(stock)
  local cfg = M._cfg
  local c = cfg and cfg.params and cfg.params.contra
  return c or M.CONTRA
end
local function cfg_name(fid)
  local f = M._cfg and M._cfg.factions and M._cfg.factions[fid]
  return f and f.name or ""
end
-- legality(stock, fid, x) -> illegal(bool), demand_mult(number); x is an item sid, or a category name (illegal: any of its goods
-- is banned; the demand factor is the legal one, with contra.demand for the banned share)
local function legality(stock, fid, x)
  if not fid then return false, 1 end
  if not IS_CAT[x] then return item_illegal(fid, x), 1 end
  local C = CT(stock)
  local share = banned(fid, x)
  local mult, key = 1, nil
  for _, e in ipairs(C.legal or {}) do
    local v = e[x]
    if type(v) == "number" then
      key = key or (fid .. " " .. cfg_name(fid))
      if key:find(e.pat) then mult = mult * v end
    end
  end
  return share > 0, mult * (1 - share) + (C.demand or 0.5) * share
end
M.legality = legality
function M.banned_share(fid, x)   -- category: share of its goods banned for fid (nil: banned by anyone); item sid: 0 or 1
  if IS_CAT[x] then local share = banned(fid, x); return share end
  if fid then return item_illegal(fid, x) and 1 or 0 end
  return M.illegal_somewhere(x) and 1 or 0
end
function M.illegal(stock, fid, x) local ill = legality(stock, fid, x); return ill end
function M.price_for(stock, fid, x)   -- price factor of an item (a category: only when all of it is banned): contraband is dearer
  if fid and M.banned_share(fid, x) >= 1 then
    local c = culture_of(fid)   -- the culture's own trade price of a banned good is vanilla's black-market price: no second factor on top
    if not IS_CAT[x] and c and type(c.priced) == "table" and c.priced[x] then return 1 end
    return CT(stock).price or 1.5
  end
  return 1
end
function M.price(stock, t, x)   -- the same under the law of the town's owner
  local s = stock.towns and stock.towns[t]
  if s and s.owner then return M.price_for(stock, s.owner, x) end
  return 1
end
function M.stockable(fid, sid)   -- may a shelf under this faction's law get the item: not illegal and not on the unspawnable list
  local c = culture_of(fid)
  return not (c and (c.illegal[sid] or c.forbidden[sid]))
end
function M.illegal_somewhere(sid)
  local D = item_data()
  for _, c in pairs((D and D.law and D.law.culture) or {}) do if c.illegal[sid] then return true end end
  return false
end
function M.bans_goods(fid)
  local c = culture_of(fid)
  return (c and next(c.illegal) ~= nil) and true or false
end

local function town_info(cfg) return (cfg and cfg.town_info) or {} end
local function town_size(stock, I)
  if I.kind == "city" then return (P(stock, "size_city"))[I.type] or 1.0 end
  if I.type == 3 then return P(stock, "size_village") end
  return P(stock, "size_holding")
end
local function role_set(cfg, k)
  local out = {}
  for _, fid in ipairs((cfg and cfg.roles and cfg.roles[k]) or {}) do out[fid] = true end
  return out
end

function M.turf_at(cs, t)   -- the conductor's turf record of this town, read only
  local T = cs and cs.turf
  for _, r in pairs((type(T) == "table" and T.m) or {}) do
    if r.town == t then return r end
  end
  return nil
end

local function new_store(stock, t, I, owner)
  local s = { owner = owner, size = town_size(stock, I), city = (I.kind == "city"), q = {}, def = {}, over = {}, told = {}, siege = -1, ws = "idle" }
  local T = P(stock, "unit_T") * s.size
  local hn = P(stock, "holding_norm")
  for _, c in ipairs(CATS) do s.q[c] = T * (s.city and 1 or (hn[c] or 1)) * ((c == "drugs" or c == "scrap") and 0.5 or 0.9) end
  return s
end

local function owners(cs)
  local o = {}
  for fid, f in pairs(cs.F or {}) do
    if f.alive then for t in pairs(f.towns or {}) do o[t] = fid end end
  end
  return o
end

function M.init(stock, cs, cfg)
  stock.v = M.VERSION
  stock.cfg = stock.cfg or (cfg and cfg.params and cfg.params.stock) or nil
  stock.towns = stock.towns or {}
  stock.ev_seen = stock.ev_seen or ((cs.next_id or 1) - 1)
  stock.last_day = stock.last_day or -1
  stock.metrics = stock.metrics or { days = 0, def = {}, over = {}, by_town = {} }
  stock.R = { drugs = role_set(cfg, "drugs"), tech = role_set(cfg, "technopriests"),
              thieves = role_set(cfg, "thieves"), fences = role_set(cfg, "fences"), slavers = role_set(cfg, "slavers") }
  local own = owners(cs)
  for t, I in pairs(town_info(cfg)) do
    if not stock.towns[t] then stock.towns[t] = new_store(stock, t, I, own[t]) end
  end
  M._cfg = cfg
  return stock
end

---------------------------------------------------------------------------------------------- helpers
local function Tof(stock, s) return P(stock, "unit_T") * s.size end
local function Tc(stock, s, c)   -- the norm of a store category: a town - T, a holding - T x holding_norm[c]
  local T = P(stock, "unit_T") * s.size
  if s.city then return T end
  return T * ((P(stock, "holding_norm"))[c] or 1)
end
local function add(stock, s, c, v)
  if v ~= v or v == math.huge or v == -math.huge then return 0 end   -- NaN/inf from the input does not spoil the store
  local x = (s.q[c] or 0) + v
  local cap = P(stock, "hard_cap") * Tc(stock, s, c)
  s.q[c] = clamp(x, 0, cap)
  return s.q[c] - (x - v)   -- the actual change
end
local function take(s, c, v)
  local have = s.q[c] or 0
  if v ~= v then return 0 end
  local d = math.min(have, math.max(0, v)); s.q[c] = have - d; return d
end

local function wealth_factor(f)
  if not f then return 0.35 end
  local r = (tonumber(f.wealth) or 0) / math.max(1, tonumber(f.wealth0) or 1)
  if r ~= r or r <= 0 then return 0.3 end   -- the conductor's treasury may go negative
  return clamp(r ^ 0.5, 0.3, 1.6)
end
local function at_war(stock, f, day) return f and (day - (f.last_war or -1000) < P(stock, "war_days")) end

local function hub_of(stock, cfg, fid, cs)   -- the faction's main store: the capital, otherwise the largest town, otherwise any
  local F = cfg.factions and cfg.factions[fid]
  local f = cs.F[fid]
  if F and F.capital and f.towns[F.capital] and stock.towns[F.capital] then return F.capital end
  local best, bs
  for t in pairs(f.towns) do
    local s = stock.towns[t]
    if s and (not bs or s.size > bs or (s.size == bs and t < best)) then best, bs = t, s.size end
  end
  return best
end

local function ore_out(n, k)   -- the output of a conductor node (as in ore_step): a mine - a flow, a vein - base_yield*R0*(R/R0)^k
  if not n then return 0 end
  local y = 0
  if n.mine and (n.flow or 0) > 0.5 then y = y + n.flow end
  if (n.R0 or 0) > 0 then y = y + 0.035 * n.R0 * ((n.R or 0) / n.R0) ^ k * 0.35 end
  return y
end

local function emit_ev(stock, emit, ev, day)
  if not emit then return end
  ev.day = day
  stock.metrics.events = (stock.metrics.events or 0) + 1
  emit(ev)
end

local function tname(cfg, t) local I = town_info(cfg)[t]; return (I and I.name) or tostring(t) end

---------------------------------------------------------------------------------------------- conductor events
local function plunder(stock, s, share, to)
  local carried = {}
  for _, c in ipairs(CATS) do
    local d = take(s, c, (s.q[c] or 0) * share)
    if to and c ~= "food" then carried[c] = d * P(stock, "plunder_carry") end
  end
  if to then for c, v in pairs(carried) do add(stock, to, c, v) end end
end

local function on_event(stock, cs, cfg, ev, day, emit)
  local ty = ev.type
  local T = stock.towns
  if ty == "town_captured" and ev.town_sid and T[ev.town_sid] then
    local s = T[ev.town_sid]
    local ps = P(stock, "plunder_share")
    local share = ps[1] + (ps[2] - ps[1]) * math.random()
    local hub = ev.a and cs.F[ev.a] and hub_of(stock, cfg, ev.a, cs)
    plunder(stock, s, share, hub and hub ~= ev.town_sid and T[hub] or nil)
    s.owner = ev.a; s.siege = day + P(stock, "siege_days"); s.sacked = day
    stock.metrics.sacks = (stock.metrics.sacks or 0) + 1
    if s.city then emit_ev(stock, emit, { type = "stock_sacked", a = ev.a, b = ev.b, town_sid = ev.town_sid, town_name = tname(cfg, ev.town_sid),
      text = string.format("The storehouses of %s were looted after it fell; the stalls stand half empty.", tname(cfg, ev.town_sid)) }, day) end
  elseif ty == "attack_repelled" and ev.town_sid and T[ev.town_sid] then
    local s = T[ev.town_sid]
    s.siege = day + P(stock, "siege_days")
    for _, c in ipairs({ "food", "weapons", "armor", "med" }) do take(s, c, Tc(stock, s, c) * 0.08) end
  elseif (ty == "raid" or ty == "slave_raid" or ty == "base_raid") and ev.b and cs.F[ev.b] and ty ~= "base_raid" then
    local hv = hub_of(stock, cfg, ev.b, cs)
    if hv then
      local rt = P(stock, "raid_take")
      local share = rt[1] + (rt[2] - rt[1]) * math.random()
      local ha = ev.a and cs.F[ev.a] and hub_of(stock, cfg, ev.a, cs)
      local s = T[hv]
      for _, c in ipairs({ "food", "lux", "weapons", "drugs", "med" }) do
        local d = take(s, c, (s.q[c] or 0) * share)
        if ha and T[ha] then add(stock, T[ha], c, d * 0.5) end
      end
    end
  elseif ty == "theft" and ev.b and cs.F[ev.b] then
    local hv = hub_of(stock, cfg, ev.b, cs)
    local ha = ev.a and cs.F[ev.a] and hub_of(stock, cfg, ev.a, cs)
    local wt = ev.town_sid and T[ev.town_sid] and ev.town_sid or hv   -- the town robbed: the event's own, else the victim's main store
    if hv then local d = take(T[hv], "lux", T[hv].q.lux * 0.1); if ha and T[ha] then add(stock, T[ha], "lux", d * 0.6) end end
    if wt and T[wt] then   -- a robbed town is wary: its shopkeepers pull goods off the shelves and ask more for what is left, for some days
      local s = T[wt]
      local w = P(stock, "theft_wary")
      local last = day + w.days[1] + math.floor((w.days[2] - w.days[1] + 1) * math.random())
      if type(s.short) ~= "table" then s.short = {} end
      for _, c in ipairs(w.cats) do
        take(s, c, (s.q[c] or 0) * w.take)
        s.short[c] = math.max(tonumber(s.short[c]) or 0, last)
      end
      stock.metrics.theft_wary = (stock.metrics.theft_wary or 0) + 1
    end
  elseif ty == "turf_war" and ev.town_sid and T[ev.town_sid] then   -- crews hit the loads: part of the store is gone and the price mark stands
    local s = T[ev.town_sid]
    take(s, "drugs", (s.q.drugs or 0) * P(stock, "turf_war_take"))
    if type(s.short) ~= "table" then s.short = {} end
    s.short.drugs = math.max(tonumber(s.short.drugs) or 0, day + (tonumber(ev.days) or 12))
  elseif ty == "turf_won" and ev.town_sid and T[ev.town_sid] then   -- the road is open again
    local s = T[ev.town_sid]
    if type(s.short) == "table" then s.short.drugs = nil; if next(s.short) == nil then s.short = nil end end
  elseif ty == "drug_bust" and ev.b and cs.F[ev.b] then
    for t in pairs(cs.F[ev.b].towns) do local s = T[t]; if s then take(s, "drugs", s.q.drugs * 0.3) end end
  elseif ty == "ruin_expedition" and ev.a and cs.F[ev.a] then
    local h = hub_of(stock, cfg, ev.a, cs)
    if h then add(stock, T[h], "scrap", Tc(stock, T[h], "scrap") * 0.4) end
  elseif ty == "famine" and ev.a and cs.F[ev.a] then
    for t in pairs(cs.F[ev.a].towns) do local s = T[t]; if s then take(s, "food", s.q.food * 0.2) end end
  elseif ty == "player_sold" and ev.town_sid and T[ev.town_sid] and ev.cat and not ev.added then   -- a player delivery; if PLAYER called add itself - it sends added=true
    local s = T[ev.town_sid]
    if s.q[ev.cat] then add(stock, s, ev.cat, tonumber(ev.n) or 0) end
  elseif ty == "caravan_lost" and ev.town_sid and T[ev.town_sid] then   -- the cargo is lost: the source store loses a part, the route is closed for N days
    local s = T[ev.town_sid]
    if not ev.ambush then   -- a visible ambush: the cargo is written off by the conductor's waylay_finish (once)
      for _, c in ipairs({ "food", "metal", "weapons", "armor", "med" }) do take(s, c, (s.q[c] or 0) * P(stock, "caravan_lost_take")) end
    end
    s.cut = day + P(stock, "caravan_cut_days")
    stock.metrics.caravans_lost_ev = (stock.metrics.caravans_lost_ev or 0) + 1
  elseif ty == "chaos_incursion" and ev.town_sid and T[ev.town_sid] then
    plunder(stock, T[ev.town_sid], 0.2, nil)
  end
end

---------------------------------------------------------------------------------------------- day step
local function metal_mult(stock, cs, f, day)   -- the faction's metal hunger and the conductor's ore crisis
  local m = 1
  if f and f.stress then m = clamp(1 + P(stock, "stress_metal") * (1 - f.stress), 0.35, 1.15) end
  local cr = cs.ore_crisis
  if cr and cr.since then
    local age = day - cr.since
    if age < P(stock, "crisis_panic_days") then m = m * P(stock, "crisis_panic") else m = m * P(stock, "crisis_after") end
  end
  return m
end

-- factor of a town's own output of a category, from its placed buildings and its traders' goods. Metal is not here: it
-- follows the `mine` flag through the conductor's ore nodes. Building materials count as scrap.
local MADE_AS = { food = "food", drugs = "drugs", armor = "armor", scrap = "stone" }
local function prod_row(t)
  local D = item_data()
  return D and D.production and D.production[t] or nil
end
function M.prod_factor(stock, t, c)
  local r = prod_row(t)
  if not r then return 1 end
  local n = (r.makes and MADE_AS[c] and r.makes[MADE_AS[c]]) or 0
  if n > 0 then
    local full = P(stock, "prod_full")
    return 1 + P(stock, "prod_boost") * math.min(n, full) / full
  end
  if c == "armor" or c == "weapons" then return 1 end   -- the traders' list holds no arms: no data, no cut
  if not r.sells or next(r.sells) == nil or r.sells[c] then return 1 end
  return P(stock, "prod_floor")
end

local function produce(stock, cs, cfg, t, s, f, fid, day, oreK, ore_norm, mm)
  local T = Tof(stock, s)
  local I = town_info(cfg)[t] or {}
  local wf = wealth_factor(f)
  local free = not f
  local war = at_war(stock, f, day)
  local sieged = (s.siege or -1) >= day
  local eff = (free and 0.6 or 1) * (sieged and 0.4 or 1) * (f and f.succession and 0.8 or 1)
    -- food
  local food = (s.city and P(stock, "food_city") or ((I.type == 3) and P(stock, "food_village") or P(stock, "food_holding"))) * Tc(stock, s, "food")
  local function pf(c) return M.prod_factor(stock, t, c) end
  add(stock, s, "food", food * eff * (0.8 + 0.2 * wf) * pf("food"))
    -- metal: node ore (depletion of conductor/KMM_Ore veins) x metal hunger/crisis + scrap remelting (in a crisis - more)
  local ore = ore_out(cs.ore and cs.ore[t], oreK)
  local metal = ore * P(stock, "ore_to_metal") * ore_norm * T * eff * mm
  local smelt = P(stock, "smelt") * (s.city and 1 or 0.3) * (cs.ore_crisis and P(stock, "crisis_smelt") or 1)
  local sm = (s.q.metal < Tc(stock, s, "metal")) and take(s, "scrap", s.q.scrap * smelt) or 0
  add(stock, s, "metal", metal + sm * 0.7)
  s.ore_in = metal
    -- workshops: metal -> weapons/armour by demand; knowledge = the faction's wealth (+ tech priests); in holdings - the camp forge
  s.ws = "idle"
  local know = (f and stock.R.tech[fid]) and 1.25 or 1
  local Tw, Ta = Tc(stock, s, "weapons"), Tc(stock, s, "armor")
  local mlv = (s.q.metal or 0) / math.max(1e-6, Tc(stock, s, "metal"))
  local cap = P(stock, "workshop") * Tw * clamp(wf, 0.4, 1.4) * know * eff * (s.city and 1 or P(stock, "holding_workshop"))
            * clamp(0.7 + P(stock, "ws_metal_boost") * mlv, 0.7, 1.7) * pf("armor")   -- armour benches speed the town forge
  local needW = math.max(0, 1.4 * Tw - s.q.weapons)
  local needA = math.max(0, 1.4 * Ta - s.q.armor)
  local want = math.min(cap, needW + needA)
  local reserve = P(stock, "deficit") * Tc(stock, s, "metal")
  local use = math.min(want, math.max(0, s.q.metal - reserve))
    -- the visible KMM_Town chain has already forged and delivered items for the day (metal written off, products in the store) - the model does not duplicate them
  local vm = s.vis_made or {}
  local vw, va = vm.weapons or 0, vm.armor or 0
  if want > 0 and use <= 0.05 * want then s.ws = "no_metal"
  elseif use > 0 then
    local wshare = (needW + needA > 0) and (needW / (needW + needA)) or 0.5
    local uw, ua = math.max(0, use * wshare - vw), math.max(0, use * (1 - wshare) - va)
    use = uw + ua
    take(s, "metal", use)
    add(stock, s, "weapons", uw)
    add(stock, s, "armor", ua)
    s.ws = (wshare >= 0.5) and "weapons" or "armor"
  end
  s.vis_made = nil
  s.ws_rate = use
  if s.city then
    add(stock, s, "med", P(stock, "med_city") * T * eff * (0.7 + 0.3 * wf) * (1 - banned(fid, "med")) * pf("med"))   -- open production: the legal share
    add(stock, s, "lux", P(stock, "lux_city") * T * eff * wf * wf * (1 - banned(fid, "lux")) * pf("lux"))
    add(stock, s, "scrap", P(stock, "scrap_city") * T * pf("scrap"))
  else
    add(stock, s, "med", P(stock, "med_holding") * T * eff * pf("med"))
    add(stock, s, "lux", P(stock, "lux_holding") * T * eff * wf * pf("lux"))
  end
  -- drugs: the producing factions, and any town whose own buildings make them
  local row = prod_row(t)
  local turf = M.turf_at(cs, t)   -- a market under turf (conductor KC.TF): a war cuts its supply, a holder keeps it stocked
  if f and (stock.R.drugs[fid] or (row and row.makes and (row.makes.drugs or 0) > 0)) then
    add(stock, s, "drugs", P(stock, "drugs_role") * Tc(stock, s, "drugs") * eff * (1 - banned(fid, "drugs")) * pf("drugs") * ((turf and turf.war) and P(stock, "turf_war_own") or 1))
  end
  if turf and not turf.war and turf.holder and cs.F[turf.holder] and cs.F[turf.holder].alive then
    add(stock, s, "drugs", P(stock, "drugs_role") * P(stock, "turf_supply") * Tc(stock, s, "drugs") * (1 - banned(fid, "drugs")))
  end
  if war then add(stock, s, "scrap", 0.01 * T) end   -- war debris
end

local function consume(stock, cs, s, f, fid, day, t)
  local E = P(stock, "eat")
  local war = at_war(stock, f, day)
  local mob = f and f.mode == "mobilized"
  local garrison = f and clamp((f.strength or 0) / math.max(1, (f.strength0 or f.strength or 1)), 0.5, 1.6) or 0.7
  local pop = s.city and 1 or 0.6
  local tw = cs.town and t and cs.town[t]   -- the town population (conductor): fewer people - less demand
  local pf = (type(tw) == 'table' and tw.pop and tw.pop0 and tw.pop0 > 0) and clamp(tw.pop / tw.pop0, 0.3, 1.6) or 1
  pop = pop * pf
  local function T(c) return Tc(stock, s, c) end
  take(s, "food", E.food * T("food") * pop * (1 + 0.15 * (garrison - 1)))
  local wear = (war and 2.2 or 1) * (mob and 1.5 or 1) * garrison
    -- shortage: old blades are repaired and kept in service longer (wear falls to 35 %), the broken - into scrap
  local ww = wear * clamp(s.q.weapons / (0.8 * T("weapons")), 0.35, 1)
  local wa = wear * clamp(s.q.armor / (0.8 * T("armor")), 0.35, 1)
  local broken = take(s, "weapons", E.weapons * T("weapons") * ww) + take(s, "armor", E.armor * T("armor") * wa)
  add(stock, s, "scrap", broken * P(stock, "scrap_from_wear"))
  local _, dmed = legality(stock, fid, "med")
  local _, ddrg = legality(stock, fid, "drugs")
  local _, dlux = legality(stock, fid, "lux")
  take(s, "med", E.med * T("med") * (war and 2 or 1) * dmed)
  take(s, "drugs", E.drugs * T("drugs") * pop * ddrg)
  take(s, "lux", E.lux * T("lux") * pop * wealth_factor(f) * dlux)
  local conf = CT(stock).confiscate or 0.03   -- the guards swoop on the illegal
  if fid then for _, c in ipairs(CATS) do take(s, c, s.q[c] * conf * banned(fid, c)) end end
  local sp = P(stock, "spoil")
  for _, c in ipairs(CATS) do if (sp[c] or 0) > 0 then take(s, c, s.q[c] * sp[c]) end end
end

local function market(stock, cs, s, f, fid, day, metal_price)
    -- sales of surplus outward and purchases at a shortage; purchases are cut by siege, war, poverty, expensive metal and crisis panic
  local wf = wealth_factor(f)
  local sieged = (s.siege or -1) >= day
  local war = at_war(stock, f, day)
  local mo, mi = P(stock, "market_out"), P(stock, "market_in")
  local cr = cs.ore_crisis
  local panic = cr and cr.since and (day - cr.since < P(stock, "crisis_panic_days"))
  for _, c in ipairs(CATS) do
    local T = Tc(stock, s, c)
    local x = s.q[c]
    if x > T then take(s, c, (x - T) * mo)
    elseif not sieged and c ~= "scrap" then
      local r = mi * clamp(wf, 0.3, 1.4) * (war and 0.6 or 1) * (s.city and 1 or P(stock, "holding_market"))
      if c == "metal" or c == "weapons" or c == "armor" then
        r = r / (metal_price * metal_price)
        if panic then r = r * P(stock, "crisis_import") end
      end
      if fid then r = r * (1 - banned(fid, c) * (1 - (CT(stock).inflow or 0.3))) end   -- the contraband share goes slowly
      add(stock, s, c, (T - x) * r)
    end
  end
end

local function caravans(stock, cs, cfg, day, emit)
    -- own towns: aligning shares to the faction average; war cuts and plunders, a siege closes the gates
  local T_ = stock.towns
  local cr, loss = P(stock, "caravan_rate"), P(stock, "caravan_loss_war")
  for fid, f in pairs(cs.F) do
    if f.alive and not f.player then
      local list = {}
      for t in pairs(f.towns) do local s = T_[t]; if s and (s.siege or -1) < day and (s.cut or -1) < day then list[#list + 1] = s end end
      if #list >= 2 then
        local war = at_war(stock, f, day)
        local rate = cr * (war and 0.5 or 1)
        for _, c in ipairs(CATS) do
          local sum, tsum = 0, 0
          for _, s in ipairs(list) do sum = sum + s.q[c]; tsum = tsum + Tc(stock, s, c) end
          local ratio = sum / math.max(1, tsum)
          local lost = 0
          for _, s in ipairs(list) do
            local d = (ratio * Tc(stock, s, c) - s.q[c]) * rate
            if d > 0 then
              local l = war and d * loss or 0
              add(stock, s, c, d - l); lost = lost + l
            else take(s, c, -d) end
          end
          stock.metrics.caravan_lost = (stock.metrics.caravan_lost or 0) + lost
        end
      end
    end
  end
    -- trade treaties (conductor/DIPLO): exchange between the main stores of the sides
  local tr = P(stock, "trade_rate")
  for _, t in pairs(cs.treaties or {}) do
    if t.active and t.type == "trade" then
      local fa, fb = cs.F[t.a], cs.F[t.b]
      if fa and fb and fa.alive and fb.alive and not fa.player and not fb.player then
        local ha, hb = hub_of(stock, cfg, t.a, cs), hub_of(stock, cfg, t.b, cs)
        local A, B = ha and T_[ha], hb and T_[hb]
        if A and B and (A.siege or -1) < day and (B.siege or -1) < day and (A.cut or -1) < day and (B.cut or -1) < day then
          local war = at_war(stock, fa, day) or at_war(stock, fb, day)
          local rate = tr * (war and 0.5 or 1)
          for _, c in ipairs(CATS) do
            local open = 1 - math.max((banned(t.a, c)), (banned(t.b, c)))   -- a treaty carries only goods both sides allow
            if open > 0 then
              local ra, rb = A.q[c] / Tc(stock, A, c), B.q[c] / Tc(stock, B, c)
              local m = math.min(Tc(stock, A, c), Tc(stock, B, c))
              local d = (ra - rb) * m * rate * 0.5 * open
              if d > 0 then add(stock, B, c, take(A, c, d)) elseif d < 0 then add(stock, A, c, take(B, c, -d)) end
            end
          end
          stock.metrics.trade_days = (stock.metrics.trade_days or 0) + 1
        end
      end
    end
  end
end

-- Marks other modules leave on a town (short[cat]: a lost caravan; racket, racket_by: a gang) live up to their last day inclusive.
local function expire_marks(s, day)
  if s.short ~= nil then
    if type(s.short) == "table" then
      for c, last in pairs(s.short) do if type(last) ~= "number" or last < day then s.short[c] = nil end end
    end
    if type(s.short) ~= "table" or next(s.short) == nil then s.short = nil end
  end
  if s.racket ~= nil and (type(s.racket) ~= "number" or s.racket < day) then s.racket, s.racket_by, s.racket_g, s.racket_turf = nil, nil, nil, nil end
end

local function account(stock, cfg, day, emit)
  local Mx = stock.metrics
  Mx.days = Mx.days + 1
  local def, over = P(stock, "deficit"), P(stock, "overflow")
  local cd = P(stock, "event_cooldown")
  local hc = P(stock, "hard_cap")
  for t, s in pairs(stock.towns) do
    do
      s.lv, s.tn = s.lv or {}, s.tn or {}   -- published for the conductor: the level (share of the norm) and the norm by category
      expire_marks(s, day)
      for _, c in ipairs(CATS) do
        local Tn = Tc(stock, s, c)
        local q = tonumber(s.q[c]) or 0
        if q ~= q or q < 0 then q = 0 end
        if q > hc * Tn then q = hc * Tn end   -- the store ceiling: nothing piles up forever (also after external add)
        s.q[c] = q
        local r = q / Tn
        s.lv[c], s.tn[c] = r, Tn
        if r < def then
          if s.city then Mx.def[c] = (Mx.def[c] or 0) + 1 end
          if not s.def[c] then
            s.def[c] = day
            if s.city and (c == "food" or c == "metal" or c == "weapons") and day - (s.told[c] or -1000) >= cd and s.owner then
              s.told[c] = day
              emit_ev(stock, emit, { type = "stock_shortage", a = s.owner, town_sid = t, town_name = tname(cfg, t), cat = c,
                text = string.format("%s runs short of %s; prices climb at the stalls.", tname(cfg, t),
                  c == "food" and "food" or c == "metal" and "metal" or "blades") }, day)
            end
          end
        else
          if s.def[c] and r > def * 2 then s.def[c] = nil end
        end
        if r > over then
          if s.city then Mx.over[c] = (Mx.over[c] or 0) + 1 end
          if not s.over[c] and c ~= "scrap" then
            s.over[c] = day
            if s.city and (c == "food" or c == "metal") and day - (s.told["g" .. c] or -1000) >= cd * 2 and s.owner then
              s.told["g" .. c] = day
              emit_ev(stock, emit, { type = "stock_glut", a = s.owner, town_sid = t, town_name = tname(cfg, t), cat = c,
                text = string.format("%s is overflowing with %s; merchants cut their prices.", tname(cfg, t), c) }, day)
            end
          end
        elseif s.over[c] and r < over * 0.8 then s.over[c] = nil end
      end
    end
  end
end

local function smuggler_for(stock, cs, s, c)   -- who carries: a drug producer/a fence, otherwise the owner himself
  local list = (c == "drugs") and stock.R.drugs or stock.R.fences
  local ids = {}
  for fid in pairs(list or {}) do if cs.F[fid] and cs.F[fid].alive and fid ~= s.owner then ids[#ids + 1] = fid end end
  table.sort(ids)
  if #ids > 0 then return ids[((stock.metrics.smug or 0) % #ids) + 1] end
  return s.owner
end
local function smuggle(stock, cs, cfg, day, emit)   -- demand + deficit by the illegal share of a category in a town: a smuggler run (cooldown per town and per world)
  local C = CT(stock)
  if day - (stock.smug_day or -1000) < (C.gap or 8) then return end
  local ids = {}
  for t in pairs(stock.towns) do ids[#ids + 1] = t end
  table.sort(ids)
  local best   -- the town and category served longest ago (never served first); ties by town sid, then category order
  for _, t in ipairs(ids) do
    local s = stock.towns[t]
    if s.city and s.owner and (s.siege or -1) < day then
      for _, c in ipairs(CATS) do
        local last = (s.smug or {})[c] or -1000
        if c ~= "scrap" and day - last >= (C.cooldown or 30) and (not best or last < best.last) then
          local share, sids = banned(s.owner, c)
          -- short: the store cannot cover its legal share in full plus contra.trig of the banned share
          if share > 0 and s.q[c] < (1 - share * (1 - (C.trig or 0.3))) * Tc(stock, s, c) then
            best = { t = t, s = s, c = c, last = last, share = share, sids = sids }
          end
        end
      end
    end
  end
  if not best then return end
  local t, s, c = best.t, best.s, best.c
  s.smug = s.smug or {}
  s.smug[c] = day; stock.smug_day = day
  add(stock, s, c, (C.delivery or 0.35) * best.share * Tc(stock, s, c))
  stock.metrics.smug = (stock.metrics.smug or 0) + 1
  local a = smuggler_for(stock, cs, s, c)
  local item = best.sids[(stock.metrics.smug - 1) % #best.sids + 1]
  local L = item_data().law
  local what = (L.names and L.names[item]) or c
  emit_ev(stock, emit, { type = "smuggle_run", a = a, b = s.owner, town_sid = t, town_name = tname(cfg, t), cat = c, item = item,
    text = string.format("Smugglers slip %s into %s past the guards.", what, tname(cfg, t)) }, day)
end

---------------------------------------------------------------------------------------------- TOWNLIFE: shop rotation
-- A shop = (guild, specialization) from kmm_townlife.lua. The guild does not change (the owner/building cannot be changed from Lua), the specialization does.
-- State in stock.rot: ov = {[town] = {[shop] = specialization index}}, next, pend = {[town] = {from, to, day}}, n, maxg, maxs.
-- The runtime (kmm_stock.lua) moves items in the real shop near the player by pend; the model and the simulation work without the game.
local TL
local function townlife()
  if TL == nil then
    local ok, d = pcall(require, "kmm_townlife")
    TL = (ok and type(d) == "table" and type(d.shops) == "table") and d or false
  end
  return TL or nil
end
M.away = nil      -- function(town_sid) -> true if the player is not near the town (set by the runtime; nil = simulation, always true)
M.rot_log = nil   -- function(msg) - a TRADE line (set by the runtime)

local DER = setmetatable({}, { __mode = "k" })
local function rot_state(stock)
  local TLd = townlife()
  if not TLd then return nil end
  local R = stock.rot
  if type(R) ~= "table" then R = { ov = {}, pend = {}, n = 0 }; stock.rot = R end
  local D = DER[R]
  if not D then   -- derived counters are not saved into the save and are recomputed at every load (cheap: ~600 shops)
    D = { gc = {}, sc = {}, N = 0, keys = {} }
    DER[R] = D
    for t, row in pairs(TLd.shops) do
      D.keys[#D.keys + 1] = t
      for i = 1, math.floor(#row / 2) do
        local sp = (R.ov[t] and R.ov[t][i]) or row[2 * i]
        local g = row[2 * i - 1]
        D.gc[g] = (D.gc[g] or 0) + 1; D.sc[sp] = (D.sc[sp] or 0) + 1; D.N = D.N + 1
      end
    end
    table.sort(D.keys)
    R.maxg, R.maxs = R.maxg or 0, R.maxs or 0
  end
  return R, TLd, D
end
local function rot_shares(R, D)
  local mg, ms = 0, 0
  for _, n in pairs(D.gc) do if n > mg then mg = n end end
  for _, n in pairs(D.sc) do if n > ms then ms = n end end
  return mg / math.max(1, D.N), ms / math.max(1, D.N)
end

-- one rotation attempt (once per rot_min_days..): returns a record {town, from, to, ...} or nil
function M.rot_try(stock, cs, cfg, day)
  if stock.rot_off or not P(stock, "rot_enabled") then return nil end
  local R, TLd, D = rot_state(stock)
  if not R or #D.keys == 0 then return nil end
  R.next = R.next or (day + P(stock, "rot_min_days"))
  if day < R.next then return nil end
  R.next = day + P(stock, "rot_min_days") + math.floor(math.random() * (P(stock, "rot_jitter") + 1))
  for t, p in pairs(R.pend) do if day - p.day > P(stock, "rot_pending_days") then R.pend[t] = nil end end
  local pf = cfg and cfg.player_faction
  for _ = 1, P(stock, "rot_tries") do
    local t = D.keys[math.random(#D.keys)]
    local s = stock.towns[t]
    local row = TLd.shops[t]
    if s and row and not R.pend[t] and (s.siege or -1) < day - 1 and not (pf and s.owner == pf)
       and (not M.away or M.away(t)) then
      local i = math.random(math.floor(#row / 2))
      local cur = (R.ov[t] and R.ov[t][i]) or row[2 * i]
      local g = row[2 * i - 1]
      if not TLd.fixed[cur] and TLd.cat[cur] then
                -- a new specialization: a rarer one in the world more often, not above the ceiling, not a bar/books; weapons - only if allowed
        local cand, wsum = {}, 0
        for sp, c in pairs(TLd.cat) do
          if sp ~= cur and c ~= "weapons" and ((D.sc[sp] or 0) + 1) <= P(stock, "rot_cap_spec") * D.N then
            local w = 1 / math.max(1, D.sc[sp] or 1)
            cand[#cand + 1] = { sp, w }; wsum = wsum + w
          end
        end
        if #cand > 0 and (D.gc[g] or 0) <= P(stock, "rot_cap_guild") * D.N then   -- the guild does not change; the ceiling is checked at every change
          local r, pick = math.random() * wsum, cand[#cand][1]
          for _, c in ipairs(cand) do r = r - c[2]; if r <= 0 then pick = c[1]; break end end
          R.ov[t] = R.ov[t] or {}
          R.ov[t][i] = pick
          D.sc[cur] = D.sc[cur] - 1; D.sc[pick] = (D.sc[pick] or 0) + 1
          R.n = R.n + 1
          local mg, ms = rot_shares(R, D)
          if mg > R.maxg then R.maxg = mg end
          if ms > R.maxs then R.maxs = ms end
          R.pend[t] = { from = TLd.cat[cur], to = TLd.cat[pick], day = day, shop = i }
          local I = town_info(cfg)[t]
          local rec = { town = t, name = (I and I.name) or t, guild = TLd.guilds[g], from = TLd.specs[cur], to = TLd.specs[pick] }
          if M.rot_log then pcall(M.rot_log, string.format("shop rotated in %s: %s/%s -> %s/%s", rec.name, rec.guild, rec.from, rec.guild, rec.to)) end
          return rec
        end
      end
    end
  end
  return nil
end
-- summary for the simulation/tests
function M.rot_stats(stock)
  local R, _, D = rot_state(stock)
  if not R then return nil end
  local mg, ms = rot_shares(R, D)
  local np = 0; for _ in pairs(R.pend) do np = np + 1 end
  return { n = R.n, shops = D.N, max_guild_share = mg, max_spec_share = ms, max_guild_ever = R.maxg, max_spec_ever = R.maxs, pending = np, spec = D.sc, guild = D.gc }
end
function M.rot_pending(stock, t) local R = stock.rot; return R and R.pend and R.pend[t] or nil end
function M.rot_done(stock, t) local R = stock.rot; if R and R.pend then R.pend[t] = nil end end

-- TRADE (2026-11-13): the day is computed in portions. day_begin - events, owners, ore (cheap, without a loop over towns);
-- day_step(ctx, n) - a loop over towns, n at a call; day_end - caravans, smuggling, accounting. M.day = all in a row (tests, offline simulation).
function M.day_begin(stock, cs, day, emit)
  if not stock.towns then M.init(stock, cs, M._cfg or {}) end
  local cfg = M._cfg or {}
  day = math.floor(day)
  if stock.last_day >= 0 and day <= stock.last_day then return nil end
  stock.last_day = day
    -- 1. conductor events since the last day
  local seen = stock.ev_seen or 0
  for _, ev in ipairs(cs.events or {}) do
    if (ev.id or 0) > seen then
      seen = ev.id
      if type(ev.type) == "string" and ev.type:sub(1, 6) ~= "stock_" then on_event(stock, cs, cfg, ev, day, emit) end
    end
  end
  stock.ev_seen = seen
    -- 2. owners (revolutions, free towns, decay - also without an event)
  local own = owners(cs)
  for t, s in pairs(stock.towns) do
    local o = own[t]
    if s.owner ~= o then
      if s.owner and o and not (s.sacked == day) then
        for _, c in ipairs(CATS) do take(s, c, s.q[c] * P(stock, "owner_change_loss")) end
      end
      s.owner = o
    end
  end
    -- 3. ore: normalization to the world's starting output
  local oreK = 1.5
  if not stock.ore0 then
    local sum, n = 0, 0
    for t, nd in pairs(cs.ore or {}) do
      if stock.towns[t] and nd.R0 then sum = sum + ore_out({ R = nd.R0, R0 = nd.R0, mine = nd.mine, flow = nd.flow }, oreK); n = n + 1 end
    end
    stock.ore0 = (n > 0) and sum / n or 1
  end
  local ore_norm = 1 / math.max(1, stock.ore0) * 30
  local mp = clamp(cs.metal_price or 1, 0.6, 3)
  local keys, n = {}, 0
  for t in pairs(stock.towns) do n = n + 1; keys[n] = t end
  return { stock = stock, cs = cs, cfg = cfg, day = day, emit = emit, oreK = oreK, ore_norm = ore_norm, mp = mp, keys = keys, n = n, i = 0 }
end
function M.day_step(ctx, k)   -- true when the towns are over
  local stock, cs, day = ctx.stock, ctx.cs, ctx.day
  local last = math.min(ctx.n, ctx.i + (k or ctx.n))
  while ctx.i < last do
    ctx.i = ctx.i + 1
    local t = ctx.keys[ctx.i]
    local s = stock.towns[t]
    if s then
      local fid = s.owner
      local f = fid and cs.F[fid] or nil
      produce(stock, cs, ctx.cfg, t, s, f, fid, day, ctx.oreK, ctx.ore_norm, metal_mult(stock, cs, f, day))
      consume(stock, cs, s, f, fid, day, t)
      market(stock, cs, s, f, fid, day, ctx.mp)
    end
  end
  return ctx.i >= ctx.n
end
function M.day_end_part(ctx, i)   -- 1 caravans, 2 smuggling, 3 accounting and events; true - this was the last part
  local stock, cs, cfg, day, emit = ctx.stock, ctx.cs, ctx.cfg, ctx.day, ctx.emit
  if i == 1 then caravans(stock, cs, cfg, day, emit)
  elseif i == 2 then smuggle(stock, cs, cfg, day, emit)
  else
    account(stock, cfg, day, emit)
    local okr, e = pcall(M.rot_try, stock, cs, cfg, day)   -- TOWNLIFE: a rotation error does not break the accounting, it disables only itself
    if not okr then stock.rot_off = tostring(e) end
  end
  return i >= 3
end
function M.day_end(ctx) for i = 1, 3 do M.day_end_part(ctx, i) end end
function M.day(stock, cs, day, emit)
  local ctx = M.day_begin(stock, cs, day, emit)
  if not ctx then return end
  M.day_step(ctx)
  M.day_end(ctx)
end

---------------------------------------------------------------------------------------------- reading (for the runtime/TOWN)
function M.T(stock, s, c) if c then return Tc(stock, s, c) end; return Tof(stock, s) end
function M.level(stock, t, c)   -- share of the norm of a category 0..3 (< deficit - a deficit, > overflow - an overflow)
  local s = stock.towns and stock.towns[t]
  if not s or not s.q[c] then return nil end
  return s.q[c] / Tc(stock, s, c)
end
-- for the conductor's offline run (sim_years.py): stocks and thresholds by category
function M.view(stock, cs)
  local out = {}
  for t, s in pairs(stock.towns or {}) do local row = {}; for c, v in pairs(s.q) do row[c] = v end; out[t] = row end
  return out
end
function M.bounds(stock, cs, t, c)
  local s = stock.towns and stock.towns[t]
  if not s then return nil end
  local T = Tc(stock, s, c)
  return P(stock, "deficit") * T, P(stock, "overflow") * T
end
local function lv_refresh(stock, s, c)   -- the published level follows a write at once (the conductor and Gov read s.lv)
  s.lv = s.lv or {}; s.lv[c] = s.q[c] / ((s.tn and s.tn[c]) or Tc(stock, s, c))
end
function M.take(stock, t, c, v) local s = stock.towns and stock.towns[t]; if not s or not s.q[c] then return 0 end; return take(s, c, v) end
function M.spend(stock, t, c, v)   -- C1: the one spend rule: units off the store, the level refreshed at once
  local s = stock.towns and stock.towns[t]; if not s or not s.q[c] then return 0 end
  local d = take(s, c, v); if d > 0 then lv_refresh(stock, s, c) end
  return d
end
function M.made(stock, t, c, v)   -- a product made by the visible chain: into the store + into the daily credit (the model does not duplicate)
  local s = stock.towns and stock.towns[t]; if not s or not s.q[c] then return 0 end
  local r = add(stock, s, c, v); lv_refresh(stock, s, c)
  if c == "weapons" or c == "armor" then s.vis_made = s.vis_made or {}; s.vis_made[c] = (s.vis_made[c] or 0) + r end
  return r
end
function M.add(stock, t, c, v) local s = stock.towns and stock.towns[t]; if not s or not s.q[c] then return 0 end; local r = add(stock, s, c, v); lv_refresh(stock, s, c); return r end

return M
