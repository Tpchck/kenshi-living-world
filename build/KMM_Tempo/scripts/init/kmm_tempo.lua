-- KMM_Tempo v1.1 (2026-11-13) — ходьба/бег имеют смысл: усталость от бега (игрок), шаг/трусца отрядов NPC, живой голод NPC через ваниль (блок HUNGER).
-- Игрок: накопитель усталости 0..1 на персонажа. Бег копит (быстрее с весом и ранами), трусца почти нейтральна, шаг/стоянка снимают.
--   Эффект мягкий: moveSpeed (CharStats) умножается на 1 - slow_max*плавная_ступень(усталость выше порога), slow_max <= 0.15 (жёсткий потолок в коде).
--   Усталость тратит ванильный голод (MedicalSystem.hunger): направление шкалы — hunger_dir (калибровка по игроку, блок HUNGER);
--   ниже hunger_floor от полной шкалы не тратит (голодный старт Castaway не уходит в спираль).
--   Время — ИГРОВОЕ (GameWorld:getTimeStamp_inGameHours():getTotalDays()), x1-x5 и пауза согласованы; в паузе dt = 0.
-- NPC: Platoon.speedOverride (RW, MoveSpeed): город -> WALK, вне города — ванильная скорость; бой/раненые/игроковые отряды не трогаем,
--   исходное значение возвращается.
--   Данные берёт из общего снимка KMM_Gov.snapshot (не сканирует сам; нет снимка — NPC-часть пропускает такт).
-- КАССА (R3): касса торговца (ванильные деньги отряда) идёт к цели «богатство города» (население, беспорядки, еда, осада, товар, процветание фракции) — блок till.
-- ПОЛКИ (U4): торговцы-жители города пополняют лавку реже в бедном/осаждённом/голодном городе и чаще в богатом — сдвиг ванильной метки traderInventoryRefreshTime (блок restock).
-- Безотказность: ленивый старт, pcall везде, каждая функция отключается сама (причина -> logs/tempo.log), наружу ошибок нет.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local TAG = "[KMM_Tempo] "
local CFG = {
  enabled = true,
  player_fatigue = true, player_slow = true, player_hunger = true, npc_pace = true,
  log_path = KMM_ROOT("C:/KenshiModMap/logs/tempo.log"), debug_log = KMM_ROOT("C:/KenshiModMap/logs/debug.log"),
  start_delay_seconds = 8, start_delay_polls = 8,
  poll_seconds = 1.0, npc_seconds = 2.0, npc_per_tick = 16,
  max_dt_hours = 2.0,
  -- усталость, единиц/игровой час. 23.11 (плейтест 22.11: полная усталость за ~3 ч бега): полный набор — ~16 ч чистого бега без груза
  -- (около суток пути с редкими привалами), груз и раны ускоряют; отдых снимает полную за ~4 ч, шаг — за ~12 ч
  run_rate = 0.06, jog_rate = 0.01, walk_rate = -0.08, rest_rate = -0.25,
  grouped_moving = true, grouped_run_share = 0.8,          -- приказ GROUPED/NO_SPEED_CHANGE в движении: скорость >= доли наблюдённого бега -> бег, иначе трусца (не отдых)
  weight_ref = 80, weight_gain = 0.5, wound_gain = 1.0,    -- множитель накопления: 1 + weight_gain*min(1,вес/ref) + wound_gain*(1-injMult)
  move_threshold = 0.3,                                    -- getMovementSpeed() ниже -> стоит
  -- эффект
  slow_threshold = 0.5, slow_max = 0.12,                    -- <= 0.15 жёстко
  skip_caged = true, cage_recheck_h = 2,   -- 30.11: a captive starves like everyone: Tempo drains it but never gives it a meal (the keeper feeds) (read: KMM_Gov.captive, re-read at most every cage_recheck_h game hours)
  hunger_extra = 0, hunger_floor = 0.33,   -- T-010 (4): 0 = Tempo does not drain the player's hunger (the Metabolic Traversal plugin owns hunger from running, vanilla does the rest); fatigue and slowdown stay. >0 = old own drain                -- доля шкалы hunger/игровой час при полной усталости (ваниль ~4%/ч); не ниже доли шкалы
  hunger_scale_obs = true,                                 -- 23.11: шкала голода — наблюдённый максимум у персонажей игрока (в игре ~3, не 300); до калибровки свой расход не идёт
  -- NPC
  town_speed = 0,                                          -- MoveSpeed.WALK в городе
  log_day_summary = true,
  -- HUNGER (NPC): живой голод через ваниль. Поле MedicalSystem.hunger/fed читается и пишется; шкала: hunger_dir=-1 значит «hunger падает, когда голоден», 0..hunger_full.
  -- Направление шкалы справка не указывает: первые hunger_probe_log замеров пишутся в tempo.log (HUNGER probe), при выходе за 0..1.5*full модуль выключается сам.
  -- 19.11 (docs/architecture.md, волна 3): голод городов, касса и полки — своя формула богатства города, выключены; усталость и шаг остаются
  npc_hunger = true, npc_feed = true, slave_hunger = true, protect_unique = true, npc_starve = true,   -- 29.11: batch 1 hunger and feeding on; batch 2 death by hunger on, under the brakes below
  drive_probe = true, drive_mark = true, drive_mark_s = 120,   -- 29.11 eating and shopping drive: one read probe per session (DRIVE probe); drive_mark hands a hungry, food-less NPC with money to the native Tasker::score hook (counted; it biases only if native drive_bias is on)
  pace_opt = true, pace_min = 0.25, pace_max = 8, pace_town_cap = 2, pace_samples = 6, pace_min_h = 0.5,   -- NPC drain follows the pace seen on the player's squad (the playtest's own hunger option, never set here); x2 cap in a town with food, uncapped in the wild
  meal_share = 0.002, meal_day_share = 0.03, meal_store_floor = 0.25,   -- a town meal costs this share of the food norm; the town's meals in a day stay under meal_day_share (the store model already eats per resident-day: no double count); below meal_store_floor of norm no meals (the shelves and the poor keep the rest)
  nodeath_floor = 0.12,                                    -- while npc_starve is off nobody falls below this share of the scale (hungry, never dead)
  hunger_dir = -1, cal_hours = 1, soft_floor = 0.5, hunger_full = 300, starve_hours = 72, vanilla_drain_ok = 0.25,   -- starve_hours = 3 x CONSTANTS.starvation time (FCS: 24 ч на 100 очков; «x3 — время до смерти»), т.е. родная скорость 100/24 в ч; сама константа недоступна из Lua. vanilla_drain_ok: ваниль тратит >= этой доли ожидаемого -> своего расхода нет
  hunger_seconds = 3.0, hunger_per_tick = 24, hunger_min_dt = 0.25, hunger_max_dt = 6.0, hunger_probe_log = 5,
  catchup_max_h = 72, catchup_min_h = 2, catchup_floor = 0.32, catchup_max_bites = 8, away_cap = 600,   -- catch-up of hunger for NPCs unseen for a while: at most 72 game hours, from 2 h, never below 0.32 of the scale (just under the starving line), at most 8 bites from the pack, 600 remembered NPCs
  eat_below = 0.35, meal_restore = 0.45, meal_units = 1,   -- ест, если fed < eat_below*full; порция возвращает meal_restore*full, на складе города -meal_units
  refugee_fed = 0.2,                                       -- famine refugees start at this share of the scale: under the guide's 'starving' line (100 of 300 = 0.33), over the no-death floor (0.12); the DC_STARVING cut itself is not readable from data or Lua [?]
  wild_floor = 0.12,                                       -- вне города и не раб: падает до «голоден», не ниже (смерти нет)
  slave_floor = 0.33, slave_ration_units = 0.5,             -- хозяин кормит минимально: «голоден, но жив»
  slave_caravan = true, slave_loss_days = 3, slave_loss_min = 3, slave_caravan_cd_days = 5, slave_demand_days = 4,   -- убыль рабов фракции-хозяина >= min за days суток -> событие slave_caravan + метка спроса (T.slave_demand), кулдаун cd суток
  starve_grace_h = 6, kill_method = "blood",                -- «blood»: кровь ниже pointOfNoReturn (ваниль-смерть от кровопотери); «declare»: Character:declareDead()
  death_cap_faction = 3, town_pop_min = 0.5, faction_live_min = 25, faction_strength_min = 10, grace_pace_clamp = 4, wild_death_share = 0.5,   -- batch 2 brakes: a faction loses at most 3 a day; no deaths in a town under 0.5 of its base population; none while fewer than 25 of the faction's people are seen; grace shrinks with the measured pace (at most /4) and with the empty store; the wild dies at half the rate
  death_cap_town = 2, death_cap_day = 6,                    -- смертей от голода на город / всего в игровые сутки
  prot_min = 0.25, prot_meal = 0.8, prot_trigger = 0.5,     -- уникальные/торговцы: не ниже prot_min; раз в сутки паёк до prot_meal
  supply_min = 2, supply_max = 4,                           -- порций еды в инвентаре уникального (раз в сутки)
  -- КАССА (R3): касса торговца = богатство города (ванильные деньги отряда, Ownerships:getMoney/setMoney). Заменяет прежнюю подкачку money_min.
  till = true, till_seconds = 4.0, till_per_tick = 12,
  till_base = { city = 10000, town = 4000 }, till_base_cap = 1.5, till_base_lo = { city = 5000, town = 1000 }, till_legendary = {},   -- 30.11: the fixed tills of tools/streams/fix.py (vendor_cash_cap.till: village 1500, town 4000, capital 10000, owner x0.6/1.2 and the engine +-40%) are the base; till_legendary = trader names the till never touches (params.tempo)
  --   -- база кассы: по виду города, но не ниже/выше этого от кассы торговца при первой встрече (? ваниль-касса обычно 2-10 тыс.)
  till_rate = 0.35, till_down_rate = 0.2,                   -- доля разрыва до цели за игровые сутки: вверх (подвоз денег) / вниз (налоги, расходы города)
  till_visit_days = 1, till_max_gap = 5,                    -- первая встреча в сессии = визит игрока: шаг за till_visit_days суток; догон за пропуск не больше till_max_gap суток
  till_max = 25000, till_min_delta = 25,                    -- цель не выше till_max; мелкие изменения не пишем
  till_w_min = 0.08, till_w_max = 1.5, till_siege = 0.35,  -- пределы множителя богатства (разграбленный город почти пуст); осада режет кассу
  till_poor = 0.35, till_probe_log = 3,                     -- касса ниже till_poor*базы -> маркер TILL poor; первые N значений процветания фракции -> TILL probe
  till_goods = { "lux", "metal", "weapons", "armor", "med", "drugs" },   -- товарные полки KMM_Stock: избыток = торговый город богаче
  -- ПОЛКИ (U4): темп пополнения лавки торговца-жителя = богатство города w (как у кассы); двигаем только ванильную метку Platoon.traderInventoryRefreshTime.
  restock = true, restock_seconds = 5.0, restock_per_tick = 12,
  restock_period_h = 16,                                    -- vendors refresh time торговцев (economy.json vendor_turnover: 24 -> 16 ч); из Lua шаблон не читаем
  restock_m_min = 0.25, restock_m_max = 1.5, restock_dead = 0.1,   -- темп: 0.25 = вчетверо реже (~64 ч), 1.5 = в полтора раза чаще (~11 ч); |m-1| < dead -> ваниль
  restock_smooth = 0.5, restock_min_shift_h = 1.0,          -- доля шага темпа города к цели за сутки; сдвиг мельче часа не пишем
  restock_plaus_h = 72, restock_arm_reads = 3, restock_jump_h = 36,   -- окно правдоподобия метки (ч от «сейчас»); чтений до первой записи; скачок времени -> заново наблюдать
  restock_forget_days = 10, restock_probe_log = 4,          -- забыть платун без встречи N суток; первые N платунов -> RESTOCK probe (метка, дом, житель)
  exertion_gain = 0.6,                                      -- мост усталости: вклад ванильного calculateHungerMult (бег+вес) вместо своего веса
}
local SLOW_CAP = 0.15
local DISABLED = {}
local RT = { ready = false, polls = 0, t_start = nil, t_poll = nil, t_npc = nil, last_h = nil, day = nil,
  chars = {}, npc = {}, cursor = 0,
  stats = { polls = 0, npc_ticks = 0, npc_set = 0, npc_restore = 0, max_fat = 0, min_mult = 1, run_h = 0, rest_h = 0 } }
