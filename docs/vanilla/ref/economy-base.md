# Vanilla reference: economy, production, base, squad
Descriptive notes on unmodded Kenshi 1.0.x, collected 2026-11-27. Goes deeper than `../world-and-economy.md`.
Body and medicine, factions, law, slavery rules, places, creatures, races and starts are covered elsewhere.
## Sources and marks
- [z:slug] = https://kenshi.zone/en/slug, a data-oriented reference site, not official. Several slugs: [z:a, b].
- [help] = the game's own help, tooltip and description texts (locale en_GB).
- [AD] = Steam guide "Kenshi - Guide" by Ace Dreamer, https://steamcommunity.com/sharedfiles/filedetails/?id=2359162973
- [GoP] = base guide by Ironslasher, https://gamerofpassion.com/in-depth-kenshi-guide-on-base-building/
- (data) = the page says it read the value in game data or code; not re-checked here. (players) = player measurement or account. (?) = the source itself calls it uncertain or inferred. Untagged [z] statements carry no stated basis.
## Money
- The currency is the cat; picked-up cats merge into the total; a "string of cats" item is worth 25 (guide said 10; data: 25, String of Cats) [z:economy].
- There are no quest rewards; income is selling things, hand-ins and shop counter sales [z:money-making].

| Source | Amount per run or unit (players unless marked) [z:money-making] | Needs |
|---|---|---|
| Loot after guards or factions fight bandits | several thousand per group | a town with guards or a battlefield |
| Selling captured people to slavers | about 400 for a vagrant; 500..2500 by stats (not in data; engine-internal) [z:slavery] | carrying the body |
| Copper mining | depends on town price | a vein; iron sells for half of copper |
| Random bounties | about 2,000 | police station |
| Drink loop between regions | about 7,000 per loop | travel |
| Hashish smuggling | up to 12x base price | passing searches, a buyer |
| Theft of blueprints and drink | several thousand per item | Stealth, Thievery, Lockpicking |
| Beak Thing eggs | 4,200 each, 6 kg (data) | nest runs |
| Ruin loot: processors, power cores, robot parts | 6,000 / 3,000 / 2,838..4,341 (guide said 1,944..; data: Robotics Components 2,838, Skeleton Repair Kit 4,341; 1,944 = 3 steel bars) | combat |
| Leviathan pearl; Fog Prince head | 12,000 (data); about 6,000 | heavy combat |
| Named bounties | 20,000..100,000 | heavy combat |
| Crafted goods | see "Crafting" | a base or town house |
Also: take the repeatable hand-in of a rooftop-caged attacker (Drinlin) [z:money-making]; Rebirth shopkeeper pays 500 per
person or +1 Holy Nation relation (not traced in data) [z:slavery]. Dust King about 50k and Fog Prince heads about 6k [GoP].
## Prices
- Item without a recipe: value field x 0.6 (food crops 0.5). Item with a recipe: sum of materials x (1 + profit rate, mostly 0.2); its own value is ignored (data) [z:economy, trade-goods in item-trade-goods]. Artefacts take no multiplier.
- Examples: Stone 36, Copper 180, Building Materials 108, Electrical Components 216, Bread 488, Hashish 144 [z:economy].
- Trade goods (ore, metals, parts, medical kits, drink, drugs, books, fuel, water, cloth) sell at the buy price. Weapons, armour, backpacks, maps and crossbows are not trade goods [data]. Cooked food is a trade item (guide said it is not [z:item-trade-goods]; data: trade item true on Bread, Foodcube, Gohan, Dustwich, Meatwrap, Cooked Vegetables, Rice Bowl, Chewsticks, Dried Meat, Raw Meat, Ration Pack).
- Sale discounts: loot 0.5; weapons, armour 0.25; player-made weapons and armour 0.25 [data]; blueprints 0.25 and faction uniforms 0.3 both buying and selling (not in data; engine-internal) [z:economy, item-blueprints].
- Stolen items sell at a further 0.5, trade goods included [z:item-trade-goods] (no separate factor in data; stolen goods fall under the loot constant 0.5).
- Final price = base x town multiplier x loot discount x charge ratio x trader multiplier x culture multiplier (formula engine-internal). Trader multiplier is set per squad: of 327 trading squads 316 use 1.0, 7 use 0.5, 4 use 0.25 (guide said 315 at 1.0, the rest also including 1.5 [z:economy]; data: buy mult on squad records).
- Town multiplier: drawn per town for 75 listed goods, 0.7..1.3, clamped toward neighbouring towns so near towns have near prices; weapons and armour are exempt (not in data; engine-internal) [z:item-trade-goods]. New games shuffle prices slightly [z:food-medicine].
Trade cultures (data) [z:economy]; a town's culture is checked first, then its faction's. Contraband is part of a culture.

