# Our changes against the described vanilla map

Lua and plugin files named here belonged to the original-engine layer (readable at the tag `v1.3-original`).

Evaluation, step one (docs/decisions/0011, order of work, step 3). Written 2026-11-28. Description only: no row proposes a
change, no row proposes a value. Nothing in the game, data or runtime was touched to write this page.

## How to read this page

Map files (docs/vanilla/): M = map.md, BC = ref/body-combat.md, EB = ref/economy-base.md, FW = ref/factions-world.md,
PC = ref/places-creatures.md, NB = ref/npc-behaviour.md, CA = combat-and-ai.md, BS = body-and-survival.md,
PR = progression-and-races.md, GP = gameplay-pipeline.md. "§" is the section number inside that file.

Number marks:
- (mn) = map number, unchecked here. Other readers verify map numbers against game data in docs/vanilla/check/*-check.md;
  this page does not repeat that. A number marked (mn) may change when those pages land.
- (fp) = a number the first-pass notes (CA, BS, PR) call "game files". Still unchecked here.
- (bn) = build number, read from rules/, a test fixture or docs/generated/LEVERS.md (a snapshot of 11.11). The constants
  of group A were then checked against the installed files (next section); other (bn) numbers were not.

State of a row:
- INST = installed, main c8ce7b9 (27.11 13:55) or earlier.
- COMM = committed after c8ce7b9, not installed.
- PAUSE = only in the working tree (logs/paused_work_2711_evening.patch; the patch and the tree diff are both 717 lines).
- MERGE = a third-party layer inside the merged build, not our change.

Verdict: MATCHES = the map describes the same thing and the build agrees. DIVERGES = the map describes it and the build
differs. OUTSIDE MAP = the map does not describe it (mechanic, item, race or number), so there is nothing to compare with.

Owner column: "ASK OWNER ALONE (S)" = a menu or plugin setting the player tunes (map M §12 lists chance of death, global
damage multiplier, hunger time, dismemberment, squad size and number; the plugin file holds attacker slots and squad limits).
"ASK OWNER ALONE (F)" = it changes how the player's own squad fights, heals, carries, wears gear or grows (the "whose side"
step of the order of work). Asked plainly and on its own; no value is proposed here. "no" = NPC and world side, or already
the owner's own word.

Loop = the pipeline section (GP §N) or map section the row feeds. "Player notices" is what shows in play, as far as the
numbers say; where it is my inference from the numbers it says so.

## Checked against the installed files (28.11)

Every CONSTANTS field of the installed load chain (mods.cfg, installed KMM_*) was compared with vanilla, with the last
writer of each. Confirmed for rows A1-A4, A6, A7, A9: attack slots 5, resistance +-0.85, carry person weight 80, medkit
drain 36, medic XP rate 20, attack chance factor 0.075, base block 85, block per 10 levels 5, stumble max 120, immediate
blood loss 0.35, clot rate 0.00525, extra blood loss 1.5, degeneration 2.025, blunt organ damage 0.125 (all written by
KMM_Merged, i.e. third-party content), squad limits 256/50/20 (CrunkTweakCompilation). Unarmed 0.55 (Great Anims Mod).
Other differences not listed in the rows: exposure 1.55/1.0 and night darkness 0.42 (MoodShadows), dismantle return 100%
(MEGA patch), minimum lockpick chance 0 (CrunkTweakCompilation), the Nitoryu fields. The XP curve is ours (row C28).
build/ on disk was built at 15:27 on 27.11, before the paused edit switched the combat returns off, so it holds the
committed returns and does not show the installed combat.

## Which of the marked questions are still open (lead check, 28.11)

Already settled, not to be asked again (docs/decisions/README.md refused list): A1 (attacker slots are the player's own
setting), A2-A5, A7, A8 (no return of combat balance to vanilla by default), A6 (damage, limb and hunger settings); A9
proposes no change; B7 has the playtest word recorded in its data note. Open: C28 (XP curve), C5 (run fatigue; the
installed cap is 12%, hard limit 15%), C11 (second raid campaign for a large base; it also touches the refused item
"scaling enemies to the player"), B6 (extra crown cap, committed).

## Counts

58 rows: MATCHES 10, DIVERGES 21, OUTSIDE MAP 27.

| group | rows | MATCHES | DIVERGES | OUTSIDE MAP |
|---|---|---|---|---|
| A. constants in the merged build (mostly third party) | 13 | 1 | 8 | 4 |
| B. committed after the install and paused work (ours) | 17 | 5 | 2 | 10 |
| C. installed (ours) | 28 | 4 | 11 | 13 |

Rows marked ASK OWNER ALONE: 15 (with C28, own-squad growth). Setting kind (S): A1 attackers per target, A6 wounds, A9 squad limits, C11 raids by base
strength. Own-squad feel (F): A2 toughness resistance, A3 body weight, A4a and A4b medkit use and medic training, A5 chance
to be hit, A7 block and initiative, A8 unarmed damage and experience, B6 crown relic, B7 start healing kit, C5 run fatigue.
Each is a separate plain question; none is bundled and none carries a proposed value.

## A. Combat, body and hunger constants in the merged build

Almost all of this group is third-party (MERGE): the Combat Tweaks layer and a few others moved global constants. Our
work here was a rollback (commit d1c8fb1, ADR 0008 step 1) that the owner's word of 27.11 later withdrew: it is on in the
last commit (every part enabled) and off in the working tree. Nothing of it is installed, so the installed build carries
the merged values below.

| # | item (state) | the map says | the build does | verdict | loop | player notices | owner | ADR |
|---|---|---|---|---|---|---|---|---|
| A1 | Attackers on one target (MERGE; rollback to 1 built in d1c8fb1, removed in 3ef3796) | One global slot plus race extras, limited 1-5 (BC §1; CA "How many attackers": global value 1 (fp)); "usually one humanoid strikes a target at a time" (M §3). BS says this is data, not a player setting | 5 (bn: max num attack slots, Combat Tweaks); the plugin option AttackSlots is -1 with override, so it reads that value (LEVERS §2). Install no longer writes the plugin file | DIVERGES | GP §4 first fights, §6 training, §12 raids | Up to five enemies hit one fighter at once; the map's fight is turn-taking, where crowds win by stagger and hits piling on one part (BC §1) | ASK OWNER ALONE (S): the playtest word calls it the player's own setting although BS calls it data | 0008 amendment 1; decisions/README refused list; 0010 "five attackers as set" |
| A2 | Toughness damage resistance, "veteran damage reduction" (MERGE; rollback COMM d1c8fb1 on at HEAD, off in tree) | Damage x(1 - r), r from -0.65 to +0.65 by Toughness: x1.65 at 0, x1.0 at 50, x0.35 at 100 (M §3, BC §1 step 4; files confirm +-0.65 (fp)) | +-0.85 (bn: damage resistance max/min). By the same formula that is x1.85 at Toughness 0 and x0.15 at 100 (my arithmetic from the map formula) | DIVERGES | GP §4 getting up while hurt, §6 Toughness training | A high-Toughness fighter takes 0.15 of a hit instead of 0.35, about 2.3 times less; a low one takes more. Veterans become nearly immune to ordinary weapons (inference) | ASK OWNER ALONE (F): not a menu setting, but it is how the own squad fights | 0008 decision 3 (withdrawn by amendment 2); 0010 "damage resistance as set" |
| A3 | Weight of a carried body (MERGE; rollback COMM d1c8fb1) | The constant is not described. The mechanic is: carrying a person doubles Strength training, carry limit about 1.2 x Strength + 15 kg (mn) (BC §11); rescue and slavers carry the downed (GP §4, §9, §10) | 80 (bn: carry person weight); the rollback value 30 is the vanilla one per rules/streams/fix.json (not re-read) | OUTSIDE MAP | GP §4 rescue, §9 captivity, §10 skin bandits take bodies | An 80 kg body is above the limit for most carriers (my reading of the (mn) limit): a carried ally slows the rescuer and raises hunger (BC §10: load raises use, (mn)); slavers and rescuers alike are slowed | ASK OWNER ALONE (F): the squad carries | 0008 decision 3 (withdrawn); 0010 "contradictions" (body of 80) |
| A4a | Medkit drain at low skill (MERGE; rollback COMM d1c8fb1) | Kit use per second 2.0 at skill 0 down to 0.1 at 100 (mn) (BC §8); files: "medkit drain" 20 at skill 1 down to 1 at 99 (fp) (BS) | 36 at skill 1 (bn: medkit drain 1, Combat Tweaks); about 1.8 times the map's 20 | DIVERGES | GP §4 bandage, §5 medics | A novice medic empties a kit sooner; kits become the limit on a long fight (inference) | ASK OWNER ALONE (F): own squad heals | 0008 decision 3 (withdrawn); 0010 |
| A4b | Medic training rate (MERGE; rollback COMM d1c8fb1) | Field Medic gain is treatment time x a formula, "the only skill without decay" (BC §11); no constant for this rate is given | 20 (bn: XP rate medic 1, Combat Tweaks) against 15 in the rollback (bn) | OUTSIDE MAP | GP §6 training | Medic skill rises 1.33 times faster than the 15 it was rolled back to (my ratio) | ASK OWNER ALONE (F): own squad grows | 0008 decision 3 (withdrawn) |
| A5 | Chance to be hit per body part (MERGE: MEGA Item Integration Patch; rollback COMM d1c8fb1, part health untouched) | Greenlander hit weights: head 80, chest 140, stomach 140, left arm 80, right arm 40, each leg 80 (mn) (BC §1 step 1) | T-022 reads 62 races with MEGA 60/60/60/60/80 and 109 with vanilla 80/140/140/40/80 (bn, five numbers per race as written there); the d1c8fb1 message says 78 races. The two counts are not reconciled here. T-025 notes the choice waits for the playtest word | DIVERGES | GP §4 | If the five numbers are head, chest, stomach, arm, leg weights as the map's order suggests (not verified), hits spread more evenly: fewer chest and stomach hits, more limb hits, so more lost limbs and fewer vital knockouts (inference) | ASK OWNER ALONE (F): own squad's combat feel | 0008 decision 3 (withdrawn); T-022 "anatomy" note |
| A6 | Wounds: immediate blood loss, clotting, extra loss, festering, blunt damage (MERGE: Combat Tweaks) | Immediate loss 0.2 x (cut + pierce) (mn); clot slow enough that small wounds stop in about half a minute (mn); festering from 20% missing, degeneration 1.5 (mn); pure blunt wounds do not bleed and recover by themselves (M §4, BC §7). The factor-ten between the guide's clot figure and the file's is explained in BS §2 | Immediate loss 0.35, clot rate 0.00525 against 0.0085 (about 38% slower), extra blood loss from body parts 1.5 against 1.0, degeneration 2.025, blunt permanent organ damage 0.125 against 0 (all bn). Not changed by us: ADR 0008 decision 3 says "harsh wounds stay" | DIVERGES | M §4 survival chain, GP §4 | The wounded bleed faster and stop later; blunt hits can leave lasting damage; a downed squad is more likely to die before help comes (inference). The map says an unconscious character is usually not dead | ASK OWNER ALONE (S): the Chance of death option scales this whole loss (BC §7); the decisions index also names limb recovery and decay as game settings, which the map's option list does not | 0008 decision 3; 0010 "contradictions" (bleeding against clotting); README refused list |
| A7 | Block, initiative and stagger constants (MERGE: Combat Tweaks) | Right to strike weight 1 + 0.05 x gap (mn); block chance 70 + 1.2 x difference, 70% at equal skill (mn) (BC §1); stagger threshold 52 at Toughness 100 (mn), "stumble damage max" 80 (fp) | Attack chance factor 0.075 against 0.05, base block chance 85 against 70, block increase per 10 levels 5 against 12, stumble damage max 120 against 80 (all bn) | DIVERGES | GP §4, §6 | Blocks land more often and skill gaps matter less; fights are longer and staggers rarer (inference from the constants) | ASK OWNER ALONE (F) | 0008 decision 3 ("block constants not listed on purpose"); 0010 "block as set" |
| A8 | Unarmed damage and weak-opponent experience (MERGE: Great Anims Mod; Weaklings give XP) | Unarmed x0.8 (fp) (CA); martial arts damage not multiplied by the melee constant (BC §4); experience from a weaker opponent falls to x0.1 at -22.5 levels (mn) (BC §11) | Unarmed damage multiplier 0.55 against 0.8; the third-party "skill diff xp 0x penalty" 50 is overwritten by ours (row C28) (checked in the installed files) | DIVERGES | GP §6 training | Unarmed fighters hit softer (inference) | ASK OWNER ALONE (F) | none (third party, not touched) |
| A9 | Squad and faction limits (MERGE: CrunkTweakCompilation) | Faction 30 characters, squad 20, 10 squads, "data; global settings, changed by mods" (mn) (EB "Squad limits"); squad size and number are game settings (M §12) | 256, 50, 20 (bn: max faction size, max squad size, max squads); RE_Kenshi reads them (LEVERS §2) | DIVERGES | GP §5 recruiting | A far larger squad is possible; players say ten feels tense and twenty does not (GP §13) | ASK OWNER ALONE (S) | none; 0010 "recruitment by place" |
| A10 | Hunger constants | 300 scale, eats below 250, loss by moving, load, bed, race (BC §10) | No hunger constant is changed by the build (LEVERS §4 lists none); Tempo reads the vanilla scale for NPC; its own run hunger is 0 (rules/conductor_params.json hunger_extra) | MATCHES | GP §3 food | Nothing different from the map | no | 0010 (hunger in the list of pillars; README: hunger is a game setting) |
| A11 | Hunger from running, player squad (MERGE: Metabolic Traversal plugin; T-010 gave it the single owner) | Hunger multiplier by moving or fighting 1 + 0.7 x overload (mn) (BC §10); no run-specific hunger | An extra drain from the plugin (config in its folder; not read here) | OUTSIDE MAP | GP §1 running everywhere, §3 | Running costs food beyond the map's load rule (inference; magnitude not read) | no: third-party mod, hunger time is a menu option and is not touched | none |
| A12 | Dual wield and other third-party combat layers: Nitoryu (139 constants), GuardBreakBash, FallDamage, SquadAutonomy (MERGE) | Two weapon slots; the secondary takes only short weapons (BC §2); no fall damage, guard break or dual wield described | Present in the merge; Nitoryu manual-mode buttons hidden by us because they broke saving; the rest untouched | OUTSIDE MAP | GP §4 | Dual wielding, falls that hurt, guard breaks, an urgent rescue task from SquadAutonomy that competes with combat | no: third party, not changed | none |

## B. Committed after the install, and paused work (our changes)

| # | item (state) | the map says | the build does | verdict | loop | player notices | owner | ADR |
|---|---|---|---|---|---|---|---|---|
| B1 | Astartes blood, healing, bleeding (COMM d1c8fb1, on at HEAD, off in tree; withdrawn by 0008 amendment 2) | Race table: Greenlander blood 75-150, heal 1, bleed 1 (PR §9 (fp)); the Astartes races are a mod, not in the map | Elite, Lost and Special Gene Seed would get blood 300/150, heal 1.5 and bleed 0.575, 0.75, 0.55 (bn, rules/streams/fix.json). The test fixture lists the mod's own values as blood 650/350, heal 3.0, bleed 0.15 (bn, fixture, not read from the mod) | OUTSIDE MAP | M §4, GP §4 | As installed, an Astartes character is far harder to bleed out than any map race; at HEAD the committed rule would lower that, against the playtest word that Astartes are not weakened (state.md says this) | no: the owner's word covers it (not weakened) | 0008 amendments 1-2; README "weakening Astartes" refused |
| B2 | Astartes Elite part health x1.5 (PAUSE, race_part_health, tests/test_race_rules.py) | Part HP: Greenlander and Scorchlander 100, Shek 125, Skeleton 200 (mn) (BC §7); Astartes not described | Every body part of race 401 gets health x1.5; hit chance and val2 untouched | OUTSIDE MAP | GP §4 | A player Elite character takes about half again the damage to a part before it fails; NPC Elite too | no: the owner's own word (0008 amendment 2) | 0008 amendment 2; 0010 player-side |
| B3 | Races offered in character creation (PAUSE, race_editor: 56 races lose `playable`) | Playable at start: Greenlander, Scorchlander, Shek, Hive Prince, Worker, Soldier, Skeleton; Cannibals, Fishmen, Fogmen, Queen are not (PC §9, mn) | Hides 56; keeps the seven plus Cannibal, Cannibal Skav, Enforcer, Astartes Elite and The Lost, one mark of each of four skeleton frames, the Dark Hive prince and drones (rules/streams/fix.json "kept on purpose") | DIVERGES | GP §0 starts, M §15 routes by race | A shorter creator list, closer to the map's seven; the kept extras (a Cannibal, an Enforcer, Astartes) are still pickable although the map says Cannibals are not | no: owner's word of 27.11 (hide the surplus) | 0010 "races (who may be what)"; 0008 amendment 2 |
| B4 | Weapon variety on NPC (COMM 502f7a5, weapon_share, added share 35) | Seven weapon classes with counters; quality grades (M §3, BC §2). Which weapons NPC carry and in what share is not described | Per weapon slot the variants get at least 35% of the armed chance, because the engine rolls once per slot and added entries past 100 never came out (stream-wardrobe.md) | OUTSIDE MAP | GP §2 loot after fights, §4 | More kinds of blade and club on enemies and in loot; fewer identical bandits (T-009 weapon monotony is an open problem in state.md) | no: NPC side | 0004 (gear by place and role); concept rule 6 |
| B5 | Rare heavy armour on ordinary guards (COMM 502f7a5, guard_heavy) | Armour classes and grades are described (BC §3); T5 and relic gear are mod items; guards' kit is not described. Gate guards are "better" (NB) | Caravan and shop guards wear T5 or relic armour with cut bonus >= 0.5 at most 3% of the time, down from about one in five (bn, rules/streams/wardrobe.json) | OUTSIDE MAP | GP §2 loot, §7 trade (caravan guards) | Caravan and shop guards are beatable and strip for lesser gear; terminator-grade plate is rare on them | no: NPC side | 0004; concept rule 6 and P5 |
| B6 | Imperial Crown relic capped (COMM 502f7a5, relics.json caps) | No relic hats in the map; they are mod items | Multipliers 1.35, attack 25, defence 15, unarmed 10, the highest of the other relic hats (bn). It sits on the earlier "weaken by half" scale of 13.11, which came from the owner | OUTSIDE MAP | GP §10 expeditions and relics | If a squad ever wears it, it is weaker than the already halved crown | ASK OWNER ALONE (F): gear the player may wear; the earlier halving was the owner's, the extra cap is not recorded as asked | 0004; concept rule 6 |
| B7 | Start healing kit (COMM 168986d: two basic first aid kits and a splint kit for the veteran and the old hand) | The Medic job needs a kit in inventory (BC §6, §8); guides advise a kit per character (GP §1); starts carry kits (Wandering Trader, kits 2, PC §10) | Items added to two start members, new game only. The commit says the squad had the medic job and nothing to heal with | MATCHES | GP §1 first days, §4 | The squad can bandage from minute zero | ASK OWNER ALONE (F): own squad heals; whether it was asked is not in the files read | 0008 (healing is player side) |
| B8a | Behaviour given to squads: rescue goals for fighting NPC squads, patrols, caravans, raiders and the shelter package ("Find and help"; COMM 36f42e7 and 4508086, brains and retreat_pickup, on since 01.12) | The AI has goals for finding and rescuing: bandage own, slave or allied members, carry the unconscious to the nearest bed (NB, from a wiki excerpt only); "a squad stays after a battle and heals itself" (NB, unverified excerpt); "how a beaten squad recovers" is listed as not described | Existing task records handed to existing packages of listed factions; not for player squads; skipped where the package already holds the task (rules/streams/behavior.json brains, enabled true since 01.12) | MATCHES | GP §4, M §14 | NPC squads would carry and bandage their fallen: fewer dead left on the road, fewer bodies to loot (inference) | no: NPC side | 0008 step 2; 0009 "loyalty to the pack" |
| B8b | Behaviour given to squads: guards help the wounded and carry them to bed; gate guards keep gates open for travellers (same block) | Gate guards of allies bandage the downed (NB, FW §1); guards arrest, feed, heal and release a prisoner (CA). "Whether guards help a downed stranger" is listed as not described (NB) | Town, gate and police guard packages get the rescue task; gate guard leaders get a "keep gates open" task | OUTSIDE MAP | GP §1 near a town, §4 | A downed stranger near a gate may be helped instead of ignored; gates stay open to travellers | no: NPC side | 0008 step 2; 0009 "fear" (guards protect the order) |
| B8c | Behaviour given to squads: civilians raise the alarm and flee (witness dialogue package) and a military formation for seven police, mercenary, hunter and slaver factions | "When civilians flee" is listed as not described (NB). No squad formation is described | New witness packages (the only new records of the block), formation 2 for the seven factions | OUTSIDE MAP | M §14 | Peaceful residents scream and run when a fight breaks out; hired and hunting squads march in line (inference) | no: NPC side | 0008 step 2; 0009 "fear" |
| B8d | Behaviour given to squads: skeleton repair for traders and travellers with skeletons (same block) | Skeletons are repaired with repair kits and Robotics, at a third of the speed; NPC use of them is not described (BC §8) | Existing repair task handed to those packages | OUTSIDE MAP | GP §4 | Skeleton escorts of traders recover after fights (inference) | no: NPC side | 0008 step 2 |
| B9 | Fate of the beaten, observation only (COMM b98dbd0, KMM_Self) | What happens to the downed by faction: robbed, enslaved, eaten, skinned, processed (PC §3, BC §7, FW §8) | When no member of an NPC squad stands, the winner is read from the last defeater of the fallen and classed slaver, cannibal, bandit or hunter; two minutes later the fate of each is logged. No effect on the game, not in the save, player squads not followed | MATCHES | M §4 | Nothing: log only | no | 0009 "memory", "warbands differ by what they do to the beaten" |
| B10 | Relation change counts as a deed only after a real blow (COMM e665524) | Relation events come from a hit, knockout, kill, first aid, quest; theft, lockpicking and kidnapping move no relation by themselves (FW §1) | Deeds and the bridge ripple need a melee hit shortly before; the amount overload of the relation callback no longer makes a deed | MATCHES | M §9, GP §12 | Fewer false "deeds": rumours and bounties rise only after real blows | no | 0009 "memory"; state.md open problem [?] |
| B11 | Faction temper: flee ratios (PAUSE, behavior retreat, off until a later install) | Flee ratios are non-zero in 11 of 103 faction records: Bloodraiders, Dust Bandits, Outlaw, Grass Pirates, Yabuta Outlaws 0.3/0.2; Police, Cannibals, Fogmen 0.3/0.3; Starving Bandits, Vagrants, Bar Thugs 0.5/0.5 (fp) (CA). Cannibals retreat at about 30% losses (mn) (NB). No morale rule in the guides | Written exactly: poor 0.5/0.2, gang and professional 0.4/0.2, Tech Hunters and Holy Nation Outlaws 0.4/0.2, United Cities, Holy Nation, Police 0.3/0.2, Cannibals and Fogmen 0.3/0.3, a "never" list (0/0) incl. Shek Kingdom; unnamed weak factions fall to the gang tier | DIVERGES | GP §4, §6 | Far more bandit and gang squads break after losses than in the map, where only 11 do; Police change from 0.3/0.3 to 0.3/0.2 | no: NPC side | 0009 "own skin first", "faith and rage"; 0010 "faction temper" |
| B12a | Faction temper: what the beaten meet, swaps (PAUSE, behavior cruelty) | Slave traders pick up anyone unconscious nearby; slave hunters patrol for escaped slaves (NB); ordinary bandits take gear (or mostly food) and leave (NB, CA) | Slaver guard templates trade "Guard town" for the existing "Guard town - slave catching"; bandit templates trade "Patrol map (short range)" for its LOOTING twin; existing records only, unique members and player squads left alone | MATCHES | GP §4, M §4 | Slaver town guards and bandit patrols act on the fallen as the map says slavers and bandits do | no: NPC side | 0009 "people are goods"; 0010 temper table |
| B12b | Faction temper: Dark Reavers loot task and animal-pack flee 0.65/0 for hound and hyena factions (PAUSE) | Animals neither block nor dodge; nothing says dog or hyena packs break after losses (BC §1, §4). Reavers carry off anyone fallen near patrols (NB) | One package gets the looting task; 19 hound and hyena factions get flee 0.65/0 | OUTSIDE MAP | M §14 beasts | Wolf, dog and hyena packs run when half is down (inference) | no: NPC side | 0010 "beast packs: half losses" |
| B13 | Extortionists near the start (PAUSE, living castaway_intent) | Extortion in the map: Dust Bandits' road toll 500 and base fee (NB, mn); Black Dog extortion 4-8 listed in the Outlands (PC §8); Starving Bandits ask for food, 50 cats no change, 500 cats +2 relation (PC §8, mn). The spawn lists of Flats Lagoon are not in the map; the map calls the zone tier 1 | Raises weights in Flats Lagoon's homeless spawns only: Black Dog Extortionists 2 to 5, Empire slave escapees 2 to 3, the Starving mob of Shem 0 to 2; share of the three about doubled; new game | OUTSIDE MAP | GP §1 first days, §2 first income | More road squads that demand payment, hail or mug near the Castaway start. Map M §1 says the world does not scale to the player; this row raises fixed biome weights, not a value read from the player (whether it counts as "spawned only for the player" is for the concept rules to say) | no: NPC side | 0009 "hunger" and "people are goods"; concept rule 2; README refused "squads spawned only for the player" |

## C. Installed, touching combat, body, hunger, economy or factions

| # | item (state) | the map says | the build does | verdict | loop | player notices | owner | ADR |
|---|---|---|---|---|---|---|---|---|
| C1 | Flee of weak squads: raise-only tiers in data plus KMM_Self runtime (INST; T-001 E, 149 factions in flee.json) | As B11: 11 of 103 non-zero (fp); no morale rule in the guides | Weak bandits break after losses, fanatics never; Lua fallback 0.5 where data has none | DIVERGES | GP §4 | Bandits run from a strong squad instead of fighting to the last man; the player gets chases and fewer kills | no: NPC side | 0009 "own skin first"; 0003 P2 |
| C2 | Hired fighters flee (INST, T-025): Mercenary Guild, Bounty Hunters, Manhunters, Slave Traders, Iron Company at 0.4/0.6 instead of never | None of these has a flee value in the file read (fp); the map gives no morale rule | They break at 0.4 of the squad or 0.6 against the enemy | DIVERGES | GP §4, §8 | Hunters and slavers break off a lost fight | no: NPC side | 0009 "own skin first" |
| C3 | Shelter of a fleeing squad (INST, KMM_Self, T-003) | "How a beaten squad recovers" is listed as not described; one unverified excerpt says squads heal before moving on (NB) | After a runAway a template-listed squad walks to the nearest friendly town, outpost, village or ruin; first read in game still open | OUTSIDE MAP | M §14, GP §4 | Beaten squads turn up in towns and bars | no: NPC side | 0003 P1; concept P1 |
| C4 | Knockout window: a defeated man stays down up to 60 real seconds (INST, KMM_Self with the KMM_Native hook; T-008 closed by the playtest word "not important", code still on) | Down state lasts a timer from the vital deficit and Toughness: 20 + M x (...) speed seconds, shorter at high Toughness (mn) (BC §7); "playing dead" and getting up by oneself (NB) | Only fighters beaten by a player character, and rival fights near the player, are held; release when chained, dead, or the player is far | DIVERGES | GP §4, §9 | A beaten enemy does not jump up: time to bind, search or finish | no: the helper acts on the beaten, not on the own squad | 0003; 0008 amendment (nothing on player orders) |
| C5 | Tempo: run fatigue slows the player's characters up to 15% (INST) | Athletics rises by running above 80% of top speed; encumbrance slows; no fatigue is described (BC §11) | Fatigue builds on a run, falls on walk and rest, moveSpeed x (1 - up to 0.15) (bn) | OUTSIDE MAP | GP §1 running everywhere (Athletics), §7 | Running everywhere costs speed; players' early loop "run everywhere" is slowed | ASK OWNER ALONE (F): how the own squad moves | none; 0007 |
| C6 | Two prosthetic legs may wear boots (INST, Limbs, owner's request of 17.11) | Prosthetics, grades and slots are described; the boot rule is not (BC §9); Hive Prisoner Shackles go on double-prosthetic legs (FW §8) | Boot slot re-enabled each 1.5 s for player characters with both legs present and a shoe-wearing race | OUTSIDE MAP | GP §4 | A fully prosthetic character wears boots | no: the owner's own request | none |
| C7 | Limb price lowered by the mean stat penalty, not below half (INST, T-025) | "Limb prices and limb repair" listed as not covered (GP, Not found); low-grade limbs can be far below flesh (BC §9) | Price of a limb with a heavy penalty falls by its mean penalty, floor half | OUTSIDE MAP | GP §4 limbs, §7 | A bad prosthetic is cheap; the limb market is less flat | no | 0010 "limbs" |
| C8 | Strangers are healed by listed factions (INST, living medicine) | "Heals strangers" is on in 21 faction records, among them Holy Nation, United Cities, Shek Kingdom, Traders Guild, Medics Guild, Drifters, Nomads (fp) (CA); first aid on a downed patient gives relation +0.15 per speed second, cap +5 (mn) (FW §1) | The row switches it on for Holy Nation, United Cities, Shek Kingdom, Western and Southern Hive and gives them heal lines at 80%; its note says "10 vanilla factions". The map lists three of those as already on, so either the merge lacks it or the first-pass count is off: not reconciled here | MATCHES | GP §4, §12; M §9 | The same help the map describes; stranger-healing lines | no: NPC side | 0009 "mercy costs money" (the row heals free) |
| C9 | Patrols and guards of big factions heal after the first fight (INST, wardrobe medic_min) | Paladins and samurai carry first aid and get back up; mercenaries carry first aid (NB) | Kit and first-aid skill added to patrols and guards of big factions | MATCHES | GP §4 | Guards bandage each other after a fight | no: NPC side | 0004 |
| C10 | Gear by place and rank: no relic, T5 or power armour in bars or shops, power armour out of towns, visitors not stronger than guards (INST, T-006, T-007, T-018) | Relic and T5 gear are mod items; armour grades and the dangerous late regions are described (BC §3, PC §4). Where such items sit is not described | Place caps and checks in the build; verify_all fails the build on RELIC, power armour or a forbidden race in a bar squad | OUTSIDE MAP | GP §10 relic hunting, §13 | Terminator plate is found in ruins and with elites, not for sale in the starting bar | no | 0004; concept rule 6 and P5 |
| C11 | Raids by base strength (INST, living raids: copies of hostile campaigns for bases at tech 2 or more and 15 or more people, forces x2, at least 30, chance x0.35, at most 5% a day) | Raids roll every 6 world hours, scaled by the raid frequency option; size by option setting; forces and phases are in the campaign data (FW §7, mn). "The world does not scale to the player" (M §1). Players call raids noise while weak, trivial once walls work (GP §12) | A second, larger campaign is added for stronger bases, so the raid grows with the player's base | DIVERGES | GP §11 base, §12 raids | A walled and populated base meets bigger war parties; the map has raid size only as an option | ASK OWNER ALONE (S): raid frequency and size are the player's options | concept rules 2 and 6; README refused "scaling enemies to the player" (this row picks size by the player's base, not by his skill) |
| C12 | Anti-Slavers storm a player who is ally of Slave Traders (INST, living slavery) | Anti-Slavers raid an enemy of theirs (Jonin raid, Tinfist raid) (FW §4); allying with Slave Traders has no listed Anti-Slavers raid | A copy of the vanilla assault with the condition replaced | OUTSIDE MAP | GP §9 slavery, M §9 | An alliance with slavers draws abolitionists to the player's base | no | 0009 |
| C13 | Street patrols search for contraband; contraband by whole category (INST, living law; open problem in state.md) | Gate guards search; Holy Nation contraband is Hashish, ancient science books, AI cores (mn) (EB "Trade cultures"); United Cities guards search backpacks (mn). Patrols searching in the street are not described | Patrols run the vanilla gate search when the player holds contraband of their culture. State.md records that the Holy Nation bans every drink although the data names only Hashish | OUTSIDE MAP | GP §7 trade | Contraband is searched for in the street, not only at gates | no | 0009 |
| C14 | Production price gradient, relic buyers, x2 for six rare technical items (INST, living prices, economy relic_buyers, T-025) | Prices: value x0.6, or recipe sum x 1.2 (mn); town multiplier 0.7-1.3 drawn per town; trade cultures hold the large multipliers; Empire Lawless culture has none (mn) (EB "Prices") | ITEMS_CULTURE percentages by what a faction's land produces; "empire lawless" gets a gradient; two cultures pay x2 for six rare items | DIVERGES | GP §7 trading | Prices follow production and place; Empire Lawless towns, flat in the map, have a slope | no | 0010 "money" |
| C15 | Town stores, shortages, rackets move prices (INST, Stock, T-025: lost caravan x1.3 for 10 to 14 days, racket x1.1) | Town multipliers are fixed per world and re-drawn at a new game; prices "do not seem to answer the player's volume" (GP, unconfirmed); shops restock by interval (mn) (EB) | A town store of food, metal, weapons, armour, medicine and luxury moves with production, caravans, sieges and famine and feeds the shops | DIVERGES | GP §7, M §6 | Shelves and prices change with events: a lost caravan, a siege, a gang racket | no | 0003 P1; 0010 "money" |
| C16 | NPC money by role (INST, economy money_by_role; Starving and Hungry names capped at 0-15) | Resident money is given once at first load; loot after guards beat bandits is "several thousand per group" (mn) (EB). Per-role amounts are not described. Starving bandits are malnourished and want food (NB) | Raises minimum and maximum by role (law 150-600, trader 300-1500, slaver 300-1200, bandit 20-300, civilian 30-250: bn) | OUTSIDE MAP | GP §2 first income, §13 money has no late sink | Looting bodies pays more (inference) | no | 0010 "money with regular costs" |
| C17 | Starving bandits carry almost nothing (the cap rule of C16) | Starving bandits "take mostly food", are spawned malnourished (NB) | Names with Hungry or Starving carry 0-15 cats | MATCHES | GP §2 | A starving mob has nothing worth killing for | no | 0009 "hunger" |
| C18 | Shop restock 24 h shortened to 16 h (INST, economy vendor_turnover, traders only) | Restock interval mostly 24 h, also 6, 12, 48, 72 (mn) (EB) | Traders with refresh of 24 h or more refresh at 16 h | DIVERGES | GP §7 | Shelves refill sooner | no | 0010 |
| C19 | Farms of other mods grow x5 and are harvested x2 slower (INST, economy farm_pace, 38 farms) | Wheatstraw 22 h, cotton 26, cactus 24, hemp 18, riceweed 15, greenfruit 20 (mn) (EB "Farming"); a 30-person squad needs about 1200 nutrition a cycle (mn) | Copies the factor that the MEGA patch applied to 42 farms (growth x5, harvest about x2), so a third-party farm is as slow as MEGA's, not as the 22 h in the map | DIVERGES | GP §3 food, §11 base farms | A built farm yields slowly; feeding a large squad needs many farms (inference) | no: not a menu option, but it moves the hunger loop | 0010 "hunger and supplies"; README (hunger is a game setting) |
| C20 | Caravans from six more towns; thieves walk between towns; smugglers buy stolen goods (INST, economy, T-025) | Five caravan kinds with named origins (Traders Guild, Holy Nation north-west, Free Traders, Western Hive, Nomad beast trader) (mn) (EB); bar thieves and Trade Ninjas buy stolen goods (EB) | Flats Lagoon, Catun, Settled Nomads, Shark, Heng and Black Scratch send caravans (Traders Guild relation 100 with their factions); NPC thieves walk | OUTSIDE MAP | GP §7 | More caravans on more roads; more prey and more guards | no | 0003 P1 |
| C21 | Boss falls: remnants, arrival line, survivors in bars (INST, living aftermath, arrival, bars; T-023) | Killing a leader switches world states: spawns and patrols change; wanderer and remnant squads appear in the same spawn tables (M §9, PC §8). Survivors in bars are not described | Remnant squads gated by the boss's state, clones of his weakest roaming squads; a fighter's arrival line; survivors sit in nearby bars as recruits | MATCHES | M §9, GP §13 | Remnants appear after a boss dies (the map's own mechanism); survivors in bars and the arrival line are ours | no | 0009 "memory"; 0003 P3 |
| C22 | Conductor and Siege: factions with wealth, strength, treaties, takeovers; leaders declared dead or chained when unseen; sieges of 3 to 7 days ending in a changed owner (INST) | Towns change only through named characters and world states; factions rarely vanish (M §14); sieges are described only against player outposts, ending after about 4 h with a rout under 20% (mn) (FW §7) | A model of NPC factions moves relations by setRelation and starts campaigns; a leader dead out of sight is declared dead in the engine so vanilla world states follow; sieges of towns | DIVERGES | M §9, §14, GP §13 | The map's "world reacts only to named leaders" becomes a world that also changes by faction strength; Conductor signs are still unread (pillar table) | no | 0003 P1; concept P1 |
| C23 | Diplo: ask leaders for peace, trade, alliance, tribute with an Envoy's Seal; duel challenge (INST) | Relations repair by first aid (cap +5), bought slaves, pacifier fees, dialogue routes; leaders and diplomats are named (FW §1-2) | A new item-based route to the same relation changes | OUTSIDE MAP | M §9 | The player has another way to move relations (the map has several already) | no | 0003 P1 |
| C24 | Deeds, Rumors, Nemesis, Outlaws, Fates, Veterans, Elite, RecruitRace (INST): events become relation deltas, talk and returning rivals; named wanted criminals with native bounties; named heroes; elite squads; rivals take the best bar recruit | A crime counts only if an enforcer sees it; bounties by faction law; random bounties on roaming units; unique recruits one each; bar hires "do not refresh" (FW §6, EB). A beaten rival coming back, heroes, recruit races are not described | Runtime layers over the same engine levers (bounty field, squad persistence) | OUTSIDE MAP | M §9, §14, GP §5, §13 | A beaten bandit returns with a name; the best recruit may be gone before the player hires him | no | 0009 "memory"; 0003 P3, P4 |
| C25 | Bridge ripple: harming a big faction cools its allies (INST; the overload question in state.md is open) | Allying with A does not make A's enemies hostile; a witnessed crime against an ally costs relation (mn) (FW §1) | Reserved world states answered from the live core; the ripple writes setRelation alone; the help ripple is for the player as helper only, its per-pair cap is in the saved conductor state (NPC-to-NPC relations are the conductor's) | OUTSIDE MAP | M §9 | Allies of a harmed faction may turn cold; if the overload is wrong they warm instead | no | 0003 P3; state.md [?] |
| C26 | Herds and Predators (INST): herds migrate through four points per 30-day cycle with predators and hunters after them; roads with caravans get ambush "nests" | Beasts keep to biomes and hours; nests refill and send patrols (M §14, PC §7-8) | Whole herds move between points; ambush squads on hot road sections | DIVERGES | GP §2 scavenging, §7 | Meat and hide prices follow a passing herd; caravans are ambushed on busy roads | no | 0003 P2 |
| C28 | XP curve by opponent strength (INST, KMM_Fix xp_curve, 15.11) | Faster against a stronger foe (x2 at 10 levels above, up to about x6), falls to x0.1 against a much weaker one (x0 line at 25 levels) (mn, constants confirmed in data) (BC §11) | "skill diff xp 2x bonus" 5 against 10, "0x penalty" 30 against 25: foe +10 gives x3 (vanilla x2), +20 x5 (x3); foe -20 gives x0.33 (vanilla x0.2) (checked in the installed files) | DIVERGES | GP §6 training | Skills rise much faster against stronger enemies and a bit longer against weaker ones | ASK OWNER ALONE (F): how the own squad grows; whether it was asked is not recorded | 0003 P4 (growth by meeting rivals) |
| C27 | The Castaway start: three primarchs, no cats, rags and one junk weapon each, bounties, not malnourished, the only start in the menu (INST) | 13 starts; start cash 0 to 4,000; Freedom Seekers six people 4,000 cats; a Holy Sword start carries a 20,000 bounty (PC §10, mn) | One custom start at the edge of Flats Lagoon; the vanilla starts hidden | OUTSIDE MAP | GP §0 starts, §2 first income | No money at the start (start cash 0 since playtest 30.11; docs/modules/data/stream-castaway.md); the map's target is 30-50k cats before founding a settlement (GP §5, mn) | no: the owner's own start | 0006; docs/LORE_CASTAWAY.md |

## Not in the table

- News and text work: rumour wording, chronicle lines, voices (T-025 texts, commits c5a9064, ab9160e). ADR 0008 ranks it after
  mechanics; the map has no text mechanics.
- Tools and logs: session report, plugin kept logs, install safety (T-019, T-020, commit 9b39310).
- The reserved Scenario harness and the retired Ore module (no game effect now).

## ADR 0009 and 0010 rechecked against the map

Only what the map describes is judged. Where the map is silent the line is "not in the map", which is not a contradiction.

### ADR 0009 (psychology of a grimdark world, accepted)

What still holds:
- Hunger. Starving bandits ask for food, attack if refused, take mostly food, and are spawned malnourished (NB, PC §8). Looting
  tasks for corpses and food exist as AI tasks (CA).
- People are goods. Slavers enslave the knocked out, a slave is worth a computed sum, slave shops buy, cannibals cage and eat,
  skin bandits use the peeler (BC §7, FW §8, PC §3).
- Bodies are meat. Cannibals carry targets to cages and execute them when the cages are full (PC §8).
- Losing is a continuation (rule 3). The map says the same: unconscious is usually not death; losing to humans is often
  progress; captivity trains skills and has ways out (M §4, §8, GP §4, §9).
- Warbands differ by what they do to the beaten (rule 4). The map has the table robbed, enslaved, eaten, skinned, processed
  (PC §3) and the player-facing "who takes the downed" (BC §7).
- Same law for everyone (rule 1, 2). "NPCs follow the same growth, injury and hunger rules; the world does not scale to the
  player" (M §1).
- Guards protect the order, not the person. A crime counts only if an enforcer sees it; the non-enforcer in a fight with an
  enforcer is the one charged (NB, FW §6).
- The player-side clause. The map's option list (chance of death, damage multiplier, hunger time, dismemberment, squad size,
  raid options) matches what the ADR says is not touched without the owner's word (M §12).

What the map contradicts or does not support:
- "Faith and rage: zero flee ratios". In the first-pass file read only 11 of 103 factions have a non-zero ratio (fp) (CA), so
  zero is the common value, not a mark of fanatics. A "never" list does not tell fanatics from everyone else in vanilla.
- "Own skin first: hired men leave a lost fight". The map gives no flee value for Mercenary Guild, Bounty Hunters,
  Manhunters or Slave Traders and no morale rule; the vanilla flee list is bandits, police, cannibals and the starving (fp).
  The mechanism (a flee ratio per faction) is real; the premise that vanilla hired men stay is true, and is what the ADR
  changes.
- "Fear: peaceful people scream and run". The map lists "when civilians flee" as not described (NB). The witness mechanism is
  an addition, not a read of vanilla.
- "Scavengers come to every battlefield". The map describes looting tasks and animals eating the fallen, not scavenger squads
  that gather at a fight; the player-side scavenging is a player practice (GP §2).
- "Loyalty to the pack: a warband carries its own away". The map lists find-and-rescue goals (bandage own, slave or allied
  members, carry to a bed) from a wiki excerpt only, and "how a beaten squad recovers" as not described. The ADR's premise
  that fighting squads lack it in vanilla is not shown by the map.
- "Memory: whoever beat you remembers and comes back; the winner rises". The map has memory of the seller for sold
  characters and escalating squads against secondary leaders (FW §1, §3), and states that "reputation as a strong squad
  draws no response" (GP "chain breaks", point 4). A returning beaten rival is not in the map.
- "Mercy costs money: healing is bought". Relation repair is bought (pacifiers), freedom is bought (slave purchase, bail with
  an unconfirmed price). Healing for money is not described: the Medical Guild is listed as not covered (FW §9).
- "Limbs are taken and sold; limb markets". Severed limbs drop as items and prosthetics are sold (BC §9); a market for natural
  limbs is not described.

### ADR 0010 (the build's own system, proposed)

What still holds:
- "Defeat continues the story" and the loop beaten, captivity, escape or rescue, revenge: the first three steps are the
  map's own survival chain (M §4, §8, GP §9). Revenge is ours.
- "A person is a resource": blood, limbs, body (slave worth by Strength, Melee Attack, Dexterity and a race factor, sale half,
  clamped (mn) (FW §8)), freedom, cats, food (hunger scale).
- Faction temper: bandits and the starving take food or the best item; slavers chain and sell; cannibals carry off; guards
  heal and put prisoners in cells (NB, CA, FW §8). These are consistent with the map's table.
- "Hunger, then starving and looters on the roads, then fights, loot, food": the starving mob loop is in the map (NB).
- "No regular cost beats ransom, healing and hire": the map says joined members draw no wages, and money has no late sink
  (EB "Squad limits", GP "chain breaks", point 1).
- "Gear tiers pull the player into dangerous land": expeditions for unique gear and relics are the map's own late loop
  (GP §10, M §12).
- The refused list and the player-side withdrawal agree with the map's list of game options (M §12).

What the map contradicts, or what rests on build numbers only:
- "Fast bleeding with slow clotting kills before anyone can carry the fallen". This is a statement about the build's
  constants (A6: blood loss at the hit 0.35 against 0.2, clotting about 38% slower). The map's vanilla chain has rescue
  working: wounds clot, "unconscious is usually not death", skin bandits can be reached "within hours" (M §4, GP §10).
  The claim holds for the build, not for vanilla, and the ADR does not say which.
- "A carried body of weight 80 overloads slavers and rescuers alike". The map does not give the constant; it gives a carry
  limit of about 1.2 x Strength + 15 kg (mn) and doubled Strength training while carrying (BC §11). The 80 and the vanilla 30
  are build and rules numbers only. The reading is plausible and not checked.
- "Training buildings beat risk". The map's vanilla dummies train only to 5, 10, 15 (attack) or 10, 20, 30 (the others) and
  need about 9 game hours for the cheapest (mn) (BC §11); above those caps training needs risk. The claim can hold only for
  the build's own training buildings, which the map does not cover.
- "Strong recruits for sale beat rank and place". Vanilla bar hires are mostly low skill with poor gear and "do not refresh"
  (EB "Recruitment"). The claim is about the build's added bar squads (survivors, veterans), not about vanilla.
- "The fight stays fair and slow". The map's fight is one at a time with block, stagger and long exchanges (M §3, BC §1).
  The build's merged constants (A1, A2, A6, A7) make it faster and crueler; the ADR's player-side line says they stay "as
  set". The phrase "fair and slow" and the stated constants point in different directions.
- "Cannibals and fogmen: flee by day, not at night". Not in the map; the map gives cannibals a retreat at about 30% losses
  (mn) with no day or night rule, and puts day and night rules on skimmers, bonedog packs and wolves (NB "Day and night").
- "Hired professionals: flee when outmatched". Not supported (see ADR 0009).
- "Fame brings those who remember". The map says the opposite of vanilla: the world's reactions are narrow and tied to named
  leaders (M §9, GP "chain breaks", point 4). The ADR is adding a mechanic, not reading one.
- "Mercy: healing" in the money loop: see ADR 0009.

### Other lines in the decisions that touch the map

- README refused list, "changing the attacker slot count: the player's own setting". BS says "data, not a player setting"
  and CA says "global value 1 (fp)"; the playtest word treats the plugin option as the player's own. The decision stands as
  the owner's word; the wording differs from the map and is recorded here.
- README refused list, "damage multiplier, limb recovery and decay, hunger: game settings". The map's option list has
  chance of death, global damage multiplier, hunger time, dismemberment (M §12, BC §12). "Limb recovery and decay" is not an
  option in the map; it corresponds to constants (A6) and to the Chance of death setting.
- ADR 0008 decision 3 (vanilla combat returns) and decision 4 (Astartes blood) are withdrawn by amendment 2, but both parts
  are enabled in the last commit; only the working tree switches them off (state.md says so). Rows A2 to A5 and B1.
- ADR 0010 "Astartes Elite part health x1.5": consistent with amendment 2; B2.

## Inconsistencies met while reading, for whoever verifies the numbers

- Hit chance records: 62 races (T-022) against 78 (commit d1c8fb1 message) edited by the item patch layer.
- Heals strangers: the living row calls Holy Nation, United Cities and Shek "to be enabled"; the first-pass file read says
  they already heal (C8).
- Clot rate: the guide figure 0.00085 and the file figure 0.0085 differ by ten; BS §2 explains it as an internal time factor
  (inference there). The build row A6 uses the file figure.
- LEVERS is a snapshot of 11.11; every (bn) here is that snapshot or a rules file, not the current merged .mod.
- The attacker slot count: the map's global 1 (fp) against kenshi.zone's "1 plus race extras, limited 1-5" (BC §1); the
  difference is only wording, both give one slot for an ordinary human.
