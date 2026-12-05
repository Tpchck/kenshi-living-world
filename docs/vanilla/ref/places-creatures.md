# Vanilla Kenshi: places, creatures, roaming squads, races, starts

Reference for the unmodded game. Description only. Source for everything below: pages of the kenshi.zone English site
(cited as [kz:slug] = https://kenshi.zone/en/slug). The site states that its numbers come from the game data (spawn tables,
biome records, town records) and marks its own player-claims; this file keeps those marks. Pages read 27.11 (about 105
of them). Fandom wiki and reddit were not read. Complements docs/vanilla/progression-and-races.md (race numbers, starts
table are there; here: social treatment, equipment limits, places).
Marks: [data] = the page says it comes from game data; [claim] = player or wiki claim, not checked against data;
[inferred] = the page's own inference; DISAGREE = two sources differ; UNVERIFIED = the page says it is unconfirmed.
Abbreviations: Fe iron, Cu copper, St stone, Wat water, Farm farmland (all are zone multipliers, 1.0 = standard).
Notes "(guide said X; data: Y, record)" come from a read of the vanilla data files (../check/factions-places-check.md).

## 1. Frame of the world
- One seamless continent, no loading screens. Marketing area about 870 km2; data: grid 64x64 blocks of 460.8 m, about
  29.5 km square [kz:world-overview, world-map]. Figure 870 km2 has no data field [kz:locations]; area and grid size (not in data; engine-internal).
- Time: 1x speed = 1 real second is 33 game seconds, day about 44 real minutes; day 18 h (05:00-23:00), night 6 h; a year is
  100 game days; speeds 1x, 2x, 5x [kz:world-overview]. The 33 s and 44 min figures (not in data; engine-internal). Tidally locked moon: day and night exist everywhere [kz:world-map].
- Three independent layers: zone (Spawn Area: enemy spawn tables, season, environment multipliers), biome map (look and
  vegetation) and resource map (ore, gathering points). Their borders do not coincide. About 70 zones, 74 biome groups,
  2 unnamed [kz:locations, world-map]. Vein positions are fixed in the map [kz:world-map].
- What a zone spawns is fixed and does not scale with the player [kz:locations, danger-zones].
- Blank area (code NONE): outer coasts and Ashlands outskirts, no spawns, no nests, one tenth of ore, no water or farmland.
  The page says it can be used as safe passage [kz:world-map].
- Outlying islands reached by swimming: Raptor Island (Megaraptor), Forbidden Island (spider factory), Fishman Island,
  Howling Maze (crab nest), Islands of None [kz:world-map].
- Map items: bought ones unlock public settlements (Map of Glory = all Holy Nation sites; Shek Kingdom map = Admag, Great
  Fortress, Last Stronghold, Squin; Map of Vain = Hive villages; Map of the Swamps about 500 Cats shows the whole Swamp);
  looted ones unlock lost places (Map of the Ashlands unlocks one of four Ash Domes or Cat-Lon's exile at random). A used map
  vanishes [kz:world-map, the-swamp].
- Data counts: 346 location records (106 ruins, 80 towns, 40 lairs, 32 outposts, 29 villages, rest points of interest,
  slave camps, military sites), spare versions included [kz:locations].
- No temperature and no radiation; contamination is only acid, gas, burning [kz:environmental-hazards].
- Game-state overrides: many towns and spawn tables switch version when named NPCs die (see section 4 and regions). The pages
  describe them per town; the rule they give is "most conditions satisfied wins, tie goes to the first listed" (not in data; engine-internal) [kz:bad-teeth,
  blister-hill].

## 2. Weather and hazards [kz:environmental-hazards, danger-zones]
Only four kinds hurt or weaken; everything else is visual. Indoors with a roof: no weather effect (gas and burning hit only
people outside buildings; the "top floor is immune" claim is [claim]). Animals take no weather damage at all (not in data; engine-internal; among animals only Goat carries an immunity flag).
| hazard | effect [data] | immune | cheapest answer |
|---|---|---|---|
| acid rain | 0.08 x dt x (1-P) on every part; stun only (shipped permanent share 0) | Skeletons, Hive, Fishmen, Cannibals, animals | Dustcoat 80%, Longcoat 70%, roof |
| acid water | 0.25 x acidity x dt; armour does not count | same | go around or send an immune member |
| acid ground | 0.2 x acidity x dt, natural legs only, boots slot empty | same, prosthetic legs | any shoes |
| gas | 4 x dt x strength x (1-P), one torso part, stun, x0.5 if unconscious | Skeletons, Fishmen, animals | Fog Mask, Mask Type 3, Swamp Ninja Mask (100%) |
| burning (Venge) | 10 x dt x strength x (1-P), cut, permanent | Skeletons, animals | stack coats and hoods, buildings, night |
| dust storm | melee and martial arts -int(10 x d); perception and aimed fire x about 0.665 at full strength; no health loss | Skeletons, animals | Storm Goggles, Fog Mask, Samurai Helmet (100%), turbans 70% |
- Protection of worn items adds with no cap; P >= 1 means no damage. Toughness does not reduce weather damage [kz:environmental-hazards].
- Armour protection table (acid rain / burning / dust / gas): Dustcoat 80/80; Longcoat 70; sleeveless Dustcoat 60/60; Crab Armour 50/50;
  Crab Helmet 60/60/60; Ashland Hat 50 acid, 50 dust; Sandogasa and Straw Hat 40 acid; Armoured Hood 25/25/25; Swamp Ninja Rags
  20 dust, 20 gas; Ninja Mask 40 gas, 40 dust; Basket Hat and Police Helmet 75 dust; Tagelmust, Turban 70 dust [kz:environmental-hazards].
- Acid-rain time share by zone [data per the page; not in biome records, season and weather records not read]: Deadlands and Iron Valleys 100%; Sonorous Dark 50%; Forbidden Isle 50%; Burning Forest about 25%;
  Howling Maze about 18%; Royal Valley about 6%; Fishman Island 7.7%; nine coastal zones about 0.3% (strength 0.2)
  [kz:environmental-hazards, danger-zones]. DISAGREE: danger-zones names "Hellish Wastes 12%, Royal Valley and Disgrace 6%";
  hazards page lists Trickster's Path with Forbidden Isle at 50%. Zone names there are alternative names; not reconciled.
- Merged world of the build (WEATHER, SEASON, BIOME_GROUP read with kmm_build.Ctx, 04.12; `affect type` 0 none, 1 dust,
  2 acid, 3 burning, 4 gas, 5 rain, docs/engine/world.md):
  - Gas and burning come from EFFECT records the weather lists (`effects`; EFFECT `affect type`, `effect strength`), not from
    the WEATHER type: gas clouds in The Black Desert ("black desert", 1.0 x100), Fog Islands (1.0 x30), Ashlands (ash flakes,
    0.7 x70), Deadlands and Iron Valleys (Ghastly Deadlands: green gas 0.1-0.2 x1597, large gas 1.44-2.33 x55); burning from
    lightning bolts (7-15) in Deadlands, Sonorous Dark and storms, fire twisters (Twisters of FIRE, Deadlands), steam vents
    (1-10), and Venge's SkyBeams (3-7.5 x40). The WEATHER `affect type` itself is only dust, acid or rain.
  - Dust hurts hard: Dangerous Hazards raises Sand stream to 4.0 and Desert Blaster to 5.0 (arid canyons, Desert Blasts,
    Drifting-foliage, dust-storm approach), shek desert storm 2.5, great desert streamers 2.5, The Eye 10.0.
  - Acid: Burning Forest ("acid forest", Heavy_Rain ACID 2.5, limit 0.8-1.0), Sonorous Dark (acid 5.0, limit 1.0), Forbidden
    Isle and Cheaters Run ("random acid", 2.5 and 1.0). Vain's red rain: Dangerous Hazards makes it acid, "Vain revert
    patch.mod" (later) sets it back to harmless rain.
  - Deadlands and Iron Valleys: Ghastly Deadlands (gasraincustom.mod) gives both biomes its own season "deadlands mod"
    (acid 1.0, limit 0.9-1.0), so the Dangerous Hazards edit of the vanilla season "deadlands" (acid 5.0, but limit 0.1) is
    used by no biome. How `affect strength` and the season limit combine is not read (engine-internal; the kz acid formula
    above has no strength term at all), so whether the unused Dangerous Hazards Deadlands was stronger or weaker is unknown.
- Dust-storm time share [data per the page; same note]: Purple Sands 100%; Skinner's Roam about 76%; Great Desert about 73%; Eternal Town/Flats about 68%;
  Spine Canyon about 68%; Skimsands about 68%; Spider Plains about 33%; Burning and Shrieking Forest about 24%; Border Zone about 20%;
  Stenn Desert about 15% [kz:danger-zones, region pages].
- Gas: Black Desert (small black clouds, collapse in about 14 game minutes unprotected) and Ashlands (large white clouds, about 20
  minutes). Times are player tests [claim]. Cat-Lon's exile pit spawns no clouds [kz:environmental-hazards, ashlands].
- Venge beams: daytime 05:00-23:00, radius 200, intensity 0.75, roam 130, up to 40 at once; about nine of ten weather rolls in the day are beams [kz:venge].
- Acid water bodies: Deadlands, Iron Valleys, Vain river (0.5), Black Desert (0.33), Stobe's Gamble and Sniper Valley (1.0), Sonorous Dark
  (1.0), Pits (0.5), Unwanted Zone (0.5), Crumbling Labs lake [kz:environmental-hazards, region pages].
- Wind: Stenn Desert has among the strongest wind and no rain; the Swamp has no wind (wind turbines give nothing) [kz:environmental-hazards, the-swamp].

## 3. After a knock-out: what the local faction does [kz:danger-zones; table is player observation, [claim]]
| treatment | who | typical zones |
|---|---|---|
| robbed and dumped | Dust Bandits, Starving Bandits | Border Zone, Skinner's Roam |
| enslaved | slavers, Reavers, hunters | Great Desert, Eternal Town, Outlands |
| eaten alive | Cannibals, Fogmen | Cannibal Plains, Darkfinger, Fog Islands |
| skinned | Skin Bandits | Sonorous Dark |
| processed | Fishmen, crab folk | Fishman Island, Pits East |
| eaten from the feet up | Beak Things | Vain, Gut, Bonefields |
| killed | Security Spiders, cult preachers | ancient ruins, cult villages |
Danger tiers are the site's own compilation, not a game setting: 1 Border Zone, Okran's Pride, Shem, Flats Lagoon, Grey Desert;
2 Swamp, Great Desert, Stenn Desert, Vain, Eternal Town; 3 Cannibal Plains, Fog Islands, Bonefields, Gut, Outlands, Darkfinger,
Leviathan Coast; 4 Arach, Venge, Black Desert, Deadlands, Iron Valleys, Sonorous Dark; 5 Ashlands [kz:danger-zones].

## 4. Regions
Squad lists are the zone's unowned-squad draw (weight / total, only entries whose world-state condition holds). Size in brackets.
Density = target squads per 460.8 m cell (1.0 standard). "Alive/dead" refer to named NPCs (Phoenix and Seta, Holy Nation; Esata,
Shek; Tengu, Empire; Tora, Band of Bones; Ghost, Berserkers; Flying Bull, Kral's Chosen; Valamon, Reavers; Tinfist, Anti-Slavers;
Longen, Traders Guild; Queens, Hive).

### Centre: Holy Nation heartland and the border
- Border Zone [kz:border-zone]: no government, Dust Bandit turf; the start of most games. Fe 1.0 Cu 0.8 St 1.0 Wat 0.5 Farm 1.0, density 0.75.
  Weather: dust storms about 20%. 13 nests (71% Dust Bandit camp, 21% wolf den, 7% nomads). Places: The Hub, Squin, Waystation, Rebel
  Base, Dust King Tower, Tower of Ninjas, abandoned Holy Nation outpost. Opening draw: Starving Bandits (three squad kinds) about 30%;
  slave hunters, goats, fleeing Holy Nation servants, Garru, Dust Bandits about 10% each; lone wolf, Tech Hunter drifters, caravans
  (12-25), assassin. Extra squads appear only after named deaths (Shek patrol if Seta dead, Kral's Chosen if Flying Cow alive, Holy Army
  of 39-58 plus patrol of 11-17 if Isata dead and Holy Lord alive, Southern Hive invasion, Western Hive stragglers). Barred entry: Hounds,
  Kral's Chosen, Swamp Ninjas, Red Sabres, Cannibals, Bone Gang. Knock-out is mostly robbery, not death.
- Okran's Pride [kz:okrans-pride]: Holy Nation capital Blister Hill; river, wheat, rich and calm. Fe 1.0 Cu 0.2 Wat 1.5 Farm 1.0 (farm water use
  0.6x); clear 76%, light rain 24%, harmless. 12 nests (87% river nest, 13% wolf den). Squads (total 152): Holy Army patrol 11-17 (weight 26
  while Phoenix lives), Shek patrols if Seta dead, Starving Bandits 6-10, lone wolf, fleeing servants, Mercenary Guild 4-7, caravan 7-14,
  prisoner convoy 7-9 (Phoenix alive), Inquisitor tour 9 (1 Inquisitor, 4 High Paladins, 4 Paladins), river raptor flocks 3-12.
