# Check of ref/factions-world.md and ref/places-creatures.md against the game data

Read-only check, 28.11. Method: the four vanilla data files (gamedata.base, Newwworld, Dialogue, rebirth; records marked REMOVED
dropped) were read with tools/kmod.py and compared with the claims. "after merge" = the same records after the 667 lines of
mods.cfg in order, KMM_* included (facts only). Statuses: CONFIRMED (the data record carries the claim), DIFFERENT (the data
value is another one), NOT FOUND (no record or field holds it; engine rule, code, or a name the data does not have).
Record counts quoted below are after REMOVED is applied (the ref files count 6-9 more removed records in a few types).

## 1. Counts and records

| claim | status | data (vanilla) | after merge |
|---|---|---|---|
| 103 factions | CONFIRMED | FACTION 103 | 379 |
| 152 world-state records | CONFIRMED | WORLD_EVENT_STATE 152 | 1007 |
| 346 location records: 106 ruins, 80 towns, 40 lairs, 32 outposts, 29 villages | CONFIRMED | TOWN 346: RUINS 106, TOWN 80, NEST 40, OUTPOST 32, VILLAGE 29, POI 24, SLAVE_CAMP 13, MILITARY 13 | TOWN 1363 (RUINS 339, TOWN 205, POI 200, VILLAGE 193, NEST 186, OUTPOST 121, MILITARY 63, SLAVE_CAMP 38) |
| 74 biome groups, 2 unnamed | CONFIRMED | BIOME_GROUP 74, two named NONE | 74; 48 differ in density or nest cap |
| 13 starts | CONFIRMED | NEW_GAME_STARTOFF 13 | 1 (Castaway); the 13 are REMOVED |
| 46 diplomat characters | CONFIRMED | CHARACTER "NPC class" 5 (OT_DIPLOMAT) = 46 | 176 |
| 12 Holy Nation raid sets | CONFIRMED | 12 FACTION_CAMPAIGN on "The Holy Nation" | not counted |
| importance: 374 characters at 1.0, 142 at 0, 13 at 100 | DIFFERENT | 639 CHARACTER: 371 at 1.0, 102 at 0, 13 at 100 | 2254 at 1.0, 481 at 0, 59 at 100 |
| 179 raid campaigns (ref counts 180) | CONFIRMED | FACTION_CAMPAIGN 179 | 548 |

## 2. Faction flags

| claim | status | data (vanilla) | after merge |
|---|---|---|---|
| Holy Nation locks 25 / 30 / 35, road 0.8 | CONFIRMED | doors 25, containers 30, cages 35, road 0.8 | same |
| United Cities locks 30 / 40 / 40 | CONFIRMED | 30 / 40 / 40, road 0.8 | same |
| Shek 40 +-20, Guild and Slave Traders 55 +-20, Anti-Slavers 60, ruins 40 +-25 | CONFIRMED | 40 / 55 / 55 / 60 / 40; "lock level random" 20, 20, 25 | same |
| Shinobi Thieves lock 80 | DIFFERENT | doors 80, containers 80, cages 70 | same |
| building price x2 (Holy Nation, Shek) | DIFFERENT | 2.0 is the default of nearly every faction, not a trait; Anti-Slavers 4.0, Mongrel 1.0, Fisher 0.8, Old Empire 1.2 | Holy Nation 15, UC 20, Shek 10, Guild 20, Slave Traders 10, Anti-Slavers 0.8 |
| bounties offered only by Holy Nation, Shek, UC (plus Tertius and police) | CONFIRMED | "offers bounties": Police, Republic of Tertius, Shek, Holy Nation, UC | 15 factions |
| heals strangers: Holy Nation, UC, Shek, Tech Hunters, Anti-Slavers, Flotsam, Mongrel | CONFIRMED | all true; Slave Traders, Reavers, Hounds false | same |
| anti-slavery flag: Shek, Flotsam, Tech Hunters, Mongrel, Shinobi, Mercenary Guild, Rebel Farmers, Free Traders, Deadcat; Reavers not | CONFIRMED | all true; Reavers false; Slave Traders false | Shinobi Thieves false; 89 factions |
| "not real" list (beasts, ruins, drifters, vagrants, slaves, Fogmen, Fishmen, Thrall Masters, Old Machines, Bar Thugs, Second Empire, Skeleton legions) | CONFIRMED | 30 of 103 carry "not real" | 201 of 379 |
| enemy classification field default -10 | CONFIRMED | -10 on most; Cannibals 0, Fogmen 0, Scavengers -30, Slaves -99 | same |
| -30 attack on sight, +50 ally thresholds; relation event sizes; war -35; ceasefire -25 | NOT FOUND | engine code, no data field | n/a |
| Holy Nation ranks (Convert .. Hero of Light; Malcontent .. The Devil) | CONFIRMED | rank0-5 and negative rank0-4 exact | not compared |