| Culture | Multipliers | Contraband |
|---|---|---|
| Empire (United Cities, Traders Guild) | Hashish 12x, Bloodrum 4x, Hemp 4x, Sake 1.5x | Hashish, Bloodrum, Hemp |
| Free Traders (own record "more worldly") | as Empire | as Empire (guide said plus hemp growing; data: Empire bans it too); shorter forbidden list, 11 vs 15 |
| Empire Southwest (17 places, layered on top) | Hashish 5x, Hemp 3x | as underlying culture |
| Empire Lawless (Tech Hunters, Anti-Slavers, Scavengers) | none; narrower stock | none |
| Shek | Hashish 3.5x | Hashish |
| Holy Nation | Hashish 4x | Hashish, ancient science books, AI cores |
| Swampers and allied outlaws | Hashish 1x, Hemp/Sake/Rice 0.75x, Bloodrum/Bread 1.25x | none |
| Slave Traders | Hashish 6x, Bloodrum 4x, Hemp 4x, Sake 1.5x; minerals 0.5x, crops 0.4x | Hashish, Bloodrum, Hemp |
- Grog has no culture multiplier [z:economy]. Its base price is about 1,155, Bloodrum 1,328, Cactus Rum 520, Sake 428 [z:food-medicine]. "Medical Supplies" is a pure trade good (about 120).
- Ordinary traders do not take contraband where it is banned; the high price is a black market price [z:economy].
- United Cities gate guards search backpacks; refusing is a 4,000 bounty; a backpack stored in the inventory, not worn, is said to pass (players) [z:economy].
- Copper at a Hive settlement reached about 175 per ore [GoP].
## Shops, cash, restocking
- Most shops are closed at night [help]. Shop signs show with ALT [help].
- Trader cash: if a fixed value is set, about +/-40% around it; otherwise 0.25 x new stock value, clamped 3,000..25,000 (formula not in data; engine-internal); 322 of 327 trading squads use the second rule (vendor money 0) [z:economy].
- Restock amount = max(1, round(0.8..1.2 x total x weight)); totals are commonly 15..100 per list (data) [z:economy].
- Restock interval in game hours: mostly 24; also 6, 12, 48, 72; very large values mean never (data) [z:economy].
- A town shop with stock left is also said not to restock by itself; wandering caravans keep arriving with new goods and cash [z:economy]. See "Disagreements".
- Resident NPCs receive money once, at first load (video account, ?) [z:money-making, item-public-sales-tech].

| Shop or trader | Restock | Stock per restock | Cash |
|---|---|---|---|
| General store (Shek, north) [z:general-shop] | 24 h | 150 (guide said about 180, 30 of them trade goods; data: Shop trade Shek 150, Shop trade adv 180) | by rule above |
| Empire general store [z:general-shop] | 12 h | about 400 | by rule above |
| Travel Gear, Tech Hunters [z:travel-gear] (no such squad name in data) | 24 h | up to 100: books, kits, backpacks, maps | owner pockets 200..2,000 |
| Farm shop, Free Traders [z:farm-shop] | 12 h | 180..270 crops, animals, pack bags | near 3,000 (?) |
| Hive village trader [z:hive-trader] | 6 h | up to 150; open day and night; takes stolen goods | not given |
| Great Library, Black Scratch [z:books-artifacts] | 15 h | up to 200, about 70% blueprints | not given |
| Slave shop [z:slave-shop] | 24 h | 20 items | always about 10,000 (not found in data) |
| Nomad animal shop [z:nomads] | 24 h | 12 | 1,000 |
| Shinobi trader [z:shinobi-thieves] | not given | half price both ways; takes stolen and illegal goods | by rule above (guide said 45,000; data: vendor money 0, Thieves Guild) |
| Ruin restock lists (artefacts) [z:books-artifacts] | 24 h .. about 104 days | by list | none |
- World state versions change shops: e.g. a starving Bark store or Travel Gear drops to 15 items per 48 h [z:general-shop, travel-gear]. Town overrides lay shops out afresh [z:town-overrides].
### Your own shop counter
- Needs Public Sales research (level 1, free, about 1.2 h) and a Shop Counter (4 building materials, indoors, 18x18, x4 stacks). Building and town must be public [z:item-public-sales-tech] [help].
- Passing NPCs buy from personal shopping lists: food, first aid, drink, drugs, splints, tools; not weapons or armour (players, ?). Buyer money is small and is not refilled, so sales are mostly cheap food [z:item-public-sales-tech].
- Customers do not take items flagged as combat loot; the shop stays unlocked and public; towns bring more traffic [GoP].
## Stolen goods and theft
- Stolen goods fetch half price and stolen items do not stack with clean ones [z:economy, hunger-food].
- The trade window shows a fencing chance on hover; selling to a trader of the victim's faction is usually caught [help]. Bar thieves buy anything without risk, for much less than merchants [help].
- Safe-sale chance p (not in data; engine-internal) [z:economy]: 1 if the trader takes stolen goods or the item is your own; 1.1 (always safe) if the trader's faction has under 50 relation with the owner faction and the town is not the owner squad's home; otherwise lerp(Thievery/100, 0.4, 1.25), x0.5 if the owner is the trader's faction, x0.5 if taken from the trader's own squad.
- Ordinary case caught: 60% at Thievery 0, 43% at 20, 26% at 40, 9% at 60, 0% from 70. With both halvings 90% at 0 and 75% at 70 [z:economy].
- Being caught stealing closes that shop to the whole player faction permanently (players) [z:money-making, getting-started].
- "Fencing" appears as a crime of 1,000 cats; theft 2,500; break-in 1,000; looting 500 [z:bounty-crime] (no crime table in data; engine-internal).
- Clearing the stolen mark: through your own specialised container (armour cabinet, crossbow cabinet, item furnace) (players, not confirmed in data) [z:economy, buildings]; or selling to the Shinobi trader and buying back [z:shinobi-thieves].
- Shinobi Thieves: 10,000 to join (data); half-price trader (open to members), fences usable without joining, free plastic surgery, beds, lockpick and assassination trainers, two thief backpacks and black-gear blueprints [z:shinobi-thieves]. Their towers stand in United Cities, Holy Nation, Shek and several free towns.
- Crops harvested while working a town's farm carry no stolen mark (not in data; engine-internal) [z:crafting].
## Trade caravans
Caravans are wandering squads; talking to the front member opens trade in the wild [z:caravan-trader-boss].

