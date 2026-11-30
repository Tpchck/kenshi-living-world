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
