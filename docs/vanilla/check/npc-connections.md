# NPC loops that are broken or thin, and the vanilla lever that could connect them

28.11. Analysis only. No code, data or game file was changed; no build, verify or git state command was run.

## How the counts were made
- World = gamedata.base, Newwworld.mod, Dialogue.mod, rebirth.mod, then the 667 lines of the installed mods.cfg through
  tools/kmod.py (strict apply). KMM_* files come from the repo build/ folder (built 28.11 21:22, the build being installed).
  Check against ref/ai-packages-data.md section 9: AI_PACKAGE 526, AI_TASK 183, FACTION 379 match.
- "Placed" = a SQUAD_TEMPLATE named by a biome spawn or nest, town residents, bar or roaming squads, a campaign's squads or a
  faction list, and holding a package: 2662 of 4213. "Road" = a biome homeless spawn. "Fighting" = NPC class of the first
  member is law, military, slaver, bandit or adventurer. "Road fighting" = 483 templates.
- A template "has" a task when any package of its stack holds it (inherited ones included, matched by task type). The engine
  runs one package at a time, so "has" overstates. Counts are templates, not spawn frequency, and include world-state variants.
  Member-level AI Goals add no rescue task to any road fighting template (checked).
- Nothing below has been seen working in game. "unverified" marks claims about engine behaviour.

## Read this first: three defects in the switched-off and paused work
1. brains.downed_pickup hands only SCAR "Find and help" (FIND_AND_RESCUE). 25 of its 32 target packages hold no put-down or
   bed task (types 169, 106, 148). 370 road fighting templates would pick up and have no task anywhere in their stack to put
   the body down. What a carrier then does is unverified (he may carry without end, slowed by weight 80). Every carrier of
   this task type in today's build also has the chain: the third-party "addon- rescue squad" holds 105 + 106 + 148 + 169 + 142.
