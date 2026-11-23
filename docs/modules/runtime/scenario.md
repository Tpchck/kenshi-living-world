---
name: Scenario
kind: runtime
pillar: P1
status: not returned (T-003)
switch: "none (not in the build)"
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

## World logic it held (T-003 review of the 670 lines)
It had no mechanic of its own; every step forced a path that lives in its owner and runs there without the harness:
| step | path it forced | owner, where it runs by itself |
|---|---|---|
| probe: summary, tgm, restock | `KMM_Traces.tgm`, KMM_Stock restock, module flags | Traces and Stock ticks; KMM_Probe reads the same at session start |
| probe: coresync, campaign | `C.coresync`, one `C.camp().try` raid | conductor Sync tick; campaigns from Econ choose_action |
| bar: money, teleport, recruit | player money to 6000, teleport to a bar gate, `KMM_RecruitRace.pick/start` | test only (money and teleport are not world logic); RecruitRace runs from bar visits |
| rival | `KMM_Nemesis._N.make` near the player | Nemesis makes rivals from escaped enemies |
| hunter: outlaw, spawn, manhunt, patrol | `KMM_Outlaws` manhunt, start point moved next to the player | Outlaws tick (manhunt from the lawful town); the move next to the player was a test shortcut |
| famine | `KMM_Stock.take` of the whole food shelf | Stock model (famine from the economy), Town U3 shows it in buildings |
| raid | `C._act raid_base` on the player's base | Econ raid_base motives (need, ore since T-003) |

Result: nothing to move; the module stays out of the build (no test starts for the owner, project rules). Closed paths: no
KMM_Scenario.lua in the tree, no scenario_*.bat, no state/scenario.txt reader, no scenario.log markers.

## State and switches
- None: not in the build.

## Known defects and their root cause
- No defect recorded. It is a test harness; its game form contradicts the rule "no test starts".

## Signs in save/log
- None (past: logs/scenario.log).

## Duplicates
- KMM_Probe checks engine calls at session start; offline tests (tools/test, build/KMM_Conductor/_dev) cover the rest.