## 3. Start relations

| claim | status | data (vanilla) | after merge |
|---|---|---|---|
| Anti-Slavers -100 to Cannibals, Dust, Slave Hunters, UC, Guild, Slave Traders; +70 to Empire Peasants, Flotsam, Tech Hunters; Holy Nation -50 | CONFIRMED | exact; also Manhunters -100, United Heroes League -100, Shinobi +50 | same; Cannibals line replaced by tribe names (-100/-70) |
| Rebel Farmers default -100; +100 to Empire Peasants and Rebel Swordsmen; 0 to Anti-Slavers, Vagrants | CONFIRMED | default -100; list exact | same |
| Holy Nation -100 to UC, Shek, Flotsam, Outlaws, Mongrel; 0 to Berserkers while Berserkers -100 to it | CONFIRMED | exact; Holy Nation has no Berserkers entry | Holy Nation -> Berserkers -80 |
| UC +100 Guild, +100 Police, +60 Slave Traders, -100 Holy Nation | CONFIRMED | exact | same |
| Slave Traders -100 Mongrel, Rebel Farmers, Anti-Slavers; +75 Manhunters, Slave Hunters; +100 Guild, UC, Police, Imperial Lords; 0 Holy Nation, Western Hive | CONFIRMED | exact | same |
| Flotsam -100 Holy Nation, +100 Deadcat; Tech Hunters +100 Machinists, Mongrel, Cannibal Hunters, +15 Anti-Slavers; Mongrel -100 Holy Nation, +100 Tech Hunters; Empire Peasants +100 UC, -100 Holy Nation | CONFIRMED | exact | same |
| Dust Bandits start -100 toward the player; -100 toward UC and police | DIFFERENT | default relation -10 (same as Starving Bandits); only UC -100 and Police -100 explicit | default -10 |
| Southern Hive hostile, Swamp Ninjas neutral, Cannibals -100 | CONFIRMED | default -50 / 0 / -100 | Cannibals faction name absent (renamed tribes) |
| Shek truce with UC and Guild | CONFIRMED | Shek "coexistence": Traders Guild, United Cities | 7 entries |
| "19 factions -100 toward UC" | DIFFERENT | 13 explicit -100 entries; 27 effective -100 when defaults count (17 without "not real") | 42 explicit |
| Guild: Anti-Slavers, Berserkers, Skeleton Bandits at -100 toward it | DIFFERENT | -100 holders: Anti-Slavers, Berserkers, Band of Bones, Old Empire; Skeleton Bandits none | 7 holders |
| pairwise table of all factions | NOT FOUND (ref says unreadable) | readable from FACTION "relations" | not compared |

## 4. Diplomats and importance

| claim | status | data (vanilla) | after merge |
|---|---|---|---|
| 13 characters at importance 100 (Phoenix, Tengu, Esata, Mukai, Big Grim, Cat-Lon, both Queens, Bugmaster, Preacher, Dimak) | CONFIRMED | exactly 13: those 11 plus Buzan and Red Sabre Boss | 59 |
| Finch/Iyo 80, Ears 20, Longen/Kana/Elder/Tinfist/Crab Queen 10, Lords 8, Arc/Moll/Koin 1 | CONFIRMED | exact | not compared |
| diplomat roster (Hive Trader, Noble Hunters, Lords, Ladies, Pacifier ...) | CONFIRMED | class-5 list holds all named; adds Holy Pacifier, Hive Fence, Empire Noble | 176 |
| "diplomatic status" tied to the class | CONFIRMED | class 5 on 46; the separate flag "diplomatic status" only on Buzan, Dimak, Seta, Valtena | 5 flags |
| assault 500 vs terrorism 5,000, no bounty for diplomats, perception lowering | NOT FOUND | engine code | n/a |

