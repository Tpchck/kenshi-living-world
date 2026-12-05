# Check: ref/body-combat.md and the combat, body, skills, hunger parts of map.md against game data

Written 2026-11-28. Read only: no ref file and no game file was changed. Numbers below were read from files, not from the doc.

## Method

- Vanilla = data/gamedata.base, Newwworld.mod, Dialogue.mod, rebirth.mod, read with tools/kmod.py (records named as in FCS).
- "After merge" = the load chain of data/mods.cfg (667 mods, REMOVED applied) with KMM_* taken from build/ (built 27.11 15:27,
  the tree incl. paused work). "inst" = the same chain with the installed KMM_* (27.11 13:55, main c8ce7b9) where it differs.
  "same" = equal to vanilla. Only facts, no judgment. The 667 mods add thousands of records (weapons 48 to 447, armour 142 to
  7397, races 53 to 1968); rows quote the vanilla records the doc names.
- Meaning of fields: fcs.def comments (they say what each CONSTANTS field does) and locale/en_GB/LC_MESSAGES/main.pot (game texts).
- CONFIRMED = the value is in data (record named). DIFFERENT = data value differs from the doc (data value given).
  NOT FOUND = engine-internal or not stored in data (a formula the engine runs, an option, a UI rule).
- Recurring fact: CONSTANTS fields bleed rate 0.01, bleeding clot rate 0.0085, blood recovery rate 0.4, medkit drain 20/1 are
  each 10 times the number the doc prints (0.001, 0.00085, 0.04, 2.0/0.1). The factor is the same everywhere, so it is probably
  a unit of the engine; not verified.
- Conventions: CONSTANTS record = 110-gamedata.quack. D = defence, A = attack, T = Toughness, MA = Martial Arts, q = grade/100.

