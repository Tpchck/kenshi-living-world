---
name: Ore
kind: runtime
pillar: P1
status: deleted-planned-back
switch: "planned: rules/features.json key ore (T-003)"
files:
  - "git show a4f55e1^:build/KMM_Ore/scripts/init/kmm_ore.lua"
  - "git show a4f55e1^:build/KMM_Ore/scripts/ore_config.lua"
  - "git show a4f55e1^:build/KMM_Ore/scripts/ore_templates.lua"
  - "git show a4f55e1^:build/KMM_Ore/_dev/gen_ore_templates.py"

depends_on: ["KMM_Conductor", "KMM_Gov"]
last_verified: 2026-11-23
---
# Ore

Source: parent of a4f55e1 (v3, moved to disabled, then deleted). Engine side: docs/engine/items-trade-dialogue-saves.md (mining).

## Purpose
- Ore nodes of the player are part of the vein of the region: NPC and player draw the same finite vein; yield falls as the vein is mined out.

## How it works
- Counts player work: action -> target (`subject`, `currentSubTarget`) -> building -> ore template; work hours drain the node reserve R.
  Automatic drills of the player (templates marked `auto`, scan with `getObjectsWithinSphere`); player order on an ore node
  (`PlayerInterface::newPlayerTaskSelectedCharacters`, task type learned as LEARN).
- Output: `_resourceMiningLevel = base * max(floor, (R/R0)^k) * region vein`; `base` = vanilla level at first contact; the engine recomputes the field at
  load or build, so a foreign value becomes the new base (ORE4: lever confirmed by exe analysis, getter reads the field, operate multiplies by it).
- Player work times `player_to_world` is drawn from the nearest vein through `KMM_Conductor.player_mined` (cut in a4f55e1 with params ore.*).
- Start: only function declarations and one `GameWorld::charsUpdate` handler at load (v1 hooked `ProductionBuilding::_NV_operate` at load and crashed the
  game).

## State and switches
- Node state in conductor `S.ore_nodes` (plus fallback file logs/ore_nodes_<world>.tsv). Planned switch with T-003.

## Known defects and their root cause
- `nodes=0 machines_seen=0` in every session (ore.log `CHAIN not_production=26 task_other=354 ...`): the scan finds no node. Probable root: the building class
  filter (production machine vs storage) is wrong, the same root as RelicRace containers (T-001 H); to be proven with one probe before return (T-003).
- Conductor ore model and ore campaigns were cut in a4f55e1 (player_mined, town_mined, base_ore, ore_claim, ore tax campaign, raid motive); return needs them
  back or a rewrite on vanilla mining.

## Signs in save/log
- Planned: logs/ore.log `active`, `NEW`, `MINE`, `AUTO`, `ORDER/LEARN`, `CHAIN` with nodes > 0, `DEPLETED`; save: node reserves.

## Duplicates
- Vanilla mining and the ore economy of third-party mods (Sensible, Better Storage) run the same loop; the vein model decides how much, vanilla `operate`
  executes.
