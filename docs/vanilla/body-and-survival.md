# Vanilla Kenshi 1.0.x: body and survival

Scope: damage, blood, wounds, treatment, knockout and death, limbs, Toughness, hunger, races, game settings.
Main text is what player guides say; lines marked [game files] confirm or dispute it (fcs.def, gamedata.base, rebirth.mod, executable strings, read only).

Labels:
- [guide Z] Kenshi.zone, a fan site with detailed mechanics breakdowns (formulas; its authorship and method are not verified).
- [guide J] Jimboblordofeskimos, "Beat the cripple out of them. Jimbobs comprehensive guide to Kenshi" (Steam, 2017-2018; may be dated).
- [guide D] DixonPL890, "How to start in Kenshi"; [guide R] RogueWiki, "Kenshi Beginner's Guide".
- [wiki] kenshi.fandom.com, seen only as search excerpts. [forum] Steam discussions. [game files] checked locally.
- "excerpt" means only a search snippet was seen. [inference] is a conclusion drawn here, not stated by a source.

Which file values apply: rebirth.mod overrides part of gamedata.base, including records created by Newwworld.mod, so it is read as the later layer [inference]. "Effective" below means gamedata.base with rebirth.mod on top. fcs.def defaults are editor defaults and often differ from the shipped values.

## 1. Body parts and damage
- Seven humanoid parts: head, chest, stomach (vital), two arms, two legs [guide Z]. [game files] death=True only for head, chest, stomach.
- Part health by race: Greenlander and Scorchlander 100, Shek 125, Skeleton 200 [guide J][guide Z]. Hive figures conflict (section 12).
- Hit weights, Greenlander: head 80, chest 140, stomach 140, left arm 80, right arm 40, each leg 80. Shek and Skeleton right arm 60; Skeleton stomach 80; Hive stomach 60 [guide Z].
- Hits cluster: a part just hit gains weight (factor up to 4) that decays [guide Z].
- Cut: reduced by armour in percent (up to 90% per piece); part of the blocked cut becomes stun [guide Z]. [game files] armour field "cut into stun".
- Blunt: reduced in percent (up to 80%); becomes temporary stun entirely, no permanent injury [guide Z]. [game files] confirmed: "blunt permanent organ damage" = 0.0 (the editor default is 0.2).
- Pierce: armour subtracts a flat number of points [guide Z].
- Toughness scales damage taken: x1.65 at 0, x1.0 at 50, x0.35 at 100 [guide Z]. [game files] confirmed: damage resistance -0.65 to +0.65.
- Stun is counted separately from flesh damage and fades by itself; cut wounds never heal without treatment [guide Z].
- Attackers per target: 1 plus the race's extra slots (1-5); Leviathan and Big-Bones have 3 extra, Beak Things and Gorillos 2 [guide Z]. [game files] "max num attack slots" = 1. This is data, not a player setting.
- Wounded parts reduce abilities: head damage lowers Field Medic and Robotics (0.45% per 1% lost); legs need above about 55% for full running speed [guide Z]. [game files] per-part "affects skills": head 0.6, right arm 1.0, left arm 0.25; stomach affects move speed 0.3.

## 2. Blood, bleeding, clotting
- Blood loss comes from cut and pierce wounds; pure blunt wounds do not bleed [guide Z].
- Immediate loss at the hit: (cut + pierce) x 0.2 x weapon bleed x race bleed [guide Z]. [game files] "immediate blood loss" = 0.2.
- Each wound then bleeds at damage x 0.001 x weapon bleed (projectiles use 2.0) and clots at 0.00085 per second [guide Z]. [game files] "bleed rate" 0.01, "bleeding clot rate" 0.0085: both exactly ten times the guide's figures, so probably an internal 0.1 time factor [inference].
- The total is multiplied by the Chance of death setting, 1.2 and race bleed rate [guide Z].
- Blood returns only after bleeding stops: 0.04 x race heal rate per second, doubled in a bed [guide Z]. [game files] "blood recovery rate" 0.4 (same factor of ten).
- Max blood 75-150 for humans (grows with Strength), Hive 50, Skeleton 100 ("oil") [guide Z]. [game files] confirmed by race min/max blood.
- Twice the bleed rate costs about four times the blood, so one big wound is worse than several small ones [guide, excerpt].

## 3. Festering (wound degeneration)
- Untreated flesh damage past 20% of a part's health rots; intensity rises to full at 90% missing, and is a quarter while health plus bandaged amount is above zero [guide Z].
- The interface shows "<" from 20% damage and "<<" once damage exceeds the whole part [guide Z].
- Loss per second: 0.05 x 1.5 x Chance of death x D x intensity x 1.2; D falls from 1.7 (Toughness 0) to 0.03 (Toughness 100) [guide Z]. [game files] confirmed: "bodypart degeneration rate" 1.5, "degeneration mult" 1.7 and 0.03.
- Any bed stops festering [guide Z]. A vital part rotting past negative full health kills [guide Z].
- Wounded parts below zero and unbandaged also drain blood slowly [game files: "extra blood loss from bodyparts" = 1.0].

