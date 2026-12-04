---
name: Stock
kind: runtime
pillar: P1
status: on
switch: "rules/features.json runtime_off \"stock\""
files:
  - "build/KMM_Stock/scripts/init/kmm_stock.lua"
  - "build/KMM_Stock/scripts/kmm_stock_model.lua"
  - "build/KMM_Stock/scripts/kmm_stock_items.lua"
  - "build/KMM_Stock/scripts/kmm_townlife.lua (generated)"
  - "tools/streams/stock.py"
  - "tools/conductor/gen_townlife.py"
  - "logs/stock.log"

depends_on: ["KMM_Conductor", "KMM_Gov"]
last_verified: 2026-11-23
---
# Stock

## Purpose
- Every town has a store of food, metal, weapons, armour, medicine and luxury that production, caravans, sieges and famine move.
- Shops and traders near the player are refilled from that store, so a town at war or hungry shows empty shelves and dearer goods.
- Trader cash is not Stock's: the vanilla income (shoppingecon, FixShoppingWages) and Tempo's town till (on since 30.11, docs/modules/runtime/tempo.md) run it. One owner chain: the data till is the base, the vanilla restock re-rolls it, Tempo writes after the refresh (stock and Tempo read the same refresh stamp).

## NPC and trader cash: four writers (audit 30.11)
Who writes what, and when (the plugin is third party and is not changed):
1. Data purse: the CHARACTER `money` of the stream (KMM_Economy `money_by_role`, fix `vendor money`), rolled at spawn. The base.
2. Vanilla restock and shoppingecon: re-roll a trader's cash on the platoon's inventory refresh and set `wages` of the characters it lists.
3. Tempo till: writes a town trader's cash after that refresh (docs/modules/runtime/tempo.md); Traces `WALLET give` adds to a squad's purse once.
4. FixShoppingWages (plugin, hooks `GameWorld::dailyUpdates`, config `baseWageOverride` true, `maxSavingsMultiplier` 10): each game day it gives
   NPCs an allowance to buy at the player's counter. It is the only daily writer; it does not read our caps, so a purse we cap can be refilled
   at the player's shop. Whether it pays is not shown by its log (only "config loaded"): unproven. Pocket Change cats are items, not purse;
   Cut counts them as money for its poor test (docs/modules/runtime/cut.md).

## How it works
- Model: `kmm_stock_model.lua` keeps `S.stock` inside the conductor state (no save of its own). Once per game day `M.day` (catch-up in portions)
  and events `stock_*` go to `KMM_Conductor.emit`.
- Materialisation only near the player: nearest shops and storage buildings, traders every `revisit_days`; limit of buildings and operations per
  pass (3 buildings, 12 operations per 6 s, one building per frame quantum, T-001 H). Items go in only when `hasRoomForItem`
  (`destroyOnFail` off); goods are written off from the town store. Crate = `isAContainer` or StorageBuilding.
- Lists of items that never go to shops (relics, "divine", Crafting Redux, tree Relics): kmm_stock_items.lua from tools/streams/stock.py.
- Law: the same file holds `law`, the "illegal goods" and "forbidden items" of each faction's trade culture among the stock goods (town
  cultures not read). It is the only source of contraband. Shelves never get a banned or unspawnable item (nearest allowed tier); the 1.5
  price and `contraband_caught` act per item. The 1.5 factor yields to the culture: a banned good with its own "trade prices" entry in the owner culture (Hashish 12x in Empire) keeps vanilla black-market price (law `priced`, stream stock.py; a town culture override is not read); only goods without one get 1.5. `contraband_caught` is a second roll beside the engine `smugglingTradeCheck` (its range and reach are unproven; docs/vanilla/ref/recognition.md 3.3), so ours yields: chance `contra.caught` x `contra.caught_yield` (0.5); a relation hit of the engine is not readable, so the daily one-hit guard of KC stays the only limit. A category is contraband for a faction when its culture bans any good in it: that share is not
  made or traded openly, is confiscated, and is brought by `smuggle_run` (which names the good); the rest trades normally. Robbery loot: a
  buyer that bans a share takes the legal part, the rest goes to fences or to a town where it is legal (`KMM_Stock.banned_share`).
  `contra.legal` in rules/conductor_params.json holds demand factors only.
- Town production (tools/streams/stock.py): rules/town_production.json holds, per town, the placed buildings by what they make (within
  3000 units, final zone state) and the goods its resident traders sell; it is rebuilt on purpose with `stock.py --production`, which
  also sets `mine` in rules/conductor_world.json (metal buildings: mine; farms without ore, smelter or quarry: none; the rest keep the
  flag). gen_conductor.py applies the same rule. The store's metal follows `mine` through the conductor's ore nodes (new game).
- The model reads the same rows as the table `production` of kmm_stock_items.lua (`prod_factor`, computed daily, nothing new in the
  save): food, drugs, armour and building materials (scrap) made by own buildings gain up to `prod_boost` 0.5 (full at `prod_full`
  10 buildings); food, drugs, medicine, luxury and scrap that the town's traders do not sell and its buildings do not make drop to
  `prod_floor` 0.7; a town without a row or without sales data keeps the base rate; weapons have no data and are not changed. A town
  with drug buildings produces drugs even without the faction role. Sign: stock.log restock lines of a mine town (Sinners Gulch,
  Salvation) show metal above its neighbours and food below a farm town (Stoat, Bad Teeth).
- Town life map (guild and specialisation of non-unique shops per town): kmm_townlife.lua from tools/conductor/gen_townlife.py.

## State and switches
- State `S.stock` in the conductor save. Switch `runtime_off` entry `stock`. Every function is guarded, the first error disables it until restart.
- Intake of town products (Town) was cut in a4f55e1; it returns with Town (T-003).

