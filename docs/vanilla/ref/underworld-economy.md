# Underworld economy: contraband, drugs, smugglers, fences, gang territory

Read 28.11. Facts only, with options at the end and no recommendation. Extends `economy-base.md` (prices, cultures,
stolen goods) and `factions-world.md` / `factions-extra.md` (gangs). Contraband per item is in
`../check/open-problems-data.md` section 2. Robbery, gear resale, bounty hunting, recognition and searches, and NPC
movement levers have their own files (`robbery.md`, `gear-circulation.md`, `bounty-*.md`, `recognition.md`,
`../../engine/npc-control.md`) and are only cited here.

Marks: [data] = merged records of the installed load order (671 files, vanilla four first) read with tools/kmod.py;
[save] = a save read with kmod.py; [log] = files in logs/; [z:slug] = https://kenshi.zone/en/slug, an unofficial
reference site, not re-checked unless a [data] mark follows; [players] = guide or forum, search summary or one page.
Nothing here was tested in a running game.

## 1. How the game does it

### Goods and the chain [data]
- Hemp (farm, hydroponic) -> Hashish (Hemp Processor, 5 hemp + water, research "Hashish Production") -> Bloodrum
  (ingredients Cactus Rum + Hashish; not player-made). Installed values: Hashish 800 (computed price 285, vanilla
  143), Hemp 100, Bloodrum computed 1,690. All are trade goods.
- Other goods the build bans somewhere: Lurker Venom, Garru Dust (added by mods), organs (Harvest/organ mods; see
  `harvesting.md`), fish dishes, books and skeleton parts for the Holy Nation.
- Hemp is not food or a drug by itself; growing and processing buildings are illegal buildings in the Empire cultures
  (Hemp Farm S/M/L, Hydroponic Hemp, Hemp Processor, Biofuel Distillery (Hemp)).

### Legality and price [data]
- Law is a property of the trade culture (ITEMS_CULTURE `illegal goods`), per item. A town culture overrides prices
  only (fcs.def); the faction culture decides legality.
- Illegal item sets per culture: table in `open-problems-data.md` section 2. Short form: Hashish banned by the Holy
  Nation, the Empire cultures, Slave Traders and Shek; Bloodrum and Hemp by Empire and Slave Traders; swamper,
  "empire lawless" and skeleton cultures ban nothing.

| culture | Hashish price % | used by |
|---|---|---|
| empire / empire but more worldly | 1200 | United Cities, Traders Guild and others / Free Traders, ronin |
| slavers | 600 | Slave Traders |
| empire SW override (town) | 500 | 26 town records, Flats Lagoon among them |
| holy | 400 | Holy Nation and its holdings |
| shek | 350 | Shek |
| Shem Residents, Levi Ronin | 150 | those factions |
| swamper | 100 | Hounds, Swampers, Stone Rats, Grayflayers, Blackshifters, Reavers, The Syndicate, The Fallen Gang |

- Flats Lagoon (Tech Hunters, no contraband in the faction culture, 500 % from the town) is the legal place with a high
  price. The town override also carries an illegal list, which by fcs.def does nothing (unverified in game).

### Smuggling as a crime
- CrimeEnum has SMUGGLING (8) and FENCING (13) (KenshiLib Bounty.h). Smuggling base bounty 5,000, fencing 1,000
  [z:bounty-crime]; no crime table in data.
- Searches are dialogues with condition DC_HAS_ILLEGAL_ITEM [data]: 13 root dialogues (4 are our patrol copies) in the
  packages of gate guards, city guards, police, Empire scouts, Holy paladins, Shek Hundred Guardians and a few mod characters. The bounty is the
  value on the line's ASSIGN_BOUNTY effect: Holy search 3,500 to 15,000, Empire "Drug bust bribe" 2,000 to 5,000 with
  arrest, Shek "Bag search" 5,000 to 15,000. Some lines name Hashish through `target has item`.
- A backpack held in the inventory, not worn, is said to pass (players) [z:economy]. Who is searched, how often, and
  NPC searches: `recognition.md` (not yet written on 28.11).
