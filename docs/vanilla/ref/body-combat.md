# Vanilla Kenshi 1.0.x reference: body and combat

Description only. Goes deeper than ../body-and-survival.md and ../combat-and-ai.md ("the notes"); those are unchanged.

Sources and tags:
- [name] = https://kenshi.zone/en/<slug>, read 2026-11-27. A fan site; its "Data and Formulas" parts say they come from game data
  and game code. The method is not verified here. Treat every formula as a claim of that site, not as a developer statement.
- Slugs: [combat] [martial-arts] [armour] [weapons] [crossbows]=item-crossbows [turret]=harpoon-turret [base]=base-building
  [wclasses]=item-weaponsclasses [wdamage]=item-weaponsdamage [wmods]=item-weaponsmodifiers [katanas] [sabres] [hackers] [polearms]
  [blunt]=item-blunt-weapons [heavy]=item-heavy-weapons (the last six: item-<name>) [backpacks]=item-backpacks [ko]=knockout-death
  [medical] [meditems]=food-medicine [limbs]=limbs-prosthetics [robot]=robotic-limbs [hunger]=hunger-food [skills]=skills-stats
  [squad]=recruitment-squad [start]=getting-started [races] [env]=environment-hazards [traps]=confusable-mechanics [mech]=mechanics.
- [game] = the game's own help and tooltip texts (en_GB templates), see ../ingame-instructions.md.
- [data] = vanilla game data (gamedata.base, Newwworld.mod, Dialogue.mod, rebirth.mod), check: ../check/body-combat-check.md.
- [G3] wpegg, training guide, https://gog.com/forum/kenshi/my_kenshi_training_guide_from_zero_to_hero_part_1.
  [G4] https://gameplay.tips/guides/7339-kenshi.html. [RW] https://roguewiki.com/kenshi/guides/kenshi-beginners-guide.
- "DIFF" = sources disagree. "UNVERIFIED" = no check behind it.
- "speed second" = one second at 1x game speed; one game hour is about 109 of them [hunger].
- Some site pages are translations with unusual item names; usual in-game names are used here.

## 1. Flow of a melee exchange [combat]
1. The attacker (not in block stance, within reach) sends the target a strike request.
2. The target's side answers; the first rule that holds applies:
   - target not in a melee task: attacker strikes;
   - target mid-swing, facing the attacker, not yet at its hit point: attacker switches to defending;
   - attacker cannot get one of the target's attack slots: it circles and waits;
   - target staggered or without a target: strikes if a slot is free;
   - target fighting someone else: handled by whether it is blocking or attacking;
   - otherwise one "right to strike" roll on Melee Attack: the loser defends, the winner attacks.
3. Right to strike: higher skill has weight 1 + 0.05 x gap [data], lower has 1; each multiplies a
   random number, larger wins (roll not in data; engine-internal).
   Win rate of the stronger = 1 - 1/(2(1 + 0.05 x gap)): gap 0 50%, 10 67%, 20 75%, 40 83%, 100 92%.
4. The attacker picks a move by skill, carried weight and distance; the defender rolls block or dodge when it picks its
   reaction, not at impact (a failed roll plays a block in the wrong direction).
5. Hit, block or dodge is judged by animation progress. A blocked hit does no damage at all.
6. Cooldown after the strike: hit 0.6, blocked 0.3, dodged 0.2 speed seconds.

### Attack slots (how many strike at once)
- 1 (global data value) plus the race's extra slots, limited to 1-5; fixed at 1 while the target is
  itself attacking or in a special hit reaction [combat] (not in data; engine-internal). 19 races have extra slots: Leviathan
  and Big-Bones 3; Beak Thing, Gorillo and others 2.
- Collapse under numbers comes from stagger, hits piling on one part and block chance never exceeding 95% [combat].

### Block [combat]
- Attack value A = weapon attack mod + backpack and armour bonuses - dust storm penalty + Melee Attack, x attribute multiplier.
- Defence value D = weapon defence mod + backpack and armour bonuses + Melee Defence (+20 in block stance with a weapon).
- Unarmed characters use effective Martial Arts for both.
- Indoors: if the weapon bonus is positive and the indoor mod negative, the bonus is zeroed first, then the mod added
  (defence just adds the mod) [wmods] (not in data; engine-internal).
- d = D - A. d > 0: p = 70 + 1.2d; d <= 0: p = 70 + 1.5d [data]; above 90
  only 0.2 of the excess counts; p clamped to 5-95 (last two not in data; engine-internal).
- Examples: D 30 vs A 70 = 10%; 50/60 = 55%; 50/50 = 70%; 60/50 = 82%; 70/50 = 90.8%; 80/50 = 93.2%; 100/40 = 95%.
- DIFF: 95% needs D - A = 37.5 by this formula; [mech] says "around sixty"; the notes record a plain linear rule with cap 95.
- Against an unarmed humanoid the chance is also multiplied by the defender's martial arts factor: 0.5 at MA 0, 1.1 from MA 2
  (not in data; engine-internal).

### Dodge [combat]
- Only unarmed characters dodge; armed ones only block. A disabled weapon arm makes a swordsman count as unarmed.
- Animals neither block nor dodge: whatever reaches them, and whatever they land, is not parried by them.
- A staggered character cannot block and can only use stagger-dodge moves, armed or not. A failed stagger-dodge roll gives
  dodge XP and retries after 1.2 speed seconds.
- Effective dodge = Dodge [+20 unarmed block stance] - Dodge x (1 - load factor, clamped 0.4-1) - Dodge x (1 - leg health x 1.8,
  clamped 0.5-1) + Dodge x (product of armour dodge multipliers - 1). (not in data; engine-internal)
- [game]: encumbered by heavy equipment, a character can neither dodge nor learn it.
- DIFF: the notes quote "max 95% dodge at 21 levels above" (wiki excerpt); not supported by the formulas above.

### Swing and block speed [combat][heavy]
- Combat weight of a weapon = max(40 x blunt coefficient, weight x maker weight modifier).
- s = 0.1 + clamp((combat weight - effective Strength)/20, 0, 1), clamped to 1.
- base = lerp(min(load factor + 0.5, 1) x (1 - s), 0.5, 1.0) x armour and backpack combat-speed multipliers.
- attack speed = min(1.2, lerp((0.6 Dex + 0.4 A)/100, 0.8, 1.2) x base); block speed = min(4.0, lerp((0.6 Dex + 0.4 D)/100,
  0.6, 4.0) x base).
