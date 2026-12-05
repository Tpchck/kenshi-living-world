> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Economy and trade: where the build can grow (29.11, playtest word)

Marks: [data] merged records of the current build or fcs.def, [doc] a file in docs/, [code] build scripts or engine
headers, [log] a line in logs/, [guess] inference. Underworld goods, fences, turf and rackets live in
`docs/vanilla/ref/underworld-economy.md` and are only built on. Nothing here is built or tested.
Gate = ADR 0011 steps: 1 described, 2 placed, 3 not already there, 4 not refused, 5 whose side, 6 own system, 7 engine.
"ASK ALONE" = it changes what the player's squad earns, pays or may do; one plain question before it is built.
This file holds to 5 even for prices and pay, which the rule does not name.

## Facts that shape this front
- Thin spots as players report them: money has no late sink; theft has weak consequences; trade outside contraband is
  thin, and prices do not seem to answer volume (unconfirmed). [doc: gameplay-pipeline.md, "Where the chain breaks" 1, 7, 8]
- Vanilla has no NPC-to-NPC trade: caravans sell to the player, shelves refill from lists. [doc: underworld-economy 5]
- The build already holds a town store (Stock), roads with abstract cargo and robbery (Conductor) and town price writes
  (Traces TGM). A TGM write read back equal in a 15.11 session [log: "TGM write OK: town Mongrel"]; whether the trade
  window shows it is unverified.
- Road caravans move numbers: the amount leaves the origin store, a vanilla caravan template is spawned, arrival or
  loss is booked. No step puts the cargo into the squad's packs (only weapon moves call addItem in Traces). [code]
- 513 trader squads: 422 with `vendor money` 0, 437 refresh at 16 h, 62 buy illegal, 87 buy stolen. [data]
- `trade profit margins` 0.3 and `trade price mult` 0.6 are the vanilla values. [data]
- FACTION `max prosperity` is 1000 in 299 of 317 records, unset in 18: no variation. The runtime already reads
  `getProsperityMultiplier()` into model wealth (CORESYNC). [data][code]
- 340 root dialogues take cats (most are hiring), 62 give cats. [data]
- Merged against vanilla: shopping lists 528 characters (73), carried-money records 187 (48), trader-visit campaigns
  85 (7; only 16 are territorial and listed by a faction), money-priced research that is not a blueprint 55 (1). [data]

## Ideas

### 1. One proven price lever (foundation)
- Loop / notice: every price effect in the build (shortage, lost caravan, racket, siege) becomes visible or is known
  to be invisible.
- Exists: TGM town table writes [log]; `Platoon.priceMultWhenITrade` write [doc: engine items 3]; Override
  `getValueSingle` [code, very hot].
- Lever: runtime. On the trade window callback (`ForgottenGUI::_showTradeWindow`, registration seen in game) log the
  trader's town, five goods, table value and `getValueSingle`; re-read after a reload. Whichever shows stays the one
  price path; the others are merged into it.
- Risk: low; one read per window. Sign: "price: table x1.30, shown 1.30x" lines, same after reload.
- Gate: 1-6 pass; 7 is the idea. Effort S. Value 5 (ideas 2, 3, 5 lean on it for the price side).

### 2. Markets answer volume
- Loop / notice: dumping 300 ore or a pile of gear in one town makes it pay less there for days; a short town pays
  more; trading means moving between towns instead of one counter.
- Exists: store per town and category with price multipliers (Stock, C15 in our-changes-vs-map); nothing counts what
  was sold in. [code][doc]
- Lever: runtime. Count sales into the town store (Notify `Inventory::buyItem` [code, unhooked]; fallback: difference
  of the trader inventory between window open and close), raise the store, let the proven price path lower the price,
  decay by game days.
- Risk: player income. ASK ALONE. Crash: new hook, probe first. Sign: store level and price fall after a bulk sale.
- Gate: 1 partly (vanilla price rules described; "does not answer volume" unconfirmed by sources); 3 no vanilla
  mechanic; 5 open; 7 needs ideas 1 and a buy probe. Effort M. Value 5.

