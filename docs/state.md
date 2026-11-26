# State

Installed 2026-11-26 12:39: main 0055824 + this status commit (wave 25-26.11 + T-015, audit and lore check 26.11). mods.cfg 668. KMM_Native 2.7.1.
Snapshot before install: backup/releases/20261126_123917_pre_install.
Build: errors 0; verify_all OK, 136 tests (strongbox and wreck tests gone with them).
Runtime modules (34 KMM_Gov names): all on (`rules/features.json` runtime_off). Build switches off: none.
Last analysed session: 2026-11-24 10:26..11:41 (before both waves). Nothing of T-004, T-006..T-015 has been in game.
Next signs come from a new game (ADR 0005): Castaway start, the owner's normal play. `tools/session_report.py` section
"волна 26.11 (T-014, T-015)" reads the new signs.

## Course
- ADR 0004 (P5 shelter under pressure, gear by place and role), 0005 (save compatibility lowest), 0006 (tone: warbands,
  post-apocalypse and cyberpunk in one world). Lore canon: docs/LORE.md; the start: docs/LORE_CASTAWAY.md.
- Scope frozen until the first playtest after this install; fix waves by signs only.

## Tasks (all in this install; "installed 26.11, signs pending")
| id | what | signs to read |
|---|---|---|
| T-004 | one registry for persistent squads | `persistent` lines, no double owner, Nemesis release |
| T-006 | gear by place and role, relics remote | save: no RELIC/T5/PA in bars and staff |
| T-007 | quiet towns | `brawl ... in_town` lines, siege outside the walls |
| T-008 | KO hold native, Ore on vanilla mining | `KO release ... native>0` / `KO native hold confirmed`; Ore `mines=` `linked=` > 0 |
| T-009 | wardrobe and loot v2 | save gear freq vs corridor (gear_map freq_compare) |
| T-010 | duplicates one owner, relation deltas | RELSYNC delta writes, cohab floor, capture news |
| T-011 | lore fit: names | names_audit = 0 (now with unexplored and display names) |
| T-012 | races, children, slots, tribes | `tribes:` lines; save race slots |
| T-013 | gear by place, elite gate, sieges at walls | `gear by place:`, `off-world template keeps to remote zones`, `elite gate` |
| T-014 | pace ~1.25 y/cycle; cyber layer; canon (strongbox, recovery party, wreck removed 26.11) | report: robot limbs in NPC squads; first quiet ends ~day 60-110 |
| T-015 | the world the player sees; the start that failed silently (audit 26.11) | VISIBILITY pct well above 5.6 (roadj apart), road delivery spoken, elite_seen only with a seen squad, no Stock slow quantum > 16 ms |

## Open problems
- Lore check 26.11 (owner): the Castaway canon was written without a check against the data. Removed: the Dust Bandit
  nest, raid, camp and Hub bar rivals (left from the 21.11 Hub start), the barge, the magistrate's strongbox (50 000 cats as
  money again), the UC recovery party, the wreck and its talk; "UC police in Flats Lagoon" was wrong (Tech Hunters'
  mercenary police). Rule now: a lore or design idea passes an independent check against the data before it becomes a task, data or doc.
- World reference (26.11): `tools/world_ref.py q TEXT` from data/world_ref.json, written by every build. Lore check of
  LORE.md and STORY.md done (no new falls in the scramble phase, wear = faction parts, no cartels, no WHF; one rumor line of
  a new fall removed); LORE_FACTIONS.md and WH_LAYER.md marked as old snapshots.
- Untraced engine calls, each under its own first-call probe: setPersistentSquad(false) on an unloaded platoon
  (persist_unloaded), Platoon.imprisoned unloaded (held_unloaded), held reads (held), campaigns vs player (vs_player),
  removeItemAutoDestroy on a character (cap_remove). A lock file in state/ after a session = that call crashed.
- Ore level write `_resourceMiningLevel` and "unowned" = getFaction() nil are untraced; nodes rise only when someone works a mine.
- Not seen in game: robot limbs from squad vendors on non-traders; the marker faction with "not real" still taking
  relation 100 from the start (save 24.11: not-real Wildlife/Drifters keep non-zero relations).
- After the playtest: expensive trade items in bar/loot lists (Second Empire Liquor 20 833, Iron Hound kit 70 000; economy
  outlier check by value per kg); town artifact max raised by Towns Expansion; building cost mult 10-20 (Realistic Property
  Prices); limb price cap vs 0.3 margin; Castaway bar rivals only hang out; conductor save state rewritten in full each save
  (sparse rel would cut ~55 %); shop lists one per 49 traders; T-009 weapon monotony; the buyer in the south; cartel names.
- Third-party noise: NORMAL.dds FourCC (2810262017), FallDamage log spam, SquadAutonomy save file x2.
- Public repo: 24 merge messages "worktree-agent-..." and "reviewer agent" lines in docs/tasks are not pushed; rewrite
  before the next push (owner's word).

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov clock.
