> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Economy map: cats, inflation, NPC wealth (research 30.11)

Playtest word 30.11: start with 0 cats; one economic map; stop inflation for the player (and for NPCs if it touches
them); is NPC trade decor, or can NPC wealth drive NPC development. Marks: [data] merged records or rules/, [code] our
Lua or engine headers, [doc] docs/, [game] seen in a real session, [?] unproven. Nothing here is built.

## 1. The money map

### Player: sources
| source | size | lives in |
|---|---|---|
| start | 0 cats (playtest 30.11) | rules/streams/fix.json survival_start.money 0 [data]; criminal-paths.md line 70 still says 50,000 (stale) |
| corpse loot | NPC wallet = CHARACTER money min/max, rolled at spawn | vanilla data, raised (never lowered) by KMM_Economy money_by_role: law 150-600, military 100-500, trader/shopkeeper 300-1500, slaver 300-1200, civilian 30-250, bandit 20-300; hungry 0-15 (rules/streams/economy.json) [data]; Pocket Change 3.0 adds cat items to about 100 NPCs [data] |
| ruin and container loot | treasure tier money [0.3, 300, 2000]; ruin lists Village 15/5/60, Bandit 40/10/150, Junk 10/5/50 | fix.json treasure [data] |
| selling to shops | trader cash re-rolled at every restock: fixed value +-40 %, else 0.25 x new stock value clamped 3,000-25,000; 422 of 513 traders use the second rule | vanilla engine [doc: ref/economy-base.md]; our vendor_turnover cuts restock 24 h -> 16 h (economy.json) [data] |
| fences | strict 1,500 / 72 h, free 6,000 / 24 h, deep south 18,000 / 12 h | fix.json vendor_cash_cap.fences, tools/streams/fence_cash.py [data] |
| outlier shops | Rusty Raiders stores 1,000,000 and 100,000,000 | already capped to 100,000 in source (fix.py vendor_cash_cap now covers shops without "is trader"); not built, state.md line is stale [code] |
| trade margins | trade goods at buy price, loot x0.5, gear x0.25; town +-30 % per good; culture up to 12x (hashish in UC) | vanilla CONSTANTS and ITEMS_CULTURE [data]; Stock TGM writes 0.6-1.8 (kmm_stock.lua tgm) [code]; TGM shown in the trade window [?] |
| bounties collected | random about 2,000; named 20,000-100,000; outlier 8,888,888 on "World Eater - Case" (TEXT TEXTURE.mod) | vanilla police; outlier not capped [data] |
| paid work, games | Escort Mission up to 45,000 a success; dice up to 25,600 a line; bank cashier deposit interest | third-party dialogue, conditions not read [data] |
| production | mining, farming, crafting sold at trade price; no upkeep, joined members draw no wages | vanilla [doc] |
| captives, relics | slaves 400-2,500; relic buyers pay 200 % at Tech Hunter HQ culture | vanilla; economy.json relic_buyers [data] |
| loans | bank 5,000/10,000/20,000 (social lives UC); Dialogue.mod 10,000/25,000 at 20 %; Blackshifters | third-party data; our refusal bounty, collectors, messenger (docs/ideas/debt.md) [data, unproven] |

### Player: sinks
| sink | size | lives in |
|---|---|---|
| food | daily; dearer where the town store is short (TGM up to 1.8, siege food 1.15) | vanilla shops, Stock prices [code] |
| healing | kits, surgeons, prosthetics | vanilla shops |
| recruits, mercenaries | bar recruits 2,400-9,000; mercenaries about 1,000-4,000 a day | vanilla dialogue DA_TAKE_MONEY [data] |
| houses | price x faction `building cost mult`: UC and Guild 20, HN and Tech Hunters 15, Shek and Slave Traders 10, mod cities 1-2 | Realistic Property Prices.mod (third-party) over vanilla 2.0 [data: check/open-problems-data.md 3] |
| research, memberships | books 300, ancient books 5,000, AI core 25,000 when bought; Guild 100,000, Shinobi 10,000 | vanilla [doc] |
| law | UC tax 3,000; bounty payoff (PAY_BOUNTY); bail; bank fines 500-2,000 | vanilla and bank mod [data] |
| our demands | pacts (rules/base_raids.json price), turf tolls, Diplo tribute, beggars 50, starving-bandit demands, debt interest 20-25 % | KMM_Fix / KMM_Conductor data, Diplo [data]; most unproven in game |
| robbery when downed | "Money theft.mod" share table (third-party; vanilla takes no cats): falls with squad size and wealth (lone 1,000,000 loses at most 100,000; 51+ squad loses 0) | the mod's own dialogue lines, not a vanilla event [doc: ref/robbery.md; ADR 0013] |
Every player sink above destroys the cats: DA_TAKE_MONEY moves nothing into any NPC wallet or into the Conductor model [code:
no TAKE_MONEY path credits wealth].

