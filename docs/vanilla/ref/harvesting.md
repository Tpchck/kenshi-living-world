# Organ and body part harvesting

Lua and plugin files named here belonged to the original-engine layer (readable at the tag `v1.3-original`).

What the merged build does today with organs, severed limbs, skeleton parts and carcasses, and what NPCs could use.
Read 2026-11-28. Description only; nothing here was tried in a running game.

## 0. Tags and sources
- [data] merged records of the load order (mods.cfg, 667 mods; game apply rules). [src] plugin or build source.
- [save] saved games. [log] game logs. [pub] public pages. [code] engine headers / KenshiLua binding docs. [?] inference.
- Public pages read: https://kenshi.zone/en/limbs-prosthetics, https://kenshi.zone/en/knockout-death,
  https://kenshi.zone/en/skin-bandits. The Fandom "Peeler Machine" page refused the read (402); only a search excerpt is
  quoted below. Workshop pages of 3778746024 and 3806021518 answered 429 and were not read; mod files were used.

## 1. The player's mechanic: right-click menu of two plugins
| menu entry | plugin | offered on a knocked-out (not dead) target | yield |
|---|---|---|---|
| Harvest Organs | HarvestOrgans.dll | any non-animal, non-robot race | 1 random of Heart, Lung, Kidney, Liver |
| Salvage Parts | HarvestOrgans.dll | any non-animal robot race | 1 random of Robotics Components, Skeleton Muscle, Electrical Components, Skeleton Repair Kit |
| Salvage Parts | KMM_Native | any robot race, not player faction | 2 rolls of rules/salvage.json (spider-like robots 1) |
| Butcher | KMM_Native | non-robot animal, not player faction | 2-5 rolls: meat, skin, teeth |

- HarvestOrgans.mod ("Organ Harvesting", workshop 3778746024; mod header author Rokeshi, the companion mod credits
  Luckyren) adds only the four items. The action is the DLL. No dialogue, building, AI task or Lua [data][src].
- Trigger: hook on the context menu; the click gives the selected squad the game's own order KILL_CAGE_OCCUPANT on the
  target; KMM_Native does the same. Effect on the victim: death. Neither plugin removes a limb or anything else [src].
- HarvestOrgans pays only if the victim dies and the last qualifying melee hit came from a player character whose current
  task is that order. One pending harvest at a time, no time limit [src].
- KMM_Native pays the character selected at the click if the target dies within 60 unpaused seconds and that character is
  alive, conscious, in the player faction and within 300 units. On top of the vanilla death items [src].
- Installed HarvestOrgans.dll is a local rebuild of the author's source (backup/harvest_organs/src, same hash as the
  installed file; an environment note of 16.11, in git history). Changes against the original: robots allowed (as Salvage Parts); self-healing victims
  allowed; any race may do the cutting. A Steam update of the mod restores the original [src].
- Organs do not depend on race: a Shek, Hive drone, Fishman or Astartes gives the same four items [src].

### Findings in the code
- Robot persons (skeletons and the like) get two entries with the same caption "Salvage Parts" and different loot; only the
  clicked one pays [src]. T-010 step 5 and docs/modules/runtime/native.md give people to HarvestOrgans and robots to
  KMM_Native; the installed HarvestOrgans also serves robot persons. Plugin source since 29.11: KMM_Native's entry steps
  aside where the HarvestOrgans button is in the menu (docs/modules/runtime/native.md); the installed DLL is older.
- HarvestOrgans has no faction check: it is offered on own and friendly characters [src].
- HarvestOrgans keeps the killer as a raw pointer between the hit and the death (possible stale pointer if the killer
  unloads), and reads the killer's task through fixed memory offsets (guarded; a wrong offset means no organ) [src].
- Corrected 29.11: Newwworld.mod flags the Crab race "is robot", but rebirth.mod loads later and clears it. In the merged
  data Crab is flesh and gets Butcher. The robot-animal counts in section 3 that include Crab are overstated by it [data].
- Butcher repeats a vanilla way: taking the drop items from a living downed non-player animal kills it
  (places-creatures.md section 7).

### Evidence of use
- The playtest word: the player takes beaten characters apart for organs.
- [save] Organ items lie in the player squad file of test saves 6..8 (15.11) and emergency_save_1 (19.11, one item).
  Organs also come from loot (section 4), so a save does not prove the harvest gave them. None in "Campaign C".
- [log] RE_Kenshi_log.txt (26.11) shows the three HarvestOrgans hooks installed; it ends during plugin loading and has no
  KMM_Native line. No order, award or salvage line was found in the logs on disk.

