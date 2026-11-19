# STATUS (2026-11-19, вечер). Читать первым; переписывается целиком.

Установлено 19.11 вечером (mods.cfg 662 мода, verify_all OK, 96 тестов). Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5, KenshiLua,
KMM_Native 2.6.0. Сессия плейтеста 15:52–16:33 на 9671644 без вылета: новая игра Castaway (15:55), сейв «Horus mian».
Сейв совместим: VERSION не поднят, sid на месте, новые записи — в конце реестров. Курс: docs/core/ARCH.md («Курс 19.11»).

## Запрещённые расы (fix.race_unlink, rules/streams/fix.json race_unlink.groups: children, soul; инвариант в сборке)
Записи рас остаются для сейва; расы уходят из списков рас (CHARACTER race, FACTION races, RACE_GROUP, race override, force
race старта) и теряют playable; персонажи только этих рас и отряды из одних таких уходят из всех путей спавна, кроме условий
диалогов и world state. Оставшаяся ссылка пути спавна роняет сборку. soul (плейтест 19.11): 12 рас с телом Red Soul.dds / Crystal Black mat2, маской свечения Soulbody_e и головами Soulbody:
Greenlander Soul, Shek Soul, Soul Hive Prince/Worker/Soldier Drone, Crystal Hive Worker/Soldier Drone/Prince, Crystal Guardian
и Golem Skeleton (Soulbody и Crystal City). Пауки, носильщики, Greed, устройства, Grievewraiths — другие текстуры, не входят.
Закрыто: 201 ссылка на расы (обе группы), 10 soul-рас без playable, 45 soul-персонажей; отряды из одних запрещённых сняты из
64 homeless spawns, 30 bar squads, 7 residents, 2 roaming squads, 4 housemates, 1 старта; relics.soul_echo weight_mult 0
снимает 103 записи отрядов Soulbodies из биомов. В сейвах сессии (quicksave, Horus 16:07) 5 soul (Greenlander Soul 2, Shek Soul,
Soul Hive Soldier Drone, Crystal Guardian Skeleton) живут дальше; детей 0 (в аварийном сейве 13:26 было 11).
Скрипты CK оставлены: взросление убирает оставшихся детей; при повторе вылета +0x35892F — снять их из workshop
3792417331/scripts/init с бэкапом (копия в backup/ChildrenOfKenshi_3792417331_scripts_init_20261119).
«Loaded mesh doesn't exist: .\mods\Children\…\male/femaleMesh.mesh» (4 пары) — в окне новой игры, до старта. Путь есть только
в стороннем Animation - Collection Pack (позиция 1) у 5 RACE «Greenlander Child»; действующие значения верные (ChildrenOfKenshi
и KMM_Fix.asset_fix грузятся позже). Данными не закрывается, сторонний мод не правится; в мире не проявляется.

## Пакет 15:06 (410f9dc) и first aid (15:40)
Аптечки: 328 шаблонов патрулей больших фракций, доля 0.73 → 1.0. Волна 3 runtime_off: nemesis, outlaws, recruitrace, elite,
traces, siege, relicrace, stock, conductor, deeds; Tempo без голода, кассы, полок, караванов рабов; Diplo на ванильных отношениях.
medic 25 (лидеры и элита 32) через STATS (CHARACTER «stats» — ссылка на STATS, fcs.def): 7 своих подняты, 7 общих склонированы
и на клоны перевязаны 16 патрульных шаблонов (бандиты на оригиналах), 95 шаблонов без STATS получили 69 новых с их уровнями.

## Курс 19.11 — волны А, Б, Р (15:40; tools/streams/living.py, rules/living.json, у каждой строки enabled)
| строка | что в данных | признак |
|---|---|---|
| медицина | heals strangers у Southern Hive (поле есть в exe); 16 реплик перевязки игрока, 8 фракций | «Hold still, stranger…» у чужого NPC |
| слухи | 42 «босс мёртв» и 5 «игрок враг HN/UC/Shek/TG/Hive» у 8 пакетов торговцев | реплика торговца после смерти босса |
| последствия | 20 боссов банд: мародёры и бродяги в их биомах (40 отрядов, 158 спавнов) | отряд «KMM after …» в сейве |
| бары, найм | выжившие 16 боссов в барах UC, Shek, Tech Hunters, Free Traders; побитый боец банды просится в отряд (58 пакетов) | «KMM survivors of …»; бывший бандит в отряде |
| закон | ванильный обыск ворот у патрулей HN, UC, police, Shek при контрабанде; охотники за головами в 31 биоме | обыск патрулём на улице |
| цены | 18 цен в культурах holy, empire, shek, Western Hive | разная цена Bread/Steel Bars в HN и Shek |
| рабство | штурм Anti-Slavers на союзника Slave Traders | старт кампании в сейве |
| рейды | 14 копий «(full force)» для базы уровня >= 2 и населения >= 15, силы x2 | рейд «(full force)» |
| Р-мост | kmm_bridge.lua: 28 банд «слаба» по getFactionForce (их бродячие отряды не спавнятся, мародёры); рябь affectRelations союзникам x0.5 | «bridge weak …», «bridge ripple: …» |
Р-мост: ответ — хук ws_set, в памяти плагина, не в сейве; сессия 15:52: «ws bridge ok», «bridge force read ok» дважды.
Не сделано: голод по складу города (склад не читается); строки бой/рост, распорядок, путешествие, исследования — вне волн.

## Признаки для проверки (следующая сессия)
| что | признак |
|---|---|
| Gov, Diplo | debug.log: рамка кадра KMM_Gov ниже прошлой сессии; «decision … [rel…]», «DIPLO_WORLD town=…» |
| Дети, soul | новых персонажей запрещённых рас в сейве нет (CHARACTER_APPEARANCE race) |
| Аптечки, medic | у патрулей HN/UC аптечка; в сейве у новых патрульных medic >= 20 |
| Курс 19.11 | признаки строк таблицы выше; living в сейве появится после встречи с бандой или смерти босса |
| Видеопамять, вылет 13:26 | нет nvlddmkm 153 / DEVICE_HUNG; crash.txt без +0x35892F |

## Слои
| слой | статус |
|---|---|
| Сборка, плагин, атмосфера, Formations, заслонка загрузки, KMM_Vram; самопроверка Р-моста; волна 3 (Conductor, Traces, Stock молчат) | подтверждено |
| Волны 1–2 runtime_off, Diplo на ваниль, дети, аптечки, medic, шрифт, asset_fix, Курс 19.11 | установлено 19.11, признаков ещё нет |
| запрещённые расы soul | установлено 19.11 вечером |

Открыто: код выключенных модулей удаляется после сессии на волне 3 (порядок ARCH.md). FallDamage пишет ~19 тыс. строк в RE_Kenshi_log.
