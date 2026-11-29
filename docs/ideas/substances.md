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
| Clinic (legal) | Guild towns Hope, Leviathons Watch, Medics Guild (vanilla, `heals strangers`), vanilla doctor shop (rebirth), Doctor Chung (Dialogue.mod) | kits all tiers, splints, robot and skeleton limbs, plastic surgery, Nanoweave kit rarely | stolen kits (Guild Medical Goods trader already buys stolen), limbs | give the Guild a trade culture: illegal organs and Lurker Venom, nothing else; prices by town override | FACTION trade culture, ITEMS_CULTURE: proven mechanism; the law table in tools/streams/stock.py already reads cultures; effect on Guild trade unverified |
| Apothecary (grey) | The Apothecary (Bast), plus roaming Guild Surgeon squads in bars | tobacco, tea, drink, Hashish and Garru Dust at a high medical price ("for pain, for nerve"), Medical Supplies | Hashish, Hemp, tea herbs from swamp carriers | legal inside its own walls (Guild culture does not ban them); the Empire, Holy and Shek cultures still ban the same goods on the road, so the carrier meets the street check and the toll, the shop does not | TOWN trade prices (price only): proven; vendor list on the Apothecary trader: proven; the town has a resident list but no trader squad of its own with drugs today |
| Back room (illegal) | Redmans Tower trader (Guild + Red Hive, Bonefields: lawless ground), Twinblades Flesh Shop, Thieves Guild smugglers, Hub Fallen Drug Shop, Biggie bar | organs, venom, Garru Dust, Hashish, kits without questions | organs, venom, stolen goods, limbs of the cut | `buys illegal` true on Redmans trader and Flesh Shop (both false today) | SQUAD_TEMPLATE `buys illegal`: proven; fence cash by land (committed) covers the money |
Each tier is a place and a set of squads, not a menu: a squad template holds one vendor list, so the tiers are separate templates.

### 5.2 One chain per good (producer -> carrier -> buyer -> law)
- Hashish: swamp farms and processors (Hounds, Swampers) -> turf runners with toll (committed) -> Apothecary and far fences -> banned by
  Empire, Holy, Shek. New: the Apothecary as a legal buyer at a medical price makes a buyer that does not hide; the carrier still meets
  street checks on the way. No new data beyond one vendor list and one price override.
- Garru Dust: Western Hive factory -> hive trader ("Garru Drug" list; both exist) -> the Guild's Hive-friendly towns (Redmans Tower,
  Red Hive) -> mercenary and bandit camps through loot lists (exist) -> banned in 5 cultures. New: Garru Dust enters the turf toll
  (already listed) and the back room list; data only. Lore-check: the Western Hive and Red Hive link must be confirmed in data before
  any line says it.
- Lurker Venom: Swamp Lurker (death item, exists) -> swamp hunters/gangs -> Thieves Guild smuggler and Shinobi buyers (they buy illegal
  already; add venom to a vendor list they hold) -> never sold openly; banned in 4 cultures. No poison effect: the item is a bounty
  and a rumour ("a lurker pump for the guild's knives"), not a weapon. [effect unproven, not proposed]
- Organs: player plugin and KMM_Cut (organ into the cutter's bag) -> bandit cutter -> Flesh Shop or Redmans trader (buys illegal) ->
  banned in 5 cultures; the Guild culture bans them too (honorable faction, anti-slavery), so only the back room buys. Today no buyer
  exists, so the organ never leaves the corpse of its cutter. A bandit that carries an organ is a lootable "illegal item" for the
  searches of law (DC_HAS_ILLEGAL_ITEM: proven vanilla pattern for the player, NPC targets [?]).
- Medkits and limbs: Guild factories and traders -> towns -> sold to everyone; stolen kits flow back to the Medical Goods trader.
  The tier of the kit decides the price and where it is sold (Nanoweave: Science HQ and Redmans trader only, rare).
- Alcohol: already everywhere. Cactus Tobacco and Cactus Tea get a place (Apothecary list, desert bars), no law. Rum stays forbidden for
  Holy, so rum is a smuggled good there (illegal list already via forbidden).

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
  Add the Apothecary and Redmans Tower as outlets that a holding gang supplies; a fallen chief (ADR 0014) stops supply to them. Data:
  vendor lists; runtime: the model already moves category stock between towns.
- Law: per item per culture exists; add the Guild culture (illegal organs, venom). Street checks and patrol searches stay as built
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
| Guild culture and back-room fences | doctors do not buy organs openly; a shady doctor does, and only the one in a lawless town | trader inventory and `buys illegal` flag in the save (tools/data_signs.py / kmod.py); organs in a trader bag |
| Apothecary list and price | one place sells medical-grade Hashish and tea at a price far from swamp and street | prices and stock in the Apothecary trader record; `Traces TGM` lines |
| Garru Dust through the Hive chain | a dust-carrying hive trader; toll lines on dust carriers | toll dialogue lines; Garru Dust in hive trader bags |
| Lurker Venom outlet | a venom vial sold only in two back rooms; a seizure line at gates | venom in the back-room vendor list; search bounty in the save |
| Organ outlet | the organs of a cut victim end in the Flesh Shop, not on the road | organ items in Flesh Broker/Redmans trader inventory |
| rumours | doctors named in talk, with the price | chronicle and bar-talk lines in the log |

## 6. Smallest set (order of building)
1. Law and fences (data, proven mechanisms): Guild trade culture; `buys illegal` on Redmans trader and Flesh Shop; venom and organs into the
   back-room lists. Sign: flags and lists in the save.
2. Apothecary: vendor list with Hashish, tobacco, tea, Medical Supplies; town price override. Sign: stock and prices.
3. Garru Dust path: nothing new except the toll (listed) and the back-room list. Lore-check the Hive link.
4. Rumour lines for 1 to 3 (text last, after the effect).
5. After a session with arrival of travelling squads proven (docs/engine/npc-control.md section 8): runners with organs and dust to
   the back rooms; until then the world holds only what stands in the shop.
No new item, no new faction, no runtime module is needed for 1 to 4.

## 7. Gate (project rules "Before changing the game")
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
- Is the Guild a legal-grey supplier by lore (Redmans Tower with Red Hive)? Lore-check agent before any text.
- Does a faction without trade culture get a culture by data without side effects on its patrols (gate guards, police)?
- Does `buys illegal` on a Guild or Twinblades squad act in the shop at all (vanilla: 5 of 109 squads did)?
- Does the Hive link of Garru Dust (Western Hive list, Red Hive in Redmans Tower) hold in the data and the lore?
- Plastic surgery and the recognition of a wanted face: unverified.
- Mods above: contents from search snippets only; nothing should be installed on that basis.
