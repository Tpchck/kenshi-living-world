> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Criminal paths: one web of mechanics under the pressure of the land (research, 29.11)

Playtest word 1 (29.11): the player grows by drugs, base, war; lean the build so the player is a criminal in any case, you
cannot please everyone. Playtest word 2 (29.11, same weight): growth is a combination of all mechanics in order to survive;
the world pushes toward adaptation indirectly, through the environment. So: paths are strands of one web, the benefit
stays, the risk comes from places, weather, food, beasts, laws of the land, prices and shortages, and what neighbours do
to each other; never a push aimed at the player. One law for NPCs and the player (concept rules 2, 6; ADR 0013).

Marks: [data] merged load order (tools/kmod.py, data/world_ref.json); [doc] docs/vanilla or docs/engine; [game] seen in a
log or save; [?] unknown. "Installed" = commit 51b2588 (28.11 22:05); "committed" = written since, not installed.
Builds on, does not repeat: ADR 0013, 0014, docs/vanilla/ref/underworld-economy.md, recognition.md, robbery.md,
economy-base.md, factions-world.md, docs/ideas/synthesis.md (H8), bases-progression.md, law-crime.md, economy-trade.md,
ecology-world.md, rules/turf.json (being written).

## 1. Facts that decide

### 1.1 Who searches bags, where, how often, what follows [data, doc recognition.md 3]
| search | who | where | condition | frequency | outcome | state |
|---|---|---|---|---|---|---|
| UC gate "Drug bust bribe" | Empire Gate Guard | outside UC walls | player target, reads backpacks | 48 h per speaker | bribe 2,000-5,000, bounty, arrest | vanilla |
| HN gate "drug check part 2" | Holy Gate Guard | outside HN walls | player, same race as guard, relation < 75, no robot limbs | 6 h | bounty 3,500-15,000, arrest, attack | vanilla; Astartes race likely not stopped [?] |
| Shek "Bag search" | Shek Gate Guard | outside Shek walls | relation < 50, not ally; no player condition | 6 h, 30 % | bounty 5,000-15,000 | vanilla; NPC targets [?] |
| our `law` row | Paladins, City Guard, police, Hundred Guardians | anywhere (roads only once `street` is in) | player carrying an item illegal for that culture | 15 % per meeting, 1 week per speaker | the vanilla second stage | installed, no sign yet |
| our `street` row | the same four packages | inside their towns | any player squad met (clean ones pass); NPC targets get the face check only | 5 % (NPC 3 %), 1 week | vanilla gate tree; face check by bounty tier | committed |
| sale checks | the engine (`smugglingTradeCheck`, `stolenGoodsDetectionCheck`) | trade window | ordinary traders do not take contraband where banned | engine-internal | "discovered smuggling" message, bounty [?] | vanilla, numbers unknown |
| base search | Inquisitor, "Searching player base" | player towns only | dialogue | [?] | [?] | vanilla, never seen |

- What counts as contraband is ITEMS_CULTURE `illegal goods` of the faction culture; a town culture changes prices only (fcs.def) [data].
- A backpack held, not worn, passes the UC search: player report only [?].
- Smuggling bounty 5,000, fencing 1,000 (engine values, kenshi.zone) [doc]; no crime table in data.

### 1.2 What each power bans (installed culture records) [data, check/open-problems-data.md 2]
| culture | bans | price of Hashish |
|---|---|---|
| Holy Nation | 21: Hashish, Ancient Science Book, AI Core, holy books, Fuel Pellet, Lurker Venom, Garru Dust, skeleton CPU, four organs, Slave Brand, others | 400 % |
| Empire (UC, Guild) | 11: Hashish, Bloodrum, Hemp, Lurker Venom, Garru Dust, two fish dishes, four organs | 1,200 % |
| Free Traders, ronin | 9 (Empire minus Lurker Venom and a fish dish) | 1,200 % |
| Slave Traders | 9: Hashish, Bloodrum, Hemp, Lurker Venom, Garru Dust, four organs | 600 % |
| Shek | 7: Hashish, Lurker Venom, Garru Dust, four organs | 350 % |
| swamp gangs, Tech Hunters ("empire lawless"), skeletons | nothing | 100 % swamp; Flats Lagoon 500 % by town override |
- Holy illegal buildings were cut by Kaizo.mod: research benches and the skeleton bed are legal on Holy land now [data].