- Okran's Gulf [kz:okrans-gulf]: arid west plains toward Fog Islands; Seta of Stack holds off the Shek. Fe 1.0 Cu 0.8 Wat 0.5; harmless sand weather.
  Nest cap 20 but draw is 47.6% Fog Deathyard, 47.6% Fogman nest, 4.8% wolf den. Squads (total 84): Starving Bandits 6-10 (15) and 9-16 (7),
  fleeing servants (10), wild bulls 3-9 (6), plus Shek, Kral's Chosen, Flotsam Ninjas 10-15, Berserkers only if Seta dead.
- Okran's Valley [kz:okrans-valley]: northern belt, farms and patrols, no towns, corridor to Bast and the Cities. Fe 1.0 Cu 0.7 Wat 0.2 Farm 0.75;
  wolf dens only (cap 6). Squads (104): fleeing servants (20), Hive exiled bandits 5-9 (15, western queen dead), Holy Army patrol 11-17,
  Starving Bandits, lone wolf, Flotsam Ninjas, skinny Cannibals 10-35 (1).
- Arm of Okran [kz:arm-of-okran]: green mountain belts, no weather, no nests, no wandering list in data. West arm: World's End. East arm: Okran's Fist
  (Holy Nation military post; becomes half-destroyed or a Cannibal ruin of about 250 depending on Phoenix and Valtena).
- Wend [kz:wend]: small river valley, no settlements; only "Holy Nation Robot" squads (Skeleton, 1-4, combat 25, 20% chance of a 2,000 Cat
  bounty). Drowned Ruins (Armour King's shop: 40 items, Samurai Armour and Mercenary Plate guaranteed) and a Lost Library with 4 Blood Spider groups of 6-15.
- Bast [kz:bast]: razed United Cities frontier city, ruin, still a battlefield; exclusion zone for Holy Nation campaigns; 4 wolf dens; density 1.6.
  Squads (72): Imperial army weak formation 14-29 (15), Holy army troops 39-58 (15, Valtena alive), escaped slaves, Rebel Farmers, Cannibal raids 6-25.
  Start place of "Guy with a Dog".
- Skinner's Roam [kz:skinners-roam]: three Holy Nation slave mines (boss High Overseer + Paladin, combat about 50) and two ruined mines. Fe 1.0 Cu 0.6 Wat 0.5
  Farm 0.6, density 0.8; dust storm about 76% (three seasons 33/17/50 days). Nests: wolf den or Dust Bandit camp. Squads (default world, one sixth each):
  giant Starving Bandit band of exactly 42 (attacks and occupies a town it passes), small band 6-10, lone wolf, wild bulls 3-9, big herd 8-23,
  escaped servants.
- Iron Valleys [kz:iron-valleys]: permanent heavy acid rain (strength 0.9-1.0), acid water 1.0, ground 0.5; no Wat, no farm; Fe, Cu 1.0, St 0.7.
  Squads (34): Iron Spider (20), Skeleton Killer, Skeleton Drifter, Black Desert Ninjas, Skeleton Seeker. Ancient lab, Okran's Shield outpost (override:
  United Cities, ruin, Shek or Reaver takeover).
