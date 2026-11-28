# Check of docs/vanilla/ref/economy-base.md against game data

Read-only check, 2026-11-28. Claims of the ref file (and the money, goods and base parts of docs/vanilla/map.md) are compared with the records of the game's own files and with the merged build. No game run.

- Vanilla = gamedata.base, rebirth.mod, Newwworld.mod, Dialogue.mod in the Kenshi data folder, read with tools/kmod.py. Text claims [help] are checked in locale/en_GB/LC_MESSAGES/main.pot and fcs.def comments.
- After merge = the same records after the whole data/mods.cfg chain (667 lines, build/KMM_* as built in the repository), applied with the game's rules. Facts only; some differences come from third-party mods, the writer is named where it was read.
- A computed price uses the rule of the ref file (ingredients x (1 + profitability), else value x 0.6 or 0.5). Engine formulas are code, not data: they are marked NOT FOUND.
- CONFIRMED = the number or rule is in the records (record or sid given). DIFFERENT = the data value is given. NOT FOUND = no data field, or not traced. Counts of the three verdicts are at the end.


## 1 Money and loot

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 1.1 | String of cats item worth 10 | DIFFERENT | ITEM String of Cats 54549-Newwworld.mod: value 25, trade item false | same sid: value 25, stack 5; second record 4199-Band of Exiles.mod: value 10, stack 100, trade item true |
| 1.2 | Beak Thing egg 4,200 each, 6 kg | CONFIRMED | NEST_ITEM Beak Thing Egg 4029-gamedata.base: value 7000 (x0.6), 6 kg | same sid renamed Hatching Beak Thing Egg; value 7000, 6 kg |
| 1.3 | Processor 6,000; power core 3,000 | CONFIRMED | ITEM CPU Unit 43394-changes_otto.mod value 10000; Power Core 43398-changes_otto.mod value 5000 (x0.6) | both now have recipes (Capacitor + Power Core; Generator Core + Motor); same rule gives 6338 and 3802 |
| 1.4 | Robot parts 1,944..4,341 | DIFFERENT | Skeleton Repair Kit 4341 (1 steel bar + 0.5 Robotics Components) and Robotics Components 2838 match; 1,944 equals 3 steel bars (3 x 648), not a robot part | Repair Kit 4695, Robotics Components 3175 (same rule) |
| 1.5 | Leviathan pearl 12,000; Fog Prince head about 6,000 | CONFIRMED | ITEM Leviathan Pearl 42338-changes_otto.mod value 20000; Fog Prince Head 42083-rebirth.mod value 10000 (x0.6) | same values |
| 1.6 | Iron sells for half of copper | CONFIRMED | Raw Iron 1866-gamedata.base value 150 (price 90); Copper 42158-gamedata.base value 300 (price 180) | same |
| 1.7 | Named bounties 20,000..100,000 | CONFIRMED | 31 CHARACTER records with bounty amount >= 20000; range 20000..100000 (Bugmaster 100000) | 149 records >= 20000; max 8,888,888 (World Eater - Case); 913 characters carry a bounty (vanilla 118) |
| 1.8 | Random bounties about 2,000 | CONFIRMED | dialogue effect ASSIGN_BOUNTY amounts by line count: 2000 x16, 500 x8, 4000 x8, 5000 x6, 1000 x6, 10000 x6 | 5000 x46, 2000 x16, 1000 x15, 10000 x10, 4000 x9, 500 x8 |
| 1.9 | Refusing the gate backpack search = 4,000 bounty | CONFIRMED | ASSIGN_BOUNTY 4000 exists on lines 52186, 52230, 52246 (arrest lines; 52230 says for possession); gate context not traced, amount only | same lines, same amount |
| 1.10 | Slaver pays about 400 / 500..2,500 per captive | NOT FOUND | no captive price field in fcs.def or records; formula is engine code | - |
| 1.11 | Rebirth shopkeeper pays 500 per person or +1 Holy relation | NOT FOUND | not traced in dialogue records | - |

