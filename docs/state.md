# State

Installed 2026-12-05 18:19: code of the v1 freeze, verify_all OK (219 tests); R1 and R2 below are in it. KMM_Native.dll 2.13.1 unchanged
(drive_bias on, routine bias proven 03.12, trace hooks all reached). The owner plays the save "Ordo Hermeticum" (new Castaway game of 05.12, day 5).
Dog Scarf.mod (workshop 2488646239) left the Steam subscriptions: a removed dependency of MEGA Item Integration Patch (rules/excluded_mods.json).
Third-party edit (playtest, 01.12): WorkForCats.ini of workshop 3802290991 wages 6/60; backup backup/third_party/WorkForCats_20261201/.
02.12: Traces and Fix sid shifts accepted (rules/sid_lock_accept.json, ADR 0005).
Freeze (playtest 05.12): v1 frozen on the install of 05.12 18:19; only small fixes at the cause, no new mechanics. Kenshi saves pruned 05.12 to the last session (Ordo Hermeticum, quicksave).

## Summary of v1 (frozen 05.12)
In v1 (install 05.12 18:19): ~670 mods merged offline into one game (KMM_Merged, KMM_Fix and the streams);
the Lua runtime (conductor world model, Traces squads, Outlaws, Nemesis, Fates, GangFate, Siege, Stock, Town, Tempo,
Rumors, Diplo, Cut, Herds, Predators, Veterans, Elite, Self) under KMM_Gov; KMM_Native.dll 2.13.1; docs/final.md A-D,
F1-F6, G1 all installed; confirmed in game: open world from day 1-2, raids and sieges, NPC fights and captures, rackets,
nemesis birth, routine bias, Tinfist's plate (Layers below).
Known broken or without effect: world memory across loads (R1, repaired 05.12, unproven); NPC weapon swap (R2, same);
shelter after flight 0/11 ("not a shelter template"); merc hire and slave trade 0 successes; duels offered, never
accepted; Rebirth gate guards in RELIC plate (source not checked). KenshiLua/RE_Kenshi come from the Workshop and update
on their own: the 26.11 KenshiLua update broke R1 silently, so a plugin version change is the first suspect.
`backup/`, `logs/` and `state/` are local folders, not in the repository (git-ignored).
Rollback: rollback.bat (tools/release.py rollback) returns the newest *_pre_install of backup/releases (3 kept:
05.12 18:19, 04.12 16:51, 04.12 12:53); safe_mode.bat turns every KMM_* off except KMM_Merged.mod (merged foreign mods, no edits of ours); campaign copies in backup/saves. A save
written by a newer build may lose objects under an older one.

## Session 05.12 (09:32-11:18, new Castaway game "Ordo Hermeticum", days 1-5, 29 reloads)
No crash, no Lua error, probe ok=47 fail=0. Confirmed in game: Tinfist (62175-rebirth) wears the black Alarus Terminator
plate (F1); the world wakes early: 38 conductor raids, 2 sieges started, Black Desert City reached storm, 211 NPC fights,
captures (A2, A7, B4 done in docs/final.md). Load gate epochs on every reload.
Repaired after it (installed 05.12 18:19):
- R1 world state: PlayerInterface::loadFromSerialise has not reached Lua since the KenshiLua update of 26.11 (no "loaded via"
  or "no v1 state" line in any session since): the conductor model never came back from a save and kept the abandoned
  timeline over a reload. Now KMM_Gov calls one world-loaded list per epoch (epoch 0 = first world of a session); the
  conductor adopts state/<currentGame>.kmmstate or last.kmmstate (party fingerprint, no future day); GangFate, Bridge,
  Probe reset on it. Sign: debug.log "load gate: world loaded: epoch N" and "loaded via file:<save> (epoch load)".
- R2 NPC weapons: Inventory:hasItem answers false for an equipped weapon, so no move ever passed ("hasItem unreadable",
  taken 0 since 30.11). Now the sections are asked (getAllSections + InventorySection:hasItem). Sign: "wpn probe section
  hasItem: held read by the item's section" and wpn taken > 0.
- Session reader: an NPC named "|| ErrorCode 0x000000 ||" (rebirth Old Machines) and "errors 0" no longer count as errors.

## Passive signs still to read after the next install
R1 and R2 signs above; `fall_twin: ... acted fall_twin`, site_spawn and rel_delta (the Gov stats line is cut in the log),
grimdark taunts, Scatter Shells on Metro shelves, orc bands (Greenskin Warband, Stompin' Boyz), Progenitor in The Eternal
Laboratory (names are not in the save; needs a template read). Older signs: git history of this file.

## Unproven in game
R1, R2; ws_set on our states; far spawn (engine); how the engine picks between two signal packages; how a Skeleton renders
in Terminator plate. Installed combat is not vanilla (third-party layer). XP curve 5/30 (ADR 0012).

## Open problems
- P5 reader flags 27 pieces: mostly Rebirth gate guards (Tech Hunters, Swampers) in Onyx Fortress RELIC, plus the F1/F2
  picks. Whether the gate guards' plate is the mod's own or given by our wardrobe is not checked.
- One Traces spike of 165 ms (05.12); Gov throttles stock/traces under load. No task.
- A test run may rewrite rules/synergy_sids.json: revert it unless the installed build carries the new sids (check KMM_Fix.mod).
- T-009 weapon monotony; ~400 craft-only pieces have no wearer in data. Pillars P1-P5 (ADR 0007): one session read.
- backup/releases keeps 3 snapshots (pruned by hand 05.12); the installer adds one per install.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov
clock; 30.11 start, hunger, tills, wallets, rackets, nemesis birth, worker-free load (8-9 s); 03.12: journal echo, routine bias, trace hooks.
