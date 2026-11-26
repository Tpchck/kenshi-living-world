-- KMM_Ore v3 (2026-11-15) — рудные узлы игрока как часть жилы региона (docs/core/economy_player.md, раздел «Руда»).
--
-- v1 вешал хуки движка при загрузке скрипта (ProductionBuilding::_NV_operate, Building::_NV_onBuildingLoaded) — игра падала
-- сразу после загрузки сейва. v2/v3: при загрузке модуль только объявляет функции, таблицу KMM_Ore и один обработчик общего тика
-- GameWorld::charsUpdate; ни I/O, ни вызовов API игры. Конфиг и данные читаются лениво в первом тике, работа — после задержки.
--
-- Что считается (всё под pcall, ошибка отключает только свою часть до конца сессии, причина → logs/debug.log):
--   * труд персонажей игрока: действие → цель (subject, затем currentSubTarget) → здание → рудный шаблон; часы работы
--     списываются с запаса узла R («работо-часы»);
--   * автоматические буры игрока (шаблоны с auto в ore_templates.lua): скан зданий вокруг персонажей (getObjectsWithinSphere),
--     часы работы под питанием без шахтёра;
--   * приказ игрока на рудный узел (PlayerInterface::newPlayerTaskSelectedCharacters, подписка в первом рабочем тике):
--     TaskType приказа добавляется к рабочим задачам сессии (LEARN) — счёт не зависит от догадки о номере задачи;
--   * выход: _resourceMiningLevel = base * max(floor, (R/R0)^k) * жила региона; base — ванильный уровень при первом контакте,
--     жила региона = KMM_Conductor.region_ore (остаток мировых жил вокруг узла; NPC и игрок черпают её вместе);
--     ORE4: рычаг подтверждён разбором exe (getter = чтение поля, operate умножает выработку на него); движок пересчитывает
--     поле при загрузке/постройке — чужое значение поля становится новой base, затем наш множитель пишется снова (apply_level);
--   * труд игрока × player_to_world списывается с ближайшей жилы мира порциями (KMM_Conductor.player_mined);
--   * состояние узлов — в состоянии дирижёра S.ore_nodes (пишется в сейв вместе с миром и откатывается с ним);
--     без дирижёра — файл logs/ore_nodes_<мир>.tsv (он же пишется всегда как запасной и для импорта);
--   * лог — logs/ore.log: active, NEW, MINE, AUTO, ORDER/LEARN, CHAIN (где обрывается цепочка), SKIP, DEPLETED.


-- T-003 (pillar P1, a world in synergy; returned from a4f55e1^): the player's ore nodes are part of the region's vein, the
-- vein of the conductor model shrinks with the player's work, its owner counts the iron (relations, vanilla tax men), a hungry
-- faction raids the working mine, town miners (KMM_Town) draw their town's vein. Root of "nodes=0 machines_seen=0" (17.11):
-- the chain stopped at the target building. The work target was the first field (subject, then currentSubTarget) that held a
-- building, even when that building was no ProductionBuilding, and a non-production target was dropped without a line
-- (CHAIN not_production=26 on OPERATE_MACHINERY). Now the field whose building is a ProductionBuilding wins; an ore template
-- without one still counts the work against the vein (no level write) and says so once (NOPB); any other non-production target
-- is named once (SKIP ... not a ProductionBuilding). On 18.11 the module stood in runtime_off (probe ore_module polls=0).
-- T-008 step 2 (playtest 12.11-24.11: mines loaded in towns and stone slave camps, NPCs mined, the player mined a mine not his
-- own, yet "nodes=0 machines_seen=0" for two weeks). Roots: only player characters were polled, only player auto drills were
-- registered, stone mines were no ore template, KMM_Town counted town miners only without the pretend labour (190/221) town
-- and camp workers really run. Now this module is the one owner of the mine loop: every loaded ore or stone mine is a
-- registry entry (building handle string); its workers come from the mine's own operator set (UseableStuff.currentOperators,
-- getOccupant), from loaded NPCs near it whose current action is labour on it (KMM_Gov snapshot), from player characters
-- (action and job Taskers) and, when nobody is named, from its output growth. Every worker runs one clock, so two sources
-- never count one man twice. Player hours drain the node and the nearest world vein; NPC hours only say where the crew works:
-- the conductor's town vein is their one depletion (KMM_Conductor.npc_mined, capped by the vein's yield and the owner's need),
-- the node R stays the player's ledger; the output lever _resourceMiningLevel follows node x region vein.
-- Switch: runtime_off "ore". Log: logs/ore.log (LINK worker -> node, CHAIN nodes/mines/linked/workers/via, API first reads).
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
local TAG = "[KMM_Ore] "
local VERSION = "v3"

local DEFAULTS = {
  ore_enabled = true, write_level = true, tick_source = "own",
  log_path = KMM_ROOT("C:/KenshiModMap/logs/ore.log"), debug_log = KMM_ROOT("C:/KenshiModMap/logs/debug.log"),
  state_path = KMM_ROOT("C:/KenshiModMap/logs/ore_nodes_%s.tsv"), world_key = "conductor", state_in_save = true,
  start_delay_seconds = 8, start_delay_polls = 8, start_delay_hours = 0.05,
  poll_seconds = 1.0, chars_per_poll = 4, work_radius = 800, max_dt_hours = 2.0, work_task_types = { 87, 152, 189 },
  pretend_task_types = { 190, 221 }, subject_fields = { "subject", "currentSubTarget" }, diag_task_checks = 3,
  diag_char_s = 120,   -- T-008: a foreign task type is inspected for its target at most once per character per this many seconds (os.clock)
  labour_task_types = { 87, 152, 189, 190, 221 },   -- T-008: NPC labour at a mine (town and camp workers mostly run the pretend 190/221)
  approach_task_types = { 1, 29, 31, 62 },          -- T-008: a player's job Taskers are read only while he walks/stands (not fighting)
  learn_orders = true, learn_max = 4,
  scan_enabled = true, scan_seconds = 20, scan_parts = 4, scan_part_radius = 1500, scan_part_offset = 1060, scan_part_max = 400, scan_chunk = 60,
  auto_rate = 1.0, auto_max_hours = 6,
  mines_max = 150, mines_per_pass = 4, npc_chunk = 150, npc_inspect = 6, npc_probe = 2, npc_radius = 800, snap_ttl = 4, link_max = 60,
  miner_recent_hours = 0.5,
  region_live = true, region_k = 1.0, region_floor = 0.2, region_refresh_hours = 6,
  feed_conductor = true, player_to_world = 0.25, npc_to_world = 0.25, feed_every_hours = 2, recent_days = 10,
  save_every_seconds = 60, log_every_hours = 6, diag_every_hours = 12,
  templates = {},
  classes = { surface = { R0 = 400, k = 1.5, floor = 0.02, regen_per_day = 0 }, mine = { R0 = 1200, k = 1.0, floor = 0.25, regen_per_day = 24 } },
}

local cfg            -- nil до первого тика
local TASKS, PRETEND, LEARNED, LABOUR, APPROACH = {}, {}, {}, {}, {}
local WORLD_RES = { iron = true, copper = true }   -- resources of the conductor veins (stone mines deplete locally only)
local TPL, FUNCS = {}, {}   -- stringID -> { cls, res, auto } | false (не руда); stringID функциональности -> ресурс
local DISABLED = {}
local RT = {         -- состояние сессии (не сейва)
  t_poll = {}, ready = false, polls = 0, seen_clock = nil, seen_day = nil,
  world = nil, S = false, nodes = {}, view = {}, dirty = false, t_save = 0, rr = 0, char_day = {}, diag_task = {}, diag_char = {}, at_node_ck = {}, link_seen = {}, link_n = 0, task_api_error = {}, diag_tpl = {},
  feed = {}, feed_day = nil, t_scan = -1e9, scan_rr = 0, buf = nil, hooked = nil, order_seen = {},
  chain = {}, chain_keys = {}, chain_day = nil, src = "?", phase = 0,
  -- T-008: registry of loaded mines (building handle string -> entry), worker clocks and the CHAIN window
  mines = {}, mine_list = {}, mrr = 0, nrr = 0, wlast = {}, wwho = {}, pkeys = {}, api = {}, api_logged = {}, day = nil, grid = nil,
  npc_miss = {}, scan_part = 0, scan_c = nil,
  win = { workers = {}, via = {}, npc_tasks = {}, linked = {} },
  stats = { polls = 0, work_hours = 0, auto_hours = 0, npc_hours = 0, writes = 0, nodes_new = 0, saves = 0, orders = 0, scans = 0, fed = 0, npc_fed = 0, links = 0 },
}

