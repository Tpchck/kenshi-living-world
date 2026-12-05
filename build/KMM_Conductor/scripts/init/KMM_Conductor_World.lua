-- KMM_Conductor_World: part of KMM_Conductor (world conductor), run by KC._BOOT in KMM_Conductor.lua
-- A part of the world conductor (KMM_Conductor.lua assembles the parts and registers events). Line 1 is ASCII: the chunk name in tests.
-- Here: the world step and world v2 (unrest, seed, ore, flows, succession, fragments, chaos), GOALS (faction goals, strongholds),
-- WS (world_step in phases under the KMM_Gov budget), LINKN (town owner change -> town variant through KMM_Native), TRIBES (cannibal tribes).
-- API for other modules (LINKN): KC.WSL.has_variant(town_sid, fid) / request(town_sid, fid, tag) / unrequest(town_sid): a town variant on request; sign `town_variant: ... acted town_variant`.
-- KC.mine_crew(fid, town_sid): miners' squad via Traces.request; sign `mine_open: ... acted mine_open`.
-- The part's code runs not at file load but in KC._BOOT() in KC._PARTS order (as a single file would),
-- once all parts are loaded - the KenshiLua file load order does not matter.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local KC = rawget(_G, "KMM_C_INT")   -- shared namespace of the conductor parts (former locals of the main chunk: KC.<name>)
if type(KC) ~= "table" then KC = { _SEG = {} }; _G.KMM_C_INT = KC end
if KC._booted then KC._SEG, KC._booted = {}, false end   -- scripts reloaded: collect the parts again
KC._SEG.World = function()
---------------------------------------------------------------------------------------------- world step
function KC.next_interval()
  local iv = KC.P.interval
  return iv.base_days - iv.jitter_days + 2 * iv.jitter_days * math.random()
end

-- T-015 L3: the world model works where the player can see it. Player position = mean of the squad's positions, read at most once per
-- game quarter-day (KC.PPOS = {x, z, day}; tests set it directly). Weight 1 outside radius and without a position.
function KC.player_xz()
  local pp = KC.PPOS
  if pp and pp.day and math.abs((KC.DAY or 0) - pp.day) < 0.25 then return pp.x, pp.z end
  local pcs = KC.player_chars and KC.player_chars()
  local sx, sz, n = 0, 0, 0
  if pcs then
    pcall(function()
      for _, pc in pairs(pcs) do
        local okx, x, z = pcall(function() return KC.xz(pc:getPosition()) end)
        if okx and x and z then sx, sz, n = sx + x, sz + z, n + 1 end
      end
    end)
  end
  if n > 0 then KC.PPOS = { x = sx / n, z = sz / n, day = KC.DAY or 0 }; return KC.PPOS.x, KC.PPOS.z end
  return nil
end
function KC.region_w(x, z, mult)   -- 1 .. mult: linear fall-off from the player's position to radius
  local R = KC.P.player_region
  if not x or not z or (R and R.enabled == false) then return 1 end
  local rad = tonumber(R and R.radius) or 60000
  local px, pz = KC.player_xz()
  if not px or rad <= 0 then return 1 end
  local d = math.sqrt((px - x) ^ 2 + (pz - z) ^ 2)
  if d >= rad then return 1 end
  return 1 + (math.max(1, mult) - 1) * (1 - d / rad)
end

-- unrest: a captured town rebels (the chance grows with unrest, distance from the capital and the number of towns, a garrison suppresses it);
-- a revolt returns the town to the former owner (if alive) or the town splits off (free, it can be captured again)
function KC.unrest_step()
  local U = KC.P.unrest or {}
  for fid, f in pairs(KC.S.F) do
    if f.alive and f.unrest then
      for t, u in pairs(f.unrest) do
        if not f.towns[t] then f.unrest[t] = nil
        else
          u.level = u.level - (U.decay or 0.02)
          if u.level <= 0 then f.unrest[t] = nil
          else
            local cap_t = KC.capital(fid)
            local d = cap_t and KC.town_dist(t, cap_t) or 0
            local garrison = math.min(0.7, f.strength / (f.strength + (U.garrison_ref or 150)))
            local p = (U.base or 0.04) * u.level * (1 + d / 100000) * (1 + KC.ncities(f) * 0.05) * (1 - garrison)
            if math.random() < p then
              f.towns[t] = nil; f.unrest[t] = nil
              KC.S.stats.revolts = (KC.S.stats.revolts or 0) + 1
              local prev = u.prev
              if prev and KC.S.F[prev] and KC.S.F[prev].alive then
                KC.S.F[prev].towns[t] = true
                KC.emit({ type = "revolt", a = prev, b = fid, town_sid = t, town_name = KC.TOWN_NAME[t] or t,
                       text = string.format("%s rose against %s and returned to %s.", KC.TOWN_NAME[t] or t, KC.the(fid), KC.the(prev)) })
              else
                KC.S.free[t] = true
                KC.S.stats.secessions = (KC.S.stats.secessions or 0) + 1
                KC.emit({ type = "revolt", b = fid, town_sid = t, town_name = KC.TOWN_NAME[t] or t,
                       text = string.format("%s threw off %s and declared itself free.", KC.TOWN_NAME[t] or t, KC.name(fid)) })
              end
            end
          end
        end
      end
    end
  end
end

---------------------------------------------------------------------------------------------- world v2 (step 1 of the offline build)
-- world seed, Ore Peak, flows (drugs, slaves, stolen goods, food), succession crisis, fragments and warlords, Chaos on crisis
function KC.rnd(a, b) return a + (b - a) * math.random() end

