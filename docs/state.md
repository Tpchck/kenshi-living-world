# State

Installed 2026-11-28 22:05: code of commit 51b2588 (data as e840962 plus the Shek rumour line; relation ripple, deed
evidence and fate log fixes). mods.cfg 667. Installed files equal the build (552). Snapshot before:
backup/releases/20261128_220556_pre_install; campaign copy backup/saves/20261127_045827_pre_install. verify_all OK, 154
tests. No session since 26.11 (CRASH 23:03:35 in a Platoon method
about 1 s after a second in-session reload; Steam had updated SquadAutonomy that morning: first suspect of a new crash).
Signs need a new Castaway game: "Ordo Hermeticum" refers to the removed raid records (ADR 0005, 0012).
No sign read yet: T-017 (debug.log "load gate: closed" with a growing epoch, "held hands valid k/n"), T-019, T-020,
T-018, T-022..T-025; this install: weapon variety, rare heavy gear on guards, capped crown, start healing kit, deeds need
a real blow, fate-of-the-beaten log ("rout:", "fate:" lines).

## Now (29.11)
Playtest word 29.11: no builds, installs, full checks or independent reviews until the build is finished; then one final
pass (verify, review, install). Everything below is committed, nothing is built or installed since 22:05 of 28.11.
Written ahead of the final pass (ADR 0013, docs/decisions/0013-criminal-world.md): start of six primarchs (Astartes
Elite, bounties 18000-30000, ready posters); robbers take almost all cats and more bandits loot; NPCs take the best weapon
they carry; road bounty hunters arrest by bounty tier (not in towns, not hired); rare street checks and face recognition by
town patrols; a wall of 900 frozen wanted posters; NPCs cut organs and chosen limbs from the defeated, hunters and slavers
bandage prizes (KMM_Cut, Cannibal, Fogmen and Fishmen eat, skeletons never); Astartes Elite part health x1.5 and the short
creator race list. Reviewed once: weapons, cut; not reviewed: robbery, street, poster wall, hunters (data, one review
done before late edits).
Also written (data queue, docs/ideas/synthesis.md wave A, none reviewed): contraband per item; Astartes pass every
Greenlander condition and draw wary lines; modules report why nothing happened; liberator and border war patrols, land
after fallen leaders; frozen town states and the Hikari quest freed; bounties on slaver captains, blueprints findable;
caravans end with their boss, strongholds send squads, herds, tax collectors, town production from real buildings.
In work: gang fates after a fallen chief (docs/decisions/0014), peer warbands and metal limbs, data signs in the report.
Not started: wave A rows for Reactive World successors; runtime repairs (synthesis M1).
Unproven in game: amputate, NPC kill and first-aid orders, weapon moves (hasItem, section add), arrest by road hunters,
searches between NPCs, TAKE_MONEY on a short wallet. Signs per module in docs/modules (cut.md, traces.md, stream-living.md).
Installed combat is not vanilla (third-party layer): 5 attack slots, Toughness resistance +-0.85, carry person 80, kit
drain 36, base block 85; the withdrawn vanilla_combat parts are off. XP curve 5/30 kept (ADR 0012).
Open in the map: sight and hearing distances, civilian flight, squad destinations, what a beaten squad does next, units of
bleed, clot and kit use. Paused: faction temper, extortionists (git stash "paused 27.11"); behaviour given to squads off.

## Next
1. Finish the build (this file's list: delivery of prisoners to police and tracking wait for the proof that travelling
   squads arrive; law per item for drugs; turf and market wars; covered face: ask first).
2. Final pass on the word: verify_all, one review of runtime modules, install with the game closed.
3. First session on that build: tools/session_report.py.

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
- Harvest menus (ref/harvesting.md): two "Salvage Parts" entries on robot persons, crabs counted as robots, organ cutting
  allowed on own characters. Fix with ADR 0013 stage 5.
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