- Deadlands [kz:deadlands]: most polluted: acid rain all year, acid ground 1.0, acid water 1.0, no wind. Squads: standing Iron Spiders 1-2 (77%), patrolling
  (23%). Barred: all major factions. Black Desert City (Skeletons), Scraphouse, 3 Deadland Workshops, 2 Lost Armouries, Reprogramming Workshop.
- Black Desert [kz:the-black-desert]: gas clouds (radius 120, up to 100, appear at altitude 200+), acid ground 0.4; Fe, Cu x2.0, St 1.5, no water or farm.
  Only Black Desert Ninjas roam (density 0.33). No towns.
- Grey Desert [kz:grey-desert]: small, no faction, a Waystation; density 0.65; weather storm / clear / muggy at 1/3 each. Squads (93): caravans of Merchant Guild,
  Smugglers (Grey Flayers), nomad traders, lone Gull, Bloodraiders (11 each), slavers, Bush's fugitives, Black Dragon ninjas, Iron Spider.
- Shem [kz:shem]: desert oasis, no government; Fe 1.0 Cu 0.8 Wat 0.6 Farm 1.0 (arid); Smugglers Bar (Grayflayers; free beds upstairs) and an unwalled Settled
  Nomads village (animal shop). 5 nests (67% Dust Bandit, 33% shepherd). Squads (27): Beak Thing 1-3 (10), Dust Bandit 6-15 (7), Blood Spider, Band of Bones, nomads,
  Hungry Bandits (6-10, 9-16, 42), slave caravan if Tinfist dead and Longen alive.
- Burning Forest [kz:burning-forest]: swamp forest, acid season 50 days (acid rain 50% of it, about 25% of the year), leaf-fall season with sandstorm. Fe, Cu 1.0, St 0.5,
  Wat 2.0. Squads (22): adult Blood Spider pack 1-10 (45%), young pack 14-30 (32%, patrols near towns), turtles. Dens: Swamp Raptor only.
- Greyshelf [kz:greyshelf]: bare plateau, no Wat or farm, misty rain 40%. Squads (7): Southern Hive patrol (Prince + 8) and scouts (4) while Queen lives, Beak Thing Apes,
  goats. Two Hive-occupied ancient armouries.

### North-west
- Leviathan Coast [kz:leviathan-coast]: no towns, no powers; density 2.5; Fe 1.0 Cu 0.55 no coal Wat 0.6 Farm 0.75; coast weather (clear 78%, light rain 18%,
  heavy 4%). Nests (10): Beak Thing 57%, wolf den 29%, Swamp Raptor 14%. Squads (9): herbivore family 2-6 and herd 6-21 (2 each), lone Leviathan, Leviathan family
  (1-2 adults, 0-3 young), River Raptors 3-12, Beak Thing 1-3, Tech Hunter ruin dwellers 1-5. Second Empire ruins, Lost Armoury (3 of 9 sit here).
- Iron Trail [kz:the-iron-trail]: glass corridor, no towns, density 4.0 (highest), only "stationary machine spiders" (1-2 Iron Spiders). Ancient Tech Lab at the west end
  (AI Core source, 5-14 guards). Traders Guild listed as non-entering.
- Cannibal Plains [kz:cannibal-plains]: Cannibal stronghold (see section 8). Wat 0.6 Farm 0.75 Fe 1.0 Cu 0.55; two 50-day seasons. 10 nests (83% Cannibal, 17% Beak Thing).
  Squads (46): Cannibal raid 6-25 (30%), Shrieking Bandits (20%), Scrawny Cannibals 10-35 (15%), Beak Things (11%), Berserkers 2-8, Hunter patrol 6-11.
  Deadcat on the map is the Cannibal Capital (neutral sign left up) [kz:cannibal-plains, cannibals]. Villages at cells [16,8], [17,10], [21,9]; capital [18,7].
- Purple Sands [kz:purple-sands]: permanent sandstorm, no water, stone or crops, ores x0.1, density 0.3 (lowest), no dens. One Post-Ancient Workshop (Engineering Research).
  Six squad kinds at 1/6 each: Shrieking Bandits, Cannibal raid, Beak Things, Garru, scrawny Cannibals, lost Hive.
- Berserker Country [kz:berserker-country]: no towns; weather and resources not set in data. Squads: Berserkers 1+1-7 (weight 10 while Ghost lives; 1+1-4 remnants if dead),
  Cannibal raid, bull herd. A Berserker (melee about 35) patrols and attacks enemies and neutrals.
- Shrieking Forest [kz:the-shrieking-forest]: wet forest, Fe, St 1.0 Cu 0.2 Wat 1.5. Only Shrieking Bandits roam (density 2.5, 9-26, skill 15-35, Flesh Cleaver, hunger 170).
  Two squad AI packages: short patrol and "passing town assault".
- Floodlands [kz:floodlands]: drizzle and fog only; Iron Spiders (77%), Skeleton Seekers, Skeleton Killers; no nests. "Polluted" soil. First Empire Skeleton factory remains.
  Sites: Burn's Tower, Ancient Labs (2-8 Security Spiders), Suspicious Lab (Cannibal-occupied, chief + 10-20 each), Leaning Tower.
- Hidden Forest [kz:hidden-forest]: woodland, Wat 1.5, Cu 0.2; Holy Nation does not push in. Squads (49): bonedogs, goats, Flotsam Ninjas 4-10, Cannibal raid, nomads, Hunter patrol. Flotsam Village hides here.
- Northern Coast [kz:northern-coast]: nomad land; Deadcat fishing village (bar with four unique recruits; 139 buildings). Ten squad kinds at about 10% each: wolves, Cannibal raid,
  goats, Flotsam Ninjas, Tech Hunters, Cannibal Hunters, Starving Bandits, Holy Nation robots. Slaver caravan (8-16) only if Tinfist absent and Longen alive.
- Darkfinger [kz:darkfinger]: Cannibal peninsula; First Village (Meat Lord); Fe 1.5 St 1.2; density 0.9; 14 nests (70% Cannibal). Squads: 1/5 each of lone wolf, night wolves, goats, Cannibal raid, Starving Cannibals.
  Lost Library here.

### West
- Dreg [kz:dreg]: scrub beyond the border, Fe 0.5 Cu 0.1, no crops; Western Hive shops, Nomads, Deadcat fishermen. Squads (440): Starving Bandits, lost Fogmen (100 each), fleeing servants,
  Starving Cannibals 50. After the western queen dies: Hive exiles, Mist Deathpen invasion nests (800).
- Vain [kz:vain]: Western Hive heartland, five Hive villages, no big town. Red rain is a camera effect only; the red river hurts (0.125/s, ignores gear). Cu 1.0 Fe 1.0 Wat 1.0 Farm 0.75.
  15 nests, Beak Thing; after the western queen dies the Deathpen invasion nest enters at 91% weight. Squads: Gorillo (10), fleeing servants, Bone Dog, Garru, bull, Hive caravan.
- Fog Islands [kz:fog-islands]: permanent ground fog (no damage); good soil and ore; Mongrel in the centre. Nests 13 (17 markers). Squads (55): Fogmen patrol 7-21 (73%), Fog Prince party (13%),
  escaped servants, Nest Hunters Horde 31-56 (3.6%). Holy Nation, Trade Ninjas, Western Hive, Nomads, United Cities have it on their no-go lists.
- Obedience [kz:obedience]: metal-floored pit where the Behemoths were sealed; no nests; Iron Spiders (75%) and Broken Skeletons (25%); 1 squad per tile.

### North-east: United Cities
- Great Desert [kz:the-great-desert]: Heft and other cities; Fe 1.0 Cu 0.7 Wat 0.2 Farm 0.75; density 1.25; sandstorms about 73%. 15 lairs (Rebel Farmer camp, Skimmer nest, cannibal den 100 each).
  Squads (436): Rebel Swordsmen 9-24 (Tengu dead), Rebel Farmers 4-18, Yabuta's Fugitives, Skimmer night patrol 3-6 and lone hunter (40 each), wandering bandits, Cannibal raid, Manhunters, Sand Ninjas 3-5.
  Holy Nation will not settle.
