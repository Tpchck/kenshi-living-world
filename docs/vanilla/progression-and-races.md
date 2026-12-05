# Vanilla Kenshi 1.0.x: character progression and races

Reference for the unmodded game. Player guides are the main text; game files are the check.

## How to read
- [guide G#] player guide read as a page (condensed extract, not verbatim). [guide G#, snippet] only a search excerpt was seen.
- [forum] discussion posts. [wiki] wiki text, seen only as search excerpts (no wiki page opened).
- [game files] values read from gamedata.base, Newwworld.mod, Dialogue.mod, rebirth.mod (applied in that order) and fcs.def.
- CHECK lines say what the files confirm, refute or cannot tell. A constant shows the input, not the engine formula.
- Trap: fcs.def prints editor defaults that differ from the game record (e.g. strength rate 1.0 vs 0.5). Use the record.

## 1. Sources (links)
- G1 "Beat the cripple out of them. Jimbobs comprehensive guide to Kenshi" (2017, upd. 2018), most of the text read:
  https://steamcommunity.com/sharedfiles/filedetails/?id=1186776652 (page shows a removed-item notice)
- G2 "Shidan's Notes" (2021, upd. 2025), read: https://steamcommunity.com/sharedfiles/filedetails/?id=2570870493 (same notice)
- G3 wpegg, "My Kenshi Training Guide from Zero to Hero - Part 1" (2020, with replies), read:
  https://gog.com/forum/kenshi/my_kenshi_training_guide_from_zero_to_hero_part_1
- G4 "Kenshi - Complete Combat Guide (How to Level)", read: https://gameplay.tips/guides/7339-kenshi.html
- Snippets only: G5 "Kenshi from lone wanderer to mighty empire" ?id=1202265133; G6 "Kenshi - Guide" ?id=2359162973;
  G7 "Of Machines and Men" (races) ?id=1991511441; G8 "How I Start Every Game" ?id=3090178384;
  G9 "Roadmap for New Players and Basebuilding" ?id=1576181991 (all under steamcommunity.com/sharedfiles/filedetails/)
- Forum: https://steamcommunity.com/app/233860/discussions/0/3561682879996009694/ (stealth, thievery, assassination);
  https://steamcommunity.com/app/233860/discussions/0/3151934575292979787/ (first-time mistakes)
- Wiki: https://www.kenshi.wiki/w/Stronger_Opponent_Logic ; https://kenshi.fandom.com/wiki/Stealth

## 2. Experience: the general rule
- Nearly every action trains its skill; gains slow as the level rises; cap is 100; race changes XP rate, not cap [guide G1, G6 snippet].
- Weapon hits train attack and the weapon skill; blocking trains defence, dodging trains dodge [guide G1; G6 snippet].
- Cutting damage trains dexterity in proportion to the cut share; blunt and heavy weapons train strength; martial arts trains
  dexterity on every hit. A pure-cut katana gives no strength XP [guide G1].
- Some players report faster growth while any town is loaded, probably a bug [guide G2 comments].
- CHECK [game files]: global "exp gain multiplier" 3.0. Per-skill base formulas are not in data.

## 3. Strength of the opponent
- Multiplier x0.1 when 25 levels above the opposing skill, up to x6.0 when 50 below [guide G2] [wiki].
- CHECK confirmed [game files]: "skill diff xp 0x penalty" 25, "skill diff xp 2x bonus" 10. fcs.def: 25 above gives 0x but never
  below 0.1x; 10 below gives 2x, 5 below 1.5x, scaling to about 6x. The wiki's "x0.1 at 22.5" is where the line meets the floor.
- Which skill is compared: your weapon skill against their defence or martial arts [wiki]; your defence (martial arts if
  unarmed) against theirs, attack not counted [guide G4]. Unresolved. Block XP is much smaller than hit XP [wiki].
- Use: hence "keep your own defence low early" [guide G4] and fighting far stronger or far more numerous enemies [guide G3].

## 4. Strength, carrying, encumbrance
- Best: walk overloaded while carrying a person [guide G2]; carrying a body doubles strength XP [guide G1].
- Walk at 75-80% load between towns [guide G1]; keep above 70% plus a body for "+50%" [guide G4].
- Weapons: best when strength is 20+ below the weapon's requirement and unencumbered; heavy weapons beat overloaded unarmed
  by about 25% [guide G2]. Requirement is about 40 x blunt multiplier, in practice about 2 x weight [guide G2].
- Routine: backpack of ore plus ore in the inventory, haul job primary, mine secondary [guide G3]; or bodyguard a patrol [guide G3 reply].
- Targets: 40 for ordinary fighters, 70 for martial arts or heavy weapons [guide G1]; 50-75, then very slow [guide G3, G4].
- Pain points: slow and boring late; food runs out on long hauls; weight slows travel [guide G1, G3].
- CHECK [game files]: encumbrance base 15 (at strength 0), carry weight mult 1.2, carried person weight 30, weapon inventory
  weight mult 0.5, "xp rate strength" 0.5, "from walking" 0.5, min strength xp mult 0.1, weapon weight minus strength = 20
  gives 1.0x (fcs.def), max rate 1.0. This supports the "20 below" rule. The x2 for bodies and the +50% are not found in data.

## 5. Athletics, swimming
- Athletics grows by running; about 40 outruns most humans [guide G1]. Swimming starts very slow, then speeds up [guide G1].
- Load trades athletics XP for strength XP; a forum post puts the best weight bonus at 25% [forum, snippet].
- Jog 55 units/s, walk 15 [guide G2].
- CHECK [game files]: walk speed 15; "xp rate athletics" 1.0. Run speed runs from a race minimum to a race maximum (table in 9).

## 6. Toughness
- Trained by being hit; XP follows intended damage, so armoured hits count [guide G4] [forum]. Damage 25+ below toughness x0.1,
  10 above x2, up to x6 at 50 above (the author marks it untested) [guide G2].
- Biggest gains: stand up from "playing dead" among enemies [guide G4, G3]. Conditions given: no allies within about a screen,
  at least 2 conscious enemies near, above the KO point [guide G4].
- Setup A: send fighters in one at a time, heal, repeat [guide G1]. Setup B: a bandit camp, medkits, splint, block on, bandage while
  playing dead, rise surrounded; more enemies means more XP [guide G3]. Setup C: house with a captive attacker [guide G4].
- Claimed results: 80 in minutes, 93 in half an hour [guide G3, one author]; about 60 easy, 70+ takes many get-ups [guide G4].
- Pain points: a full squad never ends up playing dead; staying near the KO point lengthens recovery [guide G3].
- CHECK [game files]: "xp rate toughness" 1.33; knockout time base 20, knockout multiplier 3.0 (level 1) to 0.75 (level 99);
  wound degeneration multiplier 1.7 to 0.03. Play-dead XP and the enemy count bonus are engine logic, not in data.

## 7. Stealth, perception, theft, assassination
- Stealth: sneak in towns or busy places, at night, near hostiles [guide G1] [forum]; about 50 in two game days among enemies [guide G4].
- Above 30 total, a faster sneak run appears [wiki]. Some clothing raises or lowers stealth; backpacks hurt it [wiki] [forum].
- Thievery: take loose items; about 35 to open owned chests [guide G1], 60 or more beside the keeper [guide G4].
- Lockpicking: successes give more than failures, start with easy locks [guide G4]; owned cages of a no-faction town are safe [forum].
- Assassination: failures also train; legless tough captive on a bed [guide G4]. Defender uses the higher of assassination or
  toughness, thievery and melee defence at half [guide G2].
- Success: 0% at 15 below the opposing skill, 50% equal, 100% at 30 above [guide G2]. Disguise weights head 40, chest 40, legs 20 [guide G2].
- Perception: belongs to ranged skills; commenters say it grows with time spent aiming [guide G2]; "nobody uses perception" [guide G3].
- Exploits: crossbow lockers or own storage clearing the "stolen" mark (may be fixed) [guide G4]; theft training on enemies who play dead [forum].
- CHECK [game files]: minimum lockpick chance 5; backpack stealth multiplier defaults to 0.5 (fcs.def); Skeleton vision range 1.25,
  Scorchlander 1.25, Hive Worker 0.5. Detection formulas are not in data.

## 8. Training equipment, medicine, crafts, research
- CHECK [game files], cap = building "output rate" (fcs.def: "max skill you can train to"):
  | equipment | Mk I | Mk II | Mk III |
  |---|---|---|---|
  | Training Dummy (melee attack) | 6 | 11 | 16 |
  | Assassination Dummy | 10 | 20 | 30 |
  | Thief Training Boxes | 11 | 21 | 31 |
  | Locksmith Training Box | 11 | 21 | 31 |
  | Training Turret | 11 | 21 | 31 |
- Dummies train neither strength nor combat beyond these caps [forum]. Older posts say 5/10/15 [forum].
- First aid: everyone on medic, treat any wounded [guide G1]. CHECK: 15 s of use per level at level 1, 150 s at level 99.
- Robotics: repairing skeletons and limbs; costly in repair kits [guide G1].
- Smithing: make the cheapest item on a level 1 smithy up to about 85-90, then upgrade [guide G3]. Armour smithing: heart protectors
  for money, better plate at about 80 [guide G3]; tanning leather also trains it, bandanas are a money loop [guide G1].
- Weapon grades by smith skill: 1-9 rusted junk up to 80+ Edge Type 3 [guide G2].
- Research: a bought house with a bench and a skeleton or scientist, while fighters collect books [guide G1]. All tech costs about
  317 Books, 164 Ancient Science Books, 32 AI Cores, 19 Engineering Research and crop samples [guide G2, totals unverified].
- CHECK [game files]: 181 research records; per tech level 1-6: 34, 57, 41, 23, 16, 8 (plus 2 at level 0). Bench rate: Small 0.85,
  II 0.90, III 0.95, IV 1.00, V 1.05, VI 1.10. "research rate" 0.3, "level increase rate" 1.3 (time multipliers).

## 9. Races
CHECK [game files], playable race records:

| race | str x | dex x | run speed min-max | hunger | heal | bleed | blood |
|---|---|---|---|---|---|---|---|
| Greenlander | 1.0 | 1.0 | 70-120 | 1.0 | 1.0 | 1.0 | 75-150 |
| Scorchlander | 0.9 | 1.1 | 80-120 | 0.9 | 1.1 | 0.9 | 75-150 |
| Shek (swim x0.5) | 1.1 | 0.8 | 70-110 | 1.25 | 0.8 | 0.9 | 75-150 |
| Hive Prince | 0.8 | 1.2 | 70-140 | 0.5 | 1.0 | 0.3 | 50 |
| Hive Soldier Drone | 1.0 | 1.0 | 70-130 | 0.6 | 1.0 | 0.3 | 50 |
| Hive Worker Drone | 0.8 | 1.2 | 80-140 | 0.5 | 1.0 | 0.3 | 50 |
| Skeleton (combat move x0.9) | 1.0 | 1.0 | 70-110 | 0 | 2.0 | 0.1 | 100 |

XP-favoured (+) and slowed (-) skills. Names as players list them [guide G1]; the files hold numeric skill ids, matched to names
by consistency with G1 (inferred). The files give no percentage; the "20%" is from guides [guide G1, G6 snippet].
- Greenlander: + science, farming, cooking; no minus.
- Scorchlander: + stealth, athletics, weapon smith, armour smith, dodge; - labouring, farming, cooking.
- Shek: + melee attack, toughness; - robotics, thievery, stealth, athletics, science, labouring, farming, dodge.
- Hive Prince: + stealth, science, thievery, athletics, medic, toughness; - labouring (two ids not decoded).
- Hive Soldier: + melee attack, toughness; - science, robotics, engineering, both smithing, medic, farming, cooking.
- Hive Worker: + labouring, engineering, thievery, athletics, stealth, farming, turrets, toughness; - cooking, science.
- Skeleton: + robotics, turrets (one id not decoded); - thievery, stealth, dodge.

Traits and play:
- Limb HP: Greenlander and Scorchlander 100, Shek 125, Skeleton 200, Hive Prince 80, Worker 75 (head 100), Soldier 100 (head 200)
  [guide G1; not checked in files].
- Gear: Hivers no footwear, Prince no shirt, Soldier no helmet; Skeletons no hats, shirts or shoes [guide G1, G7 snippet].
  CHECK: files confirm "no shoes" and "no hats" for Soldier and Skeleton, "no shirts" for Skeleton; Soldier shirts allowed.
- Skeletons eat nothing, are repaired with repair kits (not food or ordinary medkits) and need repair beds for lasting damage;
  enslavement is dangerous since captors cannot repair them [guide G1, G7 snippet]. CHECK: robot medic speed 0.33, robot flag set.
- Hivers are fast and bleed little but have little blood; Hive Exile suffers pheromone withdrawal (start text) [game files].
- Holy Nation is hostile to Skeletons and unfriendly to Shek, Hivers and women [guide G7, snippet].
- Player picks: Scorchlander for thief and dexterity training [guide G1, G3]; Shek as hauler and bruiser [guide G1].
- CHECK hunger and healing constants: 100 hunger points per 60 game hours, x(1 + 0.7) at full load, x0.33 asleep in bed;
  heal rate mult 0.25, medic speed 3.0, resting in bed x2, blood recovery 0.4.

## 10. Game starts [game files]
| start | cats | listed difficulty | notes |
|---|---|---|---|
| Wanderer | 1000 | Default | The Hub, one character |
| Nobodies | 0 | Easy | five people, Hub or Waystation Ruins |
| Wandering Trader | 0 | Easy | trade goods and pack animal; Traders Guild +75 |
| Freedom Seekers | 4000 | Easy/Hard | six people, two research items already done |
| Holy Nation Citizen / Empire Citizen | 200 / 750 | Default | home-faction towns |
| Son of a Captain | 0 | Normal | UC +100, Holy Nation -100 |
| Guy with a Dog | 13 | Normal | Bast |
| Cannibal Hunters | 9 | Dodgy | attacked at once |
| Holy Sword | 100 | Harder | wanted by Holy Nation and Imperial Lords |
| Slaves | 0 | Hard | begins enslaved in Rebirth |
| Hive Exile | 0 | Hard | Hive Village, no food or gear |
| Rock Bottom | 0 | Very Hard | naked, one arm lost, among slavers |

## 11. Early game and where players get stuck
Usual path:
- Hub or similar walled town; mine and sell ore for first money; recruit; flee anything strong [guide G1, G3] [forum].
- Squad of 5-6 humans, then Shek; about 10 with room for strong recruits (G1 gives max 12 unmodded; unverified) [guide G1].
- Hire mercenaries; kite enemies into gate guards; loot nearby ruins [guide G1].
- Then toughness and defence training at bandit camps, a bought house for research, a base much later [guide G1, G3].
Where it hurts:
- Fighting too soon: goats, bonedogs, skimmers and bandit packs kill newcomers [forum].
- Eaten or enslaved after being knocked out far from help; sleeping on the ground in danger [guide G1].
- No food, no medkits, nobody set to medic [forum]. Base built too early and raided [forum] [guide G9, snippet].
- Heavy armour and weapons on weak characters (penalties, slow swings, friendly fire from big crossbows) [guide G1] [forum].
- Mining boredom [guide G3 replies]. Animals with broken legs cannot be carried while conscious [guide G1].
- Town thefts drag the squad in unless set to passive [guide G1]. Few in-game explanations; save often [forum] [guide G3].
Veteran shortcuts: playing-dead toughness, captive sparring partners (repair a broken skeleton, then train 2-3 on it, claimed
attack and dexterity about 55-60 in a day) [guide G4]; assassination and lockpick grinding on captives and cages [forum] [guide G4].

## 12. Contradictions
- Heal rate: G1 says Skeleton 3, Shek 0.9, others 1; files say 2.0, 0.8, Scorchlander 1.1. Files win.
- G7 snippet: Scorchlander heals faster, eats and bleeds less: confirmed by files. G1 omits it.
- Dummy caps: 5/10/15 [forum, old] against 6/11/16 [game files]; possibly last usable level against stored cap.
- Compared skill for combat XP: wiki and G4 differ (section 3).
- Skeleton + science [guide G1]: not confirmed, the third favoured id is not the science id.
- Hive Prince slowed strength [guide G1]: in files it is the 0.8 strength multiplier, not a listed slowed skill.

## Not found / unclear
- Per-skill XP formulas, the level-slowdown curve, exact carry capacity and encumbrance penalty formulas.
- Body-carry XP bonus, play-dead toughness bonus, detection and perception formulas, crafting and science XP rates.
- Percentage size of race XP bonuses in data; limb HP not checked in files; skill ids 24, 28, 37 not decoded.
- Reddit was not accessible. Wiki pages did not load. Several large Steam guides (G5-G9) refused further requests, so they are
  quoted from search excerpts only and should be read before their points are relied on.
- Guide ages run from 2017 to 2025; method claims made before the 1.0 release may be out of date.