## 2. Vanilla body-part mechanics
| mechanic | what happens | yield | source |
|---|---|---|---|
| Combat dismemberment | threshold and options: body-combat.md section 9 | severed limb item of the race, if the race lists one | [data][pub] |
| Peeler Machine | cage function that restrains and damages; worn items are ruined, limbs come off one by one, then head and torso are harmed (order uncertain) | building "produces" Animal Skin | [data][pub] |
| Eating the downed | cannibals (in cages), Fogmen, animals: part damage, limbs lost, removed after more than five bouts | nothing | [pub] |
| Dogs and wolves | carry off and eat severed limbs | nothing | [pub] |
| Special food | races with "special food" (cannibals, Deadhive, Fishmen) can eat severed flesh limbs | food | [data] |
| Animal carcass | death items appear in the creature's inventory | meat, skin, bones, teeth, parts | [data] |
| Robot wreck | death items | plates, electrics, muscle, CPU, cores | [data] |
| Unique persons | death items | head, CPU, ring and so on | [data] |

- Fandom search excerpt [pub, excerpt only]: the peeler works as a Prisoner Cage that also damages the occupant, produces
  an Animal Skin even from Skeletons, goes through three stages, needs no power.
- kenshi.zone: vanilla Skeletons are severed "but leave nothing behind"; in this build "Broken Skeleton Limbs.mod" gives
  the Skeleton race four "Broken Skeleton" limb items (value 0, no record besides races refers to them) [data].
- Human Skin and Human Skin Suit are ordinary ARMOUR records (value 100); no data link from a victim to them was found.
- Buildings of the peeler family in the build [data]: Peeler Machine (research "Skeleton-Human Transformation Bible");
  Amputation Table (research "Amputation Surgery"; its mod description: "basically a peeler machine, works the same", produces
  Animal Skin); CBT Surgical Med Bay Operating Table (cuts limbs of a sedated patient per its text, produces Refuse).
  The two tables are player surgery for fitting prosthetics: remove clothes, put the patient in, keep him alive. They give no
  organ. "Screw's Peeler" (Rusty Raiders) has no function. Other cage functions with a product: cooking pole (Humanoid
  Leftovers), burning cross (Dried Meat), gallows (Raw Meat), gut disposer, soul absorber, death still.
- [?] A cage function with a product is probably the engine class TortureBuilding (a ProductionBuilding with a timer,
  [code]); which fields switch on limb removal is not in the data.
- Raw and Roasted Human Meat (SimpleCannibalism.mod) are crafted at cannibal cooking buildings and eaten by special-food
  races; no death item or organ links to them [data].

## 3. Race coverage
Counted: races used by character templates that some squad template lists (353 of 1966 RACE records). "Templates" are
CHARACTER records, not people in the world.

### Person races (the plugin menu applies)
| group | races / templates | menu yield | severed limb items | death items | missing |
|---|---|---|---|---|---|
| Greenlander, Scorchlander, Enforcer, two oddities | 5 / 996 | organs | Human, Enforcer (food only, value 0) | uniques | nothing race-specific |
| Shek | 1 / 315 | organs | Shek | none | no Shek part; same organs as humans |
| Hive, western and dark | 18 / 603 | organs | Hive, Dark Hive, Fogman (cyborg), Progenitor | two blood items on uniques | human organs from drones |
| Southern Hive | 7 / 152 | organs | Hive, Fogman | one Skeleton Eye | same |
| Primordial Hive | 5 / 38 | organs | Hive | none | same |
| Astartes (3) | 3 / 149 | organs | Human | quest items on uniques | no part of their own |
| Cannibals | 6 / 129 | organs | Cannibal | none | - |
| Deadhive (Fogmen) | 8 / 48 | organs | Fogman (value 75, tradable) | heads, guts, roe | human organs from lost Hive |
| Fishmen | 3 / 34 | organs | Gurgler (Alpha: value 100) | foul meat, eye, caviar, chitin | human organs on top |
| Flayed Man, Woman | 2 / 18 | organs | Human | none | - |
| Orc | 1 / 27 | organs | none | none | no limb item |
| Mist zombies | 4 / 7 | organs | none | Ghoul Teeth | organs from the dead are odd |
| Skeleton full-limb races | 8 | two salvage menus | Broken Skeleton / MKII (value 0) | CPU, AI core on some templates | severed limb is dead scrap |
| Skeletons with a fitted limb type (KLR, ILA, SL, ST) | 12 | two salvage menus | 2 of 4 limbs (value 250) | none | other two limbs give nothing |
| Skeleton-like without limb items (Hazards, Thrasher, No-Head MkI, Iron drone, others) | 11 | two salvage menus | none | some CPUs, plates | no limb item |

(The three skeleton rows are 31 races, 585 templates, 90 of them with death items.)

Value of items [data]: Heart 600, Lung 450, Kidney 400, Liver 750; Robotics Components 600, Electrical Components 400,
Skeleton Repair Kit 500, Skeleton Muscle 150, Skeleton Eye 6000.

### Animals (no organ menu)
| group | races / templates | vanilla-style yield | menu | missing |
|---|---|---|---|---|
| Flesh animals | 188 / 366 | 187 have death items: raw meat (153 races), skin (138), bones, guts, marrow, teeth, species parts | Butcher | Leviathan Landstrider: no death items; Big-Bones, Fog Spider, three daemon races: no meat or skin |
| Robot animals (includes Crab) | 71 / 136 | 68 have death items: electrics, plates, steel, muscle, CPU, soul items | Salvage Parts | none on Old Knights Kenji and Zagan, docile Butcher Spider |