- Sinkuun [kz:sinkuun]: arid peninsula; Fort Simion (Rebel Farmers HQ), The Bastion (Cannibal Hunters, Robun), Distant Hive Village, Tower of Goats (20-30 hostile goats, an Ancient Science Book).
  Dens: shepherd camps 80%, Cannibal Hunter camps 20%. Squads (113, 34 of them without a world state; guide said 64 in the default world; data: BIOME_GROUP "homeless spawns" weights): Rebel Farmer patrols, shepherds, goats, lone Skimmer (10 each).
- Spine Canyon [kz:spine-canyon]: ridge, sandstorms about 68%; Cactus Den (Sand Ninjas) and random Blood Bandit camps (up to 4). Squads: Blood Raider patrol 3-11 (50%), Sand Ninja squad (25%), night Bonedogs, Jounin.
- Skimsands [kz:skimsands]: rocky desert, density 2.2, no nests, Skimmer night patrol 3-6 (55%) and lone hunter (27%). Tengu's Vault (prisoners with bounties; 20 heavy samurai).
- Heng [kz:heng]: United Cities town on a plateau (guide said Traders Guild stronghold; data: owner United Cities, TOWN "Heng"), 60 buildings; lairs: small Skimmer nest, refugee camp, wolf den, ambusher camp. Lord Yoshinaga (combat 50, timid, up to 100,000 cash).
- Gut [kz:gut]: sky-blue sand, no faction; only Beak Thing nests (15) and their squads (1-3, 1-5); fertile (Green 1.0, Wat 0.6); No-Face in a strange camp. Nomad traders do not enter.
- Howling Maze [kz:howler-maze]: island joined by underwater land bridges; 19 crab nests; single crabs (95%); density 2.0; ruined cities Lost Town, Archive Town, Looted Ruins; Megacrab (combat 50, MA 60, health x2.2).
- The Eye [kz:the-eye]: crashed ring satellite; no town; density 1.0; Fe 1.0 Cu 0.7. Squads (523; guide said 524; data: BIOME_GROUP "homeless spawns" weights): lone Bonedog, lone Skimmer, Bonedog day patrol 1-7 (100 each), Grass Pirates 6-13, Bloodraiders 3-11, Reaver patrol.
- The Hook [kz:the-hook]: arid coast, Waystation bar for hiring, two towns living off one slave farm. Squads: Rebel Swordsmen (250), Yabuta, Rebel Farmers (200), United Cities army, Manhunters, goats (densest).
- Stormgap Coast [kz:stormgap-coast]: United Cities southern grass coast; Grass Pirates 6-13 (30), Raiders if Tsukimi dead, Crab Raiders 12-24, Peasant Rebels; Eyesocket slave camp, moon-cult village, fishing village.
- Bonefields [kz:bonefields]: arid, bone-strewn, Fe 1.1 St 1.5; Catun, Mourn; density 0.7; nests 8 (67% Beak Thing, 33% Boneyard wolf den); squads (84): Beak Things 1-3, 2-6, 6-14, spiders, mountain wolves,
  Gorrillo Bandits, Elders, Leviathan loner. Territory flagged Fishmen. High Bonefields [kz:high-bonefields]: no settlements, Beak Thing squads, wolf tides 10-20, spiders, Band of Bones.

### South-west: Shek
- Stenn Desert [kz:stenn-desert]: Admag, Great Fortress; Fe 1.0 Cu 0.7 St 1.1 Wat 0.2; farm water use 2.0x; wolf dens only. Squads (151): wolves, Berserkers (Ghost), Shek duellist, Kral's Chosen, Shek scouts 4-7, Shek patrols 5-10,
  spiders 1-3, Traders Guild caravan 9-15. Ground is concrete and rebar [kz:world-map].
- Spider Plains [kz:spider-plains]: Shek abandoned the front; Last Stand (157 buildings); Berserker Village; Old Frontlines. Squads (114, 77 of them without a world state; guide said 102; data: BIOME_GROUP "homeless spawns" weights): Skin Spiders 1-3 (30) and 1-10 (20), Kral's Chosen, Berserkers,
  Shek scouts, Band of Bones, Wandering Assassin. Dust storm about 33%. Shek patrol = 1 Hundred Guardian plus 0-1 more plus 4-8 warriors.
- Arach [kz:arach]: meteor crater, near-constant harmless red rain; Bugmaster in the Throne of the Bugmaster (15 Skin Spiders always inside); density 2.0; Skin Spider squads 1-10 (83%) and swarms 20-30 (17%).
  No-go for Traders Guild, Shek, Western Hive, nomads, Kral's Chosen, Red Sabres, Bone Crew, United Cities. Watcher's Rim [kz:watchers-rim] ring: no spawns, only Bounty Hunter camps (4-10, weight 400) and Mercenary camps; Bugmaster bounty 100,000 (Shek, Cities).
- Crater [kz:the-crater]: bowl, density 3.0, Beak Thing squads 1-3 (83%) and Swamp Raptor packs 3-12; nests are Beak Thing only; 5 labs/ruins. No water, no farm.
- South Wetlands [kz:south-wetlands]: big swamp with a lake; Slave Markets (150 buildings, 26 cages) and Swamp Ninja Base; Wat 2.0; Swamp Ninja patrols (1 Chunin + 5-10 Genin), Red Sabres, turtles, Blood Spiders.

### South
- Swamp [kz:the-swamp]: light rain all year, no wind; Wat 2.0 Farm 1.0, climate swamp only, so hemp (swamp 1) and rice grow; wheat, cotton, cactus do not. Five gangs (Hounds, Blackshifters, Grayflayers, Stone Rats and so on).
  Swamp Raptor lairs (cap 25, up to 20 residents). Squads (100): Swamp Turtle 1-3 and Blood Spider packs 1-10 (20 each), Red Sabres 7-11 (18), Swamp Ninjas (10), Band of Bones. Towns: Shark, Mud Town, Rot, Stone Rat Village, Grayflayer Village.
  The page says vegetation density makes loading slow [kz:the-swamp].
- Flats Lagoon [kz:flats-lagoon]: Tech Hunter city on platforms; see towns. Land halved (Fe 0.5, Wat 0.5); density 0.75; harmless dust wind.
- Fishman Island [kz:fishman-island]: green rainy island, density 0.4; up to 6 Fishman nests (35 residents, radius 60); Fishman patrol 83% while the King lives; Coastal Raid chance about 14%/day within 3.5 km.

### South-east: "Forbidden Zone" and Ashlands
- Outlands [kz:the-outlands]: sand haze, harmless; Black Scratch; Reaver patrols 5-8 (50%, while Valamon lives), Grass Pirates 6-13 (25%), Black Dog extortion 4-8; no lairs.
- Unwanted Zone [kz:the-unwanted-zone]: 22 nest cap (crab 45%, Beak Thing 45%, Swamp Raptor 10%); acid light/heavy rain about 6% of the time; squads (17): small Beak Thing, single crab, crab pack 5-10, Swamp Raptor pack 3-12 (3 each), plus Garru, goats, turtles, Gorillo.
  New nest starts at 0.7 of cap and refills 0.218 per hour [kz:the-unwanted-zone].
- Venge [kz:venge]: beams by day; density 0.6; Weak Thralls (headless reprogrammed Skeletons, 2-22, weight 40), Beak Things, Iron Spiders; three towers (Ruined, Old with Scavengers/Gutterhead, one more); Leviathan remains in the south.
- Stobe's Gamble [kz:stobes-gamble]: black ash and steam (no damage); no farm; Spring; squads (128): Blue Gorillo 40, Landbat squad 1-10 (40), Landbat cloud 18-30, goats, Southern Hive scouts, Leviathan, Skeleton Bandits.
- Crags [kz:the-crags], Pits [kz:the-pits], Pits East [kz:the-pits-east], Sonorous Dark [kz:sonorous-dark]: Fe 2.0 Cu 1.5 St 2.0 and no farmland in all four (Crags Cu 1.5 St 2.0 Wat only at 900-1200). Skeleton Bandits (Iron HQ, Elder), Crab Raiders (Crab Town in Pits East),
  Skin Bandits (Skinhouse HQ at [49,49], Savant; patrols 8-20 take captives alive; "Harvest of Skin" raid 0.1/day), Fishman patrol 20-43. Pits has Sniper Tower (7 guards, 10 turrets). Sonorous Dark: acid rain 50% of the time.