- Strength enough: base 0.95. Short by 2/6/10/14/18+ levels: 0.90/0.80/0.70/0.60/0.50. Surplus Strength adds nothing.
- Deep water multiplies both by 0.8.
- Weight, speed, cap formulas and water factor: not in data.
- Combat-speed multipliers: Assassin's Rags 1.1, wooden clogs 1.05, heavy armour 0.94 to 1.0 (guide said 0.9 at low grade;
  data: 0.94, ARMOUR class 3, e.g. Samurai Armour), medium and light 1.0. DIFF: [armour] text quotes heavy armour as
  0.87-0.94.

### Damage resolution, in order [combat]
1. Draw the part: race hit weight x "recently hit" factor; lost limbs not counted; some moves exclude head and arms.
   Greenlander: head 80, chest 140, stomach 140, left arm 80, right arm 40, each leg 80 (of 640). Shek and Skeleton right
   arm 60; Skeleton stomach 80; Hive stomach 60 [limbs].
2. The drawn part's factor gets +1 (cap 4), so hits cluster; a healthy part's factor falls 0.01 per time unit (not in data;
   engine-internal).
3. Armour coverage rolls and stacking (section 3).
4. Toughness: all damage x (1 - r), r = lerp(Toughness/100, -0.65, +0.65): x1.65 at 0, x1.0 at 50, x0.35 at 100.
5. x global damage multiplier (new-game option, default 1.0).
6. Part loses cut and pierce; stun is counted separately; blood is lost (section 7). [combat] and [weapons] label the
   0.2 x bleed formula "part health loss", [medical] and [hackers] call it blood loss.

### Stagger [combat][skills]
- Threshold = Toughness x attribute multiplier / 100 x 52, against total damage after armour, Toughness and multiplier
  (26 at Toughness 50, 52 at 100). Animals play no hit reaction. A hit reaction over the threshold is a heavy hit.
- DIFF: the notes give 0.8 per level up to 80 (player guide; data "stumble damage max" 80). 80 x the data's 0.65 damage
  constant equals 52; whether that is the explanation is UNVERIFIED.
- Locked prisoner shackles worn: each hit has a 25% chance of an outright knockout [combat][armour] (not in data;
  engine-internal).

### Other
- Every melee swing at someone, blocked or not, makes the victim's squad treat the attacker as enemy for 7 game hours;
  only a landed hit can create an assault record [combat] (not in data; engine-internal).
- Indoors: polearms, heavy weapons and some long blades lose attack and defence [data]; martial arts
  gains +8 [combat][martial-arts] (+8 not in data).
- No indoor weapon auto-switch and no class-specific "double strike" were found in data [combat].
- Dust storm: up to -10 Melee Attack and Martial Arts, -33.5% Perception and Precision Shooting, no damage [traps] (not in
  data; engine-internal).

## 2. Weapons

### Slots, classes, skills
- Two weapon slots; the top weapon of the primary slot is used; the secondary takes only short weapons [weapons] (not in
  data; engine-internal).
- Six melee classes, each its own skill: Katanas, Sabres, Hackers, Heavy Weapons, Blunt, Polearms.
- "Heavy weapons, polearms and crossbows need both arms" is a player claim, UNVERIFIED [weapons].

### Damage formulas [combat][wdamage]
- S = weapon skill, q = model level / 100.
- cut coefficient = lerp(q, 0.3, 2.0) x weapon cut mult x maker cut mod; blunt coefficient = lerp(q, 0, 2.0) x weapon blunt
  mult x maker blunt mod.
- cut = lerp((S + Dex) x cut coef / 200, floor, 52); blunt = lerp((0.5 S + 1.5 Str) x blunt coef / 200, floor, 52).
- Not in data: coefficient formulas, floors 5.2 and 0.
- Floors: normally cut 13, blunt 0; if blunt coef > cut coef the weapon is "blunt type": cut 5.2, blunt 13.
- Then x target multiplier (robot, animal or human, one of them), x race bonus, x armour output mult, x move power / 100.
- Strength does not raise cutting damage; Dexterity does not raise blunt damage.

### Makers and models [weapons]
- Models by level: Rusted Junk 5, Rusting Blade 10, Mid-Grade Salvage 15, Old Refitted 20, Refitted 25, Catun No.1-3 30/35/40,
  Mk I-III 50/55/60, Edge Type 1-3 70/75/80, Meitou 100.
- Maker (cut / blunt / price / weight): Unknown 1/1/0.3/1; Ancient 0.9/1/0.8/0.7; Catun 1/1.2/1.2/1.2; Skeleton Smiths 1/1/1.2/1;
  Edgewalkers 1.1/1/1.4/1; Cross (Meitou) 1.1/1/2.0/1; Homemade 1/1/1/1. Also Truth Factory No.2 and Expired Works.
- A Meitou cut coefficient is about 5.2-5.7 times Rusted Junk. Rusted models also carry -1 attack/defence [data].
- Meitou cannot be crafted; Edge Type 2-3 only by a critical success. Crafting rules belong to the crafting reference.
  Ratio and craft rules: not in weapon data.

### All melee weapons (raw fields) [katanas][sabres][hackers][polearms][blunt][heavy][wmods]
Columns: attack/defence mod, indoor mod, cut/blunt mult, armour penetration, bleed mult, vs human/animal/robot, reach, base weight.