## 4. Treatment
- Kits (capacity, tier): Basic 150, 5; Standard 400, 40; Advanced 1000, 100. Effective skill is the lower of Medic and kit tier; self-treatment counts 80% [guide Z].
- A kit first stops bleeding, then marks damage as bandaged; bandaged damage converts back to health over time [guide Z].
- Kit wear: a novice drains a kit about 20 times faster than a master [guide Z]. [game files] confirmed: "medkit drain" 20.0 at skill 1, 1.0 at 99.
- [game files] "heal rate mult" 0.25, "medic speed mult" 3.0, "resting heal rate mult" 2.0, medic XP time 15 s per point at 1 and 150 s at 99.
- Splints: only limbs below about half with bandageable damage; basic props up to 26 points, advanced 51 (effective cap 50). Stun alone cannot be splinted, and a splint does not fully restore a badly hurt leg [guide Z].
- Beds: bed 8x, camp bed 4x, Fishman bed 2x, old bed 1x healing. Beds do not heal unbandaged cuts; they stop rot, double blood recovery and cut hunger to a third [guide Z]. Bar beds quoted at 8x [guide R]. Bed multipliers were not checked in files; research does not raise them [guide Z].
- Skeletons and prosthetics: ordinary kits do nothing. Repair kits need Robotics (Authentic 100 units, tier 20; Skeleton Repair Kit 500, tier 50) [guide Z]. [game files] "robot medic speed mult" 0.33.
- Skeleton wear (permanent loss of maximum) is removed only by a powered Skeleton Repair Bed [guide Z][guide J].
- Animals and self-healing races recover without bandages [guide Z]. [game files] race flag "self healing".

## 5. Knockout, coma, death
- Two ways down: a vital part below zero, or blood below zero [guide Z]. Unconscious is not dead.
- KO point K = 10 + 75 x Toughness/100, that is -10 to -85 [guide Z][wiki: Toughness]. [game files] confirmed: ko point 10 and 85.
- Knockout time: base 20 plus terms for damage to vitals, parts below zero and lost blood, times 3.0 (Toughness 0) to 0.75 (100). Part weights: head 2, chest and stomach 1, limbs 0.5 [guide Z]. [game files] confirmed: base 20, mults 3.0/0.75, part "KO mult" 2/1/0.5.
- Fall-to-death window (time from a blood or vital knockout to death by bleeding): [unproven] not measured. A save holds the state at one moment (blood, bleed, KO timer), not a time series, so tools/kmod.py cannot read the window; it needs two saves or a log of a fall. Only the parts above are known.
- When the timer ends with vitals between -K and 0 the character gets up hurt; below -K it is a recovery coma until the part is above zero again [guide Z][wiki].
- After a blood-loss knockout, blood must climb above 25 to clear it [guide Z]; another reading: a second blood knockout needs -25 [guide Z, medical page].
- Playing dead: if the whole squad is down, conscious members pretend until enemies leave. Any order makes them rise; stealth keeps them down [guide Z].
- Death, three routes: blood below minus max blood; hunger below 0; a vital part (health minus stun) below minus its maximum, so heavy stun can contribute [guide Z].
- Downed is often not the end, but captors differ: slavers enslave, cannibals and Fogmen carry off to eat, Skin Bandits peel, animals eat on the spot, guards jail the wanted, ordinary bandits mostly rob [guide Z][guide J].

## 6. Limb loss and prosthetics
- [game files] Option tooltip: "Frequent" removes a limb whenever its health drops below -100; "Rare" only when it is HIT and goes below -100; "Never" disables limb loss; limbs can still be eaten off with the first two.
- Rare is the default; with Frequent, festering alone can drop a limb [guide Z]. Head and torso never come off [guide Z] (see section 12).
- Severing costs 5-30 extra at once, leaves a bleeding stump, and grants 300 Toughness XP. A bandage or fitting a prosthetic stops the stump [guide Z].
- Three lost limbs is survivable; the blood loss of four tends to kill [guide J].
- A prosthetic can be fitted only after the real limb is gone, Skeletons included. Animals cannot lose limbs or wear prosthetics [guide Z][wiki].
- Prosthetic health depends on model and grade: Economy 35-100, Skeleton series 50-175, KLR arm 100-250, KLR leg 100-300. Economy limbs cost stats; better ones add them [guide Z].
- Prosthetics do not fester; each hit wears them, lowering the maximum until a Skeleton Repair Bed [guide Z].
- The Holy Nation treats wearers of robot limbs as Skeletons or enemies [guide Z][guide J].
- Reported bug: removing a prosthetic, saving and loading clears its wear [guide Z].

