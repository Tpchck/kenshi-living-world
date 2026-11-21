# MODULES — сборка как модули (21.11)

Данные: `docs/core/modules.json` (по моду: модуль, назначение, механика, риск, носители кода, эффективный вклад).
Источники: 721 сторонний мод в цепочке (641 из mods.cfg + 80 исходников KMM_Merged) + 3 кандидата (Reactive World и 2 патча)
= 724 строки карты; плюс 19 слоёв KMM_*.
Метод: паспорт каждого мода машинно (типы записей, новые/изменённые, пересечения), раскладка по модулям чтением паспортов,
эффективный вклад — проигрыш цепочки «ваниль → моды по порядку», запись засчитывается, только если меняет состояние;
владелец поля — последний, кто его изменил. Выводы перепроверены независимым пересчётом (свой код, правило игры из п.5).

## Итог
1. Данные известны полностью. Из 721 мода цепочки записи есть у 662, состояние меняют 660, в итоговом мире что-то
   владеют 657. Без итогового вклада: UPK No Swamp Distant Towns, Unleash the hair (ничего не меняют), Weaklings give XP
   (перезаписан), Wander Set Seed (все 30 стартов снимает KMM_Fix; всего KMM_Fix снимает 156 сторонних стартов из 84 модов),
   RemoveTestStart - UPPER (все 46 стартов снимает RemoveTestStart - LOWER), Sacred Trash player only (пустой .mod без файлов — убрать). Из 59 модов без записей 58 несут только файлы
   (dll, текстуры, меши, layout, leveldata).
2. Дубли по записям не найдены: проверенные пары добавляют своё (полей во владении в конце): Let's Talk / Talkative Kenshi /
   TK Clean Fix 560 / 37 560 / 5 484 (Clean Fix зависит от TK); Katanas CN / EN 4 510 / 268 (EN — только текст); Warrior Moon /
   LFW 1 608 / 2 739 (конфликт на 47 ванильных записях, не дубль); RecruitPrisoners / Tweaks 23 616 / 1 363; More Bountys /
   Bounties / Bounties Galore 72 / 88 / 24 239; Yet More Idle Animations / AGO / AGO BC 9 200 / 1 608 / 128.
   Дубли по файлам есть: 477 путей ресурсов поставляют несколько модов (для текстур побеждает последний в mods.cfg). Явно лишние:
   FSM и FSM (Little Edition) — один и тот же layout окна карты с разным размером, работает только один; Better Looking
   Crab Helm перекрыт MEGA - Item Integration Patch (свой Iron Clad Hat.mesh, грузится позже); +Fem остаётся: его запись mesh female
   доходит до итогового мира.
   Сняты 21.11 вместе с модами без вклада из п.1 (rules/excluded_mods.json).
3. Конфликты. Откатов к ванили (поздний мод возвращает ванильное значение поверх чужой правки) — 401–403, из них 46 — наши
   слои; плюс 2 929 удалений ссылок, добавленных другими модами. Сторонние откаты почти все намеренные (TK Clean Fix 195,
   Soulbody No Crater 26, Strangers and Freaks Fix 23, Cats Clothing Fixes 14). Не намеренные — от полных копий записей в MEGA
   Item Integration: Kaizo → MEGA 12 (жители Rebirth 10 → 12, снимаются спавны Iron Trail и цели ИИ Kaizo), Better Storage →
   MEGA (ванильные хранилища снова в исследованиях), Machine Oil → MEGA (цены деталей к ванили: Capacitor 2000 → 150).
   Сейв и стабильность не задевают, но отменяют геймплей модов — на разбор в слиянии. Отдельно: Forgotten Buildings
   перезаписывает 146 полей размещения UPK своими значениями (max slope 9999 → 45) — конфликт, не откат.