### 1.3 Selling illegal or stolen goods [data, doc economy-base.md]
- Illegal: only shops flagged `buys illegal` take it, by the law of their town; vanilla 5 of 109 trading squads, installed 62 of 504.
- Stolen: half price; caught 60 % at Thievery 0, 0 % from 70; caught = shop closed to the faction (players); `buys stolen` vanilla 18, installed 88.
- Our model (installed): `contraband_caught` 25 % on a player sale of a Holy-banned category, relation -4; never ran. Committed: per item (2373d08).

### 1.4 Who raids a base and why [doc factions-world.md 7, bases-progression.md]
Tax (UC 3,000 a week within 2.5 km, Guild, Shek tribute, Holy prayer day), punishment for refusal (UC 20-30 enforcers),
slave raid (5+ people within 2.5-4 km of a Slave Trader holding, not ally of slavers, Guild or UC), drug raid (hemp
buildings on Imperial land, 20 men, unseen), location raids regardless of relation (cannibals, Skin Bandits, Crab Raiders,
Fogmen, Blood Raiders, Dust Bandits within 2 km of their tower), retaliation after a killed leader. Merged: 141 hostile
campaigns from 49 factions, none seen in any save of ours. Empty bases and town houses are not raided.

### 1.5 Pairs that make pleasing everyone impossible (relation <= -50 among the powers) [data world_ref]
| if you serve | you stand against (they are its sworn enemies) |
|---|---|
| Holy Nation | United Cities, Shek, Flotsam Ninjas, Holy Nation Outlaws (the Hub), Mongrel, Machinists, Skeletons |
| United Cities (allies Guild, Slave Traders, Police) | Holy Nation; Anti-Slavers |
| Slave Traders, Manhunters | Anti-Slavers, Rebel Farmers, Mongrel |
| Anti-Slavers (allies Flotsam, Shinobi, Tech Hunters, Outlaws) | Holy Nation, UC, Guild, Slave Traders, Manhunters |
| Shinobi Thieves (the fences) | Police |
| Rebel Farmers | Traders Guild, Shinobi Thieves, Holy Nation Outlaws |
- UC and Shek are not enemies, Tech Hunters and the Mercenary Guild have no sworn enemy among powers: a neutral path exists.
- Engine: allying with A does not make A's enemies hostile; only joining dialogues cost (Anti-Slavers -30 each with UC,
  Guild, Slavers; Flotsam: Holy -75). Allies (+50) stop gate searches and ignore the player's bounty [doc].
- Installed ripple (KMM_Bridge): harm to a big faction reaches its allies; help reaching its enemies does not exist.

### 1.6 The start already sits on the hole
Castaway: three Astartes (Elite) primarchs with no cats about 500 units from Flats Lagoon (Tech Hunter capital, lawless culture,
Hashish 500 %, 62 illegal buyers in the world, Mourn next) [data]. Bounties from UC and the Holy Nation, never
decaying: the squad is a criminal to two of three powers from day one. Flats Lagoon region roams: bounty hunters 5 %, Black
Dog extortionists 2 %, Beak Thing and hyena nests [data]. Road hunters of `law` are added to major-faction biomes only.

## 2. Paths: now, hole, anger, danger
Side: W = NPC and world behaviour (ours to decide); P = changes how the player's squad is searched, fined, raided or
stands with powers (asked alone).