## 1. Melee flow (doc section 1)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| 1.1 | Right to strike: weight 1 + 0.05 x gap; win rate 50/67/75/83/92% at gap 0/10/20/40/100 | CONFIRMED | CONSTANTS "attack chance factor" 0.05 (fcs.def: 1 + factor x gap); rates are arithmetic of that | 0.075 (KMM_Merged): 71/80/88/94% at gap 10/20/40/100 |
| 1.2 | Random roll of the two weights, larger wins | NOT FOUND | engine | - |
| 1.3 | Attack slots: 1 global | CONFIRMED | CONSTANTS "max num attack slots" 1 (fcs.def: range 1-5) | build 1; inst 5 |
| 1.4 | 19 races with extra slots; Leviathan, Big-Bones 3; Beak Thing, Gorillo 2 | CONFIRMED | RACE "extra attack slots": 19 vanilla races above 0; Leviathan 3, Big-Bones 3; Beak Thing 2, Gorillo 2, Black Gorillo 2, Cage Beast 2, Crimper 2, Boneyard Wolf 2, both robot spiders 2; others 1 | same; Land Bat 0 to 1 |
| 1.5 | Slots fixed at 1 while target attacks or in hit reaction | NOT FOUND | engine | - |
| 1.6 | Block base 70 at equal skill | CONFIRMED | CONSTANTS "base block chance" 70 | 85 |
| 1.7 | p = 70 + 1.2d for d>0; 70 + 1.5d for d<=0 | CONFIRMED | "block chance increase per 10levels" 12; "reduction per 10levels" 15 | increase 5 (0.5 per level), reduction 15; by the doc rule 95% needs D-A = 60 |
| 1.8 | Above 90 only 0.2 of excess counts; clamp 5-95 | NOT FOUND | engine (fcs.def says only "0-100") | - |
| 1.9 | Indoor mod zeroing rule; martial arts +8 indoors | NOT FOUND | weapon field "indoors mod" exists (section 2.9); the rule and the +8 are not in data | - |
| 1.10 | Block stance +20 (Melee Defence; Dodge when unarmed) | CONFIRMED | game text main.pot character.cpp:2816 "defensive ... +20 skill bonus"; no .mod value | - |
| 1.11 | Unarmed defender factor 0.5 at MA 0, 1.1 from MA 2 | NOT FOUND | engine | - |
| 1.12 | Dodge formula (load, legs, armour); dodge only when unarmed | NOT FOUND | armour field "dodge mult" and COMBAT_TECHNIQUE "is dodge" exist; formula engine | Dodge moves changed by move mods |
| 1.13 | Heavy equipment: cannot dodge or learn it | CONFIRMED | game text main.pot statswindow.cpp:963 | - |
| 1.14 | DIFF "95% dodge at 21 levels" | NOT FOUND | no dodge constants in CONSTANTS | - |
| 1.15 | Swing and block speed formulas; caps min(1.2) and min(4.0); deep water 0.8 | NOT FOUND | engine (no speed constants in vanilla CONSTANTS) | CONSTANTS "nitoryu attack speed cap" 1.5; "nitoryu block speed cap" 4.0 |
| 1.16 | Strength gap: divide by 20, share 0.1 floor | CONFIRMED | CONSTANTS "weight strength diff 1x" 20; "weight strength diff max" 1.0; "min strength xp mult" 0.1 (the doc uses these in the XP rule, section 11) | same |
| 1.17 | Combat weight = max(40 x blunt coef, weight x maker weight mod) | NOT FOUND | formula engine; maker "weight mod" in data (2.5) | - |
| 1.18 | Combat speed: Assassin's Rags 1.1, wooden clogs 1.05 | CONFIRMED | ARMOUR 2154 "Assassin's Rags" 1.1; "Wooden Sandals" 1.05 | same |
| 1.19 | Combat speed heavy armour 0.9 (low grade) to 1.0; [armour] text 0.87-0.94 | DIFFERENT | ARMOUR class 3 items 0.94-1.0; lowest 0.94 (Samurai Armour, Ancient and Empire Samurai); no vanilla item at 0.9 | other mods hold 0.5-2.8 on class 3 items |
| 1.20 | Hit weights Greenlander head 80, chest 140, stomach 140, left arm 80, right arm 40, legs 80 | CONFIRMED | RACE 17-gamedata.quack "combat anatomy" v0 | build same; inst head, chest, stomach and right arm 60 each |
| 1.21 | Shek and Skeleton right arm 60; Skeleton stomach 80; Hive stomach 60 | CONFIRMED | RACE Shek, Skeleton "combat anatomy" RA 60; Skeleton S 80; Hive Soldier, Prince, Worker S 60 | build same; inst uniform 60 on those parts |
| 1.22 | Recent-hit factor +1 cap 4, falls 0.01 | NOT FOUND | engine | - |
| 1.23 | Toughness: x1.65 at 0, 1.0 at 50, 0.35 at 100 | CONFIRMED | CONSTANTS "damage resistance min" -0.65, "max" 0.65 | build same; inst -0.85 / 0.85 (x1.85 to x0.15) |
| 1.24 | Melee damage constant 0.65 (80 x 0.65 = 52) | CONFIRMED | CONSTANTS "damage multiplier" 0.65 | same |
| 1.25 | Global damage multiplier, new-game option, default 1.0 | CONFIRMED | game text main.pot titlescreen.cpp:559; value is in the save, not in .mod data | - |
| 1.26 | Immediate blood loss (cut + pierce) x 0.2 | CONFIRMED | CONSTANTS "immediate blood loss" 0.2 | 0.35 |
| 1.27 | Stagger threshold 26 at T 50, 52 at 100; notes 80 | CONFIRMED | CONSTANTS "stumble damage max" 80 (the notes' figure); 80 x 0.65 = 52 is arithmetic, mechanism still unverified | 120 |
| 1.28 | Locked shackles: 25% knockout per hit | NOT FOUND | engine | - |
| 1.29 | Melee swing = enemy for 7 game hours; only a landed hit makes a crime | NOT FOUND | engine | - |
| 1.30 | Polearms and heavy weapons lose indoors | CONFIRMED | WEAPON "indoors mod": Polearm -8, Naginata -8, Staff -6, Heavy Polearm -4, Fragment Axe -6, Falling Sun -6 | Polearm -12, Naginata -12, Fragment Axe -12, Falling Sun -12 |
| 1.31 | Dust storm: -10 attack and MA, -33.5% Perception and Precision Shooting | NOT FOUND | WEATHER records carry no stat fields | - |

## 2. Weapons (doc section 2)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| 2.1 | Two weapon slots; secondary short weapons | NOT FOUND | WEAPON "slot" is 0 on all 48 | - |
| 2.2 | Six melee classes, each its own skill | CONFIRMED | WEAPON "skill category" 0 katana, 1 sabre, 2 blunt, 3 heavy, 4 hackers, 8 polearm; STATS keys katana, sabres, blunt, heavy weapons, hackers, poles | same |
| 2.3 | Heavy, polearms, crossbows need both arms | NOT FOUND | COMBAT_TECHNIQUE heavy swing and Cut left list "use R arm" only | - |
| 2.4 | Damage floors 13 and ceiling 52 | CONFIRMED | CONSTANTS "cut damage 1" 20, "cut damage 99" 80, "blunt damage 1" 20, "blunt damage 99" 80; x 0.65 = 13 and 52 | same |
| 2.5 | Coefficients lerp(q, 0.3, 2.0) and lerp(q, 0, 2.0); floors 5.2 and 0 | NOT FOUND | engine | - |
| 2.6 | Target multipliers human, animal, robot | CONFIRMED | WEAPON "human damage mult", "animal damage mult", "robot damage mult" (values in 2.12) | animal mult 1.2 on Horse Chopper, Desert Sabre; 1.5 on Falling Sun |
| 2.7 | Makers: Unknown 1/1/0.3/1; Ancient 0.9/1/0.8/0.7; Catun 1/1.2/1.2/1.2; Skeleton Smiths 1/1/1.2/1; Edgewalkers 1.1/1/1.4/1; Cross 1.1/1/2.0/1; Homemade 1/1/1/1 | CONFIRMED | WEAPON_MANUFACTURER "cut damage mod", "blunt damage mod", "price mod", "weight mod" (names Unknown, Ancient, Catun Scrapmaster, Skeleton Smiths, Edgewalkers, Cross, Homemade) | Homemade cut 1.1; Edgewalkers weight 0.5; Cross weight 0.3; rest same |
| 2.8 | Models by level (5, 10, 15, 20, 25, 30/35/40, 50/55/60, 70/75/80, 100) | CONFIRMED | maker "weapon models" v0 on MATERIAL_SPECS_WEAPON: Rusted Junk 5 ... Meitou 100; data also has Truth Two- models 40, 45, 50, 55 and Expired models 5, 20, 30 | same; "craft list fixed" off on Refitted, Catun No.3, Mk III, Mk VI, Edge Type 3 |
| 2.9 | Rusted models carry -1 attack and defence | CONFIRMED | MATERIAL_SPECS_WEAPON Rusted Junk -1/-1, Rusting blade- (Expired) -1/-1; Rusting Blade (10) is 0/0 | same |
| 2.10 | Meitou coefficient 5.2-5.7 x Rusted Junk | NOT FOUND | derived from the engine formula | - |
| 2.11 | Meitou not craftable; Edge Type 2-3 only by critical success | NOT FOUND | crafting rule, not weapon data | - |
| 2.12 | Raw table, 32 rows x 8 fields (attack/defence, indoor, cut/blunt, penetration, bleed, human/animal/robot, reach, kg) | CONFIRMED | WEAPON records, all 32 rows equal the data (script comparison). Examples: Katana +4/-4, indoor 0, 1.0/0, ap -0.3, bleed 1.2, 1.1/1/0.6, length 21, 2 kg; Falling Sun 0/0, -6, 1.2/1.0, 25, 10 kg | indoor mod changes on 29 of 32 rows (Katana 0 to 4, Wakizashi 4 to 8, Topper -4 to -8); kg: Nodachi 8 to 4, Topper 8 to 4, Long Cleaver 13 to 9, Bull Horn Axe 18 to 10; Bull Horn Axe cut/blunt 0.5/1.4, ap 0.3; Iron Club 3/-6, 0.5/0.85, ap 0.1, bleed 0.5; weight mult field 0.5 on most |
| 2.13 | DIFF Iron Stick and Iron Club modifiers (pages disagree) | CONFIRMED | the doc table equals data: Iron Stick -2/-2, indoor +2, 0.1/0.7; Iron Club 0/0, +2, 0.1/0.85 | see 2.12 |
| 2.14 | Race bonuses: Desert Sabre x2 Spider and Skimmer, x1.5 Small Spider, x1.25 Bonedog; Falling Sun x1.5 Beak Thing, Gorillo, Leviathan | CONFIRMED | WEAPON "race damage" refs 200/150/125/200 and 150 x 3 | same |
| 2.15 | No weapon has a pierce multiplier | CONFIRMED | pierce 0.0 on all 36 hand weapons; natural weapons carry it (dog 0.5, skimmer 1.0, spiders 1.0, garru 0.4) | same |
| 2.16 | DIFF Topper has a small blunt value | CONFIRMED | Topper blunt 0.1 | same |
| 2.17 | Heavy base weight 10-18 kg; listed 20-36 at Mk I | CONFIRMED | heavy WEAPON "weight kg" 10-18; CONSTANTS "weapon inventory weight mult" 0.5 (fcs.def: scales weight of heavy weapons); grade growth NOT FOUND | same constant |
| 2.18 | Mk I hit examples (blunt 34-46, hackers 42-52 ...) | NOT FOUND | computed by the site | - |
| 2.19 | Class behaviour (katana ap -0.3 and bleed; hackers ap +0.3 and robots; polearm vs animals; sabre defence) | CONFIRMED | matches table fields (Katana ap -0.3, bleed 1.2; cleavers ap 0.3, robot 1.2-1.25; Polearm animal 1.5; sabres defence +2 to +8) | same |
| 2.20 | Multi-hit moves: left sweep 3, katana standing sweep 2, heavy downcut and swing unlimited; downcut/sweep power 80/60 and 80; two low attacks | CONFIRMED | COMBAT_TECHNIQUE "max simultaneous hits": Cut left 3, Cut left static 2, heavy swing 99, heavy downcut 99; "power 1/2": Downward combo 80/60, Cut left static 80/100; ground attack L and R | Downward combo power 80/80, chance 0.6, skill 10-74; Cut left static power 90/100; heavy swing skill 30-29 |

## 3. Armour (doc section 3)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| 3.1 | Class multipliers cut 0.4/0.8/0.9/1.0, blunt 0.1/0.7/0.9/1.0 | NOT FOUND | ARMOUR "class" 0-3 exists (clothing, light, medium, heavy); multipliers engine | - |
| 3.2 | Material curves (cloth, leather, chain, plate) and weight factor | NOT FOUND | ARMOUR "material type" 0-3 exists; curves engine | - |
| 3.3 | Worked figures (Leather Shirt 14/9/7, Black Plate Jacket 25/14/14, Samurai 40/26/36, Crab 44/28/43, Tin Can 48/27/81 at standard) | CONFIRMED | all five reproduce from the data inputs: Tin Can level bonus 5, cut bonus 0.1, pierce mult 2.0; Crab cut and blunt bonus 0.1, pierce 1.2; Samurai blunt bonus 0.05; Black Plate Jacket cut bonus 0.12, class 2, leather; Leather Shirt slot 8, class 1 | Samurai, Crab, Leather Shirt unchanged |
| 3.4 | Six grades Prototype 5 ... Masterwork 95 | NOT FOUND | grade names are strings in kenshi_x64.exe and main.pot, levels are not in data | - |
| 3.5 | Shirt slot: cut and blunt x0.8, pierce x0.5 | NOT FOUND | slot 8 = shirt in ARMOUR; multipliers engine (the Leather Shirt figure above fits them) | - |
| 3.6 | Coverage chance per piece (85% example) | CONFIRMED | ARMOUR "part coverage": Samurai Armour arms and stomach 85, chest 100; Tin Can head 100; Leather Shirt chest and stomach 100, arms 30 | same |
| 3.7 | Layering: C += res x (1 - C); pierce adds; order irrelevant | NOT FOUND | engine | - |
| 3.8 | Cut into stun ratios: Leather Shirt 0.5, Samurai 0.1 | CONFIRMED | ARMOUR "cut into stun" 0.5 and 0.1 | same |
| 3.9 | Penetration clamp 0.9; share passing at ap +0.3/+0.1/0/-0.3 (51/37/30/10%) | NOT FOUND | clamp engine; shares are arithmetic; weapon ap values confirmed in 2.12 | - |
| 3.10 | Stealth, dodge, combat speed multiply across pieces; athletics worst piece | NOT FOUND | item fields exist; combination rule engine | - |
| 3.11 | Athletics heavy 0.80-0.95, medium 0.85-1.0 by grade | NOT FOUND | ARMOUR "athletics mult" is 1.0 on every vanilla body item; 0.8 only on shackles; 1.1 on Wooden Sandals | - |
| 3.12 | Stealth heavy 0-0.4 | DIFFERENT | class 3 items 0.0-1.0 ("stealth mult": Crab Armour 0.0, Crab Shoes 0.2, Tin Can 0.7, Samurai Armour 1.0) | Tin Can stealth 0.7 to 1.0 |
| 3.13 | Attack/MA mods: Tin Can attack -5; Samurai attack -8, MA -10; Crab attack -10, MA -10; Hive Prisoner Shackles -15/-15 | CONFIRMED | ARMOUR "combat attk bonus" and "unarmed bonus": Tin Can -5; Samurai -8 / -10; Crab Armour -10 / -10; Hive Prisoner Shackles attack -15, defence -15 | Tin Can ranged skill mult 0.7 (new); others same |
| 3.14 | Samurai Helmet dodge 0.6, Perception -20; Police Helmet dodge 0.6, Perception -10 | CONFIRMED | ARMOUR "dodge mult" 0.6/0.6; "perception bonus" -20/-10 | same |
| 3.15 | Assassin's Rags: dodge and Dex 1.2, assassination 1.3, attack +8, MA +6, defence -4, speed 1.1 | CONFIRMED | ARMOUR 2154: dodge 1.2, dexterity 1.2, "asassination mult" 1.3, attack +8, "unarmed bonus" 6, defence -4, speed 1.1 | same |
| 3.16 | No back item and no body armour: dodge x1.1, stealth x1.2 | NOT FOUND | engine | - |
| 3.17 | Backpacks (attack and defence / speed / stealth): Small -2/0.95/0.85; Medium and Wooden -5/0.9/0.5; Large -10/0.8/0.25; Thieves -2/1/1; Small Thieves 0/1/1; Garru and Bull -4/0.8/1 | CONFIRMED | CONTAINER "combat skill bonus", "combat speed mult", "stealth mult" | same; Medium backpack (colored) now -5/0.9; Trader's Wooden "encumbrance effect" 0.4 |
| 3.18 | Worn pack counts contents at 50% (Thieves 40%) | CONFIRMED | CONTAINER "encumbrance effect" 0.5; Thieves and Small Thieves 0.4; Garru, Bull 0.1 (not in doc) | same |
| 3.19 | Race limits: Hive drones no shoes, Skeletons no helmets, shirts, shoes | CONFIRMED | RACE "no shoes" on Hive Soldier, Prince, Worker; Skeleton "no hats", "no shirts", "no shoes"; Soldier also "no hats" | same |
| 3.20 | Weather protection adds piece by piece | NOT FOUND | field "weather protection amount" exists; rule engine | - |

## 4. Martial arts (doc section 4)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| 4.1 | Damage = max(1, lerp(U/100, 0.25, 1) x (0.8T + Str + 10)); not multiplied by the melee constant | DIFFERENT | formula NOT FOUND; CONSTANTS has "unarmed damage mult" 0.8 (fcs.def: global multiplier of the damage type), which the doc does not name | 0.55 (Great Anims Mod) |
| 4.2 | Worked values 9 / 62 / 131 | NOT FOUND | computed from 4.1 | - |
| 4.3 | Move unlocks: badpunch to 20, headbutt to 6, low kick 5, palm 15, double punches 25, flying kick 30 (load 50), mid double 35, heavy kick 45 (load 40, power 180), jump knee 55 (load 0); power 40-180 | CONFIRMED | COMBAT_TECHNIQUE ma badpunch max 20; ma headbutt max 6; ma kicklow min 5; ma shotei L min 15; ma Double strike and Double punch high min 25; ma jumpkick min 30, max encumbrance 50; ma Double punch mid min 35; ma mega kick min 45, max enc 40, power 180; ma jump knee min 55, max enc 0; power 2 values from 40 | badpunch max 15; palm min 18; Double strike min 20; mid double 40; jumpkick power 90/30, chance 0.7; mega kick min 55, max enc 50, power 117/29; jump knee min 70, power 65/98; low kick power 53/45 |
| 4.4 | Fist injury multipliers: Bindings 0.3, Mercenary Plate 0.5, Crab 0.1, Rags 0 | CONFIRMED | ARMOUR "fist injury mult" 0.3, 0.5, 0.1, 0.0 | same |
| 4.5 | Fist injury rule; immunity at MA + T 200 | NOT FOUND | engine | - |
| 4.6 | Gear adds MA 2-6; Samurai and Crab -10 | CONFIRMED | ARMOUR "unarmed bonus": Gi 2, Gi Pants 2, Bindings 4, Dustcoat 4, Sleeveless Longcoat 4, Rags 6, Sleeveless Dustcoat 6; Samurai -10, Crab -10 | same |
| 4.7 | Tinfist MA 110 | CONFIRMED | STATS tinfist "unarmed" 110 | same |
| 4.8 | Animal attack mix (Skimmer 88 pierce vs 20 cut; dogs 76 cut vs 44 pierce) | NOT FOUND | natural-weapon multipliers: skimmer cut 0.8, pierce 1.0; dog cut 4.0, pierce 0.5; the numbers are computed | skimmer same; dog "animal damage mult" 1.1, reach 15 |

## 5. Ranged (doc section 5)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| 5.1 | Crossbow table at standard grade: damage, range, reload, kg for 7 models | CONFIRMED | CROSSBOW records: min/max damage "pierce damage min/max 0/1", "range"/"range 1", reload min/max, "weight kg" read at q 0.4 and times the grade multiplier lerp(0.4, "bow damage 1" 1.1, "bow damage 99" 1.3) = 1.18: Junkbow 14-25 / 34 m / 2.6-3.6 s / 4 kg and the other six within rounding | pierce damage x1.5 (Junkbow best-grade 15-24 becomes 23-37); reload min x1.5-1.7, max x1.5-2.5 (Junkbow max 4 to 10); range and kg same |
| 5.2 | Four bolt types | CONFIRMED | CROSSBOW "ammo": Bolts Regulars, Toothpicks, Heavies, Longs | same |
| 5.3 | Bleed mult 2.0 for crossbow damage | DIFFERENT | CROSSBOW "bleed mult" 0.5 Junkbow and Tooth Pick, 0.6 Ranger, 1.0 Oldworld, Spring Bat, Eagle's Cross (best grade 1.5) | 0.25-0.9 (Junkbow 0.25, Eagle's Cross 0.75/1.25) |
| 5.4 | 10 range units = 1 m | NOT FOUND | unit not in data (GUN_DATA Turret 00 range 1200 fits 120 m) | - |
| 5.5 | Unskilled deviation: Junkbow 9.6, Eagle's Cross 2.1 degrees | CONFIRMED | CROSSBOW "accuracy deviation at 0 skill" 12 to 6 (q 0.4 gives 9.6); 2.5 to 1.5 (2.1) | same |
| 5.6 | Aim error x (1 - 0.005 x (Crossbows + Perception)), zero at 200 | NOT FOUND | formula engine; data has per-weapon "accuracy perfect skill" 60-90 (Junkbow 90, Tooth Pick 90, Eagle 80, Oldworld II 80, Spring Bat 70, Oldworld I 70, Ranger 60), not 200 | same |
| 5.7 | Height x1.5 and x0.6; damage multiplier applies twice; pass-through min(1, 0.015 x skill) | NOT FOUND | engine | - |
| 5.8 | Turrets: power use 0/3/5(9 with spotlight)/5/10; power value 55/75, 75/90, 80/50 | CONFIRMED | BUILDING "output rate" and "power output": Mounted Crossbow 55 / 0, mkII 75 / 0; Harpoon 75 / -3, MkII 90 / -5, MkII [light] -9; Double-Barrel 80 / -5; Multi-Barrel 50 / -10 | same; third-party auto-turrets -7, -9, -9, -14 |
| 5.9 | Harpoon turret range 120 m, reload 2-4 s, unskilled error 3 degrees | CONFIRMED | GUN_DATA Turret 00: range 1200, reload 2-4, deviation 3 | same |
| 5.10 | Shot formula (0.75-1.25, power ratio, height, wall bonus); mounted crossbow arc 180 | NOT FOUND | engine | - |