KMM_Tempo = rawget(_G, "KMM_Tempo") or {}
local T = KMM_Tempo
T.cfg, T._rt, T._disabled = CFG, RT, DISABLED

local function klog(m) m = TAG .. tostring(m); if not (KenshiLua and pcall(function() KenshiLua.log(m) end)) then print(m) end end
local function append(path, line)
  local ok, f = pcall(io.open, path, "a")
  if ok and f then f:write(line, "\n"); f:close(); return true end
  return false
end
local function tlog(msg) append(CFG.log_path, os.date("%Y-%m-%d %H:%M:%S") .. " " .. tostring(msg)) end
-- HEALTH (2026-11-15): отказ механики -> реестр ядра KMM_Gov (ключ KMM_Tempo.<имя>): пауза 1/5/30 мин и повтор.
-- DISABLED — только навсегда: forever (запись не применилась — поле/API не то) или нет Gov (прежнее поведение).
local function GOV() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
local function paused(name)
  local g = GOV(); if not g then return false end
  local ok, up = pcall(g.h_up, "KMM_Tempo." .. name)
  return ok and up == false
end
local PAUSED = {}   -- имена на паузе реестра (для T.status().paused)
local function disable(name, why, forever)
  if DISABLED[name] or paused(name) then return end
  local g, p = GOV(), nil
  if g and not forever then local ok, r = pcall(g.h_fail, "KMM_Tempo." .. name, why); if ok then p = r end end
  if type(p) == "number" then
    PAUSED[name] = true
    tlog("PAUSED " .. name .. " " .. p .. " s: " .. tostring(why)); klog("paused " .. name .. " " .. p .. " s: " .. tostring(why))
    pcall(append, CFG.debug_log, os.date("%Y-%m-%d %H:%M:%S") .. " " .. TAG .. name .. " failed, retry in " .. p .. " s: " .. tostring(why))
    return
  end
  if forever and g and type(g.h_off) == "function" then pcall(g.h_off, "KMM_Tempo." .. name, why, "noeffect") end
  DISABLED[name] = tostring(why)
  tlog("DISABLED " .. name .. ": " .. tostring(why)); klog("disabled " .. name .. ": " .. tostring(why))
  pcall(append, CFG.debug_log, os.date("%Y-%m-%d %H:%M:%S") .. " " .. TAG .. "disabled " .. name .. ": " .. tostring(why))
end
local function on(name) return CFG[name] and not DISABLED[name] and not paused(name) end
local function game_hours()
  local ok, d = pcall(function() return getGameWorld():getTimeStamp_inGameHours():getTotalDays() end)
  if ok and type(d) == "number" then return d * 24 end
  return nil
end
local function clamp(v, a, b) if v < a then return a elseif v > b then return b end return v end

---------------------------------------------------------------------------------------------- игрок
function T.slow_mult(f)   -- плавная ступень; всегда в [1-SLOW_CAP, 1]
  local smax = math.min(CFG.slow_max, SLOW_CAP)
  local x = clamp((f - CFG.slow_threshold) / math.max(1e-6, 1 - CFG.slow_threshold), 0, 1)
  return 1 - smax * x * x * (3 - 2 * x)
end

function T.hkey(ch)   -- ключ персонажа между опросами: hand:toString(); tostring(hand) у sol2 — адрес новой userdata на каждый вызов (ревью 2026-11-15)
  local h = ch:getHandle()
  local ok, s = pcall(function() return h:toString() end)
  if ok and type(s) == "string" then return s end
  return tostring(h)   -- офлайн-заглушки без toString
end
local function char_state(ch)
  local ok, key = pcall(T.hkey, ch)
  if not ok or not key then return nil end
  local s = RT.chars[key]
  if not s then s = { f = 0 }; RT.chars[key] = s end
  s.seen = RT.polls
  return s
end

local function player_one(ch, dt)
  local s = char_state(ch); if not s then return end
  local okd, dead = pcall(ch.isDead, ch); if okd and dead then return end
  if on("player_fatigue") then
    local ok, err = pcall(function()
      local spd = ch:getMovementSpeed() or 0
      local ord = ch:getMovementSpeedOrders()
      local rate
      if spd < CFG.move_threshold then rate = CFG.rest_rate
      elseif ord == 2 then
        local mult = 1
        -- мост: ваниль уже связывает нагрузку и бег с голодом (CharStats:calculateHungerMult, ENCUMBRANCE_HUNGER_RATE); берём её, свой вес — запасной путь
        local okh, hm = pcall(function() return ch:getStats():calculateHungerMult() end)
        if okh and type(hm) == "number" then mult = mult + CFG.exertion_gain * clamp(hm - 1, 0, 2)
        else
          local okw, w = pcall(function() return ch:getInventory():getTotalWeight() end)
          if okw and type(w) == "number" then mult = mult + CFG.weight_gain * clamp(w / CFG.weight_ref, 0, 1) end
        end
        local oki, im = pcall(function() return ch:getMedical():getMovementSpeedInjuryMultiplier() end)
        if oki and type(im) == "number" then mult = mult + CFG.wound_gain * clamp(1 - im, 0, 1) end
        rate = CFG.run_rate * mult
        if spd > (s.vrun or 0) then s.vrun = spd end   -- наблюдённая скорость бега этого персонажа
      elseif ord == 1 then rate = CFG.jog_rate
      elseif (ord == 3 or ord == 4) and CFG.grouped_moving ~= false then
        -- в строю (GROUPED) и NO_SPEED_CHANGE отряд идёт темпом приказа вожака: по своей скорости против наблюдённого бега
        rate = (s.vrun and spd >= CFG.grouped_run_share * s.vrun) and CFG.run_rate or CFG.jog_rate
        RT.stats.grouped_h = (RT.stats.grouped_h or 0) + dt
      else rate = CFG.walk_rate end
      s.f = clamp(s.f + rate * dt, 0, 1)
      if rate > 0 then RT.stats.run_h = RT.stats.run_h + dt else RT.stats.rest_h = RT.stats.rest_h + dt end
      if s.f > RT.stats.max_fat then RT.stats.max_fat = s.f end
      RT.stats.ch_h = (RT.stats.ch_h or 0) + dt
      if s.f > CFG.slow_threshold then RT.stats.slow_ch_h = (RT.stats.slow_ch_h or 0) + dt end
    end)
    if not ok then disable("player_fatigue", err); return end
  end
  if on("player_slow") then
    local ok, err = pcall(function()
      local st = ch:getStats()
      local cur = st.moveSpeed
      if type(cur) ~= "number" then error("CharStats.moveSpeed is " .. type(cur)) end
      if s.written and math.abs(cur - s.written) < 1e-6 then cur = s.base or cur end   -- наше значение: база прежняя, иначе движок пересчитал
      s.base = cur
      local m = on("player_fatigue") and T.slow_mult(s.f) or 1
      if m < 1 or s.written then
        local nv = cur * m
        st.moveSpeed = nv
        local back = st.moveSpeed
        if type(back) ~= "number" or math.abs(back - nv) > 1e-3 * math.max(1, nv) then error("moveSpeed write not applied: " .. tostring(back) .. " vs " .. tostring(nv)) end
        s.written = (m < 1) and nv or nil
      end
      if m < RT.stats.min_mult then RT.stats.min_mult = m end
    end)
    if not ok then
      disable("player_slow", err)
      pcall(function() if s.written and s.base then ch:getStats().moveSpeed = s.base end end)
    end
  end
  if on("player_hunger") and CFG.hunger_extra ~= 0 and s.f > CFG.slow_threshold and (RT.hcal or CFG.hunger_scale_obs == false) then
    local ok, err = pcall(function()
      local med = ch:getMedical()
      local h = med.hunger
      if type(h) ~= "number" then error("MedicalSystem.hunger is " .. type(h)) end
      local full = CFG.hunger_full
      local fed = CFG.hunger_dir < 0 and h or (full - h)   -- сытость по откалиброванной шкале
      local floor = CFG.hunger_floor * full
      if fed <= floor then return end
      local x = (s.f - CFG.slow_threshold) / (1 - CFG.slow_threshold)
      local v = math.max(floor, fed - CFG.hunger_extra * full * x * dt)
      med.hunger = CFG.hunger_dir < 0 and v or (full - v)
    end)
    if not ok then disable("player_hunger", err) end
  end
end

local function player_tick(h)
  local pcs = getPlayerInterface():getAllPlayerCharacters()
  local dt = 0
  if h and RT.last_h then dt = clamp(h - RT.last_h, 0, CFG.max_dt_hours) end
  RT.last_h = h or RT.last_h
  RT.polls = RT.polls + 1; RT.stats.polls = RT.stats.polls + 1
  local n = 0
  for _, ch in pairs(pcs) do n = n + 1; if n > 32 then break end; player_one(ch, dt) end
  if RT.polls % 60 == 0 then for k, s in pairs(RT.chars) do if RT.polls - (s.seen or 0) > 120 then RT.chars[k] = nil end end end
  return n
end

---------------------------------------------------------------------------------------------- NPC
-- режим отряда: "vanilla" (не трогаем), "town"
local function platoon_mode(members, ap)
  local okp, isp = pcall(function() return ap and ap.isPlayer end)
  if okp and isp then return "vanilla" end
  local town = false
  for i = 1, #members do
    local r = members[i]
    if r.dead or r.down or r.combat then return "vanilla" end
    if not town and r.town then town = true end
  end
  -- вне города — ванильная скорость: трусца на дороге замедляла бегущих (KMM_Self), погоню и караван под угрозой (снята 17.11)
  return town and "town" or "vanilla"
end

local function npc_tick()
  local G = rawget(_G, "KMM_Gov")
  local snap = G and G.snapshot and G.snapshot()
  if not snap then return end
  RT.stats.npc_ticks = RT.stats.npc_ticks + 1
  local keys, nk = {}, 0
  for k in pairs(snap.by_pkey) do nk = nk + 1; keys[nk] = k end
  for k in pairs(RT.npc) do if not snap.by_pkey[k] then RT.npc[k] = nil end end   -- платун выгружен: указатель не трогаем
  if nk == 0 then return end
  table.sort(keys)
  local per = math.min(CFG.npc_per_tick, nk)
  for i = 1, per do
    if not on("npc_pace") then return end
    RT.cursor = RT.cursor % nk + 1
    local key = keys[RT.cursor]
    local members = snap.by_pkey[key]
    local pl = members[1] and members[1].pl
    if pl then
      local ok, err = pcall(function()
        local mode = platoon_mode(members, members[1].ap)
        local st = RT.npc[key]
        if mode == "vanilla" then
          if st and st.changed then pl.speedOverride = st.orig; RT.stats.npc_restore = RT.stats.npc_restore + 1 end
          RT.npc[key] = nil
          return
        end
        local target = CFG.town_speed
        if not st then
          local cur = pl.speedOverride
          if type(cur) ~= "number" then error("Platoon.speedOverride is " .. type(cur)) end
          st = { orig = cur }; RT.npc[key] = st
        end
        if st.orig == 0 or (st.cur == target) then return end      -- ваниль уже шаг / уже выставлено
        pl.speedOverride = target
        if pl.speedOverride ~= target then error("speedOverride write not applied") end
        st.cur, st.changed = target, true
        RT.stats.npc_set = RT.stats.npc_set + 1
      end)
      if not ok then disable("npc_pace", err); return end
    end
  end
