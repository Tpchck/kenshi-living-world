-- KMM_Limbs — сапоги на протезах ног (плейтест 2026-11-17: «не могу носить обувь, когда обе ноги протезы; разреши всем»).
-- Ванила: когда заменены обе ноги, движок выключает секцию сапог персонажа (InventorySection слота ATTACH_BOOTS, enabled = false).
--   Правило в коде движка, поля в данных нет (RACE "no shoes" — запрет расы, его не трогаем).
-- Рантайм возвращает ванильную секцию: раз в tick_gap с у каждого персонажа игрока, у которого обе ноги на месте (своя или протез,
--   LimbState 0/2, хотя бы одна — протез) и раса носит обувь (RaceData.noShoes = false), выключенная секция сапог включается
--   (InventorySection:setEnabled(true)). Культя или раздавленная нога — секция остаётся выключенной (ванильный запрет).
--   Завербованный получает слот, как только стал персонажем игрока; NPC мира слот не нужен (одежду им выдаёт спавн).
-- Признак: logs/debug.log "[KMM_Limbs] boots slot unlocked: <имя> (total N)" — не чаще log_gap с на персонажа.
-- Безотказность: вызовы движка под pcall; ошибка у отдельного персонажа -> он пропускается до перезапуска; ошибка у всех ->
--   пауза реестра KMM_Gov (ключ KMM_Limbs.boots) и повтор, без Gov — до перезапуска.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local M = rawget(_G, "KMM_Limbs") or {}
rawset(_G, "KMM_Limbs", M)
M.cfg = M.cfg or { enabled = true, tick_gap = 1.5, log_gap = 60, log = KMM_ROOT("C:/KenshiModMap/logs/debug.log") }
M.stats = M.stats or { unlocked = 0, checks = 0, skipped_chars = 0 }
local CF = M.cfg
local BOOTS = 9                 -- AttachSlot.ATTACH_BOOTS (Enums.h)
local LEFT_LEG, RIGHT_LEG = 2, 3  -- RobotLimbs::Limb
local L_ORIG, L_ROBOT = 0, 2    -- LimbState: LIMB_ORIGINAL, LIMB_REPLACED (1 культя, 3 раздавлена)
local KEY = "KMM_Limbs.boots"
local LASTCLK, LASTLOG, SKIP, OFF = 0, {}, {}, false

local function log(msg)
  pcall(function()
    local f = io.open(CF.log, "a")
    if f then f:write(os.date("%Y-%m-%d %H:%M:%S"), " [KMM_Limbs] ", tostring(msg), "\n"); f:close() end
  end)
end
local function HG() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
local function up()
  if OFF then return false end
  local g = HG(); if not g then return true end
  local ok, r = pcall(g.h_up, KEY)
  return (not ok) or r ~= false
end
local function fail(err)
  local g, p = HG(), nil
  if g then local ok, r = pcall(g.h_fail, KEY, err); if ok then p = r end end
  if type(p) == "number" then log("failed, retry in " .. p .. " s: " .. tostring(err))
  else OFF = true; log("disabled until restart: " .. tostring(err)) end
end

local function hkey(ch)
  local h = ch:getHandle()
  if type(h) == "string" then return h end
  return h:toString()
end

-- обе ноги на месте (своя или протез) и хотя бы одна — протез: ванила заперла слот, а носить сапоги есть на чём
local function legs_allow(ch)
  local med = ch.medical
  local rl = med and med.robotLimbs
  if not rl then return false end
  local a, b = tonumber(rl:getState(LEFT_LEG)), tonumber(rl:getState(RIGHT_LEG))
  local function on(s) return s == L_ORIG or s == L_ROBOT end
  return on(a) and on(b) and (a == L_ROBOT or b == L_ROBOT)
end

-- true = секция включена сейчас
local function unlock(ch)
  if not legs_allow(ch) then return false end
  local race = ch:getRace()
  if race and race.noShoes then return false end
  local inv = ch:getInventory()
  local sec = inv and inv:getSectionOfType(BOOTS)
  if not sec or sec:getEnabled() then return false end
  sec:setEnabled(true)
  return true
end

function M.tick()
  local now0 = os.clock()   -- период внутри тика: кадр, отложенный бюджетом KMM_Gov, не съедает период
  if now0 - LASTCLK < CF.tick_gap then return end
  LASTCLK = now0
  if not CF.enabled or not up() then return end
  local ok, pcs = pcall(function() return getPlayerInterface():getAllPlayerCharacters() end)
  if not (ok and pcs) then return end
  local n, errs, first = 0, 0, nil
  local now = os.clock()
  for _, ch in pairs(pcs) do
    local okk, key = pcall(hkey, ch)
    if okk and key and not SKIP[key] then
      n = n + 1; M.stats.checks = M.stats.checks + 1
      local oku, done = pcall(unlock, ch)
      if not oku then
        errs = errs + 1; first = first or done
        SKIP[key] = true; M.stats.skipped_chars = M.stats.skipped_chars + 1
      elseif done then
        M.stats.unlocked = M.stats.unlocked + 1
        if now - (LASTLOG[key] or -1e9) >= CF.log_gap then
          LASTLOG[key] = now
          local okn, nm = pcall(ch.getName, ch)
          log(string.format("boots slot unlocked: %s (total %d)", okn and tostring(nm) or "?", M.stats.unlocked))
        end
      end
    end
  end
  if n > 0 and errs == n then
    for k in pairs(SKIP) do SKIP[k] = nil end   -- сбой API, а не персонажа: после паузы проверяются все
    fail(first)
  elseif errs > 0 then
    log(string.format("%d character(s) skipped until restart: %s", errs, tostring(first)))
    local g = HG(); if g then pcall(g.h_ok, KEY) end
  else
    local g = HG(); if g then pcall(g.h_ok, KEY) end
  end
end

function M.disabled() return OFF or not up() end

if rawget(_G, "Events") and Events.on and not M._hooked then
  M._hooked = true
  local function guarded(fn) return function(...) local ok, e = pcall(fn, ...); if not ok then fail(e) end end end
  Events.on("GameWorld::charsUpdate", guarded(function()
    local G = rawget(_G, "KMM_Gov")
    if G and G.run then G.run("limbs", M.tick) else M.tick() end   -- G.run: заслонка загрузки, учёт времени, сторож зависаний
  end))
end