## 6. Stances (doc section 6)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| 6.1 | Block, Passive, Chase, Taunt meanings | CONFIRMED | game text main.pot TutorialsData.cpp:832 (Block defence over attack; Passive non-combat unless attacked; Chase until KO; Taunt draws attacks) | - |
| 6.2 | Hold, Ranged, Sneak, Medic, Rescue, Jobs rules; taunt radius | NOT FOUND | UI and AI behaviour, no constants | - |

## 7. Knockout, bleeding, death (doc section 7)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| 7.1 | Seven parts; head, chest, stomach vital | CONFIRMED | LOCATIONAL_DAMAGE Head, Chest, Stomach "death" true; arms and legs false | same |
| 7.2 | Part HP: Greenlander and Scorchlander 100; Shek 125; Skeleton 200; Hive Prince 80; Worker 75 (head 125); Soldier 100 (head 200) | CONFIRMED | RACE "combat anatomy" v1 as percent of 100 (the value is read as HP percent): 100/100/125/200/80/75 with head 125/100 with head 200 | same |
| 7.3 | Head damage lowers Field Medic and Robotics, about 0.45% per 1% | DIFFERENT | LOCATIONAL_DAMAGE Head "affects skills" 0.6 (Right Arm 1.0, Left Arm 0.25) | same |
| 7.4 | Run speed factor clamp(leg ratio x 1.8) | NOT FOUND | legs "affects move speed" 0.0; Stomach 0.3 (not in doc) | - |
| 7.5 | KO point K = 10 + 75 x T/100 | CONFIRMED | CONSTANTS "min toughness ko point" 10, "max toughness ko point" 85 | same |
| 7.6 | KO timer 20 + M x (...), M 3.0 to 0.75; part factors head 2, chest and stomach 1, limbs 0.5 | CONFIRMED | CONSTANTS "knockout time base" 20, "knockout mult 1" 3.0, "knockout mult 99" 0.75; LOCATIONAL_DAMAGE "KO mult" 2.0 / 1.0 / 0.5; inner weights 0.25 and 0.5 not found | same |
| 7.7 | Blood knockout rules, playing dead, death by three ways | NOT FOUND | engine | - |
| 7.8 | Blood pool 75-150 humans; Hive 50; Skeleton 100; Strength scaling | CONFIRMED | RACE "min blood"/"max blood": Greenlander, Scorchlander, Shek 75/150; Hive 50/50; Skeleton 100/100; Strength term NOT FOUND | same for these |
| 7.9 | Wound bleed 0.001; clot 0.00085; blood return 0.04; loss x1.2 | DIFFERENT | CONSTANTS "bleed rate" 0.01, "bleeding clot rate" 0.0085, "blood recovery rate" 0.4 (each x10); the 1.2 not found | clot 0.00525; bleed rate and recovery same |
| 7.10 | Race bleed/heal: Greenlander 1/1; Scorchlander 0.9/1.1; Shek 0.9/0.8; Hive 0.3/1; Skeleton 0.1/2 | CONFIRMED | RACE "bleed rate"/"heal rate" (Hive Soldier, Prince, Worker 0.3; Queen 0.2; South Hive Worker 0.4) | same; Hive Soldier heal 1.1 |
| 7.11 | DIFF: extra loss from any part below zero (notes) vs stump only | CONFIRMED | CONSTANTS "extra blood loss from bodyparts" 1.0 (fcs.def: bodyparts wounded below 0 and unbandaged cause slow blood loss): the notes are right | 1.5 |
| 7.12 | Festering from 20% missing; x0.25 while hp + bandage above 0 | NOT FOUND | engine | - |
| 7.13 | HP loss 0.05 x 1.5 x D; D = 1.70/1.28/0.865/0.45/0.03 at T 0/25/50/75/100 | CONFIRMED | CONSTANTS "degeneration mult 1" 1.7, "degeneration mult 99" 0.03 (linear gives the five values); "bodypart degeneration rate" 1.5; the 0.05 and 1.2 not found | rate 2.025; mults same |
| 7.14 | Negative D above about 102 (self-closing wounds) | NOT FOUND | engine | - |
| 7.15 | Bed stops festering; robot and skeleton limbs do not fester | NOT FOUND | engine | - |
| 7.16 | Who takes the downed; eaten alive x2.0 to x0.4 | NOT FOUND | AI behaviour, not in this data | - |