## 2 Prices and trade cultures

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 2.1 | No-recipe item = value x 0.6; food crops x 0.5 | CONFIRMED | CONSTANTS 110-gamedata.quack: trade price mult 0.6, food price mult 0.5; ITEM field food crop | same constants |
| 2.2 | Recipe item = sum of materials x (1 + profit rate, mostly 0.2); own value ignored | CONFIRMED | ITEM ingredients refs (v0/100 units) + profitability (fcs.def default 0.2; range -0.2..1.1: Grog 0.4, Iron Plates 0.5, Bloodrum 1.0). CONSTANTS also holds trade profit margins 0.3 (no use found). The rule reproduces the z examples; the rule itself is engine code | constants same; profitability edited on part of items (Bread 0.2 -> 0.28, Wheatstraw -0.2 -> 0) |
| 2.3 | Stone 36, Copper 180, Electrical Components 216 | CONFIRMED | Raw Stone 1515-gamedata.base value 60; Copper value 300; Electrical Components 42164-gamedata.base = 1 copper, profit 0.2 | same prices |
| 2.4 | Building Materials 108 (value field 150 disagreement) | CONFIRMED | Building Material 580-gamedata.base: value 150, recipe 2 raw stone, profit 0.5 -> 108; the 150 field is unused | same |
| 2.5 | Bread 488, Hashish 144 | CONFIRMED | computed 487 and 143 (Bread 1946-gamedata.base: Water 0.25 + Strawflour 1; Hashish 1230-gamedata.base: Hemp 5 + Water 1) | Bread 144 (Strawflour 0.5, profit 0.28); Hashish 285 |
| 2.6 | Trade goods sell at full price; weapons, armour, backpacks, maps, cooked food are not trade goods | DIFFERENT | trade item false on all WEAPON 48, ARMOUR 142, CONTAINER 16, MAP_ITEM 18, CROSSBOW 7. But cooked food has trade item TRUE: Bread, Foodcube, Gohan, Dustwich, Meatwrap, Cooked Vegetables, Rice Bowl, Chewsticks, Dried Meat, Raw Meat, Ration Pack. ITEM: 157 true of 312 | same pattern; ITEM trade item true 733 of 1423; weapon, armour, container, map, crossbow all false |
| 2.7 | Loot discount 0.5 | CONFIRMED | CONSTANTS loot price mult 0.5; fcs.def text: regular items as loot (stolen, or non-trade items) | same |
| 2.8 | Weapons, armour 0.25; player-made weapons and armour 0.25 | CONFIRMED | CONSTANTS loot price mult GEAR 0.25; loot price mult player armour 0.25; player weapons 0.25 | same |
| 2.9 | Blueprints sell at 0.25 | NOT FOUND | fcs.def text for GEAR names armour and weapons only; no blueprint constant | - |
| 2.10 | Faction uniforms 0.3 both ways | NOT FOUND | no constant or field found | - |
| 2.11 | Stolen items sell a further 0.5, trade goods included | NOT FOUND | no separate stolen factor; stolen goods fall under loot price mult 0.5 (fcs.def text) | - |
| 2.12 | Blueprint item price = 1.5 x standard item | CONFIRMED | CONSTANTS blueprint price mult 1.5 | same |
| 2.13 | Final price = base x town x loot x charge x trader x culture | NOT FOUND | engine code; only the constants and fields above are data | - |
| 2.14 | Trader multiplier per squad: 327 squads, 315 at 1.0, rest 0.25 / 0.5 / 1.5 | DIFFERENT | 327 SQUAD_TEMPLATE records carry vendors; buy mult 1.0 on 316, 0.5 on 7, 0.25 on 4; no 1.5 | 1120 records; 1.0 on 1071, 0.5 x21, 0.25 x7, 1.15 x6, 1.25 x5, 2.5 x2, 0.67 x2, 1.5 x1, 10.0 x1 (others single) |
| 2.15 | Town multiplier 0.7..1.3 for 75 goods, near towns alike | NOT FOUND | TOWN has no price field in fcs.def (only trade culture); drawn at runtime, not data | same (no field) |
| 2.16 | A town's culture is checked first, then its faction's | CONFIRMED | fcs.def TOWN trade culture: adds overrides to the faction culture (only price mults work) | same |
| 2.17 | Empire culture: Hashish 12x, Bloodrum 4x, Hemp 4x, Sake 1.5x; contraband Hashish, Bloodrum, Hemp; United Cities, Traders Guild | CONFIRMED | ITEMS_CULTURE empire 51761-rebirth.mod: Hashish 1200, Bloodrum 400, Hemp 400, Sake 150 (percent); illegal goods Hashish, Bloodrum, Hemp; factions United Cities, Traders Guild, Empire Peasants | 37 price entries (the four plus food and organ items, Garru Dust 1200); illegal list adds Lurker Venom, BBQ fish, Fish Taco Salad, Garru Dust, Heart, Lung, Liver, Kidney; 6 factions use it |
| 2.18 | Free Traders = Empire plus hemp growing | DIFFERENT | Free Traders use ITEMS_CULTURE empire but more worldly 1532813-rebirth.mod: same four prices and illegal goods, forbidden list 11 (Empire 15). Hemp farms, processor, distillery, hydroponic hemp (6 buildings) are illegal buildings in Empire too | illegal buildings in both: Hemp Farm L/M/S, Hemp Processor, Biofuel Distillery (Hemp), Hydroponic Hemp; 7 factions use worldly |
| 2.19 | Empire Southwest: 17 places, Hashish 5x, Hemp 3x, contraband from the underlying culture | CONFIRMED | ITEMS_CULTURE empire SW override 62854-rebirth.mod: Hashish 500, Hemp 300; illegal goods none; 17 TOWN records use it | 26 towns; 22 price entries; illegal goods Hashish, Hemp, BBQ fish, Fish Taco Salad |
| 2.20 | Empire Lawless (Tech Hunters, Anti-Slavers, Scavengers): no multipliers, no contraband | CONFIRMED | ITEMS_CULTURE empire lawless 62174-rebirth.mod: no prices, no illegal goods, forbidden 15; factions Tech Hunters, Anti-Slavers, Machinists, Scavengers, Gorrillo Bandits | 16 prices (AI Core, Capacitor, Power Core, Engineering Research, Ancient Science Book, Skeleton Eye 200; organs 30; Bread 115 and others); 9 factions |
| 2.21 | Shek: Hashish 3.5x; contraband Hashish | CONFIRMED | ITEMS_CULTURE shek 51315-rebirth.mod: Hashish 350; illegal Hashish | 38 price entries; illegal 7, adds Lurker Venom, Garru Dust, Heart, Liver, Lung, Kidney |
| 2.22 | Holy Nation: Hashish 4x; contraband Hashish, ancient science books, AI cores | CONFIRMED | ITEMS_CULTURE holy 51785-rebirth.mod: Hashish 400; illegal Hashish, Ancient Science Book, AI Core plus 5 books (Forbidden Sympathy, Cultural Groupings I and II, Moll's Speech, Letter To Moll); illegal buildings Robotics Bench, Skeleton Repair Bed, Electrical Workbench, Research Bench IV, V, VI | 43 price entries; illegal goods 21 (adds Book Of Grace, Book Of Sacrifice, Fuel Pellet, Lantern of Fright, organs and others); illegal buildings Sailback Generator, Racking Researcher IV, V, VI |
| 2.23 | Swampers and allies: Hashish 1x, Hemp/Sake/Rice 0.75x, Bloodrum/Bread 1.25x, no contraband | CONFIRMED | ITEMS_CULTURE swamper 50924-rebirth.mod: Hashish 100, Hemp 75, Sake 75, Riceweed 75, Bloodrum 125, Bread 125 (also Foodcube, Meatwrap, Cactus Rum 125, Gohan 75, Wheatstraw 20); no illegal goods; factions Hounds, Swampers, Stone Rats, Grayflayers, Blackshifters, Reavers | 30 price entries; forbidden 26; 8 factions |
| 2.24 | Slave Traders: Hashish 6x, Bloodrum 4x, Hemp 4x, Sake 1.5x; minerals 0.5x, crops 0.4x | CONFIRMED | ITEMS_CULTURE slavers 56176-rebirth.mod: Hashish 600, Bloodrum 400, Hemp 400, Sake 150; Raw Stone, Building Material, Iron Plates, Raw Iron, Copper 50; Wheatstraw, Cactus, Cotton 40; illegal Hashish, Bloodrum, Hemp | 23 price entries; adds Lurker Venom 200, Garru Dust 600, organs 200, Steel Bars 50 and others; illegal adds Lurker Venom, Garru Dust, organs |
| 2.25 | Grog has no culture multiplier; base Grog 1,155, Bloodrum 1,328, Cactus Rum 520, Sake 428, Medical Supplies 120 | CONFIRMED | no vanilla culture lists Grog; computed Grog 1155, Bloodrum 1325, Cactus Rum 520, Sake 412 (-4%), Medical Supplies 120 (value 200, trade item) | Grog 630, Bloodrum 1690, Cactus Rum 560, Sake 1275, Medical Supplies 120; culture Shem Residents lists Grog 150 |
| 2.26 | Ordinary traders do not take contraband | CONFIRMED | SQUAD_TEMPLATE buys illegal default false; true on 5 of 109 vanilla is-trader squads (Thieves Guild x3, Smugglers Bar, skin bandit HQ) | true on 62 of 504 is-trader squads |

## 3 Shops, cash, restocking

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 3.1 | Most shops closed at night; shop signs with ALT [help] | CONFIRMED | locale en_GB main.pot: most shops close at night; hold ALT to show nearby shop signs | same texts |
| 3.2 | 327 trading squads | CONFIRMED | 327 SQUAD_TEMPLATE records carry a vendors list; only 101 of them have is trader set (109 is-trader squads in all) | 1120 records with vendors; 480 of them is trader (504 is-trader squads in all) |
| 3.3 | Trader cash formula: fixed value +/-40%, else 0.25 x new stock clamped 3,000..25,000 | NOT FOUND | engine code; fcs.def only says vendor money 0 = default calculated from the vendor list | KMM_Fix vendor_cash_cap: is-trader squads above 100000 are set to 100000 |
| 3.4 | 322 of 327 trading squads use the default cash rule | CONFIRMED | vendor money 0 on 322 of 327; fixed on 5 (1000 x4: Nomad shop, Fish shop, Crab Man Shop, Cornelius; 250 x1) | vendor money 0 on 1015 of 1120; fixed on 105 (100000 x15, 50000 x15, 20000 x6, 25000 x6 ...); the largest value is 100,000,000 on Pistonworkshop (ally), not flagged is trader, so the cap does not reach it |
| 3.5 | Restock total commonly 15..100 per list | CONFIRMED | vendors fill total amount default 15; counts over the 327: 15 x64, 0 x27, 60 x25, 30 x23, 20 x18, 50 x17, 100 x17, 150 x10. Rounding formula is engine code | 15 x192, 30 x96, 20 x75, 0 x67, 100 x64, 40 x57 |
| 3.6 | Restock interval hours: mostly 24; also 6, 12, 48, 72; very large = never | CONFIRMED | vendors refresh time over the 327: 24 x252, 12 x14, 48 x13, 72 x11, 99 x8, 70 x6, 99999 x5, 6 x1 (hive trader); also 999, 2499, 1e7 | 24 x483, 16 x417, 12 x57, 72 x53, 48 x18. KMM_Economy rule vendor_turnover: is-trader squads at 24 or more -> 16 (58 records); 335 more records at 16 were last written by KMM_Fix |
| 3.7 | A town shop with stock left does not restock by itself | NOT FOUND | engine behaviour, no data field | - |
| 3.8 | Shek general store 24 h, about 180 items | DIFFERENT | SQUAD_TEMPLATE Shop trade Shek: refresh 24, fill 150; 180 belongs to Shop trade adv (24 h) | refresh 16 on both |
| 3.9 | Empire general store 12 h, about 400 items | CONFIRMED | SQUAD_TEMPLATE Shop trader UC bigger: refresh 12, fill 400 | same refresh 12, fill 400 |
| 3.10 | Travel Gear (Tech Hunters) 24 h, up to 100, owner pockets 200..2,000 | NOT FOUND | no squad of that name; nearest are shop travel/boots (24 / 60) and Adventure shop (24 / 100); owner money not traced | - |
| 3.11 | Farm shop (Free Traders) 12 h, 180..270 items | CONFIRMED | SQUAD_TEMPLATE farm shop UC 53642-rebirth.mod: refresh 12, fill 222, vendor money 0 (z: cash near 3,000, not a fixed value in data) | same |
| 3.12 | Hive village trader 6 h, up to 150, takes stolen goods | CONFIRMED | SQUAD_TEMPLATE hive trader 42199-rebirth.mod: refresh 6, fill 150, buys stolen true | same |
| 3.13 | Great Library / Black Scratch 15 h, up to 200 | CONFIRMED | SQUAD_TEMPLATE Bookshop 56146-rebirth.mod: refresh 15, fill 200 | refresh 15, fill 300 |
| 3.14 | Slave shop 24 h, 20 items, cash always about 10,000 | NOT FOUND | no vendor squad with vendor money 10000; slave farm trader: 12 h, fill 300, buy mult 0.5 | - |
| 3.15 | Nomad animal shop 24 h, 12 items, 1,000 cash | CONFIRMED | SQUAD_TEMPLATE Town Merchant Nomad shop 63750-rebirth.mod: refresh 24, fill 12, vendor money 1000 | refresh 16, fill 14, money 1000 |
| 3.16 | Shinobi trader half price both ways, cash 45,000 | DIFFERENT | Thieves Guild 51709-rebirth.mod: buy mult 0.5, buys stolen and illegal; vendor money 0 (not 45000) | same fields; vendor money 0 |
| 3.17 | Ruin restock lists 24 h .. about 104 days | CONFIRMED | refresh 2499 h (workshop empty) = 104 days; 99999 x5; 1e7 (lost outpost) | same records |
| 3.18 | Public Sales research level 1, free, about 1.2 h; Shop Counter 4 materials, 18x18 | CONFIRMED | RESEARCH Public Sales: level 1, time 4 (x0.3 = 1.2 h), no cost; BUILDING Shop Counter: build materials 4, storage 18x18 | same; counter variants renamed Shop Counter: Metal (Rusty), Large (Rusty) |

## 4 Stolen goods and theft

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 4.1 | Trade window shows fencing chance; victim's faction usually catches; bar thieves buy anything for less [help] | CONFIRMED | locale main.pot tip: hover a stolen item to see Fencing Chance; thieves in bars buy any item risk free at lower prices. Data: buys stolen true on 18 vanilla squads (Thieves Guild, Thief Group, hive trader, 6 bars) | buys stolen true on 88 of 504 is-trader squads; Thieves Guild smuggler set to buys stolen and illegal (KMM_Economy rules thieves.fences) |
| 4.2 | Safe-sale chance formula; 60% caught at Thievery 0 ... 0% from 70 | NOT FOUND | engine code, no data fields | - |
| 4.3 | Caught stealing closes the shop to the faction permanently | NOT FOUND | engine behaviour | - |
| 4.4 | Crime sums: fencing 1,000, theft 2,500, break-in 1,000, looting 500 | NOT FOUND | no crime table in data; bounty amounts live on dialogue effects (500, 1000, 2000, 4000 seen) | - |
| 4.5 | Clearing the stolen mark via specialised containers | NOT FOUND | engine behaviour | - |
| 4.6 | Shinobi Thieves 10,000 to join | CONFIRMED | dialogue effect TAKE_MONEY 10000 on line 51728-rebirth.mod (Welcome BROTHER, to the Shinobi Thieves) | same line, same amount |
| 4.7 | Crops from a town farm carry no stolen mark | NOT FOUND | engine behaviour | - |

## 5 Trade caravans

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 5.1 | Traders Guild caravan: boss, 7..11 guards, 1..3 Garru, 45..50 items, daily | CONFIRMED | SQUAD_TEMPLATE Caravan 1161-gamedata.base: guards 7..11, Pack Beast 1..3, fill 45, refresh 24; Caravan NW 43970-rebirth.mod: fill 50 | same counts; refresh 16 |
| 5.2 | Guild caravan comes to a base about 20%/day, 4 days apart, beyond 10 km | CONFIRMED | FACTION_CAMPAIGN Merchant visit 62119-Dialogue.mod: chance 0.2, repeat 4, range near 6000, far 11000 | same chance, repeat and ranges |
| 5.3 | Holy Nation NW caravan: boss, 5..10 guards, 1..3 pack bulls | CONFIRMED | SQUAD_TEMPLATE Caravan NW 43970-rebirth.mod: guards 5..10, Pack Bull 1..3, fill 50 | a second guard entry (0,0) added |
| 5.4 | Hive caravans: 8..10 workers, 2..3 Garru; survival about 120, materials 200, crops 200 | DIFFERENT | SQUAD_TEMPLATE Hiver Merchant caravan (mats) and (crops): drones 8..10, Pack Beast 2..3, fill 200 each; no squad with survival 120 (the base Hiver Merchant caravan has fill 0) | drones 6..10 plus 2..4 extra entry, animals plus 0..1; refresh 16 |
| 5.5 | Hive crops and materials caravans about 10%/day, 4 days apart | DIFFERENT | Merchant Hive visit (materials) 62815-rebirth.mod: chance 0.1, repeat 4, ranges 6000..11000; Merchant Hive visit (crops) 62728-Dialogue.mod: chance 1.0, repeat 4, ranges 4000..8000, key ASSAULT_TOWN, is hostile true | same values |
| 5.6 | Nomad beast trader: 8..10 nomads; about 5%/day within 6 km, none past 11 km, 5 days apart | CONFIRMED | SQUAD_TEMPLATE Merchant Nomads 63537-rebirth.mod: nomads 8..10, Pack Beast 1..4, Bonedog 1, Pack Bull 1..3, Wild Bull 0..1, Goat 0..5; FACTION_CAMPAIGN Merchant Animals nomad 63536-rebirth.mod: chance 0.05, repeat 5, near 6000, far 11000 | same campaign values; animal entries grown to about 20 lines |
| 5.7 | Guild caravan boss carries 2,000..8,000 and buys bread, hacksaws, medical supplies, cactus rum, high-grade kits | CONFIRMED | CHARACTER Caravan trader boss: money 2000..8000; shopping list Bread, Hacksaw, Medical Supplies, Cactus Rum, Advanced First Aid Kit, Advanced Splint Kit | money 2000..12000; shopping list replaced by item-class tokens plus Skeleton Repair Kit |
| 5.8 | Slave caravans: leader, 7..14 guards | CONFIRMED | SQUAD_TEMPLATE Slaver caravan 3387-gamedata.base: Slaver Caravan Guard 7..14, Slaver Heavy Guard 0..1 | same |
| 5.9 | Caravans end when Longen / Queen dies / no nomad town left | NOT FOUND | world-state links not traced | - |

## 6 Research and artefacts

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 6.1 | Eight branches | CONFIRMED | RESEARCH category values: Core, Crafting, Defence, Electrics, Farming, Industry, Smithing, Training (Electrics, not power) | same eight names |
| 6.2 | Tech Level 2..6 cost 6 books, 10 books, 4 ancient, 8 ancient, 2 AI cores | CONFIRMED | RESEARCH Tech Level 2..6 (2008, 2090..2093-gamedata.base): Book 6, Book 10, Ancient Science Book 4, Ancient Science Book 8, AI Core 2 | same |
| 6.3 | Tech Level times 1.2, 3.9, 8.1, 15.8, 27.4 h | CONFIRMED | listed time 4, 10, 16, 24, 32 x research rate 0.3 x level increase rate 1.3^(level-1): 1.2, 3.9, 8.1, 15.8, 27.4 | constants same (0.3, 1.3) |
| 6.4 | Operator factor, bench efficiency, bench stacking (1-0.6^k)/0.4 | NOT FOUND | engine code; bench efficiency values below are data | - |
| 6.5 | Bench table: Small 3 materials 85%; II/III 10/20 plates, power 0/10, 90/95%; IV/V/VI 25/30/35 plates, power 15/25/30, 100/105/110% | CONFIRMED | BUILDING Small Research Bench 1875: build materials 3, output rate 0.85; Research Bench II 2006, III 2079, IV 2084, V 2085, VI 2086: plates 10, 20, 25, 30, 35; power 0, -10, -15, -25, -30; rate 0.9, 0.95, 1.0, 1.05, 1.1 | same |
| 6.6 | Artefacts: Book 300 2x2, Ancient book 5,000 2x2, Engineering 8,000 2x2, AI core 25,000 4x4 | CONFIRMED | ITEM values 300, 5000, 8000, 25000; footprints 2x2, 2x2, 2x2, 4x4; artifact flag true | same values and footprints |
| 6.7 | Projects and units: Book 77 / 236, Ancient 35 / 83, Engineering 11 / 19, AI core 16 / 32 | CONFIRMED | RESEARCH cost refs summed over 181 records: exactly 77 / 236, 35 / 83, 11 / 19, 16 / 32 | 1258 records: Book 442 / 2590, Ancient 124 / 354, Engineering 72 / 161, AI Core 67 / 118 |
| 6.8 | Placed at world start: 160 ancient books, 30 engineering, 37 AI cores | CONFIRMED | ARTIFACTS 44877-rebirth.mod items: Ancient Science Book 160, Engineering Research 30, AI Core 37 | same 160 / 30 / 37 |
| 6.9 | Start quota: 29 expert and 24 master armours, 6 crossbow kinds (2 each), 16 robot limbs, 7 unique weapons | CONFIRMED | ARTIFACTS 44877-rebirth.mod: armours 29, armours hq 24, crossbows 6 (2,2), robotics 16, weapons 7 | armours 90, hq 83, crossbows 8, robotics 36, weapons 9 |
| 6.10 | Five farming projects consume 2 units of a crop | CONFIRMED | RESEARCH Wheatstraw, Cactus, Riceweed, Hemp, Cotton Farming: each 2 crop units (plus 2 books) | 6 projects consume crops |
| 6.11 | 181 research records; 74 bench projects in base file (36 without prerequisite) plus about 71 from rebirth.mod | CONFIRMED | 181 records: gamedata.base 88 (14 blueprint-only -> 74; 36 of the 74 without requirements), rebirth.mod 92 (71 not blueprint-only) | 1258 records |
| 6.12 | Gates: Heavy Foundations 1 engineering; Steel Bars 1 ancient book; Hydroponics 1 AI core at bench V | CONFIRMED | RESEARCH Heavy Building Foundations: Engineering Research 1; Steel Bars: Ancient Science Book 1; Hydroponics: AI Core 1, level 5 | same |
| 6.13 | Blueprints learned by right-click with a worn backpack closed first [help] | CONFIRMED | locale main.pot: close the backpack first; right click the blueprint to learn it | same text |
| 6.14 | Blueprint prices: 22 weapon groups from 1,500 (sabres) to 20,000; Katanas 10,000, Nodachi 15,000, Desert Sabre 12,000 | CONFIRMED | RESEARCH blueprint only with money: 22 weapon groups, Sabres 1500 ... Exotic Weapons 20000; Katanas 10000, Nodachi 15000, Desert Sabres 12000 | 469 research records with money; Katanas 10000, Nodachi 17500 (Greater Nodachi 15000), Desert Sabres 12000, many added |
| 6.15 | Advanced Outpost 15,000; bolts 400..1,000; Advanced Harpoonery 25,000 or researched | CONFIRMED | RESEARCH Advanced Outpost Blueprints money 15000; Bolts Regulars 400, Heavies 1000, Longs 1000; Advanced Harpoonery money 25000 or 1 Ancient Science Book, level 4 | same values |
| 6.16 | Hydroponic crop research: 1 ancient book each, or 2 for wheat and 4 for others | CONFIRMED | RESEARCH Hydroponic Wheatstraw: Ancient Science Book 2; Riceweed 4; Vegetables 4; Hemp 4 (all level 5). The 1-each claim is wrong | same |

## 7 Crafting

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 7.1 | Craft time = recipe hours / (output mult x 2.0 x efficiency) | CONFIRMED | CONSTANTS production speed 2.0 (efficiency 0.5..1.4 by skill is engine code) | production speed 2.0 |
| 7.2 | Chains: 2 raw stone = 1 building material; 4 plates = 1 steel bar; 1 copper = 1 component; alloy = copper + plates | CONFIRMED | ITEM ingredients: Building Material = Raw Stone 2; Steel Bars = Iron Plates 4; Electrical Components = Copper 1; Copper Alloy Plates = Copper 1.5 + Iron Plates 1; Iron Plates = Raw Iron 1 | same |
| 7.3 | Medical recipes cloth/hemp: basic 1/0, standard 1/1, advanced 1.5/2, splint 2.5/1, advanced splint 3.5/2, sleeping bag 8/0; repair kit 1 steel bar + 0.5 robotics | CONFIRMED | ITEM ingredients: Basic FAK Fabrics 1; Standard 1 + Hemp 1; Advanced 1.5 + 2; Splint Kit 2.5 + 1; Advanced Splint 3.5 + 2; Sleeping Bag Fabrics 8; Skeleton Repair Kit Steel bars 1 + Robotics Components 0.5 | recipes same; Fabrics price doubled, so kit prices about x2 (Basic FAK 74 -> 149) |
| 7.4 | Quality grades: Prototype 5, Shoddy 20, Standard 40, Good 60, Expert 80, Master 95; weapon thresholds | NOT FOUND | engine code; no grade table in records or fcs_enums.def | - |
| 7.5 | Crafting income: repair kit nets about 2,274; chain sheet about 584; steel refinery about 51 bars (about 33,000) a day | CONFIRMED | derived: Repair Kit 4341 - (1 steel bar 648 + 0.5 x 2838) = 2274; Chainmail Sheets 2527 - 3 x 648 = 583; 51 x 648 = 33048 | Repair Kit 4695 (inputs 648 + 0.5 x 3175: net 2459) |
| 7.6 | Item furnace melts goods back into iron | NOT FOUND | Item Furnace exists (4 plates, no operator); melt rule is engine code | - |

## 8 Farming and food

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 8.1 | Farm table: Wheatstraw 22 h / 48 h / water 2..5 / fit 0.5-1-0 / 25-50-75-100 plants | CONFIRMED | FARM_DATA Wheat Farm 25/50/75/100: growth 22, harvest time 48, consumption 2/3/4/5, arid 0.5 green 1 swamp 0 | growth 110, harvest 96, water 1.5/3/4.5/6 (growth x5, window x2, MEGA Item Integration Patch) |
| 8.2 | Cotton 26 h / 16 h / water 10 / 0-1-0 / 30-60-90-121 | CONFIRMED | FARM_DATA Cotton Farm Type 30/60/90/121: growth 26, harvest 16, water 10, green 1 | growth 130, harvest 32, water 5/10/15/20 |
| 8.3 | Cactus 24 h / 64 h / water 2 / 1-0-0 / 16-32-48-64 | CONFIRMED | FARM_DATA Cactus Farm Type 16/32/48/64: growth 24, harvest 64, water 2, arid 1 | growth 120, harvest 128, water 1/2/3/4 |
| 8.4 | Hemp 18 h / 48 h / water 5 / 0.4-1-1 / 25-40-64 | CONFIRMED | FARM_DATA Hemp Farm Type 25/40/64: growth 18, harvest 48, water 5, arid 0.4 green 1 swamp 1 | growth 90, harvest 96, water 5/8/12.8 |
| 8.5 | Riceweed 15 h / 12 h / water 10 / 0-0-1 / 25-55-81; Greenfruit 20 h / 12 h / 10 / 0-1-0 / 20-35-49 (2 harvests) | CONFIRMED | FARM_DATA Seaweed Farm Type 30/55/81 (25/55/81 plants): growth 15, harvest 12, swamp 1; Zuchini Farm Type 20/35/49: growth 20, harvest 12, green 1, output per plant 2 | growth 75 and 100, harvest 24, water 5..12.25 |
| 8.6 | Harvest chance = clamp(0.5 + 1.5 x Farming/100) x climate x fertility; field time 1.2 x plant hours / fertility | NOT FOUND | engine code; fertility effect 0.25 per crop is data | - |
| 8.7 | Hydroponics: 10 power; 4 plates + 2 components + 10 crop; 20 plants (hemp 10); 10..15 h | CONFIRMED | BUILDING Hydroponic Wheatstraw/Riceweed/Vegetables/Hemp: power -10, Iron Plates 4, Electrical Components 2, crop 10; FARM_DATA indoor: Wheat 20 plants 14 h, Seaweed 20 / 10 h, Zuchini 20 / 15 h, Hemp 10 / 10 h (Cotton 10 / 18 h) | indoor growth x5 (70, 50, 75, 50); research per crop unchanged |
| 8.8 | Hemp growing or processing is a crime in United Cities lands | CONFIRMED | ITEMS_CULTURE empire illegal buildings: Hemp Farm L/M/S, Hemp Processor, Biofuel Distillery (Hemp), Hydroponic Hemp | same six |
| 8.9 | Food nutrition: ration 125, foodcube 75, gohan 75, dustwich 70, meatwrap 50, bread 30, veg 25, rice bowl 25, chewsticks 20, dried meat 15, raw meat 15, foul meat 10 | CONFIRMED | nutrition = ITEM charges x CONSTANTS food quality mult 0.5: charges 250, 150, 150, 140, 100, 60, 50, 50, 40, 30, 30, 20 | food quality mult 0.5; charges edited: Bread 48 (24), Foodcube 120 (60), Gohan 270 (135), Dustwich 90 (45), Meatwrap 180 (90), Cooked Vegetables and Rice Bowl 136 (68), Chewsticks 48 (24), Ration 240 (120) |
| 8.10 | Dried fish 20, grand fish 15, thinfish 10 nutrition | DIFFERENT | Dried Fish, Grand Fish, Thinfish: charges 50 each = 25 nutrition | Dried Fish 12, Grand Fish 20, Thinfish 23 |
| 8.11 | Food shop prices 1,143 / 874 / 444 / 730 / 658 / 488 / 318 / 186 / 152 / 78 / 60 / 1 | CONFIRMED | computed 1141, 873, 438, 729, 657, 487, 318, 180, 152, 78, 60, 1 (within 3%) | Ration 1440, Foodcube 600, Gohan 1350, Dustwich 360, Meatwrap 900, Bread 144, Cooked Veg 544, Rice Bowl 544, Chewsticks 144, Dried Meat 96, Raw Meat 96 |
| 8.12 | Food recipes: foodcube = bread + 8 greenfruit; gohan = 8 greenfruit + 10 rice; dustwich = bread + 8 cactus; meatwrap = bread + raw meat; veg = 8 greenfruit + water; rice bowl = 10 rice + water; chewsticks = 8 cactus + water | CONFIRMED | ITEM ingredients: Foodcube Bread 1 + Greenfruit 8; Gohan Riceweed 10 + Greenfruit 8; Dustwich Bread 1 + Cactus 8; Meatwrap Bread 1 + Raw Meat 1; Cooked Vegetables Greenfruit 8 + Water 1; Rice Bowl Riceweed 10 + Water 1; Chewsticks Cactus 8 + Water 0.25 | Gohan = Rice Bowl + Cooked Vegetables; Meatwrap Bread 2 + Raw Meat 4; Cooked Veg Greenfruit 10; others same |
| 8.13 | Stove 2 plates, 2 power; research Cooking 1 book, Baking 2, Desert Cooking 3, Advanced Cooking 2 | CONFIRMED | BUILDING Cooking Stove: Iron Plates 2, power -2; RESEARCH Cooking Book 1, Baking Book 2, Desert Cooking Book 3, Advanced Cooking Book 2 | same |
| 8.14 | Drinks: Hashish 5 hemp + water; Grog 20 wheatstraw; Sake 20 rice; Cactus Rum 20 cactus | CONFIRMED | ITEM ingredients: Hashish Hemp 5 + Water 1; Grog Wheatstraw 20 + Water 1; Sake Riceweed 20 + Water 1; Cactus Rum Cactus 20 + Water 1 | same recipes |
| 8.15 | Hunger: 60 game hours per 100 points | CONFIRMED | CONSTANTS starvation time 60 | starvation time 60 |
| 8.16 | Eats below 250 of 300; one bite at most 50 | NOT FOUND | no such constants in CONSTANTS | - |
| 8.17 | Hunger multipliers: Greenlander 1, Scorchlander 0.9, Shek 1.25, Hive 0.5..0.6, Skeleton 0; pack beast eats about 2 people | CONFIRMED | RACE hunger rate: Human 1.0, Sundemon 0.9, Shek 1.25, Hive 0.5, Hive Soldier Drone 0.6, Skeleton 0.0; Garru 2.1, Bull 2.0 | same rates |
| 8.18 | Work hunger: mines 1.2x | CONFIRMED | BUILDING_FUNCTIONALITY hunger rate 1.2 on Stone Mine records | same |
| 8.19 | Work hunger: seated work 0.66x | NOT FOUND | not found (CONSTANTS bed hunger rate 0.33 only) | - |

## 9 Base building

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 9.1 | Shells: Small shack 5; Storm house / Longhouse 16 / 24; door 12 / 16; Outpost III / IV 20+20 / 30+30 alloy, doors 40 / 50 | CONFIRMED | BUILDING Small Shack 4092-TwoStorey.mod: build materials 5; Storm House Door: 16; Outpost s-III: Copper Alloy Plates 20 + Building Material 20; s-IV: 30 + 30; Outpost Door III 40, IV 50. Longhouse 24 and shack door 12 not traced | Outpost s-IV with Stairs: build materials 150 with alloy 30 + BM 30 (vanilla 300 with no list); doors power -1 -> 0 |
| 9.2 | Shell research: Small House 2 books; medium shells 6 books; large shells and outposts III/IV 1-2 engineering | CONFIRMED | RESEARCH Small House Book 2; Medium Building Shells Book 6; Large Building Shells Engineering Research 1; Heavy Building Foundations 1; Outpost Type III and IV Engineering Research 2 each | same |
| 9.3 | Storage stack multipliers (crop store x250, ore x100, ...) | NOT FOUND | BUILDING has no such field in fcs.def (only storage size and item limit) | - |
| 9.4 | Bed 1 material + 4 cloth, heals 8x; camp bed 4x; prisoner cage 5 plates; corpse furnace 8 plates, 1 worker | CONFIRMED | BUILDING Bed: Building Material 1 + Fabrics 4, output rate 8; Camp Bed rate 4; Prisoner Cage Iron Plates 5; Corpse Furnace Iron Plates 8, max operators 1 | same |
| 9.5 | Build hours = materials / (speed x option x 6.0 x lerp(Engineering)); demolishing returns 60..100% | CONFIRMED | CONSTANTS build speed 6.0; min dismantle materials percentage 60 | build speed 6.0; min dismantle 100 (return fixed at 100%) |
| 9.6 | Wall table: materials 1/2/3/4/5; gate 5/10/15/20/10; gate durability 15/30/60/90/120; turret bonus 1/0/10/20/30 | CONFIRMED | BUILDING Makeshift Wall 1, Defensive Wall II 2, III 3, IV 4, V 5; gates Makeshift 5, III 15, V 10; gate doors II 30, III 60, IV 90, V 120; wall output rate III 10, IV 20. Crude door 15, II gate 10, IV gate 20, bonuses 1/0/30 not traced | Wall V gate 25 materials (vanilla 10); other wall pieces same |
| 9.7 | Wall research: crude 2 books, II 6 books, III 3 engineering, IV 4 engineering, V none | CONFIRMED | RESEARCH Makeshift Walls Book 2; Defensive Walls Book 6; Large Defensive Walls Engineering 3; Strong Defensive Walls Engineering 4; no research enables Wall V | research Ultimate Defensive Walls enables Defensive Wall V (and its pieces): wall V is buildable |
| 9.8 | Turrets: crossbow mounts 55 / 75 no power; harpoons 75 / 90 / 80 / 50 per bolt; draw 3, 5, 5, 10 | CONFIRMED | BUILDING output rate: Mounted Crossbow 55, mkII 75 (power 0); Harpoon Turret 75 (power 3), MkII 90 (5), Double-Barrel 80 (5), Multi-Barrel 50 (10) | same; light variants Mounted Crossbow mkII [light] power 4, Harpoon MkII [light] power 9 |
| 9.9 | Gate hit formula, shot formula, aim error | NOT FOUND | engine code | - |
| 9.10 | Water: Well I 5 materials 75%; II 6 + 4 plates, 8 power, 100%; III 9 + 6 plates, 10 power, 125%; research 2 books / 1 ancient; rain collector 4 plates, 3 books, power 0; tank 3 plates | DIFFERENT | BUILDING Well 1921: build materials 5, rate 0.75; Well II 1925: BM 6 + plates 4, power -8, rate 1.0; Well III 1924: BM 9 + plates 6, power -10, rate 1.25; Rain Collector 97583-Newwworld.mod: plates 4, power -1 (z says 0); Water Tank plates 3; research Wells II Book 2, Wells III Ancient 1, Rain Collector Book 3 | Water Tank 12839 renamed Small Water Tank, plates 2; wells same |
| 9.11 | Power: wind turbine small 25, wind generator 50, wind II 100; fuel generator 40, II 100; battery 40 output, 60 capacity | DIFFERENT | BUILDING power output: Wind Generator 50, Wind Generator II 100, Small Generator 40, Generator II 100, Battery Bank 40 / capacity 60. Small Wind Generator 40636-Newwworld.mod: output 0 (25 not found) | same; Wind Generator II adds Copper 5 and 6 components |
| 9.12 | One fuel lasts about 3.67 h at full load | CONFIRMED | BUILDING_FUNCTIONALITY Power: production mult 0.00125 (fcs.def: 0.01 = half an hour), consumes Fuel; gives about 4 h | same 0.00125 |
| 9.13 | Draw examples: harpoon turrets 3..10, wells 8..10, benches 10..30, stove 2, hydroponics 10 | CONFIRMED | power output values above: turrets -3..-10, wells -8, -10, benches -10..-30, stove -2, hydroponics -10 | same |
| 9.14 | Raid dice every 6 h; attack phase 4 h; rout below 20%; retreat cleared 3 h | NOT FOUND | engine code, no data fields | - |
| 9.15 | Camping items create no player base and draw no raids | NOT FOUND | engine behaviour | - |

## 10 Raids and visits (FACTION_CAMPAIGN)

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 10.1 | United Cities tax: 50%/day, collector + about 3, repeats 4..5 days | DIFFERENT | Empire Visit TaxMan 61061-Dialogue.mod: chance 0.15, near 1000, far 2500, forces 4, repeat 99999. The 0.5 chance belongs to Traders Guild Visit TaxMan | chance 0.15; adds target tech level >= 1 (town size level) |
| 10.2 | UC evasion force 15%, 30 men | DIFFERENT | Empire Assault Tax Evasion (trigger) 61063-Dialogue.mod: chance 0.15, forces 20 | same |
| 10.3 | Traders Guild: 3+ people, 50%/day, diplomat + 5, hostile, 15% second wave | CONFIRMED | Traders Guild Visit TaxMan 61568-Dialogue.mod: chance 0.5, population min 3, forces 5, hostile; TaxMan 2 61753: chance 0.15 | same; target tech level >= 1 |
| 10.4 | Shek tribute: 5+ people, about 15%/day, within about 1 km, party 5 | DIFFERENT | Shek Visit Tribute 59668-Dialogue.mod: chance 0.1, population min 5, near 1000, far 2500, forces 4; 2nd trigger 61300: chance 0.15, forces 5 | same |
| 10.5 | Slave raid: 5+ people, about 15%, 2.5 km (none past 4), 8..16, 10 days | CONFIRMED | Slave raid 95532-Dialogue.mod: chance 0.15, population min 5, near 2500, far 4000, forces 20, repeat 10 | same; target tech level >= 1 |
| 10.6 | Dust Bandits: within 2 km (none past 4.5), about 20% | CONFIRMED | dustbandit Invasion with demands 16854-gamedata.base: chance 0.2, near 2000, far 4500, forces 10, repeat 15 | same; target tech level >= 1 |
| 10.7 | Black Dogs shake-down about 4,000 per 2 days | NOT FOUND | Black Dog Visit 96522-Dialogue.mod: chance 0.1, near 2000, far 4000, forces 8, repeat 15; contract lines 'Two days [4000 cats]' 5079-gamedata.base exist, the faction link was not traced | same |
| 10.8 | United Cities tax 3,000 a week | CONFIRMED | dialogue lines 60471, 60472, 60474 (3,000 Cats, weekly); overdue 4,500 (60533, 95463) | same texts |
| 10.9 | Joining Traders Guild 100,000 or 75,000 | CONFIRMED | TAKE_MONEY 100000 on line 59224, 75000 on 59232 (text Okay, sign me up); faction link not traced | 59224: two entries of 100000; 59232: 100000 and 50000 |
| 10.10 | Raid options: size and frequency [help] | CONFIRMED | locale main.pot: Town raid events: size, frequency | same |

## 11 Recruitment and squad

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 11.1 | Bar hires about 3,000..7,500 | CONFIRMED | TAKE_MONEY on hire lines in gamedata.base: 1740, 1760, 1769 (6000), 1747 (7500); the 3000 end not traced to a hire line | same amounts |
| 11.2 | Unique recruits: Red about 150, Ayres 300, Green Finger 2,000, Kang 6,000, Chad 9,000 | NOT FOUND | only Green Finger found (advance of 2000 Cats, lines 50486, 50490); Red character carries wages 400; Ayres, Kang, Chad not traced | - |
| 11.3 | Goat Cornelius about 14,000, 7,000 on a good branch (other page 15,000 / 7,500) | CONFIRMED | text 14,000 Cats on lines 10663, 10665, 49528; 7000 Cats on line 11969; the 15,000 / 7,500 version has no match | - |
| 11.4 | Squad limits: faction 30, squad 20, 10 squads | CONFIRMED | CONSTANTS max faction size 30, max squad size 20, max squads 10 | max faction size 256, max squad size 50, max squads 20 |
| 11.5 | Mercenary wage 2,000; Mercenary Guild squads 5..9 | CONFIRMED | CHARACTER Mercenary and Mercenary captain: wages 2000; SQUAD_TEMPLATE Mercenary wanderers 43388-rebirth.mod: captain + Mercenary 3..5 + heavy 1..3 = 5..9; Mercenary guild 5462: 5..7 | same |
| 11.6 | Hire contracts: escort about 1,000..2,000/day, base guard about 1,000/day up to 8 days | CONFIRMED | contract lines in gamedata.base: 6 h 500, half day 1000, one day 2000, two days 4000 (5076..5079); 2, 4, 6, 8 days 2000, 4000, 6000, 8000 (5477..5480); 1 day 2000, 2 days 4000 (5471, 5473). Faction attribution not traced | lines 5471, 5473, 5477, 5480 carry other effect entries: 6000+6000, 12000+12000+4000, 12000+2000, 48000+48000+8000 (Social lives mods) |
| 11.7 | Dialogue recruitable test: faction under 30, skill under 25, class | NOT FOUND | engine code (DC_IS_RECRUITABLE enum only) | - |
| 11.8 | Amateur Recruit, Import, wages on records | NOT FOUND | not traced | - |

## 12 Backpacks and animals

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 12.1 | Backpack table (grid, weight, contents 50%, melee, speed, stealth, value): Small 8x8 1 kg -2 0.95 0.85 1,000; Medium 10x14 4 kg -5 0.9 0.5 1,500; Large 12x20 8 kg -10 0.8 0.25 3,000; Thieves 3,000 / 5,000; Wooden 800; Trader 2,500 / 4,500; Scavenger basket 250; Garru / Bull 20x20 6 kg 10% 2,000 | CONFIRMED | CONTAINER records (576, 635, 1012, 1288, 46036, 46042, 1498, 1499, 45554, 4002, 43948): every row matches grid, weight, encumbrance effect (0.5, 0.4, 0.7, 0.1), combat skill bonus, speed mult, stealth mult and value | same; Trader's Wooden Backpack encumbrance 0.4; Medium backpack (colored) set to the standard medium values |
| 12.2 | Stack bonus: goods reach 9 in wooden, 6 in trader and Garru, 5 in bull packs | DIFFERENT | CONTAINER stackable bonus minimum: Wooden 3, Trader's Wooden 3, Trader medium and large 2, Garru 1, Bull 1, others 1 | same |
| 12.3 | Animal prices, growth time | NOT FOUND | z also lists as not found; animal records carry no price | - |

## 13 Map page (money, goods, base, hunger)

| # | Claim | Verdict | Data (vanilla) | After merge |
|---|---|---|---|---|
| 13.1 | map 6: trade goods full, loot and stolen about half, used gear about a quarter | CONFIRMED | see 2: loot 0.5, gear 0.25, trade item flag | same constants |
| 13.2 | map 10: six tech levels in eight branches | CONFIRMED | Tech Level 2..6 records, 8 categories | same |
| 13.3 | map 5: 300 hunger, about 60 h per 100; race rates | DIFFERENT | starvation time 60 and race rates confirmed; 300 maximum and 250 / 200 / 100 thresholds not in data | same |
| 13.4 | map 4: beds heal 8x, camp beds 4x | CONFIRMED | Bed rate 8, Camp Bed rate 4 | same |

## Counts

Rows 152: CONFIRMED 103, DIFFERENT 17, NOT FOUND 32.