end

---------------------------------------------------------------------------------------------- голод NPC
-- Ваниль-рычаги (BindingsReference): MedicalSystem.hunger/fed (RW), CharStats:calculateHungerMult (нагрузка+бег), Character:amSomeoneWhoNeedsToEatToLive,
-- getNumFoodItems, eatItem(food, inv), isSlave/getMySlaveOwner, isUnique. Магический голод (getMagicHungerSetting) записать нельзя
-- (нет сеттера), поэтому голод эмулируется полем MedicalSystem.hunger: добавляем только НЕДОСТАЮЩИЙ до ванильной скорости расход (если ваниль уже тратит — не удваиваем).
-- Еда: ваниль-путь (eatItem из инвентаря); город: склад KMM_Stock через дирижёра (stock_state — чтение, stock_spend — списание его же API). Склад событий сам не слушает.
local HG = { cal = nil, pobs = {}, visits_total = 0, killed = {}, cursor = 0, st = {}, tick = 0, deaths = {}, deaths_day = 0, meals = {}, fdeaths = {}, fcount = {}, fcount_tick = -1, pace = nil, pace_obs = {}, pace_n = 0, day = nil, deficit_day = {}, fed_by = {}, probe = 0,
  stats = { visited = 0, drained = 0, ate = 0, town_meals = 0, slave_rations = 0, supplies = 0, starved = 0, vanilla_ate = 0, meals_short = 0, meals_capped = 0, floored = 0, drained_h = 0, death_brake = 0, caught_up = 0, catchup_h = 0, catchup_ate = 0, caged_unfed = 0 }, away = {}, away_n = 0 }
T._hg = HG

local function conductor() local C = rawget(_G, "KMM_Conductor"); if type(C) == "table" then return C end end
local function fed_get(med)
  local h = med.hunger
  if type(h) ~= "number" then error("MedicalSystem.hunger is " .. type(h)) end
  return CFG.hunger_dir < 0 and h or (CFG.hunger_full - h)
end
local function fed_set(med, v)
  v = clamp(v, 0, CFG.hunger_full)
  local want = CFG.hunger_dir < 0 and v or (CFG.hunger_full - v)
  med.hunger = want
  local back = med.hunger
  if type(back) ~= "number" or math.abs(back - want) > 1e-3 * math.max(1, CFG.hunger_full) then error("hunger write not applied: " .. tostring(back) .. " vs " .. tostring(want)) end
end
local function town_of(r)
  local t = r.town
  if not t then return nil end
  local ok, sid = pcall(function() local gd = (t.getGameData and t:getGameData()) or t.data; return gd and gd.stringID end)
  if not (ok and sid) then return nil end
  local name = sid
  local C = conductor()
  if C and C.cfg then
    local okc, cf = pcall(C.cfg)
    local i = okc and cf and cf.town_info and cf.town_info[sid]
    if i and i.name then name = i.name end
  end
  return sid, name
end
local function stock_food(sid)   -- (единиц, норма) или nil, если склад города недоступен (тогда о дефиците судить нельзя)
  local C = conductor()
  if not (C and C.stock_state) then return nil end
  local ok, st = pcall(C.stock_state)
  local s = ok and st and st.towns and st.towns[sid]
  if not (s and type(s.q) == "table" and type(s.tn) == "table" and type(s.q.food) == "number" and type(s.tn.food) == "number" and s.tn.food > 0) then return nil end
  return s.q.food, s.tn.food
end
local function stock_take(sid, units)   -- списание общим API дирижёра (stock_spend); возвращает фактически списанное
  local q, tn = stock_food(sid)
  if not q or q < units then return 0 end
  local K = rawget(_G, "KMM_Stock")   -- C1: spend through Stock (no Stock: no data, no meal)
  if not (type(K) == "table" and K.spend) then return 0 end
  local ok, x = pcall(K.spend, sid, "food", units)
  if ok and type(x) == "number" then return x end
  return 0
end
local function meal_from_store(sid, day)   -- 'ok' | 'short' (store under the floor: a known shortage) | 'capped' (rationed for today)
  local q, tn = stock_food(sid)
  if not q then return "unknown" end
  if q / tn < CFG.meal_store_floor then return "short" end
  local M = HG.meals[sid]
  if not M or M.day ~= day then M = { day = day, u = 0 }; HG.meals[sid] = M end
  local units = CFG.meal_share * tn
  if M.u + units > CFG.meal_day_share * tn then return "capped" end
  if stock_take(sid, units) < units then return "short" end
  M.u = M.u + units
  return "ok"