## 8. Medicine (doc section 8)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| 8.1 | Kits: charges 150/400/1000, ceiling 5/40/100; splint 100/100, 25/50; Skeleton Repair 500/100, 50/20 | CONFIRMED | ITEM "charges" and "quality": Basic 150/5, Standard 400/40, Advanced 1000/100, Splint Kit 100/25, Advanced Splint 100/50, Skeleton Repair Kit 500/50, Authentic 100/20 | same; Authentic Skeleton Repair Kit 75 / 2.5 |
| 8.2 | Base price 76/147/265, 212/311, 4341/1865 | DIFFERENT | ITEM "value": 200/500/1000; splints 600/1500; Skeleton kits 500/250 | same |
| 8.3 | Effective skill = min(skill, ceiling); self x0.8 | NOT FOUND | ceiling is the item "quality" (8.1); rule engine | - |
| 8.4 | Bandaging = lerp(skill/100, 1, 15) x 3 | CONFIRMED | CONSTANTS "medic speed mult" 3.0 (the x3); the lerp 1-15 not found | same |
| 8.5 | Bleed stop 6 x lerp(0.0005, 0.03) | NOT FOUND | engine | - |
| 8.6 | Kit use 2.0 at skill 0 to 0.1 at 100 | DIFFERENT | CONSTANTS "medkit drain 1" 20, "medkit drain 99" 1.0 (x10 of the doc) | build 20/1.0; inst 36/1.0 |
| 8.7 | Recovery 0.05 x 0.25 x P; stun 0.05 x stun recovery | CONFIRMED | CONSTANTS "heal rate mult" 0.25, "stun recovery rate" 1.0 | same |
| 8.8 | Robot parts x250; prisoner flesh x2 | NOT FOUND | engine | - |
| 8.9 | Beds: bed 8, camp bed 4, Fishman bed 2, old bed 1, Skeleton Repair Bed 8 (10 power) | CONFIRMED | BUILDING "output rate": Bed 8, Camp Bed 4, Fish Bed 2, Old Bed 1, Skeleton Repair Bed 8; "power output" -10 | Old Bed 8; rest same |
| 8.10 | Beds cut hunger to a third | CONFIRMED | CONSTANTS "bed hunger rate" 0.33 | same |
| 8.10b | Beds double blood return and stop festering | NOT FOUND | CONSTANTS "resting heal rate mult" 2.0 exists (fcs.def: healing rate in a bed; what it multiplies is not shown) | same |
| 8.11 | Splint cap and speed | NOT FOUND | engine (splint kit ceilings in 8.1) | - |
| 8.12 | Repair kits at x0.33; wear 0.04 per injury; repair bed 0.1 | CONFIRMED | CONSTANTS "robot medic speed mult" 0.33; "robot wear rate" 1.0 exists; the 0.04 and 0.1 NOT FOUND | same |