### NPCs
| holder | how it moves | lives in |
|---|---|---|
| shop cash | re-rolled each restock from nothing; a sale to the player does not refill it, nothing accumulates | vanilla engine; vendor money field [data]; Tempo `till` (written, off) would set it by town wealth with setMoney [code, ?] |
| NPC wallets | rolled once at spawn (money min/max); NPC shopping lists on 528 characters; FixShoppingWages (DLL) pays NPCs an allowance to buy at the player's counter (config override on, value 0, meaning unknown) | vanilla data, shoppingecon, FixShoppingWages [data] |
| faction wealth | model number (not cats): towns (city 8, holding 2 a day), trade_gain 12, drugs 5, slaves 6, raids 0.12 of victim, tribute, base plunder; minus upkeep 0.08 per strength, city upkeep growing with city count, recruit_cost 20, mine upkeep | KMM_Conductor Base/Econ/World [code]; CORESYNC merges the vanilla prosperity delta, at most 8 % a step [code] |
| town stores | units of food, metal, weapons, armour, medicine, drugs, lux; clamp 0..3.0 x norm; prices 0.6-1.8 | KMM_Stock [code] |
| robbery, caravans | ROADS cargo and ROBBERY move model units and wealth; no engine cats move | KMM_Conductor Econ [code] |
| debts | NPC borrowers not built: need a proven NPC money read | debt.md 6.3 |
Engine reach [doc: engine/items-trade-dialogue-saves.md 4, plugin-levers.md 2.4]: Ownerships getMoney/addMoney/setMoney,
Platoon getMoney, ShopTrader getMoney/takeMoney, RootObject takeMoney (negative credits) bound; the squad-autonomy plugin
moves NPC money with that virtual [proven in its code]. Our Lua reads NPC wallets in Tempo drive_mark and Cut money_of,
never traced in a session [?]. DC_PLAYERMONEY sees only account cats.

Linked today: faction wealth -> TIER_SHIFT -> wardrobe tier of squads Traces spawns; wealth >= 1.5 x start opens the elite
gate; wealth funds the recruit action (strength), knowledge growth, deep mines, ally help. Store levels -> shop shelves and
prices near the player. Not linked: player cats <-> model wealth; engine wallets or shop cash <-> model; Stock <-> cash.

## 2. Inflation
Player, vanilla causes (docs/vanilla/gameplay-pipeline.md "chain breaks" 1, 8; ref/economy-base.md):
1. Shop cash is printed: every trader re-rolls 3,000-25,000 each restock, whatever was bought. Several traders per town,
   every day: the market can absorb any hoard with walking. Our 16 h restock raises this by 1.5x; deep fences add 36,000 a day.
2. Loot is printed: every respawned squad brings new cats and gear. Here it grows: money_by_role only raised wallets, and
   the world cycle regenerates residents (524 templates) after deaths, hunger deaths included: more deaths, more cats.
3. No volume answer: prices do not fall when the player sells a lot (hashish at 12x stays 12x); TGM moves on shortage only.
4. Free production: mines, farms and crafting have no upkeep; joined members draw no wages.
5. Sinks are one-off (gear, recipes, cores, houses, memberships); the only recurring ones are food and mercenaries.
   Robbery bites the poor and the small squad, not the rich large one.
6. Outliers end the money loop at once: 45,000 escorts, 25,600 dice lines, a 8,888,888 bounty, 100,000 cap shops.
NPCs: no engine accumulation (shop cash resets, wallets fixed at spawn). Model wealth: townless factions capped at 320;
towned ones self-limit through upkeep that rises with strength and cities (strength follows wealth); no hard cap and no
offline wealth run documented [?]. Stock is clamped. So NPC inflation is not a problem; the player's is.
Scale breaks: houses 20 in UC vs 1 in a mod city (two scales mixed); the 1,000,000 store (fixed in source, not built).

## 3. NPC trade: decor or not
- Vanilla: mostly decor. NPC cats come once at spawn and leave only as loot; shop cash never comes from sales; NPC
  purchases happen (drink purchases seen [log, economy-trade.md]) but change nothing beyond the item. ProsperityManager
  falls on squad defeats and special deaths; its effect on spawns is not known [?]. No vanilla path turns NPC money into
  gear, recruits or town growth.
- Here: NPC wealth already exists as faction wealth (model) and the town store, and it already drives gear tier, elites,
  recruits and prices. Tracking each NPC wallet adds little: a wallet dies with its body, and a per-NPC ledger is a second
  world model. The useful wallet reads are spot reads (can this NPC pay a meal, a toll, a debt), which Tempo and Cut
  already make; their first sign is free (tempo.log DRIVE day `marked=` needs money > 0; a lock file in state/ = crash).