| weapon | a/d | in | cut/blunt | pen | bleed | h/a/r | reach | kg |
|---|---|---|---|---|---|---|---|---|
| Wakizashi | +2/-2 | +4 | 0.9/0 | -0.3 | 1.2 | 1.1/1/0.6 | 16 | 1 |
| Katana | +4/-4 | 0 | 1.0/0 | -0.3 | 1.2 | 1.1/1/0.6 | 21 | 2 |
| Guardless Katana | +6/-6 | 0 | 1.0/0 | -0.3 | 1.3 | 1.1/1/0.6 | 21 | 1 |
| Ninja Blade | +2/-4 | 0 | 0.8/0 | -0.2 | 1.1 | 1.1/1/0.6 | 21 | 1 |
| Topper | 0/0 | -4 | 1.1/0.1 | -0.15 | 1.0 | 1/1/1 | 25 | 8 |
| Nodachi | +4/-4 | -4 | 1.2/0 | -0.2 | 1.2 | 1.1/1/0.6 | 25 | 8 |
| Horse Chopper | -4/+4 | 0 | 1.0/0.25 | 0 | 0.9 | 1/1/1 | 18 | 6 |
| Holed Sabre | -4/+6 | 0 | 1.0/0.25 | 0 | 0.9 | 1/1/1 | 18 | 6 |
| Foreign Sabre | -4/+8 | 0 | 1.2/0.15 | 0 | 1.0 | 1/1/1 | 20 | 8 |
| Desert Sabre | 0/+2 | 0 | 1.1/0.25 | 0 | 1.0 | 1/1/1 | 22 | 8 |
| Longsword | -2/+2 | 0 | 1.0/0.15 | -0.15 | 0.9 | 1/0.9/0.9 | 20 | 4 |
| Ringed Sabre | -2/+4 | 0 | 1.2/0.25 | 0 | 0.9 | 1/1/1 | 20 | 8 |
| Flesh Cleaver | 0/-2 | 0 | 0.6/0.6 | 0.3 | 0.5 | 1.2/0.9/1.15 | 16 | 6 |
| Short Cleaver | 0/0 | 0 | 0.7/0.7 | 0.1 | 1.0 | 1/0.9/1.2 | 17 | 6 |
| Moon Cleaver | 0/-2 | 0 | 0.7/0.8 | 0.3 | 0.5 | 1/0.9/1.2 | 18 | 6 |
| Combat Cleaver | 0/0 | 0 | 0.75/0.7 | 0.3 | 0.75 | 1/0.9/1.25 | 19 | 6 |
| Paladin's Cross | 0/+2 | -2 | 0.8/0.8 | 0.3 | 0.75 | 0.9/0.9/1.5 | 23 | 8 |
| Long Cleaver | 0/-2 | -4 | 0.8/0.8 | 0.3 | 0.75 | 1/0.9/1.2 | 25 | 13 |
| Fragment Axe | 0/0 | -6 | 0.3/1.8 | 0 | 1.0 | 1/1/1 | 32 | 18 |
| Bull Horn Axe | 0/0 | -4 | 0.3/1.8 | 0 | 1.0 | 1/1/1 | 32 | 18 |
| Plank, Exile Plank | 0/0 | -6 | 0.8/1.2 | 0 | 1.0 | 1/1/1 | 30 | 10 |
| Falling Sun | 0/0 | -6 | 1.2/1.0 | 0 | 1.0 | 1/1/1 | 25 | 10 |
| Iron Stick (see DIFF) | -2/-2 | +2 | 0.1/0.7 | 0 | 0.3 | 1/0.9/1 | 18 | 2 |
| Iron Club (see DIFF) | 0/0 | +2 | 0.1/0.85 | 0 | 0.3 | 1/0.9/1 | 18 | 2 |
| Spiked Club | -2/0 | 0 | 0.3/1.0 | 0.3 | 2.0 | 1/0.9/1 | 18 | 4 |
| Mercenary Club | -2/0 | 0 | 0.2/1.0 | 0.3 | 0.3 | 1/0.9/1.2 | 18 | 4 |
| Jitte | 0/+8 | +4 | 0/0.9 | 0 | 0.1 | 1/1/1 | 18 | 3 |
| Heavy Jitte | 0/+8 | -2 | 0/1.3 | 0.1 | 0.1 | 1/1/1 | 21 | 6 |
| Polearm | +6/0 | -8 | 0.5/0.5 | 0.3 | 1.0 | 1/1.5/1 | 28 | 5 |
| Heavy Polearm | +4/0 | -4 | 0.7/0.4 | 0.3 | 1.0 | 1/1.25/1 | 26 | 5 |
| Naginata | +6/0 | -8 | 0.8/0.2 | 0 | 1.0 | 1/1.5/1 | 28 | 3 |
| Polearm Katana | +4/0 | -4 | 0.85/0.2 | -0.15 | 1.0 | 1.25/1.25/0.8 | 26 | 1 |
| Staff | +8/0 | -6 | 0.05/0.8 | 0 | 0.1 | 1/1/1 | 23 | 1 |
- Race bonuses: Desert Sabre x2 spider and Skimmer, x1.5 small spider, x1.25 Bonedog; Falling Sun x1.5 Beak Thing, Gorillo,
  Leviathan. No weapon has a pierce multiplier.
- DIFF: [blunt] and [wdamage]/[wmods] give the Iron Stick (Rod) and Iron Club each other's modifiers and blunt multipliers.
  [data] = table.
- DIFF: [katanas] calls the class pure cutting; the Topper has a small blunt value in [wdamage] [data: 0.1].
- Inventory weight rises with grade for high-blunt weapons, so listed kg differ between pages (heavy weapons 10-18 base,
  20-36 at Mk I in [wdamage]); growth by grade is not in data.

### Single hit at Mk I, skill = Dex = Str = 50, unarmoured [wdamage]
Computed by the site, not stored in data. Blunt 34-46; hackers 42-52 (robots 48-78); heavy 61-66; katanas 31-40 (robots
19-24); polearms 35-39; sabres 39-46.
Combat weight there: katanas 1-8, sabres 6-10, polearms 8-32, hackers 24-32, blunt 28-52, heavy 40-72.

### Class behaviour as described [wclasses][game]
- Blunt: damage becomes stun, little blood (Spiked Club excepted); victims seldom die. Used for captives and bounties.
- Hackers: part cut, part blunt, armour piercing, bonus vs robots, small penalty vs animals; Holy Nation choice vs machines.
- Heavy: highest single hit and reach; Strength-gated; no penetration; poor indoors.
- Katanas: light, fast, offensive, bleed heavily, weak vs armour and robots.
- Polearms: reach, bonus vs animals, wide sweeps that can hit several; poor indoors.
- Sabres: defence bonus, attack penalty, cut with some blunt.
- Moves hitting several: left sweep up to 3, katana standing sweep 2, heavy downcut and heavy swing unlimited; the katana
  two-part downcut and sweep have power below 100 (80/60, 80) [katanas][polearms]. Downed characters have two low attacks.

## 3. Armour

### Classes and materials [armour]
| | clothing | light | medium | heavy |
|---|---|---|---|---|
| cut resistance multiplier | 0.4 | 0.8 | 0.9 | 1.0 |
| blunt resistance multiplier | 0.1 | 0.7 | 0.9 | 1.0 |
| athletics multiplier (low to high grade) | 1 | 1 | 0.85-1.0 | 0.80-0.95 |
| combat speed | 1 | 1 | 1 | 0.94-1.0 |
| stealth | 1 | 1 | 0.9 | 0.0-1.0 |

- Heavy column (guide said combat speed 0.9-1.0, stealth 0-0.4; data: 0.94-1.0 and 0.0-1.0, ARMOUR class 3 items).
- Not in data: class multipliers, material curves, athletics by grade (item field 1.0 on all vanilla body items).

