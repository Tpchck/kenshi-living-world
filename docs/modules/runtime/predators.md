---
name: Predators
kind: runtime
pillar: P2
status: written (T-003)
switch: "rules/features.json runtime_off: predators"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Predators.lua"
  - "build/KMM_Conductor/_dev/test_predators.py, test_y4_ambush.py, test_s1_soul.py"

depends_on: ["KMM_Conductor", "KMM_Traces"]
last_verified: 2026-11-23
---
# Predators

Returned in T-003 from the parent of 44459e8 (no-op since 16.11, deleted 17.11), without the smell.

## Purpose
- Roads with caravans and the player's route attract bandits: a "nest" ambush appears on the hot section, caravans lose cargo, the host town sends a cleaning
  patrol.

## How it works
- Hot section = caravans in transit plus the player's road memory; a nest of bandits hostile to the owner of the nearest town; `C.road_lost`, `C.loot_add`.
  Near the player: ambush through `KMM_Traces.request` (tier by nest strength); the patrol clears it after `patrol_days`. Y4: the ambush holds the section for
  `hold_h`
  hours. Review 2 R7: the hold is a vanilla lever that works in game, `replaceAIPackage` with the own package `2-KMM_Behavior.mod`
  "KMM hold the road" (stream behavior `hold_road`: the vanilla looting patrol with the leader goal Hold position); at the end the package of
  the spawn comes back. Review 3 S3: no current package at the hold -> `skip (no current package)` (addOrder fallback); the release never
  falls back to "current" in package mode (that is the hold package); a package row not loaded at the end is kept while
  `KMM_Traces.persistent` still has the squad (`hold release … kept until found`), dropped when Traces says dead or lost.
  `Blackboard:addSquadJob` stays only behind params `squadjob = true` (never ran in game). R1: a hold row keeps the
  squad template sid, a platoon with the same reused key and another template is never touched. Crash locks go through `KMM_Gov.probe_call`.
- T-003: every squad it orders is persistent (`persist = true`). The ambush goes after the weakest loaded NPC squad near the nest (`KMM_Traces.prey`,
  vanilla "Assault target squad"); with none it holds the road (Y4). The patrol keeps its template package plus the engine patrol order.
- The smell (R4) is gone: no `ZoneSmell` call at all. Soul echo (S1) counts deaths from the conductor deed bus; its squads are persistent.
- State `S.ext.predators` (under 4 KB), left in old saves.

## State and switches
- `RETIRED` removed; switch `runtime_off: predators` (KMM_Gov). `addSmell` is forbidden (CONTRIBUTING.md section 3) and not called. Probe `ambush_squadjob`.

## Known defects and their root cause
- Crash 0xC0000005 in `ZoneSmell::periodicUpdate` after our `addSmell` (16.11). Exact cause inside the zone not found; the call `addSmell` itself is the
  trigger (never use it, CONTRIBUTING.md section 3).
  Return without smell: use vanilla bloodsmell spawns and bandit biome weights (stream behavior, T-003 part 2 item 3) and the ambush part only.
- Bandit spawn in Lua is unavailable (`_spawnASquad`): the ambush used own spawn near the player only.

## Signs in save/log
- logs/predators.log: `ambush … goes after`, `hold (package 2-KMM_Behavior.mod) registered`, `hold ok|drift|FAIL`, `squadjob release`, `soul echo: death`, `soul echo spawned`; debug.log `native ext:predator_…`.

## Duplicates
- Vanilla manhunter patrols, slave hunters, cannibal patrols, LOOTING and reavers in biome `homeless spawns` run the same loop by data (T-003 part 2 item 3
  raises their weight).

## Far road_lost leaves a wreck (exit wave 3)
A far raid also queues a Traces `waylay` request (log `acted waylay`; stats `waylay_queued`, `waylay_rejected`); the cargo number path stays.
