# State

Installed 2026-11-26 21:57: main 31318b8 + status commit cf44540 (T-016 and the Saxon set). mods.cfg 667. KMM_Native
2.7.1. Snapshot before install: backup/releases/20261126_215653_pre_install. Build then: errors 0; verify_all OK, 138
tests. Runtime modules: all on (`rules/features.json` runtime_off).
Last analysed session: 2026-11-26 22:39..23:03, new Castaway game, to game day 2. CRASH 23:03:35: access violation in a
Platoon method called from Lua, about 1 s after the load gate reopened following the second in-session world reload.
KenshiLua.log of that window is lost (a relaunch overwrote it). Save "Ordo Hermeticum" (23:03:33) is readable.

## In main, not installed (27.11; install held by the playtest word for the handover)
- T-017 crash repair 8d8038e..677fc49 + c20868f. T-019 steps 1-3 and 5: b70dfb4, f32d141, 24d8b87, 21d8436, 117da03,
  7e4bf35. build/KMM_Native/KMM_Native.dll is rebuilt as 2.7.2.
- Checked on main: all tests except tools/streams/test_ws_scope.py, and lua_lint. NOT run: full verify_all, dry build.
- Before install: a green verify_all (`kmm_build.py --write all --install` runs it); the review gaps listed in T-017.
- Until installed the crash can recur, above all after loading a save in a session.

## Next work, in the chosen order
- T-019 step 4 (check tail speed): postponed. Its unfinished code is kept as logs/T-019_step4.patch (outside git).
- T-018 (ready): session defects. Then economy and combat, living world, lore: no task files yet; digest with sources in
  logs/audit_2026-11-27.md (blocks F, E, D; findings are leads until checked, ideas pass lore-check).
- Race hit chances (block F): vanilla values for every race.

## Course
- ADR 0004 (P5 shelter, gear by place and role), 0005 (save compatibility lowest), 0006 (tone). Lore canon: docs/LORE.md;
  the start: docs/LORE_CASTAWAY.md.
- 27.11 the playtest chose every audit block: crash, process, session defects, economy and combat, living world, lore.

## Signs of the last session (installed tasks)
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
- Saxon set fix installed; no sign read yet.
- Untraced engine calls, each under its own first-call probe: setPersistentSquad(false) on an unloaded platoon
  (persist_unloaded), Platoon.imprisoned unloaded (held_unloaded), held reads (held), campaigns vs player (vs_player),
  removeItemAutoDestroy on a character (cap_remove), held handles after a reload (held_hands, T-017).
  A lock file in state/ after a session = that call crashed.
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
