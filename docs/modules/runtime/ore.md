---
name: Ore
kind: runtime
pillar: P1
status: written (T-003)
switch: "rules/features.json runtime_off: ore"
files:
  - "build/KMM_Ore/scripts/init/kmm_ore.lua"
  - "build/KMM_Ore/scripts/ore_config.lua"
  - "build/KMM_Ore/scripts/ore_templates.lua (build/KMM_Ore/_dev/gen_ore_templates.py)"
  - "build/KMM_Conductor/scripts/init/KMM_Conductor_World.lua (PLAYER_MINED, TOWN_MINED, ore_claim, BASE_ORE, ore_motive)"
  - "build/KMM_Conductor/scripts/init/KMM_Conductor_Sync.lua (tax_try)"
  - "rules/conductor_params.json params.ore"
  - "build/KMM_Ore/_dev/test_ore.py, test_ore_world.py"

depends_on: ["KMM_Conductor", "KMM_Gov"]
last_verified: 2026-11-23
---
# Ore

Returned in T-003 from the parent of a4f55e1 (v3, moved to disabled, then deleted). Engine side: docs/engine/items-trade-dialogue-saves.md (mining).

## Purpose
- Ore nodes of the player are part of the vein of the region: NPC and player draw the same finite vein; yield falls as the vein is mined out.

## How it works
- Counts player work from its engine work/order Tasker (`Character:getOrdersReciever().orders/jobs/permajobs`), not only the active movement action;
  target (`subject`, `currentSubTarget`) -> building -> ore template; work hours drain the node reserve R.
  Automatic drills of the player (templates marked `auto`, scan with `getObjectsWithinSphere`); player order on an ore node
  (`PlayerInterface::newPlayerTaskSelectedCharacters`, task type learned as LEARN).
- Output: `_resourceMiningLevel = base * max(floor, (R/R0)^k) * region vein`; `base` = vanilla level at first contact; the engine recomputes the field at
  load or build, so a foreign value becomes the new base (ORE4: lever confirmed by exe analysis, getter reads the field, operate multiplies by it).
- Player work times `player_to_world` is drawn from the nearest vein through `KMM_Conductor.player_mined` (cut in a4f55e1 with params ore.*).
- Start: only function declarations and one `GameWorld::charsUpdate` handler at load (v1 hooked `ProductionBuilding::_NV_operate` at load and crashed the
  game).

## State and switches
- Node state in conductor `S.ore_nodes` (plus fallback file logs/ore_nodes_<world>.tsv). Switch `runtime_off: ore` (KMM_Gov).

## Known defects and their root cause
- `nodes=0 machines_seen=0` (17.11, every CHAIN line): the chain stopped at the target building. `target_building` took the first field
  (`subject`, then `currentSubTarget`) that held any building, and a target that was not a ProductionBuilding was dropped without a line
  (`CHAIN not_production=26` on OPERATE_MACHINERY 87, no SKIP, no NEW). T-003: the field whose building is a ProductionBuilding wins; an ore
  template without one still counts the work against the vein (no level write, `NOPB` once per template); any other non-production target is
  named once (`SKIP target <tpl> (<name>) task= field= class=`). The building class of the mined node is read from that line in the next
  session. getProductionBuilding itself works in game (U3 `starve` lines, 81 in stock.log).
- `nodes=0 machines_seen=0` (24.11, new game) was wrongly attributed to missing mine data. `getCurrentAction()` returns the active Tasker,
  which can be a movement task (31/29); the mining job and its target are on the separate `OrdersReceiver.orders/jobs/permajobs` Taskers.
  T-008 now searches those task lists, prefers a matching ore building across target handles, reports the discovered
  `LINK worker=... action=... task=... source=... field=... node=... class=... building_class=...`, and counts loaded mine targets in `machines_seen`.
  The first in-game link still needs confirmation. Foreign-task target inspection remains bounded
  per character/time (`diag_char_s`); a foreign task targeting an ore node is reported once as `SKIP task=`.
- 18.11: the module stood in runtime_off (probe `ore_module ... ready=false polls=0`), so no CHAIN lines that day.
- Conductor ore model and ore campaigns (player_mined, town_mined, base_ore, ore_claim, ore tax campaign, raid motive, mine worth in Nemesis and
  Traces, params ore.claim/raid/tax/worth) are back from a4f55e1^; KMM_Town ORE4 miners draw the town vein through `town_mined` again.

## Signs in save/log
- logs/ore.log `active`, `NEW`, `MINE`, `AUTO`, `ORDER/LEARN`, `CHAIN` with nodes > 0, `NOPB`, `SKIP target`, `DEPLETED`; debug.log
  `tax sent`; probes `ore_nodes`, `ore_module`; save: node reserves `S.ore_nodes`.

## Duplicates
- Vanilla mining and the ore economy of third-party mods (Sensible, Better Storage) run the same loop; the vein model decides how much, vanilla `operate`
  executes.