2. brains.gate_open ("Make sure gates are open for new travelers", 5025163-SCAR's Better ai for NPCes.mod): no placed template
   has it today; it would reach 72 gate squads. It pulls against P5 (siege at the walls). Whether it lets gates close on an
   alarm is unverified. Keep it off.
3. Paused cruelty swaps are nearly empty in this world: "marauders" reaches 14 placed templates (5 are Crab tournament squads),
   "slaver_guards" 1 (manhunter barracks), "reaver_loot" 1. Most bandit and slaver squads already hold the tasks.

## Ranked list (player-felt value over risk)

### 1. Town and police guards help the wounded and bed them (brains.guard_help only)
1. Loop: fight at the gate, wounded, carried to bed, back on duty (GP s4; P5). Noticed: after the usual early fight near guards,
   town squads carry their own to beds.
2. Vanilla: goals "Find and rescue", "Find and put in bed" and allied gate guards bandaging (ref/npc-behaviour.md "After a
   fight", from unopened excerpts, and "Guards"; map s14). Vanilla data has pickup of every fallen member (105) on 0 of 959
   templates, leader pickup on 19, bed task on 3 (checked).
3. Build: 375 placed templates already carry 105, mostly shops, building residents and gate guards, through "addon- rescue
   squad". Of the 20 target packages 9 already hold 105 and 13 hold 148. 11 would gain 105 and 7 would gain 148; 80 placed
   templates gain at least one (57 town placements). Largest gains: "Guard town" (28 users), "Guard military patrol base" (17),
   "guard town - lawful arrests" (17).
4. Records: AI_TASK "Find and help" 5025162-SCAR's Better ai for NPCes.mod and "Find and put in bed"
   5025161-SCAR's Better ai for NPCes.mod, into Squad / Squad2 goals of the listed packages. Data only, no new record. Already
   written (item switch).
5. Risks: player squad packages are skipped by the builder; contract packages are not targeted. Whether an allied player
   character counts as a "buddy" (fcs_enums.def: "pickup wounded buddies") is unverified; if it does, this touches the player's
   squad and needs a plain question. No known crash or refused item. Whether a changed package reaches squads already in a save
   is unverified.
6. Sign: save, GAMESTATE_CHARACTER "carrying" true on a non-player character in a town guard platoon, the carried one of the
   same faction (matching the carried hand carryingS/CS/I to a character is not yet written; no tool does it). Baseline in the
   save "Ordo Hermeticum": 0 of 414 characters carrying.

### 2. Retreating raiders take all their fallen, not only the leader
1. Loop: raid, losses, retreat, survivors bring the wounded home (GP s12; P3, P4). Noticed: after a beaten raid fewer raiders
   are left lying at the walls.
2. Vanilla: retreat packages carry the leader and put the carried down; "Retreating" goals; rest and refill are not described
   (ref/npc-behaviour.md "How a beaten squad recovers"; ref/ai-packages-data.md s5b, s7.3).
3. Build (about 457 campaigns reachable by faction list or trigger links; approximate): retreat leader package is "Retreat and
   refresh" 165, "Casual Raid Retreat [passive]" 115, "Retreat and DONT loot food" 39, "Normal Raid Retreat [passive]" 20: 339.
   All four hold leader pickup plus a bed or put-down task, none holds 105. No placed template uses any of the four as an
   ordinary package, so the change stays inside campaigns (the KMM shelter copy is a separate record).
4. Records: AI_TASK 5025162-SCAR's Better ai for NPCes.mod into "Squad AI Goals" of RETREAT_AND_REFRESH (that is its sid),
   62933-rebirth.mod, 30-CrunkTweakCompilation.mod, 17917-gamedata.base. Data only, no new record. New: not in brains.
   "Cannibal Raid Retreat" 2663-gamedata.base (115 campaigns, no rescue task at all, also an ordinary package of 91 placed
   templates) is left out.
5. Risks: fewer prisoners and less loot for the player after a raid (NPC behaviour, but the player's gain changes; say so when
   proposing). "retreat AI others" is empty on nearly all campaigns, so which squads of a raid run the retreat package is
   unverified. Developer notes record past faults with early or looping retreats. A raid party slowed by bodies is unverified.
6. Sign: save taken after a raid, "carrying" true in the campaign faction's platoons. Indirect and timing-dependent; no log line.

### 3. Road squads pick up their own fallen (brains.downed_pickup, revised)
1. Loop: NPC fight, knockout, carried by own side or left to bandits, slavers, eaters (map s4, s14; ADR 0009 "loyalty to the
   pack"). Noticed in every road fight: patrols and caravans stop leaving everyone but the leader behind; fewer free bodies.
2. Vanilla: the map says squads "pick up and carry off the fallen, bandage their own" (map s14, excerpt-based). The data gives
   vanilla "Patrol map (short range)" only Medic: no pickup (checked). "Wandering from town to town" has "carry wounded slaves"
   and "put down when able". The two sources are not reconciled.
3. Build: road fighting 483: all-member pickup 0; any rescue task 69 (leader pickup); Medic 468. Campaign fighting 144: 105 on
   5. downed_pickup covers 441 of 483 road and 100 of 144 campaign fighting templates (774 placed templates gain; 32 packages).
4. Records: AI_TASK 5025162-SCAR's Better ai for NPCes.mod TOGETHER WITH vanilla "Place person so he can walk"
   3391-gamedata.base (type 169, urgent), same categories, wherever the stack lacks it. 169 puts down only those who can walk;
   a safer first slice is the packages that already have a put-down task (7 of 32, wandering ones among them). Data only. The
   revision needs a small stream change.
5. Risks: highest of the three. Engine behaviour of 105 on a moving squad is unverified. Leave "Slaver Wandering" (capture,
   cage and carry-slave goals) and "Cannibal patrol" 2674-gamedata.base (kidnap and cage, 91 templates) out of the first
   slice: the grant weight is capped only under fight goals, not under capture duties, and how the two compete is unverified.
   Carried weight 80 slows the carrier. Same open question on allied player characters as item 1. Fewer lootable and
   capturable NPCs.
6. Sign: save, NPC "carrying" true on road patrol or caravan platoons, same faction. The KMM_Self "fate: ... -> carried" line
   is NOT this sign: it follows squads with nobody standing, so a carrier there is someone else.
Batch note: items 1 to 3 share one unproven lever. Per the rule against stacking unconfirmed behaviour, install 1 (plus 2 at
most), read the sign, then 3.

### 4. Civilians raise the alarm when they see an assault (brains.civil_witness)
1. Loop: crime or assault seen, alarm, guards come (GP s8; P5). Noticed: named peaceful residents no longer watch in silence.
2. Vanilla: "Civilians can raise the alarm" [cl 0.75.0]; whether civilians flee is NOT described (ref/npc-behaviour.md
   "Civilians, alarm"). Mechanism: DIALOGUE_PACKAGE event number 41 in the data (assault witness), actions CRIME_ALARM and
   RUN_AWAY (ref/ai-packages-data.md s7.4).
3. Build: the 67 listed characters (61 + 6) have no direct reaction in their own packages; they sit in 26 + 8 placed template
   entries (mostly campaign and town; overlap between the two groups not removed). Small reach. This pass did not count how
   many other peaceful characters lack a reaction.
4. Records: DIALOGUE 12566-gamedata.base "civ witness crime" and 18628-Dialogue.mod "Noble witnesses crime" through two new
   DIALOGUE_PACKAGE records. Data only.
5. Risks: more reactions to the player's own crimes (world law). New records: removal later needs a sid lock acceptance.
   The first dialog also makes them run, which rests on the undescribed half.
6. Sign: no reliable passive sign found (a bounty in a save does not say who raised the alarm). kmod confirms data only.

### 5. Looting and slave-catching swaps (paused "cruelty"), at its real size
1. Loop: beaten, then robbed or chained (map s4; ADR 0009 "warbands differ"). Noticed rarely.
2. Vanilla: bandits take gear or food; slavers pick up the unconscious (ref/npc-behaviour.md "Bandits", "Travellers and
   hunters"); "Patrol map (short range) LOOTING" and "Guard town - slave catching" are vanilla packages.
3. Build: see defect 3. Marauder candidates still without a loot task: 14 (Crab Raiders road 1, tournament 5, veterans 2; Dark
   Reavers scouts 3; Rebel Swordsmen 2; Skin Bandits 1). Starving Bandits already loot on 33 of 34 placed templates.
4. Records: 2672-gamedata.base swapped for 5201-gamedata.base; 3110-gamedata.base for 5460-gamedata.base. Data only.
5. Risks: low. The LOOTING twin in this build also carries a third-party weapon-looting task. A swapped package on a squad
   already saved may keep the old one (unverified). Drop the arena squads. Pet and player squads are excluded by the rule.
6. Sign: none dependable; platoon files showed no package field in this pass.

### Minor, near zero risk, small reach
Sleepers who cannot wake for a raid: 14 placed templates have a sleep task and no "get out of bed when in trouble"
(12607-gamedata.base): Steel Raiders 5, Holy Nation 4, five others. The common source is the third-party package
"worker resident mwmod". Data only; whether these sleepers stay asleep in a raid is unverified; no passive sign.

## Blocked: mechanic not described, or no lever
| loop | what the data shows | why blocked |
|---|---|---|
| Road bounty hunters arrest and cage the wanted | "Arrest bounties" 12587-gamedata.base sits on 81 placed templates, nearly all town guard or police packages; road fighting 0 of 483 (vanilla 30 of 959 templates hold it). Bounty Hunter road templates 5337-gamedata.base (34 biomes) and 95749-rebirth.mod (5) have none; their bounty-spotted dialogs give ATTACK_CHASE_FOREVER, no ARREST_TARGET. 887 characters have a bounty chance, 281 road templates hold one | The guides say hunters "chase to cage"; how and where they deliver is not described, and a package HUNT_BOUNTIES away from town is unverified. 5337 shares "Wandering from town to town" (158 placed templates), so it needs a new package copy (with 2620-gamedata.base, cage task). The Castaway six start with bounties (20000, 3000, 1500), so it would hit the player hard (world law, not a spawn for the player). Describe first. Highest-value item once proven |
| Law road patrols take the beaten to jail | 50 placed Holy Nation, United Cities and Shek road templates, 33 on the plain patrol; cage task on 2, arrest on 0 | Vanilla data is built the same way; arrest on the road runs through dialogue. No cage on the road. Not shown to be broken |
| A beaten squad rests and refills | "Retreat and refresh" and the KMM shelter already walk it home | Rest time, destination and refill are not described |
| A faction frees its own captured | "liberate captives" is on occupy, anti-slaver and assault packages | No task targets own captives only; effect on the player's prisoners unverified |
| NPC captives escape | 3 vanilla escape tasks | Not described for NPC against NPC; lever unverified |
| Bar squads join a town's defence | 622 placed bar templates, 272 hold Protect allies, 213 in the squad list; "hang out in a bar" has an empty squad list, in vanilla too | Whether members then follow the leader's goals is unverified; the brawl report is an unverified forum excerpt; may add fights inside walls (P5) |
| NPC sieges of NPC towns, revenge by memory | campaigns exist | No data lever shown (engine/data-fcs.md s5, marked unverified); memory is runtime only (lastGuyWhoDefeatedMe, observation committed) |
| Civilians flee a fight | RUN_AWAY dialogue action exists | Not described |
| NPCs repair their skeletons (brains.skeleton_repair, 127 placed templates would gain) | task exists, third party | NPC use of repair is not described; gate step 1 is not passed |
| Military formation for seven factions (brains.formation) | faction flag | Not a broken loop; includes Mercenary Guild and Bounty Hunters (hired fighters: ask first, review note N3) |

Not proposed: surrender, mercy, finishing blow, scaling or spawns for the player, order logic over the player's squad,
attack slots, game settings (docs/decisions/README.md).

## Already connected: do not rebuild
| loop | evidence in the merged data |
|---|---|
| Bandage own side | Medic on 468 of 483 road fighting templates |
| Slavers capture, cage, haul | Slave Traders mobile (road, roaming, campaign) 12 of 12 for capture, cage and carry; Manhunters 5 of 5; Slave Hunters 2 of 2 |
| Eaters carry off | Skin Bandits mobile 8 of 9 kidnap and cage; Fogmen 10 of 18; cannibal patrol package holds urgent kidnap |
| Looting the field | loot-the-dead on 241 of 483 road fighting templates |
| Scavengers come to a battlefield | 229 placed templates have a non-zero blood smell mult (a few negative), 104 hold the smell-hunting task, 148 hold an eat-bodies task (vanilla: 16 templates with the mult). Effect of the mult without the task is unverified |
| Strangers bandaged | "heals strangers" on 69 of 379 factions (vanilla 21 of 103) |
| Flight | 94 of 379 factions have non-zero flee ratios, plus KMM_Self. The paused exact-ratio block is tuning of a working loop, not a missing link |
| Shelter after losses | KMM Retreat and refresh (installed; no sign read yet) |

Side note: docs/modules/data/stream-castaway.md calls bounty hunters the top roaming spawn of Flats Lagoon; in this merged
world template 5337 has weight 5 of 102 there. Rank among the other entries was not checked.
