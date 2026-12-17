Installed 2026-12-17 18:36 (v1.3): 673 mods, verify_all OK (1 warning: the MEGA header edit of that hour, since undone), build +
verify + install 13 min 39 s (18:23:01-18:36:40). KMM_Native.dll 2.13.1 unchanged. Snapshot of the previous install:
backup/releases/20261217_183632_pre_install. The 17.12 Workshop update renumbered sequential sids (rules/sid_lock_accept.json):
the owner starts a new game on this install.
Freeze (playtest 05.12): small fixes at the cause only. Third-party edit (01.12): WorkForCats.ini wages 6/60 (backup/third_party).

## Summary of v1
~670 mods merged offline into one game (KMM_Merged, KMM_Fix and the streams); the Lua runtime under KMM_Gov; KMM_Native.dll;
docs/final.md: all 33 rows installed or built, 23 confirmed in game (sessions 05-06.12, harness run 17.12).
`backup/`, `logs/` and `state/` are local folders, not in the repository (git-ignored).
Rollback: rollback.bat (tools/release.py rollback); safe_mode.bat turns every KMM_* off except KMM_Merged.mod.

## Wave 17.12 evening (release v1.3)
- Harness works on our 673 mods (docs/engine/harness.md): start to the main menu about 40 s, a new Castaway game by clicks
  about 3 min, screenshots of the hidden game are real frames. kh.py answers the game's "Mods warning" dialog with Yes, restores
  state/last.kmmstate after a run (the run's autosaves write it), removes the session locks of a game it stopped, names new
  probe .off files. The harness source is pinned to commit 1c6921d (tools/harness/build.ps1).
- "Mods warning" cause: unknown. Not the two dead MEGA dependencies (dropped, the dialog stayed, file restored from
  backup/third_party); every header of the 673 mods lists only loaded mods in load order (case-exact); every mods.cfg entry is
  found as mods/<name>/<name>.mod or in the Workshop. The string is in kenshi_x64.exe. The owner meets it at each launch.
- KMM_Cleanup rebuilt by every install (kmm_build runs build_cleanup --write, stops on its error, builds aside and swaps):
  62 records, nothing points at outpost 1033 or a removed Astartes camp.
- Pre-release runtime review (opus) fixed: weapon swap believes "not held" only after a removal (a double add = heap corruption),
  stops and logs "wpn LOST" on an unknown state; kmm_test_* saves never write last.kmmstate and a test state is never adopted;
  the state read on load survives the epoch of the same load. Left from the review: N1 the harness plugin unmutes Kenshi in the
  mixer at every launch; N2 its pipe is open in the owner's sessions.
- Harness run on v1.3 (new Castaway game, 8 game days at 10x then 30x, idle squad, save kmm_test_rel; read by log-reader and
  checked in logs/debug.log): no crash, Lua errors 0, self-check 47/47; R2 weapons proved: "wpn probe by handle", "wpn ok" x4,
  taken 3, failed 0, LOST 0; staff over the place cap 0 (36 staff); "last skipped (test save)" on kmm_test_rel saves; Fates
  deaths and rises day 2; conductor fall_twins 1, captures 2, expeditions 27, famine 1; RELSYNC writes delta 21-69.
  Speed: 10x = a game day in about 4.4 min, 30x about 75 s (owner 17.12: the test game's speed may be raised).

## Unproven in game
Rows of docs/final.md not seen in an idle 8-day run: A1, A4, B7 (stock ran, no shortage shown), B9, C1 (no till or restock
event), C4, C6 pack path, F2, F3, F5, F6, G1. The successor spawn of a D2 twin; C8 ripple; ws_set on our states; far spawn;
XP curve 5/30 (ADR 0012). The on-load state kept across the epoch (no save was loaded in the run).

## Open problems
- Merc hire 0/62, slave trade 0/62 (conditions); Traces spike 165 ms; T-009; ~400 craft-only pieces without a wearer.
- SquadAutonomy.dll (updated 17.12, "Cannot open config file" at start) and KenshiHarness.dll are the first suspects of a crash.
- Per-module daily counter lines (acts, visible acts, failures) of final.md "Done" do not exist in the logs.

## Next
1. A harness run that reads the unproven rows: a loaded save in a town (Stock, tills, B9 ammo, staff, F2/F3 named wearers by
   kmod on the save), a fight near the squad (F5 barks), a run far from the start (G1 natives, A4 residents).
2. The owner's new game on v1.3; then session-analysis.
3. Meitou preset (playtest 17.12: "stable 90-100 fps in play, sacrifice heavy and far things, fog closes the view distance
   without harm to the atmosphere, tune everything in harmony"): each setting's cost over Low on vanilla, then a preset on our
   673 mods at 90-100 fps p95 in a 240 s run (state/meitou_tools/run_meitou.ps1), with no agent or build running. Outside
   final.md (Meitou does not run our Lua or plugin).
4. The full-scale rework of playtest 15.12: scope not given; final.md stays the target until it is.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, R1 world state, KMM_Vram, data bridge; Reactive World and CATO; tempo, Gov clock;
start, hunger, tills, wallets, rackets, nemesis birth, worker-free load; journal echo, routine bias, trace hooks; R2 weapons by
handle; the harness.