## 9. Limb loss and prosthetics (doc section 9)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| 9.1 | Limb lost below minus its own maximum; DIFF tooltip says -100 | DIFFERENT | game text main.pot options.cpp:465: Frequent "whenever HP drops below -100", Rare "only when HIT", with either "eaten off"; no data field holds the threshold (equal to the doc for a 100-HP part) | settings.cfg "Dismemberment" 1 (value mapping not shown) |
| 9.2 | Head and torso never come off | DIFFERENT | LOCATIONAL_DAMAGE "severance": Head true, Stomach true, Chest false, arms and legs true | same |
| 9.3 | On loss: blood -5 to -30, stump wound 0.2, stump bleed 0.002, 300 Toughness XP | NOT FOUND | no constants for these | - |
| 9.4 | Prosthetic HP by grade (Economy 35-100; Skeleton 50-175; Scout, Steady, Thief 50-150; Lifter 70-200; KLR arm 100-250, leg 100-300) and masterwork 95/170/195/245/290/145 | CONFIRMED | LIMB_REPLACEMENT "HP"/"HP 1"; masterwork values at q 0.95: 97/169/194/242/290/145 | same |
| 9.5 | Effects (Economy arm Dex -21%, crossbows -12%, thieving -52%; leg athletics -14%, stealth -14%; Lifter Str +24%; KLR leg stealth -52%; Scout athletics +38%, stealth -9%; Skeleton leg stealth -33 to -43%; swimming -16 to -50%) | CONFIRMED | LIMB_REPLACEMENT multipliers at q 0.95, within 1-3 points (Economy arm Dex -0.21, ranged -0.12, thievery -0.53; Lifter Str +0.24; Skeleton Leg left -0.42, right -0.33; swimming -0.16 to -0.5). Vanilla Economy Arm (left) also has athletics +38% and stealth -4% (not in doc) | Economy arms lose those extra fields; Skeleton Leg right stealth -0.42 |
| 9.6 | Advertised unarmed bonuses do nothing | NOT FOUND | field "unarmed damage bonus" 4 on Skeleton and Lifter arms, 5 on KLR arms | same |
| 9.7 | Steady and Thief's arms cannot be crafted | NOT FOUND | crafting reference | - |

