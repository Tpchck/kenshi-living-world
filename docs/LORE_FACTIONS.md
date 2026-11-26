# LORE_FACTIONS — кто есть кто в мире сборки

> Снимок, не канон и не справочник фактов: числа, составы и регионы ниже сняты 16-17.11 и устарели (проверка 26.11 нашла
> расхождения почти в каждом разделе). Текущие факты мира — `python -I -X utf8 tools/world_ref.py q TEXT` (data/world_ref.json,
> пишется каждой сборкой). Канон — LORE.md. Файл оставлен для истории.

Дополнение к LORE.md. Данные сняты с итоговой цепочки модов (tools/gear_reach.py: отряды, которые мир реально спавнит;
города только стоящие на карте). Регионы названы по спавнам и гнёздам из данных; где у города в данных нет региона, он не
указан. Пометка «(толк.)» — интерпретация, в данных её нет. Тексты голосов: rules/lore/diplo_lore.json и
rules/lore/faction_voices.json.

## Державы
- The Holy Nation. Вера и закон, 81 поставленный город; спавны в Okran's Valley, Okran's Pride, Okran's Gulf, Skinner's Roam,
  Bast, Border Zone, Arm of Okran, Floodlands. Хочет чистоты: реликты и их носителей считает нечистыми (толк. из вера/закон
  в данных и голосов Phoenix, Seta, Valtena). К пришлым враждебна, Inquisition Purge идёт в Obedience, Floodlands, Deadlands,
  Iron Valleys. Ветви: Holy Nation Outlaws (раскол; 17 отрядов, города The Hub, Skyscrap, спавны по всем Okran), Cult of
  Fluorite, Missionaries, Preacher Cult (ересь), Rebel Farmers и Rebel Swordsmen (мятеж против цепей и закона).
- United Cities. Торговля и стража, 78 городов; спавны The Great Desert, Bast, Heng, Stormgap Coast, The Eye, Skimsands.
  Хочет руды и порядка, реликты покупает для показа. Imperial Relic Detachment (при живом Tengu) идёт в Venge, The Black
  Desert, Sonorous Dark, Stobe's Gamble. Ветви: Empire Criminals, Final Enforcers, Death Watch-патруль (в данных
  отрядов Death Watch в мире нет), United Heroes League.
- Shek Kingdom. Сила, 44 города; спавны Stenn Desert, Spider Plains, Border Zone, Okran's Gulf. Реликт для них клинок,
  который умирает. Shek Trial Band идёт в Arach, Spider Plains, The Crater. Ветвь: Berserkers (клан-берсерки: Berserker
  Village, Spider Plains, Stenn Desert, Cannibal Plains).