### 3. Caravans carry what they were sent with
- Loop / notice: a caravan from a town with surplus food to a hungry one walks with food in its packs. Robbers, beasts
  or the player who take it get those goods, and the destination stays short.
- Exists: ROADS plan with category and amount, `caravan_short` mark and price rise on loss; `createItem` + `addItem`
  seen in game for restock and envoy items. [code][doc: engine items 1]
- Lever: runtime. At spawn, fill leader and pack animals with items of the planned category up to the booked amount
  (`hasRoomForItem`, never destroy on failure). One owner: the road record decides, the Stock restock of that squad
  skips it so cargo is not trimmed or doubled.
- Risk: item creation on a fresh squad (known heap bug if a destroyed item is reused); extra loot on roads raises
  income: cap by share. Sign: caravan platoon in a save holds the category; "cargo: 34 food, Heng -> Mongrel".
- Gate: 1, 2 (P1, P2), 3, 4, 6 pass; 5 NPC side; 7 spawn and addItem proven, arrival never seen. Effort M. Value 5.

### 4. Production comes from what a town has
- Loop / notice: farm towns export food, mine towns ore, hemp towns drugs; losing such a town starves its buyers.
- Exists: store production is assigned by hand-made role; underworld-economy shows the `drugs` role misses Hounds and
  Drug Peddlers while the data places farms and processors. [doc]
- Lever: data/build. Derive each town's production from its placed buildings (farms, mines, refineries, looms,
  processors, smithies; zone files and interiors) and its trader lists; the generator writes it where the roles are now.
  Extends underworld option 2 to every category.
- Risk: attribution by distance is approximate; towns without buildings need a floor. Sign: restock lines of a mine
  town show metal; a generated table can be checked against the data.
- Gate: all pass; 5 world side. Effort M. Value 4.

### 5. A caravan's origin pays for losses (living faction wealth)
- Loop / notice: a faction that keeps losing squads and carriers sends fewer caravans, its shelves stay thinner;
  beating or protecting a trade faction is felt afterwards (answers "a beaten faction pays nothing back").
- Exists: engine `ProsperityManager` lowered by squad defeats and special deaths [code]; CORESYNC already mixes the
  multiplier into model wealth [code]; ROADS picks origins by surplus only.
- Lever: runtime. Weight caravan origin, cargo share and production by the faction's wealth term. First log the read
  per faction (it has never been seen to move in game).
- Risk: spiral to empty shelves: keep a floor. Sign: "wealth: Traders Guild pm 1.00 -> 0.82, caravans x0.8".
- Gate: 1 partly (prosperity is in no guide; engine read only); 3 pass; 7 read unproven. Effort S/M. Value 4.

### 6. Caravans die with their masters
- Loop / notice: killing or jailing a trade leader ends his caravans on the roads, as vanilla does for Longen and the
  Hive Queen.
- Exists: vanilla `world state` on SQUAD_TEMPLATE [data]; of 75 travelling trader templates (town roaming or biome
  spawns) 30 have no world state. [data]; table of endings [doc: economy-base, Trade caravans].
- Lever: data. For each of the 30 with a faction that has a named boss, add the same alive-condition vanilla uses; list
  those with no boss and leave them.
- Risk: new records only; effect on new spawns. Sign: after a boss falls, no such PLATOON appears in later saves.
- Gate: all pass (lore: only bosses the data already names as owners; each pair to be checked in the data).
  Effort S. Value 4.

### 7. Hunger makes robbers
- Loop / notice: a town whose food store stays empty gets hungry bands on its approaches and thieves at its stores;
  feeding it or restoring its caravan ends them (ADR 0010 hunger loop).
- Exists: Stock food level, U3 starved production (Town), starving bandit squads and desperate food-looting packages
  (4 packages use "Looting food from base(desperate)") [data]; Outlaws spawns outside walls. [code]
