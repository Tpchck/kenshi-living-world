# State

Installed 2026-11-27 13:55: main c8ce7b9. mods.cfg 667. KMM_Native 2.7.2. Snapshot: backup/releases/20261127_135508_pre_install.
Campaign copy: backup/saves/20261127_045827_pre_install ("Ordo Hermeticum" unchanged since). verify_all OK, 147 tests,
1 warning. Offline replay of the saved state, 60 days: no Lua errors (the engine is not part of it). Steam updated
SquadAutonomy 27.11 08:08, after the 06:14 install: first suspect of a new crash. verify_all 28.11: OK, 155 tests,
Personalities EXPANDED (3704539745) changed since the install. Last analysed session 26.11
22:39..23:03: CRASH in a Platoon method about 1 s after a second in-session world reload.
No sign read yet: T-017 (debug.log "load gate: closed" with a growing epoch, "epoch N: held hands valid k/n", no new
crashDump after an in-session load), T-019, T-020, T-018, T-022..T-024 (new game), T-025 (signs in the task file).

## Now (28.11)
Understand before changing (docs/decisions/0011). Done: the game map (docs/vanilla/map.md); numbers checked against the
data and ref files corrected (docs/vanilla/check/); our changes set against the map (check/our-changes-vs-map.md: 58
rows, 10 match, 21 differ, 27 outside; 4 open questions: XP curve, run fatigue, large-base raids, crown cap). No design,
data or runtime changes and no installs.
Open in the map: sight and hearing distances, civilian flight, squad and caravan destinations, what a beaten squad does
next, per-second units of bleed, clot, blood return and kit use; large Steam guides refused (429).
Installed combat is not vanilla (third-party layer): 5 attack slots, Toughness resistance +-0.85, carry person 80, kit
drain 36, base block 85. Ours and installed: XP curve 5/30 (vanilla 10/25).
Neither HEAD nor the tree may be installed (check/review-uninstalled.md): HEAD has the withdrawn vanilla_combat parts on;
the tree holds paused work (faction temper, extortionists, race rules; copy logs/paused_work_2711_evening.patch). build/
is from 27.11 15:27 with HEAD's returns, not the installed set.
Committed, not installed, reviewed OK: weapon variety, rare heavy gear, crown relic, start healing kit, behaviour to
squads (off), fate-of-the-beaten observation, relation fix. Should-fix: queue the relation ripple out of the engine
callback and log values before and after; deeds lose captures and late events without a melee hit; a switched-off fate
probe must say unknown; one reader for "caught".

## Next
1. Playtest questions from the comparison (own settings and own-squad feel), one plain question each.
2. ADR 0009/0010 lines the map does not support; keep, change or drop each paused and committed item.
3. Before any install: vanilla_combat parts off in their own commit, paused work set aside, rebuild from a clean tree.
4. First session on the current build: tools/session_report.py.

## Course
ADR 0008 (mechanics and NPC behaviour first), 0004 (P5), 0005 (save compatibility lowest), 0006 (tone), 0007 (done,
proposed). The one restart window for save-breaking changes: not opened. Lore: docs/LORE.md, docs/LORE_CASTAWAY.md.

## Open problems
- Untraced engine calls under first-call probes: persist_unloaded, held_unloaded, held, vs_player, cap_remove,
  held_hands. A lock file in state/ after a session = that call crashed.
- Not seen in game: robot limbs from squad vendors on non-traders; the marker faction still taking relation 100.
- Contraband is by whole category (Holy Nation bans every drink; only Hashish is illegal in data): needs per-item.
- Rumour direction takes north as negative z: unverified. Uneven building cost multipliers; T-009 weapon monotony;
  the buyer in the south; cartel names. Third-party noise: NORMAL.dds FourCC, FallDamage spam, SquadAutonomy x2.
- [?] Which affectRelations overload the ripple reaches: unverified; before/after values in the log will decide.
- Public repo: local history not pushed; clean-up rehearsed on a copy (logs/history_scrub_treef.py). Push only on the
  playtest word.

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