## 10. Hunger and food (doc section 10)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| 10.1 | Scale 0-300 | CONFIRMED | CONSTANTS "starvation time" 60 (fcs.def: hours to lose 100 points; times 3 is full to death) | 60 |
| 10.2 | Eat below 250 / 225 / 210; penalties below 200; starving below 100; no eating in melee | NOT FOUND | engine | - |
| 10.3 | Loss 100 points per 60 h at x1; moving 1 + 0.7 x overload (max 1.7); bed 0.33 | CONFIRMED | CONSTANTS "starvation time" 60; "encumbrance hunger rate" 0.7; "bed hunger rate" 0.33 (fcs.def default 0.4, so [start] 0.4 is the editor default) | same |
| 10.4 | Idle multiplier 0.8 | NOT FOUND | no constant | - |
| 10.5 | Per 100 points: moving 60 h, idle 75 h, bed about 182 h, overloaded about 35 h | CONFIRMED | arithmetic of 10.3 (60/0.8, 60/0.33, 60/1.7) | same |
| 10.6 | Machines mostly 1.0, mines and training 1.2, chair 0.66 | CONFIRMED | BUILDING_FUNCTIONALITY "hunger rate": 78 of 86 are 1.0; Stone mine, Ore mine, copper mine, sword training 1.2; chair, chair-fixed 0.66; "sit on floor" 0.75 (not in doc) | turret training 1.0 to 1.2 |
| 10.7 | Race appetite: Greenlander 1, Scorchlander 0.9, Shek 1.25, Hive Soldier 0.6, Worker and Prince 0.5, robots 0 | CONFIRMED | RACE "hunger rate" (Skeleton 0, Soldierbot 0; Hive Queen 3.0 and Deadhive 1.0 not in doc) | same; Cannibal Skav 0.6 to 1.0; animals changed (Garru 2.1 to 1.5, Crab 2.0 to 1.0) |
| 10.8 | Bite max 50; digestion 10 h (Shek 8, Worker 20) | NOT FOUND | engine | - |
| 10.9 | Nutrition = charges x 0.5 | CONFIRMED | CONSTANTS "food quality mult" 0.5; ITEM "charges" (all 16 listed foods equal charges x 0.5) | see 10.10 |
| 10.10 | Food table: nutrition and slots (Ration Pack 125 (4) ... Foul Raw Meat 10 (4)) | CONFIRMED | ITEM "charges" and "inventory footprint": all 16 rows equal data (nutrition and slot count) | nutrition: Ration 120, Foodcube 60 (4 slots), Gohan 135, Dustwich 45, Meatwrap 90, Bread 24, Cooked Veg and Rice 68, Dried Fish 12, Chewsticks 24, Dried Meat 16, Grand Fish 20 (8 slots), Raw Meat 16, Thinfish 23, Foul 10 |
| 10.11 | Raw Meat for Scorchlanders, Hive, animals only; Foul for drones | NOT FOUND | RACE "special foods" not read here | - |
| 10.12 | Blackout thresholds, floors for slaves and prisoners, penalty multipliers at 100 | NOT FOUND | engine | - |

