# LORE — старт Castaway

Канон начала игры. Только то, что есть в данных игры и сборки (независимая проверка лора по данным 26.11, сверка с данными 27.11);
всё прочее сюда не входит без такой проверки. Тон мира — docs/decisions/0006. Читать данные: `python -I -X utf8 tools/lore_read.py "Flats Lagoon"`
(карточки города и биома), `tools/world_ref.py q TEXT`.

## Коротко
Три примарха Астартес (Elite) в розыске у Объединённых Городов и Holy Nation на краю Flats Lagoon: тряпьё, по одной ржавой
железке, ни одного cat (плейтест 30.11). Награды крупные у всех троих (таблица ниже). Вокруг биом Flats Lagoon, где больше всего бродячих отрядов у Tech Hunters
(15,7 % веса спавнов биома), а не у Городов: в бродячих спавнах биома отрядов United Cities нет.
Это не история героя: трое без денег и с ценой на голове становятся варбандой или кормом для чужой. Астартес в мире люди,
но вызывают настороженность.

## Трое (rules/streams/fix.json survival_start, плейтест 29.11 и 30.11)
| Кто | В данных |
|---|---|
| Horus, главарь | ровный военачальник, награда 50 000 |
| Angron | сильнее в ближнем бою, награда 42 000 |
| Perturabo | осадный инженер: арбалеты, турели, инженерия, награда 36 000 |
Каждый навык 35-55, суммы братьев в пределах 5 % (stream-castaway.md). Денег 0. Награды выдаёт фракция по умолчанию — Объединённые Города (fcs.def).
Предыстории персонажей нет: в данных только навыки и награды.

## Где они (данные сборки)
- С 30.11 (вечер, слово владельца: не город и не рядом, добраться до цивилизации — первый вызов): открытая равнина посреди
  Stobe's Gamble (64742, 74758). Ближайшее: пустой склад Old Empire в Sniper Valley 10,1 км, Expedition 5 (Tech Hunters)
  16,6 км, Spring (Anti-Slavers) и Skinhouse HQ (Skin Bandits) 17,6 км.
- Регион: хозяева Empire Criminals и Skull Collectors; бродят стаи Land Bat (16 %), синие гориллы, разведчики Southern Hive,
  Thrall Masters, наёмники Tech Hunters, пауки; гнёзда Beak Things и кислотных ос.
- До 30.11 старт был у Flats Lagoon (19462, 47373); описание того места и лагеря ниже — история.

## Прежний старт у Flats Lagoon (до 30.11)
- Точка (19462, 47373), биом Flats Lagoon, 500 м к востоку от города Flats Lagoon — столицы Tech Hunters. Внутри биома это
  единственный город.
- В Flats Lagoon, жители: полицейский участок Mercenary Police Station (Towns Expansion; в шаблоне фракция не задана) и
  Police Station Tower (ванильный шаблон, фракция United Cities: Police Chief и Samurai Police 4–8), банк Free Traders (Free bank),
  лавки и жители Free Traders, Machinists и Tech Hunters, ворота (adventurer gate guards и наш отряд Hunter Gate Mercenaries, Tech Hunters),
  Cyber Punks (раздел ниже).
- В Flats Lagoon, бар: отряд UC (United Cities Pacifier), скупщик краденого (Thief Group, Shinobi Thieves), охотники за головами
  (Jon and Jecht, Bounty Hunters), Cyber Punks Caravan, отряды Desert Divers, Shem, Swampers, Blackshifters, Stone Rats, Grayflayers.
- Ближайшие города: Mourn (Tech Hunters, 19 км). Ближайшие места Объединённых Городов — от 35 км (Farm Ruin, регион Burning Forest).
  Ближайшие места The Holy Nation — от 59,6 км (Tiny Settlement, регион Border Zone).
