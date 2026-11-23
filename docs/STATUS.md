# STATUS (2026-11-23, 01:05). Читать первым; переписывается целиком.

Установлено 23.11 в 01:03: T-001 пакет 1 (d6999f6 + правки ревью); 22.11: старт Castaway в Flats Lagoon (f54d97b); 21.11: мир
старта, kmod REMOVED, модули, силовая броня. mods.cfg 669. Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua, KMM_Native 2.7.0.
Курс: docs/core/ARCH.md, docs/decisions/0001. Снимок до установки: backup/releases/20261123_010329_pre_install.

## T-001 пакет 1 (docs/tasks/T-001): установлено, признаков ещё нет
Модули чинятся по причине, runtime_off = [] (Conductor, Deeds, Nemesis, Outlaws, RecruitRace, Elite, Traces, Siege,
RelicRace, Stock снова работают). Сейв совместим: KC.VERSION не поднят, слоты S.ext читаются как есть.
| пункт | что сделано | выключатель | признак в логе |
|---|---|---|---|
| A KO | хук canGetUpWakeUp в KMM_Native 2.7.0 (рабочий поток), запас — knockoutForceTimer | features.json native.ko_hook; conductor self.ko_native / ko_force_timer | debug.log «KO release … native=N via=native», N > 0 |
| B темп | усталость 0.06/ч бег, -0.25/ч отдых, строй в движении = бег/трусца; голод по наблюдённой шкале | conductor params.tempo | tempo.log slow_share < 1.00; HUNGER calibrated full≈3 |
| C | строка HUNGER day только при включённой части | — | нет HUNGER day при выключенном npc_hunger |
| D Gov | замер QPC плагина, среднее по окну 20, ноль ниже 1e-9 с | conductor params.gov qpc / win_runs | «modules: … ; clock qpc», средние без ~1e17 |
| E бегство | порог — run away ratio фракции (flee.json из потока behavior: 149 фракций), Lua 0.5 — где данных нет; ярус fanatic не бежит | conductor self.flee_loss_share | «flee: … by data 0.40» / «by rule 0.50» |
| F отчёты | health.py берёт троттлинг из logs/debug.log; Probe nemesis_worth/squad_template уважают runtime_off; хроника за сессию | — | session_report |
| G сейв | save/load дирижёра открыты всегда; признаки в debug.log; метка <имя>.kmmtok | — | «state saved N parts tag=… name=… currentGame=…», «loaded via index (N parts)», «name check … match» |
| H возврат | Deeds: колбэки при загрузке (без KMM_Gov молчат); RelicRace/Stock/Probe: ящик = isAContainer или StorageBuilding (не станок); Stock: проход по зданиям (3 здания, 12 операций раз в 6 с) идёт по кадрам, одно здание за квант; Traces: охоту на игрока (тег nemesis, охотники за наградой) не спавнит, если фракция уже идёт на игрока ванильной кампанией; экспедиции и чемпионы RelicRace не затронуты | features.json runtime_off | probe ruin_containers storage>0; relicrace «free containers N>0»; stock.log «slow quantum» редко |
| I | маркеры вернувшихся модулей и признаков T-001 в session_report | — | раздел маркеров |
| ревью | KMM_Native: модуль плагина ищется повторно раз в 5 с, а не латчится пустым на сессию; release-all снимает все удержания нокаута; снимок Gov меряется тем же таймером | — | «KO release … why=world»; нет «no module» при живом плагине |

Не подтверждено офлайн (смотреть в первой сессии после установки):
- G: отстаёт ли SaveManager.name при сохранении (17.11 quicksave как «Horus 2»). Колбэка SaveManager::save в KenshiLua нет;
  признак «name check … lag» в debug.log. Файл состояния и так берётся только при совпадении метки сейва.
- H RelicRace: корень containers=0 — Inventory::isAContainer у ящиков зданий не true (по заголовкам KenshiLib);
  проба ruin_containers покажет inv/isAContainer/storage.
- H Stock: пик 52-79 мс (по старому таймеру); какой проход — строка «slow quantum» в stock.log.

## Старт Castaway (плейтест 22.11) — только новая игра
Отряд 6 в Flats Lagoon (19462, 47373): old hand (боевые 50-60), veteran (35-55), 4 castaway (20-40); 50000 денег; награда UC
20000 +/-10000; рваньё и одно из 5 ванильных клинков. Флаг мира: Dust Bandit Camp в Border Zone, рейд Dust Bandits,
рекруты Twinblade в баре Хаба. Relic Test скрыт REMOVED, sid 790001-790008 на месте.

## Силовая броня вне цивилизации (21.11, pa_zone)
Отряды нецивилизованных фракций в силовой броне не стоят в городах и биомах 13 цивилизованных фракций; Drifters_11/12/40/44/79
из старого сейва доживают. Сборку роняет pa_zone.guard.

## Признаки для проверки (следующая сессия, кроме T-001)
| что | признак |
|---|---|
| kmod | kenshi_info.log: «does not exist» около 58, из KMM_* только KMM_Cleanup (2) |
| Castaway | 6 в Flats Lagoon, навыки в пределах шаблона, награда UC 10-30k |
| броня | новых платунов с силовой бронёй в городах UC/HN/Shek нет |
| калибровка | «Vengeance for …»/«… manhunt» реже раза в неделю |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки, KMM_Vram, Р-мост | подтверждено |
| RW и CATO; сессия 18:05-18:59 без вылетов | подтверждено |
| Castaway Flats Lagoon, силовая броня, kmod REMOVED | установлено, признаков ещё нет |
| T-001 пакет 1 | установлено 23.11 01:03, признаков ещё нет |
Открыто: NORMAL.dds «Unsupported FourCC» — workshop 2810262017. FallDamage ~19 тыс. строк в RE_Kenshi_log. Пакет 2 — по ARCH.