## 11. Skills and growth (doc section 11)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| 11.1 | Skill list (4 attributes, 6 weapon skills, crossbows, turrets, precision, attack, defence, dodge, MA, stealth group, athletics, swimming, medic group, smithing, labouring, farming, cooking) | CONFIRMED | STATS keys and fcs.def [STATS] comments, all on a 0-100 scale | same |
| 11.2 | Gain x ((101 - level)/101)^2; no hard cap | NOT FOUND | no gain-curve fields in vanilla CONSTANTS; fcs.def calls skills "[0-100]" | - |
| 11.3 | Hits and hours to reach 10/30/50/80/90 | NOT FOUND | computed | - |
| 11.4 | E = "XP multiplier" x 0.25, default 3 | CONFIRMED | CONSTANTS "exp gain multiplier" 3.0 (the 0.25 not found) | same |
| 11.5 | Time gain 0.02, combat 0.075, gains over 20 dropped | NOT FOUND | engine | - |
| 11.6 | Race favoured x1.2, weak x0.8; six weapon skills ignore race | NOT FOUND | RACE "stats good0-2/bad0" lists exist (Greenlander good 4, 12, 13, bad 0); multipliers engine | - |
| 11.7 | Stronger opponent D = 1 + gap/K, K 25 if higher, 10 if lower; clamp 0.1-6; x6 at +50, x3 at +20, x2 at +10 | CONFIRMED | CONSTANTS "skill diff xp 2x bonus" 10 (fcs.def: 2x when 10 below, scaling to about 6x) and "skill diff xp 0x penalty" 25 (fcs.def: 0x when above, never below 0.1); extra attackers x(1 + n/10) not found | bonus 5, penalty 30 (KMM_Fix): x2 at +5, x6 at +25, floor 0.1 at -27 |
| 11.8 | What is compared (attack vs defence, block vs attack, dodge vs attack, T vs damage) | NOT FOUND | engine | - |
| 11.9 | Toughness rate 1.33 | CONFIRMED | CONSTANTS "xp rate toughness" 1.33 | same |
| 11.10 | Event coefficient table (hit 1, blocked 0.5/0.4, I am hit 2.0, dodge 0.4/0.8, getting up) | NOT FOUND | no XP_HIT constants in vanilla CONSTANTS | - |
| 11.11 | Strength in combat x(0.1 + clamp((weight - Str)/20, 0, 1)) | CONFIRMED | same constants as 1.16 | same |
| 11.12 | Work rates default 0.5, Farming 0.75, Turrets 1.0, Crossbows 1.2, Perception 3.0, Swimming 5.0 and others | NOT FOUND | engine | - |
| 11.13 | Strength walking capped 0.5; athletics 1.0 | CONFIRMED | CONSTANTS "xp rate strength from walking" 0.5; "xp rate athletics" 1.0 | same |
| 11.14 | Carry limit 1.2 x Strength + 15 kg | CONFIRMED | CONSTANTS "carry weight mult" 1.2, "encumbrance base" 15 (fcs.def default 10) | same |
| 11.15 | Field Medic gain over lerp(Medic/100, 15, 150) | CONFIRMED | CONSTANTS "XP rate medic 1" 15, "XP rate medic 99" 150 | build 15/150; inst 20/150 |
| 11.16 | Stealth, lockpicking, assassination, thievery, precision rates | NOT FOUND | engine | - |
| 11.17 | Training equipment max skill: Dummy 5/10/15; Locksmith, Thievery chest, Training Turret 10/20/30; Assassination 9/19/29; output rate = cap + 1; DIFF turret texts 5/10/15 | CONFIRMED | BUILDING "output rate": Training Dummy MkI/II/III 6/11/16; Locksmith 11/21/31; Thief Training Boxes 11/21/31; Training Turret 11/21/31; Assassination Dummy 10/20/30. The data supports the doc, not the item texts | Dummy 11/16/26; Training Turret 11/16/26; Assassination 11/21/31; Locksmith and Thievery boxes 11/21/31 |
| 11.18 | Cheapest dummy 0 to cap in about 9 game hours | NOT FOUND | computed | - |
| 11.19 | Player practice (how people train) | NOT FOUND | reports, not data | - |