---------------------------------------------------------------------------------------------- лог и guard
-- Только целый UTF-8 в логи: LuaJIT обрезает имя чанка в тексте ошибки ([string "-- KMM_Ore v3 — …"]) по байтам,
-- посреди кириллической буквы; битый байт ломает чтение лога (session_report, тесты). Невалидные байты → «?».
local function utf8_clean(s)
  s = tostring(s)
  if not s:find("[\128-\255]") then return s end
  local out, i, n = {}, 1, #s
  while i <= n do
    local c = s:byte(i)
    local len = c < 0x80 and 1 or (c >= 0xC2 and c <= 0xDF) and 2 or (c >= 0xE0 and c <= 0xEF) and 3 or (c >= 0xF0 and c <= 0xF4) and 4 or 0
    local good = len > 0 and i + len - 1 <= n
    for j = i + 1, i + len - 1 do
      if not good then break end
      local b = s:byte(j)
      if b < 0x80 or b > 0xBF then good = false end
    end
    if good then out[#out + 1] = s:sub(i, i + len - 1); i = i + len else out[#out + 1] = "?"; i = i + 1 end
  end
  return table.concat(out)
end
local function append(path, line)
  line = utf8_clean(line)
  local ok, f = pcall(io.open, path, "a")
  if ok and f then f:write(line, "\n"); f:close(); return true end
  return false
end
local function klog(msg)
  msg = utf8_clean(TAG .. tostring(msg))
  local kl = rawget(_G, "KenshiLua")
  if not (kl and pcall(function() kl.log(msg) end)) then print(msg) end
end
local function game_day()
  local ok, d = pcall(function() return rawget(_G, "getGameWorld")():getTimeStamp_inGameHours():getTotalDays() end)
  if ok and type(d) == "number" then return d end
  return nil
end
local function olog(msg)
  append((cfg and cfg.log_path) or DEFAULTS.log_path,
    os.date("%Y-%m-%d %H:%M:%S") .. "\t" .. string.format("day %.2f", game_day() or -1) .. "\t" .. tostring(msg))
end
local function dlog(msg)
  append((cfg and cfg.debug_log) or DEFAULTS.debug_log, os.date("%Y-%m-%d %H:%M:%S") .. " [KMM_Ore] " .. tostring(msg))
  klog(msg)
end
-- HEALTH: отказы идут в реестр KMM_Gov (ключи KMM_Ore.<механика>): пауза 60/300/1800 с и повтор; без Gov - до перезапуска.
-- Навсегда (noapi) - только доказанное отсутствие API: нет lektor/getObjectsWithinSphere для скана.
local function HG() local g = rawget(_G, "KMM_Gov"); if type(g) == "table" and type(g.h_fail) == "function" then return g end end
local DISABLED_P, RETRY = {}, {}
local function is_down(nm)
  if not DISABLED[nm] then return false end
  local key = DISABLED_P[nm]
  local g = HG()
  if key and g then
    local ok, up = pcall(g.h_up, key)
    if (not ok) or up ~= false then DISABLED[nm], DISABLED_P[nm], RETRY[nm] = nil, nil, true; return false end
  end
  return true
end
local function go_down(nm, err, what)
  DISABLED[nm], DISABLED_P[nm], RETRY[nm] = true, nil, nil
  local g, p = HG(), nil
  if g then local ok, r = pcall(g.h_fail, "KMM_Ore." .. nm, err); if ok and type(r) == "number" then p = r end end
  if p then DISABLED_P[nm] = "KMM_Ore." .. nm end
  dlog((what or nm) .. (p and (" failed, retry in " .. p .. " s: ") or " disabled until restart: ") .. tostring(err))
end
local function go_ok(nm) if RETRY[nm] then RETRY[nm] = nil; local g = HG(); if g then pcall(g.h_ok, "KMM_Ore." .. nm) end end end
local function guarded(nm, fn)
  return function(...)
    if is_down(nm) then return end
    local ok, err = pcall(fn, ...)
    if not ok then go_down(nm, err) else go_ok(nm) end
  end
end
local function conductor() return rawget(_G, "KMM_Conductor") end

---------------------------------------------------------------------------------------------- конфиг и шаблоны (лениво)
local function load_cfg()
  local c = {}
  for k, v in pairs(DEFAULTS) do c[k] = v end
  local ok, user = pcall(require, "ore_config")
  if ok and type(user) == "table" then for k, v in pairs(user) do c[k] = v end end
  cfg = c
  -- B7 (EnumsReference TaskType): 87 OPERATE_MACHINERY, 152 OPERATE_AUTOMATIC_MACHINERY, 189 AUTO_LABOURING_MINES — добыча;
  -- 190/221 — «изображать работу» без выработки: не считаем. Базовый список объединяется со списком ore_config.
  TASKS, PRETEND, LABOUR, APPROACH = {}, {}, {}, {}
  for _, t in ipairs(DEFAULTS.work_task_types) do TASKS[t] = true end
  for _, t in ipairs(cfg.work_task_types or {}) do TASKS[t] = true end
  for _, t in ipairs(cfg.pretend_task_types or DEFAULTS.pretend_task_types) do PRETEND[t] = true; TASKS[t] = nil end
  for _, t in ipairs(cfg.labour_task_types or DEFAULTS.labour_task_types) do LABOUR[t] = true end
  for _, t in ipairs(cfg.approach_task_types or DEFAULTS.approach_task_types) do APPROACH[t] = true end
  TPL, FUNCS = {}, {}
  local okt, gen = pcall(require, "ore_templates")   -- генератор _dev/gen_ore_templates.py: все рудные узлы и буры цепочки модов
  if okt and type(gen) == "table" then
    for sid, v in pairs(gen.templates or {}) do
      if type(v) == "table" then TPL[sid] = { cls = v[1], res = v[2], auto = v[3] == true } end
    end
    for sid, r in pairs(gen.funcs or {}) do FUNCS[sid] = r end
  else
    klog("ore_templates not loaded, ore_config.templates only: " .. tostring(gen))
  end
  for sid, cls in pairs(cfg.templates or {}) do   -- ручной список поверх: "surface" | "mine" | false (исключить)
    if cls == false then TPL[sid] = false
    elseif type(cls) == "string" then
      local t = TPL[sid] or {}
      t.cls = cls
      TPL[sid] = t
    end
  end
  if not (ok and type(user) == "table") then klog("ore_config not loaded, defaults used: " .. tostring(user)) end
end
local function count_tpl() local n = 0; for _, v in pairs(TPL) do if v then n = n + 1 end end; return n end

-- шаблон здания → (tpl, запись) | (tpl, nil) — не руда. Сначала таблица, затем запасной путь по функциональности шаблона.
local function classify(gd)
  local tpl = gd and gd.stringID
  if type(tpl) ~= "string" then return nil, nil end
  local t = TPL[tpl]
  if t == false then return tpl, nil end
  if t then
    if t.cls and cfg.classes[t.cls] then return tpl, t end
    return tpl, nil
  end
  if is_down("funcs") or next(FUNCS) == nil then TPL[tpl] = false; return tpl, nil end
  local ok, res = pcall(function()
    local n = tonumber(gd:getListSize("functionality")) or 0
    for i = 0, math.min(n, 5) - 1 do   -- индексы 0..n-1: getFromList за концом списка — чтение мимо вектора в C++
      local f = gd:getFromList("functionality", i)
      if f and FUNCS[f] then return FUNCS[f] end
    end
    return nil
  end)
  if not ok then go_down("funcs", res, "funcs fallback"); TPL[tpl] = false; return tpl, nil end
  go_ok("funcs")
  if not res then TPL[tpl] = false; return tpl, nil end
  local nm = string.lower(tostring(gd.name or ""))
  t = { cls = (nm:find("drill") or nm:find("mine")) and "mine" or "surface", res = res, auto = nm:find("auto") ~= nil }
  TPL[tpl] = t
  olog(string.format("LEARN template %s (%s) class=%s res=%s auto=%s: ore functionality, not in ore_templates", tpl, tostring(gd.name), t.cls, res, tostring(t.auto)))
  return tpl, t
end

---------------------------------------------------------------------------------------------- состояние узлов
-- запись узла (сериализуемая, лежит в S.ore_nodes дирижёра или в файле): cls, tpl, R, R0, base, last_day, hours, recent, res
-- вид узла (только сессия): RT.view[key] = { logged_day, shown, reg, reg_day, x, z, char_day, mach_day }
local function view(key) local v = RT.view[key]; if not v then v = {}; RT.view[key] = v end; return v end

local function world_key()
  if cfg.world_key == "global" then return "global" end
  local C = conductor()
  if C == nil then return "global" end                         -- дирижёра нет вовсе — одно состояние
  local ok, k = pcall(function() local S = C.state(); return S and S.seed and S.seed.r end)
  if ok and k then return "w" .. tostring(k) end
  return nil                                                 -- дирижёр есть, но мир ещё не готов — ждём
end
local function cstate()
  if cfg.state_in_save == false then return nil end
  local C = conductor()
  if not (C and C.state) then return nil end
  local ok, S = pcall(C.state)
  if ok and type(S) == "table" then return S end
  return nil
end
local function state_file() return string.format(cfg.state_path, RT.world or "global") end

local function load_file()
  local nodes, n = {}, 0
  local ok, f = pcall(io.open, state_file(), "r")
  if not (ok and f) then return nodes, 0 end
  for line in f:lines() do
    local key, cls, tpl, R, base, last_day, hours, R0, recent = line:match("^([^\t]+)\t([^\t]+)\t([^\t]+)\t([^\t]+)\t([^\t]+)\t([^\t]+)\t([^\t]+)\t([^\t\r]+)\t?([^\t\r]*)")
    if key and cfg.classes[cls] and tonumber(R) and tonumber(R0) then
      nodes[key] = { cls = cls, tpl = tpl, R = tonumber(R), base = tonumber(base) or -1, last_day = tonumber(last_day) or -1,
                     hours = tonumber(hours) or 0, R0 = tonumber(R0), recent = tonumber(recent) or 0 }
      n = n + 1
    end
  end
  f:close()
  return nodes, n
end
local function save_state()
  local f = io.open(state_file(), "w")
  if not f then error("cannot write " .. state_file()) end
  for key, s in pairs(RT.nodes) do
    f:write(table.concat({ key, s.cls, s.tpl, string.format("%.3f", s.R), string.format("%.4f", s.base or -1),
      string.format("%.3f", s.last_day or -1), string.format("%.3f", s.hours or 0), string.format("%.1f", s.R0),
      string.format("%.2f", s.recent or 0) }, "\t"), "\n")
  end
  f:close()
  RT.dirty = false
  RT.t_save = os.clock()
  RT.stats.saves = RT.stats.saves + 1
end
local g_save = guarded("save", save_state)
local function count(t) local k = 0; for _ in pairs(t) do k = k + 1 end; return k end

local flush_feed   -- ниже
local function ensure_world()
  local key = world_key()
  if not key then return false end
  local S = cstate() or false
  if key ~= RT.world or S ~= RT.S then
    RT.scan_q = nil   -- порция скана прошлого мира не доигрывается
    RT.diag_char, RT.at_node_ck = {}, {}   -- characters of the old world
    RT.mines, RT.mine_list, RT.wlast, RT.wwho, RT.pkeys, RT.link_seen = {}, {}, {}, {}, {}, {}   -- T-008: mines and workers of the old world
    RT.grid, RT.scan_part, RT.scan_c = nil, 0, nil
    RT.win = { workers = {}, via = {}, npc_tasks = {}, linked = {} }
    if RT.world then RT.feed = {}; if RT.dirty then g_save() end end   -- other save loaded: unsent labour (<= feed_every_hours) belongs to the old world, drop it
    RT.world, RT.S = key, S
    local src, n
    if S then   -- узлы живут в состоянии мира дирижёра: сохраняются в сейв и откатываются вместе с ним
      if type(S.ore_nodes) ~= "table" then
        local fn
        fn, n = load_file()
        S.ore_nodes = fn
        src = n > 0 and "file->save" or "save(new)"
      else
        src = "save"
      end
      RT.nodes = S.ore_nodes
      -- PRUNE (2026-11-16): a mine node untouched long enough to be fully regrown is dropped (it comes back full anyway);
      -- surface nodes never regrow and stay
      local d = game_day()
      if d then
        local drop = {}
        for k, s in pairs(RT.nodes) do
          local c = type(s) == "table" and cfg.classes[s.cls]
          if c and c.regen_per_day > 0 and s.last_day and s.last_day >= 0 and s.R and s.R0
             and d - s.last_day >= (s.R0 - s.R) / c.regen_per_day + 30 then drop[#drop + 1] = k end
        end
        for _, k in ipairs(drop) do RT.nodes[k] = nil end
      end
      n = count(RT.nodes)
    else
      RT.nodes, n = load_file()
      src = "file"
    end
    RT.view, RT.char_day, RT.feed, RT.src = {}, {}, {}, src
    olog(string.format("KMM_Ore %s active: world=%s nodes in state=%d source=%s write_level=%s templates=%d", VERSION, key, n, src,
      tostring(cfg.write_level), count_tpl()))
  end
  return true
end

---------------------------------------------------------------------------------------------- связь с дирижёром (необязательна)
local function link_fail(err) go_down("conductor_link", err) end
local function region_share(x, z)
  local C = conductor()
  if not cfg.feed_conductor or is_down("conductor_link") or not (C and C.region_ore) then return 1 end
  local ok, v = pcall(C.region_ore, x, z)
  if not ok then link_fail(v); return 1 end
  go_ok("conductor_link")
  return tonumber(v) or 1
end
-- труд копится по узлу и уходит в мир порциями (раз в feed_every_hours игровых часов, при смене мира и сохранении)
flush_feed = function(force)
  local C = conductor()
  local day = game_day()
  if not force and RT.feed_day and day and (day - RT.feed_day) * 24 < cfg.feed_every_hours then return end
  RT.feed_day = day
  if not next(RT.feed) then return end
  local batch = RT.feed
  RT.feed = {}
  if not cfg.feed_conductor or is_down("conductor_link") or not C then return end
  for _, e in pairs(batch) do
    -- T-008: NPC labour goes to the nearest town vein (npc_mined), the player's to the nearest world vein (player_mined, owner claims)
    local fn = e.npc and C.npc_mined or C.player_mined
    if fn then
      local ok, err = pcall(fn, e.a, e.x, e.z)
      if not ok then link_fail(err); return end
      go_ok("conductor_link")
      if e.npc then RT.stats.npc_fed = RT.stats.npc_fed + e.a else RT.stats.fed = RT.stats.fed + e.a end
    end
  end
end
local function feed_world(key, amount, x, z, npc)
  local fk = (npc and "n|" or "p|") .. key
  local e = RT.feed[fk]
  if not e then e = { a = 0, x = x, z = z, npc = npc }; RT.feed[fk] = e end
  e.a = e.a + amount
end

---------------------------------------------------------------------------------------------- модель узла
local function region_factor(key, s, day)
  if not cfg.region_live or (s.res and not WORLD_RES[s.res]) then return 1 end   -- T-008: stone has no conductor vein
  local v = view(key)
  if v.reg and v.reg_day and (day - v.reg_day) * 24 < cfg.region_refresh_hours then return v.reg end
  if not v.x then return v.reg or 1 end
  local share = math.max(0, math.min(1, region_share(v.x, v.z)))
  v.reg, v.reg_day = math.max(cfg.region_floor, share ^ cfg.region_k), day
  return v.reg
end
local function coefficient(s, reg)
  local c = cfg.classes[s.cls]
  return math.max(c.floor, (math.max(0, s.R) / s.R0) ^ c.k) * (reg or 1)
end
local function regen(s, day)
  local c = cfg.classes[s.cls]
  if s.last_day and s.last_day >= 0 and c.regen_per_day > 0 and day > s.last_day then
    s.R = math.min(s.R0, s.R + (day - s.last_day) * c.regen_per_day)
  end
  if s.last_day and s.last_day >= 0 and day > s.last_day then
    s.recent = (s.recent or 0) * math.exp(-(day - s.last_day) / cfg.recent_days)
  end
  s.last_day = day
end
-- ORE4 (2026-11-16, static analysis of kenshi_x64.exe Steam 1.0.65, docs/core/economy_player.md section 8): the getter is a plain
-- read of this field and ProductionBuilding::operate scales every work tick by getProductionMult() = field * X, so the write
-- changes real output (worker and powered drill alike). The engine recomputes the field from the terrain resource map in
-- setupMiningResourceLevel (save load, construction): a value we did not write (s.lw = our last write, kept in the node) is
-- the engine's own and becomes the node base; then our cut is applied again.
local function apply_level(pb, s, reg)
  if not cfg.write_level then return nil end
  local cur = pb._resourceMiningLevel
  if type(cur) == "number" and cur > 0 and (s.lw == nil or math.abs(cur - s.lw) > 1e-3) and math.abs(cur - (s.base or -1)) > 1e-4 then
    s.base = cur
    RT.dirty = true
    RT.stats.rebase = (RT.stats.rebase or 0) + 1
  end
  if not s.base or s.base <= 0 then return nil end
  local target = s.base * coefficient(s, reg)
  if type(cur) ~= "number" or math.abs(cur - target) > 1e-4 then
    pb._resourceMiningLevel = target
    RT.stats.writes = RT.stats.writes + 1
  end
  if s.lw == nil or math.abs(s.lw - target) > 1e-4 then s.lw = target; RT.dirty = true end
  return target
end
-- Остаток залежи в названии узла (по итогам плейтеста 2026-11-13): «Iron [ore left 73%]», при выработанной жиле региона —
-- «Iron [ore left 73% vein 40%]». Меняем только при сдвиге на >= 1 %; ошибка API (нет getName/setName) отключает только показ.
local function show_left(b, key, s, reg)
  if cfg.show_left == false or is_down("show_left") then return end
  local v = view(key)
  local pct = math.floor(math.max(0, s.R) / s.R0 * 100 + 0.5)
  local vp = (reg and reg < 0.95) and math.floor(reg * 100 + 0.5) or nil
  local tag = pct * 1000 + (vp or 999)
  if v.shown == tag then return end
  local ok, err = pcall(function()
    local nm = b:getName()
    if type(nm) ~= "string" then return end
    local base = string.gsub(nm, " %[[^%]]*%]$", "")
    local extra = vp and string.format(" %s %d%%", cfg.vein_label or "vein", vp) or ""
    b:setName(string.format("%s [%s %d%%%s]", base, cfg.left_label or "ore left", pct, extra))
  end)
  if ok then v.shown = tag; go_ok("show_left") else go_down("show_left", err) end
end
local function node_key(tpl, x, z) return string.format("%s@%d,%d", tpl, math.floor(x + 0.5), math.floor(z + 0.5)) end
local function node_of(pb, tpl, t, x, z, day)
  local key = node_key(tpl, x, z)
  local v = view(key)
  v.x, v.z = x, z
  local s = RT.nodes[key]
  if s then return s, key end
  local lv = pb and pb._resourceMiningLevel                  -- поле, не метод: без пересчёта движком (T-003: узел без pb — base -1)
  local base = (type(lv) == "number" and lv > 0) and lv or -1
  local R0 = cfg.classes[t.cls].R0
  if cfg.region_scale_r0 and t.cls == "surface" then R0 = R0 * math.max(cfg.region_min or 0.15, math.min(1, region_share(x, z))) end
  s = { cls = t.cls, tpl = tpl, res = t.res, R = R0, R0 = R0, base = base, last_day = day, hours = 0, recent = 0 }
  RT.nodes[key] = s
  RT.dirty = true
  RT.stats.nodes_new = RT.stats.nodes_new + 1
  olog(string.format("NEW node %s class=%s res=%s auto=%s base_level=%s R0=%.0f", key, t.cls, tostring(t.res), tostring(t.auto), tostring(base), R0))
  return s, key
end

-- труд на узле: часы игрока (hp), NPC (hn) и автобура (ha) списываются с R, уровень и подпись обновляются.
-- T-008 review: NPC hours only say where a crew works; the conductor's town vein (npc_mined, capped by the vein's yield and the
-- owner's need) is their one depletion and reaches this mine through region_factor, so the node R stays the player's ledger and
-- one mine is never lowered twice. Player and auto hours drain the node, go to the nearest world vein and to the ore summary.
local function work(b, pb, m, hp, hn, ha, day)
  local s, key = node_of(pb, m.tpl, m.t, m.x, m.z, day)
  regen(s, day)
  local v = view(key)
  local own = hp + ha
  local drain = own
  if drain > 0 then s.R = s.R - drain; RT.dirty = true end
  if own > 0 then s.hours = (s.hours or 0) + own; s.recent = (s.recent or 0) + own end
  if hn > 0 then s.npc = (s.npc or 0) + hn end
  RT.stats.work_hours = RT.stats.work_hours + hp
  RT.stats.auto_hours = RT.stats.auto_hours + ha
  RT.stats.npc_hours = RT.stats.npc_hours + hn
  if WORLD_RES[s.res or m.t.res] then
    if own > 0 then feed_world(key, own * cfg.player_to_world, m.x, m.z, false) end
    if hn > 0 then feed_world(key, hn * cfg.npc_to_world, m.x, m.z, true) end
  end
  if hp > 0 then v.char_day = day end
  local reg = region_factor(key, s, day)
  -- T-003: a node without ProductionBuilding counts the labour, no level write. T-015 L3: the level field is written (and the name changed)
  -- only on the player's own and on unowned mines (m.label, see may_label); a town's or a camp's mine keeps its vanilla level, its
  -- depletion reaches it through the conductor's town vein, never through a write into an NPC building
  local after = pb and m.label and apply_level(pb, s, reg) or nil
  if b and (s.hours or 0) > 0 and m.label then show_left(b, key, s, reg) end   -- label only on the player's or unowned nodes he worked
  if (drain > 0 or hn > 0) and (day - (v.logged_day or -1e9)) * 24 >= cfg.log_every_hours then
    v.logged_day = day
    olog(string.format("%s %s R=%.1f/%.0f coef=%.3f vein=%.2f level=%s worked=%.1fh npc=%.1fh", (ha > 0 and hp + hn == 0) and "AUTO" or "MINE", key,
      s.R, s.R0, coefficient(s, reg), reg, after and string.format("%.3f", after) or "-", s.hours or 0, s.npc or 0))
    if s.R <= 0 and s.cls == "surface" then olog("DEPLETED " .. key) end
  end
  return s, key
end

---------------------------------------------------------------------------------------------- реестр шахт и рабочие (T-008)
local function xz(v) if v then return v.x or v[1], v.z or v[3] end end
local function hstr(h)
  local ok, s = pcall(function() return h:toString() end)
  if ok and type(s) == "string" and s ~= "" then return s end
  return nil
end
local function char_key(ch)
  local ok, k = pcall(function() return ch:getHandle():toString() end)
  if ok and type(k) == "string" and k ~= "" then return k end
  return nil
end
local function bclass(b) local ok, c = pcall(function() return b:getBuildingClass() end); return ok and tostring(c) or "?" end
local function task_api_fail(stage, err)
  if RT.task_api_error[stage] then return end
  RT.task_api_error[stage] = true
  olog(string.format("TASK API %s failed: %s", stage, tostring(err)))
end
-- first proof of an engine read with no in-game trace yet: one "API <name> ok: ..." line per session (the sign of the next playtest)
local function api_ok(name, detail)
  RT.api[name] = "ok"
  if RT.api_logged[name] then return end
  RT.api_logged[name] = true
  olog(string.format("API %s ok: %s", name, tostring(detail)))
end
local function api_read(name) if RT.api[name] == nil then RT.api[name] = "read" end end

-- registry entry: { h, hs, key, tpl, t, x, z, pend = {player, npc, auto}, g, linked, real_day, mach_day }
local function register(h, hs, tpl, t, x, z)
  local m = RT.mines[hs]
  if m then return m end
  if #RT.mine_list >= cfg.mines_max then
    if not RT.mines_full then RT.mines_full = true; olog(string.format("registry full (%d mines): further mines wait", cfg.mines_max)) end
    return nil
  end
  m = { h = h, hs = hs, tpl = tpl, t = t, x = x, z = z, key = node_key(tpl, x, z), pend = {} }
  RT.mines[hs] = m
  RT.mine_list[#RT.mine_list + 1] = hs
  RT.grid = nil
  return m
end
-- building -> registry entry (classified as an ore or stone template), or nil; near = { x, z, r2 }: only a building that close
-- (an NPC's labour target is next to him) enters the registry
local function mine_of(b, h, near)
  h = h or b:getHandle()
  local hs = h and hstr(h)
  if not hs then return nil end
  local m = RT.mines[hs]
  if m then return m end
  local tpl, t = classify(b:getGameData())
  if not t then return nil end
  local x, z = xz(b:getPosition())
  if not x then return nil end
  if near and (x - near[1]) ^ 2 + (z - near[2]) ^ 2 > near[3] then return nil end
  return register(h, hs, tpl, t, x, z)
end
local function link_note(m, wkey, who, via, info)
  local seen = wkey .. "|" .. m.hs .. "|" .. via
  if RT.link_seen[seen] then return end
  RT.link_seen[seen] = true
  RT.stats.links = RT.stats.links + 1
  if RT.stats.links > cfg.link_max then return end
  olog(string.format("LINK worker=%s who=%s via=%s%s -> node=%s class=%s res=%s", tostring(wkey), who, via, info or "", m.key,
    tostring(m.t.cls), tostring(m.t.res)))
end
-- a worker seen at a mine: his own clock gives the hours since he was last seen at the same mine (first sight = 0), so the operator
-- set, the NPC task and the player's job naming the same man in one window count him once
local function credit(m, wkey, who, via, day, info)
  local last = RT.wlast[wkey]
  local hours = 0
  if last and last.hs == m.hs then
    if day > last.d then hours = math.min(cfg.max_dt_hours, (day - last.d) * 24); last.d = day end
  else
    RT.wlast[wkey] = { hs = m.hs, d = day }
  end
  local slot = (who == "player") and "player" or "npc"
  m.pend[slot] = (m.pend[slot] or 0) + hours
  m.linked = true
  if via ~= "output" then m.real_day = day; RT.win.linked[m.hs] = true end   -- CHAIN linked=: mines with a named (not output) worker
  RT.win.workers[wkey] = who
  local vk = via:match("^[^%[%.]+") or via
  RT.win.via[vk] = (RT.win.via[vk] or 0) + 1
  link_note(m, wkey, who, via, info)
end
local function who_of(h, key)
  local w = RT.wwho[key]
  if w then return w end
  if RT.pkeys[key] then w = "player"
  else
    local ok, r = pcall(function()
      local c = h:getCharacter()
      if not c then return nil end
      if c:isPlayerCharacter() then return "player" end
      local sl = c:isSlave()
      local SE = rawget(_G, "SlaveStateEnum")
      if sl == 1 or (SE ~= nil and sl == SE.IS_SLAVE) then return "slave" end
      return "npc"
    end)
    w = (ok and r) or "npc"
  end
  RT.wwho[key] = w
  return w
end

---------------------------------------------------------------------------------------------- источник 1: машина (операторы, выход)
-- UseableStuff.currentOperators (std::set<hand>, ContainersReference: pairs) and getOccupant(): [code], no game trace yet ->
-- "API operators ok" / "API occupant ok" on the first named worker; a read error pauses only that source (KMM_Gov health).
local function op_list(us)
  local set = us.currentOperators
  if set == nil then return nil end
  local out = {}
  for k, v in pairs(set) do
    local e = (type(k) == "number") and v or k
    if e ~= nil and e ~= true then out[#out + 1] = e end
    if #out >= 12 then break end
  end
  return out
end
local function player_building(b)
  local ok, r = pcall(function() return b:isThePlayer() end)
  if ok and r then return true end
  local pf = RT.pf
  if not pf then return false end
  local okf, sid = pcall(function() local f = b:getFaction(); local g = f and f.data; return g and g.stringID end)
  return okf and sid == pf
end
local function read_machine(m, b, pb, day)
  local named, named_keys = 0, {}
  local us = pb
  local okf, fn = pcall(function() return b.getUseableStuff end)
  if not us and not (okf and type(fn) == "function") then RT.api.useable = RT.api.useable or "none"   -- no binding on this object
  elseif not us and not is_down("useable") then   -- natural node without ProductionBuilding: its UseableStuff side, if any
    local ok, u = pcall(function() return b:getUseableStuff() end)
    if not ok then go_down("useable", u, "getUseableStuff")
    elseif u then us = u; go_ok("useable"); if not RT.api_logged.useable then api_ok("useable", "natural node " .. m.key) end
    elseif RT.api.useable == nil then RT.api.useable = "nil"; olog("API useable nil: getUseableStuff gave nothing at natural node " .. m.key) end
  end
  if us and not is_down("operators") then
    local ok, list = pcall(op_list, us)
    if not ok then go_down("operators", list, "operators read")
    elseif list == nil then RT.api.operators = RT.api.operators or "nil"   -- field read gave nothing: CHAIN api=operators:nil
    else
      api_read("operators"); go_ok("operators")
      for _, e in ipairs(list) do
        local key = hstr(e)
        if key then
          local who = who_of(e, key)
          credit(m, key, who, "operators", day)
          named, named_keys[key] = named + 1, true
          if not RT.api_logged.operators then api_ok("operators", string.format("%s %s at %s", who, key, m.key)) end
        end
      end
    end
  end
  if us and not is_down("occupant") then
    local ok, key, occ = pcall(function()
      local o = us:getOccupant()
      if o and o:isValid() then return o:toString(), o end
      return false
    end)
    if not ok then go_down("occupant", key, "occupant read")
    else
      api_read("occupant"); go_ok("occupant")
      if type(key) == "string" and key ~= "" then
        if not named_keys[key] then credit(m, key, who_of(occ, key), "occupant", day); named = named + 1 end
        if not RT.api_logged.occupant then api_ok("occupant", string.format("%s at %s", key, m.key)) end
      end
    end
  end
  -- production growth without a named worker: one worker-equivalent (StorageBuilding getCurrentProductionQuantity + productionItem.amount)
  if pb and not is_down("output") then
    local ok, g = pcall(function()
      local q = tonumber(pb:getCurrentProductionQuantity()) or 0
      local it = pb.productionItem
      local a = it and tonumber(it.amount) or 0
      return q + a
    end)
    if not ok then go_down("output", g, "output read")
    else
      api_read("output"); go_ok("output")
      local last = m.g
      m.g = g
      local idle = not m.real_day or (day - m.real_day) * 24 > 1
      if last and g > last + 1e-3 and named == 0 and idle and not m.t.auto then
        if not RT.api_logged.output then api_ok("output", string.format("%.2f -> %.2f at %s", last, g, m.key)) end
        credit(m, "output@" .. m.hs, player_building(b) and "player" or "npc", "output", day)
      end
    end
  end
  -- automatic drill of the player under power: hours without a miner (no double count with a miner on it)
  if m.t.auto and pb and player_building(b) then
    m.own_auto = true
    local v = view(m.key)
    local okp, on = pcall(function() return b:isPowerOn() end)
    local okb, broken = pcall(function() return b:isBroken() end)
    local oks, ps = pcall(function() return pb.productionState end)
    if not (okp and okb and oks) then task_api_fail("auto_drill", not okp and on or not okb and broken or ps) end
    local running = okp and okb and oks and on and not broken and ps == 2   -- ProductionState NORMAL
    if m.mach_day and day > m.mach_day and running and not (v.char_day and v.char_day >= m.mach_day) then
      m.pend.auto = (m.pend.auto or 0) + math.min(cfg.auto_max_hours, (day - m.mach_day) * 24) * cfg.auto_rate
    end
    m.mach_day = day
    m.linked = true
  end
end
-- pending hours of the mine into its node; known nodes get the level again after a zone load (the engine may have reset the field)
local function flush(m, b, pb, day)
  local P = m.pend
  m.pend = {}
  local hp, hn, ha = P.player or 0, P.npc or 0, P.auto or 0
  if hp + hn + ha <= 0 and not m.linked and not RT.nodes[m.key] then return end
  work(b, pb, m, hp, hn, ha, day)
end
local function drop(i, day)
  local hs = RT.mine_list[i]
  local m = hs and RT.mines[hs]
  if m then pcall(flush, m, nil, nil, day) end
  RT.mine_list[i] = RT.mine_list[#RT.mine_list]
  RT.mine_list[#RT.mine_list] = nil
  if hs then RT.mines[hs] = nil end
  RT.grid = nil
end
-- the label [ore left N%] goes only on a mine the player owns or on an unowned natural node, never on a town's or a camp's mine
local function may_label(b)
  if player_building(b) then return true end
  local ok, f = pcall(function() return b:getFaction() end)
  return ok and f == nil
end
local function pass_mine(m, day)
  local okb, b = pcall(function() return m.h:isValid() and m.h:getBuilding() or nil end)
  if not (okb and b) then return false end
  local pb = b:getProductionBuilding()
  if m.label == nil then m.label = may_label(b) end
  read_machine(m, b, pb, day)
  flush(m, b, pb, day)
  return true
end
local function pass(day)
  for _ = 1, math.min(#RT.mine_list, cfg.mines_per_pass) do
    local n = #RT.mine_list
    if n == 0 then return end
    RT.mrr = RT.mrr % n + 1
    local m = RT.mines[RT.mine_list[RT.mrr]]
    if not (m and pass_mine(m, day)) then drop(RT.mrr, day); RT.mrr = RT.mrr - 1 end   -- the last entry moved into this slot: visit it next
  end
end
local g_pass = guarded("pass", pass)

---------------------------------------------------------------------------------------------- источник 2: задачи персонажей
local function chain_note(stage, k)
  RT.chain[stage] = (RT.chain[stage] or 0) + 1
  if k ~= nil and count(RT.chain_keys) < 12 then RT.chain_keys[k] = (RT.chain_keys[k] or 0) + 1
  elseif k ~= nil and RT.chain_keys[k] then RT.chain_keys[k] = RT.chain_keys[k] + 1 end
end
-- Из целей Tasker сначала выбирается рудное здание; иначе цель нужна для диагностики обрыва цепочки.
-- Ore ProductionBuilding wins even when another task handle also names a production building.
local function target_building(act)
  local first, ff, first_prod, fp
  for _, f in ipairs(cfg.subject_fields) do
    local h = act[f]
    if h and h:isValid() then
      local b = h:getBuilding()
      if b then
        if b:getProductionBuilding() then
          local _, t = classify(b:getGameData())
          if t then return b, f end
          if not first_prod then first_prod, fp = b, f end
        elseif not first then first, ff = b, f end
      end
    end
  end
  return first_prod or first, fp or ff
end
-- the player's work Taskers behind a movement action: orders, permajobs (bound accessors, field as fallback), jobs, current goal
local function receiver_tasks(ch, out)
  local ok, rc = pcall(function() return ch:getOrdersReciever() end)
  if not ok then task_api_fail("orders_receiver", rc); return end
  if not rc then return end
  local ok_orders, orders = pcall(function() return rc.orders end)
  if not ok_orders then task_api_fail("orders", orders)
  elseif orders then
    for _, method in ipairs({ "getFirstTask", "getSecondTask", "getLastTask" }) do
      local ok_task, task = pcall(function() return orders[method](orders) end)
      if ok_task and task then out[#out + 1] = { task = task, source = "orders." .. method }
      elseif not ok_task then task_api_fail("orders_" .. method, task) end
    end
  end
  local okc, n = pcall(function() return rc:getPermajobCount() end)
  if okc and type(n) == "number" then
    for i = 0, math.min(n, 8) - 1 do
      local okt, task = pcall(function() return rc:getPermajobData(i) end)
      if okt and task then out[#out + 1] = { task = task, source = "permajobs[" .. (i + 1) .. "]" }
      elseif not okt then task_api_fail("permajob_data", task) end
    end
  end
  for _, name in ipairs({ (okc and type(n) == "number") and "-" or "permajobs", "jobs" }) do
    local ok_list, list = pcall(function() return name ~= "-" and rc[name] or nil end)
    if not ok_list then task_api_fail(name, list)
    elseif list then
      local ok_n, ln = pcall(function() return #list end)
      if not ok_n then task_api_fail(name .. "_size", ln)
      elseif type(ln) == "number" then
        for i = 1, math.min(ln, 8) do
          local ok_task, task = pcall(function() return list[i] end)
          if ok_task and task then out[#out + 1] = { task = task, source = name .. "[" .. i .. "]" }
          elseif not ok_task then task_api_fail(name .. "_item", task) end
        end
      end
    end
  end
  local okg, goal = pcall(function() return rc:tryToGetCurrentGoal() end)
  if okg and goal then out[#out + 1] = { task = goal, source = "goal" } end
end
local function inspect_task(candidate, k)
  local ok, result = pcall(function()
    local b, fld = target_building(candidate.task)
    if not b then return { k = k, source = candidate.source } end
    local pb = b:getProductionBuilding()
    local gd = b:getGameData()
    local tpl, t = classify(gd)
    local x, z = xz(b:getPosition())
    return { k = k, source = candidate.source, b = b, pb = pb, gd = gd, tpl = tpl, t = t, field = fld, x = x, z = z }
  end)
  if ok then return result end
  task_api_fail("task_target", result)
  return nil
end
-- once per template: a counted task on a target that is no ProductionBuilding (NOPB ore node / SKIP target) or no ore (SKIP template)
local function diag_target(tg, k)
  if not (tg.tpl and tg.b) or RT.diag_tpl[tg.tpl] then return end
  if tg.pb and tg.t then return end
  RT.diag_tpl[tg.tpl] = true
  local nm = tostring(tg.gd and tg.gd.name)
  if not tg.pb and tg.t then
    olog(string.format("NOPB ore node %s (%s) task=%s field=%s class=%s: not a ProductionBuilding, work counted, level not written",
      tg.tpl, nm, tostring(k), tostring(tg.field), bclass(tg.b)))
  elseif not tg.pb then
    olog(string.format("SKIP target %s (%s) task=%s field=%s class=%s: not a ProductionBuilding", tg.tpl, nm, tostring(k), tostring(tg.field), bclass(tg.b)))
  else
    olog(string.format("SKIP template %s (%s) task=%s: production node not in ore_templates", tg.tpl, nm, tostring(k)))
  end
end
local function diag_budget(ck, k)
  local n = RT.diag_task[k] or 0
  local diag_key = ck .. ":" .. tostring(k)
  local now, lt = os.clock(), RT.diag_char[diag_key]
  local inspect = n < cfg.diag_task_checks and (not lt or now < lt or now - lt >= cfg.diag_char_s)
  if inspect then RT.diag_char[diag_key] = now end
  return inspect
end
-- Player character: the action, and behind a walk/stand action his job Taskers (review 25.11: a dormant job never counts while he
-- fights, heals, rests or pretends); the ore target inside work_radius wins over a far one.
local function work_of(ch, ck)
  if type(ch.getBody) ~= "function" then return nil, "no_body" end   -- не персонаж с телом (у Character getBody есть: BindingsReference)
  local body = ch:getBody()
  if not body then return nil, "no_body" end
  local act = body:getCurrentAction()
  local action_k
  if act then
    local oka, ak = pcall(function() return act:key() end)
    if oka then action_k = ak else task_api_fail("action_key", ak) end
  end
  local cands = {}
  if act then cands[1] = { task = act, source = "action" } end
  if action_k == nil or APPROACH[action_k] then receiver_tasks(ch, cands) end
  if #cands == 0 then return nil, "idle" end
  local cx, cz = xz(ch:getPosition())
  local R2 = cfg.work_radius ^ 2
  local near, far, unknown, non_ore
  for _, candidate in ipairs(cands) do
    local key_ok, k = pcall(function() return candidate.task:key() end)
    if not key_ok then task_api_fail("task_key", k)
    else
      local counted = type(k) == "number" and ((TASKS[k] or LEARNED[k]) and not PRETEND[k])
      if counted or diag_budget(ck, k) then
        local tg = inspect_task(candidate, k)
        if tg then
          if counted then diag_target(tg, k) end
          local inr = tg.x and cx and (tg.x - cx) ^ 2 + (tg.z - cz) ^ 2 <= R2
          if tg.t and counted then
            if inr then near = tg; break elseif not far then far = tg end
          elseif tg.t and not unknown and inr then unknown = tg
          elseif tg.b and not tg.t and counted and not non_ore then non_ore = tg end
        end
      end
    end
  end
  if near then return near, "ok", near.k, action_k end
  if far then return nil, "far", far.k end
  if unknown then
    RT.at_node_ck[ck] = true
    local k = unknown.k
    if type(k) == "number" and (RT.diag_task[k] or 0) < cfg.diag_task_checks then
      RT.diag_task[k] = cfg.diag_task_checks
      olog(string.format("SKIP task=%s at ore node %s: TaskType not counted (pretend/haul?)", tostring(k), unknown.tpl))
    end
    return nil, "task_other", k
  end
  if non_ore then return nil, non_ore.pb and "not_ore" or "not_production", non_ore.k end
  return nil, "task_other", action_k
end

local function step(pcs, day)
  local n = #pcs
  for _ = 1, math.min(n, cfg.chars_per_poll) do
    RT.rr = RT.rr % n + 1
    local ch = pcs[RT.rr]
    local ck = char_key(ch) or ("#" .. RT.rr)
    RT.pkeys[ck] = true
    RT.wwho[ck] = "player"
    local w, stage, k, action_k = work_of(ch, ck)
    chain_note(stage, k)
    if w then
      local okm, m = pcall(mine_of, w.b)
      if okm and m then
        credit(m, ck, "player", w.source, day, string.format(" action=%s task=%s field=%s building_class=%s", tostring(action_k), tostring(w.k),
          tostring(w.field), bclass(w.b)))
      elseif not okm then task_api_fail("mine_of", m) end
    end
  end
end

-- NPC near a loaded mine (KMM_Gov snapshot: town workers, camp slaves): current action is labour (incl. pretend) on the mine.
-- getCurrentAction().key/subject reads NPC work in game (KMM_Town craftsmen, stock.log "crafted"); the mine match is by handle string.
-- the target must stand within npc_radius of the NPC (labour happens next to the mine); a natural node without ProductionBuilding,
-- which the scan does not enter, is registered here through its worker
local function mine_of_task(act, x, z)
  local near = { x, z, cfg.npc_radius ^ 2 }
  for _, f in ipairs(cfg.subject_fields) do
    local h = act[f]
    if h then
      local hs = hstr(h)
      local m = hs and RT.mines[hs]
      if m then
        if (m.x - x) ^ 2 + (m.z - z) ^ 2 <= near[3] then return m, f end
      else
        local okb, b = pcall(function() return h:isValid() and h:getBuilding() or nil end)
        if okb and b then
          local okm, mm = pcall(mine_of, b, nil, near)
          if okm and mm then return mm, f end
        end
      end
    end
  end
  return nil
end
-- S2 sign: what the labour task of an NPC next to a mine names, when it resolves to no mine (once per task type per session)
local function field_class(act, f)
  local ok, r = pcall(function()
    local h = act[f]
    if not h then return "nil" end
    if not h:isValid() then return "invalid" end
    local b = h:getBuilding()
    if not b then return "not_building" end
    local gd = b:getGameData()
    return string.format("%s/%s", bclass(b), tostring(gd and gd.stringID))
  end)
  return ok and r or ("error:" .. tostring(r))
end
-- registered mines by grid cell (cell = npc_radius): an NPC checks his 3x3 cells, not the whole registry
local function grid_cell(x, z) local c = cfg.npc_radius; return math.floor(x / c) .. ":" .. math.floor(z / c) end
local function near_mine(x, z)
  if not RT.grid then
    RT.grid = {}
    for _, hs in ipairs(RT.mine_list) do
      local m = RT.mines[hs]
      if m then local c = grid_cell(m.x, m.z); local l = RT.grid[c]; if not l then l = {}; RT.grid[c] = l end; l[#l + 1] = m end
    end
  end
  local R2, c = cfg.npc_radius ^ 2, cfg.npc_radius
  local gx, gz = math.floor(x / c), math.floor(z / c)
  for dx = -1, 1 do
    for dz = -1, 1 do
      local l = RT.grid[(gx + dx) .. ":" .. (gz + dz)]
      if l then for _, m in ipairs(l) do if (m.x - x) ^ 2 + (m.z - z) ^ 2 <= R2 then return m end end end
    end
  end
  return nil
end
-- near: the registered mine next to the NPC, or nil for a probe NPC (registers a labour target next to him, e.g. a natural node)
local function inspect_npc(r, day, near)
  local ch = r.ch
  local ok, act, k = pcall(function()
    local body = ch:getBody()
    local a = body and body:getCurrentAction()
    return a, a and a:key()
  end)
  if not ok then task_api_fail("npc_action", act); return end
  local tk = k or "none"
  if near then RT.win.npc_tasks[tk] = (RT.win.npc_tasks[tk] or 0) + 1 end
  if not (act and type(k) == "number" and (LABOUR[k] or LEARNED[k])) then return end
  local m, fld = mine_of_task(act, r.x, r.z)
  if not m then
    if near and not RT.npc_miss[k] then
      RT.npc_miss[k] = true
      olog(string.format("NPC task=%d near mine %s: subject=%s currentSubTarget=%s (labour resolves to no mine)", k, near.key,
        field_class(act, "subject"), field_class(act, "currentSubTarget")))
    end
    return
  end
  local wkey = r.h
  if type(wkey) ~= "string" then wkey = char_key(ch) end
  if not wkey then return end
  local who = RT.wwho[wkey]
  if not who then
    local oks, sl = pcall(function() return ch:isSlave() end)
    local SE = rawget(_G, "SlaveStateEnum")
    who = (oks and (sl == 1 or (SE ~= nil and sl == SE.IS_SLAVE))) and "slave" or "npc"
    RT.wwho[wkey] = who
  end
  credit(m, wkey, who, "task:" .. k, day, string.format(" field=%s faction=%s", tostring(fld), tostring(r.fid)))
end
local function npcs(day)
  local G = rawget(_G, "KMM_Gov")
  if not (G and type(G.snapshot) == "function") then RT.api.snap = "none"; return end
  local ok, snap = pcall(G.snapshot, cfg.snap_ttl)
  if not (ok and type(snap) == "table" and type(snap.list) == "table") then RT.api.snap = "nil"; return end
  RT.api.snap = "ok"
  local list = snap.list
  -- NPCs next to a registered mine (npc_inspect per pass)
  local i, scanned, inspected = RT.nrr, 0, 0
  if i > #list then i = 0 end
  while scanned < cfg.npc_chunk and inspected < cfg.npc_inspect do
    i = i + 1
    if i > #list then i = 0; break end
    scanned = scanned + 1
    local r = list[i]
    if r and not r.dead and r.x and r.z then
      local near = near_mine(r.x, r.z)
      if near then
        inspected = inspected + 1
        inspect_npc(r, day, near)
      end
    end
  end
  RT.nrr = i
  -- probes: npc_probe other NPCs per pass (own round-robin) read their action key; only a labour key goes on to the target, which
  -- registers a mine the scan cannot enter (a natural node without ProductionBuilding)
  local n = #list
  for _ = 1, math.min(n, cfg.npc_probe) do
    RT.prr = (RT.prr or 0) % n + 1
    local r = list[RT.prr]
    if r and not r.dead and r.x and r.z and not near_mine(r.x, r.z) then inspect_npc(r, day, nil) end
  end
end
local g_npcs = guarded("npcs", npcs)

-- раз в diag_every_hours: где обрывается цепочка «персонаж → действие → здание → рудный узел» (маркер CHAIN для session_report)
local function hist(t, n)
  local ks = {}
  for kk, c in pairs(t) do ks[#ks + 1] = { tostring(kk), c } end
  table.sort(ks, function(a, b) if a[2] ~= b[2] then return a[2] > b[2] end; return a[1] < b[1] end)
  local out = {}
  for i = 1, math.min(n, #ks) do out[#out + 1] = ks[i][1] .. ":" .. ks[i][2] end
  return #out > 0 and table.concat(out, ",") or "-"
end
local function chain_report(day)
  if not RT.chain_day then RT.chain_day = day; return end
  if (day - RT.chain_day) * 24 < cfg.diag_every_hours then return end
  RT.chain_day = day
  if not next(RT.chain) and not next(RT.win.workers) then return end
  local order = { "ok", "far", "not_ore", "not_production", "no_target", "task_other", "idle", "no_body", "no_pos" }
  local parts = {}
  for _, st in ipairs(order) do if RT.chain[st] then parts[#parts + 1] = st .. "=" .. RT.chain[st] end end
  local lt = {}
  for kk in pairs(LEARNED) do lt[#lt + 1] = tostring(kk) end
  table.sort(lt)
  local who = { player = 0, npc = 0, slave = 0 }
  for _, w in pairs(RT.win.workers) do who[w] = (who[w] or 0) + 1 end
  local api = {}
  for _, nm in ipairs({ "operators", "occupant", "output", "useable", "part", "snap" }) do api[#api + 1] = nm .. ":" .. tostring(RT.api[nm] or "-") end
  -- mines= loaded mines in the registry; linked= mines with a named worker in this window (operators, occupant, task, job; not output)
  olog(string.format("CHAIN %s tasks=%s learned=%s nodes=%d mines=%d linked=%d workers=%d at_node=%d player=%d npc=%d slave=%d via=%s npc_tasks=%s api=%s",
    table.concat(parts, " "), hist(RT.chain_keys, 6), #lt > 0 and table.concat(lt, ",") or "-", count(RT.nodes), #RT.mine_list, count(RT.win.linked),
    count(RT.win.workers), count(RT.at_node_ck), who.player, who.npc, who.slave, hist(RT.win.via, 6), hist(RT.win.npc_tasks, 6), table.concat(api, ",")))
  RT.at_node_ck = {}
  RT.chain, RT.chain_keys = {}, {}
  RT.win = { workers = {}, via = {}, npc_tasks = {}, linked = {} }
  for wk, w in pairs(RT.wlast) do if day - w.d > 1 then RT.wlast[wk] = nil end end   -- clocks of workers gone for a day
end

-- the module table, declared before hook_orders keeps its handler in it (published below with rawset)
local KMM_Ore = rawget(_G, "KMM_Ore") or {}

---------------------------------------------------------------------------------------------- приказы игрока (LEARN)
local function on_order(_, task_type, target)
  if not (cfg and RT.ready) or DISABLED.order then return end
  if not (target and target:isValid()) then return end
  local b = target:getBuilding()
  if not b then return end
  local pb = b:getProductionBuilding()
  if not pb then return end
  local tpl, t = classify(b:getGameData())
  if not t then return end
  RT.stats.orders = RT.stats.orders + 1
  local tk = tonumber(task_type)
  if tk and not TASKS[tk] and not PRETEND[tk] and not LEARNED[tk] and count(LEARNED) < cfg.learn_max then
    LEARNED[tk] = true
    olog(string.format("LEARN task=%d from player order at ore node %s (class=%s res=%s)", tk, tpl, t.cls, tostring(t.res)))
  end
  local ok_key = tostring(tk) .. "|" .. tpl
  if not RT.order_seen[ok_key] then
    RT.order_seen[ok_key] = true
    olog(string.format("ORDER task=%s node=%s class=%s res=%s counted=%s", tostring(task_type), tpl, t.cls, tostring(t.res),
      tostring(tk ~= nil and (TASKS[tk] or LEARNED[tk]) == true)))
  end
end
local function hook_orders()
  if RT.hooked ~= nil or not cfg.learn_orders then return end
  RT.hooked = false
  local ev = rawget(_G, "Events")
  local ok, e = pcall(function()
    if ev and ev.on then
      KMM_Ore._order_handler = ev.on("PlayerInterface::newPlayerTaskSelectedCharacters", guarded("order", on_order))
      RT.hooked = true
    end
  end)
  olog(ok and RT.hooked and "order hook ok" or ("order hook unavailable (" .. tostring(e) .. "): task types from ore_config only"))
end

---------------------------------------------------------------------------------------------- скан: все загруженные шахты вокруг персонажей игрока
local function player_faction()
  local C = conductor()
  if not (C and C.cfg) then return nil end
  local ok, v = pcall(C.cfg)
  return ok and type(v) == "table" and v.player_faction or nil
end
local scan_one
local function o_handle(o) return o:getHandle() end
-- FPS 2026-11-18: скан порциями по опросам. Первый опрос — сфера и handle зданий (указатели буфера дальше не живут),
-- следующие — по scan_chunk зданий за опрос, здание берётся заново через handle (isValid).
-- T-008: every ore/stone mine of any owner (town, slave camp, player) enters the registry. A town holds ~3000 buildings within
-- 3000 units (probe 24.11); review 25.11 S4: one sphere of 1500 objects with 1500 getHandle calls in one frame spiked the frame,
-- so a scan is scan_parts sub-spheres (scan_part_radius, at most scan_part_max objects) around one squad member, one sub-sphere
-- per scan poll; a full sub-sphere is counted (scan_full). The centre rotates over the squad from scan to scan.
local PART_DIR = { { 1, 1 }, { -1, 1 }, { -1, -1 }, { 1, -1 } }
local function scan(pcs, day)
  if not cfg.scan_enabled then return end
  local Q = RT.scan_q
  if Q then
    RT.scan_did = true
    local last = math.min(#Q.hs, Q.i + cfg.scan_chunk)
    for k = Q.i + 1, last do Q.seen = Q.seen + scan_one(Q.hs[k]) end
    Q.i = last
    if Q.i >= #Q.hs then RT.stats.machines = Q.seen; RT.scan_q = nil end
    return
  end
  if RT.scan_part == 0 then
    local t = os.clock()
    if t - RT.t_scan < cfg.scan_seconds then return end
    RT.t_scan = t
    RT.scan_rr = RT.scan_rr % #pcs + 1
    local okp, p = pcall(function() return pcs[RT.scan_rr]:getPosition() end)
    local x, z = xz(okp and p or nil)
    if not x then return end
    RT.scan_c = { x = x, y = p.y or p[2] or 0, z = z, pos = p }
    RT.scan_part = 1
    RT.pf = player_faction()
  end
  RT.scan_did = true
  local gw = rawget(_G, "getGameWorld") and getGameWorld()
  local lk = rawget(_G, "lektor")
  if not (gw and lk and lk.new) then DISABLED.scan, DISABLED_P.scan = true, nil; local g = HG(); if g and type(g.h_off) == "function" then pcall(g.h_off, "KMM_Ore.scan", "no lektor/getObjectsWithinSphere", "noapi") end; olog("scan unavailable: no lektor/getObjectsWithinSphere, mines found only through workers"); return end
  if not RT.buf then RT.buf = lk.new("RootObject*") end   -- один буфер на сессию (ContainersReference)
  local part, c = RT.scan_part, RT.scan_c
  RT.scan_part = (part >= cfg.scan_parts) and 0 or part + 1
  local d = PART_DIR[(part - 1) % #PART_DIR + 1]
  RT.buf:clear()
  -- буфер первым аргументом — та же форма, что в KMM_Stock и ContainersReference «Spatial Queries» (в игре работает у KMM_Stock).
  -- The sub-sphere centre is a table {x,y,z} (accepted as Vector3 by createRandomSquad in game, KMM_Traces; not yet seen for this
  -- call): if the engine refuses it, the scan keeps the squad member's own position (the in-game form) and says so once.
  local ok = false
  if not RT.part_refused then
    local pos = { x = c.x + d[1] * cfg.scan_part_offset, y = c.y, z = c.z + d[2] * cfg.scan_part_offset }
    local err
    ok, err = pcall(function() getGameWorld():getObjectsWithinSphere(RT.buf, pos, cfg.scan_part_radius, 0, cfg.scan_part_max, nil) end)   -- 0 = itemType.BUILDING
    if ok then if not RT.api_logged.part then api_ok("part", string.format("sub-sphere %d of %d at %.0f,%.0f", part, cfg.scan_parts, pos.x, pos.z)) end
    else RT.part_refused = true; RT.api.part = "refused"; olog("scan sub-sphere: table centre refused (" .. tostring(err) .. "), centre on the squad member"); RT.buf:clear() end
  end
  if not ok then
    RT.scan_part = 0
    local okf, errf = pcall(function() getGameWorld():getObjectsWithinSphere(RT.buf, c.pos, cfg.scan_part_radius, 0, cfg.scan_part_max, nil) end)
    if not okf then   -- T-015 L3: the fallback call is under pcall too; one line per session, the next poll tries again
      task_api_fail("scan_sphere", errf)
      pcall(function() RT.buf:clear() end)
      return
    end
  end
  RT.stats.scans = RT.stats.scans + 1
  local hs = {}
  for _, o in ipairs(RT.buf) do
    local okh, h = pcall(o_handle, o)
    if okh and h then hs[#hs + 1] = h end
  end
  if #hs >= cfg.scan_part_max then RT.stats.scan_full = (RT.stats.scan_full or 0) + 1 end
  RT.buf:clear()
  RT.scan_q = { hs = hs, i = 0, seen = 0 }
end
-- одно здание скана; 1 — шахта (руда или камень) в реестре
scan_one = function(h)
  local ok, n = pcall(function()
    local b = h:isValid() and h:getBuilding() or nil
    if not (b and b:getProductionBuilding()) then return 0 end
    return mine_of(b, h) and 1 or 0
  end)
  return ok and n or 0
end
local g_scan = guarded("scan", scan)

-- сводка рудного хозяйства игрока в состоянии дирижёра: S.base.ore (только если база уже известна; читатели — см. economy_player.md)
local function summary(day)
  if cfg.summary_to_conductor == false or not RT.S or type(RT.S.base) ~= "table" then return end
  local active, recent, bx, bz, best = 0, 0, nil, nil, -1
  for key, s in pairs(RT.nodes) do
    local r = (s.recent or 0) * math.exp(-math.max(0, day - (s.last_day or day)) / cfg.recent_days)
    if r > 0.5 then
      active = active + 1
      recent = recent + r
      if r > best then
        best = r
        local x, z = key:match("@(%-?%d+),(%-?%d+)$")
        bx, bz = tonumber(x), tonumber(z)
      end
    end
  end
  local auto = 0   -- T-008: the registry holds every loaded mine; only the player's automatic drills count here
  for _, hs in ipairs(RT.mine_list) do local m = RT.mines[hs]; if m and m.own_auto then auto = auto + 1 end end
  RT.S.base.ore = { active = active, recent = math.floor(recent * 10 + 0.5) / 10, auto = auto, x = bx, z = bz, day = math.floor(day * 100) / 100 }
end
local g_summary = guarded("summary", summary)

---------------------------------------------------------------------------------------------- тик
local function reset_ready()
  RT.ready, RT.polls, RT.seen_clock, RT.seen_day = false, 0, nil, nil
  RT.char_day = {}
  RT.diag_char, RT.at_node_ck = {}, {}
  RT.scan_q = nil
end

local function player_chars()
  local ok, list = pcall(function()
    local gpi = rawget(_G, "getPlayerInterface")
    local pi = gpi and gpi()
    if not pi then return nil end
    local all = pi:getAllPlayerCharacters()
    if not all then return nil end
    local out = {}
    for _, c in pairs(all) do if c then out[#out + 1] = c end end
    return out
  end)
  if ok then return list end
  return nil   -- главное меню / загрузка: интерфейса игрока ещё нет — это «не готов», не ошибка
end

local function tick(from_conductor)
  local src = from_conductor and "conductor" or "own"
  local t = os.clock()
  if t - (RT.t_poll[src] or -1e9) < ((cfg and cfg.poll_seconds) or 1) then return end
  RT.t_poll[src] = t
  if not cfg then load_cfg() end
  if not cfg.ore_enabled then return end
  if cfg.tick_source == "conductor" and not from_conductor then return end
  local pcs = player_chars()
  if not pcs or #pcs == 0 then if RT.ready or RT.seen_clock then reset_ready() end; return end
  local day = game_day()
  if not day then return end
  if not RT.ready then   -- ленивый старт: персонажи есть уже N опросов, M секунд и игровое время пошло
    RT.polls = RT.polls + 1
    if not RT.seen_clock then RT.seen_clock, RT.seen_day = t, day; return end
    if RT.polls < cfg.start_delay_polls or t - RT.seen_clock < cfg.start_delay_seconds
       or (day - RT.seen_day) * 24 < cfg.start_delay_hours then return end
    RT.ready = true
    RT.char_day = {}
  end
  if not ensure_world() then return end
  hook_orders()
  RT.stats.polls = RT.stats.polls + 1
  RT.day = day
  step(pcs, day)
  RT.scan_did = false
  -- T-008: one source per poll after the player's characters: discovery scan, mine pass (operators, output, level), NPCs near mines
  RT.phase = RT.phase % 3 + 1
  if RT.phase == 1 then if not is_down("scan") then g_scan(pcs, day) end
  elseif RT.phase == 2 then g_pass(day)
  else g_npcs(day) end
  flush_feed(false)
  chain_report(day)
  if RT.scan_did then return end   -- опрос с порцией скана: запись и сводка — в следующем
  if RT.need_summary then RT.need_summary = nil; g_summary(day)
  elseif RT.dirty and t - RT.t_save >= cfg.save_every_seconds then g_save(); RT.need_summary = true end
end
local g_tick = guarded("tick", tick)

---------------------------------------------------------------------------------------------- регистрация: только общий тик
KMM_Ore.version = VERSION
KMM_Ore.tick = function() g_tick(true) end            -- для вызова из тика дирижёра (cfg.tick_source = "conductor")
KMM_Ore.disabled = function() return DISABLED end
KMM_Ore.stats = function() return RT.stats end
KMM_Ore.nodes = function() return RT.nodes end
KMM_Ore.learned = function() return LEARNED end
-- ORE4: is this building template an ore node? -> "iron" | "copper" | "stone" | nil.
-- Table lookup only (ore_templates + ore_config.templates), no engine calls.
KMM_Ore.ore_kind = function(sid)
  if type(sid) ~= "string" then return nil end
  if not cfg then local ok = pcall(load_cfg); if not ok then return nil end end
  local t = TPL[sid]
  return (t and t.cls and cfg.classes[t.cls]) and (t.res or "iron") or nil
end
-- T-008: is this character (hand:toString()) mining right now (seen at a mine within miner_recent_hours)? For KMM_Town: a miner is
-- no porter. Table lookup only, no engine calls.
KMM_Ore.is_miner = function(k)
  local w = type(k) == "string" and RT.wlast[k]
  return (w and RT.day and cfg and (RT.day - w.d) * 24 <= cfg.miner_recent_hours) and true or false
end
KMM_Ore.status = function()
  local d = {}
  for k in pairs(DISABLED) do d[#d + 1] = k end
  table.sort(d)
  local api = {}
  for _, nm in ipairs({ "operators", "occupant", "output", "useable", "part", "snap" }) do api[#api + 1] = nm .. ":" .. tostring(RT.api[nm] or "-") end
  return string.format("%s enabled=%s ready=%s world=%s src=%s nodes=%d mines=%d polls=%d work=%.1fh npc=%.1fh auto=%.1fh links=%d writes=%d orders=%d scans=%d scan_full=%d api=%s disabled=%s",
    VERSION, tostring(cfg and cfg.ore_enabled), tostring(RT.ready), tostring(RT.world), tostring(RT.src), count(RT.nodes), #RT.mine_list,
    RT.stats.polls, RT.stats.work_hours, RT.stats.npc_hours, RT.stats.auto_hours, RT.stats.links, RT.stats.writes, RT.stats.orders,
    RT.stats.scans, RT.stats.scan_full or 0,
    table.concat(api, ","), table.concat(d, ","))
end
KMM_Ore.save = function() if RT.world then pcall(flush_feed, true); if RT.dirty then g_save() end end end
KMM_Ore._rt = RT

local EV = rawget(_G, "Events")
if KMM_Ore._handler and EV and EV.off then pcall(EV.off, KMM_Ore._handler) end   -- перезагрузка скрипта не дублирует
if KMM_Ore._order_handler and EV and EV.off then pcall(EV.off, KMM_Ore._order_handler); KMM_Ore._order_handler = nil end
if EV and EV.on then
  KMM_Ore._handler = EV.on("GameWorld::charsUpdate", guarded("tick_hook", function()
    local gov = rawget(_G, "KMM_Gov")
    if gov then return gov.run("ore", g_tick, false) else return g_tick(false) end
  end))
end

-- PUBLISH (2026-11-16): KenshiLua runs each init script in its own sandbox; a plain global stays inside it.
if KMM_Ore ~= nil then rawset(_G, "KMM_Ore", KMM_Ore) end