| path | vanilla | build now | rich-and-safe hole | angers | danger source, lever, proof | size | side |
|---|---|---|---|---|---|---|---|
| drug trade | swamp 100 % to 350-1,200 % markets; gate searches; few buyers | installed: 62 buyers, patrol search on carriers 15 %/week; committed: per-item law, street checks, turf (writing) | Swamp or Smugglers Bar to Flats Lagoon / Mourn: no law at either end, start money, buyers refill | nobody on that route; the culture's law elsewhere | gangs at war over the ground and its carriers (turf crews, toll, rival runners); fence cash by place; law on border roads. Data dialogue + spawns (vanilla mechanism; NPC targets [?]) | M | W (border searches P) |
| other smuggling (organs, venom, books, cores) | Holy bans books and cores | 21 Holy items, organs banned by 4 cultures; NPCs cut organs (committed) | organs and cores sold in the lawless south | Holy Nation, Empire | inquisitor tours on roads (committed 6ec047a) with the per-item law; data | S | W |
| theft and robbery | bounty only if seen; Thievery 70 = no catch | 88 stolen buyers; robbing bandits is no crime | Thievery 70 plus fences in most towns | victim's faction, only if seen | fences keyed to place (economy-trade 19), a robbed shop stays wary (13); data flags, proven mechanism | S | W |
| slaving | downed to a slave shop, 500-2,500, no bounty | committed: bounties on slaver bosses, liberator patrols, hunters bandage prizes | hungry bandits to the shop forever; nobody on the road reacts | Anti-Slavers, Mongrel, Rebel Farmers, the sold one if he saw it | liberators on slave roads attack columns and carriers of captives; data packages; a "carrying a captive" condition [?] | M | W |
| anti-slaving | freeing = terrorism 5,000; joining costs -30 x3 | liberator patrols (committed) | none large: already UC's criminal | UC, Guild, Slave Traders, Manhunters | slave raids by land, manhunters; vanilla | - | W |
| bounty hunting | alive full, dead half; bandits no crime; roaming leaders respawn bounties | road hunters arrest by tier, poster wall, more bounties (committed) | bandit bosses for UC or Shek: no relation cost, endless supply | the gang (no relation), a leader's faction | rival hunters take the prize first (stage 1); a chiefless gang roams and robs (ADR 0014); Nemesis; data, arrival [?] | S | W |
| mercenary and war | war campaigns aim at the player; no NPC war | patrols of standing wars (committed); Siege never ran; ripple installed | fights in the wilds: kill event x0.025 off home ground | the side fought and (ripple) its allies | war bands on borders; retaliation campaigns; campaigns never seen | M | W |
| base and farming | raids by land, tax, slave raid; turrets trivialise | 141 hostile campaigns, ADR 0012 sizes; none seen | walled base with turrets; or land no raider reaches (not counted) | tax powers, slavers, local gangs; hemp on Imperial land | raiders by land, outcomes, boss death (H8); drug raid; vanilla campaigns, unproven here | M-L | P |
| mining and craft | ore and armour sales; fixed prices [?] | racket at walls runs; cash cap; town production by buildings (committed) | town house: mine, craft, sell; town houses are never raided | nobody | racket and turf as one "who takes money here" record; fence cash; runtime racket [log], data cash | M | W |
| ruins and relics | guards, hazards, RNG | RelicRace, lost blueprints findable (committed) | none safe: hazards already bite | Holy Nation (cores, books on you) | others hunt the artefacts (H4, arrival [?]) | M | W |
| research | books, cores; Holy illegal buildings | 1,258 research records; Kaizo cut Holy illegal buildings | benches on Holy land with no trigger | nobody | Holy illegal buildings back (open-problems 2 step 7) | S | P |
| recruiting | bars, slaves bought free (+4), prisoners | RecruitRace, ragged beginners (committed) | free bar recruits, no rival | slavers if you free; none if you buy | rivals recruit first; 5+ people opens slave raid and tribute (vanilla) | S | W |
| serving a power | +50: no searches, bounty ignored; joining costs | Castaway wanted by UC, HN; ripple of harm | ally UC: its bounty becomes moot in UC land; Shek ally offends nobody | the patron's sworn enemies (1.5) only by joining lines | help costs a share with sworn enemies (runtime ripple, overload [?]) | S | P |

