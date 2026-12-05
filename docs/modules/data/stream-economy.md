---
name: stream-economy
kind: data
pillar: P1
status: on
switch: "rules/streams/economy.json (blocks money_by_role, thieves, caravans, vendor_turnover, items; no enabled flag)"
files:
  - "tools/streams/economy.py"
  - "tools/streams/_items.py"
  - "tools/streams/_shared.py"
  - "rules/streams/economy.json"
  - "build/KMM_Economy/KMM_Economy.mod"
  - "tools/items_audit.py"

depends_on: ["stream wardrobe", "ITEMS_CULTURE of mods"]
last_verified: 2026-11-23
---
# Stream economy

## Purpose
- NPC carry money by role, thieves walk between towns, smugglers buy stolen goods, guild and hive caravans leave trade towns, traders restock more often.
- Prices of items outside armour and weapons follow rules; dead items (listed nowhere) are sold by theme.

## How it works
- `money_by_role`: CHARACTER money min / max by NPC class (raise only; the hungry get a few coins: the single lowering, `cap_by_name_rx`). Single source of
  money norms: `_shared.money_norm`.
  `money_by_role.place` (switch `enabled`, economy map 4.4): the floor times `mult` by where the character lives: rich 1.0 (caravan or slaver squad
  of 3 or more), wild 0.6 (roaming, camps, ruins), town 0.35 (residents and bar squads only); vanilla is 0-200, floors still only raise. Counters
  `money_place:<tier>` (597 town, 885 wild, 34 rich on the merged data). Bandit wild 300 -> 180, civilian town 250 -> 88, law town 600 -> 210,
  trader boss in a caravan stays 1500.
- `thieves`: a second AI package for thieves; `caravans`: TOWN roaming squads from trade towns; `vendor_turnover`: only food and drink shops (`food_rx`) renew in 16 h; every other trader keeps 24 h (counter `vendor_refresh_kept_24h`; economy map 4.1).
- `relic_buyers`: the Tech Hunters HQ town culture (`empire SW override`, also used by several United Cities towns), `extra_cultures` (`empire lawless`) and WH faction trade cultures (none has one today) pay 200 % for catalog RELIC records of type ITEM and for `rare_items` (AI Core, Engineering Research, Skeleton Eye, Power Core, Ancient Science Book, Capacitor; CPU Unit stays out as a quest good). Lever limit: fcs.def ITEMS_CULTURE `trade prices` takes ITEM records only, so ARMOUR and WEAPON relics (the whole catalog RELIC set today) get no per-record buyer premium (report `relic_buyers:items_no_lever`). The other price fields are global or per vendor squad (CONSTANTS price mults, SQUAD_TEMPLATE `buy mult`) and would move every good, so they are not used. Shop stock ceilings are enforced by the elite_trophy stream.
- `items` block (`_items.py` classification, `items_audit.py`): prices, book and note prices, dead items into thematic vendor lists. Owns CHARACTER money,
  trade / thief / caravan
  SQUAD_TEMPLATE, TOWN, VENDOR_LIST, ITEMS_CULTURE (DECISIONS.md).
- Package patterns: AI package added at economy.py near line 216 (also used for hunted-world item 1 in T-003).

- Shop lists per culture (T-009 step 3, written by the fix stream, tools/streams/loot_places.py): VENDOR_LIST `KMM Loot shop <culture>` with armour, weapons and
  crossbows the culture makes (arms tier T2 and below, the lowest town shop ceiling), added to the trader squads of its factions after elite_trophy.
- Ammo with its gun (B9, playtest 04.12 "little ammo, no scatter shells"; test tools/test/test_ammo_supply.py): (1) the gun-geo pass never drops an ammo ref while the list still sells a gun that uses it (counter `geo_ammo_kept_for_gun`); (2) each culture shop list carries the ammo of its crossbows (rules/streams/loot.json shop.ammo_weight, counter `loot_shop_ammo_refs`); (3) `economy.ammo_supply`, called at the end of the fix stream (switch and numbers in rules/streams/ammo_supply.json): a list that sells a gun gets its ammo row when a squad using it has that ammo in none of its lists, and every ammo in such a list is raised to at least ratio x the summed weight of its guns there (never lowered; total ammo capped at max_ammo_share of the list). Counters `ammo_supply:lists_fixed`, `refs_added`, `weights_raised`, `squads_gun_no_ammo_before/after`. Sign: the build report shows these counters; shops of Scatter guns hold Scatter Shells.
- Home stock (H2, loot_places.apply_homes, switch rules/streams/loot.json home.enabled): the containers of a town's houses are filled from the `vendors` of its resident squads (docs/engine/world.md), so a non-trader resident squad used only by towns of one culture gets that culture's shop list too (no new record). Counters `loot_home_squads` (and `:<culture>`), `loot_home_shared_skipped`, `loot_home_no_list`. Sign: faction-made arms and clothes in house containers of that faction's towns in a save (unproven; the save holds no such town).
- Local smiths by land (E8): closed, no new code. The culture shop lists above already stock every trader squad of a culture (smiths and weapon vendors among them) with the armour, weapons and crossbows its land makes, never above T2 (counters `loot_shop_lists` 14, `loot_shop_squads` 168). Weapon chances of the variants stay with weapon_share (wardrobe stream); gear is only added, never downgraded.

