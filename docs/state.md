Installed 2026-12-17 17:15 (v1.2): 673 mods (KMM_Harness added), verify_all OK (build + verify + install 12 min 43 s, measured
17:02:40-17:15:23). KMM_Native.dll 2.13.1 unchanged. Workshop update of 17.12 (TEXT TEXTURE, Leviathan Ronin, SquadAutonomy,
KenshiLua, Interior Door, beakthing statue) in the data; sequential sids renumbered again (rules/sid_lock_accept.json): a new game
is needed. Snapshot of the previous install: backup/releases/20261217_171512_pre_install.
Freeze (playtest 05.12): small fixes at the cause only. Third-party edit (01.12): WorkForCats.ini wages 6/60 (backup/third_party).

## Summary of v1
~670 mods merged offline into one game (KMM_Merged, KMM_Fix and the streams); the Lua runtime under KMM_Gov; KMM_Native.dll;
docs/final.md: all 33 rows installed or built, 20 confirmed in game (sessions 05-06.12), the rest wait for an in-game read.
`backup/`, `logs/` and `state/` are local folders, not in the repository (git-ignored).
Rollback: rollback.bat (tools/release.py rollback); safe_mode.bat turns every KMM_* off except KMM_Merged.mod.

## Wave 17.12 (process and the 17.12 install)
- Work cycle rewritten after the MeitouClient comparison (plan, check against files, one answer, parallel agents; cheaper models).
- docs/decisions/README.md is a digest of the choices in force; docs/README.md an index with one line per doc; narration cut from
  history, architecture and six top-level docs.
- verify_all: test_ws_scope limit 900 s (61 s alone); test_tempo, test_roads, test_leaders in a serial lane after the pool (each
  failed in a pool and passed alone; tempo reproduced: an os.clock average assertion).
- Harness (KMM_Harness, tools/harness/kh.py, docs/engine/harness.md) built and installed. First start 17.12 (twice, hidden):
  the launcher's OK is pressed, then a second dialog "Mods warning: One or more mods are missing or in incorrect order.
  Continue anyway?" (&Yes/&No) waits; the harness presses only "OK", so the game never left the launcher (RE_Kenshi log ends at
  the preload plugins). Observed with a window lister on the game's process. Cause (checked over all 673 headers by kmod):
  MEGA - Item Integration Patch.mod lists ChildrenOfKenshi.mod (removed, playtest 21.11) and Dog Scarf.mod (unsubscribed 04.12)
  as dependencies; no other mod misses a dependency or loads before one. The owner meets this dialog on every launch.
  Runs stopped by pid; mods.cfg md5 unchanged.
- Meitou 0.33.0 trial (single runs beside other work; files in state/meitou_runs and the session scratch): `--data-check` vanilla
  0 problems, our list 1716 (1546 records first defined by Animation - Collection Pack). Low tier vanilla 117-174 fps; our 673 mods
  `--low-end` 92 fps over 240 s, peak private 9.5 GB, VRAM +2.0 GB. Our Lua barely runs there (Conductor over its instruction budget).

## Unproven in game
R2 weapons by handle; P5 staff cap; A1 orders in remote biomes; 13 rows of docs/final.md (installed 04.12 / built); ws_set on our
states; far spawn; ripple of relations (C8); pack path (C6). XP curve 5/30 (ADR 0012). The harness itself on our 673 mods.

## Open problems
- KMM_Cleanup.mod is a stale file of 14.11: kmm_build copies build/KMM_Cleanup but never runs tools/cleanup/build_cleanup.py
  (its last run 05.12 did not write). It still moves squads into the Astartes outpost 1033 that KMM_Relics removes since 15.11, so
  the engine recreates 1033 as a stub town from the change (Meitou data-check), and removes two camps again.
- Merc hire 0/62, slave trade 0/62 (conditions); Traces spike 165 ms; T-009; ~400 craft-only pieces without a wearer.
- SquadAutonomy.dll (updated 17.12) and KenshiHarness.dll are the first suspects of any new crash.

## Next
1. Harness start through the mods warning: kh.py presses "&Yes" of the game's "Mods warning" dialog while kh start waits
   (what the owner does each launch; our tool, no change to the harness source). Then the run of plan item L2e: new Castaway
   game by clicks, save kmm_test_new (never F5: the owner's quicksave slot), state, goals, shots, stop; then the harness guide
   (A4). Optional, third-party edit with backup (any-files word of 01.12): drop the two dead dependencies from the MEGA header
   so the dialog leaves the owner's launches too; a Workshop update of MEGA brings it back.
2. Rebuild KMM_Cleanup from current data and make kmm_build run build_cleanup (one owner, no stale layer).
3. Read in that run: the 13 unconfirmed final.md rows, R2 "wpn probe by handle" and taken > 0, staff gear over the cap near 0.
4. Final pass (final.md E): one runtime review, install, the owner's new game.
5. Meitou preset (playtest 17.12: "stable 90-100 fps in play, sacrifice heavy and far things, fog closes the view distance without
   harm to the atmosphere, tune everything in harmony"): measure each setting's cost one at a time over Low on vanilla
   (shadow quality and range, grass density, foliage, terrain error, texture quality, render scale, fog), then a preset on our
   673 mods held at 90-100 fps p95 in a 240 s play run, every run with logs, screenshots and system CPU load (state/meitou_tools/run_meitou.ps1), with no agent or build running
   (the machine is also the development machine; the 17.12 numbers were taken beside other work).
   Outside final.md (Meitou does not run our Lua or plugin): decided toward the playtest word, after items 1-2.
6. The full-scale rework of playtest 15.12: scope not given; final.md stays the target until it is.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, R1 world state, KMM_Vram, data bridge; Reactive World and CATO; tempo, Gov clock;
start, hunger, tills, wallets, rackets, nemesis birth, worker-free load; journal echo, routine bias, trace hooks.
