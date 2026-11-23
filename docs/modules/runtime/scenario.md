---
name: Scenario
kind: runtime
pillar: P1
status: deleted-planned-back
switch: "planned: only what serves a pillar, or not at all (T-003); none today"
files:
  - "git show 44459e8^:build/KMM_Conductor/scripts/init/KMM_Scenario.lua"
  - "git show 44459e8^:build/KMM_Conductor/_dev/test_scenario.py"
  - "scenario_*.bat (deleted in 44459e8)"

depends_on: ["KMM_Conductor", "KMM_Traces", "KMM_RecruitRace", "KMM_Nemesis", "KMM_Outlaws", "KMM_Stock"]
last_verified: 2026-11-23
---
# Scenario

Source: parent of 44459e8 (670 lines, test harness Z1).

## Purpose
- A test harness, not a mechanic: scenarios for the first game session (new game, 30 to 60 min): probe, bar, rival, hunter, famine, raid.
- It gave nothing to the player; T-003 says to read its header, keep only what serves a pillar and report what it does.

## How it works
- Inert without the file state/scenario.txt (written by scenario_<name>.bat). One scenario per world (mark `S.ext.scenario.done[name]`).
- Steps wait for their condition and only push existing module paths: `KMM_Traces.tgm`, `KMM_RecruitRace.pick/start`, `C.camp().try`, `C.coresync`,
  `KMM_Nemesis._N.make`, `KMM_Outlaws._M/_tick`, `KMM_Stock.take`, `C._act raid_base`. Log: logs/scenario.log `ok|FAIL|skip <scenario>.<step>`.
- Scenario `probe` fired one campaign through `C.camp().try` (probe of `triggerCampaign`); `bar` topped the player's money up to `bar_money` 6000.

## State and switches
- Planned: none, or an offline-only check. the project rules forbid test starts for the owner and the game is never started by tooling.

## Known defects and their root cause
- No defect recorded. The project rule "no test starts" conflicts with the harness, so its return in game form contradicts the course.

## Signs in save/log
- Past: logs/scenario.log. Planned: none.

## Duplicates
- KMM_Probe checks engine calls at session start; offline tests (tools/test, build/KMM_Conductor/_dev) cover the rest.
