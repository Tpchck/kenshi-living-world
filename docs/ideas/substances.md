> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Substances and the medical underworld (concept, not built)

Playtest word 29.11, two parts. First: "are there mods that extend the kinds of substances, or is the current set enough? If we add
anything, weave it fully into the world." Second (binding): "the doctors can be a whole supplier chain: the Guild of Surgeons made
legal or grey suppliers of drugs and contraband, medkits, plastic surgery; work the concept out first, only then code."
Status: research and design, 29.11. No code, rules or data changed. Marks: [data] = merged records of the installed load order read with
tools/kmod.py (Ctx, 29.11); [code] = KenshiLib headers / docs/engine; [web] = public search, not re-checked in game; [?] = unproven.
Nothing here was tested in a running game.

## 0. Answer in short
- Do not add a new substance. The build holds about ten real drinks and drugs plus 16 coloured Soulbody drinks; every one is a trade
  good (item function NARCOTIC) with no effect in the engine. A new substance would be one more trade good. What is missing is life
  for the existing ones: Garru Dust is sold by one faction only, Lurker Venom has no seller and no buyer, organs have no shop,
  Hashish has no medical side, and the doctors sell nothing but medkits and limbs.
- Build a medical underworld on frames that already exist: Guild of Surgeons (4 towns, 47 squad templates, traders, plastic surgery),
  the vanilla Medics Guild, vanilla and Dialogue.mod doctor shops, the Twinblades Flesh Shop, the HarvestOrgans items, KMM_Cut,
  the turf and fence streams. Three tiers (clinic, apothecary, back room) by culture law and town.

## 1. What substances exist now [data]
Item function 8 (ITEM_NARCOTIC, Enums.h) is held by 32 records; 2 are shopping-category dummies (shoppingecon, Faction Caravans).
| item | source | value | law and use today |
|---|---|---|---|
| Hashish | vanilla (id 1230, file name "Narcotics") | 800 | illegal in Empire, slavers, Holy, Shek cultures; made from Hemp (research "Hashish Production"); ingredient of Bloodrum; 21 vendor lists, 135 characters carry it |
| Hemp | vanilla | 100 | raw crop, illegal in Empire and slavers; 18 vendor lists |
| Cactus Rum | vanilla | 500 | legal; "forbidden" (never stocked) for Holy, Levi Ronin, skeletons, Twinblades; 75 shopping lines |
| Bloodrum | rebirth | 150 (computed price ~1,690) | Empire and slavers illegal; Cactus Rum + Hashish |
| Grog, Sake | rebirth | 150 | legal; Sake 26 shopping lines |
| Garru Dust | NewItemsGoR | 1000 | illegal in Empire, slavers, Holy, Shek, ronin; sold only through list "Garru Drug" (Western Hive factory and trader) plus loot lists (bandit, hive, house); no building makes it; description: speeds the heart, red eyes, makes people punchable |
| Lurker Venom | Iron_Hounds | 500 | illegal in Empire, slavers, Holy, Shek; no vendor list, no shopping line, no recipe; only source: death item of the Swamp Lurker (qty 2); description says it thins blood, assassins and Shinobi pay a premium |
| Cactus Tobacco, Cactus Tea | NewItemsGoR | 133 / 150 | no law; tobacco in 8 vendor lists, tea (food function) in 13 |
| other drinks | Purple Beer, Vinegar, Cactus Fruit Wine, Green Hooch, Western/Southern Royal Mead (45,000/70,000), Soulbody x16 | 1 to 70,000 | decoration for shelves, no law |
| Hashish (Served), Sake/Grog/Rum/Bloodrum (Served) | ServingAlcoholAndHashish | as base | food function; the player cooks them at a stove; no NPC holds them |
| organs: Heart, Liver, Kidney, Lung | HarvestOrgans | 400 to 750 | illegal in 5 cultures; in no vendor list; made by the player plugin and by KMM_Cut; only holder besides loot: character "Organ tester" |
| medical: Basic/Standard/Advanced First Aid Kit, Splint Kit, Advanced Splint Kit, Medical Supplies | vanilla | 200/500/1000, 600/1500, 200 | kit quality 5 / 40 / 100; Nanoweave kit (Guild, quality 150, value 2000) is in one list only; kits in 50/31/21 vendor lists |

