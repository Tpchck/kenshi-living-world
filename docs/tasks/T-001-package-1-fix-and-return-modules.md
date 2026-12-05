---
id: T-001
status: installed 2026-11-23 01:03 (d6999f6 + review fixes); acceptance signs pending
decision: docs/decisions/0001-fix-modules-do-not-disable.md
install: only after review of the commit
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-001. Package 1: fix runtime modules at the cause and bring back the ones switched off

## Goal
Fix the root causes found in the 22.11 playtest logs and switch the 10 modules in `rules/features.json`
`runtime_off` back on. One install, each item behind its own switch.

## Items (all done in d6999f6 + 9d47cca)
- A. KO hold: `canGetUpWakeUp` hook in KMM_Native 2.7.0 (`ko_hold`/`ko_release`/`ko_stats`, SRW lock, pointer compare
  only), Lua side in KMM_Self (`via=native|timer|lua`), fallback `MedicalSystem:knockoutForceTimer`. DLL rebuilt 23.11 00:01.
  Switch `native.ko_hook` (features.json → kmm_native.json via features.py).
- B. Tempo fatigue calibration (run 0.06/h, rest -0.25/h, GROUPED in motion counts as run or jog, share of character-hours
  above threshold), hunger drain scaled by the observed hunger scale (`hunger_scale_obs`).
- C. Tempo `HUNGER day N` line is written without `on(...)` (kmm_tempo.lua `summary()`): write it only when the part is on.
- D. KMM_Gov: `os.clock` has 1 ms resolution, the EMA sinks into subnormal numbers and prints as ~1e17; throttling reacts
  to quantisation noise. Use a high-resolution clock (KMM_Native 2.7 adds one: check), clamp below 1e-9, throttle on a
  windowed mean.
- E. KMM_Self flee: the Lua rule `flee_loss_share` 0.5 overrides the factions' data `run away ratio of squad size /
  relative to enemy` (fcs.def; rules/streams/behavior.json tiers; second source rules/glue_rules.json `weak_flee`: find
  which one the build uses and keep one). Use the faction ratio; the Lua rule only where data has none.
- F. tools/health.py looks for throttle lines in KenshiLua.log (they are in logs/debug.log); KMM_Probe `nemesis_worth`
  and `squad_template` ignore runtime_off; tools/session_report.py counts the chronicle over all time, not the session.
- G. Conductor state: open save/load (KMM_Conductor_Runtime.lua `on_serialise`/load return early under runtime_off).
  Log to logs/debug.log: `state saved N parts tag=… name=<SaveManager.name> currentGame=…` and
  `loaded via index (N parts) tag=…`. Check whether `name` lags one save behind at serialise time (17.11: quicksave was
  written as "Horus 2"); if so take the name from the save event. Offline test: round-trip a ~650 KB state through parts.
- H. `rules/features.json` `runtime_off` → `[]`: Conductor, Deeds (register affectRelations/notifyCrimeWitnessed at
  load, not from the tick), Nemesis, Outlaws, RecruitRace, Elite, Traces, Siege, RelicRace, Stock. Known: RelicRace finds
  no ruin containers (`containers=0` over 2424 buildings) — find why; Stock peak 53 ms — keep it inside the Gov frame budget.
  Where synergy data already runs the same loop (revenge campaigns, posters, Veterans bars, Elite special squads) the
  module starts the vanilla campaign or bounty instead of spawning a second copy. List these places in the report.
- I. Probe and session_report expect the markers of the returned modules again.

## Rules
- Save compatible: KC.VERSION unchanged, S.ext slots read as they are (no state in saves since 19.11: a clean start is normal).
- Line endings: keep each file's endings as in HEAD; `git diff --stat` must equal `git diff -w --stat`.
- Commit only these paths with an explicit pathspec, no amend. Body: one line per item A–I. Subject ≤ 100 chars.
- Install after the review (done 2026-11-23 01:03). Report: commit hash, `git diff -w --stat HEAD~1`, the list for H.

## Acceptance signs (first playtest after install)
- debug.log: `KO release … native=N` with N > 0; the downed NPC stays down for the window.
- tempo.log: share of character-hours above the threshold, not 1.00 every day; the hunger drain fires.
- debug.log: no Gov averages ~1e17; fewer throttle lines.
- debug.log: `state saved … name=` equal to the save folder; after a load `loaded via index`.
- session_report: a marker for every returned module, health without the "broken" marker, no crash.
