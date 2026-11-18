# STATUS (2026-11-18, день). Читать первым; переписывается целиком.

Установлено 18.11 13:04 (mods.cfg 664 мода, verify_all OK, 109 тестов). Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua,
KMM_Native 2.6.0. Кампания Horus (Castaway, 17.11 ~17:46): сейвы Horus 3–5 (Horus 5 — день 6.7, Horus+Luu). Новая игра
«Relic Test» (герой тоже Horus): сейвы Horus, Horus 2 (перезаписан 17.11 23:33), quicksave.
Сейв совместим: VERSION не поднят, sid на месте. Семя мира закреплено (world_seed fixed 794933059).

## Курс (CLAUDE.md 18.11)
Механики не углублять; чинить и переводить рантайм на данные волнами по docs/core/ARCH.md. Волна = runtime_off →
одна сессия без ошибок → удаление кода и закрытие путей (п.11) → следующая волна. Игроку: docs/PLAYER_GUIDE.md.

## Волна 1 — этап runtime_off (установлено 13:04)
runtime_off: town, ore, rumors, herds, fates, veterans — тики не вызываются, код и данные модулей на месте.
Замены: торговля — shoppingecon + FixShoppingWages + ванильное пополнение; добыча — ванильная; реакции мира — synergy
reactions; стада и хищники — биомные спавны модов. Ветераны — данными: шаблон «KMM <фракция> Veterans» (калеки) в
«bar squads» 75 городов и деревень фракции, шанс 25 % (поток traces, rules/streams/traces.json veteran.bar_chance).
KMM_Veterans теперь проверяет runtime_off (раньше обходил KMM_Gov).
Условие перехода к удалению: в сессии нет «Destroy Error», нет ошибок KMM в health; логи town/ore/rumors/herds/fates/
veterans не пополняются. Признак ветеранов: отряд «KMM … Veterans» в баре города (сейв, kmod.py).
Голод построек Town (U3) больше не держится: ванильный подвоз сам возвращает производство.

## Состояние мира в сейве (волна 0)
Состояние пишется частями по 4000 байт + индекс с меткой сейва; запасной файл — только под именем записываемого сейва,
берётся при совпадении метки, у старого сейва — при совпадении первых 4095 байт. state/*.kmmstate восстановлены из
сейвов (прежние — backup/state_20261118/). Признак: KenshiLua.log «world state loaded via index (N parts)» или
«via file:<имя> (prefix ok)», без «deserialize failed».

## FPS 18.11
Бюджет кадра KMM_Gov 2 мс; GC LuaJIT порциями; нативный снимок KMM_Native.snap_read с самопроверкой; Stock: продажи
и торговцы по тактам. Признаки (debug.log): `native snapshot reader on`, summary `def N, native N/M`, нет `native off`.

## Вылет 17.11 23:49 — heap corruption (исправлено)
KMM_Town переносил вещь с destroyOnFail=true. Признак: в kenshi_info.log нет «Destroy Error». Town теперь выключен.

## Включено (в игре не проверено) — признаки
| механика | признак |
|---|---|
| Волна 1 runtime_off | health без ошибок KMM; town.log, ore.log, veterans.log не растут |
| Ветераны данными | отряд «KMM … Veterans» в баре города (сейв) |
| Состояние частями | KenshiLua.log `world state loaded via index (N parts)` |
| FPS: бюджет кадра, нативный снимок | debug.log summary `def N`, `native N/M` |
| Сапоги на протезах | debug.log `[KMM_Limbs] boots slot unlocked` |
| Склад: полки из излишка | stock.log `U3 town=Heng`; tempo.log нет `npc starved in Heng` |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки | подтверждено |
| Состояние мира в сейве | чтение исправлено 18.11 — не проверено |
| Ловушка вылета KMM_Native | сработала 17.11 23:49 (logs/crash.txt) |
| Outlaws, Deeds, Stock/цены, хроника, пленники, свидетели | признаки в логе 17.11 |
| Town, Ore, Rumors, Herds, Fates, Veterans | runtime_off 18.11 (волна 1), удаление после сессии |
| Diplo, Self, Elite, Tempo, Siege, RelicRace, WANTED, Nemesis, RecruitRace | установлено |
| Снимок порциями, KMM_Limbs, FPS 18.11 | установлено, не проверено |

## Открыто
- Плагин FallDamage (сторонний) пишет ~19 тыс. строк в RE_Kenshi_log за сессию — не трогали.
- test_roads, test_s6_fates_links иногда падают под параллельной нагрузкой, повтор проходит.