## State and switches
- Rules only. Prices apply from the next restock of a trader already in a save.

## Known defects and their root cause
- Empty copies of shops froze the first seconds of a new game (17.11): fixed in ef670ae (data, not runtime).
- Shops had no regional price gradient: now in living `prices`.

## Signs in save/log
- kmod.py: trader money and stock; stock.log `TRADE restock` lines of Stock.

## Duplicates
- Blueprints (30.11): rules/streams/economy.json `blueprints` hangs 15 blueprint-only researches no carrier held (furniture, thrones, Mercenary Full Plate,
  Sacred Trash kits, Hiver Neckguards, Dark Hive polearm, Grass Sabres) on one vanilla-pattern vendor list each; counter blueprints_placed.
- Runtime Stock and Tempo (cash, shelves) and vanilla shoppingecon run the same trade loop; stream economy gives static prices, Stock decides quantity. One
  owner: Stock decides, data executes.

## Decided 30.11 (ADR 0016; rules/streams/economy.json, counters in the build report)
- `ancient_stock` (item 8): AI Core, Engineering Research and Ancient Science Book leave the ordinary town shops (Bark Harbor Shop, Harbor Labs, Flats Cyber
  Punks Lab, Free Research Lab, Science HQ of Hope, Resort Island Affluence Center): each gets a copy of its list without them (sids 825000.., counters
  `ancient_stock:lists_copied`, `ancient_stock:squads_swapped`: 3 and 6 on the merged data). Ruins, bosses, Errol's tech shop, the Resort Island thieves,
  the Redmans Tower trader, the Dark Hive queen caravan and Rusty Raiders keep them (the dealers). The dealers' price is the item value; a higher
  sell price per dealer has no data lever (ITEMS_CULTURE `trade prices` is per culture), so it is not set. Sign: town trader inventories in a save hold no AI core.
- `guard_hire` (item 14): six hire lines of Social Lives and Bandit Variety (5471, 5473, 5477-5480) kept one money effect each, at days x 6000 a day as their
  offer text says (was 6000 + 6000, 12000 + 12000 + 4000, 48000 + 48000 + 8000; the 3-day line 24000 against 18000). Counters `guard_hire:*`
  (9 effects removed, 1 amount set). Whether the engine charged the sum before is unproven; the lines now match their text either way. Vanilla and Dialogue.mod hire lines already matched.
- `bank_closed` (item 19): dialogues 10 and 14 of Social Lives (United Cities), the entries of the Central Imperial Bank lines, get one condition (target bounty
  as the bank's faction sees it, DC_BOUNTY_AMOUNT_ACTUAL) under 500; sid 825100. Both already refused an enemy (DC_IS_ENEMY), so a customer at odds with the United Cities was shut out before.
  Unproven: that the engine reads a condition on these two dialogues as the gate of the whole bank menu.
- `fence_narrow` (item 22): `buys illegal` cleared on nine ordinary shops (Resort Island, Southern Bee merchant, Black Shield shop, Yan Team); `buys stolen`
  stays the `fence_cash.stolen` rule of stream fix. Price gradient for the flat cultures (ET15, BP15) is not done: it belongs to rules/living.json `prices` (not held here).
- Item 15 needs nothing here: `house_price` of stream fix already puts every faction on one scale (stream-fix.md). Item 18: Escort, dice and bank cashier faucets are capped by
  `income_caps` of stream fix (stream-fix.md); nothing is added here.
- Item 20, the sources of demanded sums (list, no data change): vanilla visit taxes (Empire/UC TaxMan 3000 a week, Guild TaxMan), Social Lives UC and Holy Nation
  (TAKE_MONEY lines), Kaizo, Rusty Raiders (lines up to 100000), City Tax Collector; ours: pact (base_raids 3000/2000/1500/1000), turf tiers, Diplo tribute (money band share 0.1),
  road tribute and racket (Lua), debt. The shared pause is built: docs/ideas/demand-ladder.md (runtime in the conductor's pact reader,
  number in rules/base_raids.json `ladder`).
