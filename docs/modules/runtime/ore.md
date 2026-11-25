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
  - "build/KMM_Conductor/scripts/init/KMM_Conductor_World.lua (PLAYER_MINED, TOWN_MINED, NPC_MINED, ore_claim, BASE_ORE, ore_motive)"
  - "build/KMM_Conductor/scripts/init/KMM_Conductor_Sync.lua (tax_try)"
  - "rules/conductor_params.json params.ore"
  - "build/KMM_Ore/_dev/test_ore.py, test_ore_world.py"

depends_on: ["KMM_Conductor", "KMM_Gov"]
last_verified: 2026-11-25
---
# Ore

Returned in T-003 from the parent of a4f55e1 (v3, moved to disabled, then deleted). Engine side: docs/engine/items-trade-dialogue-saves.md (mining).

## Purpose
- Every loaded mine (town iron mine, slave-camp stone mine, natural node, the player's drill) is a node of the vein of its region: NPC and player
  draw the same finite vein; yield falls as the vein is mined out.

## How it works (T-008 step 2: one owner of the mine loop)
- Registry: a scan around the player's characters (`getObjectsWithinSphere`, 1500 buildings, every second scan half the radius, chunks of 60)
  enters every ore or stone template of any owner (ore_templates.lua: world resource mining 1 IRON, 2 STONE, 3 COPPER) by its building handle
  string; a mine found through a worker enters too. `machines_seen` = loaded mines in the registry.
- Workers of a mine, three sources on one per-worker clock (hours since he was last seen at the same mine; first sight 0), so two sources never
  count one man twice:
  1. the mine itself: `UseableStuff.currentOperators` (std::set<hand>) and `getOccupant()`; output growth (`getCurrentProductionQuantity` +
     `productionItem.amount`) with nobody named = one worker-equivalent;
  2. tasks: loaded NPCs near a registered mine (KMM_Gov snapshot, `npc_radius` 800) whose current action is labour 87/152/189 or the pretend
     190/221 that town and camp crews run, with the mine as `subject`/`currentSubTarget`; player characters through the action and, only while
     he walks or stands (1/29/31/62), his job Taskers (`OrdersReceiver` orders, `getPermajobCount/getPermajobData`, jobs, `tryToGetCurrentGoal`);
     the target inside `work_radius` wins over a far one;
  3. a player order on an ore node (`PlayerInterface::newPlayerTaskSelectedCharacters`) teaches its task type (LEARN).
- Hours: player and the player's powered auto drill drain the node fully, feed the nearest world vein (`player_mined`, owner claims, tax) and the
  player's ore summary (`S.base.ore`); NPC/slave hours drain a mine-class node by `npc_drain` 0.3 (a surface node by 0) and feed the nearest town
  vein (`KMM_Conductor.npc_mined` -> `TOWN_MINED`, the owner gets it in `ore_step`). Stone mines deplete locally (no conductor vein).
- Output: `_resourceMiningLevel = base * max(floor, (R/R0)^k) * region vein`, written on every registered mine with a node; `base` = vanilla level at
  first contact; the engine recomputes the field at load or build, so a foreign value becomes the new base (ORE4: lever confirmed by exe analysis,
  getter reads the field, operate multiplies by it). The label `[ore left N%]` only on nodes the player worked.
- Load: one source per poll after the player's characters (scan chunk / mine pass of 4 mines / 150 snapshot NPCs with at most 6 task reads), all
  inside `KMM_Gov.run("ore")`.
- KMM_Town keeps a miner (`KMM_Ore.is_miner`) out of its porters; its own ORE4 mine step is removed (one loop, one owner).
- Start: only function declarations and one `GameWorld::charsUpdate` handler at load (v1 hooked `ProductionBuilding::_NV_operate` at load and crashed the
  game).

## State and switches
- Node state in conductor `S.ore_nodes` (plus fallback file logs/ore_nodes_<world>.tsv). Switch `runtime_off: ore` (KMM_Gov).

## Known defects and their root cause
- `nodes=0 machines_seen=0` for two weeks (12.11-24.11) while the owner saw town and stone-camp mines worked and mined a foreign mine himself:
  only the player's characters were polled, only the player's auto drills were registered, stone mines were no template, and KMM_Town counted
  town miners only on 87/152/189 at an iron template while crews run the pretend 190/221 (no `ore=` ever in stock.log). Fixed in T-008 step 2
  (registry of all loaded mines, operators/NPC tasks/output, review 25.11 points: no `idle` exit before the job Taskers, no dormant job while
  fighting, near target wins, bound permajob accessors, one NOPB/SKIP block, registry and clocks cleared on a world change).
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
- logs/ore.log `active`, `NEW`, `MINE ... npc=`, `AUTO`, `ORDER/LEARN`, `LINK worker=<hand> who=player|npc|slave via=operators|occupant|task:<k>|
  output|<job source> ... -> node=<tpl@x,z> class= res=`, `API operators ok` / `API occupant ok` / `API output ok` (first in-game read),
  `CHAIN ... nodes=N machines_seen=M workers=W at_node= player= npc= slave= via= npc_tasks= api=operators:ok|read|nil|-,occupant:..,output:..,
  snap:ok`, `NOPB`, `SKIP target`, `DEPLETED`; debug.log `tax sent`, `operators read failed, retry ...`; probes `ore_nodes`, `ore_module`
  (status: `mines= npc= links= scans= scan_full= api=`); save: node reserves `S.ore_nodes` (field `npc` = NPC hours).
- Reading the next session: `api=operators:nil|read` with `via=task:` only = the engine set is not filled for that labour (task source carries
  it); `npc_tasks=` lists what NPCs near mines really run; `scan_full` > 0 with few mines = the sphere buffer truncates in big towns.

## Duplicates
- Vanilla mining and the ore economy of third-party mods (Sensible, Better Storage) run the same loop; the vein model decides how much, vanilla `operate`
  executes.
- KMM_Town ORE4 miners (town vein) duplicated this loop with a narrower detector; merged here in T-008 step 2.
