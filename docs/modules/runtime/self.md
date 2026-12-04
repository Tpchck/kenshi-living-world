---
name: Self
kind: runtime
pillar: P2
status: written (T-003)
switch: "rules/features.json runtime_off \"self\"; features.json key self -> conductor params.self (ko_native, ko_force_timer, shelter*)"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Self.lua"
  - "build/KMM_Conductor/flee.json"
  - "tools/streams/behavior.py"

depends_on: ["KMM_Gov", "KMM_Native", "KMM_Probe", "KMM_Conductor", "stream behavior"]
last_verified: 2026-11-23
---
# Self

## Purpose
- A squad that lost a share of its fighters runs (`Blackboard:runAway`); the weak avoid the strong (bandits flee a much better armed player).
- A broken gang (leader down, loss share over `surrender_loss_share`) drops the fight and scatters.
- A defeated man stays down long enough to tie up, search or finish him (KO window).
- P1 / P2 (T-003 part 2): the fleeing squad runs to the nearest town, outpost, village or ruin to rest and meet there.

## How it works
- Scan every `scan_seconds` 3 in `radius` 6000 around the player. Flee threshold: faction data `run away ratio` (flee.json from stream behavior,
  56 factions, those with a ratio or `never`; a faction with no ratio or tier `fanatic` holds to the end; Self keeps no number of its own, the Lua rule `flee_loss_share` is no longer read). Tier of the player read from worn items
  (`Inventory:getAllItems`, data/catalog.json); `weak_tier_gap` 1.5.
- KO hold: plugin hook of `MedicalSystem::canGetUpWakeUp` (KMM_Native 2.7.1, worker thread, `KMM_Native.ko_hold` / `ko_release`); fallback
  `MedicalSystem:knockoutForceTimer`, also pulled beside the plugin hold when `knockoutTimer` is shorter than the window (T-008). Log `KO hold ... via=native+timer timer=<before>-><after>`;
  `KO release ... native=N via=native|native-idle|native?|timer|lua [+timer] hook_calls=C hook_miss=M near=D` (`-` when the DLL lacks the field;
  `native-idle`: the plugin answered 0 times; `native?`: no number from the plugin).
- Shelter (T-003): `shelter_delay_s` 8 after a runAway (flee, avoid, faction_avoid; not surrender) the squad, found again by its platoon key
  in a later scan, gets a town. Review 3 B1: only squads of the shelter templates (build/KMM_Conductor/flee.json `shelter`, written by stream
  behavior), never a persistent squad of Traces (`KMM_Traces.persistent`), a Predators hold row (`ext.pred_sq`) or a campaign squad
  (`Platoon:hasCampaign`, pcall). Town: its faction's `warMgr:getNearestTown(pos)`, else the nearest town of an owner the conductor model knows
  for this pair with `rel >= 0` and the engine does not see as an enemy (S1; a pair missing in the model gets no fallback town), the object
  through that owner's getNearestTown; `townType` outpost / town / village / ruins, within `shelter_max_dist` 12000. Then only
  `bb.targetTown = town`: the package is not replaced (a replaced package lives in the saved Blackboard and never ends). The squad's own signal
  package `KMM Retreat and refresh` (SIG_SQUAD_NOT_INTACT) walks it there by the leader goal "travel to target town slow" after Go Home Town
  and ends by itself. Lookup and targetTown write run under the shared crash lock `KMM_Gov.probe_call` (state/probe_shelter_town,
  probe_shelter_target). S5: 60-120 s later one line `shelter walk: <squad> d0 -> d1 to <town> after N s, package <name>` (first
  `shelter_walk_max` 20). N1: another world (load without restart) clears the pending and walk lists.

- `KMM_Self.classify(template, package)` gives the winner's class (the rout table) to KMM_Cut.

## State and switches
- Session state (cooldown `cooldown_seconds` 60, pending shelters by platoon key). Switch `runtime_off` entry `self`; params `ko_native`,
  `ko_force_timer`, `shelter` (false = off), `shelter_delay_s`, `shelter_max_dist`, `shelter_log_max`, `shelter_walk_s`, `shelter_walk_max`.

## Known defects and their root cause
- KO hold had no effect (`asks=0`): `canGetUpWakeUp` runs on a worker thread where KenshiLua cannot answer. Fixed in d6999f6 with the native hook;
  review fix 9d47cca: release-all frees every held knockout.
- Flee used a fixed 0.5 over the faction data: fixed in d6999f6 (T-001 E); log `flee: ... by data 0.40` / `by rule 0.50`.
- N5 (playtest 01.12): flee by the data ratio is the engine's own trigger (faction "run away ratio of squad size"); Self no longer issues runAway there, it only counts `flee_read` and queues the shelter and regroup. Sign: `flee: ... by data` lines with no runAway call; `flee_read` in the stats. Unproven: that the engine flees at that same loss (inferred from the data, not observed). Factions with no ratio hold (the rule fallback is gone; sign: no `flee: ... by rule` line). Avoid, faction_avoid and surrender still issue runAway.
- Throttled by Gov (19 lines in the 22.11 session): timer noise, fixed (D).
- Shelter in game [?]: getNearestTown, townType and the targetTown write have no trace yet; probe `shelter_town` and the log line answer it.
- Review 3 B1: shelter replaced the package of any squad that fled (guards, ambushes, campaign squads) with 14545 for good; fixed: template
  filter and targetTown only. B2: `faction_avoid` called `sh_queue` above its local definition (nil global); fixed by a forward declaration,
  lua_lint rule `late_local` catches the pattern.

## Signs in save/log
- debug.log `KO hold: first canGetUpWakeUp call reached Lua (registered with workerThread)` once: the Lua override also answers worker-thread calls (reads only; load gate = flag set by ko_maint); `asks` in `KO hold` lines can now be above 0.
- debug.log `[KMM_Self] KO release ... native=N` with N > 0; `flee: ... by data`; `fearless: squad ...`.
- debug.log `shelter: <squad> -> <town> (<type>, <dist>)` / `has none (<why>)` / `failed (<step>)`; `shelter walk: … d0 -> d1 …, package …`
  (d1 < d0 = it walks); `shelter skip: <reason> (squad, template); by reason: …` at the 1st/10th/100th/1000th skip of a reason (only
  "not a shelter template" = Platoon.squadTemplate read wrong); probe `shelter_town`; save: NPC squads in towns and ruins after a retreat, their own package kept.
- KO hold, evidence still needed before any change: the `KO release` line ends with `hook_total=N` (all calls of the plugin hook since
  launch, `-` = no plugin). N = 0 while `override calls` grows = the hooked address of `canGetUpWakeUp` is never run (wrong or unused call
  site); N > 0 with `hook_calls=0` = it runs, but not during holds.

## Duplicates
- B3 (final): Self has no flee number; `flee_by_data` reads the faction ratio only, and the engine runs the flight (Self issues no second `runAway` at that threshold). What stays Self's, because the data ratio cannot say it: `surrender` (a weak faction type, leader down, `surrender_loss_share`), `avoid` (tier gap against the player, a ratio cannot see gear), shelter destination, KO window. A faction with no ratio holds to the end.
- Stream behavior raises vanilla `run away ratio` per faction; Self executes it and decides only where data has no value.