end
local strip_off = false
local function strip_food(ch)   -- famine refugees: remove carried food items (not worn); one failure stops it for the session
  if strip_off then return end
  local inv = ch:getInventory()
  local list = {}
  for _, it in pairs(inv:getAllItems()) do
    local okf, isf = pcall(it.isFood, it)
    if okf and isf and not it.isEquipped then list[#list + 1] = it end
  end
  for _, it in ipairs(list) do
    local okr, why = pcall(function() return inv:removeItemAutoDestroy(it, tonumber(it.quantity) or 1) end)
    if okr then HG.stats.refugee_food_removed = (HG.stats.refugee_food_removed or 0) + 1
    else strip_off = true; tlog("HUNGER: refugee food strip failed, off for the session: " .. tostring(why)); return end
  end
end
local eat_fail_logged = false
local function try_eat(ch)   -- ваниль-путь: Character:eatItem из своего инвентаря; перебирает съедобное, пока один кусок не удался. -> ok, value (пункты еды предмета или nil)
  local okn, n = pcall(ch.getNumFoodItems, ch)
  if not (okn and type(n) == "number" and n > 0) then return false end
  local inv = ch:getInventory()
  local k, first = 0, nil
  for _, it in pairs(inv:getAllItems()) do
    k = k + 1; if k > 80 then break end
    local okf, isf = pcall(it.isFood, it)
    if okf and isf then
      local oke, res = pcall(ch.eatItem, ch, it, inv)
      if oke and res then return true, nil end   -- the eaten item may be gone now: never touch it after eatItem
      first = first or (oke and "eatItem returned " .. tostring(res) or "eatItem error " .. tostring(res))
    end
  end
  if first and not eat_fail_logged then eat_fail_logged = true; tlog("HUNGER: eat failed on every food item (" .. n .. " food items): " .. first) end
  return false
end
local FOODITEMS
local function supply_food(ch, sid, n)   -- пополнить запас уникального (раз в сутки): ваниль-предметы тира 1 из списков KMM_Stock
  if FOODITEMS == nil then
    local ok, it = pcall(require, "kmm_stock_items")
    FOODITEMS = (ok and type(it) == "table" and it.goods and it.goods.food and it.goods.food[1]) and it or false
  end
  if not FOODITEMS then return 0 end
  local list, ty = FOODITEMS.goods.food[1], FOODITEMS.type.ITEM
  local inv, gw, made = ch:getInventory(), getGameWorld(), 0
  if sid and stock_food(sid) then   -- склад знает город: порции из него; пустой склад -> запас не создаём
    local got = 0
    for _ = 1, n do if stock_take(sid, 1) >= 1 then got = got + 1 else break end end
    n = got
  end
  for _ = 1, n do
    local gd = gw.gamedata:getData(list[math.random(#list)], ty)
    if not gd or not inv:hasRoomForItem(gd) then break end
    local item = gw.theFactory:createItem(gd, nil, nil, nil, -1, nil)
    if not item or not inv:addItem(item, 1, false, true) then break end
    made = made + 1
  end
  return made
end
local function kill(ch, med)
  if CFG.kill_method == "declare" then ch:declareDead(); return true end
  local ponr = med:pointOfNoReturn()
  if type(ponr) ~= "number" then error("pointOfNoReturn is " .. type(ponr)) end
  med.blood = math.max(0, ponr - 1)
  return true
end
local function fname(ch)
  local ok, n = pcall(function() local f = ch:getFaction(); return f and f:getName() end)
  return (ok and n) or "owner"
end
-- РАБСТВО: убыль рабов (смерть от голода) по фракции-хозяину; состояние только в сессии (в сейв не пишется). Раз в сутки проверка порога -> заявка на караван работорговцев.
-- Публичного вызова «поставить колонну работорговцев» у дирижёра нет (road_plan 'caravan' строит маршрут только по излишку/дефициту склада), поэтому:
--   1) C.emit({type="slave_caravan", fid, town_sid, n, text}) - в хронику/шину; 2) метка спроса T.slave_demand() = { [фракция] = { n, day, town_sid, until_day } } - точка подключения для дирижёра/Traces.
HG.slv = { loss = {}, cd = {}, demand = {}, last_check = nil, emitted = 0 }
function T.start_hungry(pkey, share)   -- Traces: a platoon (getPlatoonStringID) whose members start at share (0..1) of the scale; read at each member's first hunger visit
  share = share or CFG.refugee_fed
  if type(pkey) ~= "string" or type(share) ~= "number" then return false end
  HG.start_hungry = HG.start_hungry or {}; HG.start_hungry[pkey] = share; return true
end
function T.slave_demand()   -- копия актуальных меток; читать pcall(KMM_Tempo.slave_demand)
  local out, day = {}, HG.day
  for k, d in pairs(HG.slv.demand) do if day == nil or d.until_day >= day then out[k] = { n = d.n, day = d.day, town_sid = d.town_sid, town_name = d.town_name, until_day = d.until_day } end end
  return out
end
local function slave_lost(key, day, tsid, tname)
  if not (CFG.slave_caravan and on("slave_caravan")) then return end
  local L = HG.slv.loss[key]; if not L then L = { days = {} }; HG.slv.loss[key] = L end
  L.days[day] = (L.days[day] or 0) + 1
  if tsid then L.town_sid, L.town_name = tsid, tname end
end
local function slave_daily(day)
  local V = HG.slv
  if V.last_check == day or not (CFG.slave_caravan and on("slave_caravan")) then return end
  V.last_check = day
  for key, L in pairs(V.loss) do
    local sum, any = 0, false
    for d, n in pairs(L.days) do
      if d <= day - CFG.slave_loss_days then L.days[d] = nil else sum = sum + n; any = true end
    end
    if not any then V.loss[key] = nil
    elseif sum >= CFG.slave_loss_min and (V.cd[key] or -1e9) <= day then
      V.cd[key] = day + CFG.slave_caravan_cd_days
      V.demand[key] = { n = sum, day = day, town_sid = L.town_sid, town_name = L.town_name, until_day = day + CFG.slave_demand_days }
      V.emitted = V.emitted + 1
      local txt = string.format("%s lost %d slaves in %d days; slavers' caravans are expected to bring fresh stock.", tostring(key), sum, CFG.slave_loss_days)
      tlog("SLAVES: demand " .. txt)
      local C = conductor()
      if C and C.emit then pcall(C.emit, { type = "slave_caravan", fid = key, town_sid = L.town_sid, town_name = L.town_name, n = sum, text = txt }) end
    end
  end
  for key, d in pairs(V.demand) do if d.until_day < day then V.demand[key] = nil end end
end

-- Калибровка знака шкалы по персонажам игрока (у них ванильный голод работает): только ЧТЕНИЕ hunger у 1-3 персонажей.
-- За >= cal_hours игровых часов монотонное изменение без скачков (еда даёт скачок -> наблюдение сначала) = направление «голодания».
local function calibrate(h)
  if HG.cal or not h then return end
  local pcs = getPlayerInterface():getAllPlayerCharacters()
  local n = 0
  for _, ch in pairs(pcs) do
    n = n + 1; if n > 3 then break end
    local ok, err = pcall(function()
      local v = ch:getMedical().hunger
      if type(v) ~= "number" then return end
      local key = T.hkey(ch)
      local o = HG.pobs[key]
      if not o then HG.pobs[key] = { h0 = h, v0 = v, last = v, sign = 0, max = v }; return end
      if v > o.max then o.max = v end
      local d = v - o.last; o.last = v
      if math.abs(d) < 1e-6 then return end
      local sg = d > 0 and 1 or -1
      if (o.sign ~= 0 and sg ~= o.sign) or math.abs(d) > 0.3 * math.max(o.max, 1e-6) then HG.pobs[key] = { h0 = h, v0 = v, last = v, sign = 0, max = v }; return end
      o.sign = sg
      if h - o.h0 >= CFG.cal_hours and (v - o.v0) * sg > 0 then
        HG.cal = (sg < 0) and -1 or 1; RT.hcal = true
        CFG.hunger_dir = HG.cal
        -- шкала по наблюдению, в обе стороны (плейтест 22.11: max seen 3 при hunger_full=300 — 300 держало пол 99 выше любой сытости)
        local mx = o.max
        for _, q in pairs(HG.pobs) do if q.max and q.max > mx then mx = q.max end end
        if CFG.hunger_scale_obs ~= false and mx > 0 then CFG.hunger_full = math.ceil(mx * 10) / 10
        elseif mx > CFG.hunger_full then CFG.hunger_full = math.ceil(mx) end
        tlog(string.format("HUNGER calibrated dir=%d from player (hunger %s over %.1f h, max seen %.2f, full=%.1f)", HG.cal, sg < 0 and "falls" or "rises", h - o.h0, mx, CFG.hunger_full))
      end
    end)
    if not ok and not HG.cal_err then HG.cal_err = true; tlog("HUNGER calibration read failed: " .. tostring(err)) end
    if HG.cal then return end
  end
end

-- Pace of the player's own hunger option, measured not read (no Lua read of GameplayOptions is proven): seen fall per hour of a player
-- character against the native pace for its calculateHungerMult. Only clean falls count (a bite or a jump resets the observation).
local function measure_pace(h)
  if not (CFG.pace_opt and HG.cal) then return end
  local pcs = getPlayerInterface():getAllPlayerCharacters()
  local n = 0
  for _, ch in pairs(pcs) do
    n = n + 1; if n > 3 then break end
    local ok = pcall(function()
      local v = fed_get(ch:getMedical())
      local key = T.hkey(ch)
      local o = HG.pace_obs[key]
      if not o then HG.pace_obs[key] = { h0 = h, v0 = v, last = v, m = 0, mn = 0 }; return end
      if v > o.last + 1e-6 then HG.pace_obs[key] = { h0 = h, v0 = v, last = v, m = 0, mn = 0 }; return end   -- ate: start again
      o.last = v
      local mm = 1
      local okm, m = pcall(function() return ch:getStats():calculateHungerMult() end)
      if okm and type(m) == "number" and m > 0 then mm = m end
      o.m, o.mn = o.m + mm, o.mn + 1
      local dh = h - o.h0
      if dh >= CFG.pace_min_h * 4 and o.v0 - v > 0 then
        local native = (CFG.hunger_full / CFG.starve_hours) * (o.m / o.mn)
        local x = clamp(((o.v0 - v) / dh) / native, CFG.pace_min, CFG.pace_max)
        HG.pace = HG.pace and (HG.pace * 0.7 + x * 0.3) or x
        HG.pace_n = HG.pace_n + 1
        if HG.pace_n == 1 or HG.pace_n % 20 == 0 then tlog(string.format("HUNGER pace=%.2f of native (player squad, %d samples)", HG.pace, HG.pace_n)) end
        HG.pace_obs[key] = { h0 = h, v0 = v, last = v, m = 0, mn = 0 }
      end
    end)
    if not ok then return end
  end
end
local function pace_for(in_town_with_food)
  local x = (HG.pace and HG.pace_n >= CFG.pace_samples) and HG.pace or 1
  if in_town_with_food then x = math.min(x, CFG.pace_town_cap) end
  return x
end

-- The death decision, kept as two plain functions so the world-cycle run (build/KMM_Conductor/_dev/test_world_cycle.py) runs the same code.
function T.grace_hours(pace, q, tn, wild)   -- hours a hungry NPC waits at zero before it may die
  local grace = CFG.starve_grace_h / clamp(pace, 1 / CFG.grace_pace_clamp, CFG.grace_pace_clamp)
  if q and tn then grace = grace * (0.5 + clamp((q / tn) / CFG.meal_store_floor, 0, 1)) end   -- an empty store: half the wait
  if wild then grace = grace / CFG.wild_death_share end
  return grace
end
function T.death_brake(tsid, fid, wild, day)   -- nil = the death may happen (the caller then counts it in dz, df); else the reason
  local zone = tsid or "zone"
  local dz = HG.deaths[zone]
  if not dz or dz.day ~= day then dz = { day = day, n = 0 }; HG.deaths[zone] = dz end
  local df
  if fid then df = HG.fdeaths[fid]; if not df or df.day ~= day then df = { day = day, n = 0 }; HG.fdeaths[fid] = df end end
  local why
  if dz.n >= CFG.death_cap_town then why = "town cap"
  elseif df and df.n >= CFG.death_cap_faction then why = "faction cap"
  elseif HG.deaths_day >= CFG.death_cap_day then why = "world cap"
  elseif tsid and not wild then
    local C = conductor(); local okm, m = pcall(function() return C and C.town_mood and C.town_mood(tsid) end)
    if not (okm and m and m.pop and m.pop0 and m.pop0 > 0) then why = "population unknown"
    elseif m.pop / m.pop0 < CFG.town_pop_min then why = "town thin" end
  end
  if not why and fid then   -- the faction must not die out of the world: its size is the Conductor model's strength (alive, not only the loaded members); loaded count only when the model has no number
    local size, lim
    local C = conductor()
    local oks, S = pcall(function() return C and C.state and C.state() end)
    local f = oks and type(S) == "table" and type(S.F) == "table" and S.F[fid] or nil
    if type(f) == "table" and type(f.strength) == "number" then
      if f.alive == false then size, lim = 0, 1 else size, lim = f.strength, CFG.faction_strength_min end
    else size, lim = HG.fcount[fid] or 0, CFG.faction_live_min end
    if size < lim then why = "faction small" end
  end
  return why, dz, df
end
-- DRIVE (29.11): does the vanilla eating and shopping drive fire for a hungry NPC in a town? One read-only probe per session under a lock file
-- (a native crash in a call leaves state/probe_drive.lock; the next session then skips the probe for good), and a mark for the native hook.
local DR = { probed = false, off = nil, marks = 0, seen = 0, nofood = 0, skipped = 0, last_stats = nil }
local function drive_lock_path() return KMM_ROOT("C:/KenshiModMap/state/") end
local function drive_probe_ok()
  if DR.off ~= nil then return not DR.off end
  local d = drive_lock_path()
  local lock, offp = d .. "probe_drive.lock", d .. "probe_drive.off"
  local fo = io.open(offp, "r"); if fo then fo:close(); DR.off = true; return false end
  local fl = io.open(lock, "r")
  if fl then
    fl:close()
    local o = io.open(offp, "w"); if o then o:write("disabled: previous session crashed in the drive probe\n"); o:close() end
    pcall(os.remove, lock)
    tlog("DRIVE probe DISABLED forever: previous session crashed during it (state/probe_drive.off)")
    DR.off = true; return false
  end
  DR.off = false; return true
end
local function drive_probe(ch, r, tsid, fed)   -- reads only, each call under pcall; one line per answer
  if DR.probed or not drive_probe_ok() then return end
  DR.probed = true
  local lock = drive_lock_path() .. "probe_drive.lock"
  pcall(function() local f = io.open(lock, "w"); if f then f:write(tostring(os.time())); f:close() end end)
  local out = { string.format("DRIVE probe: npc fid=%s town=%s fed=%.1f", tostring(r.fid), tostring(tsid), fed) }
  local function add(name, fn) local ok, v = pcall(fn); out[#out + 1] = name .. "=" .. (ok and tostring(v) or ("ERR " .. tostring(v))) end
  add("wantsToEatNow", function() return ch:wantsToEatNow() end)
  add("food_items", function() return ch:getNumFoodItems() end)
  local ai
  add("getAI", function() ai = ch:getAI(); return ai ~= nil end)
  if ai then
    local hd, pos
    add("handle", function() hd = ch:getHandle(); return hd ~= nil end)
    add("pos", function() pos = ch:getPosition(); return pos ~= nil end)
    if hd and pos then
      add("scoreShopping", function() return ai:scoreShopping(hd, pos) end)
      add("findShop(justAsking)", function() local sh = ai:findShop(hd, true); return sh ~= nil and tostring(sh) or "nil" end)
    end
    add("pathFailures", function()
      local ts = ai:getTaskSystem(); local n = 0
      for _ in pairs(ts.pathFailures) do n = n + 1 end
      return n
    end)
  end
  add("goal", function()
    local ap = r.ap or ch:getPlatoon()
    local g = ap and ap.currentGoal
    if not g then return "none" end
    local ok, k = pcall(function() return g:key() end)
    if ok and k ~= nil then return "key " .. tostring(k) end
    return "type " .. type(g)
  end)
  pcall(os.remove, lock)   -- a Lua error is not a crash: the lock goes; a native crash leaves it
  tlog(table.concat(out, " "))
end
-- hungry, no food in the pack, money in hand: the native hook may raise the food and shop goals (never the player's; the hook checks isPlayer)
local function drive_note(ch, med, r, tsid, fed, slave)
  DR.seen = DR.seen + 1
  if slave then return end
  local okq, nn = pcall(ch.getNumFoodItems, ch)
  if not (okq and type(nn) == "number") or nn > 0 then return end
  DR.nofood = DR.nofood + 1
  if not on("drive_mark") then return end
  local nat = rawget(_G, "KMM_Native")
  if type(nat) ~= "table" or type(nat.drive_mark) ~= "function" then DR.skipped = DR.skipped + 1; return end
  local okm, money = pcall(function() return ch:getOwnerships():getMoney() end)
  if not (okm and type(money) == "number" and money > 0) then return end
  local ok, res = pcall(nat.drive_mark, med, CFG.drive_mark_s)
  if ok and res then DR.marks = DR.marks + 1 else DR.skipped = DR.skipped + 1 end
end
function T.drive_status() return DR end

-- catch-up: an NPC unseen for a while (forgotten by the 200-tick sweep) was hungry in the world all that time. On its first read after
-- the gap it drains for the missed game hours (same pace rules as the loaded drain), eating its pack first; never below catchup_floor,
-- so death stays on the loaded path with its brakes. Session-only memory (Tempo keeps no saved state).
local function away_remember(key, S)
  if not (key and S and S.t and S.fed) then return end
  if not HG.away[key] then HG.away_n = HG.away_n + 1 end
  HG.away[key] = { h = S.t, fed = S.fed }
  if HG.away_n > CFG.away_cap then
    local ok, oldk, oldh = nil, nil, math.huge
    for k, a in pairs(HG.away) do if a.h < oldh then oldk, oldh = k, a.h end end
    if oldk then HG.away[oldk] = nil; HG.away_n = HG.away_n - 1 end
  end
end
local function catch_up(ch, med, key, fed, h, tsid, slave, prot)
  local a = HG.away[key]
  if not a then return fed end
  HG.away[key] = nil; HG.away_n = HG.away_n - 1
  if not HG.cal or slave or prot or (tsid and stock_food(tsid)) or not on("npc_hunger") then return fed end   -- town folk eat from their store when loaded
  local gap = math.min(h - a.h, CFG.catchup_max_h)
  if gap < CFG.catchup_min_h then return fed end
  local full = CFG.hunger_full
  local mult = 1
  local okm, m = pcall(function() return ch:getStats():calculateHungerMult() end)
  if okm and type(m) == "number" and m > 0 then mult = m end
  local drain = (full / CFG.starve_hours) * mult * gap * pace_for(false)
  local floor = math.min(fed, CFG.catchup_floor * full)
  local eat_line, sim, bites = CFG.eat_below * full, fed, 0
  if on("npc_feed") then
    while bites < CFG.catchup_max_bites do
      local room = sim - eat_line
      if room > 0 then
        if drain <= room then break end
        sim, drain = eat_line, drain - room
      end
      local okw = pcall(fed_set, med, sim)
      if not okw then break end
      local okx, res = pcall(try_eat, ch)
      if not (okx and res) then break end
      local nf = fed_get(med)
      if nf <= sim then break end   -- read-back does not show the meal: stop, do not burn the pack
      sim = nf; bites = bites + 1
    end
  end
  local out = math.max(sim - drain, floor)
  if out > sim then out = sim end
  HG.stats.caught_up = HG.stats.caught_up + 1; HG.stats.catchup_h = HG.stats.catchup_h + gap; HG.stats.catchup_ate = HG.stats.catchup_ate + bites
  return clamp(out, 0, full)
end

local function hunger_one(r, h, day)
  local ch = r.ch
  if type(ch) ~= "table" and type(ch) ~= "userdata" then return end
  if type(ch.getMedical) ~= "function" or r.dead or r.down then return end
  if r.ap and r.ap.isPlayer then return end
  local okp, isp = pcall(ch.isPlayerCharacter, ch)
  if okp and isp then return end                                    -- игрок: ваниль сама
  local key = r.h
  if not key or key == "" or HG.killed[key] then return end
  local okdd, isdead = pcall(ch.isDead, ch)
  if okdd and isdead then return end
  local okn, need = pcall(ch.amSomeoneWhoNeedsToEatToLive, ch)
  if okn and need == false then return end                          -- роботы/скелеты
  local oka, animal = pcall(ch.isAnimal, ch)
  if oka and animal then return end
  local med = ch:getMedical()
  local fed = fed_get(med)
  local S = HG.st[key]
  if not S then
    if fed < -1 or fed > CFG.hunger_full * 1.5 then error("hunger value out of scale: " .. tostring(med.hunger)) end
    local sh = HG.start_hungry and next(HG.start_hungry) ~= nil and select(2, pcall(function() return HG.start_hungry[ch:getPlatoon():getPlatoonStringID()] end)) or nil
    if type(sh) == "number" and on("npc_hunger") then   -- Traces' famine refugees leave a dying town already hungry (so they can beg): the first read starts them at this share of the scale
      local okh = pcall(fed_set, med, math.min(fed, sh * CFG.hunger_full))
      if okh then fed = math.min(fed, sh * CFG.hunger_full); HG.stats.start_hungry = (HG.stats.start_hungry or 0) + 1 end
      pcall(strip_food, ch)   -- refugees from a famine carry no food (the Drifter template's pack would feed them on the next visit)
    end
    do
      local oks2, sl2 = pcall(ch.isSlave, ch)
      local prot2 = (CFG.protect_unique and not DISABLED.protect_unique and ((r.unique and true) or (r.trader and true))) or false
      local tsid2 = town_of(r)
      local okc, nfed = pcall(catch_up, ch, med, key, fed, h, tsid2, oks2 and type(sl2) == "number" and sl2 ~= 0, prot2)
      if okc and type(nfed) == "number" and nfed ~= fed then
        if pcall(fed_set, med, nfed) then fed = fed_get(med) end
      end
    end
    HG.st[key] = { t = h, fed = fed, seen = HG.tick }
    if HG.probe < CFG.hunger_probe_log then
      HG.probe = HG.probe + 1
      local okm, mg = pcall(ch.getMagicHungerSetting, ch)
      tlog(string.format("HUNGER probe: hunger=%s fed=%.1f magic=%s dir=%d", tostring(med.hunger), fed, okm and tostring(mg) or "n/a", CFG.hunger_dir))
    end
    return
  end
  S.seen = HG.tick
  local dt = h - S.t
  if dt < CFG.hunger_min_dt then return end
  dt = math.min(dt, CFG.hunger_max_dt)
  HG.stats.visited = HG.stats.visited + 1; HG.visits_total = HG.visits_total + 1
  local full = CFG.hunger_full
  local caged = false
  if CFG.skip_caged then   -- captives starve like everyone (docs/vanilla: unfed prisoners starve); feeding them is the keeper's job, so Tempo drains but never feeds
    if not S.cage_t or h - S.cage_t >= CFG.cage_recheck_h or h < S.cage_t then
      local G = rawget(_G, "KMM_Gov")
      local okc, c = pcall(function() return G and G.captive and G.captive(ch) end)
      S.cage_t = h
      S.caged = okc and type(c) == "table" and c.caged == true or false
    end
    if S.caged then caged = true; HG.stats.caged_unfed = HG.stats.caged_unfed + 1 end   -- drained like everyone; never given a meal (the keeper feeds)
  end
  -- роль
  local slave = false
  local oks, sl = pcall(ch.isSlave, ch)
  if oks and type(sl) == "number" and sl ~= 0 then slave = true end
  local prot = (CFG.protect_unique and not DISABLED.protect_unique and ((r.unique and true) or (r.trader and true))) or false
  local tsid, tname = town_of(r)
  -- 1) расход: недостающее до ванильной скорости
  if on("npc_hunger") then
    local observed = S.fed - fed                                    -- >0: ваниль уже тратит; <0: поел
    if observed >= -1 then
      local mult = 1
      local okm, m = pcall(function() return ch:getStats():calculateHungerMult() end)
      if okm and type(m) == "number" and m > 0 then mult = m end
      local expected = (full / CFG.starve_hours) * mult * dt * pace_for(tsid and stock_food(tsid) and true or false)
      -- ваниль уже тратит (в т.ч. с родным bed hunger rate во сне) -> её скорость не переписываем; эмуляция только если родного расхода нет вовсе
      if observed < expected * CFG.vanilla_drain_ok then
        local extra = expected - math.max(observed, 0)
        if extra > 0 then fed = fed - extra; HG.stats.drained = HG.stats.drained + extra; HG.stats.drained_h = HG.stats.drained_h + dt end
      end
    else HG.stats.vanilla_ate = HG.stats.vanilla_ate + 1 end
  end
  if not HG.cal then   -- мягкий режим до калибровки знака: только лёгкий расход не ниже середины шкалы, без еды/рабов/смертей/защиты
    if not HG.pending_logged then HG.pending_logged = true; tlog("HUNGER calibration pending (soft mode: drain not below " .. CFG.soft_floor .. " of scale, no deaths)") end
    local mid = CFG.soft_floor * full
    if fed < mid then fed = math.min(S.fed, mid) end
    fed_set(med, math.min(fed, full))
    S.fed, S.t = fed_get(med), h
    return
  end
  local wild = false
  local source_empty = false      -- источника еды нет, и это известно
  if fed < CFG.eat_below * full and not slave and on('drive_probe') and tsid then pcall(drive_probe, ch, r, tsid, fed) end
  if fed < CFG.eat_below * full and on('drive_mark') then pcall(drive_note, ch, med, r, tsid, fed, slave) end
  -- 2) еда
  if on("npc_feed") and not caged and fed < CFG.eat_below * full then
    local ate = false
    local okx, res, fval = pcall(try_eat, ch)
    if okx and res then
      local nf = fed_get(med)
      if nf > fed then fed = nf elseif type(fval) == "number" and fval > 0 then fed = fed + math.min(fval / 100, CFG.meal_restore * full) end   -- read-back lags: credit the item's own food value (points, 100 = 1 unit); unknown value = no credit
      ate = true; HG.stats.ate = HG.stats.ate + 1
    end
    if not ate and tsid and not slave then
      local res = meal_from_store(tsid, day)
      if res == "ok" then fed = fed + CFG.meal_restore * full; HG.stats.town_meals = HG.stats.town_meals + 1
      elseif res == "short" then
        source_empty = true; HG.stats.meals_short = HG.stats.meals_short + 1
        if HG.deficit_day[tsid] ~= day then HG.deficit_day[tsid] = day; tlog("HUNGER: town food deficit " .. tostring(tname)) end
      elseif res == "capped" then HG.stats.meals_capped = HG.stats.meals_capped + 1 end
    end
  end
  -- 3) рабы: хозяин кормит минимально, пока он в загруженной зоне
  if slave and not caged and on("slave_hunger") then
    local owner_ok = false
    local okh, own = pcall(ch.getMySlaveOwner, ch)
    if okh and own then owner_ok = pcall(function() if own:isDead() then error("dead") end end) end
    local fl = CFG.slave_floor * full
    if not S.skey then
      S.skey = r.fid
      if not S.skey then local okf, n = pcall(function() local f = own and own:getFaction(); return f and f:getName() end); S.skey = okf and n or nil end
      S.skey = S.skey or fname(ch)
    end
    if owner_ok or (tsid and stock_food(tsid) and stock_food(tsid) >= CFG.slave_ration_units) then
      if fed < fl then
        if S.ration_day ~= day then
          S.ration_day = day
          if tsid then stock_take(tsid, CFG.slave_ration_units) end
          HG.stats.slave_rations = HG.stats.slave_rations + 1
          local fn = fname(ch); HG.fed_by[fn] = (HG.fed_by[fn] or 0) + 1
        end
        fed = fl
      end
    else source_empty = true end
  elseif not slave and not prot and (not tsid or not stock_food(tsid)) then
    if on("npc_starve") and not tsid then wild = true else fed = math.max(fed, CFG.wild_floor * full) end                      -- вне города / склад города неизвестен: голодает, но не мрёт
  end
  if caged and not prot then source_empty = true end   -- nobody feeds a captive from Tempo: the source is known empty
  -- 4) уникальные/торговцы: реалистичная защита (смерти от голода нет)
  if prot then
    local floor = CFG.prot_min * full
    if fed < CFG.prot_trigger * full and S.sup_day ~= day and not caged then
      S.sup_day = day
      local have = 0
      local okq, nn = pcall(ch.getNumFoodItems, ch); if okq and type(nn) == "number" then have = nn end
      if have < CFG.supply_min then
        local want = math.random(CFG.supply_min, CFG.supply_max) - have
        local okm, made = pcall(supply_food, ch, tsid, want)
        if okm and made and made > 0 then HG.stats.supplies = HG.stats.supplies + 1 end
        if not okm and not HG.sup_err then HG.sup_err = true; tlog("HUNGER: supply failed: " .. tostring(made)) end
      end
      local okx, res = pcall(try_eat, ch)
      local target = CFG.prot_meal * full
      if okx and res then fed = math.max(fed, fed_get(med), target) else fed = math.max(fed, target) end
      HG.stats.ate = HG.stats.ate + 1
    end
    if fed < floor then fed = floor end   -- деньги торговца ведёт блок КАССА (till), здесь не трогаем
    source_empty = false
  end
  if not on("npc_starve") and fed < CFG.nodeath_floor * full then fed = CFG.nodeath_floor * full; HG.stats.floored = HG.stats.floored + 1 end   -- batch 1: hungry, never dead
  if fed < 0 then fed = 0 end
  if fed > full then fed = full end
  -- 5) голодная смерть: источник известен и пуст, нет защиты, лимиты на город и сутки
  local victim = on("npc_starve") and (source_empty or wild) and not prot and not r.unique and fed <= 0
  if victim then
    S.zero = S.zero or h
    local q, tn
    if tsid then q, tn = stock_food(tsid) end
    local grace = T.grace_hours(pace_for(false), q, tn, wild)
    if h - S.zero >= grace then
      local why, dz, df = T.death_brake(tsid, r.fid, wild, day)
      if why then HG.stats.death_brake = HG.stats.death_brake + 1
      else
        local okk, err = pcall(kill, ch, med)
        if not okk then disable("npc_starve", err)
        else
          dz.n = dz.n + 1; if df then df.n = df.n + 1 end; HG.deaths_day = HG.deaths_day + 1; HG.stats.starved = HG.stats.starved + 1
          tlog(string.format("HUNGER: npc starved in %s (faction %s, %s, pace %.2f, %.1f h at zero)", tostring(tname or (slave and "slave zone" or "the wilds")), tostring(r.fid), slave and "slave" or (wild and "wild" or "town"), pace_for(false), h - S.zero))
          if slave then pcall(slave_lost, S.skey or r.fid or fname(ch), day, tsid, tname) end
          local C = conductor()
          if C and C.emit then pcall(C.emit, { type = "hunger_starved", fid = r.fid, town_sid = tsid, town_name = tname, slave = slave or nil, text = "Hunger claimed a life in " .. tostring(tname or "the wastes") .. "." }) end
          HG.st[key] = nil; HG.killed[key] = h
          return
        end
      end
    end
  else S.zero = nil end
  fed_set(med, fed)
  S.fed, S.t = fed, h