## 3. The land: pressures, what they force, where they fail (playtest word 2)

### 3.1 Pressures by region or situation
| pressure | where [doc places-creatures.md] | build | forces the player to combine | fails to reach |
|---|---|---|---|---|
| acid rain, water, ground | Deadlands, Iron Valleys 100 %; Spine Canyon, Skimsands ~68 %; Vain, Black Desert water | vanilla | coats and hoods (trade, craft), immune races (recruiting), roofs (base) | skeleton, hive, fishmen squads; all of the centre and south |
| gas, burning, dust | Black Desert, Ashlands gas; Venge beams by day; Border Zone, Stenn dust | vanilla | masks and goggles, night travel, skeletons | same immune races; indoors |
| beasts and nests | Beak Things (Lagoon, Vain, Gut, Bonefields), spiders (Arach), raptors, hyenas | Herds, Predators (installed) | squad size, medics, carrying the downed, walls | town houses, walled bases |
| who finds the downed | robbed (Border Zone), enslaved (Great Desert, Outlands), eaten (Cannibal Plains, Fog) | robbers take nearly all cats (committed), cut (committed) | a second squad, rescue, cats kept apart (carriers, base) | a squad that never goes down near towns |
| food and water | fertility and water per region; 60 h per 100 hunger | NPC hunger left to vanilla | farm, trade or steal; travel range | skeletons; a full purse in any town |
| laws of the land | HN race, gender, robot limbs, books; UC searches, tax, slavery; Shek bags, tribute; swamp and south lawless | law row, street, posters, road hunters, start bounties | disguise, routes, alliances, bribes, fences | the lawless south and swamp: a wanted squad lives there forever |
| prices and shortages | fixed per game, culture multipliers | Stock shelves and restock, TGM prices (display [?]), racket x1.1, cash cap | travel between markets, production, carriers | the player's own volume (no answer [?]); buyers that refill |
| what neighbours do | raids by land, tax, wars of world states | Siege (never ran), fates (written), turf (writing), robbery | walls, allies, mercs, moving, scouting | town houses; empty bases; NPC wars that never cross the player's roads |

### 3.2 One mechanic alone is enough to live forever (the real safe holes)
| hole | why it holds | the pressure that fails |
|---|---|---|
| drug shuttle Swamp / Smugglers Bar to Flats Lagoon / Mourn | lawless both ends, 500 % price, 62 buyers, start money | law (none), prices (refill, no volume answer), neighbours (swamp gangs neutral to carriers); only beasts bite |
| town house with mining or crafting | town = shelter (P5), houses never raided | neighbours (racket touches stores only), prices |
| walled base with turrets and farms | raids routed under 20 %, sizes fixed by ADR 0012 | neighbours, food |
| Thievery 70 with 88 fences | no catch on sale, fence in most towns | law, prices |
| ally of United Cities | guards stop searching, ignore the bounty | law in UC land; HN gets no notice of the service |
| hungry bandits to the slave shop | no bounty, no road reaction | neighbours (liberators committed, unseen) |
| skeleton or hive squad | no food, immune to weather | food, weather |
| wanted squad in the lawless south | UC and HN law stops at their land; road hunters only in major biomes | law (except 5 % roaming hunters at Lagoon) |

### 3.3 Pairs of mechanics still unconnected
weather - prices (hazard gear and food not dearer where the sky hurts); weather - NPC movement (nobody waits out a storm,
ecology-world 11); food - robbery (hunger does not make robbers, economy-trade 7); beasts - farms (ecology-world 12); hemp
farms - law (drug raid unseen); research - law (Kaizo cut Holy illegal buildings); theft - shop stock (economy-trade 13);
slaving - roads (a carried captive draws no one); bounty hunting - rival hunters (stage 1 committed, unseen); service to a
power - its enemies (ripple covers harm only); mining and craft - neighbours (houses never touched); trade volume - price
[?]; relics - rivals (RelicRace arrival [?]); drug trade - gang war (no hostility inside the trade except Drug Peddlers -60
raider dealers).