| material (grade 0 to 1) | cut | blunt | pierce points | weight factor |
|---|---|---|---|---|
| cloth | 0-0.10 | 0-0.30 | 0 | 0.10 |
| leather | 0-0.55 | 0-0.40 | 0-35 | 0.25 |
| chain | 0.05-0.65 | 0-0.30 | 0-60 | 0.90 |
| plate | 0.10-0.85 | 0-0.60 | 0-90 | 1.00 |
- cut res = clamp(lerp(q, material) x class mult + lerp(q, 0, cut bonus), 0, 0.9); blunt the same, cap 0.8; pierce points =
  lerp(q, material) x item pierce mult, no cap. Shirt slot: cut and blunt x0.8, pierce x0.5 (not in data; engine-internal).
- q = grade level/100. Six grades: Prototype 5, Shoddy 20, Standard 40, Good 60, Specialist 80, Masterwork 95. (Levels not in
  data.)
- Standard to Masterwork (cut/blunt/pierce): Leather Shirt 14/9/7 to 33/21/17; Black Plate Jacket 25/14/14 to 58/34/33;
  Samurai Armour 40/26/36 to 81/62/86; Crab Armour 44/28/43 to 90/67/103; Tin Can 48/27/81 to 90/60/180.

### Coverage, layering, penetration [combat][armour]
- Coverage = chance per hit that the piece counts for the struck part; 85% means about one hit in 6.7 ignores the piece.
- Each piece rolls separately. Cut: C += res x (1 - C); blunt likewise; pierce points add; worn order has no effect (not in
  data; engine-internal).
- Cut into stun: S += cut res x item ratio x (1 - C before). Light armour has high ratios (Leather Shirt 0.5), heavy low
  (Samurai 0.1). stun = original cut x S; cut x (1 - C); blunt x (1 - B); pierce = max(0, pierce - P).
  [armour] adds that blocked pierce x S also becomes stun; [combat] does not.
- Penetration ap: C and B x (1 - ap), clamped to 0.9. Positive weakens armour, negative (katanas) strengthens it. (Clamp not
  in data.)
  Share of cut that passes armour C 0.7: ap +0.3 51%, +0.1 37%, 0 30%, -0.3 10% [hackers].
- DIFF: the notes (wiki excerpt) say layers are checked in a fixed order; these pages say order is irrelevant.

### Penalties [armour][backpacks]
- Stealth, dodge and combat speed multiply across all pieces and the backpack; athletics takes only the worst piece
  (best bonus x worst penalty) (not in data; engine-internal). Leg armour and boots affect athletics; helmets have no
  movement or speed penalty.
- Attack/defence modifiers: Tin Can attack -5; Samurai Armour attack -8, MA -10; Crab Armour attack -10, MA -10;
  Hive Prisoner Shackles -15/-15 [skills]. Samurai Helmet dodge x0.6, Perception -20; Police Helmet dodge x0.6, Perception -10.
- Assassin's Rags: dodge and Dex x1.2, assassination x1.3, attack +8, MA +6, defence -4, combat speed x1.1.
- Nothing on back and no body armour: dodge x1.1, stealth x1.2 (and a dexterity bonus per [backpacks]) (not in data;
  engine-internal).
- Backpacks (attack and defence / attack speed / stealth): Small -2/0.95/0.85; Medium and Wooden -5/0.9/0.5; Large
  -10/0.8/0.25; Thieves -2/1.0/1.0; Small Thieves 0/1.0/1.0; Garru/Bull (animals) -4/0.8/1.0. Worn pack counts contents
  at 50% weight (Thieves 40%).
- Few race limits: Hive drones cannot wear most metal helmets or any shoes; Skeletons no helmets, shirts, shoes [races].
- Weather protection adds piece by piece, uncapped; Skeletons and animals ignore all weather [armour][env] (not in data;
  engine-internal).

## 4. Martial arts [martial-arts][combat]
- Weapon grade does not apply. U = (MA + gear unarmed bonus + 8 indoors - dust storm) x lerp(load factor, 0.2, 1) x others.
- damage = max(1, lerp(U/100, 0.25, 1.0) x (0.8 Toughness + Strength + 10)); blunt share = lerp(U/100, 1.0, 0.4), rest cut.
  Not multiplied by the melee damage constant. Dexterity adds speed, not damage. Formula not in data; data has a
  separate "unarmed damage mult" (guide said no such factor; data: 0.8, CONSTANTS).
- Computed: MA = Str = Tough = 10: 9; 50: 62; 80: 131 (before move power, armour). Reach is very short.
- Moves unlock by level: bad punch (up to 20) and headbutt (up to 6) drop out; low kick 5; palm 15; double punches 25;
  flying kick 30 (load 50% or less); mid double 35; heavy kick 45 (load 40% or less, power 180); jump knee 55 (not
  over-encumbered at all). Power range 40-180.
- Defence: dodge only; block stance gives +20 dodge.
- Fist injury: hitting metal or robots (even blocked) hurts an attacker who is not a Skeleton and has no robot arm; it also
  gives Toughness XP (not in data; engine-internal). Gear multiplier: Martial Artist Bindings 0.3, Mercenary Plate 0.5, crab
  armour 0.1, Assassin's Rags 0.
  "No injury at MA + Toughness 200" is community-tested, UNVERIFIED.
- Gear adds 2-6 MA (bindings, gi, rags, sleeveless dustcoat); samurai and crab armour -10.
- [game]: at ordinary skill an unarmed fighter is at a large disadvantage against an armed one; legends of masters.
- Users: Tinfist (MA 110), Anti-Slavers, Fishmen, Gorillo bandits.

### Animals [combat]
- No weapon skill (Martial Arts is their weapon), strength of attack scales with age. Attack mix differs: Skimmer mainly
  pierce (about 88 pierce vs 20 cut at 50s), dogs mainly cut (about 76 cut vs 44 pierce; computed). Animals use no bandages
  [medical].

## 5. Ranged: crossbows and turrets

