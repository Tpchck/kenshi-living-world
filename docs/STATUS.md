# STATUS (2026-11-21, 16:32). Читать первым; переписывается целиком.

Установлено 21.11 в 16:32 (mods.cfg 664 мода, verify_all OK, 96 тестов). Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua,
KMM_Native 2.6.0. Сессий плейтеста после 996e688 (19.11 20:07) не было. Сейв совместим: VERSION не поднят, sid на месте.
Курс: docs/core/ARCH.md («Внешние оверхолы мира — разбор 21.11»).

## Дети сняты полностью (плейтест 21.11): Children of Kenshi (3792417331) вне mods.cfg
Закрытые пути (п.11):
- записи мода, диалоги, 281 AI_TASK, правки отрядов, биомов и фракций, 2 старта, рекруты CK (Slaver Rookie в отрядах
  работорговцев): мод снят через rules/excluded_mods.json; CBT Hair Fix+Children of Kenshi (правил только 2 расы CK)
  снят и ушёл из KMM_Merged;
- скрипты GrowthManager, CKRace*, CK_Config: KenshiLua грузит скрипты только активных модов (19.11 Bloodlines снят, ни
  одного его скрипта в KenshiLua.log);
- спавн: race_unlink (группа children, 30 рас) остаётся; сборка падает, если он выключен;
- ссылки KMM: CK стоит в обзоре потоков на прежнем месте (excluded_mods view_only), sid KMM не сдвинуты; при записи
  вырезаны ссылки на записи CK и правки их (KMM_Fix 147/19, Traces 12, Relics 18/2, Atlas 7/1, Wardrobe 27, Economy 33…);
- меши: asset_fix для 1535099-Children, 15580242 Rideable Bull Race, 1535357 GenMod, 11 Kenshi Bloodlines — взрослые
  human_male/human_female; юбка Mutilator (5008018) без overlap mesh из папки CK; сборка падает на пути ./mods/ChildrenOfKenshi;
- расы других модов: 5 детских рас с sid CK создаёт Animation - Collection Pack (живые, вне спавна по race_unlink).
Сейв (tools/streams/ck_off.py, fix.json ck_off): Horus mian и quicksave 19.11 держат 9 фракций CK (The Hollow Feast,
Orphans и 7 квестовых) и шаблон Slaver Rookie (взрослый Greenlander, живой NPC в Slave Traders_25) — заглушки NEW в
KMM_Fix с тем же sid. Детей в кампании 0 (ни одна из 30 детских рас не встречается). В тестовых и автосейвах 15–17.11
есть Greenlander Child, Scorchlander Child, Shek Child (CK): 3 расы переназначены на взрослые ванильные (Greenlander,
Scorchlander, Shek: меши, скелет, анимации), без playable. Охота synergy на The Hollow Feast спит (sid те же, без отрядов).

## Reactive World (34405c8, 16:02): RW, патчи FASTR (слит в KMM_Merged) и CATO, до KMM_*
Поздний мир: потоки RW не видят. Kaizo снят с 27 городов RW (62 ссылки), 70 пар Elite отвязаны, UPK Blister Hill и Side
Quest оставлены. Удаления RW: 13 применено, 5 восстановлено (4 гнезда Painted Tribe Camp, Cannibal scrawny в Dreg).
94 города RW приняты; Distant Hive Village ванильный (16 отрядов Western Hive). 33 спорных инстанса зон — ранним правщикам.

## Следующий коммит
kmod.apply: REMOVED как удаление, пропуск по change & 1; фильтр merge_mods; сравнение выходов потоков до и после.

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

В очереди: исправление kmod, затем слой модулей (docs/core/MODULES.md). Ждёт сигнала: удаление кода волны 2.
Открыто: NORMAL.dds «Unsupported FourCC» — сторонний workshop 2810262017. FallDamage ~19 тыс. строк в RE_Kenshi_log.