4. Код. 39 модов с DLL (RE_Kenshi), 2 с Lua: KenshiLua (библиотека) и Children of Kenshi. GrowthManager CK — единственный
   скрипт с воздействием: только персонажи отряда игрока (getAllPlayerCharacters), setRace и перезапись списка рас без охраны
   анимации. В отряде игрока (Horus mian, quicksave) детских рас нет, среди 1 567 персонажей платунов — тоже; скрипт ничего
   не делает. Выключатель при нужде — KenshiLua Script Manager.
5. Ошибки инструмента kmod.apply (сверено с kenshi_info.log 19.11: правило ниже предсказывает 54 из 54 предупреждений):
   а) флаг удаления записи в файлах — "REMOVED": True (1 921 запись), а apply проверяет "DELETED" (не встречается ни разу) —
   удалённые игрой записи для инструментов живы; тот же фильтр в merge_mods.py никогда не срабатывал;
   б) игра пропускает изменение несуществующего sid при change & 1 (1 и 3); change 0 и 2 создают запись (24 268 sid существуют
   только через change=2, предупреждений по ним нет, 505 из них в quicksave), а apply(strict) пропускал всё, кроме 0.
   Исправление передано рабочей сессии отдельным коммитом с отчётом, что меняется в потоках.

## Модули
| модуль | модов | записей | с механикой | dll/lua | high |
|---|---|---|---|---|---|
| econ.produce | 96 | 12274 | 19 | 0 | 3 |
| item.armour | 96 | 7249 | 4 | 0 | 5 |
| visual | 78 | 4316 | 6 | 1 | 2 |
| core.fix | 72 | 21721 | 16 | 0 | 9 |
| people | 57 | 39061 | 23 | 1 | 6 |
| fauna | 46 | 5897 | 11 | 1 | 3 |
| core.plugin | 34 | 195 | 33 | 32 | 7 |
| combat | 31 | 1472 | 20 | 0 | 1 |
| item.weapon | 30 | 1490 | 5 | 0 | 4 |
| faction.rework | 29 | 13824 | 20 | 0 | 6 |
| ui.qol | 25 | 3179 | 2 | 1 | 0 |
| item.misc | 23 | 1115 | 2 | 0 | 1 |
| ai | 18 | 1906 | 17 | 1 | 1 |
| start | 14 | 344 | 3 | 1 | 1 |
| econ.trade | 13 | 1675 | 10 | 1 | 4 |
| world.map | 13 | 2604 | 5 | 0 | 3 |
| world.react | 12 | 5921 | 12 | 0 | 3 |
| race | 11 | 2217 | 6 | 1 | 4 |
| faction.new | 10 | 7532 | 7 | 0 | 4 |
| translation | 8 | 3031 | 0 | 0 | 1 |
| research | 6 | 274 | 2 | 0 | 0 |
| other | 2 | 141 | 0 | 0 | 0 |

Носители: assets 347, data 270, assets+level 39, dll 30, level 28, assets+dll 5, assets+dll+level 3, assets+dll+lua 1, assets+level+lua 1.