## 7. Toughness
- Trained by being hit, not by blocking [guide J][guide Z]. Gets slower as the level rises [guide Z].
- Effects: less damage, deeper KO point, shorter knockout, slower festering, higher stagger threshold (52 x Toughness/100) [guide Z]. Fewer lost limbs and faster recovery [guide D, excerpt].
- Getting up while enemies are around gives a large XP bonus that grows with their number [guide R][forum].

## 8. Hunger
- Scale 0-300. Below 250 characters eat from their own pack, below 200 stats start to fall, below 100 is "starving", below 0 is death [guide Z][wiki: Food].
- Below 100 - K a character may black out (not digesting: threshold 90 at Toughness 0, about 52 at 50, 15 at 100; lower while digesting; below 10 always) [guide Z][wiki].
- At default settings a moving Greenlander spends 100 points in about 60 game hours; idle 80%; bed or unconscious about a third; overload up to 1.7x [guide Z].
- [game files] effective "starvation time" 60 h per 100 points (editor default 24), "bed hunger rate" 0.33, "encumbrance hunger rate" 0.7, "food quality mult" 0.5.
- A bite restores up to 50; no hunger is taken while digesting. Food does not spoil in inventory; there is no water need [guide Z].
- Worst penalties: Strength to 0.10x, most crafts and science 0.6-0.7x, run speed halved [guide Z].
- Feeding others: squad sharing needs the sharing toggle, tamed animals need "Feed animals". Player prisoners get no hunger floor [guide Z].
- Raw meat is eaten only by Scorchlanders and Hive; foul raw meat only by Hive drones [guide Z].

## 9. Races
Bleed rate / heal rate / hunger rate, effective [game files], matching [guide Z] where both give a figure:
- Greenlander (record "Human"): 1.0 / 1.0 / 1.0, blood 75-150.
- Scorchlander (record "Sundemon", matched by values [inference]): 0.9 / 1.1 / 0.9.
- Shek: 0.9 / 0.8 / 1.25.
- Hive Soldier Drone: 0.3 / 1.0 / 0.6, blood 50. Hive Worker Drone and Prince: 0.3 / 1.0 / 0.5.
- Skeleton: 0.1 / 2.0 / 0, blood 100, flagged robot (repaired with Robotics).
- Animals differ widely: many self-heal; Gorillo hunger 5.0; Leviathan bleed 0.3, hunger 10.
- Cannibals and Fogmen ignore Skeletons as food [guide J]. Shek enemies usually leave the downed alone [guide J].

## 10. Game settings
Names and tooltip meanings are [game files] (executable strings). Ranges and defaults were found only where stated.

Advanced Options: window reached from New Game and Import Game [game files]. Changing them in a running campaign means Import Game [inference][guide, excerpt].
| setting | effect | range, default |
| --- | --- | --- |
| Chance of death | rate of wound degeneration and blood loss, players and NPCs; higher kills more | 0.5-4, 1 [guide Z] |
| Global damage multiplier | all combat damage; tooltip: changes battle speed more than difficulty | default 1; crossbows get it twice [guide Z] |
| Hunger time | higher means slower hunger | 0.25-8, 1 [guide Z] |
| Number of nests multiplier | animal nests and bandit camps in the wild | not found |
| Production speed | mines and crafting; above 1 easier | not found; default 2.0 [guide Z] |
| Research speed | above 1 easier | not found |
| Building speed | above 1 easier | not found |
| Easy prospecting | easier resource finding | toggle |
| Bandits loot the player | tooltip "Makes life unfair" | toggle |

Options menu, Gameplay tab: stored in settings.cfg, not in the save, so changeable during a game [inference from files].
| setting | effect (tooltip) | choices |
| --- | --- | --- |
| Dismemberment | how often limbs are lost | Never, Rare, Frequent |
| Global population multiplier (num NPC squads) | number of squads, not their size; costs performance | numeric, range not found |
| Squad size multiplier | NPCs per squad, not number of squads; bigger battles | numeric, range not found |
| Town raid events: size | size of faction attacks on your town | numeric, range not found |
| Town raid events: frequency | above 1 means more frequent | numeric, range not found |
| Town attacks frequency | separate from raid events: passing bandits and enemies attacking your base; old default was High | labels include Never, Rare, Fewer, Bombardment |

- Whether population changes touch squads that already exist was not established.
- Import Game checkboxes: Reset squad positions, Import Buildings, Research, Dead NPCs, Relations [game files].
- Engine limits that are data, not menu settings [game files]: max squad size 20, max squads 10, max faction size 30, attack slots 1.

