# State

Installed 2026-11-26 21:57: main 31318b8 + status commit cf44540 (T-016 and the Saxon set). mods.cfg 667. KMM_Native
2.7.1. Snapshot before install: backup/releases/20261126_215653_pre_install. Build then: errors 0; verify_all OK, 138
tests. Runtime modules: all on (`rules/features.json` runtime_off).
Last analysed session: 2026-11-26 22:39..23:03, new Castaway game, to game day 2. CRASH 23:03:35: access violation in a
Platoon method called from Lua, about 1 s after the load gate reopened following the second in-session world reload
(23:02:42, 23:03:21; neither produced the conductor's "loaded via"). A relaunch 23:03:51..23:04:00 overwrote
KenshiLua.log and kenshi.log, so Lua errors of the played window are unknown. Probe 47/47 then 39/39. No lock files.
Save "Ordo Hermeticum" (23:03:33) is complete and readable.

## Crash and repair
- T-017 (ready): modules keep engine pointers across ticks; resets key on the state table identity, which an in-session
  reload did not change. Prime suspect KMM_Outlaws (live gang whose platoon the registry had lost); same class in Fates,
  Nemesis, RelicRace, Diplo. Until T-017 is installed the crash can recur, above all after loading a save in a session.

## Course
- ADR 0004 (P5 shelter, gear by place and role), 0005 (save compatibility lowest), 0006 (tone). Lore canon: docs/LORE.md;
  the start: docs/LORE_CASTAWAY.md.
- Scope was frozen until this playtest. 27.11 the playtest chose every audit block, run in this order: crash (T-017),
  process (T-019), session defects (T-018), economy and combat, living world, lore (their task files follow the data
  check). Race hit chances: vanilla values for every race.

## Signs of this session (installed tasks)
| task | found (confirmed in game) | missing, failed or no event |
|---|---|---|
| T-004 | pool lines, no cap storm | squads lost from the engine lists within minutes (T-018.5) |
| T-006 | - | relics in the starting town bar and on a bar-going squad (T-018.1, .2) |
| T-007 | cohab floor lines | no `gate ok/FAIL` line for the spawned column; no brawl event |
| T-009 | no catalog-excluded item worn | clash metric unreliable (T-018.3); Cyber Punks armour 64 % one coat |
| T-010 | RELSYNC delta writes | capture news: no event |
| T-012 | no Young Shek; Shek/Hive wear neck and eye gear | `tribes:` no line; Fishman/Mist not loaded |
| T-013 | Castaway bounties; report sections | gate hunter squad absent (T-018.4); siege, `gear by place`: no line |
| T-014 | robot limbs on NPC and in packs | pace: not readable in one day |
| T-015 | VISIBILITY 66.7 % of ready events; road delivery | Stock quanta 20..34 ms (T-018.6); elite_seen: no event |
| T-016 | no Alpha backpack at traders; camp buildings gone | no successful shelter walk or regroup; Bar Thugs clash 67 |
T-001, T-003, T-011: not checked line by line this time.

## Open problems
- Process: verify_all took 788 s; about 120 s of each fix-stream pass is `live_races(ctx)` re-run per race record
  (tools/streams/races.py:430). test_townlife_arrive fails about 1 run in 5 on its own (the injected spawn failure also
  hits another branch), not a file race; test_fates and test_perf are flaky too. session_report reads only the last
  launch.
- Saxon set fix installed; no sign read yet.
- Untraced engine calls, each under its own first-call probe: setPersistentSquad(false) on an unloaded platoon
  (persist_unloaded), Platoon.imprisoned unloaded (held_unloaded), held reads (held), campaigns vs player (vs_player),
  removeItemAutoDestroy on a character (cap_remove). A lock file in state/ after a session = that call crashed.
- Not seen in game: robot limbs from squad vendors on non-traders; the marker faction with "not real" still taking
  relation 100 from the start (save 24.11).
- Expensive trade items in bar and loot lists; Flats Lagoon artifact values raised 100x by Towns Expansion; building cost
  multipliers uneven across mod factions; limb price cap; Castaway bar rivals only hang out; conductor save state
  rewritten in full each save; T-009 weapon monotony; the buyer in the south; cartel names.
- Third-party noise: NORMAL.dds FourCC (2810262017), FallDamage log spam, SquadAutonomy save file x2.
- Public repo: 24 merge messages with tool branch names and review lines in docs/tasks are not pushed; rewrite before
  the next push (playtest word).

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov clock.
