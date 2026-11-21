# STATUS (2026-11-21, 18:00). Читать первым; переписывается целиком.

Установлено 21.11 в 16:32 (6e894bf, mods.cfg 664 мода). Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua, KMM_Native 2.6.0.
Собрано, НЕ установлено (ждёт разбора сессии плейтеста): kmod 278d36e и слой модулей; mods.cfg станет 669.
Сейв совместим: VERSION не поднят, sid на месте (sid_lock). Курс: docs/core/ARCH.md.

## Слой модулей (docs/core/MODULES.md, tools/build/modules.py, rules/modules.json)
rules/modules.json: мод → модуль (733: сторонние моды карты docs/core/modules.json + 19 слоёв KMM_*), правится руками.
Инварианты: мод из mods.cfg или исходник KMM_Merged без модуля роняет сборку (mods_cfg check); ресурс с тем же именем
файла и другим содержимым перекрывает ранний мод только из dup_ok (113 пар: KMM_Vram, KMM_Fix, фиксы и текстурные паки;
9 пар помечены «вероятно случайное совпадение имени» — normal.dds 2PN8WeaponSmithing/sleepanim, борода Clown/CBT Hair Fix,
boots.dds Side Quest, beams.mesh Sleepe well/Crucifixion и др.); откат к ванили между сторонними модами, который доживает до
итогового мира, — только из rollback_ok (21 пара намеренных фиксов: TK Clean Fix, Soulbody No Crater, RadiantFacesFixes…)
или с возвратом владельцу (verify_all, modules check; откатов 275).
Сняты (rules/excluded_mods.json; записей в сейве нет, итоговый мир без них тот же, кроме стартов, их и так скрывает KMM_Fix):
Sacred Trash player only (пустой), FSM (его layout перекрывает FSM (Little Edition)), Better Looking Crab Helm (его меш
перекрывает MEGA - Item Integration Patch), UPK No Swamp Distant Towns, Unleash the hair, Weaklings give XP (перекрыт
xp_curve), Wander Set Seed (30 стартов), RemoveTestStart - UPPER и LOWER (KMM_Fix сам скрывает чужие старты: 145).
Better Looking Crab Helm+Fem остаётся: его запись mesh female у Crab Helmet доходит до мира.
Возврат владельцу (fix.json owner_restore, KMM_Fix): MEGA - Item Integration Patch полными копиями записей возвращал к ванили
31 поле чужих модов: Kaizo 12 (жители 18921 Rebirth 12 → 10; цели ИИ лидера и отряда 42899, 65273), Better Storage 7
(категория 869 STORAGE → Furniture; enable buildings 2051, 1886, 97245 снова удалены), Machine Oil 5 (цены 43393 2000,
43396 300, 43397 1000 и profitability 1.0, 42318 600), Animal Variations 3, Radiant Animal Sub Species 2 (Crab Village Shop),
Side Quest 1 (18029 weather protection 0.75), More Dogs 1. Все 31 проверены в итоговом мире. 46995 clothing>557 не трогали:
его удаляет MEGA - Armour and Weapon Integration Patch (поздний владелец).

## kmod: удаление REMOVED, пропуск по change & 1 (278d36e)
Флаг удаления — "REMOVED": True; игра пропускает правку несуществующей записи с битом 1 в change. strict_check по 19.11:
54 из 54 предупреждений. Прогноз даёт ещё 2, которых в логе нет: 1033-TEXT TEXTURE (Astartes outpost) у KMM_Atlas и
KMM_Cleanup — запись удалена раньше в цепочке, правки пустые. Обзор потоков держит REMOVED-записи (sid KMM не сдвигаются),
при записи правки удалённых и ссылки на них вырезаются (removed_cut): Wardrobe 288, Traces 88, Elite 32, Fix 38, Atlas 1.
NPC не получают рюкзаки Old Traders (1017/1018/1019) и Potatoes (1960) — их удаляет ванильный rebirth.mod; замену не ищем.

## Дети сняты (6e894bf), Reactive World (34405c8)
Children of Kenshi вне mods.cfg: записи, скрипты, спавн (race_unlink children), меши; 9 фракций CK и Slaver Rookie —
заглушки в KMM_Fix с тем же sid. RW, FASTR, CATO до KMM_*; поздний мир потокам не виден.

## Признаки для проверки (следующая сессия)
| что | признак |
|---|---|
| модули | kenshi_info.log: нет «Loaded mod» у FSM, Sacred Trash player only, Better Looking Crab Helm, RemoveTestStart - UPPER |
| owner_restore | у торговцев цены Machine Oil: Capacitor 2000; ванильные хранилища снова в категории Furniture |
| дети | kenshi_info.log: нет «Loaded mod: ChildrenOfKenshi»; KenshiLua.log без @ChildrenOfKenshi |
| kmod | «modified by … does not exist» — только 22 строки по записям CK |
| сейв | Slave Traders с Slaver Rookie; фракции The Hollow Feast и Orphans в сейве |
| RW | GAMESTATE_TOWN.replacementTown у городов RW; 11 лагерей Cannibals/Canhead Exiles и Dust Bandit Camp |
| иконки | MyGUI.log: «default_icon.png not found» около 0 (было 106) |
| калибровка | «Vengeance for …»/«… manhunt» реже раза в неделю; просьб вступить единицы |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки, KMM_Vram; самопроверка Р-моста; волна 3 молчит | подтверждено |
| Волны 1–2 runtime_off, Diplo на ваниль, soul, аптечки, medic, шрифт, asset_fix, Курс 19.11 А/Б | установлено, признаков ещё нет |
| Выжившие по ступени главаря, калибровка шансов, probe off | установлено 19.11 20:07 |
| Иконки ITEM по классу; Reactive World; дети сняты | установлено 21.11 12:54; 16:02; 16:32 |
| kmod REMOVED; слой модулей | собрано, ждёт сигнала архитектора на установку |

Ждёт сигнала: установка; удаление кода волны 2. Дальше по MODULES.md: один владелец спорных записей механики по модулю.
Открыто: NORMAL.dds «Unsupported FourCC» — workshop 2810262017. FallDamage ~19 тыс. строк в RE_Kenshi_log.
