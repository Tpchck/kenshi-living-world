# State

Installed 2026-11-28 22:05: code of commit 51b2588. mods.cfg 667. Snapshot before:
backup/releases/20261128_220556_pre_install; campaign copy backup/saves/20261127_045827_pre_install. No session since
26.11 (CRASH 23:03:35 in a Platoon method about 1 s after a second in-session reload; SquadAutonomy was updated that
morning: first suspect). Signs need a new Castaway game. No sign read yet: T-017..T-020, T-022..T-025 and this install.

## Now (29.11)
Playtest word 29.11: no builds, installs, full checks or independent reviews until the build is finished; then one final
pass (verify, review, install). Everything below is committed, nothing is built or installed since 22:05 of 28.11.
Criminal world (ADR 0013): six primarch start, robbers take cats, NPCs wield their best carried weapon, road hunters
arrest by tier, street checks, 900 posters, NPCs cut organs and limbs from the defeated (KMM_Cut). Reviewed once: weapons,
cut. Data queue wave A (docs/ideas/synthesis.md) written whole, A01-A19, none reviewed. Gang fates after a fallen chief
(ADR 0014, 18 gangs). Astartes pass every Greenlander condition and draw wary lines. Modules report why nothing happened;
the report reads new world signs from the newest save (tools/data_signs.py). Runtime repairs R4, R7, R9, R10, R12.
Final pass must check: lore of gang join hosts, successor names, frontline wars, famine column, Hikari town, blueprint
ruins (no lore check yet); bar_caps/pa_zone/visitor_strength over the new squads; guard_bars after race_unlink; the
mods.cfg check failing on "Expanded Vanilla Armor boots_n.dds"; test_stale_pointers and test_t2_gov fail without
generated files; test_outlaws "manhunt patrol" failed once.
Unproven in game: amputate, NPC kill and first-aid orders, weapon moves, arrest by road hunters, searches between NPCs,
TAKE_MONEY on a short wallet, world state "run lua script" (gang fall), ws_set for gang states. Signs: docs/modules.
Installed combat is not vanilla (third-party layer): 5 attack slots, Toughness resistance +-0.85, carry person 80, kit
drain 36, base block 85; the withdrawn vanilla_combat parts are off. XP curve 5/30 kept (ADR 0012).
Open in the map: sight and hearing distances, civilian flight, squad destinations, what a beaten squad does next, units of
bleed, clot and kit use. Paused: faction temper, extortionists (git stash "paused 27.11"); behaviour given to squads off.

## Next
1. Finish the build: turf and market wars (ADR 0013 stage 8), herd and war news only with a real effect, one salvage
   entry per body. Delivery of prisoners and tracking wait for proof that travelling squads arrive; covered face: ask.
2. Final pass on the word: verify_all, one review of runtime modules, install with the game closed.
3. First session on that build: tools/session_report.py.
## Course
ADR 0008 (mechanics and NPC behaviour first), 0004 (P5), 0005 (save compatibility lowest), 0006 (tone), 0007 (done,
proposed). The one restart window for save-breaking changes: not opened. Lore: docs/LORE.md, docs/LORE_CASTAWAY.md.

## Open problems
- First-call probes (persist_unloaded, held_unloaded, held, vs_player, cap_remove, held_hands): a lock file in state/
  after a session = that call crashed.
- Not seen in game: robot limbs from squad vendors on non-traders; the marker faction still taking relation 100.
- Compass checked in data (north = negative z): closed. Uneven building cost: a third-party price mod moved vanilla
  factions to 10-20 while mod cities keep 1-3 (price scale: ask first). Contraband: the stock model bans the whole drugs
  category, data bans per item (check/open-problems-data.md). One reachable store holds 1,000,000 past the cash cap.
  T-009 weapon monotony; the buyer in the south; cartel names. Third-party noise: NORMAL.dds, FallDamage, SquadAutonomy.
- Harvest menus (ref/harvesting.md): two "Salvage Parts" entries on robot persons, crabs counted as robots, organ cutting
  allowed on own characters. Fix with ADR 0013 stage 5.
- [?] Which affectRelations overload the ripple reaches: the before/after relation line in debug.log decides.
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