## 11. Practice: what players do and where they suffer
- Classic early death: nobody bandages after the fight. Set Medic as a permanent job for the squad (Shift-click) and keep someone able to come [guide J][guide R].
- Carry several kits per character (about four basic early) and splints for half the squad [guide J].
- Put downed people in beds: a rescue job does it; carry bedrolls in the field [guide J][guide Z].
- A medic job makes a hidden character stand up next to enemies; passive plus stealth keeps them down [guide Z].
- Organic characters need the repair kit in the inventory, not the backpack, to repair Skeletons [guide Z]. Skeletons often fail to self-repair while playing dead: order it at the moment of knockout [guide Z].
- Skeletons are costly: repair kits about 4000 each, and only a repair bed removes wear [guide J].
- Travelling without food is a slow death; buy dried meat (cheapest per point), eat sitting [guide R][guide Z].
- Toughness training: lose to weak or hungry bandits and get up again; use Block stance; let slavers beat and then heal you; fog pole or Peeler to trade limbs for Toughness and robotics (have spares and a healer ready) [guide R][guide Z][forum].
- Training dummies are widely called inefficient [forum]. Some players say Toughness is overrated, others that slower rot alone makes it vital [forum].
- Carry spare limbs [guide J]. A starter kit often advised: bandages, mixed food, a sleeping bag [guide D, excerpt].
- Losing fights is fine while someone survives; run early [guide J].
- Settings players change [forum, guide excerpts]: Chance of death 2-3 for a harsher game, 0.5 or about 1.5 for softer; Hunger time raised (even to 8) to cut micromanagement; Dismemberment Never early on; raid size kept low.

## 12. Contradictions
- Sever threshold: the tooltip says -100; [guide Z] says minus the part's own maximum (Shek 125, Skeleton 200). The two agree only for 100-point parts.
- "Only sharp weapons sever" (loading screen, [wiki]) vs "blunt and weather can too, only depth matters" [guide Z].
- Head: [game files] flags severance=True for head, stomach and limbs, False for chest; [guide Z] says head, chest and stomach never come off. The flag alone does not show behaviour.
- KO point: one fandom page prints it with a plus sign (10 + 0.75 x Toughness as a positive number); others give -10 to -85. An old announcement's flat -50 is outdated.
- Hive part health: Worker 100 head / 75 other, Soldier 200 head / 100 other [guide J] vs Worker 75, drones 75-125, Prince 80 [guide Z]. Prince 80 is common to both.
- [guide Z] also gives "max HP 75 + 75 x Strength/100" for humans, which clashes with a flat 100 per part; it matches the max blood range and may be a mix-up [inference].
- "Skeletons don't bleed" [guide J] vs bleed rate 0.1 [game files][guide Z].
- Research speed: tooltip "above 1 easier" vs a forum moderator's "lower is faster". The editor constant "research rate" does work as a time multiplier, which may be the source.
- Maximum squad size 12 [guide J, dated] vs 20 [game files].
- "Number of attackers" is often treated as a difficulty setting; no such menu option was found, only a data constant and per-race extra slots.

## 13. References
- https://kenshi.zone/en/medical
- https://kenshi.zone/en/knockout-death.html
- https://kenshi.zone/en/combat.html
- https://kenshi.zone/en/limbs-prosthetics
- https://kenshi.zone/en/hunger-food
- https://kenshi.zone/en/mechanics
- https://steamcommunity.com/sharedfiles/filedetails/?id=1186776652 (guide J; first 100,000 of 113,000 characters read)
- https://steamcommunity.com/sharedfiles/filedetails/?id=3074747885 (guide D, excerpt)
- https://roguewiki.com/kenshi/guides/kenshi-beginners-guide
- https://steamcommunity.com/app/233860/discussions/0/1726450077657190397/ (Toughness training)
- https://steamcommunity.com/app/233860/discussions/0/351659808496640497/ (advanced options)
- https://kenshi.fandom.com/wiki/Toughness , /Guide_to_Health , /Food , /Robot_Limbs (excerpts only)

## Not found / unclear
- Ranges and defaults for global damage, nests, production, research, building, population, squad size and raid settings.
- Full list of Town attacks frequency choices; whether Chance of death or Hunger time can be edited without Import.
- Not read: Fandom pages directly (refused), most Steam guides (rate limited), including Cheeser's Guide, Kitten's Guide, Combat Leveling Guide; no Reddit guide was reached.
- Bed healing multipliers, kit item values and hit weights were not checked in game files.
- Exact rules for Hive limb-loss fainting, and what "5-30" on severing subtracts (part health or blood).
- Blood-loss knockout recovery threshold (+25 or -25 wording).
