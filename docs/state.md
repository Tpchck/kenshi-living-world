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

## Paused 27.11 evening (playtest word): no installs, no further changes until the mechanics are collected
- First: docs/vanilla/ from player guides (primary) checked against game files. Only research runs.
- Unfinished, uncommitted in the tree (copy: logs/paused_work_2711_evening.patch): faction temper and cruelty data,
  extortionists near the start, race rules (Astartes Elite part health, character creator list; the vanilla combat
  returns are switched off in the tree but still on in the last commit). Not to be installed as it is.
- Committed, not installed: weapon variety, rare heavy gear, crown relic, start healing kit, behaviour given to squads
  (switched off), fate-of-the-beaten observation and the relation fix (runtime review not finished).

## Next work, in this order
1. In work: vanilla combat (slots, resistance, carry weight, medkit, hit chances, Astartes), weapon variety, rare heavy
   gear on ordinary guards, one over-strong relic; behaviour given to squads (second install).
2. First session on the current build: tools/session_report.py; compare combat signs.
3. The world reacting (townsfolk flee or call guards, night danger, formations, money sinks): reads in progress.
4. Postponed: world phases made visible; T-019 step 4; plugin log copy through a temp file.
- World decline over years is a possible outcome, not a defect (playtest word 27.11).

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
