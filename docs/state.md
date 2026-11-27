# State

Installed 2026-11-27 13:55: main c8ce7b9. mods.cfg 667. KMM_Native 2.7.2. Snapshot before: backup/releases/20261127_135508_pre_install.
Campaign copy: backup/saves/20261127_045827_pre_install (the save "Ordo Hermeticum" has not changed since). Build:
verify_all OK, 147 tests, 1 warning (third-party update below, now in the manifest). Runtime modules: all on.
Offline replay of the campaign's saved state with this runtime (before the last text fix): 60 days, no Lua errors, reload
without loss, state 0.81 -> 1.04 MB. The engine is not part of that replay.
Third party: Steam updated SquadAutonomy (data and dll) 27.11 08:08, after the 06:14 install; first suspect of a new crash.
Last analysed session: 2026-11-26 22:39..23:03, new Castaway game, to game day 2. CRASH 23:03:35 in a Platoon method
about 1 s after a second in-session world reload. KenshiLog of that window is lost.

## Installed 27.11, no sign read yet
- T-017 crash repair: debug.log "load gate: closed" with a growing epoch, "epoch N: held hands valid k/n", no new
  crashDump after an in-session load. The crash counts as repaired only after such a session.
- T-019 (plugin keeps logs and the first crash record), T-020 (campaign copy and snapshot at install).
- T-018, T-022, T-023, T-024: bar, gate guards, quest goods, farm tempo, voices, a fallen boss, races. A new game.
- T-025 (feel pack): news only from events, caravan shortage, gang racket and scatter, hooks in rumours, trade depth,
  hired fighters flee, limb prices, player texts. Signs in the task file.

## Now (27.11 evening, playtest word)
Understand before changing (docs/decisions/0011): the game map is written (docs/vanilla/map.md, entry page; seven files in
docs/vanilla/ref/ plus the first-pass notes, all from public guides and the game's own texts, numbers unchecked in game
files; second reading of the large Steam guides still open). Next: where to improve or connect, then the engine. No
design, data or runtime changes and no installs.
Paused, not to be installed as is (copy logs/paused_work_2711_evening.patch): faction temper and cruelty data,
extortionists near the start, race rules (Astartes Elite part health x1.5, character creator list; the vanilla combat
returns are switched off in the tree but still on in the last commit).
Committed, not installed: weapon variety, rare heavy gear, crown relic, start healing kit, behaviour given to squads
(switched off), fate-of-the-beaten observation and the relation fix (runtime review not finished).

## Next, from the game map
0. Read the map, then list where our changes meet or break what it describes (evaluation starts here, not before).
1. Recheck ADR 0010 and the paused and committed work against the descriptions; keep, change or drop each.
2. First session on the current build: tools/session_report.py.

## Course
ADR 0008 (27.11): mechanics and NPC behaviour before news and looks; vanilla combat back first, then behaviour given
to squads as data, then the world reacting, own runtime only after a save from the current build.
ADR 0004 (P5), 0005 (save compatibility lowest), 0006 (tone), 0007 (definition of done, proposed). One last restart
window collects everything that breaks the save: not opened yet. Lore: docs/LORE.md, start docs/LORE_CASTAWAY.md.

## Open problems
- Untraced engine calls, each under its own first-call probe: persist_unloaded, held_unloaded, held, vs_player,
  cap_remove, held_hands. A lock file in state/ after a session = that call crashed.
- Not seen in game: robot limbs from squad vendors on non-traders; the marker faction still taking relation 100.
- Contraband is by whole category: Holy Nation bans every drink although only Hashish is illegal in the data; needs
  legality per item.
- Rumour direction takes north as negative z: not verified on the map.
- Uneven building cost multipliers across mod factions; T-009 weapon monotony; the buyer in the south; cartel names.
- Third-party noise: NORMAL.dds FourCC (2810262017), FallDamage log spam, SquadAutonomy save file x2.
- Public repo: local history is not pushed. Its clean-up was rehearsed on a copy (only unpushed commits change, a few
  doc lines differ; script logs/history_scrub_treef.py, outside git). Rewrite and push only on the playtest word.

- [?] The bridge ripple calls affectRelations with numbers while two overloads take numbers (event or amount): if the binding
  picks the amount one, allies of a harmed faction warm up instead of cooling. No ripple line in any log so far.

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
