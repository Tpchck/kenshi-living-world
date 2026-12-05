---
name: Ore
kind: runtime
pillar: P1
status: retired 2026-11-26 (T-016 step 5, playtest 26.11: no economy on real mining; the source is in git history before T-016)
switch: "rules/features.json runtime_off: ore"
files:
  - "build/KMM_Ore/scripts/init/kmm_ore.lua"
  - "build/KMM_Ore/scripts/ore_config.lua"
  - "build/KMM_Ore/scripts/ore_templates.lua (build/KMM_Ore/_dev/gen_ore_templates.py)"
  - "build/KMM_Conductor/scripts/init/KMM_Conductor_World.lua (BASE_ORE, ore_motive; PLAYER_MINED, TOWN_MINED, NPC_MINED and ore_claim removed 01.12)"
  - "rules/conductor_params.json params.ore"
  - "build/KMM_Ore/_dev/test_ore.py, test_ore_world.py"

depends_on: ["KMM_Conductor", "KMM_Gov"]
last_verified: 2026-11-25
---

> RETIRED 2026-11-26 (T-016 step 5): the module is no longer in the build and its folder is gone. This file is kept as the record of what it did and why it was dropped; the ore pressure that remains lives in the conductor model and the shops (docs/modules/runtime/conductor.md).
# Ore

Returned in T-003 from the parent of a4f55e1 (v3, moved to disabled, then deleted). Engine side: docs/engine/items-trade-dialogue-saves.md (mining).

## Purpose
- Every loaded mine (town iron mine, slave-camp stone mine, natural node, the player's drill) is a node of the vein of its region: NPC and player
  draw the same finite vein; yield falls as the vein is mined out.

## How it works (T-008 step 2: one owner of the mine loop)
- Registry: a scan around one squad member every 20 s, split into four sub-spheres (radius 1500, centres 1060 off on the diagonals, at most 400
  buildings each, one sub-sphere per scan poll, handles processed in chunks of 60; review S4: one 1500-object sphere spiked the frame) enters
  every ore or stone template of any owner (ore_templates.lua: world resource mining 1 IRON, 2 STONE, 3 COPPER) by its building handle string.
  A mine found through a worker enters too: a natural node without ProductionBuilding (the scan skips it) through a probed NPC (2 per pass,
  any position) whose action is labour on it, if it stands within `npc_radius`. CHAIN `mines=` = loaded mines in the registry, `linked=` =
  mines with a named worker in the window (operators, occupant, task, job; output growth does not count).
- Workers of a mine, three sources on one per-worker clock (hours since he was last seen at the same mine; first sight 0), so two sources never
  count one man twice:
  1. the mine itself: `UseableStuff.currentOperators` (std::set<hand>) and `getOccupant()`; output growth (`getCurrentProductionQuantity` +
     `productionItem.amount`) with nobody named = one worker-equivalent;
  2. tasks: loaded NPCs near a registered mine (KMM_Gov snapshot, `npc_radius` 800, grid of 800 cells) whose current action is labour 87/152/189 or the pretend
     190/221 that town and camp crews run, with the mine as `subject`/`currentSubTarget`; player characters through the action and, only while
     he walks or stands (1/29/31/62), his job Taskers (`OrdersReceiver` orders, `getPermajobCount/getPermajobData`, jobs, `tryToGetCurrentGoal`);
     the target inside `work_radius` wins over a far one;
  3. a player order on an ore node (`PlayerInterface::newPlayerTaskSelectedCharacters`) teaches its task type (LEARN).
- Hours: player and the player's powered auto drill drain the node, feed the nearest world vein (`player_mined`, owner claims, tax) and the
  player's ore summary (`S.base.ore`). NPC/slave hours only say where a crew works (review S6: they lowered one mine twice, node and town vein):
  they go to the nearest town vein within `params.ore.npc_radius` (`KMM_Conductor.npc_mined` -> `TOWN_MINED`), which is their one depletion and
  reaches the mine through the region vein factor; node R stays the player's ledger. The conductor decides how much (review S3): per `ore_step` a
  vein gives its crews at most its yield `base_yield*R0*(R/R0)^k` (`KC.ore_cap`), `ore_step` returns what lies beyond the owner's need to the
  veins pro rata, and `mine_exhausted` comes from `KC.ore_exhaust_check`, called by both draws. Stone mines feed no conductor vein.
- Output: `_resourceMiningLevel = base * max(floor, (R/R0)^k) * region vein`, written (T-015 L3) only on the player's own and on unowned mines (the `label` rule below), never on a town's or a camp's mine: the write is backed by static analysis only and the names persist in the save; `base` = vanilla level at
  first contact; the engine recomputes the field at load or build, so a foreign value becomes the new base (ORE4: lever confirmed by exe analysis,
  getter reads the field, operate multiplies by it). The label `[ore left N%]` only on nodes the player worked that he owns or that have no
  owner (never renames a town's or a camp's mine).
- Load: one source per poll after the player's characters (scan sub-sphere or chunk / mine pass of 4 mines / 150 snapshot NPCs with at most 6
  task reads near mines plus 2 probes), all inside `KMM_Gov.run("ore")`.