- Answer: keep NPC wealth at faction and town level; make the player's money flow into it (proposal 3) and let it grow
  towns and squads (5); read single wallets only where a mechanic needs a yes/no.

## 4. Proposals (ranked by effect on a long campaign)
1. Finite town till (data, supported). Give every trader with vendor money 0 a fixed value by town class and owner, as
   fence_cash.py already does for fences: village 1,000-2,000, town 3,000-5,000, capital 8,000-12,000 (+-40 % by the
   engine). Restock back to 24 h for non-food shops (vendor_turnover); vendor_cash_cap.max 100,000 -> 25,000 (the vanilla
   clamp top). A hoard is then sold only by walking far through danger (P2). Owner stays Stock/data (T-010 18).
2. Demands grow with the purse (data, supported). Pacts, turf tolls, Diplo tribute, starving-bandit demands and debt fines
   get DC_PLAYERMONEY bands (about 10 % of the bands 1k/5k/20k/50k/100k), the way the vanilla robbery table bands by
   wealth. Pay or fight: no possibility is taken; the rich pay more wherever they are stopped.
3. Player cats arm the taker (runtime on an existing path, partly proven). Every paying line (pact, toll, tribute,
   repayment, fine) credits the taker's model wealth: cats / k, k about 100 (calibrate to trade_gain 12, recruit_cost 20).
   wealth_shift then lifts that faction's squad gear tier, opens its elite gate, funds recruits: paying a gang feeds a
   rival. Code: pact_sign through scripts/dialogue exists; the "run lua script" action is unproven in game.
4. Wallets by place, not by role floor (data, supported; runtime part [?]). Lower money_by_role floors for regenerating
   town residents and poor roaming squads back toward vanilla; keep rich purses on caravan bosses and slavers who walk
   with guards (risk equals reward). Optional runtime: Traces-spawned squads get a wallet by TIER_SHIFT via
   Ownerships:addMoney (records only, never traced [?]). Stops the loot printer that hunger deaths now speed up.
5. Rich owners refill their towns (runtime, our loop). The world-cycle refill pace of a thin town times its owner's
   wealth_shift (poor 0.5, even 1, rich 1.3). NPC wealth becomes town growth; a robbed or tributary faction shrinks.
   Code: KC.wealth_shift and the refill are ours; refill speed itself unproven in game.
6. Tempo till as the modulator of 1 (on since 30.11). A town's cash follows population, unrest, food, siege and prosperity;
   one owner chain: the data sets the base till, the vanilla restock re-rolls it, Tempo writes only after the platoon's refresh
   stamp moved. Unproven: setMoney on trader cash in game (first sign: tempo.log `TILL probe`, `TILL day ... after_refresh`).
7. One house price scale (data, supported). The class table of open-problems-data.md 3 in KMM_Fix: mod-faction cities get
   their class (5-20) so houses stay the late sink everywhere. The player's price: one plain line to the owner first.
8. Outlier income trimmed in our layer (data; conditions unread). Read Escort Mission, dice and bank cashier lines; cap
   each to the named-bounty class (20,000-100,000 for the rarest, low thousands for repeatables); cap the 8,888,888
   bounty. Third-party files untouched.