end

local function hunger_tick(h)
  local G = rawget(_G, "KMM_Gov")
  local snap = G and G.snapshot and G.snapshot()
  if not snap or not snap.list then return end
  -- a world reload (load-gate epoch) makes the keys of the old world stale: per-character state (the zero-hunger clock S.zero lives in HG.st) restarts
  local okep, ep = pcall(function() return G.epoch and G.epoch() or 0 end)
  if okep and HG.epoch ~= ep then
    if HG.epoch ~= nil then HG.st, HG.killed, HG.pace_obs, HG.away, HG.away_n = {}, {}, {}, {}, 0 end
    HG.epoch = ep
  end
  HG.tick = HG.tick + 1
  if on("npc_starve") then local fc = {}; for _, q in ipairs(snap.list) do if q.fid and not q.dead then fc[q.fid] = (fc[q.fid] or 0) + 1 end end; HG.fcount = fc end
  local day = math.floor(h / 24)
  if HG.day ~= day then HG.day = day; HG.deaths_day = 0 end
  pcall(slave_daily, day)
  local n = #snap.list
  if n == 0 then return end
  local per = math.min(CFG.hunger_per_tick, n)
  for _ = 1, per do
    HG.cursor = HG.cursor % n + 1
    local r = snap.list[HG.cursor]
    if r then
      local ok, err = pcall(hunger_one, r, h, day)
      if not ok then
        -- ошибка одного персонажа модуль не гасит; повторяющаяся ошибка при ни одном успехе (нет поля) - гасит
        HG.errs = (HG.errs or 0) + 1
        HG.last_err = tostring(err)
        if HG.errs >= 5 and not HG.okc then disable("npc_hunger", err); disable("npc_feed", err); disable("slave_hunger", err); return end
      else HG.okc = true end
    end
  end
  if HG.tick % 40 == 0 then for k, t0 in pairs(HG.killed) do if h - t0 > 48 then HG.killed[k] = nil end end end
  if HG.tick % 40 == 0 then for k, S in pairs(HG.st) do if HG.tick - S.seen > 200 then away_remember(k, S); HG.st[k] = nil end end end