- Lever: runtime. Food low for N days -> request an existing vanilla starving squad at a road into the town through
  the shared spawn queue, persistent, vanilla AI, cap per region. Data alternative: a town variant, but the variant
  switch (`ws_set`) has never been seen to work.
- Risk: spawn spam, must not be tied to the player (concept rule 2). Sign: starving platoon with target town in a save
  during a shortage elsewhere than the player.
- Gate: 1-4, 6 pass; 5 NPC side; 7 spawn proven, arrival unseen. Effort M. Value 4.

### 8. Tax money walks the roads
- Loop / notice: collectors carry real cats from outlying places to a capital under guard; bandits, the player and
  rivals can take them; roads carry money, not only goods.
- Exists: 12 town "City Tax Collectors" squads (those traced sit in bar lists) take 3,000 by dialogue [data]; carried
  money fields on CHARACTER (`money item prob/min/max`, used by nobles and caravan bosses) [data]; no tax squad is in
  any biome or roaming list [data].
- Lever: data: a travelling variant of the existing collector squads (town roaming, wandering package) whose leader
  carries a money item; bar copies stay. Not a campaign (tribute campaigns for every faction were refused).
- Risk: a new cat faucet: modest sum, few squads. What the travelling collector's player dialogue does outside the
  town must be checked (ASK ALONE if he would charge the player on roads). Sign: such platoon with cats in a save.
- Gate: 1 partly (tax visits described; carriers are build design); 2 P1/P2; 7 data. Effort S/M. Value 4.

### 9. Ledger of faucets and sinks, outliers fixed
- Status 30.11: escort, dice and bank notes capped by stream fix `income_caps`; the building-price scale by `house_price`; nothing added.
- Loop / notice: no single mod mechanism pays enough to end the money loop on day three.
- Exists: third-party paid work and games reach far: "*Escort Mission success" gives up to 45,000 and sits on caravans,
  drifters and road hunters; a dice dealer pays up to 25,600 a line; a bank cashier mod 1,000-25,000 [data, odds and
  conditions not read]; one reachable store holds 1,000,000 and one price mod moved building costs [doc: state.md].
- Lever: data audit of DA_GIVE_MONEY / TAKE_MONEY lines with their conditions and carriers, then trim true outliers in
  our layer (third-party files untouched). The building-cost item was already marked "ask first".