| Caravan | Party | Goods | Comes to a player base | Ends when |
|---|---|---|---|---|
| Traders Guild | boss, 7..11 guards, 1..3 Garru | 45..50 items, daily: kits, rations, food, cloth, electrics | about 20%/day if not enemy, 4 days apart, also beyond 10 km | Longen dies |
| Holy Nation, north-west | boss, 5..10 guards, 1..3 pack bulls | as above | not given | not tied to Longen |
| Free Traders (one) | Harmothoe, 8..10 guards, 2 Garru | farm trade | not given | another boss replaces her (?) |
| Western Hive, 3 kinds | prince, 8..10 workers, 2..3 Garru | materials (200), crops (200); cheap prosthetics; survival kind: guide said about 120 a day, data: no such squad (base caravan fill 0) | materials 10%/day; crops chance 1.0, within 4..8 km, hostile town assault (guide said about 10%, if not enemy; data: Merchant Hive visit); both 4 days apart | Western Hive Queen dies |
| Nomad beast trader | trader, 8..10 nomads, Garru, bulls, dog, goats | live animals | about 5%/day within 6 km, none past 11 km, 5 days apart | no nomad town left |
Sources: [z:caravan-trader-boss, traders-guild, free-traders, hive-caravan-boss, nomads, nomad-animal-trader].
- Guild caravan boss carries 2,000..8,000 and buys bread, hacksaws, medical supplies, cactus rum, high-grade kits.
- Following trade caravans for protection is described in `../world-and-economy.md`.
- Slave caravans (leader, 7..14 guards) take people rather than trade goods [z:slave-traders].
## Research and artefacts
- A research bench stands inside a building; someone must sit at it; Science sets the speed; projects can be queued [help]. Eight branches: core, crafting, defence, electrics, farming, industry, smithing, training [z:research].
- Tech Level projects unlock the next bench: L2 6 books; L3 10 books; L4 4 ancient science books; L5 8 ancient; L6 2 AI cores. About 1.2, 3.9, 8.1, 15.8, 27.4 game hours (data) [z:research].
- Time = listed time x 0.3 / research speed option x 1.3^(level-1). Operator factor 0.5..1.4 by Science (1.0 at 55.6), times bench efficiency and power ratio. k benches give (1 - 0.6^k)/0.4 times one bench, ceiling 2.5 (operator, efficiency and stacking rules engine-internal) [z:research].

| Bench | Materials | Power | Efficiency |
|---|---|---|---|
| Small (cannot be upgraded) | 3 building materials | 0 | 85% |
| II / III | 10 / 20 iron plates | 0 / 10 | 90% / 95% |
| IV / V / VI | 25 / 30 / 35 iron plates | 15 / 25 / 30 | 100% / 105% / 110% |
| Artefact | Value | Use | Supply (data) |
|---|---|---|---|
| Book (2x2) | 300 | 77 projects, 236 books | shops restock it; common in houses |
| Ancient science book (2x2) | 5,000 | 35 projects, 83 base cost | 160 placed at world start; ruins; few holders |
| Engineering research (2x2) | 8,000 | 11 projects, 19 units | 30 placed; four workshop ruins (about 104-day restock) |
| AI core (4x4) | 25,000 | 16 projects, 32 cores | 37 placed; some bosses and ancient machines carry them |
Sources: [z:books-artifacts, item-research-artifacts].
- Five farming projects also consume 2 units of a crop [z:item-research-artifacts].
- The start-of-world quota ("artifacts") also places 29 expert and 24 master armours, 6 crossbow kinds (2 each), 16 robot limbs and 7 unique-grade weapons, into towns by a value cap; fixed random seed, so places repeat between new games. Placed again on Import; never respawns otherwise [z:books-artifacts, import].
- Renewable ancient books: the "Suspicious Lab" cannibal-bait spot, 24..48 h respawn [z:books-artifacts].
- Purchases named by guides: World's End, the Scraphouse by Black Desert City, Hive settlements, Tech Hunter posts [AD] [GoP]; [z:books-artifacts] finds no ordinary shop list for ancient books. See "Disagreements".
- Counts of projects: 181 records in total; 74 bench projects in the base data file (36 without prerequisite) plus about 71 more from rebirth.mod, which ships with the game; weapon and armour blueprints are separate [z:item-technology, item-tech-tree, research]. Repeatable projects cost more each time.
- Prerequisite gates named: Heavy Foundations (1 engineering) before large walls and outpost types III/IV; Iron Plates upgrades; Steel Bars (1 ancient book) before robotics and harpoons; Hydroponics (1 AI core, bench V) [z:research].
### Blueprints
- Learned instantly by right-click, with a worn backpack closed first [help]. Weightless 1x1 [z:item-blueprints].
- Cover most weapons (22 model groups), all armour, backpacks and crossbows, bolts, some furniture, tents, Advanced Outpost. Weapon groups run 1,500 (sabres) to 20,000 (foreign weapons): Katanas 10,000, Nodachi 15,000, Desert Sabre 12,000. Armour, backpack, crossbow blueprints cost 1.5 x the standard-grade item price (data) [z:item-blueprints].
- Advanced Outpost 15,000; bolts 400..1,000; Advanced Harpoonery 25,000 or researched [z:item-blueprints].
- Sold per faction: a faction's own weapon and armour shops carry its models [z:research, item-blueprints].
## Crafting
- A bench shows only what research or blueprints unlocked; jobs queue; workers and raw materials are needed; a full machine stops producing until emptied [help].
- Time = recipe hours / (output multiplier x 2.0 x efficiency), efficiency 0.5..1.4 by skill; weapons, prosthetics and crossbows can be up to 4 times faster than listed (data) [z:crafting].