end

---------------------------------------------------------------------------------------------- КАССА (R3): касса торговца = богатство города
-- Ваниль: деньги торговца — деньги его отряда, Ownerships (BindingsReference: Character:getOwnerships, Ownerships:getMoney/setMoney/addMoney ✓код).
-- Окно торговли само не даёт продать дороже, чем есть в кассе («у торговца нет денег») — игроку приходится искать другой рынок.
-- Цель кассы = база x w. База — по виду города (till_base) и кассе торговца при первой встрече (в пределах [база, база*till_base_cap], без накопления между сессиями).
-- w = население (pop/pop0) x беспорядки x полка еды x осада x товарные полки x процветание фракции (Faction:getProsperityMultiplier, шкала ? -> TILL probe).
-- Входы только читаются: KMM_Conductor.town_mood(sid), KMM_Stock.stock(sid).siege / KMM_Stock.level(sid, cat).
-- Ход: раз в игровые сутки на торговца, пока он загружен (т.е. рядом игрок), и при первой встрече в сессии (визит); доля разрыва till_rate/till_down_rate, догон за пропуск.
local TL = { tr = {}, w = {}, prosp = {}, poor = {}, cursor = 0, tick = 0, probe = 0, errs = 0, okc = false,
  stats = { traders = 0, raised = 0, lowered = 0, up = 0, down = 0, poor = 0 } }
T._till = TL

local function till_prosperity(ch, day)   -- множитель процветания фракции торговца (ванильный ProsperityManager) или nil; кэш на сутки
  local okf, f = pcall(ch.getFaction, ch)
  if not (okf and f) then return nil end
  local okn, key = pcall(function() local gd = f:getData() or f.data; return gd and gd.stringID end)
  if not (okn and key) then key = tostring(f) end
  local c = TL.prosp[key]
  if c and c.day == day then return c.v end
  local okp, v = pcall(function() return f:getProsperityMultiplier() end)
  if not (okp and type(v) == "number" and v == v and v >= 0) then v = nil end
  TL.prosp[key] = { day = day, v = v }
  if TL.probe < CFG.till_probe_log then TL.probe = TL.probe + 1; tlog("TILL probe: faction " .. tostring(key) .. " prosperity_mult=" .. tostring(v)) end
  return v
end

function T.town_wealth(sid, pm)   -- w в [till_w_min, till_w_max] и разбор входов; нет данных о входе -> множитель 1
  local p = { pop = 1, unrest = 1, food = 1, siege = 1, goods = 1, prosp = 1 }
  local food, city = nil, nil
  local C = conductor()
  if C and C.town_mood then
    local ok, m = pcall(C.town_mood, sid)
    if ok and type(m) == "table" then
      if type(m.pop) == "number" and type(m.pop0) == "number" and m.pop0 > 0 then
        local r = clamp(m.pop / m.pop0, 0, 1.5)
        p.pop = (r < 1) and (0.3 + 0.7 * r) or (1 + 0.4 * (r - 1))     -- разграблен/вымер -> беднее; разросся -> чуть богаче
      end
      if type(m.unrest) == "number" then p.unrest = 1 - 0.5 * clamp(m.unrest, 0, 1) end
      if type(m.food) == "number" then food = m.food end
    end
  end
  local K = rawget(_G, "KMM_Stock")
  if type(K) == "table" then
    if K.stock then
      local ok, s = pcall(K.stock, sid)
      if ok and type(s) == "table" then
        if s.siege then p.siege = CFG.till_siege end
        city = s.city and true or false
      end
    end
    if K.level then
      if food == nil then local ok, v = pcall(K.level, sid, "food"); if ok and type(v) == "number" then food = v end end
      local sum, n = 0, 0
      for _, c in ipairs(CFG.till_goods) do
        local ok, v = pcall(K.level, sid, c)
        if ok and type(v) == "number" and v == v then sum = sum + v; n = n + 1 end
      end
      if n > 0 then p.goods = clamp(1 + 0.3 * (sum / n - 1), 0.75, 1.3) end
    end
  end
  if food and food == food then p.food = (food < 0.5) and (0.4 + 1.2 * clamp(food, 0, 0.5)) or 1 end   -- голод: пустая полка еды -> 0.4
  if pm then p.prosp = 0.6 + 0.4 * clamp(pm, 0, 1.5) end
  if city == nil and C and C.cfg then
    local okc, cf = pcall(C.cfg)
    local i = okc and type(cf) == "table" and cf.town_info and cf.town_info[sid]
    city = (i and i.kind == "city") and true or false
  end
  local w = clamp(p.pop * p.unrest * p.food * p.siege * p.goods * p.prosp, CFG.till_w_min, CFG.till_w_max)
  return w, p, city
end

local function till_town(sid, tname, ch, day)   -- богатство города на сутки (кэш); маркер TILL town при первом расчёте или сдвиге w >= 0.1
  local c = TL.w[sid]
  if c and c.day == day then return c end
  local w, p, city = T.town_wealth(sid, till_prosperity(ch, day))
  local last = c and c.lw
  c = { day = day, w = w, city = city, lw = last }
  TL.w[sid] = c
  if not last or math.abs(w - last) >= 0.1 then
    c.lw = w
    tlog(string.format("TILL town %s: w=%.2f (pop=%.2f unrest=%.2f food=%.2f siege=%.2f goods=%.2f prosp=%.2f)",
      tostring(tname or sid), w, p.pop, p.unrest, p.food, p.siege, p.goods, p.prosp))
  end
  return c
end