- KMM_Town keeps a miner out of its porters: labour at an ore template (`KMM_Ore.ore_kind`, table lookup) at once, a pretend crew member seen by
  this module within 0.5 h (`KMM_Ore.is_miner`); its own ORE4 mine step is removed (one loop, one owner).
- Start: only function declarations and one `GameWorld::charsUpdate` handler at load (v1 hooked `ProductionBuilding::_NV_operate` at load and crashed the
  game).

## State and switches
- Node state in conductor `S.ore_nodes` (plus fallback file logs/ore_nodes_<world>.tsv). Switch `runtime_off: ore` (KMM_Gov).

## Known defects and their root cause
- `nodes=0 machines_seen=0` for two weeks (12.11-24.11) while the owner saw town and stone-camp mines worked and mined a foreign mine himself:
  only the player's characters were polled, only the player's auto drills were registered, stone mines were no template, and KMM_Town counted
  town miners only on 87/152/189 at an iron template while crews run the pretend 190/221 (no `ore=` ever in stock.log). Fixed in T-008 step 2
  (registry of all loaded mines, operators/NPC tasks/output, review 25.11 points: no `idle` exit before the job Taskers, no dormant job while
  fighting, near target wins, bound permajob accessors, one NOPB/SKIP block, registry and clocks cleared on a world change). Second review
  25.11: acceptance could pass with NPC sources dead (CHAIN `mines=`/`linked=`, acceptance needs an NPC LINK), unresolved NPC labour was silent
  (`NPC task=` line), crews over-drained the town vein and lowered a mine twice (vein cap and give-back, node R player-only), the scan frame grew
  6x (sub-spheres), KMM_Town took real miners as porters until sampled (ore_kind test), the order hook wrote into a global `KMM_Ore`.
- `nodes=0 machines_seen=0` (17.11, every CHAIN line): the chain stopped at the target building. `target_building` took the first field
  (`subject`, then `currentSubTarget`) that held any building, and a target that was not a ProductionBuilding was dropped without a line
  (`CHAIN not_production=26` on OPERATE_MACHINERY 87, no SKIP, no NEW). T-003: the field whose building is a ProductionBuilding wins; an ore
  template without one still counts the work against the vein (no level write, `NOPB` once per template); any other non-production target is
  named once (`SKIP target <tpl> (<name>) task= field= class=`). The building class of the mined node is read from that line in the next
  session. getProductionBuilding itself works in game (U3 `starve` lines, 81 in stock.log).
- T-015 L3: the fallback `getObjectsWithinSphere` of the scan (centre on the squad member) is under pcall; a failure is one `TASK API scan_sphere failed` line
  per session and the next poll tries again. `nodes=0` of 24.11 (v3 code, before the registry): a node was created only by a worker seen on a mine through the
  action chain; of ~3500 NPC task reads none was labour at a mine (31/29 walking, 4, 62, 26) and the player mined nothing, while the probe saw 160+ production
  buildings in the sphere; no new cause beyond the T-008 step 2 one. With the registry `mines=` counts loaded mines, `nodes=` still rises only when someone works one.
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
  `CHAIN ... nodes=N mines=M linked=L workers=W at_node= player= npc= slave= via= npc_tasks= api=operators:ok|read|nil|-,occupant:..,output:..,
  useable:..,part:ok|refused,snap:ok`, `NPC task=<k> near mine <key>: subject=<class/tpl|nil> currentSubTarget=..`, `API useable ok|nil`,
  `API part ok` / `scan sub-sphere: table centre refused`, `NOPB`, `SKIP target`, `DEPLETED`; debug.log `tax sent`,
  `operators read failed, retry ...`; probes `ore_nodes`, `ore_module` (status: `mines= npc= links= scans= scan_full= api=`); save: node
  reserves `S.ore_nodes` (field `npc` = NPC hours), conductor stats `town_mined`, `town_mined_back`.
- Acceptance (T-008): `LINK ... who=npc|slave via=operators|occupant|task:*` and a CHAIN with `api=operators:ok` or `via=task:*`, nodes > 0.
- Reading the next session: `api=operators:nil|read` with `via=task:` only = the engine set is not filled for that labour (task source carries
  it); `npc_tasks=` lists what NPCs near mines really run; `scan_full` > 0 with few mines = a sub-sphere buffer truncates in big towns; `NPC task=` names what labour points at when it is no mine.

## Duplicates
- Vanilla mining and the ore economy of third-party mods (Sensible, Better Storage) run the same loop; the vein model decides how much, vanilla `operate`
  executes.
- KMM_Town ORE4 miners (town vein) duplicated this loop with a narrower detector; merged here in T-008 step 2.