## 12. Settings (doc section 12)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| 12.1 | Chance of death, hunger time, global damage multiplier, dismemberment, squad size, squad number | CONFIRMED | game texts main.pot titlescreen.cpp:557-559 and options.cpp:460-465 (hunger time higher = slower; chance of death drives wound degeneration and blood loss; damage multiplier changes battle speed); "crossbows squared" NOT FOUND | settings.cfg: Dismemberment 1, Squad size multiplier 0.5, Global population multiplier 2; new-game values live in the save |

## 13. map.md (combat, body, skills, hunger parts)

| # | Claim | Verdict | Data (record, value) | After merge |
|---|---|---|---|---|
| M.1 | Gain shrinks as (1 - level/101)^2; stronger opponent up to about 6x | CONFIRMED | 6x: fcs.def comment on "skill diff xp 2x bonus"; the square: NOT FOUND (see 11.2) | bonus 5: 6x reached at +25 |
| M.2 | Initiative about 67% at +10, 92% at +100 | CONFIRMED | arithmetic of "attack chance factor" 0.05 (1.1) | 71% and 94% |
| M.3 | Block 70% at equal skill, clamp 5-95, about 91% at +20 | CONFIRMED | 70 and 1.2 per level in data (1.6, 1.7); clamp NOT FOUND; 91% is arithmetic of the doc rule | base 85, 0.5 per level: 91% at +20 |
| M.4 | Toughness 1.65x to 0.35x and the stagger threshold | CONFIRMED | 1.23 and 1.27 | build same; inst 1.85x to 0.15x; stumble 120 |
| M.5 | Weapons are seven skill classes | DIFFERENT | WEAPON "skill category": six values on hand weapons (2.2); ref says six; Martial Arts is a separate skill ("unarmed") | same |
| M.6 | Quality grades change damage up to about fivefold | NOT FOUND | grade formula engine (2.5, 2.10) | - |
| M.7 | One humanoid strikes at a time, a few beasts two or three | CONFIRMED | 1.3 and 1.4 | build same; inst 5 slots |
| M.8 | Every melee blow marks the attacker an enemy about 7 hours | NOT FOUND | engine | - |
| M.9 | Vitals at zero: unconscious; limbs below minus maximum are lost (a setting) | DIFFERENT | 9.1 (game text says -100) | - |
| M.10 | Beds heal 8x, camp beds 4x | CONFIRMED | 8.9 | Old Bed 8 |
| M.11 | Wounds worse than 20% keep worsening; a bed stops it | NOT FOUND | engine | - |
| M.12 | Hunger 300 max, about 60 h per 100 points at default; Greenlander 1, Scorchlander 0.9, Shek 1.25, Hive 0.5, Skeleton 0 | CONFIRMED | 10.1, 10.3, 10.7; Hive Soldier is 0.6, Queen 3.0 | same |
| M.13 | Eats below about 250; stats fall below 200; fainting below 100 | NOT FOUND | engine | - |
| M.14 | Day 18 h (05:00-23:00), night 6 h (outside the asked parts, noted) | CONFIRMED | CONSTANTS "sunrise" 5.0, "sunset" 23.0 (fcs.def default 6 and 20) | same; "night darkness" 0.35 to 0.42 |

## Tally

173 rows: CONFIRMED 91, DIFFERENT 12, NOT FOUND 70 (counted from the Verdict column).

DIFFERENT rows: 1.19 (heavy combat speed floor 0.94, not 0.9), 3.12 (heavy stealth 0.0-1.0, not 0-0.4), 4.1 (unarmed damage mult 0.8 exists),
5.3 (crossbow bleed mult 0.5-1.5, not 2.0), 7.3 (head affects skills 0.6, not 0.45), 7.9 (bleed, clot, blood recovery x10 of the doc),
8.2 (kit values 200/500/1000 etc., not 76/147/265), 8.6 (medkit drain x10 of the doc), 9.1 (limb loss threshold -100 in the game text),
9.2 (Head and Stomach have severance true), M.5 (six weapon classes in data, map says seven), M.9 (same as 9.1).

Where the build and the installed set differ (CONSTANTS and race anatomy only): attack slots 1 vs 5, Toughness resistance 0.65 vs 0.85,
medkit drain 20 vs 36, medic XP rate 15 vs 20, carry-person weight 30 vs 80, human hit weights vanilla vs uniform 60 (rows 1.3, 1.20, 1.21,
1.23, 8.6, 11.15).