- Lawless places have no legal system: the swamp gangs list none [data].

### Fences and smugglers
- A shop takes contraband only with `buys illegal` ("only applies to the laws of the town they are in", fcs.def) and
  stolen goods with `buys stolen`. Vanilla: 5 of 109 trading squads buy illegal (Smugglers Bar, three Thieves Guild
  squads, skin bandit HQ), 18 buy stolen. Installed: 62 and 88 of 504 [data].
- Vanilla outlets: Shinobi Thieves traders (half price) [z:item-hashish], Smugglers Bar, skin bandit HQ.
- The Hounds pay-to-join job: Big Grim gives Hashish to carry to Clownsteady for 4,000 (3,000 if you lie); a hemp job
  follows [z:hounds]; lines "Grim talk to mission" and "Big grim talk to diplomat" give Hashish [data].
- Player accounts: buy in the swamp at 100-155, sell at Flats Lagoon or Mourn; shops that bought once may refuse later
  (players, search summaries). Production route: `almarsguides.com` Kenshi money-making pages (players).

### Rackets and gang territory
- Hounds: top swamp gang, grow nearly all hemp and are "the richest smuggling ring" [z:hounds]. Five swamp gangs with a
  Big Boss each: `factions-extra.md`.
- Protection rackets: Stone Rats (thugs in Shark; campaign "Swamp Stonerat Protection" against player outposts, demand
  then assault) and "Hound Visits Ally" (check-in fee from allies) [z, data campaigns present]. Black Dogs and Dust
  Bandit demands: `economy-base.md`.
- Drug raid on the player: dialogue "UC extortion rogue sees illegal building" (police, Empire scout, city guard
  packages) can trigger campaign "Empire Assault Drugbust (dialogue)" (20 men, Tengu alive) [data]; that it fires in
  the installed build is unverified.
- Turf changes in vanilla are world states on the bosses: the town swaps to another owner's variant [data]:

| town | owner | variants (by Big Grim, Big Gray, Big Darkbrow, Big Fang, Big Al, Shade, Tora) |
|---|---|---|
| Shark | Swampers | Blackshifters, Grayflayers, leaderless Swampers |
| Rot | Hounds | Blackshifters, Grayflayers, Swamp Ninjas, Blood Spiders |
| Grayflayer Village | Grayflayers | Swampers, Band of Bones, Hounds, Twinblades |
| Smugglers Bar | Grayflayers | Blackshifters, Hounds, Twinblades, destroyed |
| Stone Rat Village | Stone Rats | Hounds, Swamp Ninjas, Swampers |

- No vanilla campaign over a market or between two NPC factions for land was found. Military campaigns aim at the
  player's base or characters (`../../engine/squads-ai.md`); NPC against NPC use is unconfirmed.

## 2. What the merged build holds

### Producers [data]
Hemp farm buildings placed in zone files, counted by the nearest town (attribution by distance, approximate):

| place (owner) | hemp farms |
|---|---|
| Resort Island (Traders Guild, mod) | 19, plus 5 processors |
| Shark (Swampers) | 12 |
| Rot (Hounds) | 9 |
| Slave Farm South (Slave Traders) | 5 |
| Fluorite (Cult of Fluorite, mod) | 4 |
| Eyesocket (Slave Traders); Gryfs Drug Farm (Drug Peddlers, mod, also a hemp distillery) | 3 each |
| Cult Village, Flotsam Village, Grayflayer Village | 2 each |
| Mud Town, White Eyebrow Tower | 1 each |

- Processors or hydroponic hemp inside building interiors ("Hydroponic Drugs", "Drugs SR", "Smugglers" layouts):
  Secret Drug Farm (Blackshifters), Noatun (Steel Raiders), Cloud House, Barcrest, Gryfs Drug Farm, and the smuggler
  houses at Clownsteady, Heng, World's Ruin, The Hub.
- Whether any of these farms is worked by NPCs and turns into shop stock was not seen; shop stock comes from vendor
  lists, not from the farms.

### Sellers [data]
- 76 vendor lists hold at least one drink or drug; Hashish is in lists used by squads in many towns, including Holy
  Nation, United Cities and Shek towns (house contents, bandit loot and "hive" lists carry it, not only dealers).