local RS   -- restock state, assigned with the restock block below
local tod_get   -- defined with the restock block below (the vendor refresh stamp)
local function till_one(r, day)
  if not r.trader or r.dead then return end
  if r.ap and r.ap.isPlayer then return end
  local ch = r.ch
  if type(ch) ~= "table" and type(ch) ~= "userdata" then return end
  local okp, isp = pcall(ch.isPlayerCharacter, ch)
  if okp and isp then return end
  local key = r.h
  if not key or key == "" then return end
  local R = TL.tr[key]
  if R and R.last == day then return end                                -- раз в игровые сутки: читаем метку один раз в день
  local tsid, tname = town_of(r)
  if not tsid then return end                                           -- бродячий торговец: касса ванильная
  if next(CFG.till_legendary) ~= nil then
    local okn, nm = pcall(ch.getName, ch)
    if okn and nm then for _, n in ipairs(CFG.till_legendary) do if n == nm then return end end end
  end
  local own = ch:getOwnerships()
  local cur = own:getMoney()
  if type(cur) ~= "number" then error("Ownerships:getMoney is " .. type(cur)) end
  if R and R.legend then return end                                     -- legendary till (fix.json vendor_cash_cap.legendary): left to the data
  if not R and cur > CFG.till_max then                                   -- a till above the common cap at first sight is a legendary one
    TL.tr[key] = { legend = true, day = day }
    TL.stats.legend = (TL.stats.legend or 0) + 1
    return
  end
  local W = till_town(tsid, tname, ch, day)
  if not R then                                                          -- первая встреча в сессии = визит игрока
    local kb = W.city and CFG.till_base.city or CFG.till_base.town
    local lo = W.city and CFG.till_base_lo.city or CFG.till_base_lo.town
    R = { base = clamp(cur, lo, kb * CFG.till_base_cap), day = day - CFG.till_visit_days }
    TL.tr[key] = R
  end
  -- one owner: the data fixes the base till, the vanilla restock re-rolls it, Tempo writes only after that refresh: the platoon's refresh stamp
  -- (the one Stock asks the vanilla refresh by) must have moved since we last looked; first sight and an unreadable stamp write nothing
  R.last = day
  local okst, stamp = pcall(function() return r.pl and tod_get(r.pl) end)
  if not okst or type(stamp) ~= "number" then TL.stats.no_stamp = (TL.stats.no_stamp or 0) + 1; return end
  local first = R.stamp == nil
  local moved = (not first) and math.abs(stamp - R.stamp) > 1e-3
  if moved and RS and r.pkey then   -- our own restock shift right after a vanilla restamp is not a second refresh
    local P = RS.pl[r.pkey]
    if P and P.d and P.obs and math.abs(stamp - P.obs) < 1e-3 and math.abs(R.stamp - (stamp - P.d)) < 1e-3 then moved = false; TL.stats.own_shift = (TL.stats.own_shift or 0) + 1 end
  end
  R.stamp = stamp
  if not moved then if first then R.day = day end return end
  TL.stats.after_refresh = (TL.stats.after_refresh or 0) + 1
  local gap = clamp(day - R.day, 1, CFG.till_max_gap)
  R.day, R.seen = day, TL.tick
  TL.stats.traders = TL.stats.traders + 1
  local target = math.floor(clamp(R.base * W.w, 0, CFG.till_max))
  local rate = (cur < target) and CFG.till_rate or CFG.till_down_rate
  local k = 1 - (1 - rate) ^ gap
  local new = math.floor(clamp(cur + (target - cur) * k, 0, math.max(cur, CFG.till_max)) + 0.5)
  if math.abs(new - cur) < CFG.till_min_delta then return end
  if own.setMoney then own:setMoney(new) else own:addMoney(new - cur) end
  local back = own:getMoney()
  if back ~= new then   -- HEALTH: вердикт noeffect только после till_noeff_n промахов подряд у разных торговцев и ни одной удачной записи
    TL.nap = (TL.nap or 0) + 1
    local msg = "money write not applied: " .. tostring(back) .. " vs " .. tostring(new)
    if not TL.wok and TL.nap >= (CFG.till_noeff_n or 3) then TL.fatal = msg .. " (" .. TL.nap .. " traders, none applied)" end
    error(msg)
  end
  TL.wok, TL.nap = true, 0
  local S = TL.stats
  if new > cur then S.raised = S.raised + 1; S.up = S.up + (new - cur) else S.lowered = S.lowered + 1; S.down = S.down + (cur - new) end
  if new < CFG.till_poor * R.base and TL.poor[tsid] ~= day then
    TL.poor[tsid] = day; S.poor = S.poor + 1
    tlog(string.format("TILL poor %s: trader cash %d -> %d (target %d, w=%.2f)", tostring(tname or tsid), cur, new, target, W.w))
  end
end

local function till_tick(h)
  local G = rawget(_G, "KMM_Gov")
  local snap = G and G.snapshot and G.snapshot()
  if not snap or not snap.list then return end
  local n = #snap.list
  if n == 0 then return end
  TL.tick = TL.tick + 1
  local day = math.floor(h / 24)
  for _ = 1, math.min(CFG.till_per_tick, n) do
    TL.cursor = TL.cursor % n + 1
    local r = snap.list[TL.cursor]
    if r then
      local ok, err = pcall(till_one, r, day)
      if TL.fatal then disable("till", TL.fatal, true); return end            -- запись денег не применилась: API не тот — выключаемся сразу
      if not ok then
        TL.errs = TL.errs + 1
        if TL.errs >= 5 and not TL.okc then disable("till", err); return end
      else TL.okc = true end
    end
  end
  if TL.tick % 50 == 0 then for k, R in pairs(TL.tr) do if day - (R.last or R.day) > 10 then TL.tr[k] = nil end end end
end

---------------------------------------------------------------------------------------------- ПОЛКИ (U4): темп пополнения лавки = жизнь города
-- Ваниль: торговый отряд перегенерирует товар раз в vendors refresh time (SQUAD_TEMPLATE; у нас 16 ч, economy.json vendor_turnover) по метке
-- Platoon.traderInventoryRefreshTime (TimeOfDay, RW ✓код). Что в метке — момент прошлого обновления или срок следующего — ? (-> RESTOCK probe).
-- Двигаем только время: ваниль переставила метку (= обновила лавку) -> один сдвиг на P*(1/m - 1) ч, цикл становится ~P/m.
-- Знак сдвига одинаков при обеих трактовках метки (+ч позже, -ч раньше). m = богатство города w (тот же T.town_wealth через till_town), сглажено по суткам.
-- Товар лавки ведёт KMM_Stock (родной refreshInventory(false) по этой же метке + раздача со склада города): Tempo — время, Stock — содержимое.
-- Только торговцы-жители города (Platoon.myBaseHomeTownData / isResidentSquad); бродячие и караваны — ваниль.
-- Выключили блок или весь модуль — несработавший сдвиг снимается (метка возвращается к ванильной) у платунов в снимке; прочие — ваниль со следующего цикла.
-- Единицы: читаем TimeOfDay:getTotalHours(), сдвигаем TimeOfDay:addHours(d) (BindingsReference: TimeOfDay). Пока restock_arm_reads чтений на разных тактах
-- не попали в окно |метка - сейчас| <= restock_plaus_h — только проба без записи (RESTOCK armed); неправдоподобное чтение до этого — блок выключается.
-- Повтор: первая встреча платуна в сессии и после скачка времени (загрузка сейва) — только запоминаем метку; сдвиг только когда ваниль
-- переставила метку на наших глазах. Сдвинутая метка из сейва повторно не сдвигается, загрузка не ускоряет лавку.
RS = { pl = {}, m = {}, logd = {}, cursor = 0, tick = 0, probe = 0, errs = 0, okc = false, dirty = false,
  armed = false, reads = 0, read_tick = -1,
  stats = { platoons = 0, delayed = 0, hastened = 0, restamped = 0, rolled = 0, implausible = 0 } }
T._restock = RS

function T.restock_mult(w)   -- темп пополнения по богатству города: 1 = ваниль, <1 реже, >1 чаще
  local m = clamp(w or 1, CFG.restock_m_min, CFG.restock_m_max)
  if math.abs(m - 1) < CFG.restock_dead then m = 1 end
  return m
end

local function rs_town_m(tsid, tname, ch, day)   -- сглаженный темп города (раз в сутки шаг restock_smooth к цели)
  local c = RS.m[tsid]
  if c and c.day == day then return c.v end
  local tgt = T.restock_mult(till_town(tsid, tname, ch, day).w)
  local v = c and c.v or 1
  v = v + (tgt - v) * CFG.restock_smooth
  if math.abs(v - tgt) < 0.02 then v = tgt end
  RS.m[tsid] = { day = day, v = v }
  return v
end

local function rs_resident(pl, tsid)   -- житель этого города? дом другой -> караван/бродячий; данных нет -> как till (торговец в городе)
  local okh, hsid = pcall(function() local gd = pl.myBaseHomeTownData; return gd and gd.stringID end)
  if okh and type(hsid) == "string" and hsid ~= "" then return hsid == tsid, hsid end
  local okr, res = pcall(function() return pl.isResidentSquad end)
  if okr and type(res) == "boolean" then return res, nil end
  return true, nil
end

function tod_get(pl)   -- часы метки или nil (метка не выставлена)
  local tod = pl.traderInventoryRefreshTime
  if tod == nil then return nil end
  local oku, un = pcall(function() return tod:isUnset() end)
  if oku and un == true then return nil end
  local t = tod:getTotalHours()
  if type(t) ~= "number" or t ~= t then error("traderInventoryRefreshTime:getTotalHours is " .. type(t)) end
  if t <= 0 then return nil end                                         -- нулевая метка: ещё не выставлена, о единицах не судим
  return t
end

local function tod_shift(pl, t, d)   -- сдвиг на d часов через addHours с проверкой; поле отдано копией -> пишем значение целиком
  local tod = pl.traderInventoryRefreshTime
  tod:addHours(d)
  local back = tod_get(pl)
  if back and math.abs(back - (t + d)) < 1e-3 then return true end
  if back and math.abs(back - t) < 1e-3 then
    pl.traderInventoryRefreshTime = tod
    back = tod_get(pl)
    if back and math.abs(back - (t + d)) < 1e-3 then return true end
  end
  return false, back
end

local function rs_plausible(t, now)   -- метка в часах того же отсчёта, что и мир? до restock_plaus_h*1.2 ч игры дни и часы не различить
  return now >= 1.2 * CFG.restock_plaus_h and math.abs(t - now) <= CFG.restock_plaus_h
end

local function restock_one(r, day, now)
  if not r.trader or r.dead then return end
  if r.ap and r.ap.isPlayer then return end
  local pl, key = r.pl, r.pkey
  if not pl or not key or key == "" then return end
  local R = RS.pl[key]
  if R and R.chk == RS.tick then return end                              -- платун уже смотрели в этом такте (другой член отряда)
  local tsid, tname = town_of(r)
  if not tsid then return end                                           -- вне города: ваниль
  if not R then
    local res, home = rs_resident(pl, tsid)
    R = { res = res }
    RS.pl[key] = R
    if RS.probe < CFG.restock_probe_log then
      RS.probe = RS.probe + 1
      local okt, t0 = pcall(tod_get, pl)
      tlog(string.format("RESTOCK probe %s: resident=%s home=%s refresh_time=%s now=%.1f", tostring(tname), tostring(res), tostring(home), tostring(okt and t0), now))
    end
  end
  R.chk, R.seen = RS.tick, day
  if not R.res then return end                                          -- караван/бродячий торговец: ваниль
  local t = tod_get(pl)
  if not t then return end
  if not RS.armed then                                                  -- проба единиц: только чтение
    if now < 1.2 * CFG.restock_plaus_h then return end
    if not rs_plausible(t, now) then
      RS.fatal = string.format("refresh time units implausible: %.2f vs now %.1f h", t, now); error(RS.fatal)
    end
    if RS.read_tick ~= RS.tick then RS.read_tick = RS.tick; RS.reads = RS.reads + 1 end
    if RS.reads >= CFG.restock_arm_reads then RS.armed = true; tlog(string.format("RESTOCK armed: %d plausible reads (last %.1f vs now %.1f h)", RS.reads, t, now)) end
  end
  local fresh = not R.obs
  if R.obs and math.abs(t - R.obs) < 1e-3 then return end               -- метка та же, что мы видели/записали
  R.obs, R.d = t, nil
  if fresh or not RS.armed then return end                               -- первая встреча/после загрузки: запомнить, не сдвигать
  RS.stats.restamped = RS.stats.restamped + 1                            -- ваниль обновила лавку и переставила метку на наших глазах
  if not rs_plausible(t, now) then RS.stats.implausible = RS.stats.implausible + 1; return end
  RS.stats.platoons = RS.stats.platoons + 1
  local m = rs_town_m(tsid, tname, r.ch, day)
  if math.abs(m - 1) < CFG.restock_dead then return end
  local P = CFG.restock_period_h
  local lo, hi = math.min(t, now - P), math.max(t, now + P / CFG.restock_m_min)   -- метку не уводим дальше этого окна
  local new = clamp(t + P * (1 / m - 1), lo, hi)
  local d = new - t
  if math.abs(d) < CFG.restock_min_shift_h then return end
  local ok, back = tod_shift(pl, t, d)
  if not ok then RS.fatal = "refresh time write not applied: " .. tostring(back) .. " vs " .. tostring(new); error(RS.fatal) end
  R.obs, R.d, RS.dirty = new, d, true
  local S = RS.stats
  if d > 0 then S.delayed = S.delayed + 1 else S.hastened = S.hastened + 1 end
  if RS.logd[tsid] ~= day then
    RS.logd[tsid] = day
    tlog(string.format("RESTOCK shift %s: m=%.2f %+.1fh (cycle ~%.0fh)", tostring(tname or tsid), m, d, P / m))
  end
