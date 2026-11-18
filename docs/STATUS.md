# STATUS (2026-11-18, день). Читать первым; переписывается целиком.

Установлено 18.11 12:40 (mods.cfg 664 мода, verify_all OK, 109 тестов). Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua,
KMM_Native 2.6.0. Кампания Horus (Castaway, 17.11 ~17:46): сейвы Horus 3–5 (Horus 5 — день 6.7, Horus+Luu). С 17.11
23:07 владелец тестирует новую игру «Relic Test» (герой тоже Horus): её сейвы — Horus, Horus 2 (перезаписан в 23:33), quicksave.
Сейв совместим: VERSION не поднят, sid на месте. Семя мира закреплено (world_seed fixed 794933059).

## Курс
Всё написанное либо включено, либо удалено; `runtime_off` пуст. Игроку: docs/PLAYER_GUIDE.md.
Конфликт: «собери тестовый старт» против «удалено: KMM_Scenario и test_mode» — старт сделан данными (fix.json test_start).
docs/core/ARCH.md (соседняя сессия): план снять рантайм-модули волнами 1–3 — только после слова владельца, не начато.

## Состояние мира в сейве (волна 0, 18.11)
Было: строка sdata при чтении обрезается до 4095 байт («deserialize failed: len=4095»), мир брался из state/<имя>.kmmstate,
а файл писался и под именем прошлой загруженной игры: в 23:22 новая игра записала мир в «Horus 5.kmmstate» (кампания).
Стало: состояние пишется частями по 4000 байт + индекс с меткой сейва (tok); читается по индексу со сверкой длины.
Запасной файл — только под именем записываемого сейва; файл и last.kmmstate берутся, только если метка совпала,
а у старого сейва (без метки) — если файл начинается с тех 4095 байт, что читаются из сейва (различает Horus 3/4/5, autosave1).
Ремонт: state/*.kmmstate переписаны из самих сейвов (quick.save), прежние — backup/state_20261118/. Все 26 разобраны, v4.
Старые сейвы читаются из этих файлов («loaded via file:<имя> (prefix ok)»); после сохранения на новой сборке — из частей.
Признак: KenshiLua.log «state saved: … in N parts, tag …» и после загрузки «world state loaded via index (N parts)»,
без «deserialize failed».

## FPS 18.11 (плейтест «разгрузить движок без удаления механик»; п.5 «бюджет отрядов» — отказано)
- Бюджет кадра KMM_Gov 2 мс: тики сверх бюджета — в следующий кадр; сборка мусора LuaJIT порциями (если доступна).
- Нативный снимок KMM_Native.snap_read: запись NPC одним вызовом, самопроверка по Lua-пути, при расхождении выключается.
- Stock: продажи разделены, торговец один за такт. Town: скан с has(), ящики и постройки через handle, голод в две стадии.
- Ore: скан порциями по 50 через handle; запись и сводка отдельно от скана. Limbs: период внутри тика. ttl_rt 0.75.
Признаки (debug.log): `[KMM_Gov] native: native snapshot reader on`, в summary `def N, native N/M checked K`,
`gc heap` или `gc n/a`; нет `native off`. Пики в `modules:` ниже 17.11 (stock 53, town 28, ore 21 мс).

## Вылет 17.11 23:49 — heap corruption (исправлено 23:58)
KMM_Town переносил вещь с destroyOnFail=true. Признак исправления: в kenshi_info.log нет «Destroy Error».

## Старт «Relic Test» и KMM_Limbs
Castaway; навыки 120; броня q5, Relic Chainsaw Sword (Meitou), протезы q100. Сапоги на протезах: секция сапог включается.

## Включено (в игре не проверено) — признаки
| механика | признак |
|---|---|
| Состояние частями | KenshiLua.log `world state loaded via index (N parts)` |
| FPS: бюджет кадра, нативный снимок | debug.log summary `def N`, `native N/M` |
| Исправление вылета Town | kenshi_info.log без «Destroy Error»; town.log `cycle: … delivered=N` |
| Сапоги на протезах | debug.log `[KMM_Limbs] boots slot unlocked` |
| Склад: полки из излишка | stock.log `U3 town=Heng`; tempo.log нет `npc starved in Heng` |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки | подтверждено |
| Состояние мира в сейве | запись была исправна, чтение исправлено 18.11 — не проверено |
| Ловушка вылета KMM_Native | сработала 17.11 23:49 (logs/crash.txt) |
| Старт Relic Test | в игре (сейв 23:28), ответа «да» нет |
| Outlaws, Deeds, Fates, Rumors, Stock/цены, хроника, пленники, свидетели | признаки в логе 17.11 + отзыв «мир живой» |
| Склейка модов, Town, Diplo, Self, Elite, Tempo, Siege, Veterans, RelicRace, Herds, WANTED | установлено |
| Мозг NPC, RecruitRace, снимок порциями, KMM_Limbs, FPS 18.11 | установлено, не проверено |

## Открыто
- Плагин FallDamage (сторонний) пишет ~19 тыс. строк в RE_Kenshi_log за сессию — не трогали.
- test_roads, test_s6_fates_links иногда падают под параллельной нагрузкой, повтор проходит.