| Chain | Steps | Skill trained |
|---|---|---|
| Stone | stone mine -> processor (2 raw stone = 1 building material); later a hybrid mine does both | Labouring |
| Iron | iron mine or drill -> iron refinery (plates) -> steel refinery (4 plates = 1 steel bar) | Labouring |
| Copper | mine -> electronics bench (1 copper = 1 component); alloy bench (copper + plates) | Science; Engineering |
| Cloth | cotton (or hemp after research) -> loom -> clothing bench; also chain, armour, medical, tents | Labouring |
| Leather | hides -> tanning rack -> leather armour bench | Armour smithing |
| Chain | raw iron -> chain sheet bench -> chain bench | Armour smithing |
| Heavy armour | armour plating -> heavy smithy | Armour smithing |
| Weapons | iron plates -> weapon smithy (upgradable twice) | Weapon smithing |
| Crossbows, bolts | separate benches | Crossbow smithing |
| Medical | cloth, hemp -> medical bench (3 or 6 plates; 5 or 10 power) | Field Medic |
| Robotics | components, plates, steel -> robotics and prosthetics benches | Robotics |
Sources: [z:crafting, money-making, food-medicine]. Drills and automatic looms or mines can run without workers.
- Item furnace melts unwanted goods back into some iron; fed by hand (melt rule engine-internal) [z:crafting] [AD].
- Medical recipes (cloth/hemp): basic kit 1/0, standard 1/1, advanced 1.5/2, splint 2.5/1, advanced splint 3.5/2, sleeping bag 8/0. Skeleton repair kit: 1 steel bar + 0.5 robotics component [z:food-medicine].
### Quality grades
- Armour grade follows Armour smithing, not research (not in data; engine-internal; untested in play) [z:crafting]:

| Skill | under 20 | 20..39 | 40..59 | 60..79 | 80+ |
|---|---|---|---|---|---|
| Base grade | Prototype (5) | Shoddy (20) | Standard (40) | Good (60) | Expert (80) |
| Chance of one grade up | (skill-5)/50 | (skill-20)/50 | (skill-40)/50 | (skill-60)/50 | (skill-80)/50 |
Top step Master (95).
- Weapons: research opens grade series, skill gates the model. Thresholds: Rusted Junk 5, Rusting Blade 10, Mid-Grade Salvage 15, Old Refitted 20, Refitted 25, Catun No.1..3 30/35/40, Mk I..III 50/55/60, Edge 1..3 70/75/80. Too little skill falls back to a lower model; a lucky roll can go one higher; failing all gives Rusted Junk (data) [z:crafting].
- Prosthetic grade depends on the maker's Robotics [z:crafting] [AD].
- Shop armour grade is set by faction, mostly very low [z:economy].
### Crafting income (players, base prices) [z:money-making]
- Repair kit nets about 2,274; chain sheet about 584; one steel refinery about 51 bars (about 33,000) a day.
- At Armour smithing 80: headscarf about 272 an hour; long and wrapped headscarf 139 and 106; wool hats and skin suits lose money. Desert Sabre cost about 675, sells 942 at lowest grade. Crossbows return little for 10 h of work.
## Farming and food
- Prospecting shows environment (arid, green, swamp share, fixed per region) and local water, fertility, stone, iron, copper; Science widens the scan [help] [z:base-building].
- A farm needs water and tending; skill sets speed and yield; ripe plants lose health if not harvested or dry [help].
- Farm sizes small to XL, upgraded in place. Harvest chance = clamp(0.5 + 1.5 x Farming/100, 0, 1) x climate fit x fertility (skill part caps at 33.3). Whole field time about 1.2 x plant hours / fertility (not in data; engine-internal) [z:crafting].

| Crop | Hours | Ripe window h | Water/day | Fit arid/green/swamp | Plants S..XL |
|---|---|---|---|---|---|
| Wheatstraw | 22 | 48 | 2..5 | 0.5/1/0 | 25/50/75/100 |
| Cotton | 26 | 16 | 10 | 0/1/0 | 30/60/90/121 |
| Cactus | 24 | 64 | 2 | 1/0/0 | 16/32/48/64 |
| Hemp | 18 | 48 | 5 | 0.4/1/1 | 25/40/64 |
| Riceweed | 15 | 12 | 10 | 0/0/1 | 25/55/81 |
| Greenfruit (2 harvests) | 20 | 12 | 10 | 0/1/0 | 20/35/49 |
- Hydroponics: indoors or roofs, ignores climate and fertility, 10 power, 4 plates + 2 components + 10 of the crop; first research 1 AI core, then each crop separately with ancient books: wheat 2, rice, greenfruit, hemp 4 each, level 5 [data] [z:buildings, crafting]. Plants per unit: wheat, rice, greenfruit 20 (2..3 harvests, 10..15 h), hemp 10 [z:crafting].
- Growing or processing hemp is a crime in United Cities lands [z:crafting]; hemp is also the fastest fuel crop [help].
- Rain collectors cannot use acid rain [z:buildings].

