---
name: Herds
kind: runtime
pillar: P2
status: deleted-planned-back
switch: "planned: rules/features.json key herds (T-003)"
files:
  - "git show a4f55e1^:build/KMM_Conductor/scripts/init/KMM_Herds.lua"
  - "git show a4f55e1^:build/KMM_Conductor/herds.json"
  - "git show a4f55e1^:tools/conductor/gen_herds.py"

depends_on: ["KMM_Conductor", "KMM_Traces", "KMM_Stock"]
last_verified: 2026-11-23
---
# Herds

Source: parent of a4f55e1 (321 lines).

## Purpose
- Herds migrate through four points per cycle of about 30 game days; predators follow, then hunters. Where a herd passed, meat and hides get cheaper.

## How it works
- Far world: `KMM_Conductor.state().ext.herds` (1 to 2 KB). Near the route: herd, stragglers or hunters appear via `KMM_Traces.request` (at most 3 live
  groups).
- Where a herd or hunters passed, shelves food / lux of the town rise (`S.stock.towns[..].q`); events `herd_move`, `herd_pred`, `herd_hunt` go to chronicle.
- Limitation: `Traces.request` targets a town (faction of the nearest town), not a point; a herd appears from the right side and walks by patrol AI.
- Predators after the herd: only a message (`herd_pred`); no spawn of packs (Predators cut 16.11).

## State and switches
- `S.ext.herds`. Data build/KMM_Conductor/herds.json (1637 lines, cut in a4f55e1). Planned switch with T-003.

## Known defects and their root cause
- No bug recorded. Concept P2 asks Herds and Predators to hunt any weak squad, not only the player; herds as own spawn have no vanilla migration route.
- Persistent squads only (concept rule 2): the old herd spawn through Traces was near-player only.

## Signs in save/log
- Planned: logs/herds.log `[KMM_Herds]`; hunter squads on roads, price drop of food in a town near a passed herd (stock.log).

## Duplicates
- Biome spawns of animal mods (Symbiosis, Lvely Gutter) and vanilla predators do the ambient part; stream relics `rival_danger` and stream behavior share the
  danger load.
