---
name: Traces
kind: runtime
pillar: P1
status: on
switch: "rules/features.json runtime_off \"traces\"; features.json key traces -> params.traces.enabled"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Traces.lua"
  - "build/KMM_Conductor/traces.json"
  - "tools/streams/traces.py"

depends_on: ["KMM_Conductor", "KMM_Gov", "KMM_Nemesis"]
last_verified: 2026-11-23
---
# Traces

## Purpose
- Events of the world model become visible near the player: refugees from a fallen or starving town, military columns, wrecked caravans with
  bodies on the road, reinforced garrisons, squads in the wealth tier of their faction.
- First game hour: a few traces from the seed state of the world, kept away from town gates.
- Hunters of a player-rival (tag `nemesis`, bounty hunters) arrive as engine squads.

## How it works
- T-003 review 2: `KMM_Traces.prey` (the weak NPC squad a hunter goes after) skips animals (`Character:isAnimal`) and squads not
  hostile to the hunter faction (conductor rel < 0 or engine `isEnemy`). R6: `base_raid` is only the fallback of the vanilla
  campaign (`base_try`: the ore raid goes to the mine as a FACTION_CAMPAIGN); its two squads are persistent in the module pool
  (`ext:base_raid`), pool full -> no raid (`base_raid … dropped at spawn`).
- Other modules call `KMM_Traces.request{...}` (Siege, RelicRace, Outlaws, Nemesis; Veterans and Fates in the planned return). Traces picks a squad
  template by faction and tier T0..T3 from traces.json (stream traces), spawns with `RootObjectFactory:createRandomSquad` out of sight
  (`spawn_min` 1800 .. `spawn_max` 3200 units), renames leaders (`Character:setName`), gives a vanilla AI package (`replaceAIPackage`) and makes
  the squad persistent (`setPersistentSquad`) so it lives on after the player leaves.
- TGM prices: writes price multipliers to nearby traders (markers `TGM probe OK`, `TGM write FAIL`).
- PACE: when the player squad is down, hostile encounters wait (`PACE: player squad down`).
- Queue limits (rules/conductor_params.json params.traces): `max_per_day` 8, `max_queue` 12, `min_gap_seconds` 75, radius 70000.

## State and switches
- Runtime state is per session (queue, cooldowns); persistent squads live in the game save. Switch: `runtime_off` entry `traces`.
- Each function disables itself on first error until restart; `herald off until restart` if no liveness character.

## Known defects and their root cause
- Concept rule 2 (no spawn that exists only for the player): squads are made persistent in the spawn path (4 `setPersistentSquad` calls);
  traces that die at once on purpose (wrecked caravan) are the only non-persistent ones.
- Hunt of the player spawned although the faction already walked on the player by a vanilla campaign: fixed in d6999f6 / 9d47cca (T-001 H):
  tag `nemesis` and bounty hunters are not spawned when a vanilla campaign already targets the player.
- Template clones do not inherit the "NPC alive" world state of their source (by design, see stream traces).

## Signs in save/log
- `[KMM_Traces]` lines in debug.log (`TGM probe OK`, `base raid repelled`); session_report markers "trace cancelled", "herald ok=".
- kmod.py: squads named by the model in the zone with the player, `_persistentSquad` set.

## Duplicates
- Biome spawns of mods and Faction Caravans run the same "squads in the world" loop; Traces is only for model events, not for ambient traffic.
- Veterans: stream traces also writes `factions[fid].veteran` templates and bar squads "KMM <faction> Veterans" (data owner of the bar rows).