- Sniper Valley [kz:sniper-valley]: tiny, density 1.7; Sniperbot 45%, Black Gorillo 30%, goats; Police Barracks (up to 22 groups of 10-15 "ErrorCode" Skeleton warriors), Old Empire Supply Outpost.
- Royal Valley [kz:royal-valley]: Southern Hive territory; Queen, Elite Droneguards, a "Pressing Machine"; field patrols 90% Hive; knocked-out people are carried to sacrifice; "Southern Hive visit" raid 0.4/day, range 1300-1500 m while the Queen lives. Without the Queen: ruin held by Fogmen.
- Ashlands [kz:ashlands]: Fe, Cu, C x3.0; no water, farmland or stone; ashfall and up to 70 gas clouds; density 1.1; no towns, lairs or camps; Holy Nation, Shek, Cities, Hive, Skin Bandits and others never enter.
  Squads (200): while Cat-Lon lives lone Iron Spider 1-2 (70/160 = 44%), Legion squad 7-22 plus scouts (20), Iron Spider pack 4-18, Legion Thrall unit 1+18-35, Scouts, Leviathan-type robot (Cleanser), Screamers 6-15; after his death the
  lone spiders vanish and a bigger Legion squad (12-22) takes weight 40 (36%): patrols become more frequent [kz:ashlands, danger-zones]. Four Ash Domes with a remnant each (Head of Agriculture + 15 thralls; Rhinobot + 7-8 Screamers; General Jang +
  5 Hydraulic Knights; General Hat-12 + 15 Police Captains). Cat-Lon's exile: pit, one ramp on the west, first dome 120 Stormthralls, second dome Cat-Lon (combat and ranged 100, Strength 85).
  DISAGREE: [kz:danger-zones] research note says "120 Stormthralls" cannot be found in the spawn table and was removed; [kz:ashlands] still lists them. Treat as UNVERIFIED.
- Forbidden Isle [kz:forbidden-isle]: swim-only island; Spider Factory (foreman, 10 Security Spiders, 5 Iron Spiders; legion 4-12 while the foreman lives; kill him and the legion stops); Ancient Labs; acid rain 50%.

## 5. Towns and what they hold
Data are town records; most towns have a bar (recruit lists, Mercenary Guild squads, Pacifier mediators), shops restocked every 24 h, and override versions.
Building counts are not in the .mod records (they sit in zone files).
| town | place and owner | what it offers or holds | version changes |
|---|---|---|---|
| The Hub [kz:the-hub] | Border Zone, Holy Nation outlaws; 128 buildings, 73 walls, 2 crossbow turrets | Black Market Bar (Trade Ninjas 3-5), Thieves Guild (Shinobi Thieves 8-11), 7 empty shacks; bar: Hounds Pacifier, Mercenary Guild 50% | none given |
| Squin [kz:squin] | Border Zone, Shek; 45 buildings, 6 wind generators (dims when wind drops) | 2 general stores, machinery, heavy weapon, armour shop, 2 bars (Ruka, Kang always; thieves) | Esata and Mukai dead, Flying Bull alive: Kral's Chosen; all three dead: Berserker ruin |
| Waystation [kz:waystation] | four Tech Hunter outposts (Border Zone, Hook, Grey Desert, Stenn Desert); radius 35 | mechanical shop, bar, Robotics Workshop only in the Border Zone one; start of Freedom Seekers | |
| Blister Hill [kz:blister-hill] | Okran's Pride; 226 buildings, 25 mounted crossbows | Phoenix (16), guards 13x2, gate 9x3, Inquisitors, armoury, weapon, machinery, hats, boots, clothing, armour, bakery, 3 bars, Thieves Guild | Phoenix dead: Flotsam Ninjas (Moll alive) or outlaws or ruin |
| Bad Teeth [kz:bad-teeth] | Okran's Pride, 82 buildings, 10 turrets | 35 squads, every shop, 3 bars; start of Holy Nation Citizen | five versions (half destroyed, Shek, Okran's Chosen, destroyed, United Cities) |
| Stack [kz:stack] | Okran's Gulf, 137 buildings | Seta (combat 80), barracks 2x13, gate 3x9, shops, 3 bars | Seta dead: Shek or Kral's Chosen or ruin |
| World's End [kz:worlds-end] | Arm of Okran, Tech Hunters, 83 buildings | University of Machinists (Finch, Iyo, 10 Machinists), weapon, hat, crossbow, armour shops, 4 bars, 4 hydroponics, 2 gate squads | |
| Admag [kz:admag] | Stenn Desert, Shek capital, hilltop, one gate, 128 buildings | HQ (Esata, Five Invincibles, Bayan, Seto), Thieves tower, 5 shops, 2 bars (Ruka, Kang, 12-slot mercenary list) | Seto gone: weakened; Esata dead: Berserker ruin |
| Last Stand [kz:last-stand] | Spider Plains, Shek fortress, 157 buildings | 6 Hundred Guardian squads, weapon shop (Fragment Axe, Long Cleaver, Plank), armour shop, bar | |
| Heft [kz:heft] | Great Desert, Emperor Tengu, 271 buildings | palace 22, 15 shop/guild squads, slave shop, 2 bars | Tengu dead: Empire Peasants; Famine versions (Ren, Wada, Longen or Ruben dead) |
| Stoat [kz:stoat] | Great Desert SW, Lord Inaba, 4 gates with Samurai | fed by two slave camps | seven candidates: half-destroyed (2), takeover, Yabuta, famine, famine half-destroyed (2) (guide said four: Famine, half-destroyed, Yabuta ruin, Tech Hunter town; data: TOWN "Stoat" override list) |
| Heng [kz:heng] | Great Desert, United Cities (guide said Traders Guild hub; data: owner, TOWN "Heng"), 60 buildings | 15 squads, 2 bars, Noble House with 5 hooded guards | peasant takeover, half-destroyed, famine |
| Catun [kz:catun] | Bonefields plateau, United Cities, 133 buildings | Catun Scrapmasters (weapons, grades 30-40), bar | Lord Shiro not alive: Fishman town (15 squads) |
| Shark [kz:shark] | Swamp, Swampers; Big Grim 40+ (guide said Hounds HQ; data: owner Swampers, the Hounds own Rot, TOWN "Shark"), 217 buildings | Dancing Skeleton bar, casino, smithy, big shop, travel shop, fish and drug stall | the three bosses decide HQ; Rot becomes spider ruin |
| Mongrel [kz:mongrel] | Fog Islands, independent, anti-slavery | Shinobi Guards (combat 65), HQ Arc, all shops, up to 10 recruits | |
| Flats Lagoon [kz:flats-lagoon] | Tech Hunters on platforms, 45 buildings | mechanical shop, travel, headgear, Ranger, armour shops, 2 bars (Chad), backpacks, robotic limbs, maps | |
| Black Desert City [kz:black-desert-city] | Deadlands, Skeletons, 89 buildings | Skeleton Bar, large storage, Armoury (33 swords), Robotics Shop (prosthetics, tier 4) | |
| Black Scratch [kz:black-scratch] | Outlands, Tech Hunter HQ, 165 buildings | Great Library (200 stock, about 70% blueprints), robotics, crossbow, machinery shops | |
| Mourn [kz:mourn] | Bonefields, Tech Hunters, 285 buildings | no gate guards, no power, turrets at 1/5 effect; slave rebellion ruin | Great White Gorillo locked in HQ |
| Spring [kz:spring] | Stobe's Gamble, Anti-Slavers, 29 buildings | Tinfist's HQ (10), Tech Hunter shop, Ranger shop (most complete crossbow shelf), robotics (expensive), houses for sale (about 32,000 Cats) | none |
| Crab Town [kz:the-pits-east] | Pits East, Crab Raiders | capital squad 15-19, crab shop (young crabs), smithy, bar with 8 crab groups | |
| Cannibal Capital, First Village, Cannibal Villages [kz:cannibals] | Cannibal Plains, Darkfinger | cages, cooking pits | see section 8 |
Tech Hunter facts: anti-slavery, treat strangers' wounds, post no bounties [kz:flats-lagoon, spring].