end

local function restock_rollback()   -- снять несработавшие сдвиги: метка не менялась с нашей записи -> вернуть ванильную; только платуны снимка
  local G = rawget(_G, "KMM_Gov")
  local snap = G and G.snapshot and G.snapshot()
  local by = snap and snap.by_pkey
  local left = false
  for key, R in pairs(RS.pl) do
    if R.d then
      local recs = by and by[key]
      local pl = recs and recs[1] and recs[1].pl
      if pl then
        local okt, t = pcall(tod_get, pl)
        if okt and t and R.obs and math.abs(t - R.obs) < 1e-3 then
          local okw, done = pcall(tod_shift, pl, t, -R.d)
          if okw and done then RS.stats.rolled = RS.stats.rolled + 1 end
        end
        R.d, R.obs = nil, nil
      else left = true end
    end
  end
  if not left then RS.dirty = false; tlog("RESTOCK off: shifts rolled back (" .. RS.stats.rolled .. ")") end
end

local function restock_tick(h)
  local G = rawget(_G, "KMM_Gov")
  local snap = G and G.snapshot and G.snapshot()
  if not snap or not snap.list then return end
  local n = #snap.list
  if n == 0 then return end
  if RS.last_h and (h < RS.last_h - 0.5 or h - RS.last_h > CFG.restock_jump_h) then   -- скачок времени (загрузка сейва): метки чужие, запоминаем заново
    RS.pl = {}
    tlog(string.format("RESTOCK time jump %.1f -> %.1f h: re-observe", RS.last_h, h))
  end
  RS.last_h = h
  RS.tick = RS.tick + 1
  local day = math.floor(h / 24)
  for _ = 1, math.min(CFG.restock_per_tick, n) do
    RS.cursor = RS.cursor % n + 1
    local r = snap.list[RS.cursor]
    if r then
      local ok, err = pcall(restock_one, r, day, h)
      if RS.fatal then disable("restock", RS.fatal, true); return end         -- запись метки не применилась: поле не то — выключаемся сразу
      if not ok then
        RS.errs = RS.errs + 1; RS.last_err = tostring(err)
        if RS.errs >= 5 and not RS.okc then disable("restock", err); return end
      else RS.okc = true end
    end
  end
  if RS.tick % 50 == 0 then for k, R in pairs(RS.pl) do if day - (R.seen or day) > CFG.restock_forget_days then RS.pl[k] = nil end end end
end

local function restock_off(now)   -- блок/модуль выключен: откат сдвигов, раз в restock_seconds, пока есть что снимать
  if not RS.dirty or (RS.t_off and now - RS.t_off < CFG.restock_seconds) then return end
  RS.t_off = now
  if not pcall(restock_rollback) then RS.dirty = false end
end

---------------------------------------------------------------------------------------------- тик
local function summary(h)
  local day = math.floor(h / 24)
  if RT.day == nil then RT.day = day; return end
  if day == RT.day then return end
  RT.day = day
  if CFG.log_day_summary then
    local s, n = RT.stats, 0
    for _ in pairs(RT.npc) do n = n + 1 end
    local chh = s.ch_h or 0
    tlog(string.format("day %d: max_fatigue=%.2f min_speed_mult=%.3f run_h=%.1f rest_h=%.1f grouped_h=%.1f slow_share=%.2f (%.1f of %.1f char-h above %.2f) npc_set=%d npc_restore=%d npc_tracked=%d disabled=%s",
      day, s.max_fat, s.min_mult, s.run_h, s.rest_h, s.grouped_h or 0, chh > 0 and (s.slow_ch_h or 0) / chh or 0, s.slow_ch_h or 0, chh, CFG.slow_threshold,
      s.npc_set, s.npc_restore, n, next(DISABLED) and "yes" or "none"))
    s.max_fat, s.min_mult, s.run_h, s.rest_h, s.grouped_h, s.ch_h, s.slow_ch_h = 0, 1, 0, 0, 0, 0, 0
    local g = HG.stats
    if on("npc_hunger") or on("npc_feed") or on("slave_hunger") or on("npc_starve") then tlog(string.format("HUNGER day %d: visited=%d drained=%.0f ate=%d town_meals=%d slave_rations=%d supplies=%d starved=%d vanilla_ate=%d meals_short=%d meals_capped=%d floored=%d drain_h=%.1f pace=%s brake=%d refugee_food_removed=%d caught_up=%d catchup_h=%.0f catchup_ate=%d caged_unfed=%d",
      day, g.visited, g.drained, g.ate, g.town_meals, g.slave_rations, g.supplies, g.starved, g.vanilla_ate, g.meals_short, g.meals_capped, g.floored, g.drained_h, HG.pace and string.format("%.2f", HG.pace) or "unmeasured", g.death_brake, g.refugee_food_removed or 0, g.caught_up, g.catchup_h, g.catchup_ate, g.caged_unfed or 0)) end
    for fn, c in pairs(HG.fed_by) do tlog("HUNGER: slaves fed by " .. tostring(fn) .. " (" .. c .. ")") end
    if on("drive_probe") or on("drive_mark") then
      local nat = rawget(_G, "KMM_Native")
      local okd, ds = pcall(function() return type(nat) == "table" and type(nat.drive_stats) == "function" and nat.drive_stats() or nil end)
      if okd and type(ds) == "table" then
        tlog(string.format("DRIVE day %d: hungry_seen=%d no_food=%d marked=%d skipped=%d | native hook=%d bias=%d marks=%d find_shop=%d shopping=%d relax=%d food_home=%d food_one=%d needy_seen=%d biased=%d read_fail=%d",
          day, DR.seen, DR.nofood, DR.marks, DR.skipped, ds.hook or 0, ds.bias or 0, ds.marks or 0, ds.find_shop or 0, ds.shopping or 0, ds.relax or 0, ds.food_home or 0, ds.food_one or 0, ds.needy_seen or 0, ds.biased or 0, ds.read_fail or 0))
      else tlog(string.format("DRIVE day %d: hungry_seen=%d no_food=%d marked=%d skipped=%d | native drive_stats not available", day, DR.seen, DR.nofood, DR.marks, DR.skipped)) end
      DR.seen, DR.nofood, DR.marks, DR.skipped = 0, 0, 0, 0
    end
    HG.fed_by = {}
    for k in pairs(g) do g[k] = 0 end
    local ts = TL.stats
    if on("till") then
      tlog(string.format("TILL day %d: traders=%d raised=%d lowered=%d up=%d down=%d poor=%d after_refresh=%d no_stamp=%d", day, ts.traders, ts.raised, ts.lowered, ts.up, ts.down, ts.poor, ts.after_refresh or 0, ts.no_stamp or 0))
    end
    for k in pairs(ts) do ts[k] = 0 end
    local rs = RS.stats
    if on("restock") then
      tlog(string.format("RESTOCK day %d: platoons=%d delayed=%d hastened=%d restamped=%d implausible=%d armed=%s", day, rs.platoons, rs.delayed, rs.hastened, rs.restamped, rs.implausible, tostring(RS.armed)))
    end
    for k in pairs(rs) do if k ~= "rolled" then rs[k] = 0 end end
  end
end

local function g_tick()
  if not CFG.enabled or DISABLED.all or paused("all") then pcall(restock_off, os.clock()); return end
  local now = os.clock()
  if not RT.t_start then RT.t_start = now end
  if RT.t_poll and now - RT.t_poll < CFG.poll_seconds then return end
  RT.t_poll = now
  if not RT.ready then
    local okp, pcs = pcall(function() return getPlayerInterface():getAllPlayerCharacters() end)
    local any = false; if okp and pcs then pcall(function() for _ in pairs(pcs) do any = true; break end end) end   -- список движка - userdata: next() на нём падает (лог 2026-11-13), pairs работает
    if not any then return end
    RT.pre = (RT.pre or 0) + 1
    if now - RT.t_start < CFG.start_delay_seconds or RT.pre < CFG.start_delay_polls then return end
    RT.ready = true; RT.last_h = game_hours()
    -- выключатели и темпы из rules/conductor.json params.tempo (тот же тип, только существующие ключи CFG)
    pcall(function()
      local C = rawget(_G, "KMM_Conductor"); local cf = C and C.cfg and C.cfg()
      local tp = cf and cf.params and cf.params.tempo
      if type(tp) ~= "table" then return end
      for k, v in pairs(tp) do if k ~= "_doc" and CFG[k] ~= nil and type(CFG[k]) == type(v) then CFG[k] = v end end
    end)
    tlog("start v1 (fatigue=" .. tostring(CFG.player_fatigue) .. " slow_max=" .. CFG.slow_max .. " hunger_extra=" .. CFG.hunger_extra .. " npc=" .. tostring(CFG.npc_pace) .. " till=" .. tostring(CFG.till) .. " restock=" .. tostring(CFG.restock) .. ")")
    return
  end
  local h = game_hours()
  if h then pcall(summary, h) end
  if on("player_fatigue") or on("player_slow") or on("player_hunger") then
    local ok, err = pcall(player_tick, h)
    if not ok then disable("player_fatigue", err); disable("player_slow", err); disable("player_hunger", err) end
  end
  if on("npc_pace") and (not RT.t_npc or now - RT.t_npc >= CFG.npc_seconds) then
    RT.t_npc = now
    local ok, err = pcall(npc_tick)
    if not ok then disable("npc_pace", err) end
  end
  if h and (on("npc_hunger") or on("player_hunger")) and not HG.cal then
    local okc, errc = pcall(calibrate, h)
    if not okc then HG.cal_err = true; tlog("HUNGER calibration failed: " .. tostring(errc)) end
  end
  if h and on("npc_hunger") and HG.cal and (not RT.t_pace or now - RT.t_pace >= 15) then
    RT.t_pace = now
    local okp, errp = pcall(measure_pace, h)
    if not okp and not HG.pace_err then HG.pace_err = true; tlog("HUNGER pace read failed: " .. tostring(errp)) end
  end
  if h and on("npc_hunger") and (not RT.t_hunger or now - RT.t_hunger >= CFG.hunger_seconds) then
    RT.t_hunger = now
    local ok, err = pcall(hunger_tick, h)
    if not ok then disable("npc_hunger", err); disable("npc_feed", err); disable("slave_hunger", err) end
  end
  if h and on("till") and (not RT.t_till or now - RT.t_till >= CFG.till_seconds) then
    RT.t_till = now
    local ok, err = pcall(till_tick, h)
    if not ok then disable("till", err) end
  end
  if h and (not RT.t_rs or now - RT.t_rs >= CFG.restock_seconds) then
    RT.t_rs = now
    if on("restock") then
      local ok, err = pcall(restock_tick, h)
      if not ok then disable("restock", err) end
    else pcall(restock_off, now) end
  end
end

function T.tick() local ok, err = pcall(g_tick); if not ok then disable("all", err) end end
function T.status()
  local pz = {}
  for k in pairs(PAUSED) do if paused(k) then pz[k] = true else PAUSED[k] = nil end end
  return { ready = RT.ready, disabled = DISABLED, paused = pz, stats = RT.stats }
end
function T.fatigue() local out = {}; for k, s in pairs(RT.chars) do out[k] = s.f end; return out end

local function guarded(fn) return function(...) local ok, err = pcall(fn, ...); if not ok then disable("all", err) end end end
if Events and Events.on then
  T._handler = Events.on("GameWorld::charsUpdate", guarded(function()
    local G = rawget(_G, "KMM_Gov")
    if G and G.run then return G.run("tempo", T.tick) end
    return T.tick()
  end))
end

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_Tempo ~= nil then rawset(_G, "KMM_Tempo", KMM_Tempo) end
