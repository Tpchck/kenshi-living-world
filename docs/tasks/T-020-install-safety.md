---
id: T-020
status: installed 2026-11-27 04:58 (main 75ee82c); the install log shows the campaign copy and the snapshot
block: project order, step 1 (playtest 27.11): the game and the campaign are protected before anything else changes
decision: docs/decisions/0001, 0005
install: tools only; no install of its own, it guards the next one
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-020. Rollback, install and campaign safety

## Why
Read in tools/release.py and tools/build/kmm_build.py 27.11:
- 8 snapshots existed and 8 were kept. A rollback first took a new snapshot, which deleted the oldest one: a rollback to the
  oldest deleted its own source, then every KMM_* folder in the game, then failed.
- A second rollback in a row picked the "before_rollback" snapshot and brought the broken build back.
- The game-closed check ran once at the start; the build and the checks take minutes before the folders are replaced.
  The load order was checked after the folders had been replaced. A failed copy left a half installed game.
- Nothing copied the campaign before an operation that puts another build under it.

## What changes
- release.py: the source is validated before anything is removed; snapshots are no longer deleted by the tool (it prints a
  reminder above 8); a snapshot and a campaign copy are written under a ".part" name and renamed when complete; rollback
  without a name takes the newest "*_pre_install"; a failed replace restores the snapshot taken just before it.
- The newest campaign and its state/ files are copied to backup/saves/ before install, rollback and safe mode (3 different
  copies kept, the same save is not copied twice). A failed copy stops an install; rollback and safe mode warn and go on.
- install_built: load order checked before the first change; the game checked again right before the replace.
- rollback.bat and safe_mode.bat say what an older build can do to a newer save and where the copy is; CRLF line endings.
- Test: tools/test/test_release_safety.py on temporary folders.

## Rules
- LF (.bat CRLF), pathspec commit, no amend. No new mechanism besides the campaign copy.

## Out of scope
- Deleting old snapshots; restoring third-party Workshop mods.

## Acceptance
- The new test and test_build_install_safety pass; verify_all green.
- Next install: log shows the campaign copy and the snapshot before "installed" lines.
