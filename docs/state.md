# State

Installed 2026-12-05 18:19: code of the v1 freeze, verify_all OK (219 tests). KMM_Native.dll 2.13.1 unchanged. The owner plays
the save "Ordo Hermeticum" (Castaway game of 05.12, day 5; last quicksave 06.12 22:24).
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

## Steam updates of 11.12 (6 mods) - in the data, not installed
Animation - Collection Pack, MEGA Armour and Weapon / Item Integration Patch, SquadAutonomy (new dll), TEXT TEXTURE, Resort
Island TWEAKS (merged). TEXT TEXTURE texts translated (rules/lore/text_en.json), its relic armour, factions and profiles in the
data, sid lock refreshed (new game). Final-pass build of 11.12 22:43 failed verify; fixed 15.12 (committed, KMM_Fix rebuilt
locally, nothing installed):
- pa_zone: every remote biome has room for weight 1 of power armour and TEXT TEXTURE squads held it everywhere, so all 14 A1
  order squads were dropped. Our layers' squads now come first and may take the slot of a third-party squad that spawns
  elsewhere too (report pa_zone_yielded_remote 11). Dark Angels profile moved to the measured supply (the A1 order shows under
  that name).
- test_leaders, test_tempo, test_vfreed, test_roads fail only under the parallel load of verify; alone green. test_ws_scope
  hit the 300 s verify timeout (1m46 alone).
- SquadAutonomy.dll is the first suspect of any new crash.

## Unproven in game
R2 (new fix); P5 cut; ws_set on our states; far spawn (engine); how the engine picks between two signal packages; how a
Skeleton renders in Terminator plate; ripple of relations (C8); pack path (C6). XP curve 5/30 (ADR 0012).

## Open problems
- Merc hire 0/62 (no free guild squad / no rival near) and slave trade 0/62 (player not in a town): conditions, not errors;
  read again after a town session. Duels offered 3, none accepted (the player's choice).
- Traces spike 165 ms; Gov throttles stock/traces under load. No task.
- A test run may rewrite rules/synergy_sids.json: revert it unless the installed build carries the new sids.
- T-009 weapon monotony; ~400 craft-only pieces have no wearer in data.

## Next
1. Final pass E on the owner's word: full build, verify_all, one runtime review, install with the game closed.
2. Next session read: R2 sign, staff gear over the cap, A1 orders in their remote biomes, final.md rows still installed/built.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, R1 world state, KMM_Vram, data bridge; Reactive World and CATO; tempo, Gov clock;
start, hunger, tills, wallets, rackets, nemesis birth, worker-free load; journal echo, routine bias, trace hooks.