## 4. Build order (ranked by how many mechanics an item ties through the land; data and proven levers first)
Each item goes in one batch with its own signs (no stacking of unconfirmed behaviour); all wait for the final pass.

| # | item | ties | lever and proof | size | side | passive sign |
|---|---|---|---|---|---|---|
| 1 | Turf ground toll: the crew of the gang holding a swamp market ground stops any squad carrying a drug (Hashish, Garru Dust) it did not sell (dialogue on I_SEE_NEUTRAL_SQUAD, "target has item"): pay a toll in cats or fight; rival runners are fought on sight. Extends rules/turf.json, no new loop | drugs, robbery, turf war, gang fates (a dead boss frees the road), Stock shelves (dead runners, short supply), bounty (crew bosses) = 6 | data dialogue: player target is the vanilla gate pattern; TAKE_MONEY lines exist (Money theft), short wallet [?]; NPC target [?] | M | W | crew platoons of turf sids (804000+) on swamp grounds in a save; runner corpses of one gang on the other's ground; the player's cats lower after a pass |
| 2 | Runners walk to a far fence: turf runners and existing smuggler squads (Drug Caravan, Hounds and Grayflayer smugglers) spawn on the biomes between the swamp and Smugglers Bar, Flats Lagoon, Mourn, Clownsteady with Hashish in their packs; robbers and patrols meet them | drugs, robbery (cargo in bandit hands), law (patrol NPC search), Stock smuggle_run, loot for the player, turf = 6 | data biome spawns with world states and inventory lists (vanilla mechanism); arrival not needed (spawned on the route) | M | W | smuggler platoons with Hashish away from the swamp; Hashish in bandit inventories in a save |
| 3 | Fence cash by place: the 62 illegal and 88 stolen buyers get vendor money and refresh by land: deep in the lawless south, thin in lawful towns, none where the culture bans and no fence lives | drugs, theft, travel through hazard land, law (lawful markets search), prices = 5 | data SQUAD_TEMPLATE vendor money, refresh, flags (vanilla mechanism) | S | W | trader cash of Lagoon and Mourn buyers below its cap after sales, in a save |
| 4 | Liberators against captive carriers: Anti-Slaver and liberator patrols (committed) also attack slaver columns and hunters carrying a captive; slavers' prizes walk dangerous roads | slaving, bounty hunting (hunters carry captives too), relations, recruiting (the freed), roads = 5 | data packages and relations (proven data); "carrying a captive" condition [?] | M | W | freed former slaves or slaver corpses beside liberator platoons in a save |
| 5 | Racket and turf as one record "who takes money here": the outlaw racket (runs [log]) reads which gang holds the turf; a town under racket also pays road tolls and dearer ore and food | mining and craft, prices, turf, racket, bounty = 5 | runtime existing modules (racket proven by log; TGM display [?]) | M | W | racket chronicle and TGM lines for the same town, the turf holder in the save |
| 6 | Law on the trade roads by item: final-pass signs of `law`, `street` and 2373d08, then the carrier search on the roads where swamp goods enter UC, Shek and Holy land; a found carrier gets the SMUGGLING bounty, which feeds posters and road hunters | drugs, law, bounty, recognition and posters, road hunters = 5 | data dialogues (vanilla pattern), `unfairAddToBounty` [game] | S-M | P | a carrier character's bounty under UC or Shek rising in a save after a road pass |
| 7 | Help costs with sworn enemies: a deed that raises a power (hand-in, healing, quest) lowers its sworn enemies (1.5) by a small share; extends the installed ripple | serving, bounty hunting, war work, slaving, recognition (allied guards) = 5 | runtime affectRelations callback, which overload [?] | S | P | before and after relation lines in the bridge log; enemy relation lower in a save |
| 8 | Drug buildings and gang land draw their raid: audit that "UC extortion rogue sees illegal building" -> "Empire Assault Drugbust" and "Swamp Stonerat Protection" can fire; fix dead links only | farming, base, drugs, law, raids = 5 | vanilla campaigns, never seen in our saves | S audit | P | a campaign instance in WAR_SAVESTATE aimed at the base |
| 9 | Fences keyed to place and a robbed shop stays wary (economy-trade 13, 19) | theft, stock, law, travel = 4 | data flags; runtime Stock | S | W | buys-stolen count by town in the build; shelf level after a theft |
| 10 | Hunger makes robbers: more Starving Bandits where fields and food are short (economy-trade 7, ecology-world 12) | food, farming, robbery, beasts = 4 | data spawns with world states | M | W | Starving Bandit platoons by region in a save |
| 11 | Others hunt the relics (H4) | relics, research, rivals, law (Holy bans) = 4 | arrival [?] | M | W | RelicRace squads at ruins in a save |
| 12 | NPCs wait out weather (ecology-world 11) | weather, roads, trade = 3 | runtime orders, unproven for travel | M | W | squads under roofs during acid rain |