- Mostly-drug traders: swamp trade goods and swamp farm shop and casino (Shark), "swamper fish and drugs" (Shark, Rot,
  Grayflayer and Stone Rat villages), Secret Drug Farm, Steel Raiders Drug (Noatun), Gryf home and Drug Peddlers bar,
  Hub Fallen Drug Shop and Biggie bar (The Hub), Smugglers Bar variants, Thieves Smugglers (Clownsteady, Heng, World's
  Ruin; fixed cash 50,000, buys illegal and stolen).
- 135 character records carry Hashish and 35 have it on their shopping list (Stone Rats, Blackshifters, ronin).

### Carriers [data]

| squad (faction) | where it comes from | buys illegal |
|---|---|---|
| Drug Caravan (Drug Peddlers) | The Swamp, Vain, Border Zone, South Wetlands, The Hook, Flats Lagoon; campaign "Drug Merchant Visit" to player bases | no |
| Smuggler caravan- bar (Grayflayers) | bars of Clownsteady, Flats Lagoon, Heng, The Hub, Smugglers Bar; the vanilla record also in Grey Desert | no |
| Grayflayer smugglers | Smugglers Bar (bar and roaming) | no |
| Hounds smugglers | The Swamp, Flats Lagoon | no |
| Thieves Guild smuggler (Shinobi Thieves) | Great Desert, Bonefields, Flats Lagoon | yes, and stolen |
| Caravan Trade Ninjas | Swamp, Border Zone, Flats Lagoon; campaign "Merchant ninja traders" | no |
| Rusty BM Caravan (Rusty Raiders) | campaign "oily caravan BM" only (ally) | no |

- Most use "Wandering from town to town" plus the bar package: they pick their own towns. No record gives a smuggler a
  route from a producer to a buyer.
- Saves [save]: smuggler platoons exist (one "Smuggler caravan- bar" in "Ordo Hermeticum"; also a "Drug Caravan" in
  KMM_New_test9; Hub drug shop and smugglers in "Horus mian"). "Ordo Hermeticum" holds 50 Hashish, 19 Hemp, 17 Bloodrum
  across 13 squad files, most with Grayflayers.

### Mods that add to this layer
Bounties Galore (Drug Peddlers, Gryf), Bandit Variety (smuggler squads, takeover variants), Towns Expansion (smuggler
houses, Hub drug shop, Skyscrap distilleries), Dark Hive (Steel Raiders drug town), Rusty Raiders (black market
caravans), social lives UC and HN (extra inspections), ServingAlcoholAndHashish (served drinks and Hashish in bars),
NewItemsGoR (Garru Dust, Cactus Tobacco), Iron_Hounds (Lurker Venom), Twinblades Organ Economy and HarvestOrgans
(organ goods), Faction Caravans, shoppingecon (NPC shopping), Money theft (`robbery.md`).
No faction, campaign or world state of a drug cartel war or a market war between NPC factions was found in the data.

### Gang relations [data]
- Swamp gangs among themselves: 0 or Swampers 100; Hounds -15 Red Sabres, -8 Swamp Ninjas. Holy Nation Outlaws 100
  with all swamp gangs.
- Drug Peddlers +100 Grayflayers and Tech Hunters, +25 Swampers and Hounds, -60 the raider gangs.
- Red Sabres and Swamp Ninjas -100 each other. The Syndicate -100 Grayflayers and The Fallen Gang.
- The swamp growers and sellers are not hostile to one another. The one line of hostility inside the trade is Drug
  Peddlers -60 against the mod raider dealers (Steel Raiders, Black Desert Ninjas, Rusty Raiders).

## 3. Our modules: what runs and what does not

Evidence base: all play so far ended before game day 13; the last session (26.11) reached day 2.

