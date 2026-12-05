---
id: T-007
status: installed 2026-11-26 12:39 (main 0055824), signs pending (docs/state.md)
block: playtest 24.11 "C: fewer fights inside towns, guards a bit stronger"
decision: docs/decisions/0004 (P5), 0005 (new game), 0001; concept rules 1, 2, 4
install: after review, with a second review of the runtime part
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-007. Quiet towns: pressure at the walls, order inside

## Goal
Hostile squads our modules order stop outside the walls and press there; inside the walls a fight starts only by a
breakthrough. Foreign visitors in civilised towns are not stronger than the guards; town neighbours do not turn enemies;
guards are a little stronger. First a measure, because no log line today tells a fight inside the walls.

## Facts from the review check (24.11)
- Logs 14-24.11: fights near towns are mostly UC against neighbours (Heng, Heft, Rogue) and Tech Hunters against UC;
  no cannibals or slavers inside towns; the Outlaws racket happens almost only in hideouts. Brawl lines exist only for
  14-16.11; `near <place>` is the nearest place, not "inside the walls".
- Traces war columns (KMM_Traces.lua:847-851, 1017-1028) spawn near the player with targetTown = the enemy's nearest
  town and package 14545 "travel to target town": they walk into the centre. Siege besiegers (KMM_Siege.lua:385-415)
  do the same through T.request tag siege_* -> travel (KMM_Traces.lua:626, 1062, 1078-1079).
- Moving a squad to an arbitrary point is not confirmed in game: addOrder MOVE/HOLD (KMM_Predators.lua:98-110,
  kmm_town.lua:473) has no success line; "KMM hold the road" (2-KMM_Behavior.mod) has no `hold ok` line yet.
- KenshiLua binds `TownBase:getPositionOutsideTownGates(dist) -> Vector3`, `hasGates()`, `getNearestGate(to)`,
  `getRadius()` (KenshiLua docs B:15542-15568); never called in this repo; meaning of dist, the result for a town without
  gates and for an unloaded town are unknown [?]. town_of() already returns a TownBase (KMM_Traces.lua:433-439).
- Vanilla 5201 / 2672 patrol around the spawn point (signal 6, unloaded func 2). 14544 "Military Assault Town" has no gate
  goal (attack, protect, "run around town"): not used here.
- Outlaws racket: pkg_racket 5504 "Patrol map: Raiders" = signal 17 hang out at bar, inherits 3949 with "attack enemies and
  neutrals" (TaskType 21); the job sets to_fid = racket town -> targetTown (KMM_Outlaws.lua:50, 826-836, 955-956).
- Co-resident floor works (KMM_Conductor_Sync.lua:446-452, 523, test _dev/test_campaign.py:136-141). Gaps: cohab
  (tools/conductor/gen_conductor.py:535-553) counts only the owner and `is trader` squads with relations >= 0 both ways:
  Nomads 0 pairs, HN 2, Mercenary Guild 1, bar regulars not counted; vanilla drift merged by rs_sync (:479-487) is not
  re-floored until the pair is written; data seed jitter (tools/streams/behavior.py:346-358, world_seed jitter 8) turns 0
  into -1..-8 for neighbours.
- Strength: `_shared.rival_tier` (tools/streams/_shared.py:38) reads only CHARACTER `combat stats`, which the engine
  ignores when a STATS record is set (fcs.def:110; 9 of 17 vanilla guards use STATS). living._level (living.py:273) reads
  STATS first; living._boss_tier (:362) adds gear tier and gang size.
- Guards: atlas is_guard by AI package regex (atlas.py:122-125, rules/streams/atlas.json:74-76). World seed
  (economy.py:249-267) can cut a guard entry from 2 to 1. elite personal_guard raises `combat stats` only (elite.py:172-180),
  so STATS guards get nothing.

## Steps (one commit each; second review on steps 2-3 and 5)
1. Measure. Deeds (fight/KO/kill lines) and the conductor brawl line get `in_town <town>` when both sides are within the
   town radius of a town in town_info (radius from conductor data or getRadius() under probe). session_report section
   "fights inside the walls": count per faction pair and per town. Do this first and keep it.