Written 29.11, nothing built: item 6 as `carriers` (tools/streams/carriers.py, living.json, stream-living.md): NPC carriers on roads get the
bounty and the arrest from the four law patrols; item 11 as `expeditions.finds` (relic party leaders carry research items; the parties already
spawn at ruin regions by world state, so arrival is not needed; stream-relics.md); item 12 stays a concept line: data cannot do it (no weather
field or condition in AI packages, tasks, goals or dialogue conditions, checked in the merged data 29.11), weather is read-only from Lua and the
shelter order of KMM_Self has no proven walk (docs/engine/npc-control.md), so it waits for a proven travel order. Items 5 (KC.TF.taker, KMM_Outlaws racket_taker and turf_marks, stock mark racket_g, metal added to the racket price; outlaws.md) and 7 (bridge help; bridge.md; test tools/test/test_racket_help.py). Items 1-3 as rules/turf.json `toll` and `road_weight`
(docs/modules/data/stream-turf.md) and fix `vendor_cash_cap.fences` (stream-fix.md); signs there.
Items 8-10 (data part) as rules/base_raids.json and fence flags (docs/modules/data/stream-base-raids.md): audit and four dead links mended,
pact switches, hunger spawns gated by reserved states; the wary shop, the pact offer and the hunger measure are runtime; signs there. The pact buys off retaliation and hunts only; vanilla tax visits keep their own collector (30.11).

## 5. Questions only the player decides
1. Should patrols of the powers search your squad on every trade road that crosses their land, or only as rarely as now?
2. Should helping one great power cost some standing with its sworn enemies?
3. Should drug farms and hemp buildings on a power's land bring that power's raid on your base?
4. Should the Holy Nation again forbid research benches and skeleton beds on its land, as the original game does?
5. Should a covered head make it harder for guards and hunters to know the faces of your wanted characters? (Decided yes 29.11: docs/ideas/face-cover.md; built for the outlaw model only.)
6. Should Flats Lagoon, where your squad starts, stay a free market for drugs where nobody searches?

## 6. Unknown (plainly)
- What the engine does on selling contraband to a trader without `buys illegal`: refusal or a smuggling crime, and its chance.
- Whether see-neutral dialogues fire between two NPC squads, and what arrest, toll or search does to an NPC target.
- Whether TAKE_MONEY above a short wallet empties it; whether a TGM price shows in the trade window.
- Whether any base campaign of the merged build fires; how many of the 49 raiding factions reach a given spot.
- Whether the Flats Lagoon town override's Hashish ban acts (fcs.def says no).
- Whether a held backpack passes the UC search; whether the Astartes race passes the Holy same-race condition.
- Which affectRelations overload the ripple reaches.