## 4. Where organs go [data]
- Trade prices (culture value, read as percent [?]): Mud Town (Twinblades culture) 300-400; empire and slavers 200;
  Shek 150; swamper 150-200; Holy Nation 100; SE 60; SW override 50; skeletons, empire lawless and the "GrossOrgans"
  culture of 12 towns 30. Illegal for Shek, empire, "more worldly" empire, Holy Nation, slavers.
- "Twinblades Organ Economy.mod" (3806021518) sets those cultures, adds a Flesh Broker (medical vendor, housemate of the
  Swamper Twinblade squad). Its stated aim: harvesting profitable "without turning every corpse into free money".
- Other source: the build's own "KMM Treasure" vendor lists contain organs and are used as town loot spawns (106 refs).
- Dialogue lore: Dialogue.mod speaks of Twinblade organ harvesting (Doctor Chung) and an outlaw shopkeeper offering organs.

## 5. NPC performers

### Today
- No NPC can use the plugin: menu and credit are player only [src].
- No dialogue action harvests, amputates or kills a target; DA_KNOCKOUT exists [code].
- NPCs already take bodies apart through data: AI tasks "find, kidnap, put in cage" (FINAL_KIDNAPPER_CAGE_JOB,
  FIND_CAGE_AND_PUT_IN), KILL_A_RANDOM_CAGE_OCCUPANT (cannibals, when cages are full), EAT_A_RANDOM_CAGE_OCCUPANT (Fogmen
  and others), EAT_A_RANDOM_KO_BODY and EAT_A_RANDOM_DEAD_BODY (animals, some bandits). Skin Bandits carry captives to
  peelers. None of these gives an NPC an organ [data][pub].
- No AI_TASK record in the merged data uses KILL_CAGE_OCCUPANT (enum 134) [data].

### Levers
| lever | gives | status | limits |
|---|---|---|---|
| Kidnap packages + destructive cage building in a faction base | NPCs capture and take apart, visible | vanilla pattern (cannibals, skin bandits) | needs the building in town layouts; loaded zones |
| Cage function whose product is an organ item | organ appears in the building's inventory | data only, [?] whether one function can yield varied items | who collects and sells it is unproven; affects every user of that building |
| Race-specific death items (hive part, shek part, skeleton CPU) | yield on any death, for any killer, looted by vanilla means | proven for animals | every corpse pays; many generic templates to edit |
| Race "severed limbs" list (add or give value) | parts from combat dismemberment | proven field | only when a limb comes off; the dismemberment setting is the player's |
| Runtime: notice a downed victim and a nearby bandit, createItem + addItem | race-aware NPC yield without a new task | item calls seen in game (lua-and-native.md) | no animation; triggers and distance are ours |
| Runtime: MedicalSystem amputate(limb, true, force) | real limb loss with the severed item | bound, never called in this build [code] | permanent in the save; Vector3 argument form unproven |
| Runtime: declareDead, addOrder / addGoal | kill, or order an NPC to do the cut | untraced [code] | wrong task or target can hang squad AI |
| Plugin: NPC order KILL_CAGE_OCCUPANT, payment on death | same act as the player's | player order works per playtest word; NPC order untried | no task record for it; RVA offset rule (traced calls only) |

### What an NPC-driven harvest must have
1. A trigger. Callbacks exist for knockout (victim only) and death; the beater is read from lastGuyWhoDefeatedMe [code].
   Leaving a knockout has no callback.
2. An act: a vanilla task (capture and cage, eat, kill) or a silent runtime effect. Off-screen squads cannot be ordered.
3. A race rule. Data separates robot / animal / person, the race, "special food" and severed-limb lists; the plugin items
   are generic, so race-fitting parts (hive, shek, others) would be new items or reuse of the limb and death items.
4. A use for the goods: NPCs have no proven selling loop for loot.

### Crash and save risks
- Handles die across a world reload (T-017 load gate); hold hands, not pointers, and respect the gate.
- Hooks such as knockout may arrive on worker threads; Lua must not run there (engine traps).
- Killing or maiming a unique changes world states and death triggers; amputations and deaths persist in the save.
- Own-squad and ally exclusion must be explicit (HarvestOrgans has none).
- HarvestOrgans is third-party code (rebuilt once on a direct request); NPC behaviour belongs in own modules or data.

## 6. Open
- Whether KILL_CAGE_OCCUPANT counts as a crime or changes relations; whether it reaches the melee-hit hook on every race.
- Whether the Operating Table and Amputation Table damage exactly as the peeler; behaviour of NPCs near them.
- Where peelers and cannibal tables are placed in town layouts after all mods.
- Whether any NPC task loots a building's product.
