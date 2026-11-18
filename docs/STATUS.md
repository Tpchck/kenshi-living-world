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
U3 Town: в state-файлах изъято 0. Сессия владельца с 18.11 ~13:30. rumors.log VISIBILITY на сейвах — обработчик сохранения, не тик.

## Волна 2 — данные собраны, НЕ установлено (ставить после «чисто» по волне 1, при закрытой игре)
Сейвы: память отрядов (PLATOON tags/taglong, маска 1<<LT) несёт LT 128/256 только между NPC; ни одна из 90 записей об
отряде игрока LT-бита не имеет → узнавание на DC_MET_TARGET_BEFORE и DC_I_HATE_THIS_GUY. Рост на сильных — xp_curve с 15.11.
synergy: recognition — 4 монолога «KMM recognition met/hate» в 58 пакетах лидеров 45 банд (только пакеты, которыми говорят
одни банды; без найма/торговцев). hunts — 29 кампаний «KMM hunt: <банда>» (цель персонажи, до 3 своих отрядов, условие
«player enemy») для банд без своей кампании на персонажей; случайно не стартуют (chance per day работает только у
территориальных, нужна база игрока): запуск — монолог банды «KMM hunt trigger» у встречавшего игрока врага, trigger campaign
12–72 ч, 50 %; монолог 50 %×30 %. Ожидание: ~1 охота на 25 таких встреч, 0 без встреч. Признак: «KMM hunt» в сейве.
runtime_off в rules/features.json уже + nemesis, outlaws, recruitrace, elite (уйдёт той же установкой); хук преступлений
Outlaws теперь тоже слушает runtime_off. verify_all: 109 тестов OK; «живые logs» красный, пока игра запущена.

## Состояние мира в сейве (волна 0)
Состояние пишется частями по 4000 байт + индекс с меткой сейва; запасной файл — только под именем записываемого сейва,
берётся при совпадении метки, у старого сейва — при совпадении первых 4095 байт. state/*.kmmstate восстановлены из
сейвов (прежние — backup/state_20261118/). Признак: KenshiLua.log «world state loaded via index (N parts)» или
«via file:<имя> (prefix ok)», без «deserialize failed».

## Включено (в игре не проверено) — признаки
| механика | признак |
|---|---|
| Волна 1 runtime_off | health без ошибок KMM; town.log, ore.log, veterans.log не растут |
| Ветераны данными | отряд «KMM … Veterans» в баре города (сейв) |
| FPS: бюджет кадра 2 мс, нативный снимок | debug.log `native snapshot reader on`, summary `def N, native N/M`, нет `native off` |
| Сапоги на протезах | debug.log `[KMM_Limbs] boots slot unlocked` |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки | подтверждено |
| Состояние мира в сейве | чтение исправлено 18.11 — не проверено |
| Ловушка вылета KMM_Native | сработала 17.11 23:49 (logs/crash.txt) |
| Deeds, Stock/цены, хроника, пленники, свидетели | признаки в логе 17.11 |
| Town, Ore, Rumors, Herds, Fates, Veterans | runtime_off 18.11 (волна 1), удаление после сессии |
| Nemesis, Outlaws, RecruitRace, Elite | установлено; runtime_off волны 2 в репозитории, ждёт установки |
| Diplo, Self, Tempo, Siege, RelicRace, WANTED | установлено |
| Снимок порциями, KMM_Limbs, FPS 18.11 | установлено, не проверено |

## Открыто
- FallDamage (сторонний) пишет ~19 тыс. строк в RE_Kenshi_log; test_roads/test_s6_fates_links иногда падают под нагрузкой.