| Food | Nutrition | Shop price | Recipe, station [z:food-medicine, hunger-food] |
|---|---|---|---|
| Ration pack, ancient rations | 125 | 1,143 | not craftable; shops, caravans, ruins |
| Foodcube / Gohan | 75 | 874 / 444 | bread + 8 greenfruit / 8 greenfruit + 10 rice (no water); stove |
| Dustwich / Meatwrap | 70 / 50 | 730 / 658 | bread + 8 cactus / bread + raw meat; stove |
| Bread | 30 | 488 | wheat flour + water; bread oven (no operator, no power) |
| Cooked vegetables, rice bowl | 25 | 318 / 186 | 8 greenfruit or 10 rice + water; stove |
| Chewsticks | 20 | 152 | 8 cactus + water; stove |
| Dried meat / raw meat | 15 | 78 / 60 | raw meat on a free campfire |
| Dried fish, grand fish, thinfish | 25 each (guide said 20 / 15 / 10; data: charges 50) | 360 | bought or stolen only |
| Foul raw meat | 10 | 1 | butchering; only some Hive and animals eat it |
- Stove: 2 iron plates, 2 power. Research: Cooking 1 book (level 1), Baking 2 books, Desert Cooking 3, Advanced Cooking 2.
- Drink and drugs have no nutrition: Hashish 5 hemp + water; Grog 20 wheatstraw; Sake 20 rice; Cactus Rum 20 cactus (each plus water); Bloodrum is not player-made. All train Cooking except the hemp press (Science) [z:food-medicine, crafting].
- Food in inventories does not spoil [z:hunger-food]. Characters do not drink; water is an ingredient only.
- Eating is automatic below 250 of 300 hunger; a Greenlander loses 100 in about 60 game hours moving (hunger time option scales it); one bite is at most 50 and digests about 10 h without further loss (60 h is in data; thresholds, bite and digestion are not: engine-internal) [z:hunger-food].
- Squad members within range take food from a worn backpack [help] [z:hunger-food]; food stores and bread baskets are used by hungry characters directly [help] [z:food-medicine].
- Hunger multipliers: Greenlander 1, Scorchlander 0.9, Shek 1.25, Hive 0.5..0.6, Skeleton 0 [z:hunger-food].
- Guide figures for 30 Greenlanders: about 1200 nutrition per cycle (40 bread, 17 dustwiches or 16 foodcubes); one XL cactus farm about 64 cactus in 25 h; wheat on arid land runs at 60% [GoP].
## Base building
- Build mode colours: green allowed, red obstructed, blue too close to a town [help]. Walls face outward by the arrows [help]. Building materials are carried to the frame by anyone; Engineering and number of workers set speed [help].
- Without research only the small shack can be built; town buildings (cheaper as ruins, then repaired) can be bought [help] [z:base-building]. Bought buildings cannot be resold (ruins) [z:buildings].
- The first building registers an outpost [z:base-building]; the outpost has a radius stretched by buildings, not by walls [GoP]. New buildings, power, turret mounts and paths can need save and reload to work (players) [z:base-building].
- No fixed limit on number of outposts [GoP]. Materials: building materials, iron plates, copper alloy plates (two outpost types only) [z:buildings].
- Build hours = materials / (building speed factor x option x 6.0 x lerp(Engineering/100, 0.3, 2.0)); extra workers add at 0.75 discount; demolishing returns 60..100% (data) [z:base-building].
- Camping items (campfire, camp bed, tents) create no player base and draw no raids or tax (not in data; engine-internal) [z:buildings].

| Shell | Materials | Door durability | Research |
|---|---|---|---|
| Small shack | 5 | 12 | none |
| Storm house / Longhouse | 16 / 24 | 16 | Small House (2 books) / Medium shells (6 books) |
| Stair, L, Y, Bug, Snail, Station houses | 30..40 | 16 | medium or large shells (1 engineering) |
| Watchtower | 60 + 10 plates | 16 | large shells |
| Outpost III / IV | 20+20 / 30+30 alloy | 40 / 50 | blueprint, foundations, 2 engineering each; locks +30 / +40 |
The shell cannot be broken; doors are what gets breached [z:buildings].
- Storage stack multipliers: crop and raw-grain stores x250; ore, stone, meat, hides, fuel, water x100; bread, flour, cloth, plates x50; steel, components, bolts x25; armour store x10; general chest and medicrate x5; food store and shop counter x4; metal chest, weapon and armour racks x1 [z:buildings] (not in data; engine-internal).
- Other structures: bed (1 material + 4 cloth, heals 8x faster; camp bed 4x); skeleton repair bed (2 engineering to research); prisoner cage (5 plates, 1 book); corpse furnace (8 plates, 1 worker, destroys body and gear); peeler [z:buildings].
- Corpses draw predators [z:buildings]; wolves follow the smell of blood [help].
- Raiders free caged prisoners; own prisoners can vanish after long absence (bug report) [z:buildings].
- Poor light penalises mining, production and combat; torches, lamp posts, searchlights counter it [z:buildings].
- A town override does not remove player buildings according to code reading (?); accounts conflict [z:town-overrides].
## Water and power

