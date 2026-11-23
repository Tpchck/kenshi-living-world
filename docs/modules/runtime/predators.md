---
name: Predators
kind: runtime
pillar: P2
status: deleted-planned-back
switch: "planned: rules/features.json key predators (T-003)"
files:
  - "git show 44459e8^:build/KMM_Conductor/scripts/init/KMM_Predators.lua"
  - "git show 44459e8^:build/KMM_Conductor/_dev/_retired/test_predators.py"

depends_on: ["KMM_Conductor", "KMM_Traces", "KMM_Herds"]
last_verified: 2026-11-23
---
# Predators

Source: parent of 44459e8 (1070 lines, no-op since 16.11, deleted 17.11).

## Purpose
- Roads with caravans and the player's route attract bandits: a "nest" ambush appears on the hot section, caravans lose cargo, the host town sends a cleaning
  patrol.

## How it works
- Hot section = caravans in transit plus the player's road memory; a nest of bandits hostile to the owner of the nearest town; `C.road_lost`, `C.loot_add`.
  Near the player: ambush through `KMM_Traces.request` (tier by nest strength); the patrol clears it after `patrol_days`. Y4: the ambush holds the section for
  `hold_h`
  hours through `Blackboard:addSquadJob`, then a vanilla package.
- R4 (smell): fights and wrecked caravans near the player called `ZoneSmell:addSmell(blood or corpse message, key, point)` so that vanilla predators come by
  `HUNTING_BLOODSMELL`.
  Soul echo (S1) used the same call.
- State `S.ext.predators` (under 4 KB), left in old saves.

## State and switches
- Whole module was a no-op by `RETIRED = true`. Planned switch with T-003. `addSmell` is forbidden (project rules).

## Known defects and their root cause
- Crash 0xC0000005 in `ZoneSmell::periodicUpdate` after our `addSmell` (16.11). Exact cause inside the zone not found; the call `addSmell` itself is the
  trigger (project rules: never use it).
  Return without smell: use vanilla bloodsmell spawns and bandit biome weights (stream behavior, T-003 part 2 item 3) and the ambush part only.
- Bandit spawn in Lua is unavailable (`_spawnASquad`): the ambush used own spawn near the player only.

## Signs in save/log
- Past: logs/predators.log (`predators: retired (2026-11-16)`). Planned: nest and patrol squads persistent, seen away from the player.

## Duplicates
- Vanilla manhunter patrols, slave hunters, cannibal patrols, LOOTING and reavers in biome `homeless spawns` run the same loop by data (T-003 part 2 item 3
  raises their weight).
