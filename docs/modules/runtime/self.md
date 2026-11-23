---
name: Self
kind: runtime
pillar: P2
status: on
switch: "rules/features.json runtime_off \"self\"; features.json key self -> conductor params.self (flee_loss_share, ko_native, ko_force_timer)"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Self.lua"
  - "build/KMM_Conductor/flee.json"
  - "tools/streams/behavior.py"

depends_on: ["KMM_Gov", "KMM_Native", "KMM_Probe"]
last_verified: 2026-11-23
---
# Self

## Purpose
- A squad that lost a share of its fighters runs (`Blackboard:runAway`); the weak avoid the strong (bandits flee a much better armed player).
- A broken gang (leader down, loss share over `surrender_loss_share`) drops the fight and scatters.
- A defeated man stays down long enough to tie up, search or finish him (KO window).
- P1 / P2 target (T-003 part 2): the fleeing squad runs to the nearest town, outpost or ruin to rest and meet there; not yet built.

## How it works
- Scan every `scan_seconds` 3 in `radius` 6000 around the player. Flee threshold: faction data `run away ratio` (flee.json from stream behavior,
  149 factions); Lua `flee_loss_share` 0.5 only where data has none; tier `fanatic` does not flee. Tier of the player read from worn items
  (`Inventory:getAllItems`, data/catalog.json); `weak_tier_gap` 1.5.
- KO hold: plugin hook of `MedicalSystem::canGetUpWakeUp` (KMM_Native 2.7.0, worker thread, `KMM_Native.ko_hold` / `ko_release`); fallback
  `MedicalSystem:knockoutForceTimer`. Log `KO release ... native=N via=native|timer|lua`.
- Planned shelter: after `runAway()` pick `Faction.warMgr:getNearestTown(pos)`, set `bb.targetTown`, `bb:replaceAIPackage(14545 | 16849)`.

## State and switches
- Session state (cooldown `cooldown_seconds` 60). Switch `runtime_off` entry `self`; params `ko_native`, `ko_force_timer`, `flee_loss_share`.

## Known defects and their root cause
- KO hold had no effect (`asks=0`): `canGetUpWakeUp` runs on a worker thread where KenshiLua cannot answer. Fixed in d6999f6 with the native hook;
  review fix 9d47cca: release-all frees every held knockout.
- Flee used a fixed 0.5 over the faction data: fixed in d6999f6 (T-001 E); log `flee: ... by data 0.40` / `by rule 0.50`.
- Throttled by Gov (19 lines in the 22.11 session): timer noise, fixed (D).

## Signs in save/log
- debug.log `[KMM_Self] KO release ... native=N` with N > 0; `flee: ... by data`; `fearless: squad ...`.

## Duplicates
- Stream behavior raises vanilla `run away ratio` per faction; Self executes it and decides only where data has no value. Same for rules/glue_rules.json
  `weak_flee`.
