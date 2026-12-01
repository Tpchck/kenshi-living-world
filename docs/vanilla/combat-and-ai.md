# Vanilla Kenshi 1.0.x: combat and NPC behaviour

Compiled 2026-11-27. Main text: what player guides say. "Files:" lines: what the game data confirms or contradicts.

Labels: [guide] Steam Community guide, [forum] Steam discussion, [wiki] wiki, [game files] fcs.def and vanilla data.
"(excerpt)" = seen only as a search excerpt, page not read in full. Forum and wiki claims are all of this kind.
Guides date from 2017-2025 and are player observation, not developer statements.
File values are merged by record id: gamedata.base, Newwworld.mod, Dialogue.mod, rebirth.mod (later wins; assumed order).

## Guides used (G-keys)
- G1 [Shidan's Notes](https://steamcommunity.com/sharedfiles/filedetails/?id=2570870493), Shidan, 2021-2025: formulas, data tables. Read.
- G2 [Beat the cripple out of them](https://steamcommunity.com/sharedfiles/filedetails/?id=1186776652), Jimboblordofeskimos, 2017-2018. Read, last 13k characters not.
- G3 [Combat Leveling Guide](https://steamcommunity.com/sharedfiles/filedetails/?id=1618480150), Beanarian, 2019. Read.
- G4 [Kenshi Automation Guide](https://steamcommunity.com/sharedfiles/filedetails/?id=2588054559), jbra1, 2021-2023: jobs. Read.
- G5 [Do's and Do nots/Everything Guide](https://steamcommunity.com/sharedfiles/filedetails/?id=1433767754), Check M8, 2018-2020. Read.
- G6 [Roadmap for New Players and Basebuilding](https://steamcommunity.com/sharedfiles/filedetails/?id=1576181991), FearAndLoathing, 2018-2019. Read in part (100k of 120k).
- G7 [The Ultimate Kenshi Guide](https://steamcommunity.com/sharedfiles/filedetails/?id=2980676167), SKEL, 2023-2025. Read.
- G8 [Exploit Enthusiast's Guide](https://steamcommunity.com/sharedfiles/filedetails/?id=2839389295), Serpickle, 2022. Read.
- Excerpts only: [Overall Guide For New Players](https://steamcommunity.com/sharedfiles/filedetails/?id=1432209062), [Spoiler Free Quick Start](https://steamcommunity.com/sharedfiles/filedetails/?id=2443457128), [The Research Bench](https://steamcommunity.com/sharedfiles/filedetails/?id=500993876), [Martial Arts Moves](https://steamcommunity.com/sharedfiles/filedetails/?id=824446165).

## Attack, block, dodge
- Armed attacker uses Melee Attack against Melee Defence; Martial Arts replaces it on the unarmed side (G1, G3).
- Block chance: 70% at equal skill, +1.2 per level above, -1.5 per level below; reported cap 95%, floor 5% (G1).
  - Files: confirmed. base block chance 70, +12 / -15 per 10 levels. The 95/5 limits are not in the data. fcs.def default (80, +5, -10) differs from the shipped value.
- Armed characters block, unarmed ones dodge; no block while stumbling, dodge may break the stumble [wiki/guide excerpt].
  - Files: confirmed in part. Techniques carry "is block", "is dodge", "is stumble dodge" flags.
- Dodge odds work like block, max 95% at 21 levels above the attacker's skill [wiki excerpt].
- Attack frequency rises with the skill gap. Files: "attack chance factor" 0.05 (a gap of 10 gives about 1.5x).
- Combat Speed scales attack and block animations, not dodge [wiki excerpt].
- Chest injury lowers dexterity sharply and with it blocking (G8).

## Stumble, stun, knockout
- Any damage causes a stumble; six kinds exist. Toughness raises the "big stumble" threshold by 0.8 per level, up to 80 at level 100, counted after resistances (G1).
  - Files: cap confirmed ("stumble damage max" 80, scaled by toughness). fcs.def default is 50. Stumble animations are tied to body part and hit direction.
- A staggered character is stunned for seconds, blocks badly and can be chain-hit [wiki/forum excerpt].
  - Contradiction: G5 says staggered units cannot be hit at all.
- Toughness sets how much damage is taken before passing out (G5); it also gives damage resistance.
  - Files: coma point -10 (toughness 0) to -85 (100); resistance -0.65 to +0.65; KO time = 20 + damage x (3.0 to 0.75).
- A beaten character plays dead by himself; any order cancels it (G5). Reported conditions: no ally within about a screen, 2+ conscious enemies near, not in coma (G3). Not in the data.

## How many attackers
- Installed build: "max num attack slots" = 5 (Combat Tweaks; tools/build/out/levers.json), not the vanilla 1 of the line below.
- Files: global "max num attack slots" = 1 (fcs.def: "max num attackers at one time [1-5]"); races add "extra attack slots": Big-Bones, Leviathan 3; Beak Thing, Cage Beast, Gorillo, Black Gorillo, Crimper, Boneyard Wolf, robot spiders 2; Bull, Crab, Garru, Spider, River and Swamp Raptor, Skimmer, Swamp Turtle 1.
- [forum] excerpts: "only two are fighting at a time" (one pair) agrees with the files. Others describe being swarmed and chain-staggered, or Taunt adding 1-2 slots; unverified, and G5 also says a big squad can lock one NPC down.
- Practical: numbers matter through turn-taking, rear hits and stumbles more than through simultaneous swings (inference, not tested).

## Weapons and damage
- Cut damage scales about half with Dexterity and half with weapon skill; blunt 75% Strength, 25% skill (G1).
- Strength needed is usually 40 x blunt multiplier, never below weight (G1).
- Blunt wounds heal slowly; cuts bleed and can be treated on the spot [guide excerpt].
- Katana: fast, offensive, weak defence. Sabre: defence bonus. Hacker: balanced. Heavy: most damage and reach, big indoor penalty [wiki excerpt]. Polearms about -8 defence indoors (G3).
- Files: weapons carry "robot damage mult"; blunt permanent organ damage = 0 (gamedata.base); pierce x1.2, unarmed x0.8, global damage x0.65.

## Armour and coverage
- Coverage is the chance a piece protects the struck part; overlapping layers are checked in turn; cut resistance is not applied twice to the same cut [wiki excerpt].
- Layer order: Weapon, Back, Hair, Hat, Eyes, Body, Legs, None, Shirt, Boots, Gloves, Neck, Backpack, Beard, Belt (G1). The wiki excerpt gives head, chest, pants, shirt, boots (same relative order).
- Files: confirmed fields: per-part "part coverage", "dodge mult", "ranged skill mult" (affects crossbow and friendly-fire skills, not turrets), "cut into stun" (share of resisted cut turned into stun).
- Advice: medium armour for most, heavy only for strength builds [guide excerpt]; heaviest armour plus a poor weapon for toughness and defence training (G3, G7).
- Large backpack: -10 to combat skills (G3). G6 says backpack penalties do not touch ranged skills.

## Crossbows and friendly fire
- Crossbow skill: accuracy, fire rate, reload. Precision Shooting: accuracy and avoiding allies; avoidance reportedly caps near two thirds of the skill [wiki excerpt].
- Bolts collide with allies; Precision Shooting rises from shooting friends in the back [guide excerpt].
- Pain: friendly fire stays possible even at high skill; melee that rushes in blocks the line [wiki, forum excerpts].
- Advice: do not field crossbows below about 30 Precision Shooting (G6). Melee on Taunt in front or to one side, shooters on Hold on the flank; shooters Passive until melee has paired off ([Crossbowmen](https://steamcommunity.com/app/233860/discussions/0/2686880925148000568/) and related threads, excerpts).
- Turrets: training raises Perception; set the squad option to shoot first so turrets open on possible enemies before talks (G2, G6).

## Orders and stances of the player squad
- Hold: does not run off, fights only those who come to him [guide excerpt]; G5 agrees.
- Passive: follows or watches without joining; medic and rescue jobs still run (G4, G5).
- Block: no attacks, defence only; about +20 defence [guide excerpt]. G5: "raises defence".
- Taunt: draws enemies and makes the character aggressive [guide excerpt]; defence reportedly drops a lot [wiki excerpt].
- Ranged: prefers the ranged weapon when possible [guide excerpt].
- Chase: pursues runners, sometimes very far, splitting the squad [forum excerpt].
- Bodyguard: defends and follows the chosen character (G5).
- A leader on a move order sprints past danger and does not engage unless hit; cancel the order to make him join (G4).
- Files: no stance (hold, passive, block, taunt, ranged, chase) has a field in fcs.def; their numbers cannot be checked there.
- Practical: tank on Block holds a strong enemy while others work; Passive and Block for the whole town squad before stealing so nobody joins the thief's fight (G2); a walled gate keeps the squad out of a training fight without stances (G3).

## Jobs and priorities
- Jobs run top to bottom; a lower one starts only when every higher one is impossible. Jobs toggle must be on (G4, G7).
- Medic, rescue, put-in-bed go on top for everyone; follow-the-leader at the very bottom (G4). Shift assigns to the whole selection (G2, G4).
- Non-passive characters put fighting and defending allies above jobs; afterwards they heal, carry the fallen, regroup (G4).
- Skeletons need repair kits (robotics); splinting and robot repair appear as jobs once the kit is carried (G2, G4, [forum]).
- [forum] excerpt: the medic job works even with Jobs toggled off.
- Pain points: one always-possible job starves the rest; full storage or a full inventory stalls producers; any job may pull a wounded character out of bed (G4 comments).

## When NPCs attack, flee, help
- Bandits usually attack on sight; many enemies walk past a downed squad, others rob or enslave it (G2).
- Enemies prefer conscious members (G5).
- Holy Nation attacks skeletons and prosthetics on sight and is hostile to non-humans and women (G5, G7).
- Relation -30 is enemy (G1). Files: partly contradicts; "enemy classification" is a per-faction field, fcs.def default -10 ("attack on sight").
- Fleeing. Files: two per-faction rules, "run away ratio of squad size" and "relative to enemy". Non-zero in 11 of 103 faction records: Bloodraiders, Dust Bandits, Outlaw, Grass Pirates, Yabuta Outlaws (0.3 / 0.2); Police, Cannibals, Fogmen (0.3 / 0.3); Starving Bandits, Vagrants, Bar Thugs (0.5 / 0.5). Guides read in full give no morale rule.
- Rescue of strangers. Files: "heals strangers" (first aid to unconscious strangers) is on in 21 factions, among them Holy Nation, United Cities, Shek Kingdom, Traders Guild, Medics Guild, Drifters, Nomads.
- Wild goats and garrus often charge bandits and save the player (G2).
- Quicksave and quickload reset unit AI: beasts turn away, cannibals ignore you (G8).

## What happens to the defeated
- Looting: bandits mostly take food (and medical supplies) now; a disarmed NPC takes a weapon from a downed one; older versions stripped more ([Bandits do not loot](https://steamcommunity.com/app/233860/discussions/1/1318836262672171256/), excerpt).
  - Files: AI tasks "Looting corpses and food", "Looting food from base(desperate)", "Put loot in storage" exist. (No "loot to find weapon" task record in the data:
    docs/vanilla/ref/gear-circulation.md.)
- Slavers take anyone knocked out, not sleeping (G5, G2). Cannibals and fogmen carry the fallen to camp to eat them; skeletons are ignored as food (G2, G5). Files: kidnap, cage and eat-cage-occupant tasks.
- Gate guards arrest after a fight, confiscate some gear, feed, heal and release after the sentence (G2); otherwise may only heal ([forum] excerpt). Detained bandits can be looted at the police station (G5).
- Shek usually leave the downed alone (G2, written "Shrek").
- Player side: looting an unconscious townsperson is a crime [wiki excerpt].
- Advice: pick up downed allies and carry them until they wake (G5); load food into one pack or empty the stores before a raid ([forum] excerpt).

## Guards, alarm, chase and its end
- Town guards protect inside and near the walls; luring bandits to the gate is the standard early tactic and income (G5, G7, G2).
- Crime: a short status (about 3 s) in which being seen starts an attack, and about 30 s after noise or sighting during which guards come knowing where you are (G5).
- Files: AI tasks "Investigate alarms", "Investigate alarms- allies only", "Go Home (Run away)", "Run away!", "Hold position". No chase distance or time limit found.
- Escape: Athletics about 40 outruns most humans (G2, G5); beak things outrun anything on two legs (G2).

## Animals
- Bonedogs, spiders, beak things, raptors eat downed characters (G5, G2); the forum names beak things and spiders as the ones to check first.
- River raptors also break gates for ripe crops; gorillos fight beak things and can be used as a distraction (G2).
- Hunting: choose "loot" on a downed animal; the foraging job then repeats it (G4; commenters say it stopped working).
- Files: tasks "eating any bodies", "eating corpses", "eating crops", "eating food on the ground"; race flag "vampiric" (drains nutrition instead of eating limbs); biomes place nests ("num nests", weighted list, optional fixed markers).
- Animal size and skills grow with age: pup 0-0.4x, teen to 0.6x, adult to 1.1x (G1).

## Squads and campaigns against the base
- First raids can come soon after the first building and can wipe an unready squad (G5: three parties of about eight Shek beat an 18-person group).
- Files and G1 agree: campaigns trigger by faction, per day, scaled between "range near" and "range far"; no-go zones block them unless ignored; "num forces", "squads to use", "special leader", population and tech minimums; victory, loss and retreat stages with their own AI packages. 180 campaign records, 69 with territorial triggers.
- Refusing tribute brings repeated war parties (G6).
- Raiders leave once they have "won" (beaten at least one) or lost; one lure and everybody else hidden ends it. Reports of raiders stuck in a base for hours ([forum](https://steamcommunity.com/app/233860/discussions/0/2146469724211897614/), [wiki: Bandit Raid](https://kenshi.fandom.com/wiki/Bandit_Raid), excerpts).
- Defence advice: do not hold outposts, drag raiders to town guards (G6). Tier 2 walls, one or two gates, U-shaped killzone, turrets inside, searchlights; some enemies break through walls (G6). Walls barely slow enemies (G2).

## Where players struggle and what they advise
- Early fights: run to the gate, do not fight alone (G7); get a second character first (G2); check enemy stats before engaging (G5).
- Losing is the main training for toughness and defence; "playing dead" and getting up is used on purpose (G3, G7). It is deadly near slavers, cannibals and eaters.
- Squad wipe loop: knockout, then animals or slavers; keep a rescuer outside the fight (G5, G7).
- Control pain: Chase and rescue instincts pull people out of walls and into crossbow lines ([forum] excerpts).

## Contradictions
- Staggered target: hittable and comboed [wiki/forum] vs cannot be hit (G5).
- Block and dodge: never both [wiki excerpt] vs dodge also against unblockable swarm hits [forum].
- Simultaneous attackers: shipped value 1 plus race extras vs talk of swarms, 5 slots with mods, Taunt adding slots.
- Looting: "food only" vs "some rob you" (G2); likely version and faction differences.
- Backpack penalty on ranged skills: G6 says none; G3 and the item "ranged skill mult" field leave room for one.

## Not found / unclear
- Morale: no guide read describes it; how the two ratios combine, leader effects and personality effects are unknown.
- Exact stance modifiers (Block, Taunt), Taunt radius, Chase give-up distance, Hold radius.
- Guard chase end, alarm radius, how long hostility lasts.
- When an NPC rescues or carries squad mates beyond "heals strangers" and the rescue task.
- Friendly-fire formula; repair (engineer) priority against combat.
- Nest behaviour (aggro radius, respawn) from a player's view.
- Developer posts: none located. Reddit: not reachable. kenshi.wiki and kenshi.fandom.com pages did not open (excerpts only).