Law per culture (ITEMS_CULTURE, the table the Stock stream already builds per item) [data]:
| culture (factions) | illegal | never stocked |
|---|---|---|
| Empire (UC, Traders Guild, Tertius, Adventurers Guild, Imperial Bank) | Hashish, Bloodrum, Hemp, Venom, Garru, 4 organs | Bloodrum, Hashish, Hemp |
| Free Traders, ronin | same minus Venom | same |
| Slave Traders | same as Empire | same |
| Holy Nation | Hashish, Venom, Garru, 4 organs (and books, cores) | Hashish, Rum, Hemp, Venom |
| Shek | Hashish, Venom, Garru, 4 organs | Bloodrum, Hashish, Venom |
| swamp (Hounds, Swampers, Stone Rats, Grayflayers, Blackshifters, Reavers), Tech Hunters, Drug Peddlers, Guild of Surgeons | nothing | swamp: Rum, Garru |
Guild of Surgeons and Drug Peddlers have no trade culture at all, so nothing is illegal for them and none of their squads buys illegal goods.

## 2. Does the engine have a consumable effect? No [code] [data]
- ITEM fields: item function, persistent, stackable, quality, charges, profitability, production time, food crop, trade item.
  fcs.def holds no field for poison, buff, status or addiction (searched). Item functions: FIRSTAID, MEDRIGGING (splints), FOOD, ROBOTREPAIR,
  NARCOTIC, BOOK, MONEY, AMMO, SEVERED_LIMB. Only FOOD, FIRSTAID, MEDRIGGING, ROBOTREPAIR are consumed or used; NARCOTIC is a marker for
  trade and law. All drinks and drugs are trade goods (docs/vanilla/ref/economy-base.md: "drink and drugs have no nutrition").
- Consequence: a new item gives a name, a price and a law line, never an effect. Any effect (stimulant, poison, withdrawal) would be a
  runtime module on engine fields that Lua reads and writes: MedicalSystem.blood / currentBleedRate / hunger / knockoutForceTimer
  (docs/engine/characters.md), CharStats::getStat override (situational stat, hot path). All [?]: writes on a by-value copy broke once
  (lua-and-native.md line 154); none of these is proven for this purpose. Nothing here is proposed on them.
- Proven or vanilla levers that carry the design: ITEMS_CULTURE (illegal, forbidden, prices), TOWN trade prices (price only),
  SQUAD_TEMPLATE vendors, buys illegal, buys stolen, money and refresh, CHARACTER.shopping, VENDOR_LIST, ANIMAL_CHARACTER death items,
  FACTION relations and `heals strangers` (57 factions carry it), dialogue effects TAKE_MONEY / GIVE_MONEY / ASSIGN_BOUNTY / ARREST,
  dialogue effect CHARACTER_EDITOR (action 11; used in 23 lines of vanilla, rebirth, Dialogue.mod, Guild of Surgeons, Kaizo, Twinblades
  Organ Economy: this is plastic surgery), runtime createItem/addItem (used by Stock restock).

## 3. Workshop mods that add substances [web]
Only titles and snippets were read (search results; mirror sites returned 403 and were not worked around; Steam pages were not opened
for these). None is installed in the build except ServingAlcoholAndHashish. Compatibility with the 667-entry load order is unchecked.
| mod | adds (as reported) | note |
|---|---|---|
| Vanilla Narcotics Plus (MacedonianMafia, mirror dated 16.01.2025) | cannabis, salvia, opium (opium needs version 11+), "narcotic medical and food items", all craftable; dealer faction "Dryhopper Outlaws" who sell when befriended | reported effects are crafting items, same trade-good engine; faction adds a gang beside ours |
| Drugs Expanded (MeetTheRookie, mirror dated 18.08.2018) | tobacco, coffee, cocoa crops, hemp expansion, cocaine blueprint (illegal everywhere) | old; does not work with Crafting Expanded; current status unconfirmed |
| Hemp Industry | joints, kief, hemp-infused medical kits (craft, research) | small; details unconfirmed |
| Interactive World: Kenshi+ | module "Kenshi Ghanja": ghanja, kief, spliffs, hookahs | bundle; not a standalone drug mod |
| Crafting Expanded | tobacco tree and extra drugs, "no longer maintained" per its author | do not use |
| A Standalone Meth Mod | meth, methhead spawns, pharmaceuticals | Steam page shows it removed for guideline violation and marked incompatible: not usable |
| More Drugs In The Swamp | title only | contents unconfirmed |
| Serving Alcohol and Hashish | served versions of every drink as food | already installed |
Reading: no mod found adds a consumable effect (the engine has none). They add items, crops and recipes. Our build already has more
drinks than it uses. Taking one would also add a faction or recipes that duplicate our turf and law machinery. Recommendation: none.

