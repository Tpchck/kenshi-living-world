# State

Installed 2026-11-30 20:32: code of commit 8b7fc61 (manifests 369c14e), verify green, mods.cfg 672 (copy
backup/cfg/mods.cfg.20261130_203250). KMM_Native.dll 2.10.1 (tick binding) rebuilt from 0e2aa8a, installed. The owner
keeps the save "Ordo Hermeticum" (Castaway start, 30.11). Final runtime review 30.11 (opus): no blockers; its five
should-fix items are fixed (f931597, 9b81020, 2551407).

## Wave 30.11 evening (research files in the job tmp: audit_vanilla_, audit_ours_, audit_mods_, crash26_, lessons_,
batches_20261130.md)
- Duplicate audit, all three parts done and fixed: one price of a head (ADR 0013); Traces purse owns fixed vendor money;
  Conductor relation deltas yield to the vanilla drop by its size (R.vneg); the till writes once per vanilla refresh;
  pact skips the vanilla visit taxes (Guild TaxMan visit ungated); a paid pact stops raid and tax planning; Nemesis
  writes rival bases through Outlaws add_base; trader price originals kept for traders only.
- Mods vs ours: Cut counts Cats and String of Cats; Tempo: captives hunger but are never fed by us (keeper feeds);
  FixShoppingWages is the fourth cash writer; Atlas counts other streams' bar rows.
- Decisions (ADR 0016, owner 30.11 "по всем вопросам разработки решай сам"): Wardrobe bare hands; Fix relics split
  lair / prize; Economy ancient_stock, guard_hire, bank_closed, fence_narrow, soul scale; Living wardens (Shek road
  patrols free prisoners), cannibals at home eat a cage occupant (97900). Removed: raptor crop eating (vanilla),
  Moll letter contraband, Holy Nation liberation.
- Checks from past mistakes: lua_lint engine_const / worker_event / worker_mutator; api_audit boolean compares; build
  gates (verify stamp, lock, rules/engine_owners.json, tree clean after tests, FREEZE GUARD 160, now 151).
- 26.11 crash cause: a Lua Platoon:getSquadLeader on a Platoon freed by the second in-session reload; holder module
  unproven; T-017 covers Outlaws, Fates, Nemesis, RelicRace, Diplo; Diplo X3 ask/cur rec untraced.

## Next
1. Read the next session: tools/session_report.py. Signs: `tick:` in crash.txt (module name), rel_vanilla_skip,
   pact_base_skip / pact_tax_skip, wallet_skipped, caged_unfed, own_shift, after_refresh / no_stamp, ripple_clamped,
   sold_rel, rich_cats, base_fail, `hook call reached Lua`, wpn probe, refugee_food_removed, caught_up, Shek
   liberation, cannibal eating; combat stutter (worker handlers).
2. Item 20: one demand ladder and shared pause (runtime in Diplo and base_raids, reads payments made).
3. Batches from batches_20261130.md: 1 recruits / Astartes (fix hub + RecruitRace), 4 L18 robbed town wary (Deeds,
   Town, Probe), 5 E14 late money sink; prices for flat places (living `prices`); H8 items 5-7 of
   docs/ideas/base-neighbours.md; K6(b) probe; L12 death needs a day gate.
4. Checks: 6 poisoned-handle replay, 8 mesh check; the 6 known `or true` asserts (tools/test/test_hygiene.py); Diplo X3
   rec trace; flaky test_nemesis "mk nil".
5. Open: Dropped in Style stray Robotic_muscular_Arm meshes (job tmp visual_20261130.md); a cap for roaming vendor
   restock.

## Signs still unread
PAY PROBE (no pact yet), legendary_* counters, wpn FAIL. A crash on saving: first suspect UITweaks save previews.

## Unproven in game
amputate, NPC kill and first-aid orders, weapon moves, arrest by road hunters, dialogues and tolls between NPCs,
TAKE_MONEY on a short wallet, world state "run lua script", ws_set on our states, debt campaigns, flesh shop buying,
regenerates refill speed, hunger pace, town_mood read, drive and routine hooks, NPC carrier search, worn-hat read,
giant titan movement, REMOVED towns, beggar replies, fixed vendor money, the real DC_STARVING cut, the tick binding,
ally ripple timing (callback before the engine hit), wardens and cage eating packages. Installed combat is not vanilla
(third-party layer). XP curve 5/30 kept (ADR 0012). Paused: faction temper, extortionists (git stash "paused 27.11").

## Open problems
- First-call probes: a lock file in state/ after a session = that call crashed. T-009 weapon monotony; ~400
  craft-only pieces have no wearer in data. Pillars P1-P5 (ADR 0007): no passive sign read yet.
- Public repo: local history not pushed; push only on the playtest word. Commit only by explicit paths.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov
clock; 30.11 start, hunger, tills, wallets, rackets, nemesis birth, worker-free load (8-9 s).