## Known defects and their root cause
- Frame peak 52-79 ms (old timer) in one building pass: fixed in d6999f6 (T-001 H) by passes per frame; which pass is slow shows in stock.log `slow quantum`
  (scan / traders / sales). Not confirmed in game.
- Crates were found by the wrong class (production machine counted as crate): fixed in d6999f6 / 9d47cca.

## Wary robbed town (theft)
- The conductor's `theft` event (thieves of one faction emptied the storehouses of another) marks the victim's main store town (or the
  event's `town_sid`): `short[cat]` for metal, weapons, armour, medicine, drugs and luxury lives `theft_wary.days` 8-14 game days, and
  `theft_wary.take` 5 % of those shelves is pulled off the sale. The existing mark path does the rest: those goods cost x `tgm.short.x`
  (1.3, inside min..max) until the mark expires; food is not marked. A second theft lengthens the mark, never shortens it. Counter
  `metrics.theft_wary` (in the save), shown by KMM_Gov in the stock line as `wary=N`. No new loop, no engine call.
- Sign: a chronicle line "Thieves of X emptied storehouses of Y" is followed by dearer weapons, armour and medicine in Y's main town for
  about two weeks (price lines of the shops there; `T.short` in the conductor slot of a save). Unproven in game.

## Player sales and the price (E10, checked 30.11)
- Player sales are read by the shelf diff of `sale_check` (shops and NPC traders within `sale_radius`); each new item is added to the town store
  (`M.add`, 1 item = 1 unit), so a flooded category rises above level 1 and `price_x` cuts the price by `tgm.glut` 0.15 per level (to `tgm.min` 0.6);
  a thin store pays more (`tgm.def` 0.6, up to `tgm.max` 1.8). The daily model eats the store, so the price recovers over days. No second
  volume rule is added: vanilla has no volume price (docs/vanilla/ref/economy-base.md, town multiplier is fixed per town).
- A sale into a category below `def_below` of the norm emits `player_sold`; the Conductor (Econ, `player_sold`) warms the town owner by `sold_rel`
  once per day. Sign: stock.log `player sold N x cat in Town (shelf was X)`; relation of the owner to the player +1 on that day.

## Signs in save/log
- logs/stock.log: `TRADE restock shop in <town>: +N -M (stock food=.. metal=..)`, `slow quantum` rare.
- Save: shop inventories change after restock; kmod.py shows trader inventories.
- The building walk takes at most `scan_walk` 15 buildings per quantum (before: every house up to the first shop in one). A slow line
  now ends with the part: `- sphere query, N buildings` | `- walk of N` | `- walk of N, filled a shop: +a -r`. Lines that stay slow name
  what to split next (the sphere query with its handle pass cannot be split: its pointers live one frame only).

## Duplicates
- Vanilla restock, shoppingecon and FixShoppingWages (data) move prices and stock too. Stock decides how much a town can give; data executes the vanilla
  restock.
- T-010 (17): Stock does not add items over the vanilla restock. For a trader it first asks the vanilla refresh (`ActivePlatoon:refreshInventory(false)`, by the
  squad's own refresh time) and only trims or tops the shelf up to what the town store can give; the pace of the vanilla refresh is Tempo's `restock` block
  (off by default).

## Population and the store (29.11)
- Goods by function (30.11): `goods()` in tools/streams/stock.py adds to the hand list every catalog food, first-aid and drink/drug item that passes the
  gear gate (offline: goods 40 -> 135); the law table covers them with the vanilla law (mod alcohol is legal like Grog, Sake, Rum; no new ban).
- The store eats food by `pop/pop0` of the town (0.3..1.6) and production does not depend on population: a thin town's store recovers, which closes the
  hunger loop (docs/ideas/world-cycle.md). Expected: a town that lost half its people shows its food level rising within about a month.

## C1 merge: Stock is the only writer of the store (04.12)
Read of the code: no number had two writers; the overlap was split ownership of one chain (store -> shelf -> till -> meal). So C1 is ownership
by API, not relocation.
- One spend rule: `KMM_Stock.spend(town, cat, units)` = `M.spend` (units off the store, `s.lv` refreshed at once, so the level falls visibly).
  `M.add` and `M.made` refresh `s.lv` too. Callers: conductor `stock_spend` (KMM_Conductor.lua, share x norm -> units, then forwards; used by Siege,
  Outlaws, GangFate, Elite), Tempo meals (`stock_take`, kmm_tempo.lua), Town porters (`KMM_Stock.take/made`, unchanged), Econ ROADS `rd_credit`
  (caravan arrival goes through `KMM_Stock.add`; it now clamps at the store's hard cap and returns the amount taken).
- Direct `s.q` writers closed (final review): Econ `road_depart` (caravan leaves), `KC.ship`, the surplus raid (the loser spends, the hub adds), waylay
  take, fence sale (loot buyer) and Herds glut now go through `KMM_Stock.spend/add` (one local helper `stk` in Econ); the raid hub no longer uses its
  own 2.5x cap, Stock's hard cap (3x norm) applies. Amounts moved are what Stock reports.
- Stock off or absent: the writers return 0 (readers act as with no data); no fallback path.
- Stays where it is: Tempo till, restock stamp and meal logic (behaviours, consumers of the Stock API; keys `meal_*`, `till_*`, `restock_*`
  stay in Tempo's rules); Town porters (visible movement); Econ CORE `KC.stock_loop_impl` (derives `f.lvl`, `f.food_def`, `f.metal_def`, writes no store).
- Save: no key moved or renamed (`S.stock`, `S.F` unchanged).
- Sign: unchanged log lines (`HUNGER day`, `TILL`, `restock`, `stock_loop`); a caravan arrival or a meal lowers or raises `lv` at once.