## Механики по модулям (моды, где есть система, а не только контент; крупные первыми)
- world.react (12): Reactive World — расширение мировых состояний, кампаний и замен зданий; Side Quest — события мира и квесты, массовая правка NPC; Strategic Ambiguity — снятие проверок союзов в квестах и диалогах; AnnexFishmanIsland — состояние мира: захват острова и смена построек; Dangerous Hazards — Новые опасные погодные эффекты и сезоны; HungerWars — миграции и новые лагеря в мире; No raids for small bases — правка FACTION_CAMPAIGN: рейды, налоги, дань; gasraincustom — Опасная погода и отряды в Deadlands; Hiver Expansion Assault Sequence Fix — кампании и мировые состояния штурмов хайверов; Resort Island Liberation — состояние мира по смерти NPC; KS-DeadlandsVibeMerge — Связка погоды, отрядов и старта; [Restored Cut Content] Twisters of Fire — Новая погода в пустыне
- faction.rework (20): Kaizo — переписывает диалоги, отряды и поведение NPC по всему миру; Social lives (United Cities) ENG — налоги, союзы, титул дворянина, состояния мира; Social Lives (Holy Nation) ENG — новые диалоги, AI города, состояния мира; Hiver Expansion Alliances — диалоги и дружественные отношения; City Tax Collector — еженедельные налоги с игрока, AI сборщиков; Brotherhood of Flesh — Кампании и диалоги скинов; NPCs Equip Robot Limbs — раздача протезов NPC по шансам; Social lives (Hive) ENG — диалоги и состояния мира Улья; Hiver_Expansion — фракционные кампании и новые отряды хайва; Thrasher Sultan Seller — кампании, караваны, AI-пакеты, форпост; More Respect for Healing — отношения растут от лечения; NPCs Have Skeleton Repair Kits — раздача ремкомплектов NPC; …
- faction.new (7): Rusty Raiders FACTION — новая фракция с кампаниями, мировыми состояниями, ИИ-пакетам; Dark Hive — Новая раса, фракция, кампании; Guild of Surgeons — AI-пакеты и кампании гильдии; Leviathan Ronin (Reloaded) — кампании фракций, состояния мира; Oni — Новая раса, фракция, кампании; SimpleCannibalism — Система каннибализма; Skull Collectors — кампании налётов
- people (23): Talkative Kenshi — Динамические диалоги и AI-пакеты; RecruitPrisoners — вербовка через диалоги, кампания, правка рас и отрядов; LorrMoreConversations — Диалоги торговцев и мировые состояния; TK Clean Fix — Диалоги и AI-пакеты; Bounties Galore — кампании охоты, награды, торговля; ChildrenOfKenshi — Дети, рост, AI-пакеты, Lua; Escort Mission — Квесты сопровождения; hippity hoppity you're now my property — диалоги и мировые состояния; Companion Quest - Morse — Квест и фракция; RecruitPrisoners - Tweaks — пакеты диалогов вербовки для ванильных NPC; Let's Talk — Многократные диалоги; ThanksChumbo — вербовка через first aid/repair; …
- ai (17): Live Streets ENG — AI городского населения, отряды, диалоги; Travelling Civilians — Новые отряды и мировые состояния; Stop shouting at your allies — реакция стражи на союзников в закрытых зданиях; More Workmen — AI-пакеты работников и отряды; ExSlaverPlus — рабские восстания и механика вступления; NPCs Do Repairing — задачи ремонта роботов в AI NPC; Lively Bars — AI-пакет бармена и анимации на мебели; CAI Anti-Assassinate — реакции NPC на провал убийства, слова-подмены; CitizensRedux — жизнь горожан, ИИ-пакеты, отряды в городах; SCAR's Better ai for NPCes — новые AI-пакеты и задачи NPC; Market Stalls Pretend Work — AI-пакеты притворной работы; Working Slave Camp — AI-задачи сбора и переноса ресурсов; …
- econ.trade (10): The Central Imperial Bank English — банк и новые функции союзу с гильдией; Rent Hous in Your Town Mod — Аренда домов: события, AI-пакеты, DLL-рантайм; HiveTradePermit — разрешение торговли для хайверов; shoppingecon — Экономика покупок; Realistic Property Prices — цена недвижимости по фракциям; Twinblades Organ Economy — правила торговли органами; Faction Caravans — спавн караванов фракций; Trade While Disguised — дипстатус торговцам, убраны проверки врага; TradeWithThieves — снятие отказа торговли после воровства; Slave traders sell mined resources [EN] — торговцы ресурсами
- econ.produce (19): Better Storage System — Хранилища с уровнями вместимости, привязка к исследованиям; Buzzing — Цепочка пчеловодства с NPC и диалогами; Idle Stands — Постройки-позы для AI; More Sitting Animation — Новые постройки для сидения; Mud and Clay — Новый ресурс и дерево исследований; CMKillingTime — Новые постройки с анимациями; CBT Leisure Objects and Furniture — Игры как тренировка навыков; 2PN8CraftingReduxEVA — верстаки и исследования для брони EVA; Grazing — ресурс пастбищ через foliage, поведение голодных животных; Sensible Training — Переработка логики манекенов и тренировки навыков; 2PN8CraftingReduxVanilla — новая система верстаков и дерева исследований для брони; 2PN8WeaponSmithingCore — новые кузни и дерево исследований оружия; …
- combat (20): MVRobotic Limbs Extended — массовое расширение протезов и экипировки NPC; Money theft — кража денег бандитами; GROUNDED2 Combat Animations — Новые приёмы; MCA Battle Fury — Ребаланс боевых приёмов; More Combat Animation — Новые приёмы и анимации; Great Anims Mod — Новые приёмы; Radiant Robot Limbs — расширяет систему протезов; Great Anims_Rebalance — перераспределение боевых техник по оружию; DigCombatAnimation — Новые базовые приёмы; Ganondrf — Новый боевой приём; ORA attack animation — Новый боевой приём; MoreBeakAttacks — Новые приёмы животных; …
- fauna (11): Symbiosis — AI-пакеты и фракции животных, экосистема; HTDEnforcers — новая раса-животное с боевыми техниками, отрядами и диалогам; Lvely Gutter English Edition — вторжения Beak Things, мировые состояния; PAK_Unit — приручение, кампании и торговцы; More Dogs — кампании и AI для новых пород; KillerRobot — новая раса животных, кампании и мировые события; Sailback — караваны, культура торговли, кампании; Mist Ghouls — кампания набегов (SINGLE_DIPLOMATIC_ASSAULT) и AI; ChaosDaemonsStandalone — новые виды животных-врагов, старт с тремя демонами; Throes of Obedience — новая раса-животное с ИИ-пакетами и боевыми техниками; Goat is strong animal — Новые приёмы животных
- race (6): Radiant Ancient Hive — Новая раса и диалоги; OrcRaceReview — новая раса, город, кампания, DLL-кэш анимаций; 40K Necrons — новая раса с регенерацией; Robotics Limb Base Skeletons — Новые скелеты, правки отрядов и городов; Longer Creature Distance — Изменение дальности обзора рас; Young_Shek — Новая раса
- core.fix (16): Animation - Collection Pack — Патч совместимости: правит 8774 записей (броня, расы); MEGA - Item Integration Patch — интеграционный слой: хранилища, мировые состояния, кампании; Pathfinding - Collection Pack — поиск пути для рас; Unofficial Patches for Kenshi — Массовые фиксы кампаний, AI, городов; Kenshi_rewritten — Ребаланс зданий, исследований и предметов; CrunkTweakCompilation — Правки AI, кампаний и диалогов; MEGA - Armour and Weapon Integration Patch — доступность брони/оружия у торговцев; MEGA - Training Mods Patch — правила тренировки (мин/макс уровни); RemoveTestStart - LOWER — удаление тестовых стартов; Errorcode Player Dialogue — Диалоги для рекрутированных Errorcode; Hive_Princess_Edit — частота спавна принцесс; Holy Villages - Kaizo Patch — подгонка мировых состояний деревень под Kaizo; …
- core.plugin (33): Cat-Lon's Gun Framework — система пороха и перезарядки как основа для огнестрельных мо; Nitoryu — двуручный бой через плагин; BlackPowder — DLL с эффектами огнестрела, новый боеприпас; DarkHiveBirthing — рождение дронов Тёмной королевой (DLL); RadiantHiveBirthing — рождение дронов королевами (DLL); HarvestOrgans — плагин добавляет игровое действие сбора органов; It. Tickles. Me — хук плагина на stagger при мелком уроне; Vital-Sense — Плагин с DLL-хуками; StackSort — Плагин RE_Kenshi: сортировка стеков; Organize-the-Crafting-Stations — Плагин RE_Kenshi; Search bar — Плагин RE_Kenshi: поиск построек; Hidden-Faction-Relations — Плагин: показ скрытых отношений; …
- research (2): Hive Cybernetics — Киберимпланты; 2PN8RoboticsRedux — перебалансировка исследований протезов и цен
- start (3): Metro — новая фракция, старты, отряды, правки 7 производителей оружи; RemoveTestStart - UPPER — Правка списка стартов; QueenBirth — кнопка рождения дронов (DLL)
- world.map (5): Soulbody — переработка кратера, биомов, бродячие NPC; Towns Expansion — новые города, мировые состояния и смена зданий; Holy Villages — новые деревни Holy Nation с ИИ; Resort Island — состояния мира и кампании острова; Holy Mines — новые шахтёрские города с ИИ рабочих
- visual (6): FASTR — Переработка листвы и биомов; More Combat Stance MIA+ — Перезапись анимаций боевых стоек; MoodWeather — Правка 32 погод; ArmOfOkranClouds — Погода для биома без погоды; Dust — Плагин: подмена рендера; Terrain Fog Overhaul — Подмена fogfeatures.dat через RE_Kenshi
- item.armour (4): TEXT TEXTURE — фракции, кампании, мировые состояния, квест; Expanded Vanilla Armor — Новая броня раздаётся ванильным NPC и вендорам; OMO'S ARMOUR for the World — Раздача брони NPC по миру; cats clothing overhaul — меняет одежду отрядов, биомов и фракций
- item.weapon (5): Katanas and Firelock CN — новое оружие, турели, правки фракций и кампаний; Warrior Moon - Weapon Overhaul AIO — меняет баланс всего оружия и экипировки NPC; The Shoddy Firearm Mod — огнестрельная система, правка 21 RACE, новая фракция; Project Weapon Sharpening — статы ближнего оружия; Manageable Weapons Weight — вес всего оружия
- item.misc (2): Believer + Book Craft — Обучающие книги и учения через исследования; Sensible Nutrition — Ребаланс всей еды (питательность, цена, 4 уровня)
- ui.qol (2): Hats — меняет правило слотов головных уборов; KenshiRotate — поворот предметов в инвентаре (DLL)

