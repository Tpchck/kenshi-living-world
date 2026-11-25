-- KMM_Ore v3 — параметры руды игрока (docs/core/economy_player.md, раздел «Руда»). Читается лениво, в первом рабочем тике.
-- Модель: yield = base * max(floor, (R/R0)^k) * жила региона. base — ванильный _resourceMiningLevel узла при первом контакте,
-- жила региона — KMM_Conductor.region_ore (остаток мировых жил вокруг узла, его вычерпывают и NPC, и игрок).
-- R и R0 — в «работо-часах»: часы, которые персонаж игрока проработал на узле (или автобур проработал под питанием).
-- Калибровка: поверхностная жила R0 = 400 работо-часов ≈ 17 игровых суток одного шахтёра или ≈ 3,5 суток бригады из 5.
local KMM_ROOT = (function() local okl, f = pcall(loadfile, "kmm_paths.lua"); local okc, t = pcall(function() return f and f() end); local r = okl and okc and type(t) == "table" and type(t.root) == "string" and t.root; return function(p) if r and type(p) == "string" and p:sub(1, 15) == "C:/KenshiModMap" then return r .. p:sub(16) end return p end end)()   -- T-002: repo root from scripts/kmm_paths.lua (written by the build from tools/paths.py); offline the literal stays
return {
  ore_enabled = true,          -- главный выключатель потока (false — тик сразу выходит, ни одного вызова API и I/O)
  write_level = true,          -- false — только наблюдение и лог (узлы считаются, но _resourceMiningLevel не пишется)
  tick_source = "own",         -- "own": свой обработчик GameWorld::charsUpdate; "conductor": только по KMM_Ore.tick()

  log_path   = KMM_ROOT("C:/KenshiModMap/logs/ore.log"),
  debug_log  = KMM_ROOT("C:/KenshiModMap/logs/debug.log"),
  state_path = KMM_ROOT("C:/KenshiModMap/logs/ore_nodes_%s.tsv"),   -- запасной файл (%s = ключ мира); основное состояние — в сейве
  world_key  = "conductor",    -- "conductor" (семя мира дирижёра) или "global" (одно состояние на все сейвы)
  state_in_save = true,        -- узлы в состоянии дирижёра (S.ore_nodes): сохраняются в сейв и откатываются вместе с миром

  -- ленивый старт: только когда у игрока есть персонажи, и только спустя задержку после их появления
  start_delay_seconds = 8,
  start_delay_polls   = 8,
  start_delay_hours   = 0.05,

  -- опрос персонажей
  poll_seconds   = 1.0,        -- опрос не чаще раза в N реальных секунд
  chars_per_poll = 4,          -- сколько персонажей игрока проверяется за один опрос (по кругу)
  work_radius    = 800,        -- персонаж дальше этого от узла — ещё идёт к нему, труд не считается
  max_dt_hours   = 2.0,        -- потолок труда за один опрос персонажа (пауза, сон, перемотка)
  work_task_types = { 87, 152, 189 },   -- TaskType: OPERATE_MACHINERY, OPERATE_AUTOMATIC_MACHINERY, AUTO_LABOURING_MINES
  pretend_task_types = { 190, 221 },     -- «изображать работу» — у игрока не считаются
  -- T-008: labour of NPCs near a mine (KMM_Gov snapshot): town and camp crews mostly run the pretend tasks, their labour still draws the vein
  labour_task_types = { 87, 152, 189, 190, 221 },
  approach_task_types = { 1, 29, 31, 62 },   -- job Taskers of a player character are read only while he walks or stands (not in a fight)
  subject_fields = { "subject", "currentSubTarget" },   -- поля Tasker, где искать здание-цель
  learn_orders = true,         -- приказ игрока на рудный узел добавляет его TaskType к рабочим (подписка в первом рабочем тике)

  -- T-008: скан всех шахт (руда и камень, любой владелец) вокруг персонажей игрока: реестр загруженных шахт.
  -- Скан = scan_parts подсфер (радиус scan_part_radius, центры по диагоналям на scan_part_offset, не больше scan_part_max зданий),
  -- одна подсфера за опрос скана: кадр не держит 1500 зданий сразу
  scan_enabled = true, scan_seconds = 20, scan_parts = 4, scan_part_radius = 1500, scan_part_offset = 1060, scan_part_max = 400, scan_chunk = 60,
  mines_max = 150,             -- шахт в реестре (загруженные; выгруженная выпадает)
  mines_per_pass = 4,          -- шахт за проход (операторы, выход, уровень)
  npc_chunk = 150, npc_inspect = 6, npc_radius = 800,   -- NPC снимка KMM_Gov за проход; проверка задачи только у NPC рядом с шахтой
  npc_probe = 2,               -- NPC вдали от известных шахт за проход: ключ действия; труд — цель в реестр (природный узел без ProductionBuilding)
  link_max = 60,               -- строк LINK за сессию
  miner_recent_hours = 0.5,    -- KMM_Ore.is_miner: виден у шахты за столько игровых часов (KMM_Town не берёт его носильщиком)
  auto_rate = 1.0,             -- работо-часов на час работы автобура под питанием
  auto_max_hours = 6,          -- потолок за один скан

  -- жила региона (KMM_Conductor.region_ore): множитель выхода max(region_floor, share^region_k), обновление раз в N игровых часов
  region_live = true, region_k = 1.0, region_floor = 0.2, region_refresh_hours = 6,

  save_every_seconds = 60,     -- файл не чаще (только если что-то изменилось)
  log_every_hours    = 6,      -- строка MINE/AUTO в ore.log на узел не чаще, чем раз в N игровых часов
  diag_every_hours   = 12,     -- строка CHAIN (где обрывается цепочка опроса) не чаще

  -- связь с дирижёром (всё под pcall; при ошибке отключается только связь)
  feed_conductor  = true,
  player_to_world = 0.25,      -- единиц руды мира дирижёра на работо-час игрока (с ближайшей жилы мира)
  npc_to_world = 0.25,         -- T-008: на работо-час NPC у шахты (с ближайшей жилы города, KMM_Conductor.npc_mined)
  feed_every_hours = 2,        -- труд уходит в мир порциями раз в N игровых часов
  recent_days = 10,            -- окно «недавней добычи» узла (сводка S.base.ore)

  -- шаблоны: основной список — ore_templates.lua (генератор _dev/gen_ore_templates.py по цепочке модов).
  -- Здесь — ручные правки поверх: ["sid"] = "surface" | "mine" | false (исключить).
  templates = {},

  classes = {
    -- поверхностная жила: конечный запас (работо-часы), не восстанавливается, почти «мёртвая» на floor
    -- T-008: R узла — счёт игрока; труд NPC истощает только жилу города дирижёра (npc_mined), до шахты доходит через жилу региона
    surface = { R0 = 400,  k = 1.5, floor = 0.02, regen_per_day = 0 },
    -- рудник/бур: поток, восстанавливается (24/сутки = один шахтёр без потерь), никогда не ниже floor
    mine    = { R0 = 1200, k = 1.0, floor = 0.25, regen_per_day = 24 },
  },
}