- Risk: player income. ASK ALONE per outlier. Sign: merged values; squad cats per game day in saves.
- Gate: 1 open (read each line's condition first); 5 open. Effort S audit, S fix. Value 4.

### 10. Paid road work tied to real caravans
- Loop / notice: a caravan or a trader offers escort pay to a town it is really walking to; the squad earns, trains and
  meets the road's danger. A third use of the early game between mining and scavenging.
- Exists: the third-party escort dialogues, already on caravan, drifter and slaver speakers [data]; vanilla only has
  the reverse (hiring mercenaries).
- Lever: data first (who offers it, destinations, pay scaled to distance in tiers); runtime later to offer it only on
  ROADS caravans. How the mod checks arrival is unread: research before design.
- Risk: player side. ASK ALONE. Sign: escort success effect in dialogue state, cats delta.
- Gate: 1 open; 3 already in the merge (connect, do not rebuild). Effort M. Value 3.

### 11. Standing earned by supply
- Loop / notice: carrying food or medicine into a town that is short raises standing with its owner, shown in the
  vanilla faction window; a trader's way to relations besides healing and buying pacifiers.
- Exists: shortage levels (Stock); relation deltas through FactionRelations appear in the vanilla screen [doc].
- Lever: runtime, same sale count as idea 2; small capped delta, once per town per few days.
- Risk: player side, ASK ALONE; sell and buy-back abuse (count only while short, net of purchases).
  Sign: "supply: +2 <faction> for food into <town>".
- Gate: 3 no vanilla equivalent found [doc: factions list of repair routes]; 5 open; 7 sale hook unproven.
  Effort S after idea 2. Value 3.

### 12. NPCs sell the battlefield
- Loop / notice: after a fight scavenger bands strip the field before a slow player does, and their loot reaches a
  town's shelves; looted gear and meat circulate.
- Exists: "Looting corpses and food" in 41 packages, "Looting weapons (new)" in 5; 369 squad templates hold such a
  package, 35 of them traders; several Scavengers squads [data]. Nothing turns their packs into town stock [code].
- Lever: data (loot goals for scavenger squads that lack them); runtime: when a loaded NPC scavenger reaches a town,
  move his surplus to the store (moving items to a trader is proven for loaded characters [doc: ADR 0013 facts]).
- Risk: player loses loot from his own fights if the goal outranks: weight low. Item moves are a known crash area.
  Sign: scavenger packs shrink in town, "salvage:" line. Overlaps ADR 0013 stage 4 (robbers' goods): one owner.
- Gate: all pass for the data half; 7 runtime half partly proven. Effort M. Value 3.

### 13. A robbed shop stays wary
- Loop / notice: after theft or fencing is caught, that town watches: more guards or a search at the stalls for a few
  days; thieving one town again and again gets harder.
- Exists: vanilla closes the one shop to the player [doc]; build `street` search rows (ADR 0013 stage 7); callbacks
  `Item::_NV_notifyTheftFrom`, Override `iBuyStolenGoods` [code, nobody hooks them].
- Lever: runtime: theft event -> town heat with decay; heat gates an existing patrol dialogue or flips `buys stolen`
  of that town's fences off while hot (`_iBuyStolenGoods` is writable [code]).
- Risk: changes how the player's theft is treated: ASK ALONE. Hot callbacks. Sign: heat line, stolen sale refused.
- Gate: 1, 2 pass (pipeline break 7); 7 callbacks unproven. Effort M. Value 3.

### 14. Local smiths and local wares
- Loop / notice: weapons for sale tell where you are; a trip to another land buys different steel, so gear is a reason
  to travel.
- Exists: WEAPON_MANUFACTURER with `price mod` 0.3 to 5 and `faction owner`; VENDOR_LIST `weapon manufacturers`
  [data]; per-culture loot shop lists (stream fix); weapon monotony is an open task (T-009). [doc]
- Lever: data: each town's weapon lists lean to the makers its owner or neighbours have; tier caps by place stay (P5).
- Risk: low; new game. Sign: shop inventories differ by region in a save (kmod).
- Gate: 3 vanilla ties blueprints to faction shops already; this widens it to stock. Check overlap with the gear
  front and T-009 before building. Effort M. Value 3.

### 15. Fill the flat price places
- Loop / notice: legal trade routes exist between more places, not only from the swamp.
- Exists: living `prices` gradient for a few cultures; Machinist, ashland, Cult and trade ninjas cultures have no
  `trade prices`, Mongrel has 1, Human Skins and empire (Resort Island) 4 [data]; 81 towns carry a town culture.
- Lever: data (ITEMS_CULTURE percentages from what the place's land and buildings produce; same table as idea 4).
- Risk: player income: modest percentages, ASK ALONE together with idea 2. Sign: merged records; shop prices.
- Gate: 3 vanilla lever, extended; 6 pass. Effort S. Value 3.

### 16. Do NPC wages move money?
- Loop / notice: if NPC purses refill, shop counters, robbery and NPC shopping keep working in a long campaign
  instead of draining.
- Exists: CHARACTER `wages` "Daily wages I get": 968 characters non-zero (213 at 2,000) [data]; 528 have shopping
  lists; guides say residents get money once and buyer money is not refilled [doc: unverified].
- Lever: first a passive read: the same NPCs' cats across saves several days apart. Then either rely on wages (data:
  set them by role) or top up by the existing money_by_role norms.
- Risk: none for the read. Sign: purse deltas. Gate: 1 open, this is the research. Effort S. Value 3.

### 17. Money that is spent on the world (late sink)
- Loop / notice: a rich squad has something that keeps costing: repeatable base works or paid world services priced in
  cats.
- Exists: vanilla sinks are tax, mercenaries, memberships, bail, artefacts [doc]; RESEARCH `money`, `repeats` and
  building improvements: vanilla has 1 non-blueprint money research, the merge 55; 26 repeat [data]; mercenary
  contracts and pacifiers exist.
- Lever: data: a few repeatable, costly improvements of things that exist (storage, beds, walls), cost in cats and
  goods. Wages for joined recruits are not vanilla and are not proposed silently.
- Risk: player side, ASK ALONE; removing a known research may break a save (adding is safe [?]).
- Gate: 2 pipeline break 1; 3 check the 55 existing ones first; 5 open. Effort M. Value 3.

### 18. Trade visits and delivery services: sort the 85
- Loop / notice: who comes to a base to trade is few and sensible; fighters are not mail-ordered from anywhere.
- Exists: 85 trader-visit campaigns against 7 vanilla; 16 start by territory (up to 20% a day each); many of the rest
  are recruit "deliveries" [data]. ADR 0010 wants recruitment by place.
- Lever: data audit: chances and range for territorial ones, reachability of delivery dialogues, then gate by place or
  world state. "Remove" only on the playtest word.
- Risk: player services change: ASK ALONE. Sign: campaign states in a save.
- Gate: 1 open (read how deliveries are ordered). Effort S audit. Value 2. Overlaps the recruitment front.

### 19. Narrow fences, keyed to place
- Status 30.11: `buys illegal` narrowed (stream economy `fence_narrow`); `buys stolen` is fence_cash.stolen; not installed.
- Loop / notice: hot goods need a trip to a lawless or hidden fence; theft and smuggling gain a route and a risk.
- Exists: vanilla 5 of 109 trading squads buy illegal and 18 stolen; merged 62 and 87-88 [data; underworld-economy].
- Lever: data: keep the flags for lawless owners, outlaw bars and thieves' guilds; clear them on third-party ordinary
  shops through our layer.
- Risk: player fencing: ASK ALONE. Sign: merged flags. Gate: all but 5. Effort S. Value 3.

### 20. A hired guard for a dear road
- Loop / notice: roads that lose caravans get heavier escorts or no caravans; the road itself shows how dangerous it is.
- Exists: ROADS road memory and losses [code]; vanilla squad templates for mercenaries and guild guards; `housemates`
  and template variants [data].
- Lever: runtime: after losses on a route, the next road caravan of that pair is spawned with a second existing guard
  squad of its faction, paid from model wealth (idea 5), or is not sent.
- Risk: pair arrival never seen. Sign: two platoons, one target. Gate: pass, NPC side. Effort M. Value 2.

## Checked and left out
- Ore depletion: refused. Tribute campaigns for every faction: refused.
- Ransom, bail and buying slaves free: vanilla dialogue choices already cover the paying side [doc: engine items 5].
- Trader cash by town wealth: the Tempo till is on (playtest 30.11); it writes only after the vanilla refresh, the data sets the base (docs/modules/runtime/tempo.md).
- NPC shopping: already in the merge (shopping lists, shoppingecon; NPC drink purchases seen [log]).
- New contraband flows, turf, rackets: options already listed in underworld-economy.md section 6.

## Ranking (top 5)
1. Idea 1, one proven price lever: small, and half of the economy's visible effect depends on it.
2. Idea 3, caravans carry real cargo: turns the road model into goods that can be seen, robbed and missed.
3. Idea 2, markets answer volume (ask alone): the trade loop starts to answer what is done in it.
4. Idea 4, production from what a town has: one truth for shelves, prices and routes, data only.
5. Idea 6, caravans die with their masters: cheap data, a vanilla rule extended, consequences that stay.
Close behind: 5 and 7 (losses and hunger change the world), 9 (audit before any new income is added).

Order: 1 first; 4 and 6 are data and independent; 3 before 5, 7 and 20; the sale hook of 2 also serves 11. Behaviour
batches are not stacked before a session confirms the previous one.
