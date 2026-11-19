# STATUS (2026-11-19, 15:06). Читать первым; переписывается целиком.

Установлено 19.11 15:06 (mods.cfg 662 мода, verify_all OK, 95 тестов). Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua,
KMM_Native 2.6.0. Кампания Horus (Castaway). Сейв совместим: VERSION не поднят, sid на месте; заспавненные NPC, отношения
фракций и города живут в сейве, правка данных их не сбрасывает. Курс: docs/core/ARCH.md (волны; «Курс 19.11» — следующий).

## Дети убраны (плейтест 19.11; KMM_Fix child_unlink, инвариант в сборке)
Квиксейв 19.11 13:26:10: 11 детей из 923 персонажей (Greenlander 6, Scorchlander 4, Shek 1); остаются детьми.
Закрытые пути: 30 детских рас (имя child/juvenile/hatchling/kid или sid ChildrenOfKenshi) сняты со 163 списков рас
(CHARACTER race, FACTION races, RACE_GROUP, race override отряда, force race старта), 8 рас без playable; 30 персонажей
только детских рас сняты из 103 ссылок (squad/squad2/leader/choosefrom, unique replacement spawn); 11 отрядов из одних
детей сняты из 45 ссылок (bar squads городов и фракций, homeless spawns биомов, housemates, старт Orphans).
Условия диалогов и world state с детьми оставлены. Оставшаяся ссылка пути спавна на ребёнка роняет сборку.
ChildrenOfKenshi_Bloodlines (рождение: Couple Bed, исследование, диалоги, шаблоны, скрипты) вне mods.cfg: записей в сейве нет.
Скрипты CK (GrowthManager — setRace на лету, CKRace*) скопированы в backup/ChildrenOfKenshi_3792417331_scripts_init_20261119;
из папки workshop не удалены: удаление запрещено правами сессии. Пока они там, отчёт сборки считает ck_init_scripts_left.
Фракция Hollow Feast (5007715) осталась в conductor.json: в её отрядах детей нет, снятие ломает sid_lock KMM_Traces.
Правило повторного вылета (архитектор): +0x35892F или подъём/переноска тела ребёнком CK → убрать детей-воров
(Shinobi Thieves с расой CK) записью KMM_Fix (уже сделано общим снятием), CK не трогать, запись сюда по п.10.

## Аптечки и first aid (плейтест 19.11; поток wardrobe, tools/streams/medkits.py)
Фракции: HN, UC, Shek, Western/Southern Hive, Tech Hunters, Anti-Slavers, Flotsam/Trade Ninjas, Traders Guild, Police.
Патруль (имя patrol/guard/police или residents/roaming городов): Basic x1 100 %, лидер Standard x2–3, элита Advanced;
прочие бойцы Basic 70 %, ульи — Beeswax-аптечка своего улья. 328 шаблонов: доля с аптечкой 0.73 → 1.0.
medic у патрулей: 25, у лидеров и элиты 32. Поднят в 7 записях STATS; 14 общих STATS (ими пользуются бандиты и другие)
не тронуты; у 96 патрульных шаблонов нет записи STATS — навык выводит движок, поля на персонаже нет.

## Волна 3 — runtime_off (установлено 19.11 15:06)
runtime_off: nemesis, outlaws, recruitrace, elite, traces, siege, relicrace, stock, conductor, deeds. Закрыто:
тики под KMM_Gov; хук ударов и событие разрушения у дирижёра; сохранение и загрузка состояния дирижёра (в сейве остаётся,
не читается и не пишется); Siege и RelicRace — свои заслонки; Deeds без потребителя (шина дирижёра). Цены — ванильные
(FixShoppingWages, shoppingecon). Tempo: голод, кормёжка, смерть от голода, касса, полки и караваны рабов выключены;
усталость и шаг NPC в городе остаются.
Diplo на ванильных отношениях: решение по FactionRelations (только чтение) и данным фракции (сила, соседи); исход меняет
отношения эффектом реплики DA_AFFECT_RELATIONS (22 реплики). Закрыто: присяга, покорность, дань вассалитета, разрыв
(5 реплик сняты с родителей), письма, сверка договоров, измена, разговор-угроза соперника, амнистия поединка,
коды мира голод/изобилие/осада/беспорядки/прозвище/соперник. Поединок — лидерам отрядов-искателей (данные).

## Признаки для проверки (следующая сессия)
| что | признак |
|---|---|
| Волна 3 | KenshiLua.log без RELSYNC, CORESYNC, «state saved», TGM, trace; probe.log: Conductor/Traces/Siege/RelicRace/Stock/Deeds — off |
| Gov | debug.log: рамка кадра KMM_Gov ниже прошлой сессии |
| Diplo | debug.log «decision … [rel…]», «DIPLO_WORLD town=… owner=…»; Envoy's Seal у первого персонажа |
| Дети | новых персонажей детских рас нет в сейве (kmod.py, CHARACTER_APPEARANCE race); 11 старых остаются |
| Аптечки | у убитых стражников/патрулей HN/UC аптечка в инвентаре; патрульные сами делают first aid после драки |
| Видеопамять | kenshi.log: Whipbot_NRM, Sailback_DIF, 123.dds ≤2048; нет nvlddmkm 153 и DEVICE_HUNG |
| Вылет 13:26 | crash.txt без +0x35892F; нет «Loaded mesh doesn't exist» |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки; волна 1 runtime_off; KMM_Vram (242 копии загружены 19.11) | подтверждено |
| Волна 1 удаление, волна 2 runtime_off, элита данными, шрифт, asset_fix | установлено 19.11, не проверено |
| Волна 3 runtime_off, Diplo на ваниль, дети, аптечки | установлено 19.11 15:06 |

## Открыто
- Скрипты CK в workshop 3792417331/scripts/init: удалить вручную (копия в backup/).
- «Курс 19.11: живой мир на ядре» (ARCH.md): волны А, Б и Р-мост — следующая установка.
- Код выключенных модулей удаляется после сессии на волне 3 (порядок ARCH.md). FallDamage пишет ~19 тыс. строк в RE_Kenshi_log.