## 5. World states and town versions

| claim | status | data (vanilla) | after merge |
|---|---|---|---|
| conditions: NPC is 113, NPC is NOT 60, player ally 30, player enemy 8 | CONFIRMED | 113 / 60 / 30 / 8 rows in 152 records (8 records empty) | 710 / 551 / 204 / 95 (+1 "town okay") |
| used by 53 squad templates, 47 town versions, 75 campaigns | CONFIRMED | distinct states used: 53 / 47 / 75 (also 98 by dialogue lines, 19 by dialogues) | 301 / 492 / 229 |
| 61 records with "requires player involvement" | CONFIRMED | 61 | 128 |
| seven "imprisoned only" records: Esata, Tengu, Phoenix, Longen, both Queens | DIFFERENT | seven, but the seventh is Big Grim ("Grim imprisoned"); the ref names six | same count not compared |
| 26 death-only conditions | CONFIRMED | 26 rows with value 0 | 106 |
| town takes the candidate with most conditions, tie to first | NOT FOUND | engine rule; data holds ordered candidate lists with different condition counts (Bark: 2, 1, 3, 4) | n/a |
| 117 towns with lists, 234 candidates, 121 distinct targets, 62 with own lists | CONFIRMED | exact | 529 towns, 1349 candidates, 680 targets, 329 with lists |
| candidate types by name: destroyed 51, takeover 55, prosperous 25, half destroyed 24, malnourished 14 | CONFIRMED | 51 / 54 (+1 spelled "takover") / 25 / 24 / 14; 66 names carry none of these words | not counted |
| Mongrel has no override | CONFIRMED | Mongrel 0 variants | 2 variants |
| no override called civil war | CONFIRMED | no town or state with that word | none |
| 150 vanilla towns with a changed list after merge | (info) | - | 150 of 346 have another candidate list; 0 towns removed |
| Bad Teeth five versions, Stack three, Admag two, Squin versions, Catun one | CONFIRMED | 5 / 3 / 2 / 3 / 1 | 9 / 6 / 4 / 2 / 2 |
| Stoat: four versions | DIFFERENT | 7 candidates | 9 |

## 6. Campaigns (raids, tax, retaliation)

Fields: chance per day / range near, far (m) / repeat days / forces.