2. Columns and besiegers at the walls. One helper in KMM_Traces: `gate_point(town, from_x, from_z)`:
   `hasGates()` then `getPositionOutsideTownGates(d)` under probe_call (probe "town_gate", one line
   `gate <town> ok d=<dist to centre>` or `gate <town> FAIL <why>`), else the point on getRadius() (+ 300) on the line
   from the town centre to the attacker. Column and siege besieger jobs spawn unseen near that point (existing pick_unseen
   rules, ring 300-900 around it) with package 5201 (patrol around the spawn point) and no targetTown. Siege defenders
   stay as now. If the town is far (unloaded), use the radius point. Persist as today (T-003 rule 2).
3. Outlaws racket outside. The racket job has no to_fid/targetTown; spawn unseen 1500-2500 from the town centre near
   the road to the gang's lair (or the gate point side toward the lair); package 5201 instead of 5504 (pkg_racket in
   M.DEF and rules/conductor_params.json outlaws). The leader keeps his engine bounty.
4. Bars and streets. From rivals.wanderers (tools/streams/fix.py:1230-1290, rules/streams/fix.json:727-780) remove strong
   solos (Wandering Wanted Man, ILA-M skeleton, Samurai with Horse, Leviathan Hunter) and "aggressive" templates; they keep
   their own wandering packages. Build check `visitor_strength`: a foreign-faction squad in the bar or roaming lists of a
   civilised town (pa_zone civilized_factions, town types 1-3, 5-7) has strength <= the strength of that town's guard
   squads; strength = size x level (living._level moved to _shared, STATS first) x gear factor (arms tier from T-006 step 1);
   the town's own faction and its allies are not counted. A violation fails the build with the list.
5. Neighbours. cohab in gen_conductor: add factions of the town's bar squads and roaming residents when relations are
   >= 0 both ways, and Nomads by the same rule; behavior.py seed jitter keeps 0 at >= 0 for cohab pairs; Conductor
   re-floors cohab pairs once per game day through the same rs_write (log `cohab floor N pairs`).
6. Guards. is_guard in _shared (T-006 step 2 moves it). economy.py world seed: a guard resident entry is not lowered
   (check after both rng draws so the draw sequence stays as it is). Guard squads of big towns (types 2/5/6/7) of
   civilised factions: clone the STATS record (or the CHARACTER where combat stats are used) with combat x1.12 (rules,
   range 1.10-1.15), swap per squad as elite.py:198-206 does; no added members (town load, atlas.json:84, 106).

## Out of scope
Elite gate guards (block E), more and bigger sieges (F), runtime spawn gear caps (D).

## Files
build/KMM_Conductor/scripts/init/KMM_Traces.lua, KMM_Siege.lua, KMM_Outlaws.lua, KMM_Conductor_Sync.lua, KMM_Deeds* (in_town
mark), tools/session_report.py, tools/conductor/gen_conductor.py, tools/streams/{behavior,economy,atlas,fix,_shared}.py,
rules/streams/{fix,atlas}.json, rules/conductor_params.json, docs/engine/world.md (tags of the gate calls after the probe),
docs/modules/runtime/{traces,siege,outlaws}.md, docs/modules/data/stream-{town,atlas,behavior}.md.

## Acceptance
- verify_all green; visitor_strength and the cohab test fail on planted violations.
- New game: debug.log `gate <town> ok d=...` (or FAIL with the radius fallback); column/besieger squads seen patrolling with
  distance to centre > town radius; session_report "fights inside the walls" by pair (first session = base, later sessions
  lower); `cohab floor N pairs`; save (kmod.py): racket gangs outside town radius, guard squads with the cloned STATS.

## Progress
- Step 1 done (5094f80): `in_town <town>` on brawl and deed lines (walls radius params.walls_r 1500, until getRadius() answers), session_report section "fights inside the walls".
- Step 2 done (a0f8a5d): `NAT.gate_point` in KMM_Traces (probe "town_gate"), columns and besiegers patrol at the walls with 5201; the storm still walks in.
- Step 3 done (80b9bf8): racket gang spawns in a ring 1500-2500 from the town toward the lair, 5201 instead of 5504, no targetTown.
- Step 5 done (26b9d7e): wide neighbour rule for the generator and the seed jitter (cohab 155 -> 563 pairs, list refreshed only), daily `cohab floor N pairs`, test tools/test/test_cohab.py.
- Steps 4 and 6 pending (T-006 step 2).
- To read after a new game: debug.log `gate <town> ok d=...` or `FAIL ...; radius point`; `brawl: ... in_town`; `cohab floor N pairs`; save: racket gangs outside the radius.
