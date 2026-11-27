---
id: T-019
status: in progress (steps 1 and 5 committed; 2-4 in work)
block: process audit 27.11 (build and check speed, report completeness, flaky tests, crash evidence)
decision: docs/decisions/0001, 0002
install: steps 1-4 change tools only (no install of their own); step 5 changes the plugin and installs with a game build
---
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
