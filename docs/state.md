# State

Installed 2026-11-28 21:28: build of commit e840962. mods.cfg 667. Installed files equal the build (552). Snapshot before:
backup/releases/20261128_212838_pre_install; campaign copy backup/saves/20261127_045827_pre_install. verify_all OK, 154
tests, 1 warning (Personalities EXPANDED 3704539745 changed). No session since 26.11 (CRASH 23:03:35 in a Platoon method
about 1 s after a second in-session reload; Steam had updated SquadAutonomy that morning: first suspect of a new crash).
Signs need a new Castaway game: "Ordo Hermeticum" refers to the removed raid records (ADR 0005, 0012).
No sign read yet: T-017 (debug.log "load gate: closed" with a growing epoch, "held hands valid k/n"), T-019, T-020,
T-018, T-022..T-025; this install: weapon variety, rare heavy gear on guards, capped crown, start healing kit, deeds need
a real blow, fate-of-the-beaten log ("rout:", "fate:" lines).

## Now (28.11)
Understand before changing (ADR 0011). Done: the game map (docs/vanilla/map.md), numbers checked against the data
(docs/vanilla/check/), our changes set against the map (check/our-changes-vs-map.md), review (check/review-uninstalled.md).
ADR 0012: raid copies for big bases removed, crown cap installed, XP curve 5/30 kept (watch growth per game day); run
fatigue unanswered, unchanged. Combat is as before the install: third-party values (5 attack slots, Toughness
resistance +-0.85, carry person 80, kit drain 36, base block 85); the withdrawn vanilla_combat parts are off.
Open in the map: sight and hearing distances, civilian flight, squad destinations, what a beaten squad does next, units
of bleed, clot and kit use; large Steam guides refused (429).
Paused, out of the tree: git stash "paused 27.11" (copy logs/paused_work_2711_evening.patch): faction temper,
extortionists, race rules. Behaviour given to squads stays off.

## Next
1. Review should-fix: relation ripple out of the engine callback under a probe with before/after values; deeds lose
   captures and late events without a melee hit; a switched-off fate probe says unknown; one reader for "caught".
2. NPC behaviour: where an existing vanilla mechanic can connect a broken loop (analysis, then the gate).
3. First session on this build: tools/session_report.py.

## Course
ADR 0008 (mechanics and NPC behaviour first), 0004 (P5), 0005 (save compatibility lowest), 0006 (tone), 0007 (done,
proposed). The one restart window for save-breaking changes: not opened. Lore: docs/LORE.md, docs/LORE_CASTAWAY.md.

## Open problems
- Untraced engine calls under first-call probes: persist_unloaded, held_unloaded, held, vs_player, cap_remove,
  held_hands. A lock file in state/ after a session = that call crashed.
- Not seen in game: robot limbs from squad vendors on non-traders; the marker faction still taking relation 100.
- Compass checked in data (north = negative z): closed. Uneven building cost: a third-party price mod moved vanilla
  factions to 10-20 while mod cities keep 1-3 (price scale: ask first). Contraband: the stock model bans the whole drugs
  category, data bans per item (check/open-problems-data.md). One reachable store holds 1,000,000 past the cash cap.
  T-009 weapon monotony; the buyer in the south; cartel names. Third-party noise: NORMAL.dds, FallDamage, SquadAutonomy.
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