### Crossbows [crossbows][combat][weapons]
- Needs: crossbow equipped, matching bolts, ranged order on. Four bolt types. Damage is pure pierce; bleed mult 0.5-1.5
  (guide said 2.0; data:
  0.5 Junkbow and Tooth Pick, 0.6 Ranger, 1.0 Oldworld, Spring Bat, Eagle's Cross, best grade 1.5; CROSSBOW "bleed mult").
- Standard grade (damage / range m / reload s / kg): Junkbow 14-25/34/2.6-3.6/4; Tooth Pick 14-26/42/1.7-3.0/4; Spring Bat
  45-68/46/4.1-6.8/12; Ranger 28-43/68/2.6-4.3/7; Oldworld MkI 31-49/92/3.1-4.3/13; MkII 46-60/96/3.3-7.4/15; Eagle's Cross
  64-98/166/4.6-9.2/18. 10 range units = about 1 m (taken from the turret panel, UNVERIFIED for crossbows).
- Grade raises damage, range, reload, accuracy and bolt speed. Standard Samurai Armour removes 36 pierce.
- Aim error = max(0, weapon deviation x (1 - 0.005 x (Crossbows + Perception))), uniform per shot; zero at a sum of 200. (Not
  in data; each crossbow has "accuracy perfect skill" 60-90.)
  Unskilled deviation: Junkbow 9.6, Eagle's Cross 2.1 degrees at standard grade.
- Height: up to x1.5 shooting down, down to x0.6 shooting up (not in data; engine-internal).
- The global damage multiplier applies twice (at firing and at hit): setting 2 gives about x4 (not in data; engine-internal).
- Friendly fire: bolts collide with allies. Precision Shooting lets a bolt pass through non-enemies with chance min(1, skill x
  0.015), certain from 66.67 [weapons][skills] (not in data; engine-internal). DIFF: [crossbows] says only the skill field is
  known, use not traced; the
  notes (wiki excerpt) put the cap near two thirds of the skill. [game]: injuries reduce Precision Shooting.
- [game]: Dexterity helps handling and reloading; Perception affects accuracy at distance and on moving targets. How reload
  time depends on skill is not worked out [crossbows].
- No cover system: both sides stand and shoot [combat].

### Turrets [turret][base][game]
| turret | power use | power value |
|---|---|---|
| mounted crossbow / II | 0 | 55 / 75 |
| harpoon / II (II with spotlight) | 3 / 5 (9) | 75 / 90 |
| twin harpoon / multi-barrel | 5 / 10 | 80 / 50 |
- Shot = random(0.75-1.25) x power value x research bonus x (0.2 + 0.8 x power ratio) x height factor x wall bonus.
- Shot formula and factors: not in data.
- Height factor 1.0-1.5 down, 1.0-0.6 up, full at about 300 units difference. Wall bonus: tier III 1.1, IV 1.2, V 1.3.
- Harpoon turret: range 120 m, reload 2-4 s, unskilled error 3 degrees; error x (1 - 0.005 x (Turrets + Perception)).
- Operator: no weapon in hand, one good arm, carrying nobody; powered turret needs power.
- Aiming and firing train Turrets and Perception; reloading trains Turrets and Dexterity.
- [game]: mounted crossbow has a 180 degree arc (not in data) and is weak vs heavy armour; an option makes gunners fire first
  at
  dangerous neutrals (animals, bandits). Raiders that breach a wall go for the turret shooting at them [base].
- Wall tiers and base layout belong to the base references.

## 6. Stances, orders, jobs (player squad)

| control | effect |
|---|---|
| Block | no attacks, defence only; +20 Melee Defence [game]; +20 Dodge instead when unarmed [combat] |
| Passive | never starts combat even when allies need help; fights only when attacked; targeted less [game] |
| Hold position | does not run to fight or to help; fights what comes close; still shoots, will not move for a shot [game] |
| Chase | pursues enemies until knocked out [game] |
| Taunt | noisy and conspicuous to draw attacks [game]; aggro also depends on damage and distance [squad] |
| Ranged | ranged weapon first, melee last resort [game]; off means no crossbow or turret use [squad]; on by default |
| Sneak | stealth; a downed character who wakes stays down and crawls [game] |
| Medic | heals everyone in the squad including self; needs a kit in inventory [game] |
| Rescue | picks up wounded allies and puts them in beds of own buildings nearby [game] |
| Jobs toggle | off stops jobs; first aid unaffected [squad]; on by default |
- Game texts in data cover only Block, Passive, Chase, Taunt.
- DIFF: [squad] gives Block "+20 defence and dodge" together; [combat] says one or the other by weapon.
- DIFF: [squad] says Hold also affects first aid; no other detail.
- Block stance cannot be used crouched, crippled, playing dead or unconscious [combat].
- Taunt radius, chase give-up distance, hold radius and any hidden stat change of taunt are not found.
- Jobs: shift-click assigns; list order is priority, top first [game]. A medic job makes a character playing dead get up to
  treat others [ko].
- Player practice: one fighter on Block tanks while others strike [combat]; a medic kept Passive and hidden until the fight
  moves on [start]; whole squad down: Passive + Sneak, medic job off [squad]; lure weak bandits to town guards [start].

## 7. Knockout, bleeding, death

### Parts and states
- Seven parts: head, chest, stomach (vital), two arms, two legs. A part holds HP, stun (fades alone), bandaged amount, splint.
- Part HP: Greenlander, Scorchlander 100; Shek 125; Skeleton 200; Hive Prince 80; Worker 75 (head 125); Soldier 100 (head 200)
  [races]. DIFF with the notes' older Hive figures (Worker head 100).
- Limb below 0: cannot fight or walk properly [game]. Run speed factor = clamp(worse leg ratio x 1.8, 0, 1): no penalty above
  55.6% [ko] (not in data; engine-internal). Head damage lowers Field Medic and Robotics (floor applies) [medical]; Head
  "affects skills" 0.6
  (guide said about 0.45% per 1%; data: 0.6, LOCATIONAL_DAMAGE Head; Right Arm 1.0, Left Arm 0.25).

### Down [ko][medical]
- Down if a vital part (hp - stun) goes below 0, or blood goes below 0.
- KO point K = 10 + 75 x Toughness/100, as -K. Vital between -K and 0 at timer end: gets up hurt. Below -K: recovery coma
  until above 0. [game]: a "dying" character below a shown threshold cannot save himself and needs rescue.
- Timer (speed seconds) = 20 + M x (0.25 x vital deficit % + part factor x negative-part % + 0.5 x lost blood %),
  M = 3.0 at Toughness 0 to 0.75 at 100; part factor head 2, chest and stomach 1, limbs 0.5. Chest -20 with 100/120 blood:
  195 at Toughness 0, 64 at 100. (Inner weights 0.25, 0.5 not in data.) DIFF: [medical] words it as the whole sum x M; the
  worked figures fit the base 20 outside.
- The vital term uses hp + stun, so pure stun shortens the timer; [ko] calls it an apparent code slip. "Blunt knockouts wake
  sooner" is UNVERIFIED.
- Blood knockout, playing dead, ways of death: not in data.
- Blood knockout: blood must return to 0 to wake; only above 25 is the blood flag cleared. [medical]: a second blood
  knockout needs -25.
- Playing dead: when the whole squad is down, conscious members lie still until enemies leave; any order makes them rise
  [ko][game]. Conditions per [G4] (UNVERIFIED): no ally within about a screen, two conscious enemies near, not in coma.

### Death: three ways [ko]
- blood below minus maximum blood; hunger below 0; a vital part's (hp - stun) below minus its maximum (stun counts).
- Maximum blood: race min + (max - min) x Strength/100 for humans (75-150); Hive 50; Skeleton 100 ("oil") (Strength scaling
  not in data).
- [medical] also prints this line as "human max HP"; it is the blood pool.

### Bleeding [ko][medical]
- Immediate loss at the hit = (cut + pierce) x 0.2 x weapon bleed x race bleed.
- Wound bleed = max(cut, pierce) x 0.001 x weapon bleed (crossbows: section 5); each wound clots at 0.00085 per second;
  small wounds stop in about half a minute. Pure blunt wounds do not bleed. These per-second figures are the guide's;
  the data constants are ten times larger (0.01 "bleed rate", 0.0085 "bleeding clot rate", CONSTANTS), in units not
  settled (probably an engine time factor).
- Loss per second = (sum of wounds + stump bleed) x Chance of death x 1.2 x race bleed (1.2 not in data).
- Blood returns only once bleeding stopped: 0.04 x race heal rate per second (guide), doubled in a bed; data constant 0.4
  (CONSTANTS "blood recovery rate"), units not settled.
- Race bleed / heal: Greenlander 1/1; Scorchlander 0.9/1.1; Shek 0.9/0.8; Hive 0.3/1; Skeleton 0.1/2.
- DIFF: the notes (data) mention extra loss from any part below zero; these pages tie stump bleed to missing limbs only.
  [data] agrees with the notes ("extra blood loss from bodyparts").

### Wound degeneration (festering) [ko][medical]
- Starts when missing HP (not covered by bandage) exceeds 20%; intensity s rises to 1 at 90% missing; x0.25 while hp +
  bandaged is above 0 (not in data; engine-internal). The UI shows "<" from 20 and "<<" beyond a full part.
- HP lost per second = 0.05 x 1.5 x Chance of death x D x s x 1.2; D = 1.70 / 1.28 / 0.865 / 0.45 / 0.03 at Toughness
  0/25/50/75/100 (0.05 and 1.2 not in data). Above about 102 the formula turns negative (self-closing wounds, e.g. Esata)
  [skills], UNVERIFIED.
- Any bed stops it (not in data). Non-vital parts of Skeletons and robot limbs do not fester; [game]: skeleton limbs don't
  degenerate.

### Who takes the downed [ko][traps]
- (Not in data.) Slavers and slaving powers enslave; cannibals and Fogmen carry off to eat; Skin Bandits use the peeler;
  animals eat on the
  spot; guards cage the wanted; ordinary bandits mostly rob. Only a recovery coma lasts through being bitten: a normal
  knockout wakes at the bite [traps]. Details belong to the factions and creatures references.
- Eaten alive: damage to one natural part at a time, x2.0 to x0.4 by Toughness; limbs can come off; after more than five
  bouts the character is removed [ko].

## 8. Medicine

### Kits [medical][meditems][ko]
| item | charges | skill ceiling | base price |
|---|---|---|---|
| Basic / Standard / Advanced First Aid Kit | 150 / 400 / 1000 | 5 / 40 / 100 | 200 / 500 / 1000 |
| Splint Kit / Advanced | 100 / 100 | 25 / 50 | 600 / 1500 |
| Skeleton Repair Kit / Authentic | 500 / 100 | 50 / 20 | 500 / 250 |
- Base price (guide said 76/147/265, 212/311, 4341/1865; data: as in the table, ITEM "value").
- Effective skill = min(Field Medic or Robotics, kit ceiling); treating yourself x0.8 (not in data; engine-internal).
- Bandaging per second = lerp(skill/100, 1, 15) x 3: 5.1 at 5, 19.8 at 40, 45 at 100. Without a kit: fixed 1. (The 1-15 range
  is not in data.)
- Bleed stopped per wound per second = 6 x lerp(skill/100, 0.0005, 0.03): 0.012 / 0.074 / 0.18 (no kit: as skill 5) (not in
  data; engine-internal).
- Kit use per second = 2.0 at skill 0 to 0.1 at 100 (guide; own skill, not the ceiling), by time not by amount; the data
  constants are ten times larger ("medkit drain 1" 20, "medkit drain 99" 1.0, CONSTANTS), units not settled.
- A kit first stops bleeding, then marks damage as bandaged; only bandaged damage turns back into HP.
- Order of use "body, then backpack, least filled first" and part order "blood, head, chest, stomach, arms, legs":
  [medical] states both; [ko] notes both are unsupported by data. UNVERIFIED.

### Recovery and beds [medical]
- Bandaged to HP per second = min(bandaged, 0.05 x 0.25 x P), P = race heal x bed x max HP/100; stun fades at 0.05 x stun
  recovery x 0.25 x P. Robot parts convert x250. Flesh parts of prisoners x2 (x250 and x2 not in data).
- Bed multiplier: bed 8, camp bed 4, Fishman bed 2, old bed 1, Skeleton Repair Bed 8 (10 power). Research does not raise it.
- Beds also stop festering, double blood return (both not shown by data) and cut hunger to a third [data]. A bed does not
  heal an unbandaged cut.
- Animals and self-healing races recover without bandages.

### Splints [medical][ko][game]
- Arms and legs only, with bandageable damage (stun alone cannot be splinted); temporary support, no healing.
- Cap and speed formulas: not in data.
- Cap = min(stun + bandaged, 1 + medic skill), effective HP not above 50: about 26 with the basic kit, 51 advanced.
- Speed = lerp(skill/100, 1, 15) x 3. [game]: splinted amount also counts against amputation.
- [medical]: only Hive Worker and Prince legs can be splinted back to full running speed. NPCs do not use splints [meditems].

### Skeletons and robot limbs [medical][ko][limbs]
- First aid kits do nothing; repair kits with Robotics, at x0.33 application speed.
- Wear: each injury adds (cut + pierce + blunt) x 0.04 to a permanent loss of maximum HP. Only a powered Skeleton Repair Bed
  removes it (0.1 x repair amount per second). (0.04 and 0.1 not in data.)
- Organic characters need the repair kit in inventory, not backpack, when the medic job is assigned [medical].
- A Skeleton playing dead usually does not repair itself unless ordered at the moment of knockout [medical].

## 9. Limb loss and prosthetics

### Loss [limbs][ko][game]
- A limb comes off when hp - stun + splint falls below -100 (guide said minus the part's maximum; data: no field holds
  the threshold, the game's option text says -100, main.pot options.cpp:465). Options: Never; Rare (default: only on a hit);
  Frequent (also by festering). Limbs can still be eaten off with the last two. Data "severance" flag: true on head, stomach,
  arms,
  legs; false on chest (guide said head and torso never come off; data: LOCATIONAL_DAMAGE).
- DIFF: [game] tooltip says "below -100"; the pages use the part's own maximum (equal for a 100 HP part).
- On loss: blood -5 to -30, a stump wound (bleed 0.2) and continuing stump bleed (0.002 per point below 0) until bandaged or
  a prosthetic is fitted; a severed limb item drops (not for Skeletons); 300 Toughness XP [ko][limbs] (not in data;
  engine-internal).
- DIFF: [medical] says the 5-30 comes off the severed limb's HP; [ko] and [limbs] say blood. [skills] lists limb loss as XP
  coefficient 4.5 rather than 300.
- A lost leg drops the character. Animals neither lose limbs nor take prosthetics.
- "Only sharp weapons sever" (loading tip) is called wrong by [limbs]: blunt and weather sever too.

### Prosthetics [robot][limbs]
- Fitted only after the natural limb is gone (all races); left and right differ; takes the limb's HP slot; does not fester.
- Six grades. HP by grade: Economy 35-100; Skeleton 50-175; Scout, Steady, Thief 50-150; Industrial Lifter arm 70-200;
  KLR arm 100-250, leg 100-300.
| model (masterwork) | HP | main effects |
|---|---|---|
| Economy arm / leg | 95 | arm: Dex -21%, crossbows -12%, lockpick and thieving -52%; leg: athletics -14%, stealth -14% |
| Skeleton arm / leg | 170 | arm: Dex +25%, thieving -11%; leg: athletics +10%, stealth -33 to -43% |
| Industrial Lifter arm | 195 | Strength +24%, thieving -12% |
| KLR arm / leg | 245 / 290 | arm: Str +10%, Dex +10%, thieving -9%; leg: stealth -52% |
| Stealth / Scout leg | 170 / 145 | stealth +25%, athletics +5% / athletics +38%, stealth -9% |
| Steady arm / Thief's arm | 145 | crossbows +25%, Dex +20% / thieving +25%, Dex +20% |
- Most limbs reduce swimming (-16 to -50%). Low grades can be far below flesh.
- Advertised unarmed bonuses are reported to do nothing (UNVERIFIED). Reported: unequip + save + load clears wear.
- Steady and Thief's arms cannot be crafted. Where sold and how made: economy and crafting references.
- The Holy Nation treats wearers as Skeletons [limbs]; details in the factions reference.
- Deliberate amputation (Frequent setting, peeler, character creation) is used to fit better limbs [limbs].

## 10. Hunger and food [hunger][meditems]
- Scale 0-300. Player characters eat below 250 from own items, then worn backpack, then (below 225, sharing on) packs of
  squad members within about 200 units; NPCs want food below 210. No eating in melee. No thirst. Food never spoils.
- Eating and penalty thresholds: not in data.
- Below 200 penalties start; below 100 "starving" (full penalty); below 0 death.
- Loss: 1 point of 100 per game hour x multiplier / 60, divided by the Hunger time option. Multiplier: moving or fighting
  1 + 0.7 x overload (max 1.7); idle 0.8 (not in data); bed, unconscious 0.33; at machines mostly 1.0, mines and training
  1.2, chair 0.66.
- Greenlander per 100 points: moving 60 h, idle 75 h, bed about 182 h, heavily overloaded about 35 h.
- Race appetite: Greenlander 1, Scorchlander 0.9, Shek 1.25, Hive Soldier 0.6, Worker and Prince 0.5, robots 0.
- A bite gives at most 50; it digests over 10 game hours (Shek 8, Hive Worker 20) with no hunger loss meanwhile (not in data;
  engine-internal).
- Nutrition = item charges x 0.5.
- Blackouts below 100 - K (K as in section 7): threshold 90 / 71 / 52 / 15 at Toughness 0/25/50/100; while digesting
  100 - 2K, never under 10. Below 10 always. Roll every 1-40 game minutes; duration 60-10 by Toughness x 0.25-2.
- Blackouts, floors, penalty multipliers: not in data.
- Floors that stop starvation: slaves held near 100; non-slaves in NPC cages about 200 (escaped, former slaves 115);
  none for player characters or the player's prisoners. Animals eat squad food only with "feed animals" on.
- Penalty multiplier at 100 and below: Strength 0.10; Swimming about 0.5; Labouring, Engineering, smithing, Farming 0.63;
  Science, Robotics, Cooking, Medic, Turrets 0.70; Dex 0.82; thieving, lockpicking 0.81; Athletics 0.85; Attack, MA 0.93;
  Defence 0.95; Stealth 0.98; weapon skills, Toughness, Dodge, Assassination 1.0. Run and swim speed also x0.5.
- DIFF: [start] gives bed hunger as 0.4; [hunger] 0.33.

| food (nutrition, slots) |
|---|
| Ration Pack, Ancient rations 125 (4); Foodcube 75 (6); Gohan 75 (9); Dustwich 70 (6); Meatwrap 50 (6); Bread 30 (6) |
| Cooked Vegetables, Rice Bowl 25 (9); Dried Fish 20 (3); Chewsticks 20 (6); Dried Meat 15 (4); Grand Fish 15 (6) |
| Raw Meat 15 (4): Scorchlanders, Hive, animals only; Thinfish 10 (3); Foul Raw Meat 10 (4): Hive drones only |
- [meditems] says all Hivers (not Princes per [hunger]) for foul meat. Recipes and prices: economy references.

## 11. How stats and skills grow [skills]

### General rule
- No character level; each skill grows only by the matching action. Skill list: Strength, Dexterity, Toughness, Perception;
  six weapon skills; Crossbows, Turrets, Precision Shooting; Melee Attack, Melee Defence, Dodge, Martial Arts; Stealth,
  Lockpicking, Thievery, Assassination; Athletics, Swimming; Medic, Engineering, Robotics, Science; smithing (3),
  Labouring, Farming, Cooking.
- Every gain x ((101 - level)/101)^2: about 25% left at 50, 1.2% at 90. No hard cap at 100, only vanishing gains
  (DIFF: the notes record a cap of 100). The curve is not in data.
- Equal-level combat hits to reach 10/30/50/80/90: 148 / 569 / 1320 / 5130 / 11018. Work at rate 0.5 to reach 50:
  about 120 game hours; 80: 470; 90: 1008 (computed).
- Time/event gain = 0.02 x amount x E x rate x race x decay; combat gain = 0.075 x coefficient x level-gap x race x damage
  multiplier x decay; E = "XP multiplier" x 0.25 (default 3 [data]; 0.02, 0.075, 0.25 and 20 are not in it). Single gains
  over 20 are discarded. The game help names no
  such option; the notes found it as a data constant.
- Race: favoured x1.2, weak x0.8, also on starting values; the six weapon skills ignore race [skills]. Race lists: races
  reference.
- Race multipliers: not in data.
- Penalties lower only the compared effective value; the decay uses the real level.

### Stronger opponent
- D = 1 + (opponent - me)/K, K = 25 if I am higher, 10 if lower; clamp 0.1-6; each extra attacker (up to five) x(1 + n/10)
  (attackers term not in data).
  +50 or more: x6; +20: x3; +10: x2; equal: x1; -12.5: x0.5; -22.5: x0.1. Effective values (gear, weather, load) compared.
- Compared: my attack and weapon skill vs their Melee Defence (MA if unarmed); my block vs their Melee Attack; dodge vs
  their attack; Toughness vs the damage taken (not in data; engine-internal). DIFF: [G4] says Melee Defence is compared with
  Melee Defence, attack ignored.

### Combat event coefficients
Not in data except Toughness 1.33.

| event | gets XP | coefficient |
|---|---|---|
| hit | Attack (MA if bare), weapon skill | 1 |
| hit | Dexterity | share of cut + pierce in the weapon's damage (pure blunt 0; bare hands 1) |
| blocked / missed | Attack, weapon | 0.5, 0.4 / 0.25, 0.1 |
| I block | Melee Defence, weapon | 0.25, 0.1 |
| I am hit | Melee Defence / Toughness | 2.0 / 1.33 x gap factor |
| dodge move / failed roll without move | Dodge | 0.4 / 0.8, x load freedom |
- Getting up with enemies standing and no friends: k x (enemies + 10) x B, k 3-8 rising with injuries.
- Strength in combat: x (0.1 + clamp((weapon weight - Strength)/20, 0, 1)); bare hands scale with encumbrance.

### Non-combat
- In data: only walking Strength 0.5, Athletics 1.0, carry limit, medic divisor.
- Work rate: default 0.5; Farming 0.75; Turrets 1.0; Crossbows 1.2; Perception 3.0; Thievery, Lockpicking 0.1.
- Strength walking: (encumbrance)^2 capped 0.5, x2 while carrying someone. Carry limit about 1.2 x Strength + 15 kg.
- Athletics: running above 80% of top speed (x1.5), lighter is better; only the player's squad. Swimming 5.0 (10 carrying).
- Stealth: 0.2 per tick baseline, 1.5 with a threat near, x0.1 standing; nobody around, no XP.
- Lockpicking success 1.2, failure 0.24. Assassination success 1.5, failure 4.5, x0.5 in bed, x0.07 captive.
- Thievery 0.6, caught 2.4 but usually nothing. DIFF: [start] says only sleeping (not unconscious) victims give XP and
  none at very high success chance.
- Precision Shooting: pass-through 0.3, hitting a friend 1.5. Crossbows and Turrets: reload, aim, fire.
- Field Medic: gain = treatment time x E / lerp(Medic/100, 15, 150); the only skill without decay (0 to 100 about 101 h).
  Low-tier kits stretch the time and so the XP [medical]. Robotics: same on robot patients, normal decay on machines.
- Being tortured also gives XP.

### Training equipment (maximum skill trained)
| facility | Mk I / II / III |
|---|---|
| Training Dummy (Melee Attack) | 5 / 10 / 15 |
| Locksmith box, Thievery chest, Training Turret | 10 / 20 / 30 |
| Assassination Dummy | 9 / 19 / 29 |
- Data value "output rate" = cap + 1 [data]. DIFF: [game] item texts say the training turrets stop at 5 / 10 / 15.
- Cheapest dummy 0 to cap: about 9 game hours (computed). No facility for Strength or Athletics.

### What players do (practice as reported, not verified)
- Toughness: lose to weak or hungry bandits or in a bandit camp, bandage while playing dead, order to get up among enemies;
  have kits and splints, keep a rescuer outside [skills][G3][G4]. Slavers bandage and feed captives, used the same way.
- Strength: walk overloaded, carrying a person, on haul jobs or following a patrol [G3][G4][start].
- Attack and Dexterity: poor cutting weapons, fight higher defence, keep own effective values low (heavy armour, large
  backpack); sparring with a captive, often a Skeleton repaired between rounds [skills][G4].
- Defence and Dodge: take hits, block stance, fight crowds; unarmed for Dodge [G3][G4][skills].
- Martial Arts: unarmed with MA-penalty gear and high load [martial-arts].
- Often given order: Athletics and Stealth, then Toughness, then Defence, then Attack and Dexterity [skills]; [RW] similar.
- Stats alter flow: Strength (carry, weapon speed, blunt and MA damage, blood pool), Dexterity (attack and block speed, cut
  damage, reload), Toughness (damage taken, stagger, KO point, KO time, festering, blackout), Perception (aim) [skills].

## 12. Settings that act on body and combat [game]
- Chance of death: wound degeneration and blood loss, players and NPCs. Global damage multiplier: battle speed (crossbows
  squared: not in data). Hunger time: higher = slower hunger. Dismemberment: never / rare / frequent. Also squad size and
  squad number.

## 13. Not found or open
- Per-skill base XP constants beyond the site's rates; load factor's exact mapping to encumbrance percent.
- Stance numbers other than Block; how NPCs choose stances; taunt radius.
- Accuracy against moving targets, reload dependence on skill, the extra friendly-fire skill field.
- Playing-dead conditions; blunt knockout duration; fist-injury formula and immunity threshold.
- Assassination success chance and knockout duration formulas (a guide figure is in ../progression-and-races.md).
- Effect of injuries on attack and defence ("attribute multiplier") is named but not broken down in the pages read.
- Checked against vanilla data on 2026-11-28 (../check/body-combat-check.md); nothing was tested in a running game.