| claim | status | data (vanilla) | after merge |
|---|---|---|---|
| Shek Tribute: 5 squads, 0.15/day, 1-1.5 km | CONFIRMED | 0.15 / 1000-1500 / forces 5 / tech level 1 | same |
| Shek Enemy Hunt 5, 0.5/day, 3-9 km, 15 days | CONFIRMED | 0.5 / 3000-9000 / 15 / 5 | same |
| Invincibles' Revenge 20, 0.5, 2.5-9 km; Stone Golem's Revenge 20, 0.8, 3-11 km, 10 days, ignores no-go | CONFIRMED | exact | not compared |
| Shek Challenger / Revenge / Return 20 / 40 / 8 | CONFIRMED | 20 / 40 / 8 forces | not compared |
| Cannibal raid 15%, 2.2 / 4 km, 5 days, 30; scrawny 15%, 4 days, 50; boss raid 20%, 2.5-4.5 km; swarm 25% | CONFIRMED | 0.15 / 2200-4000 / 5 / 30; 0.15 / 4 / 50; 0.20 / 2500-4500 / 5 / 50; "cannibal bigger raid" 0.25, 60 forces | standard 0.10, scrawny 0.10 |
| Slave raid: 15%, 2.5 / 4 km, 10 days, force 20, base of 5+ | CONFIRMED | 0.15 / 2500-4000 / 10 / 20 / population min 5 | same |
| UC tax visit 0.5, 2.2-3.5 km, 3 men; evasion enforcers 30 at 0.15; offensive 45 (30 smaller) | CONFIRMED | 0.5 / 2200-3500 / 3; 30 forces; 45 and 30 | same |
| tax sum 3,000 Cats | NOT FOUND | no money field on the campaign; dialogue lines carry money amounts but none tied to the visit | n/a |
| Guild tax 0.5, 3-5 km, base of 3+, plus four officers | CONFIRMED | 0.5 / 3000-5000 / population min 3 / forces 5 | same |
| Dust Bandit demands 0.2, 2-4.5 km, 10 men, 15 days | CONFIRMED | exact | same |
| Sand Ninja raid ~14%, 3.5 / 5 km, 12, 15 days | CONFIRMED | 0.15 / 3500-5000 / 15 / 12 | same |
| Skin Harvest 10%, 3-7 km, 18, 8 days; big 32, 12 days | CONFIRMED | 0.10 / 3000-7000 / 8 / 18; 0.05 / 12 / 32 | same |
| Crab Raiders 10%, 2-7 km, 15 days, 12-24 | CONFIRMED | 0.10 / 2000-7000 / 15 / 16 forces | same |
| Band of Bones 15 people, 2.5 km, >10%/day | CONFIRMED | 0.20 / 2500-5000 / 15 | same |
| Reavers: 6-day gap, 8 km, 4+ people | CONFIRMED | 0.15 / 2500-8000 / 6 / 20 / population min 4 | same |
| Southern Hive visit ~34%/day, 1.3-1.5 km, 15, one week; Queen rescue 60 | CONFIRMED | 0.4 (four rolls of p/4 = 34%) / 1300-1500 / 7 / 15; rescue 60 | visit renamed "... Ronin", range near 100 |
| Wrath of God 100%/day, 50-80 km, force 80; kidnap 50-90 | CONFIRMED | 1.0 / 50000-80000 / 80; 50000-90000 | same |
| Holy Assault after an Inquisitor falls: 16-24 | DIFFERENT | 0.5 / 4000-7000 / forces 30 | not compared |
| Holy Nation prayer-day raid about 20 | DIFFERENT | "HN Visit Prayer" 0.5 / 1500-2000 / forces 8; trigger "prayer day" 10 forces; "ultimate enemy" 0.15 / 5000-9000 / 20 | same |
| Eyegore 2.0/day, no range limit, 10 days, 80 | CONFIRMED | 2.0 / 99999 / 10 / 80 | same |
| nobles' retaliation 0.5/day, 20, 2.5-9 km; elite hunters 3 men, 15%, 2-9 km, 15 days | CONFIRMED | exact | same |
| Rebel Farmers food raid 8, 0.1, 1-3 km, tech 2, 8 days | CONFIRMED | exact | same |
| Anti-Slavers Jonin 20, 0.25, 7-15 km, 15 days; Tinfist fallen 1.0, to 20 km, 10 days, ignores no-go | CONFIRMED | 0.25 / 7000-15000 / 15 / 20; 1.0 / 8000-20000 / 10 / nogo true | same |
| Hounds: check-in 3 km, revenge 1.0 within 1 km, zero 6 km, "two forces of 19" | DIFFERENT | check-in 0.2 / 3000-4500 / 8; revenge 1.0 / 1000-6000 / forces 30 | same |
| Kral's Chosen proving 20%, 1.8 km, 15; challenge 30, 3-7 km | CONFIRMED | 0.2 / 1800-4000 / 15; 0.1 / 3000-7000 / 30 | same |
| 6-hour roll, 0.2 h re-search, siege 4 h, routing under 20% | NOT FOUND | engine code | n/a |

## 7. Law, bounties, slavery