## 4. Where substances have no life today [data] [docs/vanilla/ref/underworld-economy.md]
1. No consumer: no addiction, no effect, no NPC that uses a drug. Hashish reaches the world only as stock, loot and shopping lines
   ("npc bought drugs": 6 lines in one log).
2. Lurker Venom: dies in the swamp, never sold, never bought, banned in 4 cultures. Dead item.
3. Garru Dust: one producer faction (Western Hive), one outlet list, no buyer chain, nobody banned for carrying it except by culture.
4. Organs: produced (Cut, player plugin), no shop takes them, no culture sells them; the Flesh Shop of Twinblades sells "medical and
   travel supplies" and does not buy illegal goods.
5. Doctors: Guild of Surgeons (faction: anti-slavery, heals strangers, relations Holy -75, United Cities -25, Shek +50, Band of Bones -100;
   Hive Worker Drone 60 of its races) sells medkits, splints, skeleton and robot limbs, the Nanoweave kit (Science HQ only), does
   plastic surgery for 300 cats (dialogue: CHARACTER_EDITOR + TAKE_MONEY 300), buys stolen at its Medical Goods trader, and has no trade
   culture. It knows nothing of drugs, organs or the Cut victims (docs/ideas/mod-adaptation.md).
   Towns [data, registry]: Hope (Stenn Desert, 2 per city), The Apothecary (Bast), Redmans Tower (Bonefields, shared with the Guild's
   Red Hive), Leviathons Watch (Leviathan Coast).
6. Law and turf exist for Hashish and Garru Dust only (turf.json toll items); venom and organs have no street.