Not proposed: wages for joined members (changes the squad: the owner's word), ore depletion (refused), price falling with
the player's volume (sale hook unproven: Inventory::buyItem override is observe-only, trade window notify registered [game]).

## Status (30.11, written, not built, not seen in game)
- 1b roaming purses: written (non-trader vendor-list squads with money 0 get 600 per member x place x owner, max 6000; engine honouring it unproven).
- 1 till: written (fix.py, fence_cash.py; village 1500, town 4000, capital 10000, cap 25,000, 24 h outside food stalls).
- 2 purse bands: written for pacts, turf tolls (4 tiers), starving-bandit demands, Diplo counters and liege tribute (rules/streams/diplo.json money.bands, share 0.1) and loan repayments (rules/debt.json repay_bands). Not tiered: the bank's refusal bounties (third-party lines), debt ledger growth.
- 3 paid cats arm the taker: written for pacts, Diplo, turf tolls (a paying line per gang, scripts kmm_pay_faction_*), starving-bandit demands (faction 1305, rules/living.json beggars.demand_faction) and Blackshifter repayments (KC.PAY.credit, sign `PAY PROBE`). Unproven: the dialogue script call.
- 4 wallets by place: data part written (rich 1.0, wild 0.6, town 0.35); Traces wallets by tier written (params.traces.wallet, sign `WALLET give`).
- 5 refill by owner wealth: written (`pop.refill_wealth`); offline pop 0.968 at pace 1 and 8.
- 6 Tempo till: on (30.11), clamp 0.08-1.5 of the fixed till, cap 25,000; sign `TILL probe`. 7 house scale: written (class 5-20). 8 income caps: written (escort 6000,
  dice 6400, bank interest 3000 a week, bounty 100,000).
- Wallet total over 1754 characters (sum of money max): 3.54 million by place against 3.89 million flat (-9 %).

## Legendary traders
Playtest 30.11: a few shopkeepers are legends and hold large tills; the Tech Hunters' library buys what the faction values without
waiting. Written as `vendor_cash_cap.legendary` (fix.json; explicit exception above the 25,000 cap, refresh 12 h, a switch and counters).
Ranks high 80,000, mid 60,000, low 40,000. Records (merged data, money 0 before = engine re-roll):
- Black Desert City (Skeletons capital): Robotics shop (black desert) 95828-__december17.mod high; skeleton city bar 56158-rebirth.mod high;
  Shop bar black desert 1534016 stays ordinary (a bar).
- Drowned Ruins (Skeletons): armour king 50249-rebirth.mod high (leader Armour King; Thrall squad; vendor lists armour king, eva rare
  stuff, eva super rare stuff, eva vendor armour king). The data calls the town Drowned Ruins; no other "secret shop" record exists.
- Tech Hunters (capital Flats Lagoon in the conductor rules; World's End is their HQ town in the data): Tech Hunter Trading Post 5005010-Bandit Variety.mod (World's End resident; lists trade goods, bank with Power Core and CPU
  Unit, Hi tech junk with books) high; Bookshop 56146-rebirth.mod (Tech Hunters faction, Black Scratch; holds Lore: Worlds End Library) mid.
  No trader in World's End held the library list: it is added to the Trading Post.
- Other houses: the Thieves Guild house in The Hub (51709, 51814; The Hub is the Holy Nation Outlaws' capital, Thieves Guild residents also stand in other towns; vendor money 100,000 before the cap) mid; Science HQ 1533133 (Hope,
  Guild of Surgeons, Experimental list) low; Gunsmiths hq 5007396 (Iron Hearth) low. Skipped, no unique vendor in data: Holy Nation
  (Busted Wall), Empire (Eyesocket, slaver shops only), Southern Hive, Mongrel, Den, Hilt, Fluorite, Perdition, Rust HQ, Dark Hive hideout.
Unique stock (existing lists added, chance 100; supported by data):
- skeleton city bar: Ancient Skeleton Cog (JF Cog Axes lists 27 weapons: Cog Sabre, Cog Axe, Cog Poleaxe, Gear Axe; 26 blueprints) and
  robot house (50572: Skeleton Eye, Capacitor, Skeleton Muscle). Skeleton's own gear, all T0-T3.
- Robotics shop: engineering research list 49374 (Engineering Research). Trading Post: Lore: Worlds End Library 51316 (24 books) and 49374.
Relics (playtest 30.11 overrides the shop ceiling for these named shops only; `legendary` in rules/elite_trophy.json, supported by data):
- Armour King keeps the T5 and RELIC pieces of its own lists whose catalog origin is not WH (imperial, chaos): Valac's Plate and Leggings,
  Plate Armor - Black (Expanded Vanilla Armor, skeleton origin), Samurai Armor - Superheavy, Tsume and Talon Armor MkIV, Vanguard Samurai
  Coat, Ancient Reinforced Samurai Armor with the Beetle and Stag Beetle helmets, the Dark Hive and Hive Equipment Overhaul pieces; 30 pieces
  in all. The WH pieces (Astra Militarum kit, Steel Legion, Battle Sisters, power armour) are cut as before. Prices stay as in data.
- Black Desert City (Robotics shop, skeleton city bar): new list "Black Desert relic cache" (sid 799201-KMM_Fix.mod, 30 % each) of four
  RELIC items the catalog places in ruins and loot (ancient lab, library loot, nest loot high): Iron Fortress Chestguard and Headguard
  (Second Empire origin), Ancient Reinforced Samurai Armor and Ancient Beetle Samurai Helmet (Skeleton Legion, worn by Second Empire too).
  The Vanguard Samurai Coat (Old Machines) is left out: its tie is only the shop that sells it. No WH-origin relic is added.
- A list shared with another shop gives the other shop the same kept pieces (list copies are per list, not per shop). Unproven in game.
Not changed: a shop other than these three still has no RELIC or T5. Whether a shop buys books and cores by its list is unproven
in game; the till only guarantees the cash. Status: written, not built, not seen in game.