| claim | status | data (vanilla) | after merge |
|---|---|---|---|
| crime bounties 100 / 500 / 1,000 / 2,500 / 5,000 / 50,000, decay, sentence formula | NOT FOUND | no field; CONSTANTS holds only "prison time" 1.0 | prison time 1.0 |
| prison time multiplier 1.0 | CONFIRMED | CONSTANTS "prison time" 1.0 | 1.0 |
| lockpick under 5% not attempted | CONFIRMED | CONSTANTS "minimum lockpick chance" 5 | 0 |
| enforcers (bounty-assigning) | CONFIRMED | CHARACTER "assigns bounties" true on Samurai, Paladins, Inquisitors, Slave Masters, nobles, police | not counted |
| Phoenix 100,000 (UC, Shek, Flotsam); Tinfist 100,000 UC; Savant 80,000 UC; Bugmaster 100,000 UC, Shek | CONFIRMED | exact; posters 50,000 not in data | same |
| Esata 50,000 (Guild, Holy Nation); Moll 50,000; Seto 20,000; Flying Bull 30,000; Crab Queen 40,000; Boss Simion 20,000; Dust King 35,000 (three powers) | CONFIRMED | exact | Dust King adds Guild |
| Cannibal "Shaman" 40,000 (Holy Nation, UC, Shek) | CONFIRMED | Cannibal Grand Wizard 40,000, same three | 50,000 |
| "The Scholar" 80,000 (UC) | NOT FOUND | no character of that name; Savant carries the 80,000 | n/a |
| random bounties: Cannibal chief 10,000 (50%), Oni 10,000 (100%), Jonin 6,000-10,000, rebel or outlaw captain 3,000-3,500, escaped slave 2,000, Dust Boss 2,000-3,000 (25%), drifter or Tech Hunter 2,000-4,000 (4%), Holy Nation robot 2,000 (20%) | CONFIRMED | amount / fuzz / chance exact (Jonin 6000 +4000 fuzz) | Oni 20,000; Dust Boss 50%; Cannibal Chief has no bounty |
| slave value coefficient: Greenlander 100, Scorchlander 50, Shek 50, Prince 100, Worker 250, Soldier 75, Skeleton 400, Fishman 10 | CONFIRMED | RACE "buy value" | same |
| Prisoner Shackles 20 kg, lock 20, stealth x0.6; Faulty lock 5; Hive version dexterity and ranged x0.6 | CONFIRMED | ARMOUR: weight 20, lock 20, stealth 0.6, athletics 0.8; Faulty lock 5, stealth 0.8; Hive dexterity 0.6, ranged 0.6 | not compared |
| slave states 0 free, 1 slave, 2 escaped, 3 former | CONFIRMED | SlaveStateEnum in the engine header | n/a |
| Pacifier fee tables are "not found in game data" | DIFFERENT | they are in the data: dialogue money effects 15k / 35k / 55k / 75k / 100k give "Relations" +10 / +20 / +40 / +60 / +80 (five factions, five lines each); 10k / 20k / 30k / 40k / 50k give +10 / +20 / +40 / +60 / +80 (the cheaper group) | not compared |
| Holy Nation contraband and illegal buildings | CONFIRMED | culture "holy": illegal goods Hashish, AI Core, Ancient Science Book, Forbidden Sympathy, Cultural Groupings I-II, Moll's Speech, Letter To Moll; illegal buildings Robotics Bench, Skeleton Repair Bed, Electrical Workbench, Research Bench IV-VI; the merchants' forbidden list carries copper, capacitors, rice, sake, cactus rum, first-aid kits, Skeleton parts | cultures 12 -> 29 |
| UC contraband hashish, cannabis, bloodrum; hemp farms illegal | CONFIRMED | culture "empire": Hashish, Bloodrum, Hemp; illegal buildings six hemp buildings | not compared |
| Shek hashish 350%, Slave Traders 600% (500% at Eyesocket, Slave Farms, Markets), raw materials 40-50% | CONFIRMED | trade prices: shek Hashish 350; slavers Hashish 600, raw materials 50 / 40; "empire SW override" Hashish 500 | not compared |
| open point "Holy Nation bans every drink" (state.md) | (info) | only Hashish is an illegal good; sake, cactus rum, grog are in the merchants' forbidden list, not in illegal goods | not compared |
| disguise weights, looks-like-slave chances, escape timers, hunger floors | NOT FOUND | engine code | n/a |
| day 18 h (05:00-23:00), year 100 days | CONFIRMED | CONSTANTS sunrise 5, sunset 23, days per year 100 | same |
| 1 real second = 33 game seconds, day 44 real minutes | NOT FOUND | no field | n/a |

## 8. Regions and spawns