| part | what it does | evidence | verdict |
|---|---|---|---|
| Data row `law` (living) | patrols run the vanilla search on the player when he holds illegal goods | in the build | no game sign recorded |
| Stream economy | Thieves Guild smuggler buys illegal and stolen; town thieves travel | [data] | in the data |
| Stock model category `drugs` | Grog, Bloodrum, Sake, Cactus Rum, Hashish as one store per town; production by role | [save] store per town | runs; one category for drink and drug |
| Role `drugs` | production in the model: Swampers, Swamp Ninjas, Trade Ninjas only | [save] `stock.R` | Hounds and Drug Peddlers absent; Hounds are filed as `slavers` |
| Illegality in the model | Holy Nation only, whole category; name pattern also matches Holy Nation Outlaws | code | wrong per item (open-problems-data 2) |
| Town prices (Traces TGM) | writes category multipliers on towns; `drugs` up to 1.80 in Holy towns | [log] 88 TGM lines | writes run; effect on the trade window unverified |
| Shelf restock (Stock) | adds or removes items by store level; picks drink or drug by wealth tier only | [log] restock lines | runs; may put banned goods on a shelf |
| Model moves of the category | own-faction caravans level it between towns; raid, waylay and theft events move it | [save] store per town | runs in the model only |
| NPC buying | townspeople take drinks from shelves | [log] 6 "npc bought drugs" lines | seen |
| `smuggle_run` (Stock) | a delivery into a town where the category is illegal and short | none in play; first at day 31-37 in offline runs | never ran in game |
| `contraband_caught` | 25 % on a player sale of an illegal category, relation -4 | none | never ran |
| `drug_bust`, flows (Conductor) | drug factions earn; the Holy Nation seizes cargoes | none in play; offline only | never ran in game |
| Black markets (rules/vassals.json) | abstract deals in slaves, drugs, stolen goods at 12 hubs (drugs: Clownsteady, Catun, Flats Lagoon, Shark) | no `market_deals` in any save; offline only | never ran in game |
| LINKS2 contraband | a bust or run lowers relations with the Holy Nation and marks a raid target | none | never ran |
| Robbery and fencing (Conductor ROBBERY) | ambush takes a town's store, sold after 10 days; banned goods only via Shinobi Thieves or Trade Ninjas | [save] KMM_New_test9: 1 waylay, 3 loot_sold | ran once; no contraband sale seen |
| Outlaw racket | a wanted gang waits outside a town: store loses food and luxury, price x1.1 for 15 days, bounty grows, gang spawns near the player | [log] 33 chronicle events; packages 5504 then 5201 assigned | runs; also picks places such as the Fogmen's Tower of Fog |
| Conductor goal `racket` | bandit factions weigh raid and ambush higher | code | bias only, no territory |
| Siege, town capture | owner change through campaigns and KMM town states (`ws_set`) | no siege.log, no `town_captured`, no `ws_set` line | never ran |
| Rumour texts | lines for smuggle_run, drug_bust, black_market, contraband_caught, loot_sold | no such event reached them (loot_sold possible) | mostly dead text |

- There is no object for "who controls the drug trade of a place": no turf, no market share, no supply route from a
  named producer to a named town. The model moves a category between town stores; the farms, processors and smuggler
  squads in the world are not read by it.
- KMM town states exist for the swamp turf towns (Shark, Rot, Smugglers Bar, Grayflayer Village, Stone Rat Village) and
  for Skyscrap, Resort Island, Rust HQ, Cloud House [data]: a runtime owner swap has data to switch to. The swap has
  never been seen.

## 4. Levers

