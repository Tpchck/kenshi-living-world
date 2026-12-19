# LORE - the Castaway start

Canon of the beginning of the game. Only what is in the game and build data (independent lore check against data 26.11, cross-check against data 27.11); nothing else enters without such a check. World tone: docs/decisions/0006. Read the data: `python -I -X utf8 tools/lore_read.py "Flats Lagoon"` (town and biome cards), `tools/world_ref.py q TEXT`.

## In short
Three Astartes (Elite) primarchs wanted by the United Cities and the Holy Nation, rags, one rusty piece of iron each, not a single cat (playtest 30.11). The bounties on all three are large (table below). They start on open plain in the middle of Stobe's Gamble (64742, 74758), far from any town: reaching civilisation is the first challenge.
It is not a hero's story: three men without money and with a price on their heads become a warband or fodder for someone else's. Astartes in the world are people but cause wariness.

## The three (rules/streams/fix.json survival_start, playtest 29.11 and 30.11)
| Who | In the data |
|---|---|
| Horus, leader | an even warlord, bounty 50 000 |
| Angron | stronger in melee, bounty 42 000 |
| Perturabo | siege engineer: crossbows, turrets, engineering, bounty 36 000 |
Every skill 35-55, the brothers' sums within 5 % (stream-castaway.md). Money 0. The bounties are issued by the default faction, the United Cities (fcs.def). There is no backstory of the characters: the data holds only skills and bounties.