| claim | status | data (vanilla) | after merge |
|---|---|---|---|
| density (spawn amount) and nest cap of 25 named regions (Border Zone 0.75 / 13, Pride 1.0 / 12, Gulf cap 20, Valley 6, Bast 1.6, Skinner's Roam 0.8, Purple Sands 0.3, Leviathan Coast 2.5 / 10, Iron Trail 4.0, Black Desert 0.33, Grey Desert 0.65, Shem 5, Darkfinger 0.9 / 14, Fog Islands 13, Great Desert 1.25 / 15, Skimsands 2.2, Howling Maze 2.0 / 19, Bonefields 0.7 / 8, Arach 2.0, Crater 3.0, Fishman Island 0.4, Unwanted Zone 22, Venge 0.6, Sniper Valley 1.7, Ashlands 1.1, Swamp cap 25, Vain 15, Gut 15) | CONFIRMED | "homeless spawn amount" and "num nests" equal | Border Zone 1.0 / 15, Ashlands 1.89 / 10, Cannibal Plains 1.3 / 17, Shun 2.0 / 23, Crater 2.2 / 15, Obedience 5.0 |
| nest weights: Border Zone 71 / 21 / 7, Pride 87 / 13, Gulf 47.6 / 47.6 / 4.8, Leviathan Coast 57 / 29 / 14, Cannibal Plains 83 / 17 | CONFIRMED | 200 / 60 / 20; 100 / 15; 1000 / 1000 / 100; 400 / 200 / 100; 100 / 20 | Border Zone: 27 nest kinds |
| squad-list totals: Pride 152, Gulf 84, Great Desert 436, Stobe's Gamble 128, Ashlands 200, Swamp 100, Bast 72, Hidden Forest 49, Burning Forest 22, Iron Valleys 34, Stenn 151, Bonefields 84, Cannibal Plains 46, Grey Desert 93, Shem 27, Greyshelf 7, Leviathan Coast 9, Unwanted Zone 17, Fog Islands 55, Okran's Valley 104 | CONFIRMED | sum of "homeless spawns" weights, all entries | 2-9 times larger (Pride 455, Great Desert 660, Ashlands 567, Swamp 819) |
| Dreg 440 | CONFIRMED | 440 counts only entries without a world state (all entries 661) | 1764 |
| Eye 524; Sinkuun 64; Spider Plains 102 | DIFFERENT | Eye 523; Sinkuun 113 (34 without state); Spider Plains 114 (77 without state) | 1308 / 287 / 435 |
| Border Zone: Starving Bandits about 30%, others about 10% each | CONFIRMED | 10 of 36 weight without states = 28%; goats, hunters, servants, pack beasts 4 of 36 = 11% | not compared |
| squad sizes: Holy Army patrol 11-17, force 39-58, Inquisitor tour 9, Shek patrol 5-10, Cannibal raid 6-25, scrawny 10-35, Starving mob 6-10, Dust squad 6-15, Reaver patrol 5-8, Mercenary 4-7, Skeleton patrol 11-16 (broken 1-5), giant Starving band 42 | CONFIRMED | SQUAD_TEMPLATE counts exact (giant: min 42) | not compared |
| acid ground / water shares per zone (Deadlands 1.0 / 1.0, Iron Valleys 0.5 / 1.0, Black Desert 0.4 / 0.33, Pits 0.5 water, Unwanted 0.5, Vain 0.5, Stobe's Gamble 1.0, Sniper Valley 1.0, Sonorous Dark 1.0) | CONFIRMED | BIOME_GROUP "acidic ground / water" | not compared |
| farm water use: Pride 0.6, Stenn 2.0 | CONFIRMED | "farm water usage" 0.6 / 2.0 | not compared |
| weather time shares (acid rain 50%, dust storm 68% ...) | NOT FOUND | not in BIOME_GROUP; lives in season and weather records, not read | n/a |
| region names Eternal Town, Disgrace, Hellish Wastes, Trickster's Path, Abomination Zone | NOT FOUND | no biome group of these names; data has Shun, Greenbeach, Cheaters Run, Stobe's Garden, Central, Desert, Empire, Grid | same |
| 870 km2, 29.5 km grid, 33 s per second | NOT FOUND | no data field | n/a |

## 9. Towns

| claim | status | data (vanilla) | after merge |
|---|---|---|---|
| owners: Hub (Holy Nation Outlaws), Squin, Admag, Last Stand (Shek), Blister Hill, Bad Teeth, Stack, Rebirth (Holy Nation), Heft, Stoat, Bark, Catun (UC), Trader's Edge (Guild), World's End, Waystation, Flats Lagoon, Black Scratch, Mourn (Tech Hunters), Black Desert City (Skeletons), Spring (Anti-Slavers), Mongrel, Rot (Hounds), Fort Simion (Rebel Farmers), Skinhouse (Skin Bandits), Iron HQ (Skeleton Bandits), New Kralia, Berserker Village, slave camps (Slave Traders) | CONFIRMED | TOWN "faction" equal | Cannibal Capital and First Village owned by tribes |
| Heng is a Traders Guild stronghold | DIFFERENT | owner United Cities | owner United Cities |
| Shark is Hounds headquarters | DIFFERENT | owner Swampers (Hounds own Rot) | Swampers |
| Crab Town in Pits East | CONFIRMED | OUTPOST, Crab Raiders | TOWN |
| Edgetown (Reavers take it) | NOT FOUND | no town of that name | none |
| "Little Bartai" (Empire Citizen start) | DIFFERENT | no such town; the start's town is Sho-Battai | start removed |
| "South Slave Farm" | DIFFERENT | town is named "Slave Farm South" | same |
| building counts per town (128, 226, 271 ...) | NOT FOUND | in zone files, not in .mod records | n/a |
| Waystation: four outposts | CONFIRMED | records Waystation, Waystation Four, Waystation Ruins; placed several times | 7 records |

## 10. Creatures

Vanilla values; "scale" = ANIMAL_CHARACTER scale max.

| claim | status | data (vanilla) | after merge |
|---|---|---|---|
| combat skill: Bonedog 20, Mountain Dog 30, Boneyard Wolf 40, Goat 10, Garru 30, Pack Beast 22, Wild Bull 20, River Raptor 10, Swamp Raptor 30, Swamp Turtle 10, Skimmer 35, Beak Thing 35, Crab 35, Blood Spider 40, Skin Spider 40, Iron Spider 40, Security Spider 60, Gorillo 60, Black Gorillo 80, King Gorillo 100, Landbat 30, Cleanser 50, Megacrab 50 | CONFIRMED | "combat stats" equal | Blood Spider 30, River Raptor 15, Swamp Turtle 30, Cage Beast 50 |
| part health = race anatomy value x max age (Bonedog 170, Skimmer 240, Blood Spider 30, Security Spider 120, Landbat 375, Leviathan 7,500, Megaraptor 1,050) | CONFIRMED | anatomy 200 x 0.85; 300 x 0.8; 100 x 0.3; 200 x 0.6; 300 x 1.25; 5000 x 1.5; 100 x HP 3.0 x 3.5 | anatomy lists wider (Goat 100-200, Bull 150-300) |
| Leviathan Str 80, melee 75 | DIFFERENT | no such fields; "combat stats" 40, "animal strength" 90 | same |
| speeds in mph (Beak Thing 38, Garru 26 ...) | NOT FOUND | race "walk speed" only (most 15, Skimmer 25, spiders 25, Gorillo 20, Bull 13, raptors 10) | Skimmer 30 |
| age: wild goat 0.7-0.9, garru 0.6-0.8 | DIFFERENT | goat and Garru scale 0.35-1.0 | same |
| age: Great White Gorillo 1.7-1.8 | DIFFERENT | scale 0.25-0.85, HP mult 1.25 | HP mult 1.35 |
| death items (Bonedog skin 1, teeth 4, meat 3; Goat skin 2, meat 7; Garru skin 3, meat 10; Pack Beast skin 4, meat 10; Wild Bull skin 4, horn 2, meat 10; raptors; Skimmer claws 6; Beak Thing skin 6, meat 5, foul 12; Crab meat 6; spiders; Gorillo skin 6, black 8) | CONFIRMED | "death items" equal | each gains 4-10 more kinds (bones, guts, marrow, wool ...) |
| Security Spider drops 6 iron plates, 4 electrical, 1 Skeleton Muscle | CONFIRMED | exact | same |
| Leviathan drops an Orb | DIFFERENT | item is "Leviathan Pearl" x1 | Pearl x4, many more |
| Megacrab health x2.2 | CONFIRMED | HP mult 2.2, combat 50 | same |
| Garru Backpack 6 kg, 2,000 Cats, load counts 1/10 | CONFIRMED | weight 6, value 2000, "stackable bonus mult" 6 | not compared |
| nests (residents): Wolf Den 10, Boneyard 10, Beak Thing 15, Gorillo 9, King Gorillo 15, Skimmer 18, Crab 15, Fishman 35 (radius 60), River 25, Swamp Raptor 20, Megaraptor 15; radius 350 | CONFIRMED | "nest resident population" and "size radius" equal; extra small Skimmer nest 8 | not compared |
| weather immunity: Skeleton all four, Hive acid only, Cannibals acid, Fishmen acid and gas, Fogmen none | CONFIRMED | "weather immunity": Skeleton 1-4, Hive 2, Cannibal 2, Fishman 2 and 4, Deadhive none | same |
| animals take no weather damage | NOT FOUND | only Goat carries an immunity flag; the rule is not in data | not compared |
| egg prices 4,200 / 240, eats-the-downed behaviour, smell effects | NOT FOUND | not read | n/a |

## 11. Races and starts

| claim | status | data (vanilla) | after merge |
|---|---|---|---|
| good / bad skills of Greenlander, Scorchlander, Shek, Hive Prince, Worker, Soldier, Skeleton (the ref's longer list) | CONFIRMED | RACE "stats good / bad" equal for all seven, including Skeleton + heavy weapons, turrets, robotics and Prince - strength 0.8 | Greenlander + medic; Scorchlander assassination replaces dodge; Soldier strength 1.2 and other lists; Skeleton + melee, toughness, - athletics |
| hunger 1 / 0.9 / 1.25 / 0.5 / 0.6 / 0; heal, bleed, vision (1.25, 1.25, 0.5), combat move (1.2, 1.2, 1.1, 0.9) | CONFIRMED | RACE fields equal | same |
| Shek swim x0.5; Skeleton cannot swim | CONFIRMED | swim speed mult 0.5; swims false | same |
| equipment: Prince and Worker no shoes; Soldier no hats, no shoes; Skeleton none | CONFIRMED | "no hats / shirts / shoes" flags equal | same |
| playable: seven races, Fishman flag true | CONFIRMED | playable true on the seven plus Fishman, Alpha, King Fishman, Flayed Man and Woman | 75 playable of 1968 races |
| hit weights (head 80, stomach 140, right arm 40) | CONFIRMED | "combat anatomy" equal | not compared |
| 13 starts with cash: Wanderer 1,000, Trader 0, Holy Sword 100, Cannibal Hunters 9, Hive Exile 0, Captain 0, Slaves 0, Rock Bottom 0, Empire Citizen 750, Holy Nation Citizen 200, Guy with a Dog 13, Freedom Seekers 4,000, Nobodies 0 | CONFIRMED | "money" equal | only Castaway: 50,000 |
| start relations: Trader Guild +75; Holy Sword Holy Nation -100, Noble Circle -100; Captain Holy Nation -100, Cities +100; Holy Nation Citizen +15 | CONFIRMED | "faction relations" equal (Noble Circle = Imperial Lords) | Castaway: "Castaways" +100 |
| squads: Cannibal Hunters 2, Slaves 2, Nobodies 5, Freedom Seekers 4 + 1 + 1, Rock Bottom position (66484, -90000), Freedom Seekers (-31700, 10975) | CONFIRMED | exact | Castaway forced position (19462, 47373), difficulty Hardest, style Survival |
| bounty 20,000 on the Holy Sword and Freedom Seekers veteran | NOT FOUND | no start field; Old Soldier carries a 20,000 Holy Nation bounty, Vagabond not checked | n/a |
| forced races: Slaves (Greenlander, Scorchlander, Shek, three Hive), Holy Nation Citizen (Greenlander, Scorchlander), Hive Exile (Hive) | CONFIRMED | "force race" equal | n/a |

## Tally

142 rows: CONFIRMED 102, DIFFERENT 21, NOT FOUND 19 (rows marked "(info)" are not counted).
