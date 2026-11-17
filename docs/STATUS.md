# STATUS (2026-11-17, ночь). Читать первым; переписывается целиком.

Установлено 17.11 22:37 (mods.cfg 664 мода, verify_all OK, 109 тестов). Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua, KMM_Native 2.5.3.
Кампания: герой Horus (Castaway, старт 17.11 ~17:46), сейвы Horus, Horus 2–5, quicksave. Владелец может начать новую
игру на старте «Relic Test» для проверки (популяцию и размер отрядов он снизит в настройках игры сам).
Сейв совместим: VERSION не поднят, sid установленных записей на месте. Семя мира закреплено (world_seed fixed 794933059).

## Курс 17.11
Всё написанное либо включено, либо удалено; `runtime_off` пуст. Связи мира — данными ядра, рантайм читает ванильное
состояние и дёргает ванильные рычаги. Nemesis — мозг NPC. Игроку: docs/PLAYER_GUIDE.md.
Конфликт: новое «собери тестовый старт» против «удалено: KMM_Scenario и test_mode» — старт сделан (только данные).

## Старт «Relic Test» (fix.json test_start, sid 790001–790004 KMM_Fix)
Точка Castaway; навыки и атрибуты 120; броня качества 5: Iron Warrior Unyielding Terminator (шлем, корпус, ноги,
сапоги, все RELIC) + Imperial Guard Terminator Power Armor Liner (RELIC), пояс Scarlet Punishment, плащ Twilight Cloak,
очки Tsume Goggles (только Greenlander/Scorchlander), рюкзак Deathwatch Captain's Power Backpack; за спиной
Deathwatch - Relic Chainsaw Sword (тяжёлое двуручное, RELIC), мастер Cross = Meitou; протезы Soul Tube Overlord на 4
конечности, качество 100. Генератор старта: шанс оружия был 0 (у Castaway оружия нет) — теперь 100.
Проверка по сейву новой игры (kmod.py): STATS 120, надетые вещи, протезы в 4 слотах, у меча мастер Cross.

## Сессия 17.11 21:24–22:01 — «сборка подлагивает»
- Ошибок Lua, отключений, вылета нет; самопроверка 40/40. sdata в сейве движок режет до 4095 байт — строка
  «deserialize failed len=4095» ожидаемая, состояние дирижёра берётся из файла.
- Снимок NPC (KMM_Gov) собирался ~0.7 раза в секунду за один кадр: 6–9 мс, пик 32 мс при 1153 NPC в Heft.
  Теперь — порциями по 300 NPC за кадр (~2.4 мс); пока новый не готов, отдаётся прежний после has().
- Пики модулей 20–35 мс (stock, traces, self) единичные. Флаг загрузки горит и при подгрузке зон — модули молчат ~9 с.
- Состояние дирижёра 650 КБ пишется при каждом сохранении — пауза сохранения, не игры.

## Vanguard Samurai boots (тянут ногу; дефект меша, не расы)
Закрыто: каталог (гардероб, Traces, Elite, лавки KMM), комплект Elite gusoku, исследование Vanguard Armour и верстак
armour plate (junk_unlink), копия лавки armour king (shop_copies). Остаётся добычей в списке armour king (логово Fort
Armory, отряды Iron Wasp/Hornet). Одежда новых спавнов перетасована.

## Включено 17.11 (в игре не проверено) — признаки
| механика | признак |
|---|---|
| Снимок порциями | debug.log `[KMM_Gov] summary: … sliced N in M slices`, peak снимка ≤ ~5 мс при 1000+ NPC |
| Заслонка загрузки | `load gate: closed` -> `load gate: open after N s` (в логе 21:25 есть) |
| Ловушка вылета 2.5.3 | RE_Kenshi_log `crash catcher on` (есть); после вылета logs/crash.txt |
| Склад: полки из излишка | stock.log `U3 town=Heng`; tempo.log нет `npc starved in Heng` |
| Мозг NPC, гонка за рекрутами, кампании мести | nemesis.log `nemesis_npc_named`, recruitrace.log `race start`, `KMM revenge:` |

## Удалено 17.11 (пути закрыты)
Хищники, покупки жителей и оружие «из воздуха», кампания за руду, выкуп раба, сдача-нокаут, трусца на дорогах,
заглушки unique_*/orderSquad, KMM_Scenario и test_mode, метки слухов на карте.

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, состояние в сейве, атмосфера, Formations, заслонка загрузки | подтверждено |
| Outlaws, Deeds, Fates, Rumors, Stock/цены, хроника, пленники, свидетели | признаки в логе 17.11 + отзыв «мир живой» |
| Склейка модов, Town, Diplo, Self, Elite, Tempo, Siege, Veterans, RelicRace, Herds, WANTED | установлено |
| Мозг NPC, RecruitRace, снимок порциями, старт Relic Test | установлено, не проверено |

## Открыто
- Причина вылета после импорта 20:40 не найдена — ждёт logs/crash.txt.
- test_roads, test_s6_fates_links иногда падают под параллельной нагрузкой, повтор проходит.

## Следующий шаг
После сессии: `python -I -X utf8 tools/session_report.py`; сейв новой игры — проверка старта через kmod.py.
