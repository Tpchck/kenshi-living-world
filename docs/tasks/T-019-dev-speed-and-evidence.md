---
id: T-019
status: installed 2026-11-27 04:58 (steps 1-3 and 5, main 75ee82c); step 4 postponed; plugin signs wait for a session
block: process audit 27.11 (build and check speed, report completeness, flaky tests, crash evidence)
decision: docs/decisions/0001, 0002
install: steps 1-4 change tools only (no install of their own); step 5 changes the plugin and installs with a game build
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-019. Faster checks, no lost session evidence

## Why
verify_all took 788 s (tests 284 s, test_conflict 215 s, dry build 228 s). tools/streams/races.py:430 calls
`live_races(ctx)` inside a comprehension, once per race record: about 120 s of each fix-stream pass. session_report reads
only the last launch, so the relaunch after the crash of 26.11 hid the played window. Three tests fail on their own.

## Steps (one commit each)
1. races.py: compute `live_races(ctx)` once per call site (look for the same pattern in the other streams). Build output
   stays byte-identical; report the stream time before and after.
2. session_report: report every launch since the previous report (or `--since`), each with its own window, health and
   crash evidence (newer crashDump zip in the game folder, logs/crash.txt, logs/crash.dmp). Evidence that a later launch
   overwrote is named as lost.
3. Flaky tests, fixed at the cause: test_townlife_arrive (the injected spawn failure also hits another branch),
   test_fates, test_perf (wall-clock threshold). Each passes 30 runs in a row; no check is weakened into a no-op.
4. Check tail: test_conflict reuses the dry build instead of a second full one, independent checks run in parallel, a dry
   run writes nothing under build/ (today `world_ref.py -h` starts a rebuild). Same checks, same verdicts.
5. Plugin evidence: a later exception does not overwrite the first crash record, and the previous launch's logs are kept
   before they are truncated, where the plugin loads early enough to do it. Where it does not, say so; no new per-tick
   logging.

## Rules
- LF, pathspec commit, no amend. No check is removed. Step 5 needs an independent runtime review before install.

## Out of scope
- New checks beyond these steps.

## Acceptance signs
- verify_all wall time under 480 s on this machine, same pass/fail verdicts.
- logs/session_last.txt lists each launch since the previous report.
- Step 5: after a session with a relaunch, the earlier launch's logs are readable in logs/.

## Done 27.11
- Step 1 (b70dfb4). Fix stream measured by the step author: 162 s before, 30 s after in one run, 13 mods and report
  byte-identical; later timings varied from 46 to 251 s under load. verify_all wall time is not measured.
- Step 2 (f32d141, 24d8b87). Step 3 (21d8436): the cause of the flakes is LuaJIT 2.1 changing pairs() order per process;
  repeat runs 60/60, 100/100, 40/40. Removing the Fates cooldown does not fail test_fates (it did not before either).
- Step 5 (117da03, 7e4bf35). The time-boxed review found a copy under the loader lock and a large copy before the
  minidump; 7e4bf35 moves the copy to the watchdog thread and the large file after the dump. 7e4bf35 is not reviewed
  again; no path is traced in game.
- Left: tools/state_md.py takes its verdict from the latest launch only; combined report sections read only the live
  KenshiLua.log.
- Step 4 unfinished, kept as logs/T-019_step4.patch: tools/build/dry_run.py, test_conflict as one dry build, parallel
  build checks, world_ref.py -h. No full verify_all, timing and verdicts unproven.
