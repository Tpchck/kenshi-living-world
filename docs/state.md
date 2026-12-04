# State

Installed 2026-12-04 16:51: code of commit eb413af (+ manifests of the next commit), verify_all OK (217 tests, test_roads flaky under load). KMM_Native.dll 2.13.1 unchanged
(drive_bias on, routine bias proven 03.12, trace hooks all reached). The owner keeps the save "Ordo Hermeticum" (Castaway start, day 2.5).
Dog Scarf.mod (workshop 2488646239) left the Steam subscriptions: a removed dependency of MEGA Item Integration Patch (rules/excluded_mods.json).
Third-party edit (owner, 01.12): WorkForCats.ini of workshop 3802290991 wages 6/60; backup backup/third_party/WorkForCats_20261201/.
02.12: Traces and Fix sid shifts accepted (rules/sid_lock_accept.json, ADR 0005).

## Wave 04.12 (installed 16:51): the final sketch, review fixes, hazard lands (G1)
docs/final.md is the one target and backlog (supervisor rule); ADR 0018 one open world. Every item A-D, F1-F2, F4-F6 is
installed with the final review fixes (succession for non-chain leaders, all store writes through Stock, ws_set guarded, site ring outside walls,
fall twin sid registry, named-pick mesh check, income keeps pace with the 2-day acts). KMM_Fix and KMM_Elite sids shifted (ADR 0005).
- Open world: STORY acts gone, the world wakes at about day 2 (horde 2-6, turf 2), conductor tick 2 d, events every 4+-2 d,
  chaos threshold 1.5 / cd 40, siege 0.6, base raids 20 d, Waaagh weights 20, hunts 30 %; fallen gangs revive only while
  they hold something; succession ends by state; a taken relic is never freed.
- Start content: Progenitor + Praetorian Guard in The Eternal Laboratory, Red Remnants in Black Scratch.
- One owner per loop: Stock writes the store (spend), one relation write path (rel_delta, Bridge), GangFate starts its
  gangs' succession (fate_owns), Predators.beast_pack for herds; C3, C5, C7, C2 already single-owner (docs only).
- Traces: event squads start at their own site inside the loaded window; Rumors: story texts gone, model-only muted.
- D2: 70 twins of the mods' leader-death spawns on own "KMM fall" states (sids 960001-960999 KMM_Elite).
- Data: ammo with its guns (Scatter Shells raised), Tinfist's salvaged black Imperial set, Bo and Jaegar relics, grimdark
  (victory taunts and looting barks, slaver and cannibal packages on their own squads), ronin clans in the relation matrix.

## Passive signs to read after the next install
`fall_twin: ... acted fall_twin`, `stats.site_spawn`, `stats.rel_delta`, grimdark heard in fights (taunts over the downed),
Tinfist in black plate in Spring, Scatter Shells on Metro shelves, orc bands (Greenskin Warband, Stompin' Boyz), the first
NPC raid or siege from about day 2, Progenitor in The Eternal Laboratory. Older signs of 04.12 install: see git history of this file.

## Unproven in game
Everything of the wave above; ws_set on our states; far spawn (engine); how the engine picks between two signal packages;
how a Skeleton renders in Terminator plate. Installed combat is not vanilla (third-party layer). XP curve 5/30 (ADR 0012).

## Open problems
- A test run may rewrite rules/synergy_sids.json: revert it unless the installed build carries the new sids (check KMM_Fix.mod).
- T-009 weapon monotony; ~400 craft-only pieces have no wearer in data. Pillars P1-P5 (ADR 0007): no passive sign read yet.
- Public repo: local history not pushed; push only on the playtest word. Commit only by explicit paths.
- 32 install snapshots in backup/releases (~0.5 GB each) are not pruned automatically.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov
clock; 30.11 start, hunger, tills, wallets, rackets, nemesis birth, worker-free load (8-9 s); 03.12: journal echo, routine bias, trace hooks.
