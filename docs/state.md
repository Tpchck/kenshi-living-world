# State

Installed 2026-11-26 05:26: main e13bdc0 + this status commit (wave 25-26.11: T-004, T-006..T-014; 166 commits since 8b2fc3b). mods.cfg 668. KMM_Native 2.7.0.
Snapshot before install: backup/releases/20261126_052612_pre_install.
Build: errors 0; verify_all OK, 134 tests, 1 warning (test_fates flaky under parallel load, repeat passed).
Runtime modules (34 KMM_Gov names): all on (`rules/features.json` runtime_off). Build switches off: none.
Last analysed session: 2026-11-24 10:26..11:41 (before this wave; details in git history of this file). Nothing of this wave has been in game.
Next signs come from a new game (ADR 0005): Castaway start, the owner's normal play.

## Course
- ADR 0004 (P5 shelter under pressure, gear by place and role), 0005 (save compatibility lowest), 0006 (tone: warbands,
  post-apocalypse and cyberpunk in one world). Lore canon: docs/LORE.md; the start: docs/LORE_CASTAWAY.md.
- Scope frozen until the first playtest after this install (plan 25.11); fix waves by signs only.

## Tasks (all in this install; status "installed 26.11, signs pending" unless noted)
| id | what | signs to read (tools/session_report.py groups them) |
|---|---|---|
| T-004 | one registry for persistent squads | `persistent` lines, no double owner, Nemesis release |
| T-006 | gear by place and role, relics remote, lore profiles | save: no RELIC/T5/PA in bars and staff; profiles 45/45 in build |
| T-007 | quiet towns: fights in the walls measured, columns/sieges/racket outside | `town fight` line, siege outside the walls |
| T-008 | KO hold native, Ore on vanilla mining | `KO release ... native>0`; Ore `mines=` `linked=` > 0, vein depletion |
| T-009 | wardrobe and loot v2: culture loot groups, shops, lairs | save gear freq vs corridor (gear_map freq_compare) |
| T-010 | duplicates one owner, relation deltas, capture news | RELSYNC delta writes, cohab floor, capture news line |
| T-011 | lore fit: names, stubs, copies | no foreign names (build names_audit = 0) |
| T-012 | races, children, slots, tribes | save: race slots, tribe squads |
| T-013 | blocks D (gear by place in spawns), E (elite gate guards), F (sieges at the walls); off-world squads keep to remote zones | `gear by place:` lines, `off-world template keeps to remote zones`, `elite gate` |
| T-014 | story pace ~1.25 y/cycle; recurring falls; cyber layer; strongbox + UC recovery party; barge wreck + convict talk; one lore canon | first quiet ends day 85-100; strongbox in the leader's pack; recovery party campaign; limbs on raiders/hunters; wreck at (19395, 47340) |

## Open problems
- Not seen in game: robot limbs roll on NPC, squad vendors as loot on non-traders, placed type-9 wreck debris and its
  y=168 (start ground ~175), UC town culture "illegal goods" (fcs.def says town culture may be price only).
- Recovery party has no "days after start" field: the range gate (4-12 km, nearest UC town ~35 km) is the only delay.
- Strongbox: no engine condition "item gone"; the campaign ends by range, repeat limit or the party's death.
- Skeleton/remote/tech lairs have no limbs (loot_places lair cultures: 7).
- T-009: weapon monotony and ruins by faction nearness open; T-006: role-ceiling overshoot report-only.
- RelicRace containers: isAContainer=0 with storage=207 (T-008 step 2 checks).
- Conductor world snapshot (rules/conductor_world.json, 19.11) behind the game data; refresh task not written.
- Third-party noise: NORMAL.dds FourCC (2810262017), FallDamage log spam, SquadAutonomy save file x2.
- Flaky under parallel verify: test_fates, test_links2, test_u1_native, test_nemesis; pass alone.
- Ideas after the playtest (LORE_CASTAWAY "Замыслы"): the buyer in the south; cartel names.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov clock.