## Слияние: что возможно и что делаем
- Физически слить в один .mod можно только чистые data-моды (267 с записями, из них 80 уже в KMM_Merged). Моды с файлами (452 из 721: dll,
  меши, текстуры, leveldata) остаются отдельными и активными: файлы ищутся по имени среди всех активных модов (последний в
  mods.cfg побеждает — подтверждено для текстур, tools/vram/shrink.py; для прочих типов файлов — допущение), а записи ссылаются на ./mods/<Мод>/… — 7 544 ссылки в свою папку и 4 963 в чужие.
  Сторонние моды мы не меняем и гигабайты не копируем.
  Рост KMM_Merged до остальных data-модов возможен той же проверкой эквивалентности, но выигрыша для мира не даёт — не приоритет.
- Сборка по модулям — логический слой, а не файлы: `rules/modules.json` (мод → модуль, владелец механики), генерируется из
  этой карты и правится руками. Сделано 21.11 (tools/build/modules.py): у каждого мода в mods.cfg и исходника KMM_Merged есть модуль, мод без модуля валит
  сборку (mods_cfg check); перекрытие ресурса по имени с другим содержимым — только из белого списка dup_ok (113 пар);
  откат к ванили между сторонними модами, действующий в итоговом мире, — только из rollback_ok (21 пара намеренных фиксов)
  или с возвратом поля владельцу в KMM_Fix (fix.json owner_restore: 31 поле под MEGA Item Integration) — verify_all. Дальше: на спорной записи механики (TOWN override,
  FACTION_CAMPAIGN, WORLD_EVENT_STATE, AI_PACKAGE, BIOME_GROUP) один владелец по правилу модуля, как сделано для Reactive World.
- Знание кода: моды с механикой (223) — читать по модулям глубоко (условия кампаний, world states, AI-пакеты, условия диалогов),
  итог — по файлу на модуль в docs/core/modules/. Контентные моды (~500) читать не нужно: их данные уже в карте.
- Порядок: world.react и faction.* (живой мир) → people и ai → econ.* → остальное.