| lever | what it can do | sign it leaves | state of proof |
|---|---|---|---|
| ITEMS_CULTURE illegal goods, forbidden items, trade prices | law and price per item and faction | merged record; shop prices; search dialogues | data, vanilla mechanism |
| TOWN trade culture | price per town (not law) | prices in that town | data (fcs.def) |
| SQUAD_TEMPLATE buys illegal / stolen, vendor lists, vendor money, refresh | who fences, who sells what | trader inventory in a save | data, vanilla mechanism |
| Biome, bar and roaming spawns, with world-state conditions | which smuggler squads walk where; gone when a boss falls | PLATOON template in a save | data, vanilla mechanism |
| FACTION relations between gangs and carriers | rivals attack each other when they meet | fights, corpses, relations in a save | data; a new game |
| TOWN override variants + world states (boss or KMM state) | a town changes gang: residents, shops, guards | town owner and residents in a save | boss states vanilla; `ws_set` hook installed, effect not seen |
| Dialogue on EV_SEE_NEUTRAL with DC_HAS_ILLEGAL_ITEM, effects bounty / arrest / attack / `trigger campaign` | searches, shake-downs, reprisals | bounty in a save, dialogue effect | pattern in the build (`law`); NPC targets unverified |
| FACTION_CAMPAIGN | visits (merchant, protection, drug raid) to the player base | active campaign in WAR_SAVESTATE | vanilla for the player; no campaign seen in any save of ours |
| Runtime spawn with target town, replaceAIPackage, persistent squad | send a carrier or an enforcer, near the player | platoon with package and target town | assignment proven; arrival never seen (npc-control.md) |
| Runtime createItem / addItem | put cargo on a squad, stock on a shelf | inventory in a save | used by Stock restock [log] |
| Runtime price map (Traces TGM) | price by town and item | TGM log line | write proven, display unverified |
| Model events (conductor, stock) | who earns, who busts whom, relations | chronicle.log, state in the save | robbery and racket ran; drug flows not |
| Plugin: Platoon::iBuyIllegalGoods, TradeCulture::isItemIllegal, smugglingTradeCheck | fencing and law decided at run time | probe line | headers only, never called (`items-trade-dialogue-saves.md`) |

## 5. Limits
- Vanilla has no NPC-to-NPC trade: caravans and smugglers walk and sell to the player; shop stock refills from lists.
  A "flow" between NPCs exists only in our model or in items we move ourselves.
- Native campaigns have never been seen in our saves; military ones target the player. A war between gangs can be built
  from relations plus where squads spawn, or from runtime squads near the player, not from a campaign.
- A town cannot have its own law; only its faction can. A law change per place needs another faction or a variant.
- Changes to spawns, cultures and relations reach a new game or newly spawned squads; relations live in the save.
- Off-screen, a squad we send is unproven to arrive. Anything far from the player stays abstract.
- Searches and arrests of NPCs by NPCs are unverified (`recognition.md`).
- Anything that changes what the player's squad is searched for or fined needs the playtest word.

## 6. Options (no recommendation)
1. Law per item in the model: the repair in `open-problems-data.md` section 2 (one source of truth, the culture), with
   the drug goods separated from drink.
2. Roles from the world: take the model's drug producers from who owns the hemp buildings and drug traders (Hounds,
   Swampers, Blackshifters, Grayflayers, Drug Peddlers) instead of the present list.
3. Carriers with a route (data): smuggler squads in the biomes between the swamp and the paying towns, with cargo in
   their packs and a fence at the far end.
4. Rivals (data): relations that make named gangs enemies of each other's carriers, so the roads show the war.
5. Turf (data + runtime): market share per swamp and smuggler town in the model; when it flips, switch the existing KMM
   town state. Depends on the unseen `ws_set` effect.
6. Turf near the player (runtime): rival squads requested at a contested town, as the outlaw racket already does outside
   walls; one owner for racket and turf.
7. Law pressure (data): patrol searches extended to carriers (NPC targets), seizures as bounties; connects to bounty
   hunting and recognition.
8. Racket merged: let the outlaw racket and the vanilla protection campaigns (Stone Rats, Hounds) read one "who takes
   money here" record; skip towns without traders.
9. Economy tie: racket and turf move real shelf items and caravan cargo, so that a war shows as price and empty shelves;
   the TGM and restock paths exist.

## 7. Open points
- Does a price written by TGM show in the trade window; does a town culture's illegal list act.
- Do NPC guards search or arrest NPC carriers.
- Do swamp gang caravans leave the swamp in play, and what they carry on arrival.
- Does `ws_set` change a town variant in game.
- Campaigns "Drug Merchant Visit", "Swamp Stonerat Protection" and the drug raid: never observed.
- Sources not read: wikis and forum sites that refuse automated reading; kenshi.zone has no page at /en/hashish (the
  item page is /en/item-hashish).