## Where they are (build data)
- Since 30.11 (evening, owner's word: not in a town and not near one, reaching civilisation is the first challenge): open plain in the middle of Stobe's Gamble (64742, 74758). Nearest: an empty Old Empire storehouse in Sniper Valley 10.1 km, Expedition 5 (Tech Hunters) 16.6 km, Spring (Anti-Slavers) and Skinhouse HQ (Skin Bandits) 17.6 km.
- Region: owners Empire Criminals and Skull Collectors; roaming packs of Land Bat (16 %), blue gorillas, Southern Hive scouts, Thrall Masters, Tech Hunter mercenaries, spiders; nests of Beak Things and acid wasps.
- Before 30.11 the start was at Flats Lagoon (19462, 47373); the description of that place and camp below is history.

## Historical note: the former start at Flats Lagoon (before 30.11)
The sections below describe the old pre-30.11 start at (19462, 47373) in Flats Lagoon; they are kept as reference for that town's factions and residents, not as the current Castaway spawn.
- The point (19462, 47373), biome Flats Lagoon, 500 m east of the town Flats Lagoon, capital of Tech Hunters. It is the only town in the biome.
- Flats Lagoon, residents: the police station Mercenary Police Station (Towns Expansion; no faction in the template) and Police Station Tower (vanilla template, faction United Cities: Police Chief and Samurai Police 4-8), the Free Traders bank (Free bank), shops and residents of Free Traders, Machinists and Tech Hunters, the gate (adventurer gate guards and our squad Hunter Gate Mercenaries, Tech Hunters), Cyber Punks (section below).
- Flats Lagoon, bar: a UC squad (United Cities Pacifier), a fence (Thief Group, Shinobi Thieves), bounty hunters (Jon and Jecht, Bounty Hunters), Cyber Punks Caravan, squads of Desert Divers, Shem, Swampers, Blackshifters, Stone Rats, Grayflayers.
- Nearest towns: Mourn (Tech Hunters, 19 km). The nearest United Cities places are from 35 km (Farm Ruin, region Burning Forest). The nearest Holy Nation places are from 59.6 km (Tiny Settlement, region Border Zone).
- Who roams the biome (roaming squads, weight sum 102): bounty hunters most often (weight 5); also Tech Hunters (Roaming Mercs, Drifter, Animal Sales), Black Dog, gorillas, bandits and lost hivers (Western and Southern Hive), fugitive Empire slaves, nomads, Shem Caravan, Wandering Shek, Starving Bandits (four squads; in base lore their land is the edge of the Holy Nation, here they are this build's placement). Tech Hunters are at enmity (relation -50 and below) with Black Dog, Gorilla Bandits, Starving Bandits and Dust Bandits.
- Dust Bandits are vanilla, in the neighbouring biome Shem, from 11 km; not tied to the start in any way.

## The Holy Nation camp in the biome
- Among the biome's nests (`nests`, weight): Holy War Camp (flotsam) 100 (faction The Holy Nation, mod Bandit Variety), two Nest of Beak Things 100 (Gutters), Fell Hyena Den 50, River Raptor Nest 20. By weight the Holy Nation camp stands level with the two Gutters nests, although the nearest Holy Nation place is 59.6 km away.
- The camp in the data: type 0, nest population 30, camp furnishing (Camp Bed, Campfire, Stool, Training Dummy, Mounted Crossbow). The roaming squad Holy Army force camp: High Paladin as leader, Paladin 10-14, Holy Marksman 4-6, Holy Chosen 10-12; behaviour packages At home nest, hostile occupy town, passing town assault then occupy, Starver Patrol aggressive.
- The camp's weight is not cut by the spawn skew ("war camp" in the name, rules/streams/relics.json `spawn_skew`, skip_name_rx).

## Cyber Punks (Towns Expansion)
- In the data they live only in two Tech Hunters towns: Flats Lagoon and World's Ruin (Arm of Okran). The faction has no town of its own.
- Cyber Punks residents of Flats Lagoon are four: Cyber Punks Bookshop (maps, blueprints, Tech Hunters notes, guards Cyborg Jonin 3 and two Security Spider II), Cyber Punks Robotics shop (limb shop Robotics limb vendor (best), repair kits, Hi tech junk; guard Cyborg Jonin 3), Cyber Punks Outpost (materials, Hi tech junk, a farm; Cyborg Jonin and two Cyborg), Flats Cyber Punks Lab (an Ancient Lab building; up to 10 Cyborg Jonin and 10 Cyborg, four Security Spider II, books and notes). In the bar - Cyber Punks Caravan (leader Quake, Cyborg 5 and Cyborg Jonin 5, four Pack Bull; walks from town to town and sits in a bar; trades limbs and fuel).
- Cyborg Jonin and Cyborg are hive races (drones and princes, Western and South Hive), Shek, Greenlander, Scorchlander.
- The faction: allies Free Traders, Machinists, Tech Hunters; enemies Daemons, Flayer Cult, Lost Chaos Space Marines, Midnight Lord, Rogue Constructs, World Devourers; against slavery, heals strangers, issues no bounties; United Cities laws.
- A market of bodies near the start: the Cyber Punks shop, their caravan, and in the Free Traders bank the KMM Limb shop traders (rules/streams/cyber.json). The price of an upper limb is capped at 45 000 cats; there is no starting purse, a limb has to be earned or taken.

## Relics nearby (build data)
- In the Flats Lagoon biome itself there are no relic squads in the roaming spawns.
- In the neighbours: Stobe's Gamble (6.5 km to the biome border; Death Korps Remnant Patrol, weight 2 of 620), Venge (11.7 km; weight 1 of 108), Bonefields (13.2 km; Greenskin Warband, weight 2 of 288).
- Expeditions (rules/streams/relics.json `expeditions`): Tech Hunter Deep Expedition walks to Venge, Imperial Relic Detachment to Venge and Stobe's Gamble.
- The nearest Ancient Ruins: Ruined Control Tower (Venge, 35 km), Crumbling Labs (Stobe's Gamble, 40 km).

## First rivals (already in the world, vanilla levers)
- Bounty hunters: a bounty on the leader makes the squad a target (the most frequent roaming squad of the biome; T-003, Outlaws).
- The rest comes by itself: roaming squads of the biome and its neighbours, nest beasts, the Holy Nation camp.

## The player's arc (a direction, not a script)
1. Shore. Survive and keep your people.
2. Warband. Money turns into gear, mercenaries and shelter; the band gets a name and enemies who remember it (P4).
3. Strength or debt. The bounty grows or is paid off; rivals return stronger.
4. Far zones. Relics and foreign technology lie where the strong go in squads (concept, rule 6).
The world does not wait: while the band grows, other warbands share the same lands (P1).

## Removed 26.11 (no support in data)
The barge, the convict transport, the storm, the magistrate and his chest, the guard that left on foot, the barge wreckage, lines about them across the world; the Dust Bandits nest, raid and camp and the rivals in the bar of The Hub (left over from the start in The Hub of 21.11). "United Cities police in Flats Lagoon" as a chase of fugitives: no link to the start in the data. The resident Police Station Tower of faction UC is in the town (see above), but it is a vanilla station template, not a squad after fugitives.