## 5. Concept: the medical underworld
Principle: one chain per good, each good with its own producer, carrier, buyer, law, price and rumour. The doctor is the node where the
goods meet: he buys what bleeds out of the world (organs, stolen kits, prisoners' limbs) and sells what keeps people alive (kits, limbs)
and what keeps them quiet (dope). Nothing is aimed at the player: the player meets the doctors as any traveller does, and the same
rules (law, price, ban) bind him.

### 5.1 Three tiers
| tier | who | what they sell | what they buy | law and price | frame [data], lever state |
|---|---|---|---|---|---|
| Clinic (legal) | The four Guild of Surgeons towns: Hope, The Apothecary, Redmans Tower, Leviathons Watch (lore check 29.11: the Guild exists "to help and heal", is anti-slavery, enemy of Holy Nation and UC, has no drug line); the shared Medical Goods Trader (kits, splints, skeleton repair kits; buys stolen) | kits, splints, robot and skeleton limbs, Experimental goods, plastic surgery (27 dialogue records already hold it: add nothing) | stolen kits, limbs | nothing changes: the Guild keeps its trustworthiness (no slave trade, no organ trade); no Guild faction culture is written. Culture sits on the TOWN level, not on the faction | nothing to build; the clinics stand as they are |
| Apothecary (grey) | The Apothecary town (Doctor Miss; the town the Guild named for it), through its own trader "Apothecary Trader" | the shared kit list plus Hashish and Hemp "as medicine", Cactus Tobacco, Cactus Tea | what the list holds, from carriers (it does not buy illegal) | town culture "Apothecary prices": prices only (Hashish and Hemp 250, tobacco and tea 200 percent of base value: a medical price far under the 350 to 1200 of the banning cultures). Legal inside the walls (the town culture carries no law rows); the faction cultures of Empire, Holy, Shek and the slavers still ban Hashish, Hemp or both on the road, so the carrier meets the street check and the toll, the shop does not | TOWN trade culture and VENDOR_LIST on a copy of the shared trader: proven mechanisms; the shared trader of the other Guild towns is not touched; built (tools/streams/medical.py) |
| Back room (black) | Twinblades Flesh Shop (squad 76, Flesh Broker; his own dialogue says he buys organs, his list held none), Thieves Guild smugglers (existing `buys illegal` and Narcotics lists: stay the main grey and black market), Hub Fallen Drug Shop, Biggie bar | Flesh Shop: the four organs (Heart, Liver, Lung, Kidney of HarvestOrgans) and Lurker Venom; smugglers: Garru Dust and Hashish as today | organs and venom (Flesh Shop), stolen goods | Flesh Shop gets `buys illegal` (false today) and its own list; Garru Dust stays on the Western Hive traders and in carriers' inventories | SQUAD_TEMPLATE `buys illegal`: proven; vendor list: proven; fence cash by land (committed) covers the money; built (economy illegal_only flag, tools/streams/medical.py list) |
Each tier is a place and a set of squads, not a menu: a squad template holds one vendor list, so the tiers are separate templates.
Venom has no vendor anywhere today: giving it to the Flesh Shop is a design decision (playtest word 29.11), not a finding of the data.
Removed from the concept by the lore check of 29.11 (no support in the data): the Medics Guild as a clinic (it has no towns or squads); Redmans Tower and the Red Hive as a back room or a Garru link (the Red Hive is Southern Hive rebels allied with the Guild; "lawless Bonefields" is unsupported); a Western Hive to Red Hive link; a "faction trade culture" for the Guild.

### 5.2 One chain per good (producer -> carrier -> buyer -> law)
- Hashish and Hemp: swamp hemp farms and the Hashish processor (producers exist in the data) -> turf runners with toll (committed) ->
  the Apothecary Trader and far fences -> banned by 9 (Hashish) and 7 (Hemp) cultures. The Apothecary is a buyer that does not hide at a
  medical price (250 percent); the carrier still meets street checks on the way. Built: one list, one price culture.
- Garru Dust: Western Hive factory -> Western Hive traders ("Garru Drug" list; both exist) and the carriers' inventories -> mercenary and
  bandit camps through loot lists (exist) -> banned in 5 cultures. It stays there; it enters the turf toll (already listed). It does not
  go to the Guild towns and no Hive link to Redmans Tower or the Red Hive is claimed.
- Lurker Venom: Swamp Lurker (death item, exists) -> swamp hunters/gangs -> Thieves Guild smugglers (existing `buys illegal`) and, by
  the playtest word 29.11, the Twinblades Flesh Shop (design decision: no vendor sold it before) -> never sold openly; banned in 4
  cultures. No poison effect: the item is a bounty and a rumour, not a weapon. [effect unproven, not proposed]
- Organs: player plugin and KMM_Cut (organ into the cutter's bag, docs/modules/runtime/cut.md) -> bandit cutter -> Flesh Shop (`buys
  illegal` now true; before, no buyer existed and the organ never left the corpse of its cutter) -> banned in 5 cultures. The Guild
  does not trade them. A bandit that carries an organ is a lootable "illegal item" for the searches of law (DC_HAS_ILLEGAL_ITEM: proven
  vanilla pattern for the player, NPC targets [?]).
- Medkits and limbs: Guild factories and traders -> towns -> sold to everyone; stolen kits flow back to the Medical Goods trader.
- Cactus Tobacco and Cactus Tea: no producer building in the data; they exist in loot and bar lists only, so the Apothecary Trader
  stocks them from the vendor model, no carrier chain. No law (banned by no culture). Rum stays forbidden for Holy, so rum is a smuggled
  good there (illegal list already via forbidden).

### 5.3 Services
- Treatment: vanilla healing by `heals strangers` factions and medics (proven vanilla). Guild towns have public beds (Hope, Medics HQ).
- Plastic surgery: CHARACTER_EDITOR dialogue effect with TAKE_MONEY, in the mod and in vanilla (plastic surgeon, shinobi guild plastic
  surgeon). NPC use of the editor does not exist. The player pays the same. Fitting a new face of a wanted person is a vanilla
  identity change only if the engine rebuilds the recognition; unverified, not promised ([?], docs/vanilla/ref/recognition.md).
- Limb and organ work: robot limbs from the Guild robot surgeon; amputation and organ cut by KMM_Cut (NPC) and the Native menu
  (player); fitting limbs is a medic's skill, not a shop service.
- Detox, addiction treatment, antidote: not supported. The engine has no addiction or poison state; none is faked. (Do not offer a
  service that does nothing.)

### 5.4 Gangs, turf, law, bounty, rumours
- Gangs and turf: turf.json already has four swamp gangs and two markets (Flats Lagoon, Shark) with a toll on Hashish and Garru Dust.
  The Apothecary is an outlet that a holding gang supplies; a fallen chief (ADR 0014) stops supply to it. Data: vendor lists; runtime:
  the model already moves category stock between towns.
- Law: per item per culture exists; the Guild gets no faction culture (the town level carries prices only). Street checks and patrol searches stay as built
  (`law`, `street`); a found carrier gets a SMUGGLING bounty (crime 8). A found organ gets FENCING (13) only if the search line is
  added: data on the existing search dialogues, NPC targets unverified.
- Bounty: Guild `offers bounties` is true (dialogue "Bounty" in the mod). A surgeon who buys an organ is a fence: the crime table
  has FENCING; no hunter route is built for it.
- Rumours: bar talk and chronicle lines per item and per place ("Hashish is no longer sold in X" pattern, cross-synergy.md), one line each
  for the Apothecary price, the Flesh Shop, a venom seizure. Text only; the effect must exist first.
- NPC consumers: only through proven levers: shopping lists (who buys: swamp, ronin, mercenaries) and vendor money. No NPC behaviour is
  changed by a drug. That is the honest limit; any behaviour (a drugged fighter, a withdrawing buyer) needs the unproven runtime levers
  of section 2 and a separate playtest word.

### 5.5 What the player notices and the passive sign
| part | the player notices | passive sign |
|---|---|---|
| Guild clinics and the black shop | the Guild doctors do not buy organs; a shady broker in the swamp does | trader inventory and `buys illegal` flag in the save (tools/data_signs.py / kmod.py); organs in the Flesh Broker bag |
| Apothecary list and price | one Guild town sells medical-grade Hashish, Hemp, tobacco and tea at a price far from swamp and street | prices and stock in the Apothecary Trader record (sid 812001); the town culture "Apothecary prices" on the town |
| Garru Dust on the Hive side | a dust-carrying hive trader; toll lines on dust carriers | toll dialogue lines; Garru Dust in hive trader bags |
| Lurker Venom outlet | a venom vial sold at the Flesh Shop only (the smugglers hold none new); a seizure line at gates | venom in the Flesh Shop list (sid 812003); search bounty in the save |
| Organ outlet | the organs of a cut victim end in the Flesh Shop, not on the road | organ items in the Flesh Broker inventory |
| rumours | doctors named in talk, with the price | chronicle and bar-talk lines in the log |

## 6. Smallest set (order of building)
1. Black tier (built, rules/medical.json and economy): `buys illegal` on the Flesh Shop; the four organs and Lurker Venom in its own list. Sign:
   flag and list in the save.
2. Grey tier (built): The Apothecary Trader with Hashish, Hemp, tobacco, tea beside the kits; town price culture. Sign: stock and prices.
3. Garru Dust: nothing new except the toll (listed); it stays on the Western Hive side.
4. Rumour lines for 1 to 3 (text last, after the effect).
5. After a session with arrival of travelling squads proven (docs/engine/npc-control.md section 8): runners with organs and dust to
   the back rooms; until then the world holds only what stands in the shop.
No new item, no new faction, no runtime module is needed for 1 to 4.

## 7. Gate (CONTRIBUTING.md section 1, "Before you change the game")
1. Described: drug law and trade in docs/vanilla/ref/underworld-economy.md; medicine in docs/vanilla/body-and-survival.md and ref/body-combat.md.
   The Guild's own data was read here; its lore text is not read and needs the lore-check.
2. Placed: P1 (world synergy), P2 (hunters and cutters), P3 (rumours); feeds the criminal-world loop (ADR 0013 stages 5 and 8).
3. Not already there: nothing in the game or the build gives the doctors a law or a grey side.
4. Not refused: docs/decisions/README.md lists no substance, medicine or doctor item.
5. Whose side: NPC and world behaviour, ours. Asked on their own, not inside this plan: any effect that changes how the player's squad
   heals or what it is searched for; the player's kit prices; the plastic surgery price.
6. Own system: yes; it does not return vanilla numbers.
7. Engine: data first (all of 1 to 4); no runtime lever needed; plugin none.

## 8. Open points
- Answered by the lore check 29.11: the Guild is a legal clinic faction; the grey side is one town (The Apothecary), not the faction; no Hive link.
- Does a town culture without law rows change the street law or patrols of The Apothecary? By fcs.def a town culture overrides prices only; unverified in game.
- Does `buys illegal` on the Twinblades Flesh Shop act in the shop at all (vanilla: 5 of 109 squads did)?
- Do the Apothecary Trader and the Flesh Shop list show in a save (sids 812001, 812003)? Passive signs in 5.5.
- Plastic surgery and the recognition of a wanted face: unverified.
- Mods above: contents from search snippets only; nothing should be installed on that basis.
