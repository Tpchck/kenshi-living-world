Installed 2026-12-15 19:20 (v1.1): 672 mods, verify_all OK (219 tests), one runtime review (no blocker). KMM_Native.dll 2.13.1
unchanged. Generated ids renumbered after the Workshop update of 11.12: a new game is needed; the last campaign (Castaway game
of 05.12, day 5) is the previous build's.
Freeze (playtest 05.12): v1 frozen on the install of 05.12 18:19; only small fixes at the cause, no new mechanics.
Third-party edit (playtest, 01.12): WorkForCats.ini of workshop 3802290991 wages 6/60; backup backup/third_party/WorkForCats_20261201/.
02.12: Traces and Fix sid shifts accepted (rules/sid_lock_accept.json, ADR 0005).

## Summary of v1 (frozen 05.12)
~670 mods merged offline into one game (KMM_Merged, KMM_Fix and the streams); the Lua runtime under KMM_Gov; KMM_Native.dll
2.13.1; docs/final.md A-D, F1-F6, G1 installed. Status per row in docs/final.md.
`backup/`, `logs/` and `state/` are local folders, not in the repository (git-ignored).
Rollback: rollback.bat (tools/release.py rollback) returns the newest *_pre_install of backup/releases (3 kept); safe_mode.bat
turns every KMM_* off except KMM_Merged.mod; campaign copies in backup/saves (newest 20261211_160242_session).

## Session 06.12 (21:31-22:24, same game, day 5, 15 world loads)
No crash (no dump, no Windows error event, crash catcher silent; two OGRE "purecall" lines at 22:24:48 are the game exit),
no Lua error, probe ok=48 fail=0. KenshiLua updated by Steam on 06.12 21:30, right before this session: nothing broke.
Confirmed in game: R1 world state ("load gate: world loaded: epoch N", "loaded via file:quicksave (epoch load)" on every
reload); B1, B2, B3, B5, A6 (docs/final.md). Shelter works (Shem Residents_19 -> Sukui); "not a shelter template" skips are
roaming bands outside the shelter list (Starving Bandits, Bounty Hunters): data, not a misread.
Fixed after it (committed 11.12, not built, not installed):
- R2 NPC weapons: still taken 0, "section hasItem unreadable or no sections". An equipped weapon comes from
  getPrimaryWeapon/getSecondaryWeapon and neither hasItem answers for it. Now held is read by the item handle among
  getAllItems and the two weapon slots (KMM_Traces NAT.WPN.by_handle). Sign: "wpn probe by handle: held read by the item
  handle among the inventory reads" and wpn taken > 0.
- P5 relics on town staff: our wardrobe gave arms RELIC/T5 pieces (Onyx Fortress Waistguard, Talon and Tsume Armor MkIV)
  to barmen, shopkeepers and gate guards: its stat window ("tier" T2) ignored the arms scale (309 catalog pieces). Now the
  window never takes arms T5/RELIC (tools/streams/wardrobe.py by_group). Sign: session report "staff gear ... over the cap" near 0.

## v1.1 (install of 15.12)
Workshop updates of 11.12 (Animation - Collection Pack, MEGA patches, SquadAutonomy with a new dll, TEXT TEXTURE, Resort Island
TWEAKS) in the data: TEXT TEXTURE texts in English, its relic armour, factions and profiles; R2 weapon handles; P5 staff cap;
pa_zone: our layers' squads keep remote room first and may take the slot of a third-party squad spawning elsewhere too (the 14
A1 order squads had been dropped; pa_zone_yielded_remote 11). SquadAutonomy.dll is the first suspect of any new crash.
Under the parallel load of verify test_roads, test_tempo, test_ws_scope (and test_leaders, test_vfreed) may fail; the rerun passes.
Review should-fix (R2, low odds): a weapon taken out whose handle reads true/nil right after is lost silently
(KMM_Traces NAT.WPN.move take()); sign "wpn FAIL ... take old/take new" after a passed gate.
Public repo prepared 15.12 (README comparison with RE_Kenshi and a reading guide, save names neutral, Russian locale of
rumours removed); push on a playtest word.

## Unproven in game
R2 (new fix); P5 cut; ws_set on our states; far spawn (engine); how the engine picks between two signal packages; how a
Skeleton renders in Terminator plate; ripple of relations (C8); pack path (C6). XP curve 5/30 (ADR 0012).

## Open problems
- Merc hire 0/62 (no free guild squad / no rival near) and slave trade 0/62 (player not in a town): conditions, not errors;
  read again after a town session. Duels offered 3, none accepted (the player's choice).
- Traces spike 165 ms; Gov throttles stock/traces under load. No task.
- T-009 weapon monotony; ~400 craft-only pieces have no wearer in data.

## Next
1. Next session read (new game): R2 sign "wpn probe by handle" and taken > 0, staff gear over the cap near 0, A1 orders in
   their remote biomes, final.md rows still installed/built.
2. The full-scale rework announced in playtest 15.12 (scope not given yet).

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, R1 world state, KMM_Vram, data bridge; Reactive World and CATO; tempo, Gov clock;
start, hunger, tills, wallets, rackets, nemesis birth, worker-free load; journal echo, routine bias, trace hooks.