| Water | Materials | Worker | Power | Output | Research |
|---|---|---|---|---|---|
| Well I | 5 building | 1 | 0 | 75% | basic |
| Well II / III | 6+4 plates / 9+6 plates | 0 | 8 / 10 | 100% / 125% | 2 books / 1 ancient book |
| Rain collector | 4 plates | 0 | 1 (guide said 0; data: power -1) | rain only | 3 books |
| Water tank | 3 plates | - | - | storage | - |
- Well output depends on site water, which falls with altitude; ore yield depends on distance to a node (zero past 1500 units) (data) [z:buildings, base-building].
- Power sources: small wind turbine (guide said 25; data: Small Wind Generator output 0), wind generator 50, wind II 100 (all scaled by wind); fuel generator 40, generator II 100; battery bank 40 output, 60 capacity (seconds at full output) [z:base-building].
- One fuel lasts about 3.67 h at full load (about 6.5 a day), longer at lower load (data) [z:base-building] [help]. NPC generators need no fuel [z:base-building]. Biofuel comes from a distiller; oil buildings reportedly unused (?).
- Low power runs machines at part output rather than stopping; batteries cover only some machines; a power switch turns a building off [help].
- Draw examples: harpoon turrets 3..10, wells 8..10, benches III..VI 10..30, stove 2, hydroponics 10 [z:base-building, research, buildings].
## Walls, gates, turrets

| Wall | Materials wall / gate | Gate durability | Turret damage bonus | Research |
|---|---|---|---|---|
| Crude | 1 / 5 | 15 | 1% | 2 books |
| II | 2 / 10 | 30 | 0% | 6 books |
| III | 3 / 15 | 60 | 10% | 3 engineering |
| IV | 4 / 20 | 90 | 20% | 4 engineering |
| V | 5 / 10 | 120 | 30% | none in vanilla (data) |
Sources: [z:buildings, base-building]. Walls from II up can be walked on and carry turrets; ramps II..IV.
- Gate door loses 0.015 x clamp(2 x blunt + 0.5 x cut, 20, 60) per hit, i.e. 34..100 hits for II, 100..300 for IV; a whole wall piece shares one durability pool (not in data; engine-internal) [z:base-building]. With all gates locked, raiders may attack walls [GoP].
- Turrets: crossbow mounts need no power (base 55 / 75); harpoons need power: single 75, II 90, double 80, repeating 50 per bolt; draw 3, 5, 5, 10 [z:base-building].
- Shot = random 0.75..1.25 x base x research x (0.2 + 0.8 x power ratio) x height (up to 1.5 down, 0.6 up) x wall bonus. Aim error reaches zero when Turrets + Perception = 200 (not in data; engine-internal) [z:base-building].
- Gunners fire on potentially dangerous neutrals (animals, bandits) unprovoked [help]. Harpoons can hit own people [GoP].
- Gates can be repaired during a fight; breaching attackers go for firing turrets first (video account) [z:base-building].
## What draws raids and visits
- Placing a building outside a town makes a player base; region decides who visits: United Cities and Traders Guild tax, Shek tribute, Holy Nation inspection, Dust Bandit extortion, plus cannibals, slavers and others by distance [z:base-building] [GoP].
- Kinds: tax or tribute; punitive (bad relations, refusal); retaliation (growing, after a defeated wave or a killed leader); location raids regardless of relations; passing squads [z:base-building].
- Dice every 6 game hours, x raid frequency option; only loaded player outposts with your people are targets; attack phase ends after 4 h, routs below 20% strength, retreat cleared after 3 h (not in data; engine-internal) [z:base-building].
- Options: raid size; "base attacks" by passing bandits is separate from faction raid events [help] [GoP] [AD].
- Bought town houses are not raided like outposts [GoP]; uninhabited outposts are generally left alone [GoP].