- Кто бродит в биоме (бродячие отряды, сумма весов 102): чаще всех охотники за головами (вес 5); ещё Tech Hunters (Roaming Mercs,
  Drifter, Animal Sales), Black Dog, гориллы, бандиты и потерянные ульев (Western и Southern Hive), беглые рабы Империи,
  кочевники, Shem Caravan, Wandering Shek, Starving Bandits (четыре отряда: остатки банд Big Al, Big Fang, Ears и
  Marauders in Black Dog's land). С Black Dog, Gorilla Bandits, Starving Bandits и Dust Bandits Tech Hunters в вражде
  (отношение −50 и ниже).
- Dust Bandits — ванильные, в соседнем биоме Shem, от 11 км; к старту ничем не привязаны.

## Лагерь Holy Nation в биоме
- Среди гнёзд биома (`nests`, вес): Holy War Camp (flotsam) 100 (фракция The Holy Nation, мод Bandit Variety), две Nest of Beak Things
  100 (Gutters), Fell Hyena Den 50, River Raptor Nest 20. Лагерь Holy Nation стоит по весу наравне с двумя гнёздами Gutters,
  при том что ближайшее место Holy Nation — в 59,6 км.
- Лагерь в данных: тип 0, население гнезда 30, лагерная обстановка (Camp Bed, Campfire, Stool, Training Dummy, Mounted Crossbow).
  Кочующий отряд Holy Army force camp: High Paladin во главе, Paladin 10–14, Holy Marksman 4–6, Holy Chosen 10–12; пакеты поведения
  At home nest, hostile occupy town, passing town assault then occupy, Starver Patrol aggressive.
- Вес лагеря не режется перекосом спавна (в имени «war camp», rules/streams/relics.json `spawn_skew`, skip_name_rx).

## Cyber Punks (Towns Expansion)
- В данных они живут только в двух городах Tech Hunters: Flats Lagoon и World's Ruin (Arm of Okran). Собственного города у фракции
  нет; в дирижёре (rules/conductor_world.json) она не участвует.
- Резидентов Flats Lagoon у Cyber Punks четыре: Cyber Punks Bookshop (карты, чертежи, записки Tech Hunters, охрана Cyborg Jonin 3 и
  два Security Spider II), Cyber Punks Robotics shop (лавка конечностей Robotics limb vendor (best), ремкомплекты, Hi tech junk;
  охрана Cyborg Jonin 3), Cyber Punks Outpost (материалы, Hi tech junk, ферма; Cyborg Jonin и два Cyborg), Flats Cyber Punks Lab
  (здание Ancient Lab; до 10 Cyborg Jonin и 10 Cyborg, четыре Security Spider II, книги и записки). В баре — Cyber Punks Caravan
  (вожак Quake, Cyborg 5 и Cyborg Jonin 5, четыре Pack Bull; ходит от города к городу и сидит в баре; торгует конечностями и топливом).
- Cyborg Jonin и Cyborg — расы ульев (дроны и принцы, Western и South Hive), Shek, Greenlander, Scorchlander.
- Фракция: союзники Free Traders, Machinists, Tech Hunters; враги Daemons, Flayer Cult, Lost Chaos Space Marines, Midnight Lord,
  Rogue Constructs, World Devourers; против рабства, лечит чужаков, наград не выдаёт; законы United Cities.
- Рынок тел рядом со стартом: лавка Cyber Punks, их караван, а в банке Free Traders — KMM Limb shop traders (rules/streams/cyber.json).
  Цена верхней конечности ограничена 45 000 cats; стартового кошелька нет, конечность надо заработать или добыть.

## Реликты рядом (данные сборки)
- В самом биоме Flats Lagoon реликтовых отрядов в бродячих спавнах нет.
- В соседних: Stobe's Gamble (6,5 км до границы биома; Death Korps Remnant Patrol, вес 2 из 620), Venge (11,7 км; вес 1 из 108),
  Bonefields (13,2 км; Greenskin Warband, вес 2 из 288).
- Экспедиции (rules/streams/relics.json `expeditions`): Tech Hunter Deep Expedition ходит в Venge, Imperial Relic Detachment — в Venge
  и Stobe's Gamble.
- Ближайшие руины Ancient Ruins: Ruined Control Tower (Venge, 35 км), Crumbling Labs (Stobe's Gamble, 40 км).

## Первые соперники (уже в мире, ванильные рычаги)
- Охотники за головами: награда за главаря делает отряд целью (самый частый бродячий отряд биома; T-003, Outlaws).
- Остальное приходит само: бродячие отряды биома и соседей, звери гнёзд, лагерь Holy Nation.

## Дуга игрока (направление, не сценарий)
1. Берег. Выжить и не потерять людей.
2. Варбанда. Деньги превращаются в снаряжение, наёмников и укрытие; у банды появляется имя и враги, которые его помнят (P4).
3. Сила или долг. Награда растёт или гасится; соперники возвращаются сильнее.
4. Дальние зоны. Реликты и чужая техника лежат там, куда сильные ходят отрядами (concept, правило 6).
Мир не ждёт: пока банда растёт, другие варбанды делят те же земли (P1).

## Снято 26.11 (опоры в данных не было)
Баржа, перевозка каторжников, шторм, магистрат и сундук магистрата, охрана, ушедшая пешком, обломки баржи, реплики о них
по всему миру; гнездо, рейд и лагерь Dust Bandits и соперники в баре The Hub (остались от старта в The Hub 21.11).
«Полиция Объединённых Городов в Flats Lagoon» как погоня за беглыми: связи со стартом в данных нет. Сам резидент
Police Station Tower фракции UC в городе есть (см. выше), но это ванильный шаблон участка, а не отряд за беглыми.
