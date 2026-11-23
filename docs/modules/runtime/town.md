---
name: Town
kind: runtime
pillar: P1
status: deleted-planned-back
switch: "planned: rules/features.json key town (T-003); today none (module absent)"
files:
  - "git show a4f55e1^:build/KMM_Town/scripts/init/kmm_town.lua"
  - "git show a4f55e1^:build/KMM_Town/scripts/kmm_town_data.lua"
  - "build/KMM_Town/KMM_Town.mod (data, stays)"
  - "tools/streams/town.py"

depends_on: ["KMM_Stock", "KMM_Conductor", "stream town"]
last_verified: 2026-11-23
---
# Town

Source: parent of a4f55e1 (deleted 19.11). Data part (AI packages of residents) stayed alive as stream town.

## Purpose
- A town at work: master at a machine, crate, porter, shop or caravan; goods are seen in the crate, in the porter's inventory, then on the shop shelf.
- Hunger of a town shows in its loaded productions and farms (`PRODUCTION_STARVED`, U3).

## How it works
- Only in a loaded town near the player. Master = NPC whose action is machine work (`AUTO_LABOURING_MINES`, `OPERATE_*`); machine known to data
  gives store category and product; if `KMM_Stock.take` gives a unit the product is created in the machine crate, else in the master's inventory;
  no stock -> event `town_shortage`.
- Porter = free NPC of the town: the item moves from the crate to him; after `carry_seconds` 40 it goes to the shopkeeper or a caravan trader.
- No walk orders (reliable orders are the plugin's task); visibility is the item lying in the crate, with the porter, in the shop.
- U3: vanilla `PRODUCTION_STARVED` by the Stock shelf, smooth, with rollback on abundance.

## State and switches
- No save of its own: counters in conductor slot `S.town[sid].vis`. Planned switch with T-003; guard per function.

## Known defects and their root cause
- Heap corruption 17.11 23:49: `addItem(item, 1, false, true)` destroyed the item when a stall was full; the code then tried the next stall with the destroyed
  item ("Item already has destroy reason" x4 in kenshi_info.log). Fixed in 80958e1: add without destroy on failure, refused item goes back with drop on
  failure;
  a relic is equipped only after `addItem` succeeded. Keep this fix on return.
- 16.11 review: "log says delivered, nobody carries": porters must be visible NPC carrying items (T-003 acceptance).
- Removed with its Stock intake (made, vis_made, take, add, workshop, put_item, pick_item exports) in a4f55e1; they must be re-wired.

## Signs in save/log
- Planned: logs/stock.log `U3 ...` markers, session_report marker for porters, a porter NPC with an item in the inventory (kmod.py).
- Past lines: stock.log and debug.log `[KMM_Town]`.

## Duplicates
- Stream town gives residents schedule packages (work, bar, sleep) and shops; this module only moves goods. Vanilla trade runs in parallel.