## Торговцы и знание
- Traders Guild. Руда и деньги, 10 поставленных городов-узлов (Trader's Edge, Resort Island, Bast override); спавны Stenn
  Desert, The Hook, The Great Desert, Heng, Stormgap Coast, Grey Desert. Ветви: Guild of Surgeons, Adventurers Guild,
  Imperial Bank, Sultans Wares, Gunsmiths (Iron Hearth, Dreg Gunworks), Drug Peddlers, Iron Company. Free Traders,
  Mercenary Guild (лагерь Watcher's Rim; голоса нет, см. дыру 2) и Slave Traders (43 города: Slave Farm, Port North, Slave Markets) живут рядом
  с гильдией и державами; реликты для них товар.
- Tech Hunters. Знание, 20 городов (Flats Lagoon, Mourn, World's End, Waystation, Expedition 4/5); спавны в 9+ регионах
  (Cannibal Plains, The Great Desert, Heng, Iron Valleys, The Eye, The Outlands, Floodlands). Первыми идут в руины, первыми
  понимают, что нашли. Tech Hunter Deep Expedition ходит в Ashlands, Deadlands, The Black Desert, Sonorous Dark и далее.
  Связь с пришлыми: Tech Hunters +30 к Astartes survivors (ASTARTES.md).
- Anti-Slavers (The Free City, Spring, Resort Island; спавны Heng, The Great Desert, Stormgap Coast). Против рабства; для них
  реликты ничего не меняют (толк.). Drifters, Nomads, Empire Peasants, Vagrants: бродяги и поселенцы без державы,
  выживают (Drifters спавн в 8+ регионах, Nomads Dreg, Border Zone, Shem, Flats Lagoon, Sinkuun).

## Машины
- Skeletons (Black Desert City, Burn's Tower, Drowned Ruins, Scraphouse; Iron Valleys, Floodlands, Deadlands). Помнят старый
  мир, от износа реликтов не зависят (STORY.md). Ветви: Old Machines, Nomadic Skeletons, Skeleton Sultans.
- Skeleton Legion (Sniper Tower, Barrier Tower; спавны Ashlands 18, Sonorous Dark 4): машины возле орденов Space Wolves.
- Second Empire (24 места: Archive Town, Lost Library, Lost Armoury и др.; спавн Ashlands). Хранители знаний прошлой империи
  (толк. из названий). Cyber Punks (World's Ruin) и Ancient Ruins (Lab Ruin, Ancient Tech Lab; Deadlands, Iron Valleys):
  ветви с носителем-легатом General Screamer.

## Ульи
- Western Hive (Hive Village, Western Hive; спавны The Great Desert, Dreg, Flats Lagoon, Vain, Stenn Desert) и Southern Hive
  (13 мест: Southern Hive, Skinhouse, Catun override; Bonefields, Stobe's Gamble, Vain, The Hook, Royal Valley). Примитив:
  выживают и обходят сильных. Ветви: Dark Hive, Red Hive, Crystal Hive (Soulbodies, The Crater, Shun), Hiver_Expansion.

## Болота и острова
- Swampers (Mud Town, Swamp Village, Shark) и банды болот: Blackshifters, Stone Rats, Grayflayers, Twinblades, Hounds (по 6-8
  отрядов; The Swamp). Свои, держатся за воду и укрытия. Реликты редкость и чужая беда (толк.).
- Fishmen (Fish Isle, Island Lab, Gurgler Nest; The Hook, The Pits, Fishman Island, Cheaters Run). Fogmen (29 мест: Fog
  Deathyard, Tower of Fog, Deadhive Overrun; Fog Islands, Okran's Gulf, Dreg). Дикари воды и тумана.

## Банды и разбойники
- Dust Bandits (Dust Bandit Camp: desert, Shem, Okran's Pride; Border Zone, Skinner's Roam, Bonefields). Грабят караваны. Ветви:
  Rusty Raiders, Steel Raiders, Sysus Bandits, Dust Raiders/Lords/Reapers, The Fallen Gang (The Hub; Ludin).
- Black Dragon Ninjas (Tower Of Ninjas, Black Dragon Camp: Shem, Border Zone, Okran's Valley) и ронины: Levi Ronin, Oni
  (Perdition, Tower of Trial; Deadlands, Stobe's Gamble, Okran's Valley), Sand ninjas (Cactus Den; The Desert, Akakus,
  The Great Desert, Heng), Flotsam Ninjas (Flotsam Village, 19 мест; Rebirth, Okran's Valley), Reavers (Reaver Camp, Ark).
- Старые и новые мелкие банды: Yabuta Outlaws (Fort Yabuta, Stoat; The Hook, Heng, Bast, Sinkuun), Manhunters (Manhunter
  Base; Okran's Gulf, Okran's Valley), Black Dog (Black Dog HQ; Stormgap Coast, The Outlands, Flats Lagoon, Grey Desert),
  Sailback Poachers (Poacher Camp, Iron Valleys; Heng), Bounty Hunters (Watcher's Rim; The Great Desert, Heng), Starving
  Bandits (Shem; Skinner's Roam, Okran's Pride), Shrieking Bandits (без городов; The Shrieking Forest, Cannibal Plains,
  Purple Sands). Отношения к реликтам у всех торговые: хороший товар, плохо чинится.

## Дикари и людоеды
- Cannibals (32 места: Cannibal Village, Butcher's Lair, Adidan's Tower; Purple Sands, Berserker Country, Northern Coast,
  Cannibal Plains, Hidden Forest, Darkfinger). Ветви-кланы: Blood Butcher, Charred Skull, Gnawed Bone, Skull Collectors,
  Hollow Feast. Выживание на равнинах. Пришлых едят и обдирают (толк.).
- Звери и монстры вне модели мира: Gutters (14 отрядов), Tyrants (12), Soulbodies (8), Crystal Enemys (8), Wildlife.
  Лора у них нет и не нужна.

## Пришлые
Данные подтверждают: спавнятся Imperial Expedition Remnants (2 отряда: Ashlands, Deadlands, Stobe's Gamble, The Black Desert,
Venge, Sonorous Dark), три ордена (Ultramarines: Cheaters Run; Space Wolves: Ashlands, Sonorous Dark; Dark Angels:
Deadlands, The Black Desert), Black Templars (Venge, 3 отряда), Astartes survivors (7 отрядов в барах), Midnight Lord и
World Devourer War Gang (по 1 отряду на регион: Ashlands, Deadlands, The Crater, The Eye и др.; Human Research Institute,
Blood Skull Altar), Lost Chaos Space Marines (The Collector's Nest), Greenskins (Gork's Throne; Skinner's Roam, Stenn Desert,
Spider Plains, Bonefields), Sora (Tomb of the Dead, Sonorous Dark; 4 отряда), Daemons (Fog Islands, Raptor Island, Howler Maze).
- Цели: орден охотится на Хаос или ксеносов, Хаос растёт, некроны стерегут гробницу. Державы с орденами в прохладе, не во
  вражде; Tech Hunters с ними дружат. Для самих пришлых реликты не товар, а собственное снаряжение, которое изнашивается.
- Осколки без отрядов в мире: Death Watch, Grey Knight, The Lost Black Sanctuary, Lost Warrior (лагеря убраны, спавнов нет),
  Man-eating shark (городов два, отрядов нет). Death Korps в данных нет совсем (в LORE.md упомянуты ошибочно).

## Ключ к сути (толк.)
Каждая модовая фракция либо ветвь ванильной (ересь, клан, гильдия, банда одной пустыни), либо осколок чужой войны.
Первая рассказывает о цене руды, хлеба и безопасности, вторая о том, что снаряжение умирает.

## Остающиеся дыры (текстом не закрыть)
1. Голоса вешает поток diplo (voices_build, в сборке с 17.11, в игре не подтверждено). Как движок выбирает между
   несколькими разговорами при обращении, не проверено: голос может уступать родному разговору персонажа.
2. Free Traders: лидеры только торговцы (Caravan trader boss) или общий Empire Noble; голоса нет.
   Mercenary Guild: капитаны нанимают отряды; голос им не вешается, чтобы не спорить с ванильным наймом.
3. Black Dragon Ninjas, Skin Bandits, Gutters, Tyrants: нет ни именного, ни безопасного generic-лидера (общий Black Dragon
   Jonin делит отряды с торговыми). Лора у зверей отсутствует.
4. Death Watch, Grey Knight, Lost Black Sanctuary, Lost Warrior живут только в данных мода: мир их не спавнит, лора им не нужна,
   пока нет отрядов.
5. Death Korps (LORE.md) в данных нет; Man-eating shark и Imperial Lords/Imperial Bank схожи по имени с империумом,
   но к нему не относятся.
6. Двойники по имени: The Holy Nation, Holy Nation Outlaws, Outlaw, Gutters, Second Empire, Old Machines, Drifters,
   White Wolves, Gunsmiths по два FACTION с одним названием; голос привязывается к отряду, а не к имени.
7. Города без региона в данных (большинство ванильных): привязка к карте идёт по названию города, регион в данных не хранится.
8. Подтверждения в игре у голосов нет; фазы сюжета в голосах намеренно не названы.

## Цели фракций и роль городов (механика дирижёра, GOALS, 2026-11-13)
Принцип: каждая сознательная фракция (архетип из потока behavior: state, trader, bandit, savage, religion, robot, imperium, chaos, xeno, settler; монстры и животные не участвуют) — участник дирижёра и держит ЦЕЛЬ, которую реально преследует. Приказов NPC в KenshiLua нет, поэтому цель работает через уже существующие механизмы: смещает utility действий, двигает склады и население, порождает события шины (а Traces показывает их рядом с игроком).
- **Безгородские участники** (28 фракций, `townless` в rules/conductor_world.json): бандиты и дикари без поселений (Cannibals, Fogmen, Fishmen, три племени, Gutters, Bar Thugs), странники и поселенцы (Vagrants, Poachers, Desert Divers, Catun, Clownsteaders), торговцы (Sultans Wares, Imperial Bank, лавка плащей), Police, Second Empire (и Exile), Missionaries, роботы (Old Machines, Skeleton Legion, Nomadic Skeletons), реликтовые WH (Death Watch, Grey Knight, Lost Black Sanctuary, Lost Warrior), Daemons. Лагерь: бандиты/дикари/роботы/Хаос/ксено/империум — руина или точка интереса (TOWN типа 4/9, не ближе 9000 к городам); остальные — рядом с городом фракции, к которой лучше относятся. Лагерь кормит своих (`camp_income`), сила не падает ниже `camp_floor`·старта: бездомные не вымирают, но рейды ранят их.
- **Цели по архетипам** (выбор по состоянию мира; живёт ≤100 дней; progress от действий и собственных шагов): бандиты — `loot_roads` (засады на караваны), `racket`, `seize_camp`; дикари — `hunt_travelers`, `defend_lands`; торговцы — `trade_route` (реальный перевоз излишка между оплотами, приоритет — оплот в опасности или с нехваткой еды); религии — `pilgrimage` (в дружественный оплот), `crusade`, `convert`; settler — `found` (основание поселения в руинах: до 3, даёт доход) и `grow`; state — `patrol` (гасит опасность у оплота), `grow`; роботы/империум/Хаос/ксено — `scavenge`, `hunt`, `spread`. Для всех: `survive` при слабости/голоде, `revenge` при свежей обиде. Модификаторы: голод и нужда толкают к грабежу, слабость — к выживанию, акты сюжета (`famine` — грабёж, `night` — паломничества и Хаос, `scramble` — руины, `quiet` — рост и торговля).
- **Роль оплота** (43 города сильных фракций, `town_info.sh`): безопасность + рынок + убежище. Опасность вокруг оплота (`S.danger`: рейды, засады, культы и прорывы Хаоса, голод; фон от акта сюжета) → (1) беженцы из ближайших владений уходят за стены (население и склад растут; Traces — колонны беженцев), (2) караваны торговцев идут именно туда, (3) владелец нанимает охрану за богатство (Traces — гарнизон), (4) бандиты и дикари делят цель на «щит» (число оплотов цели): сильных обходят, слабых без оплотов бьют охотнее. Держава с городами смягчает влияние цели (`city_bias_mult`).
- **Нагрузка**: тик мира разбит на именованные фазы (`WS`), в игре они выполняются по времени (≈0.4 мс за вызов, минимум одна фаза), очередь целей/оплотов — порциями по 14 записей за вызов (образец — day_chunk склада). Все блоки под pcall и самоотключаются.

## Ветви фракций (LORE, 2026-11-13)
Принцип: модовая фракция — не «новая сущность», а ветвь/орден/клан ванильной по архетипу и региону; связь работает через уже существующие механики (отношения матрицей behavior, общие города/торговые списки, ветка диалога «What is the word on the world?» у уникальных). Аудит: `tools\lore_audit.py` → `data\lore_audit.json` (618 уникальных, 198 ванильных; 225 фракций в отрядах/городах).
| Родитель | Ветви (мод) | Почему |
|---|---|---|
| The Holy Nation | Cult of Fluorite, Missionaries, Preacher Cult (ересь/странствующая вера); Holy Nation Outlaws (раскол) | вера и закон; реликты «нечисты» |
| Traders Guild | Guild of Surgeons, Adventurers Guild, Imperial Bank, Sultans Wares, Gunsmiths, Drug Peddlers, Iron Company | богатство и руда; общий рынок |
| Dust Bandits | Rusty Raiders, Steel Raiders, Sysus Bandits, Dust Raiders/Lords/Reapers, Fallen Gang | пустынные банды, грабят караваны |
| Cannibals | Blood Butcher, Charred Skull, Gnawed Bone, Skull Collectors, Hollow Feast, Lone Berserker | племена-кланы равнин |
| Western / Southern Hive | Dark Hive, Red Hive (Western); хивер-экспансия Hiver_Expansion (по сторонам) | ульи, «примитив» |
| Skeleton Legion / Скелеты | Old Machines, Nomadic Skeletons, Skeleton Sultans, Floodlands Skeletons, Cyber Punks, Second Empire (Вторая Империя) | не зависят от износа реликтов |
| United Cities | Empire Criminals, Final Enforcers, Death Watch (патруль) | закон городов и его изгои |
| Black Dragon Ninjas | Levi Ronin, Oni, Lost Oni, ронины Kaizo (Inaba/Nagata/Sanda/Tengu/Yoshinaga Ronin) | самураи/ниндзя без господина |
| Пришлые (реликтовые) | WH: Black Sanctuary, Grey Knight, Astartes survivors, Lost Warrior (империум); Midnight Lord, Lost Chaos, World Devourer, Daemons (Хаос); Sora/Greenskins (ксено) | упали сюда из чужих войн; их снаряжение изнашивается |
Реализация в диалогах: ветка «What is the word on the world?» (rules\lore\diplo_lore.json, поток diplo): 86 уникальных с 3 репликами (о месте в хронике и о реликтах/ветви) — шанс 35%, без печати посланника; торговые разговоры не перекрываются. Предложения другим потокам: behavior (точечные exceptions родитель↔ветвь: Rusty/Steel Raiders↔Dust Bandits +60, Guild of Surgeons/Adventurers Guild↔Traders Guild +50, Cult of Fluorite↔Holy Nation −30, Old Machines/Skeleton Sultans↔Skeleton Legion +70), economy (общий vendor-список гильдии для Guild of Surgeons/Adventurers Guild/Imperial Bank).