KC.seed_world = function(s)
  local Z = KC.P.seed or {}
  s.seed = { r = math.random(1, 999999) }
  local A = { "expansion", "enrichment", "survival", "revenge", "faith" }
  for _, fk in ipairs(KC.sorted_keys(s.F)) do   -- sorted: the draws land on the same faction every run (a hash-seeded pairs order made seeded tests differ)
    local f = s.F[fk]
    if not f.player then
      local j, w = Z.strength_jitter or 0.25, Z.wealth_jitter or 0.3
      f.strength = f.strength * KC.rnd(1 - j, 1 + j); f.strength0 = f.strength
      f.wealth = f.wealth * KC.rnd(1 - w, 1 + w); f.wealth0 = math.max(1, f.wealth)
      if not f.relic and math.random() < (Z.ambition_shuffle or 0.15) then f.ambition = A[math.random(#A)] end
      f.metal, f.scrap, f.stress, f.hunger = 0, 0, 0.6, 0
      if f.relic then f.components = KC.rnd(70, 100) end
    end
  end
  -- T-010 (13): starting relations belong to data (KMM_Behavior + vanilla, including tribes): runtime writes only changes (deltas).
  s.ore = {}
  local mf = Z.mine_flow or { 25, 60 }
  for _, t in ipairs(KC.sorted_keys(KC.CFG.town_info or {})) do
    local I = KC.CFG.town_info[t]
    local r = (I.kind == "city") and (Z.ore_city or { 2500, 6000 }) or (I.mine and (Z.ore_mine or { 3000, 8000 })) or (Z.ore_holding or { 1200, 4000 })
    local mine = I.mine or (I.kind ~= "city" and math.random() < 0.08)
    local R0 = KC.rnd(r[1], r[2])
    s.ore[t] = { R = R0, R0 = R0, mine = mine, flow = mine and KC.rnd(mf[1], mf[2]) or 0 }
  end
  s.ruins = {}
  local rs = Z.ruin_scrap or { 2000, 6000 }
  for _, st in ipairs(KC.CFG.sites or {}) do
    if st.kind == "ruins" then s.ruins[st.sid] = { scrap = KC.rnd(rs[1], rs[2]), comp = KC.rnd(10, 60) } end
  end
end

-- Ore Peak ------------------------------------------------------------------------------------------------
-- T-008 review: one place tells "the seams ran dry" (abstract draw in ore_step and the draw of a loaded town's crew, TOWN_MINED)
function KC.ore_exhaust_check(fid, t, n)
  if n.told or n.R >= 0.05 * n.R0 then return end
  n.told = true
  KC.S.stats.exhausted = (KC.S.stats.exhausted or 0) + 1
  KC.emit({ type = "mine_exhausted", a = fid, town_sid = t, town_name = KC.TOWN_NAME[t] or t,
         text = string.format("The ore seams at %s have run dry; the miners' camp stands empty.", KC.TOWN_NAME[t] or t) })
end
-- yield of a town vein per ore_step: base_yield * R0 * (R/R0)^k (the abstract draw of the owner uses the same cap)
function KC.ore_cap(n, O)
  O = O or KC.P.ore or {}
  if not (n and n.R and n.R > 0 and n.R0 and n.R0 > 0) then return 0 end
  return (O.base_yield or 0.035) * n.R0 * (n.R / n.R0) ^ (O.k or 1.5)
end
function KC.ore_step()
  local O = KC.P.ore or {}
  local k = O.k or 1.5
  local tR, tR0, ssum, sn = 0, 0, 0, 0
  local drawn = {}   -- ORE3: veins drawn from in this tick (factions); the rest slowly recover below
  for _, n in pairs(KC.S.ore) do tR = tR + n.R; tR0 = tR0 + n.R0 end
  for fid, f in pairs(KC.S.F) do
    if f.alive and not f.player then
      local dmult = (O.demand_per_strength or 0.55) * (f.relic and 0.6 or 1) * (KC.ROLE.technopriests[fid] and 0.8 or 1)
      local demand = f.strength * dmult
      local supply = 0
      for t in pairs(f.towns) do   -- mines: a flow with content; without payment they degrade
        local n = KC.S.ore[t]
        if n and n.mine and n.flow > 0.5 then
          if f.wealth >= (O.mine_upkeep or 3) then f.wealth = f.wealth - (O.mine_upkeep or 3); supply = supply + n.flow
          else n.flow = n.flow * (1 - (O.mine_decay_unpaid or 0.15)) end
        end
      end
      local sm = (f.scrap or 0) * (O.smelt_share or 0.5)   -- smelting
      f.scrap = (f.scrap or 0) - sm; supply = supply + sm
      -- ORE4 / T-008: ore the crews of a loaded town (KMM_Ore, npc_mined) took from its vein counts against need; the conductor
      -- decides how much: what the crews took beyond the owner's need goes back into the veins it came from, pro rata
      local acc, asum = {}, 0
      for t in pairs(f.towns) do
        local n = KC.S.ore[t]
        if n and (n.npc_acc or 0) > 0 then acc[t] = n.npc_acc; asum = asum + n.npc_acc; n.npc_acc = nil; drawn[t] = true end
      end
      if asum > 0 then
        local back = math.max(0, asum - math.max(0, demand - supply))
        if back > 0 then
          for t, a in pairs(acc) do local n = KC.S.ore[t]; n.R = math.min(n.R0, n.R + back * a / asum) end
        end
        supply = supply + asum - back
        KC.S.stats.town_mined_back = (KC.S.stats.town_mined_back or 0) + back
      end
      local need = demand - supply
      if need > 0 then   -- surface veins: mining by need, output ~ (R/R0)^k
        local cap, csum = {}, 0
        for t in pairs(f.towns) do
          local n = KC.S.ore[t]
          if n and n.R > 0 then local y = KC.ore_cap(n, O); cap[t] = y; csum = csum + y end
        end
        if csum > 0 then
          local take = math.min(need, csum)
          for t, y in pairs(cap) do
            local n = KC.S.ore[t]
            local d = take * y / csum
            n.R = math.max(0, n.R - d)
            if d > 0 then drawn[t] = true end
            supply = supply + d
            KC.ore_exhaust_check(fid, t, n)
          end
        end
      end
      f.metal = math.min(math.max(0, (f.metal or 0) + supply - demand), demand * 6)
      f.metal_cap = (supply + 0.1 * f.metal) / math.max(0.01, dmult) * (O.metal_cap_mult or 1.6)
      local st = demand / math.max(0.1, supply + 0.15 * f.metal) + ((KC.P.loop or {}).metal_mix or 0.25) * (f.metal_def or 0)   -- CORE: stores are mixed in
      f.stress = (f.stress or st) * 0.6 + st * 0.4
      if f.stress > 1 then
        local x = math.min(2, f.stress - 1)
        f.wealth = f.wealth - (O.stress_wealth_cost or 6) * x
        f.strength = f.strength * (1 - (O.stress_strength_cost or 0.02) * x)
      end
      if KC.ntowns(f) > 0 then ssum = ssum + f.stress; sn = sn + 1 end
      if f.stress > 1.2 and f.wealth > 200 then   -- expensive metal pays for a deep mine
        local list = {}
        for t in pairs(f.towns) do local n = KC.S.ore[t]; if n and not n.mine and not KC.is_city(t) then list[#list + 1] = t end end
        table.sort(list)
        if #list > 0 and math.random() < 0.15 then
          local t = list[math.random(#list)]
          KC.S.ore[t].mine, KC.S.ore[t].flow = true, KC.rnd(15, 35)
          f.wealth = f.wealth - 150
          KC.S.stats.mines_built = (KC.S.stats.mines_built or 0) + 1
          KC.mine_crew(fid, t)
          KC.emit({ type = "mine_opened", a = fid, town_sid = t, town_name = KC.TOWN_NAME[t] or t,
                 text = string.format("%s sank a deep mine at %s; metal is worth the risk now.", KC.name(fid), KC.TOWN_NAME[t] or t) })
        end
      end
      if f.relic then f.components = math.max(0, (f.components or 100) - ((f.mode == "mobilized") and (O.comp_wear_mobilized or 0.3) or (O.comp_wear_focused or 0.04))) end   -- Twilight of the relics
    end
  end
  KC.ore_regen(drawn, O)
  KC.S.ore_share = tR / math.max(1, tR0)
  KC.S.ore_stress = ssum / math.max(1, sn)
  KC.S.metal_price = (O.metal_price_base or 1) * KC.clamp(0.7 + 0.5 * KC.S.ore_stress + 0.8 * (1 - KC.S.ore_share), 0.6, 3)
  if not KC.S.ore_crisis and KC.S.ore_share < (O.crisis_reserve_share or 0.45) and KC.S.ore_stress > (O.crisis_stress or 1.15) then
    KC.S.ore_crisis = { since = KC.DAY, phase = "deficit" }
    KC.S.stats.ore_crisis_day = KC.DAY
    KC.emit({ type = "ore_crisis", text = "Iron grows scarce across the land: smiths reforge old blades and every caravan with metal draws raiders." })
  elseif KC.S.ore_crisis then   -- break: the elite cannot repair relics, the hungry elite starts to rob
    for fid, f in pairs(KC.S.F) do
      if f.alive and f.relic and (f.components or 100) < 30 and not f.broken_rule then
        f.broken_rule = true
        KC.S.ore_crisis.phase = "fracture"
        f.trigger_day, f.trigger_why = KC.DAY, "crisis"
        KC.emit({ type = "elite_hunger", a = fid, text = string.format("%s can no longer mend their relics; their patrols thin and grow desperate.", KC.name(fid)) })
      end
    end
  end
end

-- ORE3: a vein nobody drew from in this tick (neither factions nor the player in the last 2 ticks) slowly recovers:
-- vein_regen_per_year share of R0 per game year (0 - off). An abandoned mine "overgrows", a working one does not.
-- An exhausted vein that rose above regen_told_share can give the rumour mine_exhausted again.
function KC.ore_regen(drawn, O)
  local rg = O.vein_regen_per_year or 0
  if rg <= 0 then return end
  local td = KC.P.tick_days or 5
  local dy, busy = td / 365, 2 * td
  for t, n in pairs(KC.S.ore) do
    if not drawn[t] and n.R < n.R0 and not (n.pm_day and KC.DAY - n.pm_day < busy) then
      n.R = math.min(n.R0, n.R + n.R0 * rg * dy)
      if n.told and n.R >= (O.regen_told_share or 0.25) * n.R0 then n.told = nil end
    end
  end
end
-- ORE4: the player's ore economy for readers (Econ raids, Traces base, Nemesis worth): a KMM_Ore S.base.ore summary with decay
-- over time (KMM_Ore recent_days = 10): an abandoned mine stops being a lure by itself. nil - no ore.
-- value - addition to the base value (B.value), cats - to the price of the player's items (Nemesis worth), in the same units as their formulas.
function KC.BASE_ORE()
  local B = KC.S and KC.S.base
  local O = B and B.ore
  if type(O) ~= "table" or not O.day then return nil end
  local W = (KC.P.ore or {}).worth or {}
  local day = KC.game_day and KC.game_day() or nil
  day = math.max(tonumber(day) or 0, KC.DAY or 0, KC.S.last_day or 0)
  local k = math.exp(-math.max(0, day - O.day) / (W.recent_days or 10))
  local recent = (O.recent or 0) * k
  local auto = (day - O.day <= (W.auto_days or 10)) and (O.auto or 0) or 0
  if recent < 0.5 and auto == 0 then return nil end
  return { recent = recent, auto = auto, x = O.x, z = O.z, active = O.active or 0,
           value = recent / (W.value_div or 4) + (W.value_auto or 10) * auto,
           cats = (recent / (W.value_div or 4) + (W.value_auto or 10) * auto) * (W.cats_mult or 25) }
end
-- ORE4: the "ore" raid motive (Econ raid_base): the faction is starving for metal, the player's mine works and is within reach.
-- -> { w = weight, x, z } | nil. Weight = raid.weight * min(2, recent / raid.recent_norm).
function KC.ore_motive(fid, f, fx, fz)
  local RO = (KC.P.ore or {}).raid or {}
  if RO.enabled == false or not (f and fx and fz) then return nil end
  if (f.stress or 0) <= ((KC.P.player_base or {}).need_stress or 1.2) then return nil end
  local O = KC.BASE_ORE()
  if not (O and O.x and O.z and O.recent >= (RO.min_recent or 6)) then return nil end
  if math.sqrt((fx - O.x) ^ 2 + (fz - O.z) ^ 2) > KC.P.bus.radius * 1.5 then return nil end
  return { w = (RO.weight or 1) * math.min(2, O.recent / (RO.recent_norm or 24)), x = O.x, z = O.z }
end
function KC.REGION_ORE(x, z)   -- share of the remaining veins around a point (0..1), for the starting reserve of the player's new nodes
  local r, r0 = 0, 0
  for t, I in pairs(KC.CFG.town_info or {}) do
    if I.x and KC.S.ore[t] and (I.x - x) ^ 2 + (I.z - z) ^ 2 <= 60000 ^ 2 then r, r0 = r + KC.S.ore[t].R, r0 + KC.S.ore[t].R0 end
  end
  if r0 <= 0 then return KC.S.ore_share or 1 end
  return r / r0
end
function KC.TIER_SHIFT(fid)   -- gear tier shift: wealth +- rust from metal hunger
  local f = KC.S and KC.S.F[fid]
  if not f then return 0 end
  local sh = KC.wealth_shift(fid)
  if (f.stress or 0) > 1.4 then sh = sh - 1 end
  if f.relic and (f.components or 100) < 30 then sh = sh - 1 end
  sh = sh + math.min(0, f.gear_shift or 0)   -- stores without armour/weapons: patrols in rust
  return KC.clamp(sh, -2, 1)
end

-- flows ---------------------------------------------------------------------------------------------------
function KC.flows_step()
  local FL = KC.P.flows or {}
  for fid in pairs(KC.ROLE.drugs) do
    local f = KC.S.F[fid]
    if f and f.alive then
      f.wealth = f.wealth + (FL.drugs_income or 5)
      for b in pairs(KC.ROLE.drug_ban) do   -- who hunts dope cargoes; the law of goods is the trade culture (KMM_Stock)
        if KC.S.F[b] and KC.S.F[b].alive and KC.rel(b, fid) < 0 and math.random() < (FL.bust_chance or 0.08) then
          local loss = f.wealth * 0.1
          f.wealth = f.wealth - loss; KC.S.F[b].wealth = KC.S.F[b].wealth + loss * 0.5
          KC.S.stats.busts = (KC.S.stats.busts or 0) + 1
          KC.emit({ type = "drug_bust", a = b, b = fid, text = string.format("%s seized a smugglers' dope cargo belonging to %s.", KC.name(b), KC.the(fid)) })
        end
      end
    end
  end
  local smult = KC.CFG.throes and 1.3 or 1   -- Throes of Obedience: slavery is deeper, the flow is worth more
  local demand = {}   -- Tempo's slave demand marks (slaves of a slaver lost to hunger; only written while Tempo slave_caravan is on); key is the owner fid or its visible name
  do local ok, d = pcall(function() local T = rawget(_G, "KMM_Tempo"); return T and T.slave_demand and T.slave_demand() end); if ok and type(d) == "table" then demand = d end end
  for fid in pairs(KC.ROLE.slavers) do
    local f = KC.S.F[fid]
    if f and f.alive then
      local market = false
      for m in pairs(KC.ROLE.slave_markets) do if KC.S.F[m] and KC.S.F[m].alive and KC.rel(m, fid) >= 0 then market = true end end
      f.wealth = f.wealth + (FL.slaves_income or 6) * smult * (market and 1 or 0.4)
      local mark = demand[fid] or demand[KC.name(fid)]
      local dm = mark and (1 + (FL.slave_demand_mult or 0.5) * math.min(1, (mark.n or 0) / 10)) or 1   -- up to x1.5 on a fresh mark of 10 slaves
      if math.random() < (FL.slave_raid_chance or 0.1) * dm then
        local c = {}
        for _, o in ipairs(KC.near(fid, KC.P.bus.radius)) do if not KC.S.F[o].relic and not KC.S.F[o].player and KC.power(o) < KC.power(fid) and KC.rel(fid, o) < 20 then c[#c + 1] = o end end
        table.sort(c)
        if #c > 0 then
          local o = c[math.random(#c)]
          KC.S.F[o].strength = KC.S.F[o].strength * 0.97; f.wealth = f.wealth + 15 * smult; KC.add_rel(fid, o, -4)
          KC.S.stats.slave_raids = (KC.S.stats.slave_raids or 0) + 1
          KC.emit({ type = "slave_raid", a = fid, b = o, text = string.format("%s hunters dragged off people of %s in chains.", KC.name(fid), KC.the(o)) })
        end
      end
      for a in pairs(KC.ROLE.anti_slavers) do
        if KC.S.F[a] and KC.S.F[a].alive and math.random() < 0.05 then
          f.wealth = f.wealth * 0.95; KC.S.F[a].strength = KC.S.F[a].strength + 2
          KC.S.stats.freed = (KC.S.stats.freed or 0) + 1
          KC.emit({ type = "slaves_freed", a = a, b = fid, text = string.format("%s struck a slave column of %s and set the captives free.", KC.name(a), KC.the(fid)) })
        end
      end
    end
  end
  local V = KC.CFG.vassals   -- VASSALS: black markets - bandits sell through a neutral hub, large factions buy without a treaty
  for _ = 1, (V and V.markets and #V.markets > 0) and (FL.market_tries or 3) or 0 do if math.random() < (FL.market_chance or 0.5) then
    local m = V.markets[math.random(#V.markets)]
    local own = KC.owner_of(m.town) or m.owner
    local g = m.goods[math.random(#m.goods)]
    local forb = {}
    for _, x in ipairs((V.market.buyer_forbidden or {})[g] or {}) do forb[x] = true end
    local function ok(x) return KC.S.F[x] and KC.S.F[x].alive and not KC.S.F[x].player and (x == own or KC.rel(x, own) >= -20) end
    local sl, bu = {}, {}
    local turf = (g == "drugs") and KC.TF and KC.TF.seller(m.town) or nil
    for _, x in ipairs((not turf and (V.market.sellers or {})[g]) or {}) do if ok(x) then sl[#sl + 1] = x end end
    if turf and turf ~= "war" then sl[1] = turf end
    for _, x in ipairs((V.market.buyers or {})[g] or {}) do if ok(x) and not forb[x] then bu[#bu + 1] = x end end
    if #sl > 0 and #bu > 0 then
      local a = sl[math.random(#sl)]
      local c = {}
      for _, x in ipairs(bu) do if x ~= a and not KC.GL.banned(a, x) then c[#c + 1] = x end end
      if #c > 0 then
        local b = c[math.random(#c)]
        local price = (g == "slaves" and 40 or 25) * smult
        KC.S.F[a].wealth = KC.S.F[a].wealth + price
        KC.S.F[b].wealth = math.max(0, KC.S.F[b].wealth - price * 1.1)
        if KC.S.F[own] then KC.S.F[own].wealth = KC.S.F[own].wealth + price * 0.2 end
        if g == "slaves" then KC.S.F[b].strength = KC.S.F[b].strength * 1.005 end   -- hands in the mines and fields
        KC.S.stats.market_deals = (KC.S.stats.market_deals or 0) + 1
        local tn = KC.TOWN_NAME[m.town] or m.name
        local txt = ({ slaves = "%s brought captives in chains to %s; buyers of %s took the lot.",
                       drugs = "%s moved a load of dope through %s; %s merchants bought it quietly.",
                       stolen = "%s fenced stolen goods at %s; agents of %s paid without questions." })[g] or "%s traded at %s with %s."
        KC.emit({ type = "black_market", a = a, b = b, town_sid = m.town, town_name = tn, goods = g, owner = own,
               text = string.format(txt, KC.name(a), tn, KC.name(b)) })
      end
    end
  end end
  for fid in pairs(KC.ROLE.thieves) do   -- stolen goods: thieves -> buyers
    local f = KC.S.F[fid]
    if f and f.alive and math.random() < (FL.theft_chance or 0.25) then
      local best, bw = nil, 150
      for _, o in ipairs(KC.near(fid, KC.P.bus.radius * 1.5)) do
        if not KC.S.F[o].player and not KC.S.F[o].relic and KC.S.F[o].wealth > bw then best, bw = o, KC.S.F[o].wealth end
      end
      if best then
        local take = KC.S.F[best].wealth * (FL.stolen_take or 0.03)
        KC.S.F[best].wealth = KC.S.F[best].wealth - take
        local fence
        for x in pairs(KC.ROLE.fences) do if x ~= fid and KC.S.F[x] and KC.S.F[x].alive then fence = x end end
        local cut = fence and take * (FL.fence_cut or 0.3) or 0
        f.wealth = f.wealth + take - cut
        if fence then KC.S.F[fence].wealth = KC.S.F[fence].wealth + cut end
        KC.S.stats.thefts = (KC.S.stats.thefts or 0) + 1
        if take > 25 then
          KC.emit({ type = "theft", a = fid, b = best, text = string.format("Thieves of %s emptied storehouses of %s%s.", KC.the(fid), KC.the(best),
            fence and (" and sold the goods through " .. KC.name(fence)) or "") })
        end
      end
    end
  end
  for fid, f in pairs(KC.S.F) do   -- food: villages feed, towns eat; trade treaties bring supplies
    if f.alive and not f.player and KC.ntowns(f) > 0 then
      local prod, cons = 0, 0
      for t in pairs(f.towns) do
        if KC.is_city(t) then cons = cons + (FL.food_per_city or 2); prod = prod + (FL.city_self_food or 1)
        else local I = KC.CFG.town_info[t]; prod = prod + ((I and I.type == 3) and (FL.food_per_village or 3) or (FL.food_per_holding or 1.2)) end
      end
      prod = prod + 0.6 * #KC.allies_of(fid, { trade = true }) + (f.wealth > 400 and 2 or 0)
      -- one food number: the store deficit Stock keeps (f.food_def, same stores Tempo meals and refugees read); the city/village count is a weight only
      -- (loop.food_mix = store share) and the whole answer while a faction has no store reading (f.lvl nil)
      local struct = (cons - prod) / math.max(1, cons)
      local mix = f.lvl and ((KC.P.loop or {}).food_mix or 1) or 0
      local h = KC.clamp((1 - mix) * struct + mix * (f.food_def or 0), 0, 1)
      f.hunger = (f.hunger or 0) * 0.5 + h * 0.5
      if f.hunger > (FL.famine_level or 0.45) then
        local onset = not f.famine
        if not f.famine then
          f.famine = true
          KC.S.stats.famines = (KC.S.stats.famines or 0) + 1
          local c = KC.capital(fid)
          KC.emit({ type = "famine", a = fid, town_sid = c, town_name = c and (KC.TOWN_NAME[c] or c) or nil,
                 text = string.format("Hunger stalks %s: bread lines at %s, families leaving on the roads.", KC.name(fid), c and (KC.TOWN_NAME[c] or c) or "their towns") })
        end
        f.unrest = f.unrest or {}
        for t in pairs(f.towns) do
          if KC.is_city(t) and (onset or math.random() < 0.1) then
            local u = f.unrest[t] or { level = 0 }
            u.level = math.min(1.0, u.level + (onset and (FL.famine_unrest or 0.25) or 0.05) * f.hunger)
            f.unrest[t] = u
          end
        end
      elseif f.hunger < 0.15 then f.famine = false end
    end
  end
end

-- succession, fragments, warlords ----------------------------------------------------------------------------
-- key: the fallen leader (docs/decisions/0015): the same fall told twice (KMM_Nemesis and KMM_GangFate) is one blow
-- C4 (docs/modules/runtime/gangfate.md "C4 merge"): a faction with a KMM_GangFate record has its succession started by GangFate alone
-- (keyed by its own leader sid); the conductor's own leader events skip it, so one fall is never booked twice under two keys
function KC.fate_owns(fid, sid)
  local G = rawget(_G, "KMM_GangFate")
  if type(G) ~= "table" or type(G.owns_leader) ~= "function" then return false end
  local ok, r = pcall(G.owns_leader, fid, sid)
  return ok and r == true
end
KC.start_succession = function(fid, why, key)
  local f = KC.S.F[fid]
  if not (f and f.alive) or f.player then return end
  local SC = KC.P.succession or {}
  if f.succession then
    f.succession.keys = f.succession.keys or {}
    if key and f.succession.keys[key] then return end
    if key then f.succession.keys[key] = true end
    f.succession.severity = math.min(3, f.succession.severity + 1); return
  end
  local d = SC.days or { 45, 120 }
  f.succession = { until_day = KC.DAY + KC.rnd(d[1], d[2]), severity = 1, why = why, s0 = f.strength, keys = key and { [key] = true } or {} }   -- s0: the strength the crisis ends at (docs/decisions/0015); until_day is only the cap
  f.strength = f.strength * (1 - (SC.strength_cost or 0.15))
  KC.S.stats.successions = (KC.S.stats.successions or 0) + 1
  KC.emit({ type = "succession_crisis", a = fid, text = string.format("%s %s torn by a struggle for succession (%s).", KC.name(fid), KC.verb(fid, "is", "are"), why) })
end

-- turf (docs/decisions/0013 stage 8) -----------------------------------------------------------------------
-- Who holds a hashish market and who fights for it. Data: turf.json (tools/streams/turf.py): contenders, the market town,
-- the reserved world states that open the holder's runners and the war crews. Owners elsewhere: the fight is the
-- conductor's raid (KC.act), the town's supply and price are KMM_Stock's (it reads KC.S.turf and hears turf_war /
-- turf_won), a gang's fate is KMM_GangFate's. One war in the world at a time; one clash per world step.
KC.TF = KC.TF or {}
KC.TF.GAP_S = 20   -- real seconds between checks of the reserved states (a load clears every plugin override)
function KC.TF.data()
  if KC.TF.D == nil then
    local d = KC.load_json("turf.json", KMM_ROOT and KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/turf.json") or nil)
    KC.TF.D = (type(d) == "table" and d.enabled and type(d.markets) == "table" and type(d.params) == "table") and d or false
  end
  return KC.TF.D or nil
end
function KC.TF.slot()
  local S = KC.S
  if not S then return nil end
  if type(S.turf) ~= "table" then S.turf = { v = 1, m = {} } end
  S.turf.m = S.turf.m or {}
  return S.turf
end
function KC.TF.alive(fid)
  local f = KC.S.F[fid]
  if not (f and f.alive) then return false end
  local G = rawget(_G, "KMM_GangFate")
  if type(G) == "table" and type(G.gone) == "function" then
    local ok, v = pcall(G.gone, fid)
    if ok and v == true then return false end
  end
  return true
end
function KC.TF.fit(fid) return KC.TF.alive(fid) and not KC.gang_quiet(fid) end   -- a gang without a chief fights nobody
local function tf_has(m, fid)
  for _, g in ipairs(m.gangs) do if g.faction == fid then return true end end
  return false
end
local function tf_heir(m, but)   -- the strongest contender that can still stand there
  local best, bp
  for _, g in ipairs(m.gangs) do
    local fid = g.faction
    if fid ~= but and KC.TF.fit(fid) and (not bp or KC.power(fid) > bp) then best, bp = fid, KC.power(fid) end
  end
  return best
end
local function tf_news(ty, m, a, b, text, days)
  KC.emit({ type = ty, a = a, b = b, town_sid = m.town, town_name = m.name, market = m.key, days = days, text = text })
end

-- the end of a war: the loser pays from its purse and loses people; the market is the winner's
function KC.TF.finish(m, r, winner, P, why)
  local W = r.war
  local loser = (winner == W.a) and W.b or W.a
  local lf, wf = KC.S.F[loser], KC.S.F[winner]
  if why ~= "stalemate" and lf and wf then
    local take = math.max(0, lf.wealth or 0) * (P.spoils or 0.25)
    lf.wealth, wf.wealth = (lf.wealth or 0) - take, (wf.wealth or 0) + take
    lf.strength = (lf.strength or 0) * (P.beaten_strength or 0.95)
  end
  r.holder, r.war, r.quiet_until = winner, nil, KC.DAY + (P.market_gap_days or 40)
  KC.S.turf.next_war = KC.DAY + (P.world_gap_days or 20)
  KC.gstat("turf_wars_ended")
  local text
  if why == "stalemate" then text = string.format("The fight over the dope trade of %s burned out; %s still sell there.", m.name, KC.name(winner))
  elseif winner == W.a then text = string.format("%s drove %s out of the dope trade of %s.", KC.name(winner), KC.the(loser), m.name)
  else text = string.format("%s kept the dope trade of %s; %s gave up the road.", KC.name(winner), m.name, KC.the(loser)) end
  tf_news("turf_won", m, winner, loser, text)
end

-- one clash of a war: the conductor's own raid decides it (strength, loot, the raided hub's stores through KMM_Stock)
function KC.TF.clash(m, r, P)
  local W = r.war
  W.n = (W.n or 0) + 1
  local att, def = W.a, W.b
  if W.n % 2 == 0 then att, def = W.b, W.a end   -- the beaten side comes back at the other's loads
  local before = KC.rel(att, def)
  KC.last_raid = nil
  KC.act(att, "raid", def)
  local floor = P.rel_floor or -20   -- town neighbours: a trade war never turns the two factions into open enemies
  if before >= floor and KC.rel(att, def) < floor then KC.set_rel(att, def, floor) end
  local res = KC.last_raid
  if not (res and res.a == att and res.b == def) then return end
  local won = res.won and att or def
  if won == W.a then W.wa = (W.wa or 0) + 1 else W.wb = (W.wb or 0) + 1 end
  KC.gstat("turf_clashes")
  if (W.wa or 0) >= (P.wins_needed or 2) then KC.TF.finish(m, r, W.a, P)
  elseif (W.wb or 0) >= (P.wins_needed or 2) then KC.TF.finish(m, r, W.b, P) end
end

-- who may challenge a holder, and how much he wants to
function KC.TF.challengers(m, r, P)
  local out = {}
  local h = r.holder
  if not (h and KC.TF.alive(h)) then return out end
  for _, g in ipairs(m.gangs) do
    local c = g.faction
    if c ~= h and KC.TF.fit(c) and KC.rel(c, h) < (P.ally_rel or 50) and not KC.cohab_peace(c, h, "turf") then
      local ratio = KC.power(c) / math.max(1, KC.power(h))
      if ratio >= (P.min_power_ratio or 0.6) then
        local f = KC.S.F[c]
        local need = ((f.hunger or 0) > 0.2 or (f.wealth or 0) < (f.wealth0 or 0)) and 1 or 0
        local w = math.min(2, ratio) * (1 + need) * (KC.gang_quiet(h) and 2 or 1)
        out[#out + 1] = { m = m, r = r, c = c, w = w }
      end
    end
  end
  return out
end

function KC.TF.step_impl()
  local D, T = KC.TF.data(), KC.TF.slot()
  if not (D and T) then return end
  local P = D.params
  local running = false
  for _, m in ipairs(D.markets) do
    local r = T.m[m.key]
    if not r then
      r = { town = m.town, holder = KC.TF.alive(m.holder) and m.holder or tf_heir(m) }
      T.m[m.key] = r
    end
    r.town = m.town
    if r.war then
      local W = r.war
      local fa, fb = KC.TF.fit(W.a) and tf_has(m, W.a), KC.TF.fit(W.b) and tf_has(m, W.b)
      if fa and fb then
        running = true
        if KC.DAY - W.since > (P.max_war_days or 30) then KC.TF.finish(m, r, W.b, P, "stalemate")
        else KC.TF.clash(m, r, P) end
      elseif fa or fb then
        KC.TF.finish(m, r, fa and W.a or W.b, P)
      else
        r.war = nil
      end
    end
    if not r.war and not (r.holder and KC.TF.alive(r.holder)) then   -- the seller is gone: the trade does not stay empty
      local old, heir = r.holder, tf_heir(m, r.holder)
      r.holder = heir
      if heir and old then
        tf_news("turf_won", m, heir, old, string.format("%s took over the dope trade of %s; nobody was left to stop them.", KC.name(heir), m.name))
      end
    end
  end
  for _, m in ipairs(D.markets) do running = running or (T.m[m.key].war ~= nil) end
  if running or KC.DAY < (P.first_day or 10) or KC.DAY < (T.next_war or 0) then return end
  local pool, total = {}, 0
  for _, m in ipairs(D.markets) do
    local r = T.m[m.key]
    if KC.DAY >= (r.quiet_until or 0) then
      for _, e in ipairs(KC.TF.challengers(m, r, P)) do pool[#pool + 1] = e; total = total + e.w end
    end
  end
  if total <= 0 or math.random() >= (P.war_chance or 0.35) then return end
  local at, pick = math.random() * total, pool[#pool]
  for _, e in ipairs(pool) do at = at - e.w; if at <= 0 then pick = e; break end end
  -- the first clash waits for the next world step: the crews walk the road first
  pick.r.war = { a = pick.c, b = pick.r.holder, since = KC.DAY, n = 0, wa = 0, wb = 0 }
  KC.gstat("turf_wars")
  tf_news("turf_war", pick.m, pick.c, pick.r.holder, string.format("%s moved on the dope trade of %s, held by %s. Crews are out on the roads and little gets through.",
          KC.name(pick.c), pick.m.name, KC.the(pick.r.holder)), P.short_days or 12)
end

-- reserved states ask the plugin for exactly what the records say; only own sids of turf.json, only on a difference
function KC.TF.sync()
  local D, T = KC.TF.data(), KC.TF.slot()
  local n = rawget(_G, "KMM_Native")
  if not (D and T and type(n) == "table" and n.ws_set and n.ws_get) then return 0 end
  local changed = 0
  for _, m in ipairs(D.markets) do
    local r = T.m[m.key]
    local W = r and r.war
    for _, g in ipairs(m.gangs) do
      local fid = g.faction
      local on = r ~= nil and KC.TF.fit(fid)
      local want = { [g.holds] = (on and not W and r.holder == fid) or false,
                     [g.fights] = (on and W ~= nil and (W.a == fid or W.b == fid)) or false }
      for _, sid in ipairs({ g.holds, g.fights }) do
        local okg, cur = pcall(n.ws_get, sid)
        if not okg then cur = nil end
        if (cur == true) ~= want[sid] then
          local oks, set = pcall(n.ws_set, sid, want[sid])
          if oks and set then changed = changed + 1
          elseif not KC.TF.refused then KC.TF.refused = true; KC.dlog("turf: ws_set refused for " .. sid .. " (no plugin or no hook): turf squads stay off") end
        end
      end
    end
  end
  if changed > 0 then KC.dlog("turf: " .. changed .. " world state(s) set") end
  return changed
end
function KC.TF.step()
  KC.xsafe("turf_step", KC.TF.step_impl)
  KC.xsafe("turf_sync", KC.TF.sync)
end
function KC.TF.tick()
  local now = os.time()
  if KC.TF.last and now - KC.TF.last < KC.TF.GAP_S then return end
  KC.TF.last = now
  KC.xsafe("turf_sync", KC.TF.sync)
end
-- a black market that is turf: nobody gets hashish through during a war ("war"), else only the holder sells it
function KC.TF.seller(town)
  local D, T = KC.TF.data(), KC.S and KC.S.turf
  if not (D and T and T.m) then return nil end
  for _, m in ipairs(D.markets) do
    if m.town == town then
      local r = T.m[m.key]
      if not r then return nil end
      if r.war then return "war" end
      if r.holder and KC.TF.alive(r.holder) then return r.holder end
      return nil
    end
  end
  return nil
end
-- who takes money in a turf town (one record with the outlaw racket, KMM_Outlaws): the holder that can still collect.
-- -> fid | nil, why: "war" (contested, nobody collects), "headless" (a gang without a chief collects nothing), "none"
-- (no holder), "not turf" (no market of the data in this town). The fate of the gang decides through KC.TF.alive / gang_quiet.
function KC.TF.taker(town)
  local h = KC.TF.seller(town)
  if h == nil then
    local D = KC.TF.data()
    if D then for _, m in ipairs(D.markets) do if m.town == town then return nil, "none" end end end
    return nil, "not turf"
  end
  if h == "war" then return nil, "war" end
  if KC.gang_quiet(h) then return nil, "headless" end
  return h
end
-- every market that has a collecting holder now: { { town = sid, fid = holder, name = market name }, ... }
function KC.TF.takers()
  local out, D = {}, KC.TF.data()
  if not D then return out end
  for _, m in ipairs(D.markets) do
    local fid = KC.TF.taker(m.town)
    if fid then out[#out + 1] = { town = m.town, fid = fid, name = m.name } end
  end
  return out
end
-- the holder's reach: money from every world step it keeps a market open
function KC.TF.income()
  local D, T = KC.TF.data(), KC.S and KC.S.turf
  if not (D and T and T.m) then return end
  for _, m in ipairs(D.markets) do
    local r = T.m[m.key]
    local f = r and not r.war and r.holder and KC.TF.alive(r.holder) and KC.S.F[r.holder]
    if f then f.wealth = (f.wealth or 0) + (D.params.holder_income or 8) end
  end
end

-- base pact (docs/ideas/synthesis.md answer 4) -------------------------------------------------------------------
-- A power's named leaders sell a quiet season (conversation of tools/streams/base_raids.py: the paying line takes the cats and
-- runs scripts/dialogue/kmm_pact_<key>.lua -> KMM_Conductor.pact_sign). The record is S.pact.p[key] = { since, until, paid };
-- the reserved state "KMM pact: <power>" is true while it lives, and every territorial hostile campaign of that power needs it
-- at 0, so the power's raids on the base stay off for the term. It ends on the term, or when the power's own fate says it is
-- broken (KMM_GangFate: no chief, no chain of command) or gone. The cats are never given back. Counters: S.pact.n, read by KMM_Gov.
-- Player base only: the gated campaigns are the ones that reach a player's buildings (NPC bases are not touched by this).
KC.PACT = KC.PACT or {}
function KC.PACT.data()
  if KC.PACT.D == nil then
    local d = KC.load_json("base_raids.json", KMM_ROOT and KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/base_raids.json") or nil)
    KC.PACT.D = (type(d) == "table" and d.enabled and type(d.pact) == "table") and d or false
  end
  return KC.PACT.D or nil
end
function KC.PACT.slot()
  local S = KC.S
  if not S then return nil end
  if type(S.pact) ~= "table" then S.pact = { v = 1, p = {}, n = {} } end
  S.pact.p, S.pact.n = S.pact.p or {}, S.pact.n or {}
  return S.pact
end
local function pact_day() return math.max(KC.DAY or 0, (KC.S and KC.S.last_day) or 0) end
local function pact_count(P, k) P.n[k] = (P.n[k] or 0) + 1 end
local function pact_gov(fn, ...) local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g[fn]) == "function" then pcall(g[fn], "pact", ...) end end
function KC.PACT.row(key)
  local D = KC.PACT.data()
  for _, r in ipairs(D and D.pact or {}) do if r.key == key then return r end end
end
-- why the power cannot keep a pact: gone (dead or vanished in the model) or broken (its own fate left it no chain of command)
function KC.PACT.broken(fid)
  local f = KC.S and KC.S.F[fid]
  if not (f and f.alive) then return "gone" end
  local G = rawget(_G, "KMM_GangFate")
  if type(G) == "table" then
    if type(G.gone) == "function" then local ok, v = pcall(G.gone, fid); if ok and v == true then return "gone" end end
    if type(G.quiet) == "function" then local ok, v = pcall(G.quiet, fid); if ok and v == true then return "broken" end end
  end
  return nil
end
-- one reader: true while a paid pact of this power runs (the same test as the reserved state), or while the shared pause after the
-- faction's last payment runs (ADR 0016 item 20, docs/ideas/demand-ladder.md: base_raids.json ladder.pause_days, the day kept by
-- KC.PAY.credit in S.paid). Model raids of a held faction stay off (CA.base_try, the planner) and a pact
-- power's state is set (KC.PACT.sync); vanilla tax, tribute and prayer visits are never gated by the pact.
function KC.PACT.held(fid)
  local D, S = KC.PACT.data(), KC.S   -- read only: no slot is made by a question
  if not (D and S and fid) then return false end
  local P, day = S.pact, pact_day()
  if type(P) == "table" and type(P.p) == "table" then
    for _, row in ipairs(D.pact) do
      if row.faction == fid then
        local r = P.p[row.key]
        if r ~= nil and (r["until"] or 0) >= day and KC.PACT.broken(fid) == nil then return true, "pact" end
      end
    end
  end
  local L, pd = D.ladder, type(S.paid) == "table" and S.paid[fid]
  if type(L) == "table" and L.enabled and type(pd) == "table" and day - (tonumber(pd.d) or -1e9) < (tonumber(L.pause_days) or 0)
     and KC.PACT.broken(fid) == nil then return true, "pause" end
  return false
end
function KC.PACT.skip(what)
  local st = KC.S and KC.S.stats
  if st then st[what] = (st[what] or 0) + 1 end
end
-- the paying line was said: a term starts, or the running one is lengthened by a term
-- ECONOMY MAP 3: cats the player pays a power arm it: its model wealth grows by cats / pay_wealth_div (params utility; 100 puts a 3,000-cat
-- pact at 30, against trade_gain 12 and recruit_cost 20), so wealth_shift lifts its gear tier, elite gate and recruits. The cats are
-- known only to the line that took them (a dialogue script: "run lua script" is unproven in game; first-call probe below).
KC.PAY = KC.PAY or {}
function KC.PAY.credit(fid, cats, what, kind)
  local f = KC.S and KC.S.F[fid]
  local k = (KC.P and KC.P.utility and KC.P.utility.pay_wealth_div) or 100
  cats = tonumber(cats) or 0
  if not (f and f.alive and cats > 0 and k > 0) then return false end
  local before = KC.wealth_shift(fid)
  f.wealth = f.wealth + cats / k
  local S = KC.S
  S.stats = S.stats or {}
  S.stats.pay_cats = (S.stats.pay_cats or 0) + cats
  S.stats.pay_n = (S.stats.pay_n or 0) + 1
  local okd, PD = pcall(KC.PACT.data)
  local LDm = okd and PD and PD.ladder
  local minc = tonumber(type(LDm) == "table" and LDm.pause_min_cats) or 0   -- a small gift or toll lifts wealth but buys no shared pause
  if kind ~= "debt" and cats >= minc then   -- a repayment of a debt starts no pause: the debt collectors of that lender stay free to collect what is left
    S.paid = type(S.paid) == "table" and S.paid or {}   -- the day of the last payment per faction: the shared pause (KC.PACT.held)
    S.paid[fid] = { d = pact_day(), c = cats, w = tostring(what) }
  end
  KC.dlog(string.format("pay: %s took %d cats (%s) -> wealth +%.1f (shift %d -> %d)", tostring(fid), cats, tostring(what), cats / k, before, KC.wealth_shift(fid)))
  return true
end
-- the entry of a dialogue script (scripts/dialogue/kmm_pay_*.lua, written by tools/streams/payscript.py): kind "pact" signs the pact and
-- credits its power, kind "faction" credits the faction sid in key. First call: a PAY PROBE line in the debug log, whatever the result.
function KC.PAY.script(kind, key, cats)
  if not KC.PAY.probed then KC.PAY.probed = true; KC.dlog(string.format("PAY PROBE: first dialogue script call %s %s %s", tostring(kind), tostring(key), tostring(cats))) end
  if kind == "pact" then
    local ok = KC.PACT.sign(tostring(key), cats)
    return ok
  elseif kind == "faction" then
    return KC.PAY.credit(tostring(key), cats, "script")
  elseif kind == "debt" then
    return KC.PAY.credit(tostring(key), cats, "debt", "debt")
  end
  return false
end
function KC.PACT.sign(key, cats)
  local P, row = KC.PACT.slot(), KC.PACT.row(key)
  if not (P and row and tonumber(row.days)) then return false, "no such offer" end
  pact_gov("tried")
  local day, why = pact_day(), KC.PACT.broken(row.faction)
  if why then
    pact_count(P, "void"); pact_gov("why", "paid to a " .. why .. " power", key)
    KC.dlog("pact: " .. key .. " paid to a " .. why .. " power; nothing starts")
    return false, why
  end
  cats = tonumber(cats) or tonumber(row.price) or 0
  local cur = P.p[key]
  local from = (cur and (cur["until"] or 0) > day) and cur["until"] or day
  P.p[key] = { since = cur and cur.since or day, ["until"] = from + row.days, paid = ((cur and cur.paid) or 0) + cats }
  pact_count(P, cur and "extended" or "signed")
  pact_gov("did")
  KC.emit({ type = "pact_signed", a = row.faction, text = string.format("%s took a purse for a quiet season: its raiders keep off a base for %d days.", KC.the(row.faction), row.days) })
  KC.dlog(string.format("pact: %s %s until day %d (%d cats)", key, cur and "lengthened" or "signed", math.floor(P.p[key]["until"]), cats))
  KC.PAY.credit(row.faction, cats, "pact " .. key)
  KC.xsafe("pact_sync", KC.PACT.sync)
  return true
end
-- a world step: terms that ran out and powers that broke end their pact
function KC.PACT.step()
  local P = KC.PACT.slot()
  if not (P and KC.PACT.data()) then return end
  local day = pact_day()
  local keys = {}
  for key in pairs(P.p) do keys[#keys + 1] = key end
  table.sort(keys)
  for _, key in ipairs(keys) do
    local r, row = P.p[key], KC.PACT.row(key)
    local why = row and KC.PACT.broken(row.faction)
    if not row or why then
      P.p[key] = nil; pact_count(P, "broken")
      KC.dlog("pact: " .. key .. " ended, the power is " .. tostring(why or "unknown"))
    elseif (r["until"] or 0) < day then
      P.p[key] = nil; pact_count(P, "expired")
      KC.emit({ type = "pact_ended", a = row.faction, text = string.format("The quiet season bought from %s is over; its raiders are free to come again.", KC.the(row.faction)) })
    end
  end
  KC.xsafe("pact_sync", KC.PACT.sync)
end
-- the reserved states ask the plugin for exactly what the records say; only own sids of base_raids.json and turf.json `pause`, only on a difference
function KC.PACT.sync()
  local D, P = KC.PACT.data(), KC.PACT.slot()
  local n = rawget(_G, "KMM_Native")
  if not (D and P and type(n) == "table" and n.ws_set and n.ws_get) then return 0 end
  local changed = 0
  local rows = {}
  for _, row in ipairs(D.pact) do rows[#rows + 1] = row end
  local TD = KC.TF.data and KC.TF.data()   -- item 20: the turf gangs' "KMM pause: <gang>" states (toll and Blackshifter debt lines wait on them)
  for _, row in ipairs((TD and type(TD.pause) == "table") and TD.pause or {}) do
    if row.faction and row.state then rows[#rows + 1] = { key = "pause " .. tostring(row.name), faction = row.faction, state = row.state } end
  end
  for _, row in ipairs(rows) do
    local want = KC.PACT.held(row.faction) == true   -- the pact term or the shared pause after a payment (item 20)
    local okg, cur = pcall(n.ws_get, row.state)
    if not okg then cur = nil end
    if (cur == true) ~= want then
      local oks, set = pcall(n.ws_set, row.state, want)
      if not KC.PACT.first then KC.PACT.first = true; KC.dlog(string.format("pact: first ws_set %s -> %s: %s %s", row.state, tostring(want), tostring(oks), tostring(set))) end
      if oks and set then changed = changed + 1; pact_count(P, "set")
      else
        pact_count(P, "refused"); pact_gov("why", "ws_set refused", row.key, row.state)
      end
    end
  end
  return changed
end
function KC.PACT.tick()
  local now = os.time()
  if KC.PACT.last and now - KC.PACT.last < KC.TF.GAP_S then return end
  KC.PACT.last = now
  KC.xsafe("pact_sync", KC.PACT.sync)
end

-- docs/decisions/0015: a faction whose own fate is fallen (no chief) or vanished is never woken as a splinter (KMM_GangFate decides)
function KC.splinter_ok(sid)
  local G = rawget(_G, "KMM_GangFate")
  if not (type(G) == "table" and type(G.splinter_ok) == "function") then return true end
  local ok, v = pcall(G.splinter_ok, sid)
  if not ok then return true end
  if v == false then
    local g = rawget(_G, "KMM_Gov"); if g and g.why then pcall(g.why, "gangfate", "splinter refused by own fate", sid) end
  end
  return v ~= false
end
function KC.active_shards() local n = 0; for _, F in pairs(KC.S.F) do if F.shard_active and F.alive then n = n + 1 end end; return n end
function KC.activate(sid, parent, share)
  local f, Pf = KC.S.F[sid], KC.S.F[parent]
  if not (f and Pf) then return false end
  if not f.alive and not KC.splinter_ok(sid) then return false end   -- a sleeper whose own fate is fallen or vanished stays asleep
  if not f.alive and KC.active_shards() >= ((KC.P.shards or {}).sleepers_max_active or 6) then return false end
  f.alive, f.shard_active, f.sleeper = true, true, nil
  f.proxy = f.proxy or parent
  local ds = Pf.strength * share
  f.strength = f.strength + ds; Pf.strength = Pf.strength - ds
  local w = Pf.wealth * share * 0.7
  Pf.wealth = Pf.wealth - w; f.wealth = f.wealth + w
  f.strength0 = math.max(f.strength0, f.strength); f.wealth0 = math.max(f.wealth0, f.wealth)
  f.metal, f.scrap, f.stress, f.hunger = f.metal or 0, f.scrap or 0, f.stress or 0.8, f.hunger or 0
  local cap, list = KC.capital(parent), {}
  for t in pairs(Pf.towns) do if not KC.is_city(t) and t ~= cap then list[#list + 1] = t end end
  table.sort(list, function(a, b) return (cap and KC.town_dist(a, cap) or 0) > (cap and KC.town_dist(b, cap) or 0) end)
  local n = math.floor(#list * share + 0.5)
  for i = 1, n do Pf.towns[list[i]] = nil; f.towns[list[i]] = true end
  KC.set_rel(sid, parent, (KC.P.shards or {}).start_rel or -50)
  for o, v in pairs(KC.S.rel[parent] or {}) do
    if o ~= sid and KC.S.F[o] and (KC.S.rel[sid] or {})[o] == nil then KC.set_rel(sid, o, v - 10) end
  end
  return true, n
end

-- a splinter breaks away from fid, taking a share of its holdings (one code for the crisis and for KMM_GangFate) -> pick, n
function KC.split_from(fid, share, why)
  local cands, pick = (KC.CFG.shards or {})[fid] or {}, nil
  for _, c in ipairs(cands) do if KC.S.F[c] and not KC.S.F[c].alive and KC.splinter_ok(c) then pick = c; break end end
  if not pick then for _, c in ipairs(cands) do if KC.S.F[c] and KC.S.F[c].alive and KC.splinter_ok(c) then pick = c; break end end end
  if not pick then return nil end
  local ok, n = KC.activate(pick, fid, share)
  if not ok then return nil end
  KC.S.stats.splits = (KC.S.stats.splits or 0) + 1
  KC.emit({ type = "faction_split", a = pick, b = fid, text = string.format("%s broke away from %s %s%s.", KC.name(pick), KC.the(fid), why or "in the succession struggle",
    (n or 0) > 0 and string.format(", taking %d holdings", n) or "") })
  return pick, n
end
-- docs/decisions/0015: a faction with a fate record (KMM_GangFate) has its crisis ended and split by its fate, not by time
function KC.fate_holds(fid)
  local G = rawget(_G, "KMM_GangFate")
  if not (type(G) == "table" and type(G.holds) == "function") then return false end
  local ok, v = pcall(G.holds, fid)
  return ok and v == true
end
function KC.end_succession(fid, text)
  local f = KC.S.F[fid]
  if not (f and f.succession) then return false end
  f.succession = nil
  KC.emit({ type = "succession_resolved", a = fid, text = text or string.format("%s %s a new master; the infighting is over.", KC.name(fid), KC.verb(fid, "has", "have")) })
  return true
end
function KC.succession_step()
  local SC = KC.P.succession or {}
  for fid, f in pairs(KC.S.F) do
    if f.alive and f.succession and not KC.fate_holds(fid) then
      local s0 = tonumber(f.succession.s0)
      if KC.DAY >= f.succession.until_day or (s0 and f.strength >= (SC.end_share or 0.95) * s0 and (f.hunger or 0) < 0.35) then   -- ends by state (strength back, fed); the days are a cap
        KC.end_succession(fid)
      elseif math.random() < (SC.split_chance or 0.05) * f.succession.severity * ((KC.P.tick_days or 5) / 5) then
        KC.split_from(fid, SC.split_share or 0.3)
      end
    end
  end
end

function KC.shards_step()
  local SH = KC.P.shards or {}
  for fid, f in pairs(KC.S.F) do
    if f.alive and not f.player and not f.relic and not f.shard_active and f.strength >= (SH.warlord_min_strength or 120) then
      local troubled = f.succession or (f.stress or 0) > 1.3 or (f.hunger or 0) > 0.35 or f.decline_told
      if troubled and math.random() < (SH.warlord_chance or 0.03) then
        local pick
        for _, c in ipairs(KC.CFG.warlords or {}) do if KC.S.F[c] and not KC.S.F[c].alive then pick = c; break end end
        if pick then
          local ok = KC.activate(pick, fid, 0.15)
          if ok then
            KC.S.stats.warlords = (KC.S.stats.warlords or 0) + 1
            KC.emit({ type = "warlord_rose", a = pick, b = fid, text = string.format("A warlord rose among the discontented of %s; %s gather under new banners.", KC.the(fid), KC.name(pick)) })
          end
        end
      end
    end
  end
end

KC.REMNANTS = function(dead)   -- remnants of a broken army: a warlord from the sleepers picks up the survivors
  local cf = KC.CFG.factions[dead]
  if not cf or (cf.strength or 0) < 60 or math.random() > 0.5 then return end
  for _, c in ipairs(KC.CFG.warlords or {}) do
    if KC.S.F[c] and not KC.S.F[c].alive then
      KC.S.F[dead].alive = true   -- activate takes a share from the "parent"; give the dead one its status back
      local ok = KC.activate(c, dead, 1.0)
      KC.S.F[dead].alive = false
      if ok then
        KC.S.stats.warlords = (KC.S.stats.warlords or 0) + 1
        KC.emit({ type = "warlord_rose", a = c, b = dead, text = string.format("Survivors of %s rallied under %s.", KC.the(dead), KC.name(c)) })
      end
      return
    end
  end
end

-- Chaos grows on instability --------------------------------------------------------------------------------
function KC.overextended(fid, t)   -- a power at the ceiling of the town share takes no new town, neither by force nor by peace
  return KC.is_city(t) and KC.ncities(KC.S.F[fid]) / math.max(1, KC.TOTAL_CITIES) >= ((KC.P.unrest or {}).max_city_share or 0.22)
end
function KC.free_step()
  for t in pairs(KC.S.free or {}) do
    local o = KC.ORIG_OWNER[t]
    if o and KC.S.F[o] and KC.S.F[o].alive and not KC.overextended(o, t) and math.random() < 0.05 then
      KC.S.free[t] = nil; KC.S.F[o].towns[t] = true
      KC.S.F[o].unrest = KC.S.F[o].unrest or {}; KC.S.F[o].unrest[t] = { level = 0.4 }
      KC.S.stats.rejoined = (KC.S.stats.rejoined or 0) + 1
      KC.emit({ type = "town_rejoined", a = o, town_sid = t, town_name = KC.TOWN_NAME[t] or t, text = string.format("%s opened its gates to %s again.", KC.TOWN_NAME[t] or t, KC.the(o)) })
    elseif math.random() < 0.02 then
      local I = KC.CFG.town_info[t]
      local best, bd
      if I and I.x then
        for fid, F in pairs(KC.S.F) do
          if F.alive and not F.player and not F.relic and not KC.overextended(fid, t) then
            local x, z = KC.FPOS(fid)
            if x then local d = (x - I.x) ^ 2 + (z - I.z) ^ 2; if not bd or d < bd then best, bd = fid, d end end
          end
        end
      end
      if best then
        KC.S.free[t] = nil; KC.S.F[best].towns[t] = true
        KC.S.F[best].unrest = KC.S.F[best].unrest or {}; KC.S.F[best].unrest[t] = { level = 0.5 }
        KC.S.stats.rejoined = (KC.S.stats.rejoined or 0) + 1
        KC.emit({ type = "town_captured", a = best, town_sid = t, town_name = KC.TOWN_NAME[t] or t, text = string.format("%s brought the free town of %s under %s banner.", KC.name(best), KC.TOWN_NAME[t] or t, KC.their(best)) })
      end
    end
  end
end

function KC.chaos_step()
  local C = KC.P.chaos or {}
  KC.S.chaos = KC.S.chaos or {}
  local cf = {}
  for fid, f in pairs(KC.S.F) do if f.alive and f.relic == "spread_chaos" then cf[#cf + 1] = fid end end
  table.sort(cf)
  for fid, f in pairs(KC.S.F) do
    if f.alive and not f.player and not f.relic and KC.ntowns(f) > 0 then
      local nun = 0
      for _ in pairs(f.unrest or {}) do nun = nun + 1 end
      local ci = (f.succession and 1 or 0) + KC.clamp((f.stress or 0) - 1, 0, 1.5) + 2 * (f.hunger or 0) + 0.3 * nun + (f.decline_told and 0.5 or 0) + (KC.S.ore_crisis and 0.5 or 0)
      f.crisis = ci
      if ci > (C.crisis_threshold or 2) and KC.DAY - (f.last_cult or -1000) > (C.cooldown_days or 120) and math.random() < (C.incursion_chance or 0.25) then
        f.last_cult = KC.DAY
        local list = {}
        for t in pairs(f.towns) do list[#list + 1] = t end
        table.sort(list)
        local c = KC.capital(fid) or list[1]
        f.unrest = f.unrest or {}
        local u = f.unrest[c] or { level = 0 }
        u.level = math.min(1.2, u.level + 0.5)
        f.unrest[c] = u
        f.wealth = f.wealth - (C.cult_wealth_drain or 8)
        KC.S.chaos[c] = KC.DAY
        KC.S.stats.chaos = (KC.S.stats.chaos or 0) + 1
        local who = (#cf > 0) and cf[math.random(#cf)] or nil
        local ok_g, god, gsq, gcause = pcall(KC.L2.pick, fid)   -- LINKS2: god by the cause of the crisis
        if not ok_g then KC.sub_log("chaos_pick failed: " .. tostring(god)); god, gsq, gcause = nil, nil, nil end
        if not god then KC.S.stats.chaos_nogod = (KC.S.stats.chaos_nogod or 0) + 1 end
        if god then KC.S.stats["chaos_god_" .. god] = (KC.S.stats["chaos_god_" .. god] or 0) + 1 end
        if who then
          KC.S.F[who].strength = KC.S.F[who].strength + (C.foothold_strength or 30) * 0.3
          KC.S.F[who].trigger_day, KC.S.F[who].trigger_why = KC.DAY, "crisis"
        end
        KC.emit({ type = "chaos_cult", a = who, b = fid, town_sid = c, town_name = KC.TOWN_NAME[c] or c, cause = gcause, god = god,
               text = string.format("Whispers of the Dark Gods spread in %s; a cult gathers in the hungry streets%s.", KC.TOWN_NAME[c] or c,
                 who and (" and " .. KC.name(who) .. " stir") or "") })
        if ci > (C.crisis_threshold or 2.5) + (C.incursion_extra or 1.0) and math.random() < (C.rift_chance or 0.5) then   -- breakthrough: demons into the world
          KC.S.stats.incursions = (KC.S.stats.incursions or 0) + 1
          f.strength = f.strength * 0.95
          KC.emit({ type = "chaos_incursion", b = fid, town_sid = c, town_name = KC.TOWN_NAME[c] or c, cause = gcause, god = god, squad = gsq,
                 text = string.format("A rift tore open near %s; daemons walk the land.", KC.TOWN_NAME[c] or c) })
        end
      end
    end
  end
end

---------------------------------------------------------------------------------------------- GOALS: faction goals and the role of strongholds (2026-11-13)
-- Every conscious faction (archetype: bandit/savage/trader/religion/settler/state/robot/imperium/chaos/xeno) holds a GOAL f.goal = { k, n, need, t0 }.
-- The goal is chosen by archetype and world state (hunger/need, weakness, revenge, story act) and shifts the action utility (GL.mult in choose_action);
-- progress grows from real actions (GL.note after act) and own steps (GL.own_step: pilgrimage, trader route, founding, patrol...).
-- A stronghold (town_info.sh) = safety + market + shelter: danger around (S.danger, bus events) -> refugees and caravans are drawn to the stronghold,
-- the owner hires guards (strength for wealth, Traces: garrison), bandits/savages avoid strong strongholds (S.shield) and hit the weak.
-- Work in portions (after the store's day_chunk): GL.begin() in world_step builds a queue, GL.pump(n) in advance processes n records per call.
-- All under xsafe/pcall: the first error switches the block off until restart (goals -> neutral multipliers 1.0).
KC.GL.GOALSET = {
  bandit   = { { "loot_roads", 1.2 }, { "racket", 1.0 }, { "seize_camp", 0.8 }, { "survive", 0.4 } },
  savage   = { { "hunt_travelers", 1.3 }, { "defend_lands", 0.9 }, { "seize_camp", 0.4 }, { "survive", 0.4 } },
  trader   = { { "trade_route", 1.6 }, { "grow", 0.6 }, { "survive", 0.5 } },
  religion = { { "pilgrimage", 1.2 }, { "crusade", 0.8 }, { "convert", 1.0 }, { "survive", 0.3 } },
  settler  = { { "found", 1.2 }, { "grow", 1.2 }, { "survive", 0.6 } },
  state    = { { "patrol", 1.2 }, { "grow", 0.8 }, { "trade_route", 0.5 }, { "survive", 0.5 } },
  robot    = { { "scavenge", 1.4 }, { "defend_lands", 0.8 }, { "survive", 0.4 } },
  imperium = { { "hunt", 1.4 }, { "scavenge", 0.7 }, { "survive", 0.3 } },
  chaos    = { { "spread", 1.4 }, { "scavenge", 0.5 }, { "survive", 0.3 } },
  xeno     = { { "spread", 1.2 }, { "hunt", 0.6 }, { "survive", 0.3 } },
}
KC.GL.NEED = { loot_roads = 3, racket = 2, seize_camp = 1, hunt_travelers = 3, defend_lands = 2, trade_route = 3, pilgrimage = 2, crusade = 2, convert = 3,
            found = 1, grow = 3, patrol = 3, scavenge = 2, hunt = 2, spread = 2, survive = 2, revenge = 1 }
KC.GL.ACTS = {   -- which act() count towards the goal
  loot_roads = { waylay = 1, raid_surplus = 1, raid = 1 }, racket = { raid = 1, waylay = 1 }, seize_camp = { capture_free = 1, expedition = 1, capture = 1 },
  hunt_travelers = { waylay = 1 }, defend_lands = { hide = 1, recruit = 1, raid = 1 }, trade_route = { trade = 1, trade_for = 1 },
  pilgrimage = { alliance = 1 }, crusade = { raid = 1, capture = 1 }, convert = { alliance = 1, trade = 1 }, found = { capture_free = 1 }, grow = { recruit = 1, trade = 1 },
  patrol = { recruit = 1, raid = 1, alliance = 1 }, scavenge = { expedition = 1, raid_surplus = 1 }, hunt = { raid = 1, capture = 1 }, spread = { raid = 1, capture = 1, waylay = 1 },
  survive = { hide = 1, recruit = 1, alliance = 1 }, revenge = { raid = 1, waylay = 1, capture = 1 },
}
-- act -> the engine-side lever that shows it (docs/ideas/faction-goals.md "Exits"): war column / siege, ambush near the player, trade caravan, expedition squad
KC.GL.LEVER = { raid = "column", raid_surplus = "column", capture = "column", capture_free = "column", waylay = "ambush", trade = "vcaravan",
                trade_for = "vcaravan", expedition = "vexpedition" }
function KC.GP() return (KC.P and KC.P.goals) or {} end
function KC.GD() return KC.GP().danger or {} end
function KC.garch(fid) local c = KC.CFG.factions[fid]; return c and c.arch end
function KC.gstat(k, n) KC.S.stats[k] = (KC.S.stats[k] or 0) + (n or 1) end
KC.GL.arch = KC.garch

function KC.GL.slots()
  KC.S.danger = KC.S.danger or {}; KC.S.founded = KC.S.founded or {}; KC.S.hire = KC.S.hire or {}; KC.S.shield = KC.S.shield or {}
end

function KC.GL.on() return KC.GL.off ~= true and KC.GP().enabled ~= false end

-- utility multiplier of action a (goal + stronghold shield); called from consider() in choose_action
function KC.GL.mult_impl(fid, f, a, o)
  local m = 1
  local G = f.goal
  if G then
    local b = (KC.GP().bias or {})[G.k]
    local v = b and b[a]
    if v then
      if f.townless or KC.ncities(f) == 0 then m = v else m = 1 + (v - 1) * (KC.GP().city_bias_mult or 0.5) end
    end
  end
  if o and KC.S.shield and (a == "raid" or a == "capture" or a == "waylay" or a == "raid_surplus") then
    local ar = KC.garch(fid)
    if ar == "bandit" or ar == "savage" then
      local O = KC.S.F[o]
      local sd = KC.S.shield[o]
      local SH = KC.GP().shield or {}
      if sd and sd > 0 then m = m / (1 + (SH.per_stronghold or 0.35) * sd)
      elseif O then
        local ew = KC.engine_weak(o)   -- one read: the engine's verdict, the model ratio only when the Bridge has none
        if ew == nil then ew = O.strength < (SH.weak_ratio or 0.6) * f.strength end
        if ew == true then m = m * (SH.weak_boost or 1.3) end
      end
    end
  end
  return m
end
function KC.GL.mult(fid, f, a, o)
  if KC.GL.off or KC.GP().enabled == false then return 1 end
  local ok, m = pcall(KC.GL.mult_impl, fid, f, a, o)
  if ok and type(m) == "number" then return m end
  KC.GL.off = true
  pcall(function() _G.KMM_Conductor.guard_log("goals disabled until restart: " .. tostring(m)) end)
  return 1
end

-- bus -> danger around strongholds
function KC.GL.hook_impl(ev)
  if not KC.S.danger then return end
  local D = KC.GD()
  local w = D[ev.type]
  if type(w) ~= "number" then return end
  local R = D.radius or 60000
  local sid = ev.town_sid
  local I = sid and KC.CFG.town_info[sid]
  if I and I.sh then KC.S.danger[sid] = (KC.S.danger[sid] or 0) + w; return end
  if I and I.x then
    local best, bd
    for _, t in ipairs(KC.GL.shl or {}) do
      local T = KC.CFG.town_info[t]
      local d = math.sqrt((T.x - I.x) ^ 2 + (T.z - I.z) ^ 2)
      if d <= R and (not bd or d < bd) then best, bd = t, d end
    end
    if best then KC.S.danger[best] = (KC.S.danger[best] or 0) + w * (1 - bd / R) end
    return
  end
  local b = ev.b and KC.S.F[ev.b]
  if b then for t in pairs(b.towns) do local T = KC.CFG.town_info[t]; if T and T.sh then KC.S.danger[t] = (KC.S.danger[t] or 0) + w * 0.5 end end end
end
function KC.GL.hook(ev) if not KC.GL.off and KC.GL.on() then KC.xsafe("goals_hook", KC.GL.hook_impl, ev) end end

function KC.GL.danger(sid)
  local d = KC.S.danger[sid] or 0
  return d
end

-- goal choice --------------------------------------------------------------------------------------------------
function KC.GL.pick(fid, f)
  local ar = KC.garch(fid)
  local set = KC.GL.GOALSET[ar]
  if not set then return nil end
  local need = (f.hunger or 0) > 0.3 or f.wealth < 0.5 * f.wealth0 or (f.food_def or 0) > 0.15
  local weak = f.strength < 0.6 * f.strength0 or (f.low_until and KC.DAY < f.low_until)
  local tot, opts = 0, {}
  local function add(k, w)
    if w > 0 then opts[#opts + 1] = { k, w }; tot = tot + w end
  end
  for _, e in ipairs(set) do
    local k, w = e[1], e[2]
    if k == "loot_roads" or k == "racket" or k == "hunt_travelers" or k == "seize_camp" then
      if need then w = w * 1.6 end
      if weak then w = w * 0.5 end
    elseif k == "survive" then
      if weak then w = w * 3 end
      if need then w = w * 1.5 end
    elseif k == "pilgrimage" or k == "crusade" then
    elseif k == "convert" then
    elseif k == "trade_route" then
    elseif k == "found" or k == "grow" then
      if weak and k == "found" then w = w * 0.6 end
      if need and k == "grow" then w = w * 1.3 end
    elseif k == "scavenge" then
      if need then w = w * 1.3 end
    elseif k == "hunt" or k == "spread" then
    end
    if k == "found" and (f.founded or 0) >= (KC.GP().found_max or 3) then w = 0 end
    add(k, w)
  end
  local rv = 0
  for _, d0 in pairs(f.wronged or {}) do if KC.DAY - d0 < 90 then rv = rv + 1 end end
  if rv > 0 and not weak then add("revenge", 1.5 * math.min(2, rv)) end
  if tot <= 0 then return nil end
  local r, acc = math.random() * tot, 0
  for _, o in ipairs(opts) do acc = acc + o[2]; if r <= acc then return o[1] end end
  return opts[#opts][1]
end

-- WANT (docs/ideas/faction-goals.md): the target a goal kind points at, read from the same data its own_step / act use. Returns text only.
function KC.GL.want_target(fid, f, k)
  local x, z = KC.FPOS(fid)
  local function nearest_free()
    local bs, bd
    if x then
      for t in pairs(KC.S.free or {}) do
        local I = KC.CFG.town_info[t]
        if I and I.x then local d = math.sqrt((I.x - x) ^ 2 + (I.z - z) ^ 2); if not bd or d < bd then bs, bd = t, d end end
      end
      if not bs then
        for _, st in ipairs(KC.CFG.sites or {}) do
          if not KC.S.founded[st.sid] then local d = math.sqrt((st.x - x) ^ 2 + (st.z - z) ^ 2); if d <= 60000 and (not bd or d < bd) then bs, bd = st.sid, d end end
        end
      end
    end
    return bs and (KC.TOWN_NAME[bs] or bs) or nil
  end
  local function foe(maxrel)
    local best, br
    for _, o in ipairs(KC.near(fid, KC.P.bus.radius or 120000)) do
      local r = KC.rel(fid, o)
      if o ~= fid and not KC.S.F[o].player and r <= maxrel and (not br or r < br) then best, br = o, r end
    end
    return best and KC.name(best) or nil
  end
  if k == "revenge" then
    local bo, bd
    for o, d0 in pairs(f.wronged or {}) do if not bd or d0 > bd then bo, bd = o, d0 end end
    return bo and KC.name(bo) or foe(0) or "whoever wronged them"
  elseif k == "seize_camp" or k == "found" then return nearest_free() or "any free ground"
  elseif k == "scavenge" then
    local bs, bd
    for sid, r in pairs(KC.S.ruins or {}) do
      local I = KC.SITE[sid]
      if x and I and r.scrap > 150 then local d = math.sqrt((I.x - x) ^ 2 + (I.z - z) ^ 2); if not bd or d < bd then bs, bd = sid, d end end
    end
    return bs and ((KC.SITE[bs] and KC.SITE[bs].name) or bs) or "old ruins"
  elseif k == "pilgrimage" or k == "patrol" or k == "trade_route" then
    local t = x and KC.nearest_stronghold_of(fid, x, z, 120000, k == "patrol" and 0 or 15)
    return t and (KC.TOWN_NAME[t] or t) or "the nearest stronghold"
  elseif k == "convert" then
    local best, bp
    for _, o in ipairs(KC.near(fid, KC.P.bus.radius or 120000)) do
      local r = KC.rel(fid, o)
      if r > -30 and r < 40 and not KC.S.F[o].player and (not bp or KC.power(o) < bp) then best, bp = o, KC.power(o) end
    end
    return best and KC.name(best) or "the unconverted"
  elseif k == "crusade" or k == "hunt" or k == "spread" or k == "loot_roads" or k == "racket" or k == "hunt_travelers" then
    return foe(-20) or "the nearest weak neighbour"
  end
  local okc, cap = pcall(KC.capital, fid)
  return (okc and cap and KC.TOWN_NAME[cap]) or "own lands"   -- grow, defend_lands, survive
end

function KC.GL.set_goal(fid, f, k)
  f.goal = { k = k, n = 0, need = KC.GL.NEED[k] or 2, t0 = KC.DAY }
  KC.gstat("goal_set")
  f.goal_logged = f.goal_logged or {}
  if not f.goal_logged[k] then   -- one line per faction and goal kind (a few hundred per campaign at most)
    f.goal_logged[k] = true
    local ok, tg = pcall(KC.GL.want_target, fid, f, k)
    KC.log(string.format("goal %s: %s -> %s", KC.name(fid), k, ok and tostring(tg) or "?"))
    KC.gstat("goal_logged")
  end
end

-- result
function KC.GL.finish(fid, f, ok)
  local G = f.goal
  if not G then return end
  local Gp = KC.GP()
  f.goal, f.goal_next = nil, KC.DAY + (Gp.goal_gap or 6)
  if ok then
    f.goals_done = (f.goals_done or 0) + 1
    f.wealth = f.wealth + (Gp.reward_wealth or 14)
    f.strength = f.strength + (Gp.reward_strength or 4)
    KC.gstat("goals_done"); KC.gstat("goals_done_" .. (KC.garch(fid) or "?"))
    local c = KC.CFG.factions[fid]
    if c and c.townless then KC.gstat("goals_done_townless") end
    if f.goals_done == 1 or f.goals_done % 10 == 0 then
      KC.emit({ type = "goal_milestone", a = fid, goal = G.k, n = f.goals_done, text = string.format("%s %s seen their aim through (%s); more follow.", KC.name(fid), KC.verb(fid, "has", "have"), G.k) })
    else
      KC.emit({ type = "goal_done", a = fid, goal = G.k, n = f.goals_done })
    end
  else
    f.goals_failed = (f.goals_failed or 0) + 1
    KC.gstat("goals_failed")
  end
end

-- mine_opened exit: a deep mine sunk near the player puts a small miners' squad of the owner on the road to the town (Traces.request, API only).
-- Far from the player nothing is spawned (Traces spawns only near the player); the news stays the only trace there. One crew per owner per 20 days.
function KC.mine_crew(fid, t)
  local f, I = KC.S.F[fid], KC.CFG.town_info and KC.CFG.town_info[t]
  if not (f and I and I.x and I.z) then return false end
  if f.mine_crew_day and KC.DAY - f.mine_crew_day < 20 then return false end
  local tr = rawget(_G, "KMM_Traces")
  if type(tr) ~= "table" or not tr.request then return false end
  local ok, near = pcall(tr.near, I.x, I.z, (tr.window and tr.window(0)) or 6000)
  if not (ok and near) then KC.gstat("mine_crew_far"); return false end
  local shift
  for _, sh in ipairs({ 0, 1 }) do local okp, sid = pcall(tr.tier_pick, fid, sh); if okp and sid then shift = sh; break end end
  if not shift then return false end
  local okr, got = pcall(tr.request, { tag = "mine_crew", fid = fid, shift = shift, n = 1, size = 3, from_x = I.x + 4000, from_z = I.z + 4000,
    to_fid = fid, to_x = I.x, to_z = I.z, persist = true })
  if okr and got then
    f.mine_crew_day = KC.DAY
    KC.gstat("mine_crew")
    KC.log(string.format("mine_open: %s crew -> %s acted mine_open", KC.name(fid), KC.TOWN_NAME[t] or t))
    return true
  end
  return false
end

function KC.GL.acted(fid, f, lv, tg)   -- one sign per faction and lever: the goal reached the world
  f.goal_acted = f.goal_acted or {}
  if f.goal_acted[lv] then return end
  f.goal_acted[lv] = true
  KC.log(string.format("goal %s: acted %s -> %s", KC.name(fid), lv, tostring(tg or "?")))
  KC.gstat("goal_acted")
end
function KC.GL.note(fid, a, o)
  if KC.GL.off or not KC.GL.on() then return end
  local f = KC.S.F[fid]
  local G = f and f.goal
  if not G then return end
  local acts = KC.GL.ACTS[G.k]
  if not (acts and acts[a]) then return end
  if G.k == "revenge" and not (o and f.wronged and f.wronged[o] and KC.DAY - f.wronged[o] < 90) then return end
  G.n = G.n + 1
  if KC.GL.LEVER[a] then KC.GL.acted(fid, f, KC.GL.LEVER[a], o and (KC.TOWN_NAME[o] or (KC.CFG.factions[o] and KC.name(o)) or tostring(o))) end
  if G.n >= G.need then KC.GL.finish(fid, f, true) end
end

-- own steps (goals without a natural action) ------------------------------------------------------------
function KC.nearest_stronghold_of(fid, x, z, maxd, relmin)   -- the nearest stronghold of a foreign owner (rel >= relmin); -> sid, owner, d
  local best, bo, bd
  for _, t in ipairs(KC.GL.shl or {}) do
    local T = KC.CFG.town_info[t]
    local ow = KC.GL.own[t]
    if ow and ow ~= fid and KC.S.F[ow] and KC.S.F[ow].alive and KC.rel(fid, ow) >= relmin then
      local d = math.sqrt((T.x - x) ^ 2 + (T.z - z) ^ 2)
      if d <= maxd and (not bd or d < bd) then best, bo, bd = t, ow, d end
    end
  end
  return best, bo, bd
end

function KC.GL.own_step(fid, f)
  local G = f.goal
  if not G then return end
  local Gp = KC.GP()
  local x, z = KC.FPOS(fid)
  local k = G.k
  if k == "pilgrimage" then
    if not x or f.wealth < (Gp.pilgrim_cost or 3) then return end
    local t, ow = KC.nearest_stronghold_of(fid, x, z, 120000, 15)
    if not t then return end
    f.wealth = f.wealth - (Gp.pilgrim_cost or 3)
    KC.add_rel(fid, ow, 2)
    G.n = G.n + 1
    KC.gstat("pilgrimages")
    KC.emit({ type = "pilgrimage", a = fid, b = ow, town_sid = t, town_name = KC.TOWN_NAME[t] or t })
  elseif k == "trade_route" then
    local best, bd = nil, 0
    for _, t in ipairs(KC.GL.shl or {}) do   -- destination: the stronghold with the most danger/need (a shelter needs supplies)
      local ow = KC.GL.own[t]
      if ow and ow ~= fid and KC.S.F[ow] and KC.S.F[ow].alive and KC.rel(fid, ow) >= -20 then
        local lf = KC.tlv(t, "food") or 1
        local need = KC.GL.danger(t) + math.max(0, 1 - lf) * 2 + math.random() * 0.4
        if need > bd then best, bd = t, need end
      end
    end
    if not best then return end
    local B = KC.GL.own[best]
    local owners, seen = {}, {}
    for _, t in ipairs(KC.GL.shl or {}) do   -- where to haul from: owners of other strongholds, hostile to neither the trader nor the recipient
      local ow = KC.GL.own[t]
      if ow and not seen[ow] and ow ~= B and ow ~= fid and KC.S.F[ow].alive and KC.rel(fid, ow) >= -20 and KC.rel(ow, B) > -60 then seen[ow] = true; owners[#owners + 1] = ow end
    end
    local cats, moved, from, cat = { "food", "metal", "med" }, 0, nil, nil
    if #owners > 0 then
      local o0 = math.random(#owners)
      for tr = 0, math.min(#owners, 6) - 1 do
        local ow = owners[(o0 + tr - 1) % #owners + 1]
        local c = cats[(tr % #cats) + 1]
        moved = KC.ship(ow, B, c, Gp.route_share or 0.35)
        if moved > 0 then from, cat = ow, c; break end
      end
    end
    if not from then
      G.n = G.n + 0.2   -- an empty trip: something was hauled at least (the goal goes slower)
    else
      f.wealth = f.wealth + math.min(12, moved * 0.06) + 1
      G.n = G.n + 1
      KC.gstat("routes"); KC.gstat("routes_moved", moved)
      KC.GL.acted(fid, f, "vcaravan", KC.TOWN_NAME[best] or best)
      KC.emit({ type = "trade_route", a = fid, b = B, town_sid = best, town_name = KC.TOWN_NAME[best] or best, cat = cat, n = math.floor(moved) })
    end
  elseif k == "found" then
    if not x or f.wealth < (Gp.found_cost or 40) or (f.founded or 0) >= (Gp.found_max or 3) then return end
    local bs, bd
    -- ORE (2026-11-16): a faction short of metal settles where the veins are still rich, not just at the nearest ruin
    local ore_hungry = (f.metal_def or 0) > ((KC.P.loop or {}).mine_def or 0.3) and KC.REGION_ORE
    for _, st in ipairs(KC.CFG.sites or {}) do
      if not KC.S.founded[st.sid] then
        local d = math.sqrt((st.x - x) ^ 2 + (st.z - z) ^ 2)
        if ore_hungry and d <= 90000 then
          local okr, ro = pcall(KC.REGION_ORE, st.x, st.z)
          d = d / math.max(0.15, (okr and tonumber(ro)) or 1)   -- rich vein = "closer"
        end
        if d <= 60000 and (not bd or d < bd) then bs, bd = st, d end
      end
    end
    if not bs then return end
    KC.S.founded[bs.sid] = fid
    f.founded = (f.founded or 0) + 1
    f.wealth = f.wealth - (Gp.found_cost or 40)
    f.strength = f.strength + 6
    G.n = G.n + 1
    KC.gstat("founded")
    local okv, gotv = pcall(KC.WSL.request, bs.sid, fid, "found")   -- a variant of the site for the founder when the table has one; else the garrison patrol of Traces stays the only exit
    KC.emit({ type = "settlement_founded", a = fid, town_sid = bs.sid, town_name = bs.name, variant = (okv and gotv) and true or nil,
           text = string.format("%s raised a new settlement among the ruins of %s.", KC.name(fid), bs.name or "the old world") })
  elseif k == "grow" then
    if f.wealth >= 20 then f.wealth = f.wealth - 6; f.strength = f.strength + 2; G.n = G.n + 1 end
  elseif k == "patrol" then
    if f.wealth < 5 then return end
    f.wealth = f.wealth - 3; f.strength = f.strength + 1
    G.n = G.n + 1
    if x then   -- the patrol suppresses danger at the nearest friendly stronghold
      local t = KC.nearest_stronghold_of(fid, x, z, 80000, 0)
      if t then KC.S.danger[t] = (KC.S.danger[t] or 0) * 0.85; KC.gstat("patrols") end
    end
  elseif k == "convert" then
    local best, bp
    for _, o in ipairs(KC.near(fid, KC.P.bus.radius or 120000)) do
      local r = KC.rel(fid, o)
      if r > -30 and r < 40 and not KC.S.F[o].player and (not bp or KC.power(o) < bp) then best, bp = o, KC.power(o) end
    end
    if best then KC.add_rel(fid, best, 4); KC.add_trust(fid, best, 2); G.n = G.n + 1; KC.gstat("converts") end
  elseif k == "scavenge" or (k == "seize_camp" and next(KC.S.free or {}) == nil) then
    if not x then return end
    local bs, bd
    for sid, r in pairs(KC.S.ruins or {}) do
      local I = KC.SITE[sid]
      if r.scrap > 150 and I then
        local d = math.sqrt((I.x - x) ^ 2 + (I.z - z) ^ 2)
        if d <= KC.P.bus.radius and (not bd or d < bd) then bs, bd = sid, d end
      end
    end
    if bs and f.strength > 12 then KC.act(fid, "expedition", bs); G.n = G.n + 1 end
  end
  if f.goal and G.n >= G.need then KC.GL.finish(fid, f, true) end
end

-- one faction step
function KC.GL.step_faction(fid)
  local f = KC.S.F[fid]
  if not (f and f.alive and not f.player) then return end
  if f.goal and KC.DAY - f.goal.t0 > (KC.GP().goal_ttl or 100) then KC.GL.finish(fid, f, false) end
  if not f.goal then
    if f.goal_next and KC.DAY < f.goal_next then return end
    local k = KC.GL.pick(fid, f)
    if k then KC.GL.set_goal(fid, f, k) end
    return
  end
  if math.random() < (KC.GP().own_step_chance or 0.5) then KC.GL.own_step(fid, f) end
  if f.goal and f.goal.k ~= "survive" and f.goal.k ~= "revenge" and f.strength < 0.4 * f.strength0 and math.random() < 0.3 then   -- weakness replaces the goal with survival
    KC.GL.finish(fid, f, false); KC.GL.set_goal(fid, f, "survive")
  end
end

-- strongholds ------------------------------------------------------------------------------------------------------
function KC.GL.step_stronghold(sid)
  local D = KC.GD()
  local I = KC.CFG.town_info[sid]
  local ow = KC.GL.own[sid]
  local d = KC.GL.danger(sid)
  local tw = KC.S.town[sid]
  if d >= (D.refuge_at or 1.2) and type(tw) == "table" and tw.pop and KC.DAY - (tw.refuge_day or -1000) >= (D.refuge_cooldown or 40) then
    local PP = KC.P.pop or {}
    local ms = PP.min_share or 0.25
    local got = 0
    for _, t in ipairs(KC.GL.tl) do
      local T, fw = KC.CFG.town_info[t], KC.S.town[t]
      if not T.sh and T.x and type(fw) == "table" and fw.pop and fw.pop0 then
        local dd = math.sqrt((T.x - I.x) ^ 2 + (T.z - I.z) ^ 2)
        if dd <= (D.feeder_radius or 40000) and fw.pop > fw.pop0 * (ms + 0.15) then
          local n = math.min(fw.pop - fw.pop0 * (ms + 0.1), fw.pop * (D.refuge_share or 0.05) * math.min(2, d))
          if n >= 1 and tw.pop + got + n <= tw.pop0 * (PP.cap or 1.3) * 1.3 then
            fw.pop = fw.pop - n
            local fo = KC.GL.own[t]
            local moved = false
            if KC.RDS.rd_on("refugees") and not KC.RDS.ROADS_OFF.relocate then
              moved = KC.RDS.rsafe("refuge", KC.RDS.rd_add, { k = "refugees", f = fo, from = t, to = sid, n = n, days = KC.RDS.rd_travel(t, sid, 0.5) }) and true or false
            end
            if not moved then got = got + n end
            if n >= 5 then
              KC.S.stats.refugees = (KC.S.stats.refugees or 0) + 1
              KC.emit({ type = "refugees", a = fo, town_sid = t, town_name = KC.TOWN_NAME[t] or t, n = math.floor(n), why = "danger", to = sid,
                     text = string.format("Families leave %s for the walls of %s.", KC.TOWN_NAME[t] or t, KC.TOWN_NAME[sid] or sid) })
            end
          end
        end
      end
    end
    tw.refuge_day = KC.DAY
    if got > 0 then tw.pop = tw.pop + got end
    KC.gstat("refuge_pulls")
  end
  if ow and d >= (D.hire_at or 1.8) then
    local O = KC.S.F[ow]
    if O and O.alive and O.wealth >= (D.hire_cost or 12) * 2 and KC.DAY - (KC.S.hire[sid] or -1000) >= (D.hire_cooldown or 40) then
      O.wealth = O.wealth - (D.hire_cost or 12)
      O.strength = O.strength + (D.hire_gain or 8)
      KC.S.hire[sid] = KC.DAY
      KC.S.danger[sid] = (KC.S.danger[sid] or 0) * 0.6
      KC.gstat("hires")
      KC.emit({ type = "stronghold_hire", a = ow, town_sid = sid, town_name = KC.TOWN_NAME[sid] or sid })
    end
  end
end

function KC.GL.refresh_shield()
  local sh = {}
  for _, t in ipairs(KC.GL.shl or {}) do
    local ow = KC.GL.own[t]
    if ow then
      local I = KC.CFG.town_info[t]
      sh[ow] = (sh[ow] or 0) + (I.sh or 1) * 0.67 + ((KC.S.hire[t] and KC.DAY - KC.S.hire[t] < 90) and 0.3 or 0)
    end
  end
  KC.S.shield = sh
end

-- queue ------------------------------------------------------------------------------------------------------
function KC.GL.init()
  if KC.GL.shl then return end
  local l = {}
  for t, I in pairs(KC.CFG.town_info or {}) do if I.sh and I.x then l[#l + 1] = t end end
  table.sort(l)
  KC.GL.shl = l
  local all = {}
  for t in pairs(KC.CFG.town_info or {}) do all[#all + 1] = t end
  table.sort(all)
  KC.GL.tl = all   -- the town walk order is fixed (determinism)
  KC.GL.own = {}
end

function KC.GL.pump_one()
  local e = KC.GL.q[KC.GL.qi]
  KC.GL.qi = KC.GL.qi + 1
  if e[1] == "f" then KC.GL.step_faction(e[2]) else KC.GL.step_stronghold(e[2]) end
end

function KC.GL.pump_impl(n)
  if KC.GL.for_s ~= KC.S then return end   -- a queue of another world
  if not KC.GL.q or KC.GL.qi > #KC.GL.q then return end
  for _ = 1, n or KC.GP().chunk or 14 do
    if KC.GL.qi > #KC.GL.q then break end
    KC.GL.pump_one()
  end
end

function KC.GL.begin_impl()   -- from world_step: a new queue (the previous one is finished completely so as not to lose records)
  KC.GL.init()
  if KC.GL.for_s ~= KC.S then KC.GL.for_s, KC.GL.q, KC.GL.qi, KC.GL.own = KC.S, nil, 1, {} end   -- another world (reset/load): the previous queue is not carried over
  KC.GL.slots()
  while KC.GL.q and KC.GL.qi <= #KC.GL.q do KC.GL.pump_one() end
  KC.GL.own = {}
  for fid, f in pairs(KC.S.F) do if f.alive then for t in pairs(f.towns) do KC.GL.own[t] = fid end end end
  local D = KC.GD().decay or 0.8
  for t, v in pairs(KC.S.danger) do v = v * D; if v < 0.05 then KC.S.danger[t] = nil else KC.S.danger[t] = v end end
  KC.GL.refresh_shield()
  local q = {}
  for fid, f in pairs(KC.S.F) do if f.alive and not f.player and KC.garch(fid) then q[#q + 1] = { "f", fid } end end
  table.sort(q, function(a, b) return a[2] < b[2] end)
  for _, t in ipairs(KC.GL.shl) do q[#q + 1] = { "s", t } end
  KC.GL.q, KC.GL.qi = q, 1
end

function KC.GL.begin() if KC.GL.on() then KC.xsafe("goals_begin", KC.GL.begin_impl) end end
function KC.GL.pump(n) if KC.GL.on() and KC.GL.q then KC.xsafe("goals_pump", KC.GL.pump_impl, n) end end
function KC.GL.pending() return KC.GL.q and (#KC.GL.q - KC.GL.qi + 1) or 0 end

---------------------------------------------------------------------------------------------- WS: world_step in phases (KMM_Gov budget)
-- A world tick (every tick_days) = a list of named phases; from the game (on_tick -> advance(day, true)) the phases go into the WSQ queue and run by time
-- (os.clock, WS.slice seconds per call, at least one phase), like the store's day_chunk; offline tests and simulation call advance(day) without staged -
-- the same phases run at once and completely (behaviour as before). Phase order: the order of world_step v1 is kept. The queue is not saved (losing a tick at load is acceptable).
KC.WS = { q = {}, i = 1, slice = 0.0004, tmax = {}, timer = nil, calls = 0 }
function KC.ws_front(name, fn) table.insert(KC.WS.q, KC.WS.i, { name, fn }) end
function KC.acts_phase(order, from)   -- faction actions in portions of ACT_CHUNK
  return function()
    local U = KC.P.utility
    local last = math.min(#order, from + ((KC.P.goals or {}).act_chunk or 24) - 1)
    for k = from, last do
      local fid = order[k]
      local fx, fz = KC.FPOS(fid)
      local near_w = KC.region_w(fx, fz, (KC.P.player_region or {}).act_mult or 2)   -- T-015 L3: factions near the player act more often
      if KC.S.F[fid].alive and math.random() < U.act_chance * near_w * (KC.S.F[fid].succession and ((KC.P.succession or {}).act_mult or 0.4) or 1) then
        local a, o = KC.choose_action(fid)
        if a then KC.act(fid, a, o); KC.GL.note(fid, a, o) end
        KC.maybe_betrayal(fid)
      end
    end
    if last < #order then KC.ws_front("acts", KC.acts_phase(order, last + 1)) end
  end
end
function KC.ws_phases(day)
  local ph = {}
  local function add(name, fn) ph[#ph + 1] = { name, fn } end
  add("begin", function() KC.DAY = day; if not KC.S.free then KC.S.free = {} end; KC.GL.begin() end)   -- GOALS: the goal/stronghold queue for this tick (portions in advance)
  add("stock_loop", KC.stock_loop)
  add("links2", function() KC.L2.step() end)
  add("town_pop", function() KC.town_step(KC.P.tick_days) end)
  add("famine", function() KC.RDS.famine_step() end)
  add("roads", function() KC.RDS.roads_step() end)
  add("economy", KC.economy)
  add("loot", KC.loot_step)
  add("ambush", function() KC.xsafe("ambush_expire", KC.ambush_expire) end)
  add("ore", KC.ore_step)
  add("know", function() KC.know_step(KC.P.tick_days) end)
  add("flows", KC.flows_step)
  add("turf", function() KC.TF.income(); KC.TF.step() end)
  add("pact", function() KC.xsafe("pact_step", KC.PACT.step) end)
  add("unrest", KC.unrest_step)
  add("succession", KC.succession_step)
  add("tribes", function() KC.xsafe("tribes_step", KC.TR.step) end)
  add("shards", KC.shards_step)
  add("chaos", KC.chaos_step)
  add("free", KC.free_step)
  add("relic_modes", KC.relic_modes)
  add("treaties", KC.treaties_review)
  add("acts", function()
    local order = {}
    for fid, f in pairs(KC.S.F) do if f.alive and not f.player then order[#order + 1] = fid end end
    table.sort(order)
    for i = #order, 2, -1 do local j = math.random(i); order[i], order[j] = order[j], order[i] end
    KC.ws_front("acts", KC.acts_phase(order, 1))
  end)
  return ph
end
function KC.ws_run_one()
  local e = KC.WS.q[KC.WS.i]
  KC.WS.i = KC.WS.i + 1
  local t0 = KC.WS.timer and KC.WS.timer()
  e[2]()
  if t0 then local dt = KC.WS.timer() - t0; if dt > (KC.WS.tmax[e[1]] or 0) then KC.WS.tmax[e[1]] = dt end end
  if KC.WS.i > #KC.WS.q then KC.WS.q, KC.WS.i = {}, 1 end
end
function KC.ws_enqueue(day)
  if KC.WS.for_s ~= KC.S then KC.WS.for_s, KC.WS.q, KC.WS.i = KC.S, {}, 1 end   -- another world: the previous phase queue is not carried over
  for _, e in ipairs(KC.ws_phases(day)) do KC.WS.q[#KC.WS.q + 1] = e end
end
function KC.ws_pump(all)   -- all: run everything at once; otherwise by time, at least one phase
  if KC.WS.for_s ~= KC.S then KC.WS.for_s, KC.WS.q, KC.WS.i = KC.S, {}, 1 end
  if #KC.WS.q == 0 then return end
  KC.WS.calls = KC.WS.calls + 1
  local c0 = os.clock()
  repeat
    KC.ws_run_one()
  local sl = (KC.P and tonumber(KC.P.ws_slice)) or (rawget(_G, "KMM_TEST") and 1e9) or KC.WS.slice   -- params.ws_slice (s): offline tests set a large value - determinism independent of CPU speed
  until #KC.WS.q == 0 or (not all and os.clock() - c0 >= sl)
end
function KC.world_step(day, staged)
  KC.ws_enqueue(day)
  if not staged then KC.ws_pump(true) end
end

function KC.major_event(day)   -- a major event once per interval.base_days +- jitter_days: a blow at a "town - leader" pair weighted by the attacker's strength
  KC.DAY = day
  local pool, total = {}, 0
  for _, c in ipairs(KC.CFG.towns or {}) do
    if c.enabled and not KC.S.resolved[c.leader_sid] and not KC.S.pending[c.leader_sid] and KC.S.F[c.attacker_sid] and KC.S.F[c.attacker_sid].alive
       and KC.S.F[c.defender_sid] and KC.S.F[c.defender_sid].alive and not KC.gang_quiet(c.attacker_sid) then
      local w = math.max(1, KC.power(c.attacker_sid)) ^ (KC.P.attacker_weight.exponent or 1)
      local ti = KC.CFG.town_info and KC.CFG.town_info[c.town_sid]
      if ti then w = w * KC.region_w(ti.x, ti.z, (KC.P.player_region or {}).event_mult or 4) end   -- T-015 L3: the big event falls near the player
      pool[#pool + 1] = { c = c, w = w }; total = total + w
    end
  end
  if #pool == 0 then return end
  local r, c = math.random() * total, pool[#pool].c
  for _, e in ipairs(pool) do r = r - e.w; if r <= 0 then c = e.c; break end end
  local sa, sd = KC.power(c.attacker_sid), KC.power(c.defender_sid)
  local p = KC.clamp(KC.P.outcome.base_success * (2 * sa / math.max(1, sa + sd)) ^ KC.P.outcome.strength_exponent, KC.P.outcome.min_success, KC.P.outcome.max_success)
  if math.random() < p then KC.leader_outcome(c.town_sid, c.attacker_sid, c.defender_sid)
  else
    KC.S.F[c.attacker_sid].strength = KC.S.F[c.attacker_sid].strength * 0.9
    KC.emit({ type = "attack_repelled", a = c.attacker_sid, b = c.defender_sid, town_sid = c.town_sid, town_name = c.town_name,
           text = string.format("%s attacked %s, but %s's people drove them off.", KC.name(c.attacker_sid), c.town_name, c.leader_name) })
  end
end

---------------------------------------------------------------------------------------------- LINKN: towns -> real variants through KMM_Native
-- When a town's owner in the model changed (town_captured, revolt, town_rejoined, a power's collapse etc. - caught by comparing owners once a day and by events),
-- we turn on a real town variant in the game (override world state) through _G.KMM_Native.ws_set. The variant table is modules/kmm_ws_lut.lua
-- (tools/streams/ws_own.py, stream elite), read lazily at the first need. Since 2026-11-16 the table holds only OWN world states (KMM_Elite.mod: a
-- town->owner pair = its own WS = its own TOWN variant), shared vanilla/Kaizo WS are not replaced (whitelist in KMM_Native.ws_set); fields x/d/a/r
-- do not occur in the new table, the checks below for them are left as they are. A variant is applied only if (1) it is not risky, (2) all model towns it touches
-- belong to exactly the owners the switch gives, (3) the conditions "NPC dead/captive" refer to a leader the conductor itself killed/captured,
-- (4) there is no conflict with already applied variants. Otherwise the event ws_skip (once per town/owner/reason). Overrides are not saved:
-- after a load (S changed) - ws_clear_all and a recount by the current owners. A town returned to its original owner removes the overrides by reference count.
-- No plugin or available=false - we do nothing. Any error disables only this subsystem.
do
  local W = KC.WSL
  local ST = { changes = 0, applied = 0, applied_retry = 0, cleared = 0, skip = {}, no_variant = 0, native_fail = 0, syncs = 0, passes = 0 }
  local LUT, lut_tried
  local APPLIED, WSV, SEEN, SKIPPED, SKEY, STATUS, WAS_APPLIED = {}, {}, {}, {}, {}, {}, {}
  local FOR_S, ACTIVE, OFF, RUNNING, KICK, LAST_DAY, TOWN_KEYS = nil, false, false, false, false, nil, nil
  local FOR_E   -- T-017: the load-gate epoch the overrides were synced in
  local PIN = {}   -- town_sid -> { fid, tag }: a variant asked for by another module (W.request), kept while the town has no model owner

  local function native() return rawget(_G, "KMM_Native") end
  local function nat_ok()
    local n = native()
    if type(n) ~= "table" then return false end
    local ok, a = pcall(function() return n.available end)
    return ok and a == true
  end
  local function wlog(msg) pcall(function() _G.KMM_Conductor.guard_log(msg) end) end
  local function get_lut()
    if LUT then return LUT end
    if lut_tried then return nil end
    lut_tried = true
    local cands = {}
    if KC.P.ws and KC.P.ws.lut_path then cands[#cands + 1] = KC.P.ws.lut_path end
    if KC.ROOT then cands[#cands + 1] = KC.ROOT .. "/scripts/modules/kmm_ws_lut.lua" end
    cands[#cands + 1] = KMM_ROOT("C:/KenshiModMap/build/KMM_Conductor/scripts/modules/kmm_ws_lut.lua")
    for _, p in ipairs(cands) do
      local txt = KC.read_file(p)
      local LS = rawget(_G, "loadstring") or rawget(_G, "load")
      if txt and LS then
        local okc, f = pcall(LS, txt, "@kmm_ws_lut")
        if okc and f then
          setfenv(f, {})
          local ok, v = pcall(f)
          if ok and type(v) == "table" and v.v == 1 and type(v.T) == "table" and type(v.F) == "table" and type(v.W) == "table" then LUT = v; return v end
        end
      end
    end
    for _, mn in ipairs({ "kmm_ws_lut", "modules.kmm_ws_lut" }) do   -- 2026-11-13: loadstring in game is restricted -> require
      local okr, v = pcall(require, mn)
      if okr and type(v) == "table" and v.v == 1 and type(v.T) == "table" and type(v.F) == "table" and type(v.W) == "table" then LUT = v; return v end
    end
    return nil
  end

  local function leader_fate(npc)   -- "k" killed, "c" captured (by the conductor model), nil - alive
    local r = KC.S.resolved and KC.S.resolved[npc]
    if r == "leader_killed" then return "k" elseif r == "leader_captured" then return "c" end
    local id = KC.S.pending and KC.S.pending[npc]
    if id then
      for i = #KC.S.events, 1, -1 do
        local ev = KC.S.events[i]
        if ev.id == id then return ev.type == "leader_killed" and "k" or "c" end
      end
    end
    return nil
  end

  local function owner_map()
    local m = {}
    for fid, f in pairs(KC.S.F) do if f.alive then for t in pairs(f.towns) do m[t] = fid end end end
    return m
  end

  local function check(t, v, own)   -- true | false, reason
    if v.r then return false, "risky" end
    local mine = APPLIED[t] and APPLIED[t].ws
    local c = v.c
    for i = 1, #c, 2 do
      local sid, want = LUT.W[c[i]], (c[i + 1] == 1)
      local cur = WSV[sid]
      if cur and cur.want ~= want and (cur.n - ((mine and mine[sid] ~= nil) and 1 or 0)) > 0 then return false, "ws_conflict" end
    end
    local x = v.x
    if x then
      for i = 1, #x, 2 do
        if own[x[i]] ~= LUT.F[x[i + 1]] then return false, "other_town" end
      end
    end
    local d = v.d
    if d then
      for i = 1, #d, 2 do
        local fa = leader_fate(LUT.N[d[i]])
        if not fa or (d[i + 1] ~= "x" and fa ~= d[i + 1]) then return false, "risky_npc" end
      end
    end
    if v.a then
      for _, ni in ipairs(v.a) do if leader_fate(LUT.N[ni]) then return false, "dead_leader" end end
    end
    return true
  end

  local function eval(t, fid, own)   -- variant | nil, reason
    local list = LUT.T[t]
    if not list then return nil, "no_variant" end
    local why, any
    for _, v in ipairs(list) do
      if LUT.F[v.o] == fid then
        any = true
        local ok, w2 = check(t, v, own)
        if ok then return v end
        why = why or w2
      end
    end
    if not any then return nil, "no_variant" end
    return nil, why
  end

  local function release(t, why)
    local a = APPLIED[t]
    if not a then return end
    APPLIED[t] = nil
    local N = native()
    for sid in pairs(a.ws) do
      local e = WSV[sid]
      if e then
        e.n = e.n - 1
        if e.n <= 0 then WSV[sid] = nil; if N then pcall(N.ws_clear, sid) end end
      end
    end
    ST.cleared = ST.cleared + 1
    KC.emit({ type = "ws_cleared", town_sid = t, town_name = KC.TOWN_NAME[t] or t, owner = a.fid, reason = why })
  end

  local function apply(t, fid, v)   -- true | false
    local N = native()
    local set, fresh, n = {}, {}, 0
    local c = v.c
    for i = 1, #c, 2 do
      local sid, want = LUT.W[c[i]], (c[i + 1] == 1)
      local pok, okset = pcall(N.ws_set, sid, want)
      if not pok then okset = nil end
      if okset ~= true then
        for _, f in ipairs(fresh) do pcall(N.ws_clear, f) end
        ST.native_fail = ST.native_fail + 1
        if ST.native_fail >= 3 then OFF = true; wlog("ws link disabled until restart: ws_set failed 3 times") end
        return false
      end
      if not WSV[sid] then fresh[#fresh + 1] = sid end
      set[sid] = want; n = n + 1
    end
    for sid, want in pairs(set) do
      local e = WSV[sid]
      if not e then e = { want = want, n = 0 }; WSV[sid] = e end
      e.n = e.n + 1
    end
    APPLIED[t] = { fid = fid, ws = set, v = v }
    WAS_APPLIED[t] = true
    ST.applied = ST.applied + 1
    KC.emit({ type = "ws_applied", town_sid = t, town_name = KC.TOWN_NAME[t] or t, owner = fid, states = n })
    return true
  end

  local function skip(t, fid, why)
    STATUS[t] = why
    SKIPPED[t] = fid
    local key = t .. "|" .. tostring(fid) .. "|" .. why
    if SKEY[key] then return end
    SKEY[key] = true
    ST.skip[why] = (ST.skip[why] or 0) + 1
    KC.emit({ type = "ws_skip", town_sid = t, town_name = KC.TOWN_NAME[t] or t, owner = fid, reason = why })
  end

  local function pass()
    ST.passes = ST.passes + 1
    local own = owner_map()
    if not TOWN_KEYS then TOWN_KEYS = KC.sorted_keys(KC.CFG.town_info or {}) end
    local changed, todo = {}, {}
    for _, t in ipairs(TOWN_KEYS) do
      local k = own[t] or ((KC.S.free and KC.S.free[t]) and "~free" or "~none")
      if SEEN[t] ~= k then SEEN[t] = k; changed[t] = true; todo[t] = true end
    end
    for t in pairs(SKIPPED) do todo[t] = true end
    for t in pairs(APPLIED) do todo[t] = true end
    for t in pairs(PIN) do todo[t] = true end
    local list = KC.sorted_keys(todo)
        -- 1) remove what returned to the original owner / became free / stopped being safe
    local want_var = {}
    for _, t in ipairs(list) do
      local pin = PIN[t]
      if pin and own[t] then PIN[t] = nil; pin = nil end   -- a model owner now decides the variant
      local fid = own[t] or (pin and pin.fid)
      local target = fid and (pin or fid ~= KC.ORIG_OWNER[t])
      local a = APPLIED[t]
      if not target then
        if a then release(t, fid and "returned" or "free") end
        SKIPPED[t] = nil; STATUS[t] = nil
      else
        if a and (a.fid ~= fid or not check(t, a.v, own)) then release(t, "revalidate") end
        want_var[#want_var + 1] = t
      end
    end
        -- 2) apply
    for _, t in ipairs(want_var) do
      local fid = own[t] or (PIN[t] and PIN[t].fid)
      if changed[t] then ST.changes = ST.changes + 1 end
      if APPLIED[t] and APPLIED[t].fid == fid then
        STATUS[t] = "applied"
      else
        if not get_lut() then OFF = true; wlog("ws link disabled until restart: kmm_ws_lut.lua not readable"); return end
        local was_skipped = SKIPPED[t] ~= nil
        local v, why = eval(t, fid, own)
        if v then
          SKIPPED[t] = nil
          if apply(t, fid, v) then
            if PIN[t] and not PIN[t].told then
              PIN[t].told = true
              KC.gstat("town_variants")
              KC.log(string.format("town_variant: %s -> %s (%s) acted town_variant", KC.TOWN_NAME[t] or t, KC.name(fid), PIN[t].tag or "?"))
            end
            STATUS[t] = "applied"
            if was_skipped and not changed[t] then ST.applied_retry = ST.applied_retry + 1 end
          else skip(t, fid, "native_fail") end
        elseif why == "no_variant" then
          SKIPPED[t] = nil
          STATUS[t] = "no_variant"
          if changed[t] then ST.no_variant = ST.no_variant + 1 end
        else skip(t, fid, why) end
      end
    end
  end

  -- D2 (docs/modules/runtime/conductor.md "D merge"): own "KMM fall <leader>" states (LUT.L, tools/streams/ws_own.py fall_twins) open the twins of the
  -- spawns that the mods gate on that leader's death. True while the model holds the fall and the engine NPC still lives: a pending far kill or capture,
  -- or a resolved capture. Once the leader is really dead (materialized or real) the state closes and the mods' own spawn takes over. Overrides are not
  -- saved: sync() empties FALLSET after ws_clear_all, the next pass opens again. Engine calls: ws_set on a change only (0 per load without a fall).
  local FALLSET = {}   -- own ws sid -> true while set
  local function fallen(npc)
    local S = KC.S
    local id = S.pending and S.pending[npc]
    if id then
      for i = #(S.events or {}), 1, -1 do
        local ev = S.events[i]
        if ev.id == id then return ev.type == "leader_killed" or ev.type == "leader_captured" end
      end
      return false
    end
    return S.resolved ~= nil and S.resolved[npc] == "leader_captured"
  end
  local function falls_pass()
    if KC.P.ws and KC.P.ws.fall_twins == false then return end
    local N = native()
    local lut = get_lut()
    local L = lut and lut.L
    if not (N and L and next(L)) then return end
    for _, npc in ipairs(KC.sorted_keys(L)) do
      local sid = lut.W[L[npc]]
      local want = fallen(npc)
      if want and not FALLSET[sid] then
        local pok, okset = pcall(N.ws_set, sid, true)
        if not pok then okset = nil end
        if okset == true then
          FALLSET[sid] = true
          ST.fall_open = (ST.fall_open or 0) + 1
          KC.gstat("fall_twins")
          local nm = npc
          for _, c in ipairs(KC.CFG.towns or {}) do if c.leader_sid == npc then nm = c.leader_name or npc; break end end
          KC.log(string.format("fall_twin: %s fell far away, twin spawns open on %s acted fall_twin", tostring(nm), sid))
        else
          ST.native_fail = ST.native_fail + 1
          if ST.native_fail >= 3 then OFF = true; wlog("ws link disabled until restart: ws_set failed 3 times") end
        end
      elseif not want and FALLSET[sid] then
        FALLSET[sid] = nil
        pcall(N.ws_clear, sid)
        ST.fall_close = (ST.fall_close or 0) + 1
      end
    end
  end

  local function sync()   -- a new load / a new world: plugin overrides are not in the save - reset and recount
    local had = FOR_S ~= nil   -- a world was loaded before: its pins go (the first sync keeps requests made before it)
    FOR_S, FOR_E = KC.S, KC.GL.epoch()
    ST.syncs = ST.syncs + 1
    APPLIED, WSV, SEEN, SKIPPED, SKEY, STATUS, WAS_APPLIED = {}, {}, {}, {}, {}, {}, {}
    FALLSET = {}
    if had then PIN = {} end   -- pins of another save loaded in this session do not carry over; founded sites of this save get theirs back below
    ACTIVE = nat_ok()
    if not ACTIVE then return end
    pcall(native().ws_clear_all)
    for t in pairs(KC.CFG.town_info or {}) do SEEN[t] = KC.ORIG_OWNER[t] or "~none" end
    for sid, fid in pairs(KC.S.founded or {}) do if not PIN[sid] then PIN[sid] = { fid = fid, tag = "found", told = true } end end   -- overrides are not saved: founded sites get theirs back
    pass()
    falls_pass()
  end

  local function body()
    if not KC.S then return end
    if FOR_S ~= KC.S or FOR_E ~= KC.GL.epoch() then KICK = false; LAST_DAY = math.floor(KC.S.last_day or 0); sync(); return end
    if not ACTIVE then KICK = false; return end
    local day = math.floor(KC.S.last_day or 0)
    if KICK or day ~= LAST_DAY then KICK = false; LAST_DAY = day; pass(); falls_pass() end
  end

  local function run()
    if OFF or RUNNING or not (KC.S and KC.CFG and KC.CFG.town_info) then return end
    if KC.P.ws and KC.P.ws.enabled == false then return end
    RUNNING = true
    local ok, err = pcall(function()
      if rawget(_G, "KMM_Gov") then KMM_Gov.run("conductor_ws", body) else body() end
    end)
    RUNNING = false
    if not ok then
      OFF = true
      wlog("ws link disabled until restart: " .. tostring(err))
      pcall(function() local n = native(); if n then n.ws_clear_all() end end)
    end
  end

  -- API for other modules (Siege: "damaged gate", Fates, ...): W.has_variant(town_sid, fid) -> bool, true when the table holds a variant of that town for that
  -- owner (site or town). W.request(town_sid, fid, tag) -> bool: asks for that variant; applied on the next pass (the model's own owner of the town wins).
  -- W.unrequest(town_sid) drops it. Without the plugin or a variant it only answers false and the caller keeps its own fallback.
  W.has_variant = function(t, fid)
    if OFF or not get_lut() then return false end
    local list = LUT.T[t]
    if not list then return false end
    for _, v in ipairs(list) do if LUT.F[v.o] == fid and not v.r then return true end end
    return false
  end
  W.request = function(t, fid, tag)
    if not (t and fid) or not W.has_variant(t, fid) then return false end
    if PIN[t] and PIN[t].fid == fid then return true end
    PIN[t] = { fid = fid, tag = tag }
    KICK = true
    return true
  end
  W.unrequest = function(t) if PIN[t] then PIN[t] = nil; KICK = true end end
  W.on_event = function() KICK = true end   -- the check itself is at the end of advance (by then leader_outcome has already written S.pending)
  W.tick = function() run() end
  W.reset = function() FOR_S, LUT, lut_tried, OFF, KICK = nil, nil, nil, false, false; PIN = {}; FALLSET = {}; APPLIED, WSV, SEEN, SKIPPED, SKEY, STATUS, WAS_APPLIED = {}, {}, {}, {}, {}, {}, {} end   -- offline test
  W.inject = function(t) LUT = t; lut_tried = true end
  W.status = function(t) return STATUS[t] end
  W.was_applied = function(t) return WAS_APPLIED[t] == true end
  W.stats = function()
    local out = {}
    for k, v in pairs(ST) do if k ~= "skip" then out[k] = v end end
    out.skip = {}
    for k, v in pairs(ST.skip) do out.skip[k] = v end
    out.active, out.off = ACTIVE and true or false, OFF and true or false
    local fin = {}
    for _, st in pairs(STATUS) do fin[st] = (fin[st] or 0) + 1 end
    out.final = fin
    local na, nw = 0, 0
    for _ in pairs(APPLIED) do na = na + 1 end
    for _ in pairs(WSV) do nw = nw + 1 end
    out.applied_now, out.ws_now = na, nw
    return out
  end
  W.applied = function() local o = {}; for t, a in pairs(APPLIED) do o[t] = a.fid end; return o end
end

---------------------------------------------------------------------------------------------- TRIBES: cannibal tribes (T-012 step 5)
-- Reactive World tribes are model factions (townless, savage; rules/conductor_world.json factions[*].tribe, section tribes). The start of relations is
-- written by data (KMM_Behavior: tools/streams/behavior.py tribes_seed), and the conductor writes only changes:
--   * a raid between tribes (action raid/attack_repelled of the model, add_rel -8/-5) - line `tribes: a-b old->new why=raid`;
--   * capture of a village by a horde: the RW world state "<chief> Okay" is lost while the warlord lives, and the tribe's village goes to the horde's variant
--     (data: tribes.takeovers = tribe -> horde -> town variants). Next to the core, the horde's FactionWarMgr.myTowns is read once per tick [?: what
--     lies in myTowns for a town variant is not confirmed in game]. The tribe takes the horde's side: the pair with the horde not below takeover_rel,
--     with the horde's other tribes not below takeover_mates, with a foreign horde and its tribes not above rival (-60). why=takeover;
--   * death of the warlord (the horde left the model or its tribes lost villages to the Remnants): the horde's tribes drift apart from each other,
--     drift_per_week per week down to drift_floor. why=warlord dead.
-- Neighbours in a town (KC.cohab_peace) do not fight: a pair dropping below 0 is skipped for them. Tribes conclude no treaties (KC.GL.banned).
do
local TR = {}
KC.TR = TR
function TR.cfg() local c = KC.CFG and KC.CFG.tribes; return (type(c) == "table" and type(c.members) == "table") and c or nil end
function TR.is_member(fid) local c = TR.cfg(); return c ~= nil and fid ~= nil and c.members[fid] ~= nil end
function TR.dyn() local c = TR.cfg(); local d = c and c.dynamics or {}; return d end
function TR.st()
  local S = KC.S
  if type(S.tribes) ~= "table" then S.tribes = {} end
  local t = S.tribes
  if type(t.taken) ~= "table" then t.taken = {} end   -- tribe -> the horde that got its village
  if type(t.dead) ~= "table" then t.dead = {} end     -- horde -> game day the warlord was declared dead
  if type(t.drift) ~= "table" then t.drift = {} end   -- horde -> day of the last drift step
  if type(t.seen) ~= "table" then t.seen = {} end     -- pair -> value at the previous read (for the old->new line)
  return t
end
local function pkey(a, b) if a < b then return a .. "|" .. b end return b .. "|" .. a end
local function plog(a, b, old, new, why)
  KC.S.stats.tribe_changes = (KC.S.stats.tribe_changes or 0) + 1
  KC.sub_log(string.format("tribes: %s-%s %d->%d why=%s", KC.name(a), KC.name(b), old, new, why))
end
local function cohab(a, b) return KC.GL and KC.GL.rs_target and select(2, KC.GL.rs_target(a, b, -1)) and true or false end
-- one pair to value `new` (clamped), a neighbour pair never goes below 0; true when it changed
function TR.set(a, b, new, why)
  if not (KC.S.F[a] and KC.S.F[b]) or a == b then return false end
  new = KC.clamp(math.floor(new + 0.5), -100, 100)
  if new < 0 and cohab(a, b) then new = 0 end
  local old = KC.rel(a, b)
  if old == new then TR.st().seen[pkey(a, b)] = new; return false end
  KC.set_rel(a, b, new)
  TR.st().seen[pkey(a, b)] = new
  plog(a, b, old, new, why)
  return true
end
-- tribes of a horde, and the horde of a tribe
function TR.horde_of(fid)
  local m = TR.cfg().members[fid]
  if not m then return nil end
  if m.role == "horde" then return fid end
  return m.horde
end
function TR.mates(h) local c = TR.cfg(); return (c.hordes and c.hordes[h]) or {} end
-- the village of tribe t went to horde h: t stands on the side of h
function TR.takeover(t, h)
  local D = TR.dyn()
  local st = TR.st()
  if st.taken[t] == h then return end
  st.taken[t] = h
  KC.sub_log(string.format("tribes: %s taken by %s (village changed hands)", KC.name(t), KC.name(h)))
  local n = 0
  local function up(a, b, v) if KC.rel(a, b) < v and TR.set(a, b, v, "takeover") then n = n + 1 end end
  local function down(a, b, v) if KC.rel(a, b) > v and TR.set(a, b, v, "takeover") then n = n + 1 end end
  up(t, h, D.takeover_rel or 30)
  for _, m in ipairs(TR.mates(h)) do if m ~= t then up(t, m, D.takeover_mates or 15) end end
  for g in pairs(TR.cfg().hordes or {}) do
    if g ~= h then
      down(t, g, D.rival or -60)
      for _, m in ipairs(TR.mates(g)) do if m ~= t then down(t, m, D.rival or -60) end end
    end
  end
  KC.S.stats.tribe_takeovers = (KC.S.stats.tribe_takeovers or 0) + 1
  return n
end
-- the warlord of horde h is dead: his tribes drift apart
function TR.warlord_dead(h, src)
  local st = TR.st()
  if st.dead[h] then return end
  st.dead[h] = KC.DAY
  st.drift[h] = KC.DAY - (TR.dyn().week_days or 7)   -- first step at once
  KC.sub_log(string.format("tribes: warlord of %s dead (%s)", KC.name(h), tostring(src)))
end
function TR.drift_step()
  local st, D = TR.st(), TR.dyn()
  local wk, per, floor = D.week_days or 7, D.drift_per_week or -20, D.drift_floor or -60
  for h, day in pairs(st.dead) do
    if KC.DAY - (st.drift[h] or day) >= wk then
      st.drift[h] = KC.DAY
      local ts = TR.mates(h)
      for i = 1, #ts do
        for j = i + 1, #ts do
          local a, b = ts[i], ts[j]
          if KC.S.F[a] and KC.S.F[b] then
            local cur = KC.rel(a, b)
            if cur > floor then TR.set(a, b, math.max(floor, cur + per), "warlord dead") end
          end
        end
      end
    end
  end
end
-- engine read: the towns a faction holds (stringIDs). nil when there is no engine or the call fails
function TR.held(fid)
  local function probe(status, n, sid, source)
    if TR.probed or (status == "ok" and n == 0) then return end
    TR.probed = true
    KC.sub_log(string.format("tribes: myTowns probe faction=%s status=%s count=%s sample=%s source=%s",
      tostring(KC.name(fid)), tostring(status), tostring(n), tostring(sid or "-"), tostring(source or "-")))
  end
  local fo = KC.faction_obj(fid)
  if not fo then probe("faction-missing", "-", "-", "-"); return nil end
  local okl, list = pcall(function() return fo.warMgr and fo.warMgr.myTowns end)
  if not (okl and list) then probe(okl and "missing" or "read-error", "-", "-", "-"); return nil end
  local okn, n = pcall(function() return #list end)
  if not (okn and type(n) == "number") then probe("length-error", "-", "-", "-"); return nil end
  local out = {}
  local sample, source
  for i = 1, math.min(n, 48) do
    local t
    local okt, sid, from = pcall(function()
      t = list[i]
      if not t then return nil, nil end
      local okg, gd = pcall(function() return t:getGameData() end)
      if okg and gd and gd.stringID then return gd.stringID, "getGameData" end
      local okd, data = pcall(function() return t.data end)
      if okd and data then return data.stringID, "data" end
      return nil, okg and "no-stringID" or "getGameData-error"
    end)
    if not sample and okt then sample, source = sid or (n > 0 and "no-stringID" or "empty"), from end
    if okt and sid then out[sid] = true end
    local okr, replacement_sid = pcall(function()
      local tw = t:isTown()
      return tw and tw.replacementTown and tw.replacementTown.stringID
    end)
    if okr and type(replacement_sid) == "string" then out[replacement_sid] = true end
  end
  probe("ok", n, sample or (n > 0 and "no-stringID" or "empty"), source or "-")
  return out
end
function TR.scan_towns()
  local c, st = TR.cfg(), TR.st()
  local held = {}
  for h in pairs(c.hordes or {}) do held[h] = TR.held(h) end
  for t, byh in pairs(c.takeovers or {}) do
    if KC.S.F[t] and not st.taken[t] then
      for h, towns in pairs(byh) do
        local hs = held[h]
        if hs then for _, sid in ipairs(towns) do if hs[sid] then TR.takeover(t, h); break end end end
        if st.taken[t] then break end
      end
    end
  end
  if c.remnants and next(c.remnant_towns or {}) then   -- the remnants hold a village of a horde's tribe: chief and warlord are gone
    local rs = TR.held(c.remnants)
    if rs then
      for t, towns in pairs(c.remnant_towns) do
        local h = TR.horde_of(t)
        if h and not st.dead[h] then
          for _, sid in ipairs(towns) do if rs[sid] then TR.warlord_dead(h, "remnants hold " .. tostring(sid)); break end end
        end
      end
    end
  end
end
function TR.step()
  if not (TR.cfg() and KC.S) then return end
  local c, st = TR.cfg(), TR.st()
  for h in pairs(c.hordes or {}) do   -- a horde that left the model is a dead warlord
    local f = KC.S.F[h]
    if f and f.alive == false and not st.dead[h] and not f.sleeper then TR.warlord_dead(h, "faction fell") end
  end
  KC.xsafe("tribes_towns", TR.scan_towns)
  TR.drift_step()
  local ids = {}
  for fid in pairs(c.members) do if KC.S.F[fid] then ids[#ids + 1] = fid end end
  table.sort(ids)
  for i = 1, #ids do for j = i + 1, #ids do st.seen[pkey(ids[i], ids[j])] = KC.rel(ids[i], ids[j]) end end
end
-- raids between tribes: the model lowered the pair (act raid: -8 won, -5 repelled) before the event
for _, e in ipairs({ { "raid", 8 }, { "attack_repelled", 5 }, { "joint_raid", 6 } }) do
  KC.subscribe(e[1], function(ev)
    if not (TR.cfg() and KC.S and TR.is_member(ev.a) and TR.is_member(ev.b)) then return end
    local st = TR.st()
    local now = KC.rel(ev.a, ev.b)
    local old = st.seen[pkey(ev.a, ev.b)] or math.min(100, now + e[2])
    if now ~= old then plog(ev.a, ev.b, old, now, "raid") end
    st.seen[pkey(ev.a, ev.b)] = now
  end)
end
KC.subscribe("faction_fell", function(ev)
  if TR.cfg() and KC.S and ev.a and TR.cfg().hordes and TR.cfg().hordes[ev.a] then TR.warlord_dead(ev.a, "faction_fell") end
end)
end

function KC.ensure_slots(s)   -- old state (before stores/town) gets empty slots at load
  if type(s.stock) ~= "table" then s.stock = {} end
  if type(s.town) ~= "table" then s.town = {} end
  if type(s.loot) ~= "table" then s.loot = {} end
  if type(s.ambush) ~= "table" then s.ambush = {} end
  if type(s.l2) ~= "table" then s.l2 = {} end
  if type(s.roads) ~= "table" then s.roads = {} end
  for _, k in ipairs({ "danger", "founded", "hire", "shield" }) do if type(s[k]) ~= "table" then s[k] = {} end end   -- GOALS
  if type(s.tribes) ~= "table" then s.tribes = {} end   -- T-012 step 5: tribes of the cannibals (KC.TR)
end
end
if KC._BOOT then KC._BOOT() end