| Visitor | Condition | Chance per day | Party | Repeat |
|---|---|---|---|---|
| United Cities tax | Tengu alive; not ally, enemy, or Anti-Slaver ally; within 1 km (none past 2.5) | 15% (guide said 50%; data: Empire Visit TaxMan; 50% is the Guild record) | collector + about 3 (data: forces 4) | data: repeat 99999 (guide said 4..5 days, up to 4 rounds) |
| UC evasion force | tax ignored, 1..3 days | 15% in table | 20 (guide said 30; data: Empire Assault Tax Evasion) | follow-up |
| Traders Guild | 3+ people; not Guild/Anti-Slaver ally, not Hounds enemy; Longen, Kana alive | 50% | diplomat + 5, hostile | 15% second wave |
| Shek tribute | neutral, 5+ people, some tech, within about 1 km of a Shek town (none past 2.5) | 10%, second trigger 15% (guide said about 15%) | 4, second 5 (guide said 5; data: Shek Visit Tribute) | repeats |
| Slave raid | no alliance with slavers/Guild/UC, 5+ people, within 2.5 km (none past 4) | about 15% | 8..16 | 10 days |
| Dust Bandits | within 2 km of their tower or camps (none past 4.5), Dust King alive | about 20% | 10 | 15 days |
| Black Dogs | shake-down, within 2 km (none past 4) | 10% | 8 | 15 days; about 4,000 per 2 days (amount link not traced in data) |
Sources: [z:faction-tax-visits, shek-kingdom, slave-traders, dust-bandits, recruitment-squad]. Cannibal and other raid
numbers are in `../world-and-economy.md`.
- United Cities tax is 3,000 a week [z:united-cities]; first visit only asks [z:faction-tax-visits]. Joining the Traders Guild (100,000, or 75,000 with an outpost) ends tax and slaver attention (players) [z:economy].
- Allies may send help to some events [z:base-building].
## Jobs and automation
- Shift + right-click adds a job; the list runs top down by priority and can be reordered; farm and mine jobs include storing output and refilling inputs [help]. A Jobs toggle switches them off; first aid still works [z:recruitment-squad].
- Idle characters put excess materials into storage on their own [help].
- Job kinds: medic, rescue (carry downed to own beds), work at machines, hauling to matching storage, engineering (build and repair), collecting bodies [help] [z:base-building].
- Autohaul carries small amounts per trip [GoP]. Jobs without work leave NPCs resting at seats [z:base-building].
- Far from the camera, jobs can be dropped and output is much lower; characters can get stuck on pathing and starve (players) [z:base-building] [GoP].
- Work changes hunger: mines 1.2x, seated work 0.66x (not found in data) [z:hunger-food].
## Recruitment
- Sources: bar hires, unique recruits (one each in the world), freed slaves and prisoners, "you saved my life" meetings, bought animals [z:recruitment-squad]. Bars are where mercenaries and recruits are found [help].
- Bar hires: about 3,000..7,500 (players); rookie, adventurer, warrior or specialist (cook, engineer, farmer, gunner, doctor); mostly low skill and poor gear. They are said not to refresh; Import resets them [z:recruitment-squad] [AD].
- Unique recruits: some free with conditions, some paid, some tied to world state; prices unrelated to skill and often bargainable (one from 100,000 down to 5,000, video account) [z:recruitment-squad]. Named prices: see `../world-and-economy.md`; also Red about 150, Ayres about 300, Green Finger 2,000, Kang 6,000, Chad 9,000 (only Green Finger's 2,000 advance found in data).
- Amateur Recruit: one per save, random bar, all skills 1 [z:amateur-recruit].
- Dialogue "recruitable" test (rule not in data; engine-internal): faction under 30, target's average skill under 25, class not enforcer, soldier, merchant or diplomat [z:recruitment-squad]. Named dialogue recruits can exceed this.
- Slaves cannot be owned. Buying pays for freedom; the person then decides to follow, join or leave [z:slavery, slave-shop]. Price = (Strength + Melee attack + Dexterity) x race factor, 1,000..20,000; doubled for your own people.
- Freed slaves react by personality; people you sold, caged or kidnapped yourself will not join (players) [z:slavery, recruitment-squad]. Released police prisoners mostly become allies.
- A dismissed squad member joins the Tech Hunters (one guide, ?) [Steam guide 2076066882].
- Race sets skill rates (x1.2 / x0.8) and hunger, so affects job fit [z:recruitment-squad].
## Squad limits, wages, mercenaries
- Player faction 30 characters, animals included; squad 20; at most 10 squads (data; global settings, changed by mods). At 30 the recruit options disappear [z:recruitment-squad].
- Joined members draw no wages and have no morale or loyalty; they stay unless dismissed, killed or captured [z:recruitment-squad]. NPC records carry a "wage" field (mercenary 2,000) used on the hiring side (?) [z:mercenary-captain].
- Mercenaries are timed contracts: outside the cap, not commandable, bring their own gear, countdown in the faction events list, renewable with the same captain [z:recruitment-squad, mercenary-guild].
- Mercenary Guild squads: 5..9 (skill 35..45, shoddy gear), in camps (the Hook, Watcher's Rim), bars and roads; hired whole through the captain [z:mercenary-guild].

| Hire | Escort | Base guard |
|---|---|---|
| Tech Hunter mercenaries | about 1,000/day, up to 2 days | about 2,000 per 2 days, up to 8 days |
| Cannibal Hunters | about 3,000/day | about 3,000 per 2 days |
| Black Dogs | about 2,500/day, then about 700 leaving fee | about 4,000 per 2 days |
| Mercenary Guild (other page) | about 2,000 [z:mercenary-captain] | about 1,000/day (?) |
First three rows: (players) [z:recruitment-squad]. Anti-Slavers, Paladins and Shek Hundred Guardians can escort allies.
## Animals and pack animals
- Bought at farms [help], farm shops (Garru 1..2, Bonedog 1) [z:farm-shop], Holy farms, nomad shops and caravans (goat, Garru, bull, Bonedog), crab raiders (crabs) [z:nomads, bonedog]. Prices of most animals: not found.
- They take squad slots [z:recruitment-squad]. Age 0..1 scales health, strength, size and speed; shops often sell young ones, which grow; adult time is not confirmed [z:bonedog, creatures].
- They eat squad food when the "feed animals" option is on [z:hunger-food]; a pack beast eats about as much as two people [z:garru]. An animal feeder stores foul meat for them [AD].
- Pack beast (tame Garru) and pack bull / bull carry large backpacks; most large animals cannot enter buildings [z:creatures]. Animal inventory itself is for drops; cargo goes in the backpack [z:item-backpacks].
- Taking the drop items from a living non-player animal kills it; enemies can butcher a downed squad's animals [z:creatures].
- Goat Cornelius: about 14,000, 7,000 on a good dialogue branch [z:nomads].
## Backpacks

| Backpack | Grid | Weight | Contents weigh | Melee skills | Attack speed | Stealth | Value |
|---|---|---|---|---|---|---|---|
| Small | 8x8 | 1 | 50% | -2 | 0.95 | 0.85 | 1,000 |
| Medium | 10x14 | 4 | 50% | -5 | 0.9 | 0.5 | 1,500 |
| Large | 12x20 | 8 | 50% | -10 | 0.8 | 0.25 | 3,000 |
| Small thieves / Thieves | 8x8 / 10x14 | 1 / 2 | 40% | 0 / -2 | 1.0 | 1.0 | 3,000 / 5,000 |
| Wooden | 8x8 | 4 | 50% | -5 | 0.9 | 0.5 (trader's 0.4) | 800 |
| Trader medium / large | 8x8 / 10x14 | 4 / 8 | 50% | -5 / -10 | 0.9 / 0.8 | 0.5 / 0.2 | 2,500 / 4,500 |
| Scavenger's basket | 10x14 | 1 | 70% | -5 | 0.9 | 0.5 | 250 |
| Garru / Bull (animal only) | 20x20 | 6 | 10% | -4 | 0.8 | 1.0 | 2,000 |
Source: [z:item-backpacks] (data).
- Weight reduction applies only when worn; a pack held in inventory counts in full.
- Stacking: goods that stack 1 reach 9 in wooden packs, 6 in trader and Garru packs, 5 in bull packs (guide said; data: stackable bonus minimum 3 in wooden and trader's wooden, 2 in trader medium and large, 1 in Garru, bull and others); books (4) reach 12, 12, 24, 20 (guide). Others do not stack. Armour, weapons, maps and limbs never stack.
- Sold in travel, adventurer and general shops (small, medium, large, wooden); thief packs mainly at Shinobi towers; animal packs at animal and farm sellers; trader packs mostly only on caravan members. Sale value is halved.
- A Garru pack lantern is said to spoil night stealth (players; data shows no penalty) [z:garru].
## Import (new world with the old squad)
- Main menu "Import" builds a new world from current game data and moves the player's squads in: skills, gear, injuries, cats, map exploration. Shop stock, ground items, world people and artefact placement are remade [z:import].
- Options: buildings; research; dead unique characters; faction relations; reset squad positions [z:import] [AD].
- Used after mod or game updates [help] [z:import]. Unticked "dead NPCs" revives bosses and bounties and can duplicate recruits (players). Saves below 0.99 can only be imported (data).
## Disagreements
- Restocking: shop pages give fixed intervals; [z:economy] adds that a town shop with stock left does not restock.
- Bar recruits: never refresh [z:recruitment-squad]; a forum report says bars refill within days (`../world-and-economy.md`).
- Ancient books for sale: guides name World's End, Scraphouse and Hive shops [AD] [GoP]; [z:books-artifacts] finds only ruin lists and start placement.
- AI cores in Holy Nation law: contraband [z:economy, books-artifacts]; banned only by Dead Cats and Mega Cities [z:research].
- Hydroponic crop research: 1 ancient book each [z:crafting]; 2 for wheat and 4 for others [z:buildings]; data agrees with 2 and 4.
- Mercenary price: about 1,000/day escort [z:recruitment-squad]; about 2,000 per day per person [z:mercenary-guild]; 2,000 flat fee [z:mercenary-captain]; about 8,000 a week (forum, `../world-and-economy.md`).
- Wall tier V: listed with 30% bonus [z:base-building]; not buildable [z:buildings].
- Crude wall: cannot hold turrets [z:buildings]; no such rule found in data [z:base-building].
- Building materials: 150 value field [z:base-building]; 108 derived base price [z:economy].
- Rotten food: not edible [z:hunger-food]; tame Garru eats it [z:garru].
- Cornelius: 14,000 / 7,000 [z:nomads]; 15,000 / 7,500 [z:recruitment-squad].
- Town property: [AD] says leaving a town long resets bought buildings and loot; [z:town-overrides] ties loss only to world-state overrides, and calls even that unconfirmed.
- Hashish selling: [GoP] says only fences give a profit and reports about 5x; [z:economy] puts 12x on the black market.
- Mining rate and copper price vary: base 180 [z:economy], 160..175 in guides [GoP].
## Not found or not verified
- Ore output per hour per mine, storage capacities in units, input amounts of several recipes (alloy, armour plating, chain, crossbows, robotics components, fuel), building material cost of most workbenches.
- Animal purchase prices, growth time, feeding rate of animals other than the pack beast.
- Rules for house purchase prices; town house upkeep.
- NPC shopping lists, how much passing buyers carry, whether trader cash recovers without restock.
- Raid party sizes by option setting; Holy Nation base inspection numbers; extortion amounts of most factions.
- Nothing above was tested in the game; Corrections marked "data:" or [data] come from a later reading of the game records; remaining [z] "(data)" tags are the site's own mark.
- Not read for this file: wiki and forum sites that refuse automated reading; Russian guides (separate notes).
