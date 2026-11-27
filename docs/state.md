# State

Installed 2026-11-27 06:14: main (T-018 steps 1-6, T-022, T-023, T-024 added to the 04:58 build; snapshot before: backup/releases/20261127_061422_pre_install). mods.cfg 667. KMM_Native 2.7.2. Snapshot before the 05:30 install: backup/releases/20261127_053000_pre_install;
before the 04:58 one: backup/releases/20261127_045827_pre_install; campaign copy backup/saves/20261127_045827_pre_install. Build: verify_all OK,
140 tests. Runtime modules: all on (`rules/features.json` runtime_off). Installed in this build: T-016 and the Saxon set
(earlier), T-017 crash repair, T-019 steps 1-3 and 5, T-020 install safety, T-018 steps 1-5.
Last analysed session: 2026-11-26 22:39..23:03, new Castaway game, to game day 2. CRASH 23:03:35: access violation in a
Platoon method called from Lua, about 1 s after the load gate reopened following the second in-session world reload.
KenshiLua.log of that window is lost (a relaunch overwrote it). Save "Ordo Hermeticum" (23:03:33) is readable.

## Installed 27.11, no sign read yet
- T-017: debug.log "load gate: closed" with a growing epoch; "epoch N: held hands valid k/n"; no new crashDump after an
  in-session load. T-019 step 5: plugin copies logs and keeps the first crash record. T-020: next install shows the copy.
- The 26.11 crash counts as repaired only after a session with an in-session load.
- T-022 (quest goods, farm tempo, voices) and T-023 (arrival dialog, aftermath from own squads): installed 06:02, signs in a new game.
- T-024 (a few Enforcers in Shek Kingdom, Skeletons and Hive Drones among the Nomads, rules/living.json races_add): installed 06:14; sign: a new game shows them in Nomad caravans; [?] the engine picks the race by these weights.
- Audit verdicts of 27.11 (what was dropped and why): docs/tasks/T-022-data-hygiene.md.
- Review leftovers (no task yet): plugin log copy via a temp file (DLL rebuild), epoch cache per tick (if Stock lags).

## Next work, in the chosen order
- Order 27.11: session_report mini task (driver resets from the Windows log, drop the dead mem.csv section, lua_lint
  pointer names, T-018 are done), then a minimal scenarist (done: corpus reader, player-view page, role file).
- T-019 step 4 (check tail speed): postponed. Its unfinished code is kept as logs/T-019_step4.patch (outside git).
- T-018: steps 1-5 installed (signs: a new game shows a clean bar and a gate squad); step 6 (Stock pass split) installed: read `slow quantum scan` in stock.log. Then economy and combat, living world, lore: no task files yet; digest with sources in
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

## Pillar checklist (ADR 0007)
| pillar | passive sign | random sign | status |
|---|---|---|---|
| P1 | squads in towns and ruins, caravans, restocked stalls | NPC fight or capture away from the player | not read |
| P2 | hunter squads near roads | NPC captured by hunters, road ambush | not read |
| P3 | bar talk, chronicle lines | boss dies, survivors or revenge follow | not read |
| P4 | named NPC squads in the save, elite guards | defeated rival returns, skills rise | not read |
| P5 | no relics or T5 in bars, gate guards | raid or siege at the walls | not read |

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov clock.
