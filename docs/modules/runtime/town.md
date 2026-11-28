---
name: Town
kind: runtime
pillar: P1
status: written (T-003)
switch: "rules/features.json runtime_off: town"
files:
  - "build/KMM_Town/scripts/init/kmm_town.lua"
  - "build/KMM_Town/scripts/kmm_town_data.lua (written by tools/streams/town.py from rules/streams/town.json chain)"
  - "build/KMM_Town/KMM_Town.mod (data, stream town)"
  - "tools/streams/town.py"
  - "build/KMM_Town/_dev/test_town.py, test_u3_famine.py"

depends_on: ["KMM_Stock", "KMM_Conductor", "stream town"]
last_verified: 2026-11-23
---
# Town

Returned in T-003 from the parent of a4f55e1 (deleted 19.11). Data part (AI packages of residents) stayed alive as stream town.

## Purpose
- A town at work: master at a machine, crate, porter, shop or caravan; goods are seen in the crate, in the porter's inventory, then on the shop shelf.
- Hunger of a town shows in its loaded productions and farms (`PRODUCTION_STARVED`, U3).

## How it works
- Only in a loaded town near the player. Master = NPC whose action is machine work (`AUTO_LABOURING_MINES`, `OPERATE_*`); machine known to data
  gives store category and product; if `KMM_Stock.take` gives a unit the product is created in the machine crate, else in the master's inventory;
  no stock -> event `town_shortage`.
- Porter = the free NPC of the town nearest to the crate: the item moves from the crate to him, he gets a vanilla move order
  (`Character:addOrder(nil, MOVE_CUS_ORDERED 29, nil, false, true, trader position)`) to the nearest shopkeeper or caravan trader;
  the item goes to the trader only when he stands within `arrive_r` 600 of him (not before `carry_seconds` 40); no progress for
  30 s -> the order is repeated (twice at most); not there in `carry_max_seconds` 240 -> review 2 R4: `reThinkCurrentAIAction`, the item
  goes back to its crate (or master), else to the trader, nothing credited (review 3 N2: the very item of the job, found by the handle kept
  at pick-up, never another item of the same type); log `porter did not reach the shop in 240 s (N from it, …): the
  … item back to the crate|trader|kept`. R3: `addOrder` runs under the shared crash lock `KMM_Gov.probe_call("addOrder")`.
- `KMM_Town.carrying(hand string)`: true while that character has an active porter job; the weapon pass of KMM_Traces leaves him alone.
- Visibility: the item lies in the crate, the porter walks with it, then it lies on the shop shelf; arrival is checked every poll (2 s).
- U3: vanilla `PRODUCTION_STARVED` by the Stock shelf, smooth, with rollback on abundance.

## State and switches
- No save of its own: counters in conductor slot `S.town[sid].vis`. Switch `runtime_off: town` (KMM_Gov); guard per function.

## Known defects and their root cause
- Heap corruption 17.11 23:49: `addItem(item, 1, false, true)` destroyed the item when a stall was full; the code then tried the next stall with the destroyed
  item ("Item already has destroy reason" x4 in kenshi_info.log). Fixed in 80958e1: add without destroy on failure, refused item goes back with drop on
  failure;
  a relic is equipped only after `addItem` succeeded. Keep this fix on return.
- 16.11 review "log says delivered, nobody carries": root cause, the porter got the item and `carry_seconds` later the item jumped to
  the shop by a timer while he stood where he was (the module gave no walk order). T-003: move order, delivery on arrival only.
- Removed with its Stock intake (made, vis_made, take, add, workshop, put_item, pick_item exports) in a4f55e1; T-003 re-wired them.
- ORE4 town miners: never counted in game (no `ore=` in stock.log 12.11-24.11): only 87/152/189 at an ore template counted, while town and
  camp crews run the pretend 190/221 and stone mines were no template. T-008 step 2: one owner, KMM_Ore counts every mine and its workers
  and draws the town vein (`npc_mined`); this module only keeps a miner out of the porters: labour at an ore template (`KMM_Ore.ore_kind`,
  table lookup) at once, a pretend crew member seen at a mine within 0.5 h (`KMM_Ore.is_miner`). The `mine` step is gone.

## Signs in save/log
- logs/stock.log `TRADE porter carried …` (walked to the trader), `TRADE porter did not reach …`, `U3 starve/restore`; probe
  `carrier_api` fails when porters were ordered 4+ times and none arrived; a porter NPC with an item in the inventory (kmod.py).
- Past lines: stock.log and debug.log `[KMM_Town]`.

## Duplicates
- Stream town gives residents schedule packages (work, bar, sleep) and shops; this module only moves goods. Vanilla trade runs in parallel.
