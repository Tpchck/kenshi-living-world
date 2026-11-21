# STATUS (2026-11-21, 16:32). Читать первым; переписывается целиком.

Установлено 21.11 в 16:32 (mods.cfg 664 мода, verify_all OK, 96 тестов). Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua,
KMM_Native 2.6.0. Сессий плейтеста после 996e688 (19.11 20:07) не было. Сейв совместим: VERSION не поднят, sid на месте.
Курс: docs/core/ARCH.md («Внешние оверхолы мира — разбор 21.11»).

## Дети сняты полностью (плейтест 21.11): Children of Kenshi (3792417331) вне mods.cfg
Закрыто: записи, диалоги, 281 AI_TASK, правки отрядов/биомов/фракций, старты, рекруты (excluded_mods); скрипты
GrowthManager, CKRace*, CK_Config (KenshiLua грузит только активные моды); CBT Hair Fix+CK снят; спавн — race_unlink
children (30 рас, без него сборка падает); ссылки KMM на CK вырезаются при записи (CK в обзоре потоков, view_only, sid
KMM целы); меши — asset_fix 4 рас на взрослые human_*, юбка Mutilator без меша CK; путь ./mods/ChildrenOfKenshi роняет
сборку. 5 детских рас с sid CK живут в Animation - Collection Pack (вне спавна). Сейв (tools/streams/ck_off.py): 9 фракций
CK (The Hollow Feast, Orphans, 7 квестовых) и шаблон Slaver Rookie — заглушки в KMM_Fix с тем же sid; детей в кампании 0;
Greenlander/Scorchlander/Shek Child (есть в старых сейвах) — данные взрослых ванильных рас. Охота на The Hollow Feast спит.

## Reactive World (34405c8, 16:02): RW, патчи FASTR (слит в KMM_Merged) и CATO, до KMM_*
Поздний мир: потоки RW не видят. Kaizo снят с 27 городов RW (62 ссылки), 70 пар Elite отвязаны, UPK Blister Hill и Side
Quest оставлены. Удаления RW: 13 применено, 5 восстановлено (4 гнезда Painted Tribe Camp, Cannibal scrawny в Dreg).
94 города RW приняты; Distant Hive Village ванильный (16 отрядов Western Hive). 33 спорных инстанса зон — ранним правщикам.

## kmod: удаление REMOVED, пропуск по change & 1 (собрано, НЕ установлено: идёт сессия плейтеста)
Флаг удаления в данных — "REMOVED": True (1921 запись); игра пропускает правку несуществующей записи с битом 1 в change
(1, 3), change 0 и 2 создают. strict_check по 19.11 (backup/releases/20261119_200712_pre_install): 54 из 54 предупреждений.
Обзор потоков держит REMOVED-записи (иначе сдвигаются sid KMM: Traces 336–345, Fix 710901–710902); при записи правки
удалённых раньше в цепочке записей и ссылки на них вырезаются (kmm_build removed_cut), в игре они и так пустые:
Wardrobe 273 записи, Traces 87 (+1 правка Astartes outpost), Elite 29, Fix 25 и 13 правок (The Desert, Money, Potatoes,
Skeleton MkII… — 7 из них были в логе 19.11), Atlas 1. Находка: Wardrobe, Traces, Elite и Fix выдают NPC рюкзаки
Old Traders (1017/1018/1019) и Potatoes (1960), а ванильный rebirth.mod их удаляет — NPC их не получают.
merge_mods: моды с REMOVED не сливаются (удаление срабатывало на позиции KMM_Merged): вне слияния 10, среди них
RemoveTestStart - LOWER, Strategic Ambiguity, More Respect for Healing; mods.cfg 674.

## Признаки для проверки (следующая сессия)
| что | признак |
|---|---|
| дети | kenshi_info.log: нет «Loaded mod: ChildrenOfKenshi», нет HumanChild_*_Mesh в kenshi.log; KenshiLua.log без @ChildrenOfKenshi |
| дети, ожидаемо | 22 «modified by … does not exist» по записям CK: MEGA - Item Integration Patch 19, Pathfinding - Collection Pack 3 |
| сейв | Slave Traders с Slaver Rookie на месте; фракции The Hollow Feast и Orphans в сейве |
| RW, варианты | сейв: GAMESTATE_TOWN.replacementTown у городов RW (сейчас ни одного; Hamlet ×4 и Endin в 'ded') |
| RW, лагеря | 11 включённых лагерей: 10 лагерей Cannibals/Canhead Exiles и Dust Bandit Camp (пока Dust Boss жив) |
| RW, Hamlet | у 5 Ravaged Hamlet пропадает отметка «открыт» |
| RW, бары | выжившие банд («KMM survivors of …») исчезают из бара, если город ушёл в вариант RW |
| Distant Hive Village | на прежнем месте, 16 отрядов Western Hive дома; копии RW рядом нет |
| иконки | MyGUI.log: «default_icon.png not found» около 0 (было 106 за 1 ч 53 мин) |
| калибровка | «Vengeance for …»/«… manhunt» реже раза в неделю; просьб вступить единицы |
| probe, Р-мост | PROBE world_model и journal = off; «bridge ripple» не чаще раза в 5 мин на фракцию |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки, KMM_Vram; самопроверка Р-моста; волна 3 молчит | подтверждено |
| Волны 1–2 runtime_off, Diplo на ваниль, soul, аптечки, medic, шрифт, asset_fix, Курс 19.11 А/Б | установлено, признаков ещё нет |
| Выжившие по ступени главаря, калибровка шансов, probe off | установлено 19.11 20:07 |
| Иконки ITEM по классу; Reactive World | установлено 21.11 12:54; 16:02 |
| Дети сняты вместе с Children of Kenshi | установлено 21.11 16:32 |

В очереди: установка kmod после разбора сессии, затем слой модулей (docs/core/MODULES.md). Ждёт сигнала: удаление кода волны 2.
Открыто: NORMAL.dds «Unsupported FourCC» — сторонний workshop 2810262017. FallDamage ~19 тыс. строк в RE_Kenshi_log.