## 6. Ruins and labs
- Ancient Ruins (faction, 14 interiors: Ancient Labs, Ancient Tech Lab, Crumbling Labs, Dead and Deadland Workshop, Lab Ruin, Post-Ancient Workshop, Ruined Control Tower, Workshop Complex, Empire Lab, Infested Lab, Reprogramming Workshop,
  Swamped Lab, Ashland Dome Ruin) [kz:ancient-ruins]. Relation -100 to everyone and the player; "not real" (killing is no crime, no bounty); no patrols. Guards: Security Spiders 2-13 in labs; Blood Spiders 5-25 in Swamped and Infested Lab;
  Broken Model 30 and Broken Skeletons in workshops; "Error Code" Skeletons 25-28 in the Reprogramming Workshop; empty shells elsewhere. King Gorillo nests in Crumbling Labs. Locks (doors, chests, cages) level 40 +-25
  (Holy Nation cities 25-35). Trade culture Ashland: books cannot be traded. Loot: first aid kits, splints, steel bars, iron plates, motors, power cores, robotics components, Ancient Science Books. Knocked out inside: machines do not eat, but stay.
- Lost Library [kz:lost-library]: 10 on the map (6 in Shun, 1 each Leviathan Coast, Darkfinger, Wend, Vain). Intact library holds 33 items and one of each map; ruined outbuildings hold 15 items. Door lock = 44 + building bonus +-22, 52-96;
  chance p = 0.9 / 2^((lock - skill)/10), capped 0.9. Blood Spider groups 6-15 outside. Maps point to: Military Documents -> Lost Armoury; Old Treasure Map -> random lab (Ancient Tech Lab 15%, Spider Factory 10%, Narko's Trap 10%, others 5% each);
  Engineer's Map -> workshops (Post-Ancient 43.5%, Deadlands 34.8%, Dead 17.4%, Complex 4.3%).
- Lost Armoury [kz:lost-armoury]: 9 (Shun, Iron Valleys, Deadlands x2, Pits, east coast, Leviathan Coast x3). Secret; lock 44 + 40 +-22, 62-100; Security Spiders 1-4 behind the door; items assigned once per new game with a fixed seed (Expert and Masterwork armour, Catun and Edge weapons, crossbows, prosthetics); value range 10,000-100,000.
- Security Spider guards worth: each drops 6 iron plates, 4 electrical components, 1 Skeleton Muscle (about 3,600 Cats) [kz:security-spider].
- Narko's Evil Tower: 2 Security Spiders, Ashlands map, artifact value 40,000 [kz:ancient-ruins].
- Nests are in section 7.

## 7. Creatures
### Shared rules [kz:creatures; wiki-derived, with [data] marks as given]
- Age is level: health, strength, size and speed scale with age 0-1 (goat and Garru scale 0.35-1.0; guide said wild goat 0.7-0.9, garru 0.6-0.8; data: ANIMAL_CHARACTER "Goat", "Garru". Per the page unique individuals go above 1; Great White Gorillo is 0.25-0.85 with health x1.25; guide said 1.7-1.8; data: ANIMAL_CHARACTER "Great White Gorillo"). Squad age = max(0, random x spread - 0.1 + base x 0.01) [data].
- Natural weapons: goats, raptors, Bonedogs, wolves, Landbats cut (x4.0); Garru and tame bulls weak (0.4/0.8/0.4); Gorillos knock out only (pierce 0, blunt 1.0); crabs, spiders, Beak Things, Cleanser Units pierce (1/1/1). Pierce is deducted in flat points by armour [data].
- Animals cannot be interrupted, do not block or dodge; attacks on them always hit [data].
- "Death items": taking the whole drop stack from a live non-player animal kills it at once [data]. Nests refill slowly (Skimmer nest about a day) [claim].
- Eggs (Beak Thing 4,200 Cats each, 6 kg, 4x5 slot; crab about 240) do not hatch; sale only [kz:beak-thing, crab].
- Behaviour classes [kz:creatures]: attack on sight (Beak Thing, Blood Spider, Skin Spider, Skimmer, crab, Gorillo, Cleanser, Landbat); neutral unless an enemy (goat, Garru, River and Swamp Raptor); home defence (Swamp Turtle);
  depends on squad (Bonedog, Mountain Dog, Wild Bull, Boneyard Wolf). Smell fields exist for Beak Thing, Bonedog, Mountain Dog, Boneyard Wolf, raptors; actual effect UNVERIFIED.
- Animals take no weather damage. Surround slots: humanoid 1, goat 1, crab, Garru, Skimmer 2, Gorillo 3, Cleanser 4 [data].
- Squad names with "aggressive" use "attack enemies and neutrals" patrol; others neutral [kz:the-unwanted-zone].

### Species (adult figures; speed in mph; wild individuals are younger) [kz:creatures and species pages]
The mph figures are not in data (engine-internal); race records hold only a walk speed.
| creature | combat | part health | speed | behaviour and eating | drops (value) | where |
|---|---|---|---|---|---|---|
| Bonedog [kz:bonedog] | 20 | 170 | 16-17 | gnaws corpses and food only, not downed living people; plays with severed limbs, eats it after about 45 game minutes; night pack 1-6 (sleeps by day), day pack 1-7; heals itself 1.5x | skin 1, teeth 4, meat 3 (about 450 Cats) | Hidden Forest, Stenn, Hook, Eye, many deserts; sold as pups |
| Mountain Dog | 30 | 220 | 17 | moves only with Cannibal Hunters | | |
| Boneyard Wolf [kz:creatures] | 40 | 300 | 20 | packs, High and Bonefields | | Bonefields, High Bonefields |
| Goat [kz:goat] | 10 | 150 (limbs 100) | 20 | herbivore, neutral until hit, then does not flee; heal rate x2; herd 1-12 (+0-2 kids); "tougher than it looks" | skin 2, meat 7 (about 690) | Hook (densest), Hidden Forest, Stobe's, Sinkuun, Border Zone |
| Garru [kz:garru] | 30 | torso 250, forelegs 100; blood only 130-140 | 26 | herbivore; warning growl, stand still to calm; family 1-3 + young, herd 4-15 | skin 3, meat 10 (about 1,000) | Hook, Great Desert, Border Zone, Bonefields |
| Pack Beast (tame Garru) | 22 | 250 | 25.5 | carries Garru Backpack (6 kg, 2,000 Cats, load counts 1/10, stack 6/slot) | skin 4, meat 10 | caravans, Heng bars |
| Wild Bull [kz:wild-bull] | 20 | 200 | 20 | herd 3-6 (+calves), Skinner's Roam 8-16 + 7; guards no base; hind legs hit 1/5 as often | skin 4, horn 2, meat 10 (about 1,560) | Skinner's Roam, Okran's Gulf |
| River Raptor [kz:river-raptor] | 10 | 100 | 10 | eats crops and corpses, hits back; walks through open gates | skin 1, dirty meat 4 | Okran's Pride, Leviathan Coast |
| Swamp Raptor [kz:swamp-raptor] | 30 | 150 | 10 | eats hemp fields (appetite x2) and fresh corpses, not downed living people; nests of 3-12 | hide 1, dirty meat 6 | Swamp, South Wetlands, Burning Forest |
| Swamp Turtle | 10 | 150 | 7.8 | defends home only | | Swamp, Burning Forest |
| Skimmer [kz:skimmer] | 35 | 240 | 14-16 | pack sleeps buried 17 h, awake 23:00-06:00; wakes and attacks anything near; lone ones roam by day; drinks nutrition; Desert Sabre x2 | claws 6 (about 90 each), meat 2 (about 600) | Skimsands, Great Desert, Heng |
| Beak Thing [kz:beak-thing] | 35 | 400 (head 250; Elder 650+) | 38 | attacks all living things (even other beasts); goes to eat downed people (feet up [claim]); speed set by age not skill | skin 6 (240 each), meat 5, foul 12 | Bonefields, Gut, Vain, Crater, Unwanted Zone, Leviathan Coast, Cannibal Plains |
| Crab [kz:crab] | 35 | 200 | 12 | poor sight (half field); allied with Crab Raiders; cannot enter buildings; eggs 0-49 per nest | meat 6 | Howling Maze, Greenbeach, Pits East, Unwanted Zone |
| Blood Spider [kz:blood-spider] | 40 | 30 (blood 29) | 13 | glass cannon (bite about 63); drains hunger from downed; cannot swim but walks the lake bed at 2x speed; heals self and gets up | teeth 2 | Swamp, Burning Forest, Venge, Shem |
| Skin Spider [kz:skin-spider] | 40 | 100 | 13 | drains hunger from pinned target (Strength penalty), prefers open ground; Bugmaster keeps 15 | claws 2 (180) | Spider Plains, Arach, Shun |
| Iron Spider [kz:iron-spider] | 40 | 200 (oil) | 11 | Old Machines; shut-down looking ones on the ground may be live; does not eat | iron plates 6, electrical 2 (about 1,380) | Ashlands, Deadlands, Iron Trail, Venge, Forbidden Isle |
| Security Spider | 60 | 120 (oil) | 11 | guards labs; hits 82-95 | see section 6 | labs |
| Gorillo [kz:gorillo] | 60 | 340 | 15-17 | solitary, knock-out damage only; ignores Beak Things, Western Hive, herbivores; Black Gorillo 80, King Gorillo (Crumbling Labs, all 100) | skin 6 (black 8) | Vain, Shun, Stobe's Gamble, Sniper Valley |
| Landbat | 30 | 375 | 14 | flocks 1-10, cloud 18-30 | | Stobe's Gamble, Crags, Pits |
| Leviathan [kz:leviathan] | combat stats 40, animal strength 90 (guide said Str 80, MA 75; data: ANIMAL_CHARACTER "Leviathan") | 7,500 | 9 | not aggressive; turns on parties of 3 (10%), 4-5 (30%), 6+ (50%); family 1-2 adults + 0-3 young; never despawns when far | Leviathan Pearl x1 (10 kg, 3x3, 20,000) (guide said Orb; data: ITEM "Leviathan Pearl") | Leviathan Coast, Bonefields, Sniper Valley, Stobe's Gamble |
| Cleanser Unit | 50 | 2,500 (oil) | 9 | Ashlands robot | AI Core | Ashlands |
- Large uniques: Great White Gorillo (Mourn HQ), King Gorillo (Crumbling Labs), Megacrab (Lost Town), Megaraptor (Raptor Island, health 1,050), crab tournament giants [kz:creatures].
- Eating the downed: Beak Thing has dedicated behaviour for it, Blood and Skin Spiders drain hunger from the downed; Bonedog and Swamp Raptor eat only corpses [kz:beak-thing, blood-spider, skin-spider, bonedog, swamp-raptor].
- Fogmen [kz:fogmen]: lost Hive (workers 50 per part, Heavies 100, Fog Prince 75; no armour; they are not immune to acid, unlike other Hive). Up to 13 Deathyards on the Fog Islands (craters with prisoner poles), also Tower of Fog;
  Deathyards also grow in Okran's Gulf, Dreg, Vain after a queen falls. Take limbs first (Skeletons mostly ignored) [claim]. Prince head 6,000 Cats; Prince always brings 3-5 Heavies.
- Purchasable animals: Nomads (goats, Pack Beast, Bonedogs, Pack Bulls, Wild Bulls; restock daily), Holy Farms (Bonedogs, Domesticated Bulls), Crab Raiders (young crabs). Shops sell pups of age 0; entering buildings varies by species [kz:creatures].
  "Buying an animal strips its stats" is [claim].

### Nests [kz:creature-nests; data]
Eleven kinds; public sites except river and Swamp Raptor nests; guards slowly refill; radius 350 (Fishman 60).
| nest | residents | contents |
|---|---|---|
| Wolf Den | 10 | dung, bones, 0-4 weapons, 0-4 odds |
| Boneyard Wolf Den | 10 | same |
| Beak Thing Nest | 15 | bones, 1-6 weak weapons, eggs 1-10 |
| Gorillo Nest | 9 | 0-2 weapons |
| King Gorillo Nest | 15 | 20 high-grade items (sabres to nodachi, armour tin cans to samurai armour) |
| Skimmer Nest | 18 | nothing |
| Crab Nest | 15 | eggs 0-7 |
| Fishman Nest | 35 | rubbish, fish, eggs 0-3, campfires, prisoner poles |
| River Nest | 25 | none |
| Swamp Raptor Nest | 20 | none |
| Megaraptor Nest | 15 | 20 high-grade items |

## 8. Roaming and standing squads of the wilds
Draw rule: each biome has a list; weight / total of eligible entries; each same-type squad already present cuts the weight; target count = sum over loaded cells of density x global population multiplier [kz:danger-zones, purple-sands].
- Starving Bandits [kz:starving-bandits, hungry-bandit-leader]: hungry drifters, about a quarter lower strength, weak; want food only (loot downed characters for food, including meat in animal packs). Groups 5-9 + leader, aggressive 6-10 (Border Zone only,
  occupies towns), large 9-16, giant 42. They walk up and ask for money: 50 Cats no change, 500 Cats +2 relation, more raises relation toward friendly. Hostile to the old Empire and police; Holy Nation arrests them. Most in Dreg, Okran's Gulf, Pride, Valley.
  Leader skills about 8, ordinary about 5.
- Dust Bandits [kz:dust-bandits]: matched gear (Spiked Helmet, Heart Protector, Armoured Rag Skirt, Samurai Boots); mostly Greenlanders with some Shek; demand a toll (500 Cats usually passes; 300 draws a complaint); camps of about 25; Dust King Tower
  (30,000 bounty, 35,000 live; cell holds Cat); Dust Boss bounty 25% of 2,000+-1,000.
- Reavers [kz:reavers]: rebel slavers, Valamon (Shek king) at the Ark in Stobe's Garden; neutral to a new player; knocked-out people wake in a cage at a camp or the Ark; ranks from Reaver Slave to Iron Reaver.
- Cannibals [kz:cannibals]: not human; skills about 17 (Scrawny 9, Chief 30, Mighty Canhead 30 / Str 60, Meat King 40 / Str 80, Grand Wizard about 50, bounty 40,000); same speed as Greenlanders; acid-immune; carry targets to cages, execute when cages are full;
  raid notice chance over 10%/day within 2 km, none beyond 4 km, 4-5 days between; raids 6-25, Scrawny 10-35; they mistake any Skeleton for "the Inedible One"; an all-Skeleton party not being carried off is a [claim].
  Territory: Cannibal Plains, Darkfinger; patrols reach Northern Coast, Berserker Land, Bast, Okran's Valley, Dreg, Purple Sands, Hidden Forest. Expands if Tengu dies (breeding grounds in the Great Desert). Cannibal Hunters (Bastion, Robun; Mountain Dogs) are the counter.
- Sand Ninjas [kz:sand-ninjas, ninja-raid]: Cactus Den in Spine Canyon; Ninja 25/stealth 45, Jounin 40/60 (6,000-10,000 bounty), Oni 60/60 (about 10,000); raid on a base within 3.5 km about 14%/day, zero at 5 km, only while not allied to Cities or Traders Guild and Oni alive.
- Bloodraiders [kz:bloodraiders]: hostile to everyone, camps appear at random in Spine Canyon, 3 squads of 3-11, skills about 22-30.
- Bounty hunters [kz:bounty-hunters]: not hostile unless Cities bounty is high; Watcher's Rim camp targets the Bugmaster.
- Nomads [kz:nomads]: no territory, pass through 21 regions, anti-slavery, neutral; Goat Herder's Camp is a free resting spot (campfire, bed, no guards); "Beast Trader" caravan walks by with 8-10 herders.
- Shek patrols (1 Hundred Guardian + 4-8 warriors), Holy Army patrols 11-17, Inquisitor tours 9, Flotsam Ninja patrols 10-15, Mercenary Guild squads 4-7, caravans 9-25: see region lists.
- Wanderers appear only when the owner NPC is alive (or dead): the same table of conditions produces remnants (Band of Bones remnant 2-4, Kral's Chosen remnants 3-6, Berserker remnants 2-5, Skeleton Bandit remnants 1-5).

## 9. Races (see also progression-and-races.md section 9)
- Playable at start: Greenlander, Scorchlander, Shek, Hive Prince, Hive Worker Drone, Hive Soldier Drone, Skeleton [kz:races]. Southern Hive counterparts, P4 Unit, Soldierbot can be recruited but not chosen. Cannibals, Fishmen, Fogmen, Queen not playable. Fishman playable flag true, no race group (cannot be chosen) [inferred] [kz:races].
- Starting-skill and XP multipliers x1.2 good / x0.8 bad: Greenlander + cooking, farming, science; Scorchlander + weapon smith, armour smith, athletics, dodge, stealth, dexterity 1.1, - cooking, farming, labour, strength 0.9; Shek + melee attack, toughness, strength 1.1,
  - athletics, dexterity 0.8, dodge, farming, labour, robotics, science, stealth, thieving; Hive Prince dexterity 1.2 + toughness, perception, stealth, athletics, lockpicking, thieving, medic, science, - strength 0.8, labour; Worker + dexterity, toughness, stealth, athletics, thieving, labour, farming, turrets, engineering, - strength, science, cooking;
  Soldier + melee attack, toughness, - perception, engineering, robotics, science, both smithing, medic, farming, cooking; Skeleton + heavy weapons, turrets, robotics, - dodge, stealth, thieving. Weapon-skill XP does not take the race factor [kz:races].
  DISAGREE with progression-and-races.md: that note lists Skeleton "+ robotics, turrets" and Hive Prince "strength 0.8 not a slowed skill"; kz lists strength among Prince slowed skills and heavy weapons for Skeleton. Not reconciled.
- Physiology table (hunger/heal/bleed/part HP/blood/run/combat-move): in progression-and-races.md. Extras here [kz:races]: vision multiplier Scorchlander 1.25, Skeleton 1.25, Hive Worker 0.5; combat move speed Hive Prince, Worker 1.2, Soldier 1.1, Skeleton 0.9;
  hit-weights: Greenlander head 80, chest 140, stomach 140, limbs 80, right arm 40; Shek swim speed x0.5 (swimming 100 = about 5.6 mph vs 9.8); Skeletons cannot swim and walk the bottom; hunger from full 300 to 0 while moving: Greenlander 180 h, Scorchlander 200, Shek 144, Hive Prince/Worker 360, Soldier 300.
- Weather immunity [data]: Skeletons (dust, acid, burning, gas); Hive (workers, soldiers, prince, queen, Southern Hive) acid only; Cannibals acid; Fishmen acid and gas; Deadhive/Fogmen none.
- Equipment limits [kz:races]: humans all; Shek all except Wool Hat, Hat, Forehead Wrap, Offset Wrap (four human-only headpieces) and four Hive-only shirts; Prince and Worker no shoes, most shirts and hats; Soldier no hats, no shoes, few shirts; Skeleton no hats, shirts or shoes. (Progression note says Soldier shirts allowed; kz says "a few".)
- Slave value coefficient [data]: Greenlander 100, Scorchlander 50, Shek 50, Prince 100, Worker 250, Soldier 75, Skeleton 400, Fishman 10; value = clamp(int(Str + melee + Dex) x coef/100, 1000, 20000), sale half. Shek about 2,300 vs human 2,500 [kz:shek] (page figure, differs from the coefficient: UNVERIFIED which applies).
- Treatment by faction [kz:races]: Holy Nation: Greenlanders and Scorchlanders human; Shek beasts (invaders without a human escort); Hive hollow, need a human escort; Skeletons apostles of the dark god, hostile on sight. United Cities: Greenlanders main population; Scorchlanders guards and caravaners; Shek minority in mercenary and crime work;
  Hive second-class, many slaves; Skeletons rare, not excluded by law. Shek Kingdom: humans are "Flatskins"; Hive weak, provoked; Skeletons rare.
- Share by faction (weights in the race list) [kz:races, shek, scorchlander]: Shek 73% of the Rebirth slave camp, Yabuta about 43.5%, Raiders 40%, Mercenary Guild 37.5%, Traders Guild about 21.7%; Scorchlanders Shinobi Thieves about 56%, Sand Ninjas 50%, Swamp Ninjas about 45%, Black Desert Ninjas about 44%, Flotsam Ninjas about 32%.
- Mongrel race weights: Greenlander 150, Scorchlander 60, Shek 60, Soldier Drone 60, Worker 30, Prince 10, Skeleton 4 [kz:mongrel].
- Hive [kz:hive]: eggs by the Queen only (parthenogenesis); about one Prince per 20 Workers and 20 Soldiers; Western Hive (beige, open, caravans, Vain and Dreg), Southern Hive (pink-purple, closed, Royal Valley), Fogmen as the lost branch. A Hive caste in the squad makes Hive village traders refuse trade (page claim).
  Hiveless (Hive Exile start) is cut off from the Queen link [kz:hive].
- Origins are lore inference or speculation on the pages (Shek from Enforcers, Hive from Cat-Lon, Skeleton from the First Empire) [kz:races, shek, hive, skeleton].

## 10. Game starts [kz:game-starts; 13 starts; data]
Difficulty labels describe only the first minutes; they do not change XP rules. Advanced start options (squad size multiplier) change the slave start only.
| start | place | cash | squad | relations and notes |
|---|---|---|---|---|
| Wanderer | The Hub | 1,000 | 1, Iron Club (description says rusty sword, none exists) | none |
| Wandering Trader | Trader's Edge | 0 | 1 + adult Bull with hacksaws 6, luxury goods 5, kits 2, rice 2 | Traders Guild +75 |
| Holy Sword | The Hub | 100 | 1, Nodachi (Blade Runner grade) | Holy Nation -100, Noble Circle -100, bounty 20,000 with Holy Nation and United Cities (no bounty field on the start record); only on this character. Noble Circle has no members; Cities hostility UNVERIFIED |
| Cannibal Hunters | Cannibal Village | 9 | 2 | attacked from the start |
| Hive Exile | Hive Village | 0 | 1, nothing; Hive races only | Hiveless; trading with Hive village merchants reportedly impossible UNVERIFIED |
| Son of a Captain | The Hub | 0 | 1, Katana (Catun Junk Master) | Holy Nation -100, Cities +100 |
| Slaves | Rebirth mine | 0 | 2, shackles, malnourished (hunger 170 of 300) | Greenlander, Scorchlander, Shek, three Hive; south and west gates have crossbow guards, east is the way out |
| Rock Bottom | Great Desert (66484, -90000); page: east of Little Bartai (no town of that name in data) | 0 | 1, naked, missing an arm (side UNVERIFIED), malnourished | starving is a crime in Cities law (page) |
| Empire Citizen | Sho-Battai (guide said Little Bartai; data: no such town, NEW_GAME_STARTOFF "Empire Citizen") | 750 | 1, Iron Club | |
| Holy Nation Citizen | Bad Teeth or Stack | 200 | 1, Iron Club + The Holy Flame | Holy Nation +15; Greenlander or Scorchlander only |
| Guy with a Dog | Bast | 13 | 1 + young Bonedog, malnourished | warring armies at the start |
| Freedom Seekers | Waystation (-31700, 10975 = cell [25,34]) | 4,000 | 6 (4 settlers, 1 with blueprints, 1 veteran), each 5 building materials, 5 iron plates, 4 rice | veteran has 20,000 Holy Nation bounty (practically harmless; no bounty field on the start record) |
| Nobodies | The Hub or Waystation ruins | 0 | 5, iron bars, malnourished | |
- Malnourished flag sets hunger 170 on creation, not for robots [kz:game-starts].
- Hub is reached first by most games; routes judged least risky by the site: Hub - Squin - Waystation ring; Stack in Okran's Gulf for training (human-only squads); the Swamp after combat stats about 30 [kz:locations].

## 11. Not found / unverified
- Greyshelf, Royal Valley and Sniper Valley numbers are data; their narrative parts were read only as summaries here.
- Region pages for Eternal Town, Shun, Disgrace, Greenbeach, Stobe's Garden, Cheater's Run, Hellish Wastes, Trickster's Path and the Abomination Zone were not read; the hazard pages use their names.
  No biome group in data is named Eternal Town, Disgrace, Hellish Wastes, Trickster's Path or Abomination Zone [data].
- Several tables are weights in the spawn lists; real spawn frequency also depends on how many of that kind already stand in the world. Resolved numbers are not on the pages.
- Page claims marked [claim] (gas minutes, "80% acid protection is enough", Beak Thing feet-first, goat/animal stat loss at purchase) are not confirmed by the data the site cites.
- Reference to the Fandom wiki and reddit: not read.
