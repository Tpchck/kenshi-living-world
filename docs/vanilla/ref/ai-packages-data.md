# AI packages, tasks and flags in the vanilla game data (descriptive)

Source: the game's own data files read directly, nothing else. Files, in load order (rebirth.mod lists the other three as its
dependencies): gamedata.base, Newwworld.mod, Dialogue.mod, rebirth.mod, Steam 1.0.65 `data` folder. Field names and the enums
that the files store as numbers come from the game's `fcs.def` and `fcs_enums.def` and from the engine headers kept in tools/ref
(header enums: taskPriority, signal functions, unloaded jobs, NPC class, personality tags, dialogue actions and conditions, move speed).
Facts only. Record names are the records' own names (several vanilla records share one name). Numbers are counts over the loaded
vanilla set after REMOVED records are dropped, unless a line says otherwise. Read with tools/kmod.py.
The read order matters: loading the last three files in the order rebirth, Newwworld, Dialogue changes 1295 records
(24 factions and 3 AI packages among them), so that order is not used here.

Contents of the set: AI_PACKAGE 219, AI_TASK 124, AI_SCHEDULE 0, AI_STATE 0, DAY_SCHEDULE 3, PERSONALITY 31,
SQUAD_TEMPLATE 959, UNIQUE_SQUAD_TEMPLATE 2, FACTION 103, CHARACTER 639, ANIMAL_CHARACTER 43, TOWN 346,
BIOME_GROUP 74, FACTION_CAMPAIGN 179, DIALOGUE 1890, DIALOGUE_LINE 22783, DIALOG_ACTION 21135.

## 1. How behaviour is stored

Three layers hold behaviour. They are separate records that point at each other.

| layer | record | what it holds |
|---|---|---|
| task | AI_TASK | one named goal: a task type (`enum`; 108 distinct values used, of 289 in the engine list), a priority class (`classification`), an end rule (`ending`), a target rule (`targeting`) |
| package | AI_PACKAGE | a whole "shift in behaviour": task lists for the leader, the other squad members, a second half of the squad and slaves, each task with an hour window and a weight; a start signal; an off-screen job |
| owner | SQUAD_TEMPLATE, FACTION, CHARACTER | which packages (squad) or tasks (faction, character) are attached |

AI_TASK fields (all 124 records carry all four):
- `enum` (taskType): what the engine does. Section 2 lists every record.
- `classification` (taskPriority). fcs.def text: URGENT is "eg player orders, combat, first aid"; NON_URGENT is "eg sleeping, eating, surgery. The stuff you just don't consider on a battlefield";
  FLUFF is "ambient stuff that achieves nothing eg chatting". Counts here: non-urgent 82, urgent 37, fluff 5. The enum also has just-action and obedience; no vanilla record uses them.
  fcs.def on FACTION `AI Goals`: "Various goals of the AI, and their priority (val1, as a percentage 0-100+) (matches the enum [taskPriority], generally you want 3-5, maybe 6) (8=EMOTIONAL, 7=PLAYER_ORDER, 6=CONSTANT, 3-5=CHOOSABLE_GOALS)"; on CHARACTER `AI Goals`: "their weight (priority) (val0 is unused) (val1, as a percentage 0-100+) usually keep to default 100".
- `ending` (TaskEndEvent): NOTHING 115, REMOVE_MINE_ONLY 8, REMOVE_WHOLE_SQUADS 1.
- `targeting` (TaskTargetType): SPECIFIC 99, SELF 11, LEADER 4, SQUAD_MISSION 9, HOME_GATE 1.

AI_PACKAGE fields:
- Task lists (refs to AI_TASK). fcs.def: "val0 and val1 is start and finish time of day (0-23), it can't run outside of these hours. Val2 is weight."
  List entries: Leader 804, Squad 561, Squad2 58, Slave 64.
  Stored windows: (0,24) on 1027 entries, (0,100) on 338 (100 is outside 0-23), (0,0) on 14,
  and 38 other distinct windows (section 6). Windows such as 23-6 or 20-8 run across midnight.
- `signal func` (BlackboardSignalFunctions): what starts or ends the package. 122 packages have none.
- `unloaded func` (UnloadedPlatoonJob), the simplified behaviour while the squad is not loaded: NONE 78, GOHOME 61, TRAVEL_TARGET 44,
  TRAVEL_TARGET_FAST 21, PATROL_SHORTRANGE 15, PATROL_TOWN 0, PATROL_LONGRANGE 0.
- `inherits from`: 96 packages inherit from one to three others ("the AI package will also include everything from this one").
- `Leads to` ("the successful completion of this package will activate this next package"): 2 packages: Slaver grab all the local prisoners -> Slaver OLD; passing town assault then occupy -> hostile occupy town.
- `clears existing jobs`: True on 23 packages.
- `start time` / `end time`: stored on 1 record ("Normal Raid Retreat [aggressive] copy", 0 and 24); the fields are not described in fcs.def.
- `contract end talk passive`: refs on 26 packages; `contract end dialog delivery`: 0.

SQUAD_TEMPLATE `AI packages`: 1001 refs on 838 of 959 templates (121 have none: test spawns, start squads, empty buildings, slaves, prisoners and similar).
val0 is the priority: "a higher number package will always override a lower number, and won't go back to the lower one until the upper one is completed".
Stored priorities: 0 on 838 refs, 1 on 98 refs, 2 on 55 refs, 3 on 8 refs, 4 on 2 refs. 98 templates carry more than one package (section 5).

FACTION behaviour fields: `AI Goals` (AI_TASK with a percentage; set on one faction only, "Nameless": PROTECT_ALLIES), `AI fallback` (one faction only, "generation template": "Go home everybody"),
`run away ratio of squad size`, `run away ratio relative to enemy`, `heals strangers`, `squad formation`, `enemy classification`, `business relations`, `not real`, `anti slavery`, `legal system`, `fundamental type`, `personality`, `trustworthy` (section 7).

CHARACTER / ANIMAL_CHARACTER: `AI Goals` (52 characters and 3 animals carry them), `NPC class`, `personality`, `faction`, `assigns bounties`, `wears uniform`, `dumb`,
`shopping` (item types an NPC buys when it goes shopping), `schedule` (DAY_SCHEDULE; no character record uses it).

DAY_SCHEDULE: 3 records ("bar", "police", "civilian default"), each only a pair of building layout names (`layout exterior`, `layout interior`); "police" has layout "police" and points to building "Outpost s-III", "bar" points to building "Saloon".
Nothing in the data points at a DAY_SCHEDULE. AI_SCHEDULE (a list of packages switched by hour) has no records. Time of day in behaviour therefore lives in the hour windows of package task lists,
in the squad flags `public day` / `public night`, and in CONSTANTS (section 6).

## 2. Task records (124)

One row per AI_TASK record. Class: U urgent, N non-urgent, F fluff. End: n nothing, m remove mine only, w remove whole squad. Target: spec specific, self, lead leader, mis squad mission, gate home gate.
`pk` is the number of package task-list entries that point at the record; `chr` the number of characters or animals that carry it in their own `AI Goals`.
Where the record name and the enum disagree the enum is what the engine reads (for example the record named "Find and kidnap (raider) urgent" has enum SIT_ON_THRONE, "eating food on the ground" has enum IDLE, "Wild partying" has ATTACK_ENEMIES_AND_NEUTRALS).


### Fighting, guarding, defending

| record | enum | class | end | target | pk | chr |
|---|---|---|---|---|---|---|
| assault player town gates | ASSAULT_FORTIFICATIONS_PREFER_GATES | U | n | spec | 12 |  |
| Attack enemies | ATTACK_ENEMIES | U | n | spec | 76 |  |
| Wild partying | ATTACK_ENEMIES_AND_NEUTRALS | N | n | spec | 0 |  |
| attack enemies and neutrals | ATTACK_ENEMIES_AND_NEUTRALS | U | n | spec | 32 |  |
| attack enemies of my slavemasters | ATTACK_ENEMIES_OF_MY_SLAVEMASTER | U | n | spec | 6 |  |
| Law enforcer | ATTACK_TROUBLE_MAKERS | U | n | spec | 28 |  |
| Bodyguard for leader | BODYGUARD | U | n | lead | 13 | 2 |
| Bodyguard mission target | BODYGUARD | U | n | mis | 17 |  |
| Assault on target squad | DEFEAT_SQUAD | U | w | mis | 7 |  |
| Battle target | DEFEAT_SQUAD | U | n | mis | 0 |  |
| Hold position | HOLD_POSITION | N | n | self | 0 |  |
| Arrest bounties | HUNT_BOUNTIES | U | n | spec | 4 |  |
| Investigate alarms | INVESTIGATE_ALARMS | U | n | spec | 14 |  |
| Investigate alarms- allies only | INVESTIGATE_ALARMS_ALLIES_ONLY | U | n | spec | 21 |  |
| Man the turrets | MAN_A_TURRET | U | n | spec | 16 |  |
| Turret Gunner Homebuilding | MAN_A_TURRET_ON_BUILDING | U | n | spec | 9 |  |
| Don't be unarmed | NOT_BE_UNARMED | N | n | spec | 19 |  |
| Protect allies | PROTECT_ALLIES | U | n | self | 127 | 5 |
| Protect allies (non-urgent) | PROTECT_ALLIES | N | n | spec | 0 |  |
| protect allies - dont leave town | PROTECT_ALLIES_STAY_IN_TOWN | U | n | self | 3 |  |
| Protect squad | PROTECT_OWN_SQUAD | U | n | self | 80 |  |
| Protect squad non-urgent | PROTECT_OWN_SQUAD | N | n | self | 2 |  |
| Raze Villages | RAID_TOWN | U | n | spec | 0 |  |
| Self preservation | SELF_PRESERVATION | U | n | self | 9 |  |
| Attack enemies- but don't leave town | TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME | U | n | spec | 47 |  |

### Posts, patrols, wandering, travel

| record | enum | class | end | target | pk | chr |
|---|---|---|---|---|---|---|
| follow mission target | FOLLOW_PLAYER_ORDER | N | n | mis | 13 |  |
| Follow leader | FOLLOW_SQUADLEADER | N | n | lead | 52 | 5 |
| Follow leader copy | FOLLOW_SQUADLEADER | N | n | lead | 0 |  |
| follow mission target (for urgent escapes) | FOLLOW_URGENT_ESCAPE | U | n | mis | 1 |  |
| Diplomat mission | MAKE_ANNOUNCEMENT_FAST | N | m | mis | 3 |  |
| Diplomat mission (fast) | MAKE_ANNOUNCEMENT_FAST | N | m | mis | 1 |  |
| Man the gate | MAN_THE_GATE | N | n | gate | 2 |  |
| Patrol | PATROL | N | n | spec | 27 |  |
| Patrol hometown | PATROL_TOWN | N | n | spec | 55 |  |
| Patrol hometown (fluff) | PATROL_TOWN | F | n | spec | 13 |  |
| run around town looking for people | RUN_AROUND_TOWN_LOOKING_FOR_PEOPLE | N | n | spec | 7 |  |
| Stand at general node | STAND_AT_GENERAL_NODE | N | n | spec | 0 |  |
| Static guard- building | STAND_AT_GUARD_NODE_HOMEBUILDING | N | n | spec | 52 | 43 |
| Static guard- building hidden indoors only | STAND_AT_GUARD_NODE_HOMEBUILDING_INDOORS_ONLY | N | n | spec | 7 |  |
| Static guard- town | STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE | N | n | spec | 13 | 1 |
| Shopkeeper | STAND_AT_SHOPKEEPER_NODE | N | n | spec | 13 | 1 |
| Travel to mission target | TRAVEL_TO_TARGET_PACKAGE | N | n | mis | 4 |  |
| travel to target town slow | TRAVEL_TO_TARGET_TOWN | N | n | spec | 1 |  |
| travel to target town fast | TRAVEL_TO_TARGET_TOWN_FAST | N | n | spec | 10 |  |
| Wandering trader | WANDERING_TRADER | N | n | spec | 2 |  |

### Home, rest, shop, work

| record | enum | class | end | target | pk | chr |
|---|---|---|---|---|---|---|
| get food | AQUIRE_FOOD_AT_HOMEBASE | N | n | spec | 4 |  |
| Auto worker mining machines | AUTO_LABOURING_MINES | N | n | spec | 6 |  |
| auto worker mining machines -pretend | AUTO_LABOURING_MINES_PRETEND | N | n | spec | 8 |  |
| get out of bed when in trouble | GET_OUT_OF_BED_IF_ITS_EMERGENCY | U | n | spec | 40 |  |
| Go home go to bed | GO_HOME_AND_GO_TO_BED | N | n | spec | 28 |  |
| Go home go to bed - secure | GO_HOME_AND_GO_TO_BED_SECURE | N | n | spec | 9 |  |
| eating food on the ground | IDLE | N | n | spec | 0 |  |
| idle | IDLE | F | n | spec | 4 |  |
| Shop Lock all the doors | LOCK_ALL_MY_DOORS | N | n | spec | 6 |  |
| Lock all the doors - stay outside | LOCK_ALL_MY_DOORS_FROM_OUTSIDE | N | n | spec | 2 |  |
| Shop open up doors | OPEN_UP_SHOP_DOORS | N | n | spec | 7 |  |
| Put loot in storage | PUT_LOOT_IN_STORAGE | N | n | spec | 11 |  |
| obey the AI package (fluff) | RELAX_IN_TOWN_PACKAGE | F | n | spec | 2 |  |
| obey the AI package (non urgent) | RELAX_IN_TOWN_PACKAGE | N | n | spec | 14 |  |
| Shoo strangers out of my building | SHOO_STRANGERS_OUT_OF_MY_BUILDING | N | n | spec | 4 |  |
| Shoo strangers out of my building if its private | SHOO_STRANGERS_OUT_OF_MY_BUILDING_IF_PRIVATE | N | n | spec | 3 |  |
| Shopping | SHOPPING | N | n | spec | 6 | 1 |
| sit around, use stuff lazy | SIT_AROUND | N | n | spec | 4 |  |
| Find and kidnap (raider) urgent | SIT_ON_THRONE | U | n | spec | 0 |  |
| throne sitting | SIT_ON_THRONE | N | n | spec | 10 |  |
| Animal Sleep | SLEEP_ON_FLOOR | N | n | spec | 5 |  |
| Stay home, sit around, use stuff INDOORS | STAY_IN_HOME | N | n | spec | 30 | 2 |

### Medical, rescue, bodies, loot

| record | enum | class | end | target | pk | chr |
|---|---|---|---|---|---|---|
| Corpse disposal or Dead guys go in the pot | DEAD_GUYS_GO_IN_THE_POT | N | n | spec | 26 |  |
| rescue | FIND_AND_RESCUE_IF_THERES_BEDS | N | n | spec | 1 |  |
| Pickup downed leader | FIND_AND_RESCUE_LEADER | N | n | lead | 7 |  |
| Cannibal- Find a corpse | FIND_A_DEAD_GUY | N | n | spec | 8 |  |
| Put cairried dude in bed | FIND_BED_AND_PUT_IN | N | n | spec | 7 |  |
| Put carried dead guys in cages | FIND_CAGE_AND_PUT_DEADGUY_IN | N | n | spec | 4 |  |
| Heal my legs when crippled | HEAL_MY_LEGS | U | n | self | 0 |  |
| Medic | JOB_MEDIC | U | n | self | 113 |  |
| Medic non-urgent | JOB_MEDIC | N | n | self | 15 |  |
| Looting food from base(desperate) | LOOT_FOOD_AND_STUFF | U | m | mis | 5 |  |
| confiscate stolen goods | LOOT_STOLEN_GOODS | N | n | spec | 2 |  |
| Looting corpses and food | LOOT_THE_DEAD | N | n | spec | 14 |  |
| Put carried dude down when they can walk | PUT_DOWN_CARRIED_DUDE_IF_THEY_CAN_WALK | U | n | spec | 9 |  |

### Flight and retreat

| record | enum | class | end | target | pk | chr |
|---|---|---|---|---|---|---|
| Go Home Town | RETREAT_HOMETOWN | N | m | spec | 23 |  |
| Go Home Town fluff | RETREAT_HOMETOWN | F | m | spec | 1 |  |
| Run away! | RUN_AWAY | U | m | self | 5 |  |
| Go Home (Run away) | RUN_AWAY_HOMETOWN | U | m | spec | 11 |  |
| Go Home (Run away) FLUFF | RUN_AWAY_HOMETOWN | F | m | spec | 1 |  |
| Escape | TOTAL_ESCAPE | U | n | self | 2 |  |

### Law, intruders, captivity, slavery

| record | enum | class | end | target | pk | chr |
|---|---|---|---|---|---|---|
| Capture Slaves | CAPTURE_NEW_SLAVES | N | n | spec | 11 |  |
| Carry wounded slaves | CARRY_WOUNDED_SLAVES | N | n | spec | 9 |  |
| Find and kidnap (with cages) urgent | FINAL_KIDNAPPER_CAGE_JOB | U | n | spec | 20 |  |
| Find, kidnap and put in cage | FINAL_KIDNAPPER_CAGE_JOB | U | n | spec | 1 |  |
| Find cage and put someone in it - NON_URGENT | FIND_CAGE_AND_PUT_IN | N | n | spec | 27 |  |
| Find cage and put someone in it - urgent | FIND_CAGE_AND_PUT_IN | U | n | spec | 10 |  |
| Follow slavemaster | FOLLOW_SLAVEMASTER | N | n | spec | 29 |  |
| Gather slaves from cages | GATHER_SLAVES_FROM_CAGES | N | n | spec | 4 |  |
| Holy gather slaves from cages if not holy | GATHER_SLAVES_FROM_CAGES_IF_FEMALE_OR_BEAST | N | n | spec | 2 |  |
| Gather slaves from cages IF it's an export town | GATHER_SLAVES_FROM_CAGES_IF_ITS_AN_EXPORT_TOWN | N | n | spec | 3 |  |
| get out of cage - escape | GET_OUT_OF_CAGE_ESCAPE | N | n | spec | 3 |  |
| get out of cage - legit | GET_OUT_OF_CAGE_LEGIT | N | n | spec | 0 |  |
| get out of cage -opportunistic escape | GET_OUT_OF_CAGE_OPPORTUNISTIC | N | n | spec | 1 |  |
| Give away my slaves | GIVE_ALL_MY_SLAVES_TO | N | n | spec | 1 |  |
| Give away my slaves if at prison or work camp | GIVE_ALL_MY_SLAVES_TO_IF_ITS_AN_IMPORT_TOWN | N | n | spec | 1 |  |
| Go some town for delivering slaves | GO_TO_SOMEWHERE_FOR_DELIVERING_SLAVES | N | n | spec | 2 |  |
| liberate captives | LIBERATE_ALL_THE_PRISONERS | N | n | spec | 7 |  |
| Lock all my cages | LOCK_ALL_THE_CAGES | N | n | spec | 4 |  |
| New slave processing | NEW_SLAVE_PROCESSING | N | n | spec | 2 |  |
| pickup intruder | PICKUP_INTRUDERS | N | n | spec | 5 |  |
| pickup town intruders | PICKUP_INTRUDERS_TOWN | N | n | spec | 5 |  |
| police free prisoners | POLICE_FREE_PRISONERS_WHEN_DONE | N | n | spec | 1 |  |
| Slave get in Cage | SLAVE_GET_IN_MY_MASTERS_CAGE | N | n | spec | 16 |  |
| Slave watching/stripping | SLAVE_WATCHING | N | n | spec | 9 |  |
| take intruder outside | TAKE_INTRUDER_OUTSIDE | U | n | spec | 3 |  |
| take intruders throw out of town gates | TAKE_INTRUDER_OUTSIDE_TOWN | N | n | spec | 3 |  |
| Work the slaves | WORK_THE_SLAVES | N | n | spec | 1 |  |

### Predators, cannibals, creatures

| record | enum | class | end | target | pk | chr |
|---|---|---|---|---|---|---|
| dogs grabbing severed limbs | ANIMAL_FETCH_A_LIMB | U | n | spec | 0 |  |
| dogs chasing dogs with limbs | CHASE_ALLY_DOGS_WITH_MOUTH_LIMBS | U | n | spec | 0 |  |
| eat a random cage occupant | EAT_A_RANDOM_CAGE_OCCUPANT | N | n | spec | 5 |  |
| Eat a random cage occupant at a sensible rate | EAT_A_RANDOM_CAGE_OCCUPANT_MEASURED_RATE | N | n | spec | 3 |  |
| eating corpses | EAT_A_RANDOM_DEAD_BODY | N | n | spec | 5 |  |
| eating any bodies | EAT_A_RANDOM_KO_BODY | N | n | spec | 0 |  |
| eating crops | FIND_CROPS_TO_EAT | N | n | spec | 0 |  |
| fogman worship victims | FOGMAN_WORSHIP_VICTIM | N | n | spec | 11 |  |
| Smell Hunter | HUNTING_BLOODSMELL | N | n | spec | 2 |  |
| Cannibal kill random prisoner when full | KILL_A_RANDOM_CAGE_OCCUPANT | N | n | spec | 6 |  |
| dogs running around playing with limbs | PLAY_BECAUSE_I_HAVE_A_LIMB_IN_MOUTH | U | n | spec | 0 |  |

Comments written next to task types in fcs_enums.def (only those with a comment): PROTECT_ALLIES: "fighting when allies are fighting"; ATTACK_ENEMIES: "attacking enemies in the vicinity for no real reason"; PATROL: "patrol, walk around in a group.  Control actions and aggression by adding more goals like TERRITORIAL_AGGRESSION"; RUN_AWAY_HOMETOWN: "panicked"; RETREAT_HOMETOWN: "organised".


## 3. Signals and off-screen jobs

`signal func` is what starts or ends a package (fcs.def: "set the squad's signal function - what triggers this package starting/ending"); `unloaded func` is what the squad does while it is off-screen.
Pairs as stored (packages):

| signal | unloaded job: packages | example packages |
|---|---|---|
| SIGNAL_NONE | NONE 68, GOHOME 34, TRAVEL_TARGET 9, PATROL_SHORTRANGE 7, TRAVEL_TARGET_FAST 4 | A, Assault and kidnap, Cage Warden, Cage Warden copy |
| SIG_OUT_OF_DANGER | TRAVEL_TARGET 15, TRAVEL_TARGET_FAST 4 | Escaping slave- purchase free thug, Escaping slave- purchase tough, Escaping slave- purchased free Shek, Escaping slave- purchased freedom |
| SIG_START_PATROL | PATROL_SHORTRANGE 6, NONE 3 | Blood Hunter day, Blood Hunter nocturnal, Patrol map (short range), Patrol map (short range) LOOTING |
| SIG_BODYGUARD | TRAVEL_TARGET_FAST 6, TRAVEL_TARGET 2 | Bodyguard, Bodyguard Black Dog, Bodyguard crab raider, Bodyguard skeleton bandit |
| SIG_HANG_OUT_AT_BAR | GOHOME 4, NONE 2, TRAVEL_TARGET 1 | Patrol map: Raiders, Squatters, fog prince resident, fog resident |
| SIG_RETREAT_CANNIBAL_RAID | GOHOME 6 | Cannibal Raid Retreat, Casual Raid Retreat [passive], Normal Raid Retreat [aggressive] copy, Normal Raid Retreat [passive] |
| SIG_HANG_OUT_OUTDOORS_ONLY | GOHOME 5 | At home nest -human, Goat Herder camp, camping tough guys, homeless town vagrants- exile camp |
| SIG_AT_SAFE_TOWN | GOHOME 4 | Civilian, Shop, Shop catun, Shop-24hr |
| SIG_RETREAT_CANNIBAL_RAID_TO_NEAREST_NEST | GOHOME 4 | South drone sacrifice, South drone sacrifice farmer, South drone throne room, fog squad return home |
| SIG_WANDERING_TOWN_TO_TOWN | TRAVEL_TARGET 3 | Slaver Wandering from town to town, Wandering from town to town, noble procession |
| SIG_SLAVER_SHIP_TO_WORKCAMPS | TRAVEL_TARGET 3 | Slaver OLD, Slaver deliver to work camp, addon- wandering slaver base |
| SIG_CANNIBALS_AT_HOME | GOHOME 3 | Cannibals at home, fish resident, fish resident lab |
| WAR_ASSAULT_TOWN | TRAVEL_TARGET 3 | Assault Town and loot food, Military Assault Town, Military Slave Raid |
| SIG_DIPLOMAT_MISSION | TRAVEL_TARGET 2 | Diplomat Mission, Diplomat Mission (running) |
| SIG_START_PATROL_RUNNING | TRAVEL_TARGET 1, PATROL_SHORTRANGE 1 | Escaping slave- run away solo, Patrol map (short range) running |
| WAR_GATHER_FORCES | TRAVEL_TARGET_FAST 1, TRAVEL_TARGET 1 | Military Assemble forces, Military Assemble leader |
| SIG_DEFEAT_SQUAD | TRAVEL_TARGET 2 | Assault target squad, Assault target squad (agg) |
| SIG_CANNIBAL_START_PATROL | PATROL_SHORTRANGE 1, NONE 1 | Cannibal patrol map (short range), fishman patrol aggressive |
| SIG_DEFEND_PLAYER_TOWN_TIMED | TRAVEL_TARGET_FAST 2 | contract Merc outpost guard Blkdg, contract Mercenary outpost guard |
| SIG_PASSING_BY_TOWN_ASSAULT | TRAVEL_TARGET_FAST 2 | passing town assault only, passing town assault then occupy |
| SIG_OCCUPY_CONQUERED_TOWN | NONE 2 | campaign victory occupy town, hostile occupy town |
| WAR_ASSAULT_TOWN_CANNIBAL | TRAVEL_TARGET 1 | Cannibal raid assault town |
| SIG_SQUAD_NOT_INTACT | GOHOME 1 | Retreat and refresh |
| SIG_GATHER_UP_ALL_LOCAL_PRISONERS | NONE 1 | Slaver grab all the local prisoners |
| SIG_REFUGEE_DISBAND | TRAVEL_TARGET_FAST 1 | disband / refugee |
| SIG_GATHER_UP_ALL_LOCAL_PRISONERS_UNHOLY | NONE 1 | Holy Slaver grab all the local prisoners |
| SIG_SLAVER_SHIP_TO_ANYWHERE_CLOSE | TRAVEL_TARGET 1 | Slaver deliver to nearest depot |
| SIG_DEFEND_PLAYER_TOWN_CAMPAIGN | TRAVEL_TARGET_FAST 1 | campaign protect player base |

Signal names that exist in the engine enum and that no vanilla package uses: SIG_AT_HOME_TOWN, SIG_HOME_OWNER_KEEP_LOCKED, SIG_BECOME_EX_SLAVE, SIG_RAIDING_WEAK_VILLAGES, WAR_BATTLE_MEETING, SIG_TIMED_CONTRACT.
Signal names by theme in the enum: patrol (START_PATROL, START_PATROL_RUNNING, CANNIBAL_START_PATROL), town life (AT_SAFE_TOWN, AT_HOME_TOWN, HANG_OUT_AT_BAR, HANG_OUT_OUTDOORS_ONLY, WANDERING_TOWN_TO_TOWN, HOME_OWNER_KEEP_LOCKED), slaving (GATHER_UP_ALL_LOCAL_PRISONERS, GATHER_UP_ALL_LOCAL_PRISONERS_UNHOLY, SLAVER_SHIP_TO_WORKCAMPS, SLAVER_SHIP_TO_ANYWHERE_CLOSE, BECOME_EX_SLAVE), war (WAR_GATHER_FORCES, WAR_ASSAULT_TOWN, WAR_ASSAULT_TOWN_CANNIBAL, WAR_BATTLE_MEETING, PASSING_BY_TOWN_ASSAULT, OCCUPY_CONQUERED_TOWN), contracts (BODYGUARD, DEFEND_PLAYER_TOWN_TIMED, DEFEND_PLAYER_TOWN_CAMPAIGN, TIMED_CONTRACT, OUT_OF_DANGER), missions (DIPLOMAT_MISSION, DEFEAT_SQUAD, REFUGEE_DISBAND), cannibal raids (RETREAT_CANNIBAL_RAID, RETREAT_CANNIBAL_RAID_TO_NEAREST_NEST, CANNIBALS_AT_HOME), SQUAD_NOT_INTACT.

## 4. Package catalogue

One line per AI_PACKAGE record (219), format: name [numeric part of the record id] | signal | unloaded job | T = number of squad templates that list it | inherits from | tasks.
`L` leader list, `S` squad list, `S2` second half of the squad, `SL` slaves. A task is written ENUM[class] (U urgent, N non-urgent, F fluff), with `@a-b` for an hour window other than "always" and `wN` for weight N.
The tasks of inherited packages are not repeated. Packages named "AI_PACKAGE" or "A" are empty records (no tasks, no signal).


### Guards, gates, police, buildings, throne rooms, add-on fragments (51)

- addon bedtime at night (unsecure) [50394] | - | - | T1 | L: GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED[N]@23-8
- addon- animal sleep at night [43978] | - | - | T0 | L: SLEEP_ON_FLOOR[N]@22-6
- addon- animal sleep nocturnal [43979] | - | - | T0 | L: SLEEP_ON_FLOOR[N]@6-23 w100
- addon- capture intruders [44929] | - | - | T0 | L: PICKUP_INTRUDERS[N], FIND_CAGE_AND_PUT_IN[U] w50, TAKE_INTRUDER_OUTSIDE[U] w25, DEAD_GUYS_GO_IN_THE_POT[N] w200
- addon- get rid of intruders [42899] | - | - | T0 | L: PICKUP_INTRUDERS[N], TAKE_INTRUDER_OUTSIDE[U], SHOO_STRANGERS_OUT_OF_MY_BUILDING_IF_PRIVATE[N]
- addon- get rid of intruders or imprison [97248] | - | - | T0 | L: PICKUP_INTRUDERS[N], TAKE_INTRUDER_OUTSIDE[U], FIND_CAGE_AND_PUT_IN[N] w130
- addon- law enforcement [18887] | - | - | T0 | L: ATTACK_TROUBLE_MAKERS[U], FIND_BED_AND_PUT_IN[N] w150, PUT_LOOT_IN_STORAGE[N] w125, INVESTIGATE_ALARMS[U] w10, POLICE_FREE_PRISONERS_WHEN_DONE[N], HUNT_BOUNTIES[U], LOOT_STOLEN_GOODS[N] w90, PROTECT_ALLIES[U], DEAD_GUYS_GO_IN_THE_POT[N] w200, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], FIND_CAGE_AND_PUT_IN[U] w50, FIND_CAGE_AND_PUT_DEADGUY_IN[N] w100
- addon- law enforcement- no freeing prisoners [63473] | - | - | T0 | L: ATTACK_TROUBLE_MAKERS[U], FIND_BED_AND_PUT_IN[N], PUT_LOOT_IN_STORAGE[N], INVESTIGATE_ALARMS[U] w10, HUNT_BOUNTIES[U], LOOT_STOLEN_GOODS[N], PROTECT_ALLIES[U], DEAD_GUYS_GO_IN_THE_POT[N] w200, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], FIND_CAGE_AND_PUT_IN[U] w50, FIND_CAGE_AND_PUT_DEADGUY_IN[N] w50
- addon- lockup and sleep at night [46960] | - | - | T0 | L: LOCK_ALL_MY_DOORS[N]@22-6, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED_SECURE[N]@21-7, OPEN_UP_SHOP_DOORS[N]@7-20
- addon- night shifts [14461] | - | - | T0 | L: GO_HOME_AND_GO_TO_BED[N]@23-8, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; S: GO_HOME_AND_GO_TO_BED[N]@22-10, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; S2: GO_HOME_AND_GO_TO_BED[N]@10-22, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U]
- Cage Warden [5221] | - | GOHOME | T9 | L: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N] w10, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], SLAVE_WATCHING[N], PUT_LOOT_IN_STORAGE[N], FIND_CAGE_AND_PUT_IN[N] w200, CAPTURE_NEW_SLAVES[N], GO_HOME_AND_GO_TO_BED[N]@23-5, LOCK_ALL_THE_CAGES[N]@22-24, STAND_AT_SHOPKEEPER_NODE[N] w50, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], DEAD_GUYS_GO_IN_THE_POT[N] w250 ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], GO_HOME_AND_GO_TO_BED[N]@10-19, SLAVE_WATCHING[N], PUT_LOOT_IN_STORAGE[N], CAPTURE_NEW_SLAVES[N], STAND_AT_GUARD_NODE_HOMEBUILDING[N], LOCK_ALL_THE_CAGES[N]@19-21, FIND_CAGE_AND_PUT_IN[N] w200, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], DEAD_GUYS_GO_IN_THE_POT[N] w250 ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N], IDLE[F] w11
- Cage Warden copy [1533841] | - | GOHOME | T0 | L: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N] w10, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], SLAVE_WATCHING[N], PUT_LOOT_IN_STORAGE[N], FIND_CAGE_AND_PUT_IN[N] w200, CARRY_WOUNDED_SLAVES[N], CAPTURE_NEW_SLAVES[N], GO_HOME_AND_GO_TO_BED[N]@23-5, LOCK_ALL_THE_CAGES[N]@22-24, STAND_AT_SHOPKEEPER_NODE[N] w50, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], DEAD_GUYS_GO_IN_THE_POT[N] w250 ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], GO_HOME_AND_GO_TO_BED[N]@10-19, SLAVE_WATCHING[N], PUT_LOOT_IN_STORAGE[N], CAPTURE_NEW_SLAVES[N], CARRY_WOUNDED_SLAVES[N], STAND_AT_GUARD_NODE_HOMEBUILDING[N], LOCK_ALL_THE_CAGES[N]@19-21, FIND_CAGE_AND_PUT_IN[N] w200, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], DEAD_GUYS_GO_IN_THE_POT[N] w250 ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N], IDLE[F] w11
- empire police station [52327] | - | - | T3 | inh: addon- law enforcement | L: STAND_AT_SHOPKEEPER_NODE[N] w50 ; S: STAY_IN_HOME[N]@12-24, PATROL_TOWN[N]@24-12 ; S2: PATROL_TOWN[N]@12-24, STAY_IN_HOME[N]@24-12 ; SL: RUN_AWAY[U]
- Gate guard  -no turrets -arrests [5216] | - | GOHOME | T10 | inh: Gate guard -no turrets | S: HUNT_BOUNTIES[U], FIND_CAGE_AND_PUT_IN[U] w50
- Gate guard  -turrets -arrests [1532830] | - | GOHOME | T1 | inh: Gate guard -no turrets | S: HUNT_BOUNTIES[U], MAN_A_TURRET[U] w120, FIND_CAGE_AND_PUT_IN[U] w50
- Gate guard -no turrets [52279] | - | GOHOME | T15 | L: MAN_THE_GATE[N], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], PROTECT_ALLIES[U], ATTACK_TROUBLE_MAKERS[U] ; S: STAND_AT_GUARD_NODE_HOMEBUILDING[N] w75, TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U] w50, JOB_MEDIC[U], PROTECT_ALLIES[U], ATTACK_TROUBLE_MAKERS[U], STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N] w25, INVESTIGATE_ALARMS[U] w10 ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N]
- Gate guard stay in town -no turrets [1535071] | - | GOHOME | T1 | L: MAN_THE_GATE[N], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], ATTACK_TROUBLE_MAKERS[U], PROTECT_ALLIES_STAY_IN_TOWN[U] ; S: STAND_AT_GUARD_NODE_HOMEBUILDING[N] w75, TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U] w50, JOB_MEDIC[U], ATTACK_TROUBLE_MAKERS[U], STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N] w25, PROTECT_ALLIES_STAY_IN_TOWN[U] ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N]
- Gate guard- slave catching [5300] | - | GOHOME | T2 | inh: addon- slave catching, Gate guard -no turrets | SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N]
- guard building 24hr aggressive [1533941] | - | - | T1 | inh: Guard building 24hr service | L: ATTACK_ENEMIES_AND_NEUTRALS[U]
- Guard building 24hr service [51815] | - | GOHOME | T7 | inh: addon- get rid of intruders | L: STAND_AT_GUARD_NODE_HOMEBUILDING[N], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], PROTECT_OWN_SQUAD[U] ; S: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N] w30, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], MAN_A_TURRET_ON_BUILDING[U], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, STAY_IN_HOME[N] w100
- Guard building 24hr service law [1531888] | - | GOHOME | T1 | inh: addon- get rid of intruders | L: STAND_AT_GUARD_NODE_HOMEBUILDING[N], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], ATTACK_TROUBLE_MAKERS[U]@0-0, PROTECT_OWN_SQUAD[U] ; S: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N] w20, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], MAN_A_TURRET_ON_BUILDING[U], ATTACK_TROUBLE_MAKERS[U]@0-0, PATROL_TOWN[N] w5, INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, STAY_IN_HOME[N] w100
- Guard building 24hr service w/patrol [1533939] | - | GOHOME | T3 | inh: addon- get rid of intruders | L: STAND_AT_GUARD_NODE_HOMEBUILDING[N], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], PROTECT_OWN_SQUAD[U] ; S: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N] w30, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], MAN_A_TURRET_ON_BUILDING[U], PATROL_TOWN[N] w5, INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, STAY_IN_HOME[N] w100
- Guard building 24hr service- squad2 robo guards [96410] | - | GOHOME | T1 | inh: addon- get rid of intruders or imprison | L: STAND_AT_GUARD_NODE_HOMEBUILDING[N], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], PROTECT_OWN_SQUAD[U], SHOO_STRANGERS_OUT_OF_MY_BUILDING_IF_PRIVATE[N] ; S: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N] w20, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], MAN_A_TURRET_ON_BUILDING[U], PATROL_TOWN[N] w5, INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, STAY_IN_HOME[N] w100 ; S2: STAND_AT_GUARD_NODE_HOMEBUILDING_INDOORS_ONLY[N], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], PROTECT_ALLIES[U]
- Guard building, capture and loot [44928] | - | GOHOME | T15 | inh: addon- night shifts, addon- capture intruders | L: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U] ; S: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], MAN_A_TURRET_ON_BUILDING[U], PATROL_TOWN[N] w5, INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, STAY_IN_HOME[N] w20, LOOT_THE_DEAD[N]
- Guard building, residents [2823] | - | GOHOME | T33 | inh: addon- night shifts, addon- get rid of intruders | L: STAND_AT_GUARD_NODE_HOMEBUILDING[N], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], PROTECT_OWN_SQUAD[U] ; S: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N] w20, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], MAN_A_TURRET_ON_BUILDING[U], PATROL_TOWN[N] w5, INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, STAY_IN_HOME[N] w100
- Guard military patrol base [51420] | - | TRAVEL_TARGET | T4 | inh: addon- get rid of intruders | L: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N]@8-20, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], GO_HOME_AND_GO_TO_BED[N]@20-8, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N]@11-23, PATROL_TOWN[N], INVESTIGATE_ALARMS[U] w10, MAN_A_TURRET[U], GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; S2: PATROL_TOWN[N] w100, TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], PROTECT_ALLIES[U], GO_HOME_AND_GO_TO_BED[N]@11-23, STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N]@23-11, INVESTIGATE_ALARMS[U] w10, MAN_A_TURRET[U], GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N]
- Guard town [3110] | - | TRAVEL_TARGET | T13 | inh: addon- get rid of intruders, Guard town shifts -base
- Guard town - gangs [50931] | - | TRAVEL_TARGET | T2 | inh: addon- get rid of intruders | L: PROTECT_ALLIES[U], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], GO_HOME_AND_GO_TO_BED[N]@11-23, ATTACK_TROUBLE_MAKERS[U]@0-0, PATROL_TOWN[N], GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N]@11-23 w25, GO_HOME_AND_GO_TO_BED[N]@23-11, PATROL_TOWN[N], ATTACK_TROUBLE_MAKERS[U]@0-0, INVESTIGATE_ALARMS[U] w10, MAN_A_TURRET[U], GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; S2: TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], PROTECT_ALLIES[U], GO_HOME_AND_GO_TO_BED[N]@11-23, STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N]@23-11 w25, ATTACK_TROUBLE_MAKERS[U]@0-0, INVESTIGATE_ALARMS[U] w10, MAN_A_TURRET[U], FOLLOW_SQUADLEADER[N] w50, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N]
- guard town - lawful arrests [51422] | - | - | T5 | inh: addon- law enforcement, Guard town shifts -base
- guard town - lawful arrests copy [59291] | - | - | T0 | inh: Guard town, addon- law enforcement
- Guard town - slave catching [5460] | - | GOHOME | T3 | inh: addon- slave catching, addon- slave watching, Guard town shifts -base
- Guard town no shifts 24hr [62853] | - | TRAVEL_TARGET | T0 | L: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N]@8-20, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], GO_HOME_AND_GO_TO_BED[N]@20-8, ATTACK_TROUBLE_MAKERS[U]@0-0, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N], GO_HOME_AND_GO_TO_BED[N]@23-6, PATROL_TOWN[N]@6-22, ATTACK_TROUBLE_MAKERS[U]@0-0, INVESTIGATE_ALARMS[U] w10, MAN_A_TURRET[U], GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N]
- Guard town shifts -base [55117] | - | TRAVEL_TARGET | T0 | L: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N]@8-20, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], GO_HOME_AND_GO_TO_BED[N]@20-8, ATTACK_TROUBLE_MAKERS[U]@0-0, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N]@12-22, GO_HOME_AND_GO_TO_BED[N]@23-11, PATROL_TOWN[N]@12-22, ATTACK_TROUBLE_MAKERS[U]@0-0, INVESTIGATE_ALARMS[U] w10, MAN_A_TURRET[U]@12-22, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; S2: PATROL_TOWN[N]@12-22 w80, TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], PROTECT_ALLIES[U], GO_HOME_AND_GO_TO_BED[N]@12-22, STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N]@23-11 w20, ATTACK_TROUBLE_MAKERS[U]@0-0, INVESTIGATE_ALARMS[U] w10, MAN_A_TURRET[U]@23-11, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N]
- Guard town small-time no shifts [62852] | - | TRAVEL_TARGET | T3 | inh: addon- get rid of intruders, Guard town no shifts 24hr
- police patrols [52325] | - | - | T1 | inh: addon- law enforcement, addon- night shifts | S: PATROL_TOWN[N] ; S2: PATROL_TOWN[N]
- Police Station [18888] | - | GOHOME | T3 | inh: addon- night shifts, addon- law enforcement, Shop-24hr | L: TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], JOB_MEDIC[U] ; SL: RUN_AWAY[U]
- police station patrol [2724] | - | GOHOME | T6 | inh: addon- night shifts, addon- law enforcement | L: PROTECT_ALLIES[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], JOB_MEDIC[U], PATROL_TOWN[N], STAY_IN_HOME[N] w10 ; SL: RUN_AWAY[U]
- Slave only squad [5344] | - | - | T7 | L: SLAVE_GET_IN_MY_MASTERS_CAGE[N], RUN_AWAY_HOMETOWN[F] w10 ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N]
- slave worker day guard [5260] | - | GOHOME | T6 | L: PROTECT_ALLIES[U], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], SLAVE_WATCHING[N] w110, PUT_LOOT_IN_STORAGE[N], FIND_CAGE_AND_PUT_IN[N] w150, CARRY_WOUNDED_SLAVES[N] w150, CAPTURE_NEW_SLAVES[N] w200, GATHER_SLAVES_FROM_CAGES[N]@5-22 w100, DEAD_GUYS_GO_IN_THE_POT[N] w200, FIND_A_DEAD_GUY[N] w150, WORK_THE_SLAVES[N]@5-22, GO_HOME_AND_GO_TO_BED[N]@23-6 w25, STAY_IN_HOME[N] w1, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; SL: FOLLOW_SLAVEMASTER[N] w10, AUTO_LABOURING_MINES[N]@5-22 w200, SLAVE_GET_IN_MY_MASTERS_CAGE[N]@22-5 w50, AUTO_LABOURING_MINES_PRETEND[N]@5-22 w150, IDLE[F] w5
- Storage Guard [40545] | - | GOHOME | T9 | inh: addon- get rid of intruders | L: STAND_AT_GUARD_NODE_HOMEBUILDING[N], PROTECT_OWN_SQUAD[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], NOT_BE_UNARMED[N], SHOO_STRANGERS_OUT_OF_MY_BUILDING[N], PUT_LOOT_IN_STORAGE[N], LOOT_THE_DEAD[N], FIND_CAGE_AND_PUT_IN[N] w200, OPEN_UP_SHOP_DOORS[N]@8-22, LOCK_ALL_MY_DOORS_FROM_OUTSIDE[N]@23-7 ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N]
- throne room / king [57290] | - | - | T11 | inh: addon- get rid of intruders, addon- night shifts | L: SIT_ON_THRONE[N]@8-22 w200, STAND_AT_GUARD_NODE_HOMEBUILDING[N] w2, PROTECT_OWN_SQUAD[U] ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N], ATTACK_TROUBLE_MAKERS[U], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, BODYGUARD[U], ATTACK_ENEMIES[U]
- throne room / king 24hr nosleep [96361] | - | - | T1 | inh: addon- get rid of intruders | L: SIT_ON_THRONE[N]@8-22 w200, STAND_AT_GUARD_NODE_HOMEBUILDING[N] w2, PROTECT_OWN_SQUAD[U] ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N], ATTACK_TROUBLE_MAKERS[U], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, BODYGUARD[U], ATTACK_ENEMIES[U]
- throne room / king 24hr nosleep ambush [1533875] | - | - | T1 | inh: addon- get rid of intruders | L: SIT_ON_THRONE[N] w200, STAND_AT_GUARD_NODE_HOMEBUILDING[N] w2, PROTECT_OWN_SQUAD[U] ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, BODYGUARD[U], ATTACK_ENEMIES[U]
- throne room / king copy [98506] | - | - | T0 | inh: addon- get rid of intruders, addon- night shifts | L: SIT_ON_THRONE[N]@8-22 w200, STAND_AT_GUARD_NODE_HOMEBUILDING[N] w2, PROTECT_OWN_SQUAD[U] ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N], ATTACK_TROUBLE_MAKERS[U], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, BODYGUARD[U], ATTACK_ENEMIES[U]
- throne room / king reavers [1535035] | - | - | T1 | inh: addon- night shifts, addon- slave catching | L: SIT_ON_THRONE[N]@8-22 w200, STAND_AT_GUARD_NODE_HOMEBUILDING[N] w2, PROTECT_OWN_SQUAD[U] ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N], ATTACK_TROUBLE_MAKERS[U], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, BODYGUARD[U], ATTACK_ENEMIES[U]
- throne room aggressive [98507] | - | - | T1 | inh: throne room / king | L: ATTACK_ENEMIES[U] ; S: ATTACK_ENEMIES_AND_NEUTRALS[U]
- throne room guard squad [63484] | - | - | T2 | inh: addon- get rid of intruders, addon- night shifts | S: PROTECT_ALLIES[U], JOB_MEDIC[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N], ATTACK_TROUBLE_MAKERS[U], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10
- throne room king and attendant [63482] | - | - | T2 | inh: addon- get rid of intruders, addon- night shifts | L: SIT_ON_THRONE[N]@8-22 w200, STAND_AT_GUARD_NODE_HOMEBUILDING[N] w2, PROTECT_OWN_SQUAD[U] ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], ATTACK_TROUBLE_MAKERS[U], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, BODYGUARD[U], FOLLOW_SQUADLEADER[N]
- throne room queen western [96295] | - | - | T1 | inh: addon- get rid of intruders, addon- night shifts | L: SIT_ON_THRONE[N]@8-22 w200, STAND_AT_GUARD_NODE_HOMEBUILDING[N] w2, PROTECT_OWN_SQUAD[U] ; S: PROTECT_ALLIES[U], JOB_MEDIC[U], ATTACK_TROUBLE_MAKERS[U], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, BODYGUARD[U], FOLLOW_SQUADLEADER[N], STAY_IN_HOME[N]
- Wall Guards [14467] | - | GOHOME | T0 | inh: addon- night shifts | L: TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U] w50, PROTECT_ALLIES[U], ATTACK_TROUBLE_MAKERS[U], MAN_A_TURRET[U] w200, STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N] w100, PATROL_TOWN[N] w10 ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N]
- warrior guild [5493] | - | GOHOME | T0 | inh: Guard building, residents, Shop-24hr | L: RETREAT_HOMETOWN[N]

### Shops, residents, civilians, bars (29)

- At home nest -human [16846] | SIG_HANG_OUT_OUTDOORS_ONLY | GOHOME | T10 | clears existing jobs | L: ATTACK_ENEMIES[U] w50, PROTECT_ALLIES[U] w50, PATROL_TOWN[N] w5, JOB_MEDIC[U], RELAX_IN_TOWN_PACKAGE[N] w200, MAN_A_TURRET[U]
- at home, bar [50964] | - | - | T1 | L: STAY_IN_HOME[N], RETREAT_HOMETOWN[N]
- bugmaster [51373] | - | - | T1 | inh: addon- capture intruders | L: STAND_AT_SHOPKEEPER_NODE[N], JOB_MEDIC[U], ATTACK_ENEMIES_AND_NEUTRALS[U] ; S: STAND_AT_GUARD_NODE_HOMEBUILDING[N], PROTECT_ALLIES[U], PATROL_TOWN[N] w10, ATTACK_ENEMIES_AND_NEUTRALS[U]
- building resident, workers2 and guards1 [50393] | - | - | T16 | inh: addon bedtime at night (unsecure) | S: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N], JOB_MEDIC[U], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, ATTACK_TROUBLE_MAKERS[U], SHOO_STRANGERS_OUT_OF_MY_BUILDING_IF_PRIVATE[N] ; S2: AUTO_LABOURING_MINES_PRETEND[N], STAY_IN_HOME[N]
- camping tough guys [98559] | SIG_HANG_OUT_OUTDOORS_ONLY | GOHOME | T1 | clears existing jobs | L: JOB_MEDIC[U], RELAX_IN_TOWN_PACKAGE[N] w200, PROTECT_ALLIES[U], MAN_A_TURRET[U], PATROL_TOWN[N] w10, ATTACK_ENEMIES[U]
- Civilian [3107] | SIG_AT_SAFE_TOWN | GOHOME | T19 | inh: addon- get rid of intruders | L: PROTECT_OWN_SQUAD[U], LOCK_ALL_MY_DOORS[N]@20-8, OPEN_UP_SHOP_DOORS[N]@8-20, STAY_IN_HOME[N] w40, SHOO_STRANGERS_OUT_OF_MY_BUILDING[N], GO_HOME_AND_GO_TO_BED_SECURE[N]@21-8, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U] ; S: PROTECT_OWN_SQUAD[U], SHOPPING[N]@8-17, STAY_IN_HOME[N] w40, SHOO_STRANGERS_OUT_OF_MY_BUILDING[N], GO_HOME_AND_GO_TO_BED_SECURE[N]@21-8, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U]
- empire vault prison [62856] | - | - | T1 | inh: addon- law enforcement- no freeing prisoners | L: STAND_AT_SHOPKEEPER_NODE[N], SLAVE_WATCHING[N], NEW_SLAVE_PROCESSING[N] ; S: STAY_IN_HOME[N]@12-24, PATROL_TOWN[N]@24-12 ; S2: PATROL_TOWN[N]@12-24, STAND_AT_GUARD_NODE_HOMEBUILDING[N] ; SL: RUN_AWAY[U]
- farm shop [46959] | - | - | T4 | inh: addon- get rid of intruders, addon- lockup and sleep at night | L: STAND_AT_SHOPKEEPER_NODE[N], PROTECT_OWN_SQUAD[U] ; S: STAY_IN_HOME[N], PROTECT_OWN_SQUAD[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U]
- Farmer village [2855] | - | GOHOME | T1 | L: PATROL_TOWN[N], SHOPPING[N] ; S: STAY_IN_HOME[N]
- Goat Herder [4008] | - | PATROL_SHORTRANGE | T2 | L: PATROL[N], PROTECT_ALLIES[U], JOB_MEDIC[U] ; S: PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], SELF_PRESERVATION[U]
- Goat Herder camp [62844] | SIG_HANG_OUT_OUTDOORS_ONLY | GOHOME | T1 | clears existing jobs | L: JOB_MEDIC[U], RELAX_IN_TOWN_PACKAGE[N] w200, PROTECT_ALLIES[U], MAN_A_TURRET[U], PATROL_TOWN[N] w10 ; S: PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], SELF_PRESERVATION[U]
- hang out in a bar [14499] | SIG_HANG_OUT_AT_BAR | GOHOME | T103 | L: PROTECT_OWN_SQUAD[U], PATROL_TOWN[F] w3, RELAX_IN_TOWN_PACKAGE[N], JOB_MEDIC[N], SHOPPING[N] w50 ; SL: FOLLOW_SLAVEMASTER[N]
- hang out in a bar with slave gathering [63477] | SIG_HANG_OUT_AT_BAR | GOHOME | T7 | L: PROTECT_OWN_SQUAD[U], PATROL_TOWN[F] w3, RELAX_IN_TOWN_PACKAGE[N], JOB_MEDIC[N] ; S: GATHER_SLAVES_FROM_CAGES_IF_ITS_AN_EXPORT_TOWN[N], PROTECT_ALLIES[U], RELAX_IN_TOWN_PACKAGE[F], PATROL_TOWN[F] w3, JOB_MEDIC[N], SHOPPING[N] w50 ; SL: FOLLOW_SLAVEMASTER[N]
- homeless town vagrants- exile camp [96516] | SIG_HANG_OUT_OUTDOORS_ONLY | GOHOME | T2 | inh: addon- night shifts | clears existing jobs | L: PATROL_TOWN[N] w5, JOB_MEDIC[U], RELAX_IN_TOWN_PACKAGE[N] w80, PROTECT_OWN_SQUAD[U], STAY_IN_HOME[N]
- homeless town vagrants- protect squad [56209] | SIG_HANG_OUT_OUTDOORS_ONLY | GOHOME | T3 | inh: addon- night shifts | clears existing jobs | L: PATROL_TOWN[N] w5, JOB_MEDIC[U], RELAX_IN_TOWN_PACKAGE[N] w80, PROTECT_OWN_SQUAD[U]
- Hospital [14472] | - | - | T2 | L: JOB_MEDIC[U], PROTECT_OWN_SQUAD[U], STAND_AT_SHOPKEEPER_NODE[N] ; S: DEAD_GUYS_GO_IN_THE_POT[N] w200, FIND_A_DEAD_GUY[N], JOB_MEDIC[U], PROTECT_OWN_SQUAD[U], PATROL_TOWN[N]@12-15 w10
- noble house [54308] | - | - | T20 | inh: addon- get rid of intruders | L: GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED_SECURE[N]@23-8, STAY_IN_HOME[N]@14-23, PROTECT_OWN_SQUAD[U] ; S: BODYGUARD[U], FOLLOW_SQUADLEADER[N]@8-23, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U]@23-8, GO_HOME_AND_GO_TO_BED_SECURE[N]@23-8, PROTECT_OWN_SQUAD[U], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U] ; S2: STAND_AT_GUARD_NODE_HOMEBUILDING[N], ATTACK_ENEMIES[U], JOB_MEDIC[U]
- Shop [2824] | SIG_AT_SAFE_TOWN | GOHOME | T66 | inh: addon- get rid of intruders | L: STAND_AT_SHOPKEEPER_NODE[N]@6-24 w80, PROTECT_OWN_SQUAD[U], LOCK_ALL_MY_DOORS[N]@0-6, OPEN_UP_SHOP_DOORS[N]@6-23, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED_SECURE[N]@23-6, JOB_MEDIC[U] ; S: STAND_AT_GUARD_NODE_HOMEBUILDING[N] w20, PROTECT_OWN_SQUAD[U], GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, GO_HOME_AND_GO_TO_BED_SECURE[N]@0-6, LOCK_ALL_MY_DOORS[N]@0-6, JOB_MEDIC[U], ATTACK_TROUBLE_MAKERS[U] ; SL: AUTO_LABOURING_MINES_PRETEND[N]
- Shop catun [64754] | SIG_AT_SAFE_TOWN | GOHOME | T0 | inh: addon- get rid of intruders | L: STAND_AT_SHOPKEEPER_NODE[N]@7-23 w80, PROTECT_OWN_SQUAD[U], LOCK_ALL_MY_DOORS[N]@23-7, OPEN_UP_SHOP_DOORS[N]@7-23, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED_SECURE[N]@23-6, JOB_MEDIC[U] ; S: STAND_AT_GUARD_NODE_HOMEBUILDING[N] w20, PROTECT_OWN_SQUAD[U], GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, GO_HOME_AND_GO_TO_BED_SECURE[N]@23-6, LOCK_ALL_MY_DOORS[N]@23-6, JOB_MEDIC[U], AUTO_LABOURING_MINES[N] w80, ATTACK_ENEMIES[U] ; SL: AUTO_LABOURING_MINES_PRETEND[N]
- shop external [54573] | - | - | T1 | inh: addon bedtime at night (unsecure) | L: STAND_AT_SHOPKEEPER_NODE[N], PROTECT_OWN_SQUAD[U], JOB_MEDIC[U] ; S: STAND_AT_GUARD_NODE_HOMEBUILDING[N], GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], JOB_MEDIC[U], PROTECT_ALLIES[U] ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N]
- Shop-24hr [3108] | SIG_AT_SAFE_TOWN | GOHOME | T42 | inh: addon- get rid of intruders | L: STAND_AT_SHOPKEEPER_NODE[N], PROTECT_OWN_SQUAD[U], OPEN_UP_SHOP_DOORS[N], JOB_MEDIC[U] ; S: STAND_AT_GUARD_NODE_HOMEBUILDING[N], PROTECT_OWN_SQUAD[U], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, MAN_A_TURRET_ON_BUILDING[U], JOB_MEDIC[U], ATTACK_TROUBLE_MAKERS[U]
- Squatters [44430] | SIG_HANG_OUT_AT_BAR | GOHOME | T11 | clears existing jobs | L: ATTACK_ENEMIES[U] w50, PROTECT_ALLIES[U] w50, PATROL_TOWN[N] w5, JOB_MEDIC[U], STAY_IN_HOME[N]
- stay in home relaxing [96408] | - | GOHOME | T3 | inh: addon- night shifts, addon- get rid of intruders | L: STAND_AT_GUARD_NODE_HOMEBUILDING[N], JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], PROTECT_OWN_SQUAD[U], STAY_IN_HOME[N], SIT_ON_THRONE[N] w150 ; S: PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N] w20, JOB_MEDIC[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], MAN_A_TURRET_ON_BUILDING[U], PATROL_TOWN[N] w5, INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, STAY_IN_HOME[N] w100
- town thugs night patrol + day bar [64875] | SIG_HANG_OUT_AT_BAR | GOHOME | T3 | L: PROTECT_OWN_SQUAD[U], PATROL_TOWN[F] w30, RELAX_IN_TOWN_PACKAGE[N]@8-19 w100 ; S: PROTECT_OWN_SQUAD[U] w100, FOLLOW_SQUADLEADER[N] w100 ; SL: FOLLOW_SLAVEMASTER[N]
- undertakers [1533839] | - | - | T2 | inh: addon bedtime at night (unsecure) | L: PATROL_TOWN[N] w10, DEAD_GUYS_GO_IN_THE_POT[N] w200, FIND_A_DEAD_GUY[N] w100, PROTECT_OWN_SQUAD[U] w150
- wander town as a squad [3382] | - | - | T8 | L: PATROL_TOWN[N]@0-0, PROTECT_OWN_SQUAD[U]@0-0 ; S: FOLLOW_SQUADLEADER[N]@0-0, PROTECT_OWN_SQUAD[U]@0-0, LOOT_THE_DEAD[N] ; SL: FOLLOW_SLAVEMASTER[N]
- Work, Protect, Capture [97076] | - | - | T2 | L: AUTO_LABOURING_MINES[N] w60, AUTO_LABOURING_MINES_PRETEND[N] w50, MAN_A_TURRET[U] w90, PROTECT_ALLIES[U] w110, STAY_IN_HOME[N] w40, INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10, FIND_CAGE_AND_PUT_IN[N] w150, PICKUP_INTRUDERS[N] w100, PICKUP_INTRUDERS_TOWN[N] w100, FINAL_KIDNAPPER_CAGE_JOB[U] w100, DEAD_GUYS_GO_IN_THE_POT[N] w200, KILL_A_RANDOM_CAGE_OCCUPANT[N] w200, FIND_A_DEAD_GUY[N]
- worker fighter indie resident [50354] | - | - | T3 | inh: addon- get rid of intruders, addon- lockup and sleep at night | L: AUTO_LABOURING_MINES[N] w90, AUTO_LABOURING_MINES_PRETEND[N] w50, MAN_A_TURRET[U] w90, PROTECT_ALLIES[U] w110, STAY_IN_HOME[N] w40, JOB_MEDIC[U], FIND_BED_AND_PUT_IN[N] w110, FIND_AND_RESCUE_IF_THERES_BEDS[N], INVESTIGATE_ALARMS_ALLIES_ONLY[U] w10
- working mines and farms [42198] | - | - | T14 | inh: addon- night shifts | L: AUTO_LABOURING_MINES_PRETEND[N] w50, PROTECT_OWN_SQUAD[U] w100, AUTO_LABOURING_MINES[N] w100, STAY_IN_HOME[N] w25, PATROL_TOWN[F] w10

### Patrol, raid, occupy, escape, bodyguard, contract, retreat, campaign phases (73)

- _attack all [42197] | - | - | T0 | L: ATTACK_ENEMIES_AND_NEUTRALS[U]
- Assault and kidnap [2670] | - | - | T0 | L: ATTACK_ENEMIES[U], MAKE_ANNOUNCEMENT_FAST[N] ; S: ATTACK_ENEMIES[U], FINAL_KIDNAPPER_CAGE_JOB[U] w200, FOLLOW_SQUADLEADER[N] ; S2: ATTACK_ENEMIES[U], FINAL_KIDNAPPER_CAGE_JOB[U] w200, FOLLOW_SQUADLEADER[N]
- Assault target squad [2957] | SIG_DEFEAT_SQUAD | TRAVEL_TARGET | T0 | L: DEFEAT_SQUAD[U] ; S: FOLLOW_SQUADLEADER[N], DEFEAT_SQUAD[U] ; S2: FOLLOW_SQUADLEADER[N], DEFEAT_SQUAD[U]
- Assault target squad (agg) [2666] | SIG_DEFEAT_SQUAD | TRAVEL_TARGET | T0 | L: ATTACK_ENEMIES[U], DEFEAT_SQUAD[U] ; S: ATTACK_ENEMIES[U], FOLLOW_SQUADLEADER[N], DEFEAT_SQUAD[U] ; S2: ATTACK_ENEMIES[U], FOLLOW_SQUADLEADER[N], DEFEAT_SQUAD[U]
- Assault Town and loot food [1532480] | WAR_ASSAULT_TOWN | TRAVEL_TARGET | T0 | L: ATTACK_ENEMIES[U] w50, PROTECT_ALLIES[U] w20, RUN_AROUND_TOWN_LOOKING_FOR_PEOPLE[N] w10, ASSAULT_FORTIFICATIONS_PREFER_GATES[U] w150, LIBERATE_ALL_THE_PRISONERS[N] w110, LOOT_FOOD_AND_STUFF[U]
- base- travel to target [14546] | - | TRAVEL_TARGET | T0 | L: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], JOB_MEDIC[U], TRAVEL_TO_TARGET_PACKAGE[N] ; S: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], JOB_MEDIC[U]
- base- travel to target town (slow) [14545] | - | TRAVEL_TARGET_FAST | T0 | L: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], JOB_MEDIC[U], TRAVEL_TO_TARGET_TOWN[N] ; S: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], JOB_MEDIC[U]
- Bodyguard [5090] | SIG_BODYGUARD | TRAVEL_TARGET_FAST | T0 | L: BODYGUARD[U], FOLLOW_PLAYER_ORDER[N], PROTECT_OWN_SQUAD[U], JOB_MEDIC[U], NOT_BE_UNARMED[N], ATTACK_ENEMIES[U]
- Bodyguard Black Dog [56625] | SIG_BODYGUARD | TRAVEL_TARGET | T0 | L: BODYGUARD[U], FOLLOW_PLAYER_ORDER[N], PROTECT_OWN_SQUAD[U], JOB_MEDIC[U], NOT_BE_UNARMED[N], ATTACK_ENEMIES[U]
- Bodyguard crab raider [63685] | SIG_BODYGUARD | TRAVEL_TARGET_FAST | T0 | L: BODYGUARD[U], FOLLOW_PLAYER_ORDER[N], PROTECT_OWN_SQUAD[U], JOB_MEDIC[U], NOT_BE_UNARMED[N], ATTACK_ENEMIES[U]
- Bodyguard skeleton bandit [63687] | SIG_BODYGUARD | TRAVEL_TARGET_FAST | T0 | L: BODYGUARD[U], FOLLOW_PLAYER_ORDER[N], PROTECT_OWN_SQUAD[U], JOB_MEDIC[U], NOT_BE_UNARMED[N], ATTACK_ENEMIES[U]
- Bodyguard skin bandit [63686] | SIG_BODYGUARD | TRAVEL_TARGET_FAST | T0 | L: BODYGUARD[U], FOLLOW_PLAYER_ORDER[N], PROTECT_OWN_SQUAD[U], JOB_MEDIC[U], NOT_BE_UNARMED[N], ATTACK_ENEMIES[U]
- Bodyguard tech hunter [64664] | SIG_BODYGUARD | TRAVEL_TARGET_FAST | T0 | L: BODYGUARD[U], FOLLOW_PLAYER_ORDER[N], PROTECT_OWN_SQUAD[U], JOB_MEDIC[U], NOT_BE_UNARMED[N], ATTACK_ENEMIES[U]
- campaign protect player base [99186] | SIG_DEFEND_PLAYER_TOWN_CAMPAIGN | TRAVEL_TARGET_FAST | T0 | L: JOB_MEDIC[U], ATTACK_ENEMIES[U], PROTECT_ALLIES[U], TRAVEL_TO_TARGET_TOWN_FAST[N] w200, PUT_DOWN_CARRIED_DUDE_IF_THEY_CAN_WALK[U], LOOT_THE_DEAD[N], PATROL_TOWN[N]
- campaign victory occupy town [97241] | SIG_OCCUPY_CONQUERED_TOWN | - | T0 | L: FIND_BED_AND_PUT_IN[N], JOB_MEDIC[N], ATTACK_ENEMIES[U], PROTECT_ALLIES[U], PATROL_TOWN[F], AQUIRE_FOOD_AT_HOMEBASE[N], SIT_AROUND[N] ; S: FIND_BED_AND_PUT_IN[N], FIND_AND_RESCUE_LEADER[N], JOB_MEDIC[N], PROTECT_OWN_SQUAD[N], ATTACK_ENEMIES[U], PROTECT_ALLIES[U], PATROL_TOWN[F] w10, STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N] w80, MAN_A_TURRET[U], JOB_MEDIC[U], FIND_CAGE_AND_PUT_IN[N] w150, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED[N]@1-9, AQUIRE_FOOD_AT_HOMEBASE[N], PICKUP_INTRUDERS_TOWN[N], TAKE_INTRUDER_OUTSIDE_TOWN[N] w130, SIT_AROUND[N] w90, LIBERATE_ALL_THE_PRISONERS[N], LOOT_THE_DEAD[N] ; SL: FOLLOW_SLAVEMASTER[N]
- captured NPC [CAPTURED_NPC] | - | GOHOME | T0 | L: SELF_PRESERVATION[U], NOT_BE_UNARMED[N], RUN_AWAY_HOMETOWN[U], ATTACK_ENEMIES[U] w20, GET_OUT_OF_CAGE_OPPORTUNISTIC[N]
- Casual Raid Retreat [passive] [62933] | SIG_RETREAT_CANNIBAL_RAID | GOHOME | T0 | clears existing jobs | L: PATROL_TOWN[N], PROTECT_OWN_SQUAD[U], JOB_MEDIC[N], RETREAT_HOMETOWN[N] ; S: PROTECT_OWN_SQUAD[U], PUT_DOWN_CARRIED_DUDE_IF_THEY_CAN_WALK[U], FIND_AND_RESCUE_LEADER[N], JOB_MEDIC[N], FOLLOW_SQUADLEADER[N], DEAD_GUYS_GO_IN_THE_POT[N] ; SL: FOLLOW_SLAVEMASTER[N]
- contract Merc outpost guard Blkdg [64141] | SIG_DEFEND_PLAYER_TOWN_TIMED | TRAVEL_TARGET_FAST | T0 | L: FOLLOW_PLAYER_ORDER[N] w20, JOB_MEDIC[U], NOT_BE_UNARMED[N], ATTACK_ENEMIES[U], PROTECT_ALLIES[U], TRAVEL_TO_TARGET_TOWN_FAST[N] w200, PUT_DOWN_CARRIED_DUDE_IF_THEY_CAN_WALK[U], LOOT_THE_DEAD[N], PATROL_TOWN[N]
- contract Mercenary outpost guard [5485] | SIG_DEFEND_PLAYER_TOWN_TIMED | TRAVEL_TARGET_FAST | T0 | L: FOLLOW_PLAYER_ORDER[N] w20, JOB_MEDIC[U], NOT_BE_UNARMED[N], ATTACK_ENEMIES[U], PROTECT_ALLIES[U], TRAVEL_TO_TARGET_TOWN_FAST[N] w200, PUT_DOWN_CARRIED_DUDE_IF_THEY_CAN_WALK[U], LOOT_THE_DEAD[N], PATROL_TOWN[N]
- Diplomat Mission [2664] | SIG_DIPLOMAT_MISSION | TRAVEL_TARGET | T0 | L: MAKE_ANNOUNCEMENT_FAST[N], PROTECT_OWN_SQUAD[U] ; S: FOLLOW_SQUADLEADER[N], PROTECT_OWN_SQUAD[U]
- Diplomat Mission (running) [2665] | SIG_DIPLOMAT_MISSION | TRAVEL_TARGET | T0 | L: MAKE_ANNOUNCEMENT_FAST[N], PROTECT_OWN_SQUAD[U] ; S: FOLLOW_SQUADLEADER[N], PROTECT_OWN_SQUAD[U]
- disband / refugee [16849] | SIG_REFUGEE_DISBAND | TRAVEL_TARGET_FAST | T4 | L: TRAVEL_TO_TARGET_PACKAGE[N], PROTECT_ALLIES[U], PATROL[N] w10, RUN_AWAY_HOMETOWN[U], PATROL_TOWN[N] w20
- errorcode bodyguard [64929] | SIG_BODYGUARD | TRAVEL_TARGET_FAST | T0 | L: BODYGUARD[U], FOLLOW_PLAYER_ORDER[N], ATTACK_ENEMIES[U]
- Escape prison and attack target [46158] | - | TRAVEL_TARGET | T0 | L: GET_OUT_OF_CAGE_ESCAPE[N], RUN_AWAY_HOMETOWN[U], ATTACK_ENEMIES[U]
- Escaping slave- base [40514] | - | TRAVEL_TARGET | T0 | L: NOT_BE_UNARMED[N], PROTECT_OWN_SQUAD[U], LOOT_THE_DEAD[N], TOTAL_ESCAPE[U], GET_OUT_OF_CAGE_ESCAPE[N]
- Escaping slave- purchase free thug [54793] | SIG_OUT_OF_DANGER | TRAVEL_TARGET_FAST | T0 | inh: Escaping slave- base | L: FOLLOW_PLAYER_ORDER[N]
- Escaping slave- purchase tough [54826] | SIG_OUT_OF_DANGER | TRAVEL_TARGET_FAST | T0 | inh: Escaping slave- base | L: FOLLOW_PLAYER_ORDER[N]
- Escaping slave- purchased free Shek [54922] | SIG_OUT_OF_DANGER | TRAVEL_TARGET_FAST | T0 | inh: Escaping slave- base | L: FOLLOW_PLAYER_ORDER[N]
- Escaping slave- purchased freedom [40506] | SIG_OUT_OF_DANGER | TRAVEL_TARGET_FAST | T0 | inh: Escaping slave- base | L: FOLLOW_PLAYER_ORDER[N]
- Escaping slave- run away solo [5402] | SIG_START_PATROL_RUNNING | TRAVEL_TARGET | T0 | inh: Escaping slave- base | L: PATROL[N] ; S: FOLLOW_SQUADLEADER[N], JOB_MEDIC[U]
- Escaping slave- work together [5427] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE | L: BODYGUARD[U]
- Escaping slave- work together BASE [1531899] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | L: NOT_BE_UNARMED[N], TOTAL_ESCAPE[U], GET_OUT_OF_CAGE_ESCAPE[N], FOLLOW_URGENT_ESCAPE[U] w200
- Escaping slave- work together civilian [14191] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE
- Escaping slave- work together esata [43119] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE | L: BODYGUARD[U]
- Escaping slave- work together Lu [62424] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE | L: BODYGUARD[U]
- Escaping slave- work together merc [17363] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE | L: BODYGUARD[U]
- Escaping slave- work together Moll [51115] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE | L: BODYGUARD[U]
- Escaping slave- work together ninja [56717] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE | L: BODYGUARD[U]
- Escaping slave- work together noble [18535] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE
- Escaping slave- work together priest [40677] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE
- Escaping slave- work together Ronin [18046] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE | L: BODYGUARD[U]
- Escaping slave- work together Shek [14891] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE | L: BODYGUARD[U]
- Escaping slave- work together skeleton [46135] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE | L: BODYGUARD[U]
- Escaping slave- work together thug [14268] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE
- Escaping slave- work together Vault [63419] | SIG_OUT_OF_DANGER | TRAVEL_TARGET | T0 | inh: Escaping slave- work together BASE | L: BODYGUARD[U]
- ex slave [5436] | - | GOHOME | T0 | L: RETREAT_HOMETOWN[N], PROTECT_ALLIES[U] ; S: FOLLOW_SQUADLEADER[N], PROTECT_ALLIES[U], FIND_AND_RESCUE_LEADER[N], RETREAT_HOMETOWN[N]
- Go home everybody [2668] | - | GOHOME | T3 | L: RETREAT_HOMETOWN[N], PROTECT_ALLIES[U] ; S: FOLLOW_SQUADLEADER[N], PROTECT_ALLIES[U], FIND_AND_RESCUE_LEADER[N], RETREAT_HOMETOWN[N] ; S2: FOLLOW_SQUADLEADER[N], PROTECT_ALLIES[U] ; SL: FOLLOW_SLAVEMASTER[N]
- hostile occupy town [96451] | SIG_OCCUPY_CONQUERED_TOWN | - | T36 | L: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], PATROL_TOWN[F], AQUIRE_FOOD_AT_HOMEBASE[N], SIT_AROUND[N] ; S: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], PATROL_TOWN[F] w10, STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N] w50, MAN_A_TURRET[U] w80, JOB_MEDIC[U], FIND_CAGE_AND_PUT_IN[N] w150, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED[N]@1-9, AQUIRE_FOOD_AT_HOMEBASE[N], PICKUP_INTRUDERS_TOWN[N], TAKE_INTRUDER_OUTSIDE_TOWN[N] w130, SIT_AROUND[N] w90, LIBERATE_ALL_THE_PRISONERS[N], LOOT_THE_DEAD[N]
- Leader flees while guards fight [2669] | - | GOHOME | T0 | L: RUN_AWAY_HOMETOWN[U], RUN_AWAY[U] ; S: ATTACK_ENEMIES[U] ; S2: ATTACK_ENEMIES[U]
- Look around? [62822] | SIG_BODYGUARD | TRAVEL_TARGET | T0 | L: PROTECT_ALLIES[U], RUN_AROUND_TOWN_LOOKING_FOR_PEOPLE[N]
- Loot food then run away [2667] | - | GOHOME | T0 | L: RUN_AWAY_HOMETOWN[U], LOOT_FOOD_AND_STUFF[U] ; S: RUN_AWAY_HOMETOWN[U], LOOT_FOOD_AND_STUFF[U] ; S2: PROTECT_ALLIES[U], DEFEAT_SQUAD[U], RUN_AWAY_HOMETOWN[U], LOOT_FOOD_AND_STUFF[U]
- Loot food then run away (non violent) [64228] | - | GOHOME | T0 | L: LOOT_FOOD_AND_STUFF[U], PROTECT_ALLIES[U], JOB_MEDIC[N], RETREAT_HOMETOWN[F] w10
- Military Assault Town [14544] | WAR_ASSAULT_TOWN | TRAVEL_TARGET | T0 | L: ATTACK_ENEMIES[U] w50, PROTECT_ALLIES[U] w20, RUN_AROUND_TOWN_LOOKING_FOR_PEOPLE[N] w10, ASSAULT_FORTIFICATIONS_PREFER_GATES[U] w150, LIBERATE_ALL_THE_PRISONERS[N]
- Military Assemble forces [14541] | WAR_GATHER_FORCES | TRAVEL_TARGET_FAST | T0 | L: TRAVEL_TO_TARGET_PACKAGE[N], PROTECT_ALLIES[U] ; S: FOLLOW_SQUADLEADER[N], PROTECT_ALLIES[U], JOB_MEDIC[U] ; SL: FOLLOW_SLAVEMASTER[N]
- Military Assemble leader [14548] | WAR_GATHER_FORCES | TRAVEL_TARGET | T0 | L: TRAVEL_TO_TARGET_PACKAGE[N], PROTECT_OWN_SQUAD[U], MAKE_ANNOUNCEMENT_FAST[N] ; S: BODYGUARD[U], FOLLOW_SQUADLEADER[N], JOB_MEDIC[U]
- Military Slave Raid [18922] | WAR_ASSAULT_TOWN | TRAVEL_TARGET | T0 | inh: addon- slave catching | L: ATTACK_ENEMIES[U] w75, PROTECT_ALLIES[U] w10, RUN_AROUND_TOWN_LOOKING_FOR_PEOPLE[N] w10, ASSAULT_FORTIFICATIONS_PREFER_GATES[U]
- Normal Raid Retreat [aggressive] copy [61007] | SIG_RETREAT_CANNIBAL_RAID | GOHOME | T0 | clears existing jobs; start/end time 0/24 | L: PATROL_TOWN[N], RUN_AWAY_HOMETOWN[U], FIND_CAGE_AND_PUT_IN[N], DEAD_GUYS_GO_IN_THE_POT[N], PROTECT_OWN_SQUAD[U] ; S: RUN_AWAY_HOMETOWN[U], FIND_CAGE_AND_PUT_IN[N], DEAD_GUYS_GO_IN_THE_POT[N], PATROL_TOWN[N], PROTECT_OWN_SQUAD[U], ATTACK_ENEMIES[U], JOB_MEDIC[N] ; SL: FOLLOW_SLAVEMASTER[N]
- Normal Raid Retreat [passive] [17917] | SIG_RETREAT_CANNIBAL_RAID | GOHOME | T0 | clears existing jobs | L: PATROL_TOWN[N], RUN_AWAY_HOMETOWN[U], PROTECT_OWN_SQUAD[U], JOB_MEDIC[N] ; S: RUN_AWAY_HOMETOWN[U], PATROL_TOWN[N], PROTECT_OWN_SQUAD[U], PUT_DOWN_CARRIED_DUDE_IF_THEY_CAN_WALK[U], FIND_AND_RESCUE_LEADER[N], JOB_MEDIC[N] ; SL: FOLLOW_SLAVEMASTER[N]
- passing town assault only [96563] | SIG_PASSING_BY_TOWN_ASSAULT | TRAVEL_TARGET_FAST | T4 | L: ASSAULT_FORTIFICATIONS_PREFER_GATES[U], ATTACK_ENEMIES[U], RUN_AROUND_TOWN_LOOKING_FOR_PEOPLE[N] w10, LIBERATE_ALL_THE_PRISONERS[N]
- passing town assault then occupy [59293] | SIG_PASSING_BY_TOWN_ASSAULT | TRAVEL_TARGET_FAST | T36 | leads to hostile occupy town | L: ASSAULT_FORTIFICATIONS_PREFER_GATES[U], ATTACK_ENEMIES[U], RUN_AROUND_TOWN_LOOKING_FOR_PEOPLE[N] w10
- patrol map (defensive only) [50852] | - | PATROL_SHORTRANGE | T4 | L: PATROL[N], JOB_MEDIC[U], PROTECT_ALLIES[U] ; S: FOLLOW_SQUADLEADER[N], PROTECT_ALLIES[U], JOB_MEDIC[U]
- Patrol map (short range) [2672] | SIG_START_PATROL | PATROL_SHORTRANGE | T93 | L: ATTACK_ENEMIES[U], PATROL[N], PROTECT_ALLIES[U], JOB_MEDIC[U] ; S: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], JOB_MEDIC[U] ; SL: FOLLOW_SLAVEMASTER[N], PROTECT_OWN_SQUAD[U], ATTACK_ENEMIES_OF_MY_SLAVEMASTER[U]
- Patrol map (short range) animal [48682] | SIG_START_PATROL | PATROL_SHORTRANGE | T2 | L: ATTACK_ENEMIES[U], PATROL[N], SLEEP_ON_FLOOR[N]@23-6 w200, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], PROTECT_OWN_SQUAD[U] ; S: ATTACK_ENEMIES[U], FOLLOW_SQUADLEADER[N], SLEEP_ON_FLOOR[N]@23-6 w200, PROTECT_OWN_SQUAD[U] ; SL: FOLLOW_SLAVEMASTER[N], PROTECT_OWN_SQUAD[U], ATTACK_ENEMIES_OF_MY_SLAVEMASTER[U]
- Patrol map (short range) antislave [1534423] | SIG_START_PATROL | PATROL_SHORTRANGE | T7 | L: ATTACK_ENEMIES[U], PATROL[N], PROTECT_ALLIES[U], JOB_MEDIC[U], LIBERATE_ALL_THE_PRISONERS[N] ; S: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], JOB_MEDIC[U], LIBERATE_ALL_THE_PRISONERS[N] ; SL: FOLLOW_SLAVEMASTER[N], PROTECT_OWN_SQUAD[U], ATTACK_ENEMIES_OF_MY_SLAVEMASTER[U]
- Patrol map (short range) LOOTING [5201] | SIG_START_PATROL | PATROL_SHORTRANGE | T31 | L: ATTACK_ENEMIES[U], PATROL[N], PROTECT_ALLIES[U], JOB_MEDIC[U], LOOT_THE_DEAD[N] ; S: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], JOB_MEDIC[U], LOOT_THE_DEAD[N]
- Patrol map (short range) running [49385] | SIG_START_PATROL_RUNNING | PATROL_SHORTRANGE | T3 | L: ATTACK_ENEMIES[U], PATROL[N], PROTECT_ALLIES[U], JOB_MEDIC[U] ; S: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], JOB_MEDIC[U] ; SL: FOLLOW_SLAVEMASTER[N], PROTECT_OWN_SQUAD[U], ATTACK_ENEMIES_OF_MY_SLAVEMASTER[U]
- Patrol map aggressive (short range) LOOTING [46047] | - | - | T13 | inh: Patrol map (short range) LOOTING | S: ATTACK_ENEMIES_AND_NEUTRALS[U]
- Patrol map reavers [65273] | SIG_START_PATROL | PATROL_SHORTRANGE | T3 | L: ATTACK_ENEMIES[U], PATROL[N], PROTECT_ALLIES[U], JOB_MEDIC[U], LOOT_THE_DEAD[N], ASSAULT_FORTIFICATIONS_PREFER_GATES[U], GATHER_SLAVES_FROM_CAGES[N] ; S: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], JOB_MEDIC[U], LOOT_THE_DEAD[N], CAPTURE_NEW_SLAVES[N], CARRY_WOUNDED_SLAVES[N] w10, PUT_DOWN_CARRIED_DUDE_IF_THEY_CAN_WALK[U], NEW_SLAVE_PROCESSING[N], SLAVE_WATCHING[N] w110, ASSAULT_FORTIFICATIONS_PREFER_GATES[U], DEAD_GUYS_GO_IN_THE_POT[N] ; SL: ATTACK_ENEMIES_OF_MY_SLAVEMASTER[U], FOLLOW_SLAVEMASTER[N]
- Patrol map: Aggressive (short range) [3949] | SIG_START_PATROL | PATROL_SHORTRANGE | T20 | L: PATROL[N], PROTECT_ALLIES[U], JOB_MEDIC[U], ATTACK_ENEMIES_AND_NEUTRALS[U], NOT_BE_UNARMED[N] ; S: PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], JOB_MEDIC[U], NOT_BE_UNARMED[N]
- Patrol map: Raiders [5504] | SIG_HANG_OUT_AT_BAR | TRAVEL_TARGET | T1 | inh: Patrol map: Aggressive (short range)
- patrol town 24hr [65865] | - | - | T7 | L: PATROL_TOWN[N], ATTACK_TROUBLE_MAKERS[U], JOB_MEDIC[N], TAKE_INTRUDER_OUTSIDE_TOWN[N] w130, PICKUP_INTRUDERS_TOWN[N] w50, PROTECT_ALLIES_STAY_IN_TOWN[U]
- patrol town 24hr + capture [97078] | - | - | T1 | L: PATROL_TOWN[N], FIND_CAGE_AND_PUT_IN[N] w150, PICKUP_INTRUDERS[N] w100, PROTECT_ALLIES[U] w150, TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], PICKUP_INTRUDERS_TOWN[N] w100, FINAL_KIDNAPPER_CAGE_JOB[U] w100, DEAD_GUYS_GO_IN_THE_POT[N] w200, KILL_A_RANDOM_CAGE_OCCUPANT[N] w200
- Retreat and refresh [RETREAT_AND_REFRESH] | SIG_SQUAD_NOT_INTACT | GOHOME | T0 | clears existing jobs | L: RETREAT_HOMETOWN[N], FIND_BED_AND_PUT_IN[N], JOB_MEDIC[N] ; S: FOLLOW_SQUADLEADER[N], FIND_BED_AND_PUT_IN[N], FIND_AND_RESCUE_LEADER[N], RETREAT_HOMETOWN[N], JOB_MEDIC[N], PROTECT_OWN_SQUAD[N] ; SL: FOLLOW_SLAVEMASTER[N]

### Wandering, slaving (14)

- addon- slave catching [5461] | - | - | T0 | L: CARRY_WOUNDED_SLAVES[N], CAPTURE_NEW_SLAVES[N] w125, PUT_LOOT_IN_STORAGE[N], FIND_CAGE_AND_PUT_IN[U] w50, DEAD_GUYS_GO_IN_THE_POT[N]
- addon- slave watching [54585] | - | - | T0 | L: SLAVE_WATCHING[N] w110
- addon- wandering slaver base [18916] | SIG_SLAVER_SHIP_TO_WORKCAMPS | TRAVEL_TARGET | T0 | L: PROTECT_ALLIES[U], JOB_MEDIC[U] ; S: PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], JOB_MEDIC[U], FIND_CAGE_AND_PUT_IN[N], CARRY_WOUNDED_SLAVES[N], PUT_DOWN_CARRIED_DUDE_IF_THEY_CAN_WALK[U], CAPTURE_NEW_SLAVES[N], PUT_LOOT_IN_STORAGE[N] w300, FIND_AND_RESCUE_LEADER[N], DEAD_GUYS_GO_IN_THE_POT[N] ; SL: FOLLOW_SLAVEMASTER[N] w50
- Holy Slaver grab all the local prisoners [49574] | SIG_GATHER_UP_ALL_LOCAL_PRISONERS_UNHOLY | - | T1 | L: GATHER_SLAVES_FROM_CAGES_IF_FEMALE_OR_BEAST[N] ; S: FOLLOW_SQUADLEADER[N] w50, GATHER_SLAVES_FROM_CAGES_IF_FEMALE_OR_BEAST[N] ; SL: FOLLOW_SLAVEMASTER[N]
- manhunters patrol [55017] | - | - | T6 | inh: addon- wandering slaver base | L: PATROL[N] ; S: FOLLOW_SQUADLEADER[N]
- noble procession [56044] | SIG_WANDERING_TOWN_TO_TOWN | TRAVEL_TARGET | T1 | L: WANDERING_TRADER[N]@0-280, SHOPPING[N]@8-20, PROTECT_OWN_SQUAD[U] ; S: BODYGUARD[U], FOLLOW_SQUADLEADER[N], JOB_MEDIC[U], SHOPPING[N]@8-20, PUT_DOWN_CARRIED_DUDE_IF_THEY_CAN_WALK[U], CARRY_WOUNDED_SLAVES[N], PROTECT_OWN_SQUAD[U], DEAD_GUYS_GO_IN_THE_POT[N] ; SL: FOLLOW_SLAVEMASTER[N]
- reaver slaves [65272] | - | - | T0 | L: ATTACK_ENEMIES_OF_MY_SLAVEMASTER[U], FOLLOW_SLAVEMASTER[N]
- Slaver deliver to nearest depot [63476] | SIG_SLAVER_SHIP_TO_ANYWHERE_CLOSE | TRAVEL_TARGET | T6 | inh: addon- wandering slaver base | L: GO_TO_SOMEWHERE_FOR_DELIVERING_SLAVES[N], GIVE_ALL_MY_SLAVES_TO[N] ; S: CAPTURE_NEW_SLAVES[N] ; SL: FOLLOW_SLAVEMASTER[N]
- Slaver deliver to work camp [3396] | SIG_SLAVER_SHIP_TO_WORKCAMPS | TRAVEL_TARGET | T10 | inh: addon- wandering slaver base | L: GO_TO_SOMEWHERE_FOR_DELIVERING_SLAVES[N], GIVE_ALL_MY_SLAVES_TO_IF_ITS_AN_IMPORT_TOWN[N], GATHER_SLAVES_FROM_CAGES_IF_ITS_AN_EXPORT_TOWN[N] ; S: CAPTURE_NEW_SLAVES[N], GATHER_SLAVES_FROM_CAGES_IF_ITS_AN_EXPORT_TOWN[N] ; SL: FOLLOW_SLAVEMASTER[N] w50
- Slaver grab all the local prisoners [3399] | SIG_GATHER_UP_ALL_LOCAL_PRISONERS | - | T0 | leads to Slaver OLD | L: GATHER_SLAVES_FROM_CAGES[N] ; S: FOLLOW_SQUADLEADER[N] w50, GATHER_SLAVES_FROM_CAGES[N] ; SL: FOLLOW_SLAVEMASTER[N]
- Slaver OLD [3401] | SIG_SLAVER_SHIP_TO_WORKCAMPS | TRAVEL_TARGET | T0 | L: PATROL[N] ; S: FOLLOW_SQUADLEADER[N] ; SL: FOLLOW_SLAVEMASTER[N]
- Slaver Storage Guard [5235] | - | GOHOME | T1 | L: STAND_AT_GUARD_NODE_HOMEBUILDING[N], PROTECT_OWN_SQUAD[U], TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], NOT_BE_UNARMED[N], SHOO_STRANGERS_OUT_OF_MY_BUILDING[N], PUT_LOOT_IN_STORAGE[N], SLAVE_WATCHING[N] w20, LOOT_THE_DEAD[N], FIND_CAGE_AND_PUT_IN[N] w200, CAPTURE_NEW_SLAVES[N], CARRY_WOUNDED_SLAVES[N], OPEN_UP_SHOP_DOORS[N]@8-22, LOCK_ALL_MY_DOORS_FROM_OUTSIDE[N]@23-7, DEAD_GUYS_GO_IN_THE_POT[N] ; SL: SLAVE_GET_IN_MY_MASTERS_CAGE[N], IDLE[F] w5
- Slaver Wandering from town to town [3389] | SIG_WANDERING_TOWN_TO_TOWN | TRAVEL_TARGET | T9 | inh: Wandering from town to town, addon- wandering slaver base
- Wandering from town to town [2675] | SIG_WANDERING_TOWN_TO_TOWN | TRAVEL_TARGET | T23 | L: WANDERING_TRADER[N]@0-280, PROTECT_ALLIES[U], JOB_MEDIC[U] ; S: PROTECT_ALLIES[U], BODYGUARD[U], FOLLOW_SQUADLEADER[N], JOB_MEDIC[U], PUT_DOWN_CARRIED_DUDE_IF_THEY_CAN_WALK[U], CARRY_WOUNDED_SLAVES[N], DEAD_GUYS_GO_IN_THE_POT[N] ; SL: FOLLOW_SLAVEMASTER[N]

### Cannibals, fog, hive, animals, creatures, robots (44)

- animal agressive patrol nocturnal [64909] | - | PATROL_SHORTRANGE | T1 | inh: addon- animal sleep nocturnal, animal patrol aggressive
- animal patrol aggressive [42157] | - | - | T29 | L: PATROL[N] w50, PROTECT_OWN_SQUAD[U] w200, ATTACK_ENEMIES_AND_NEUTRALS[U] w200 ; S: FOLLOW_SQUADLEADER[N] w100, ATTACK_ENEMIES_AND_NEUTRALS[U] w200, PROTECT_OWN_SQUAD[U] w200
- animal patrol neutral [42203] | - | - | T8 | L: PATROL[N], PROTECT_OWN_SQUAD[U], ATTACK_ENEMIES[U] ; S: FOLLOW_SQUADLEADER[N], PROTECT_OWN_SQUAD[U], ATTACK_ENEMIES[U]
- animal patrol neutral carnivorous [43888] | - | - | T0 | L: PATROL[N], PROTECT_OWN_SQUAD[U], ATTACK_ENEMIES[U], EAT_A_RANDOM_DEAD_BODY[N]
- animal patrol scary children [3941] | - | - | T0 | L: PATROL[N], PROTECT_OWN_SQUAD[U], ATTACK_ENEMIES[U] ; S: FOLLOW_SQUADLEADER[N], PROTECT_OWN_SQUAD[U] ; S2: FOLLOW_SQUADLEADER[N], ATTACK_ENEMIES_AND_NEUTRALS[U]
- animals in building, hostile [64905] | - | - | T6 | inh: addon- animal sleep at night | L: PROTECT_OWN_SQUAD[U], ATTACK_ENEMIES_AND_NEUTRALS[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N] w11
- Blood Hunter day [96238] | SIG_START_PATROL | - | T2 | inh: addon- animal sleep at night | L: PATROL[N]@0-50 w50, PROTECT_ALLIES[U], ATTACK_ENEMIES_AND_NEUTRALS[U], HUNTING_BLOODSMELL[N]@0-23 w4 ; S: PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], ATTACK_ENEMIES[U], EAT_A_RANDOM_DEAD_BODY[N]
- Blood Hunter nocturnal [5007] | SIG_START_PATROL | - | T2 | inh: addon- animal sleep nocturnal | L: PATROL[N]@0-50 w50, PROTECT_ALLIES[U], ATTACK_ENEMIES_AND_NEUTRALS[U], HUNTING_BLOODSMELL[N]@0-23 w4 ; S: PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], ATTACK_ENEMIES[U], EAT_A_RANDOM_DEAD_BODY[N]
- Cannibal patrol map (short range) [2674] | SIG_CANNIBAL_START_PATROL | PATROL_SHORTRANGE | T9 | clears existing jobs | L: ATTACK_ENEMIES[U], PATROL[N], PROTECT_ALLIES[U], FIND_CAGE_AND_PUT_IN[N] ; S: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], FINAL_KIDNAPPER_CAGE_JOB[U], FIND_CAGE_AND_PUT_IN[N] w200, ASSAULT_FORTIFICATIONS_PREFER_GATES[U]
- Cannibal raid assault town [18944] | WAR_ASSAULT_TOWN_CANNIBAL | TRAVEL_TARGET | T0 | L: ATTACK_ENEMIES[U], PROTECT_ALLIES[U], RUN_AROUND_TOWN_LOOKING_FOR_PEOPLE[N] w10, FINAL_KIDNAPPER_CAGE_JOB[U] w160, ASSAULT_FORTIFICATIONS_PREFER_GATES[U] w200
- Cannibal Raid Retreat [2663] | SIG_RETREAT_CANNIBAL_RAID | GOHOME | T8 | clears existing jobs | L: PATROL_TOWN[N] w2, FIND_CAGE_AND_PUT_IN[N], DEAD_GUYS_GO_IN_THE_POT[N], FINAL_KIDNAPPER_CAGE_JOB[U], TRAVEL_TO_TARGET_TOWN_FAST[N], JOB_MEDIC[N] w170 ; SL: FOLLOW_SLAVEMASTER[N]
- Cannibals at home [2677] | SIG_CANNIBALS_AT_HOME | GOHOME | T11 | clears existing jobs | L: PROTECT_ALLIES[U] w50, PATROL_TOWN[N] w10, FINAL_KIDNAPPER_CAGE_JOB[U] w150, ATTACK_ENEMIES_AND_NEUTRALS[U], JOB_MEDIC[U], DEAD_GUYS_GO_IN_THE_POT[N] w200, FIND_A_DEAD_GUY[N], KILL_A_RANDOM_CAGE_OCCUPANT[N], RELAX_IN_TOWN_PACKAGE[N] w50, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED[N]@23-7 w25, RETREAT_HOMETOWN[N], FIND_CAGE_AND_PUT_IN[U] w200
- Cannibals at home- lab [50606] | - | GOHOME | T1 | clears existing jobs | L: PROTECT_ALLIES[U] w50, FINAL_KIDNAPPER_CAGE_JOB[U] w150, ATTACK_ENEMIES_AND_NEUTRALS[U], JOB_MEDIC[U], DEAD_GUYS_GO_IN_THE_POT[N], FIND_A_DEAD_GUY[N], KILL_A_RANDOM_CAGE_OCCUPANT[N], GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED[N]@23-7 w40, STAY_IN_HOME[N] w40, RETREAT_HOMETOWN[N], FIND_CAGE_AND_PUT_IN[U] w200
- Cannibals at home- skinbandits [64491] | - | GOHOME | T3 | inh: Cannibals at home- skinbandits hidden | clears existing jobs | L: PATROL_TOWN[F] w10
- Cannibals at home- skinbandits hidden [1531903] | - | GOHOME | T2 | clears existing jobs | L: FINAL_KIDNAPPER_CAGE_JOB[U] w120, DEAD_GUYS_GO_IN_THE_POT[N], FIND_A_DEAD_GUY[N] w60, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED[N]@23-7 w40, STAY_IN_HOME[N] w40, RETREAT_HOMETOWN[N], ATTACK_ENEMIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING_INDOORS_ONLY[N], FIND_CAGE_AND_PUT_IN[U] w200, INVESTIGATE_ALARMS[U] w10
- Cannibals at home- skinbandits THRONE [66542] | - | GOHOME | T1 | clears existing jobs | L: PROTECT_ALLIES[U] w50, GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED[N]@23-7 w40, STAY_IN_HOME[N] w40, RETREAT_HOMETOWN[N], ATTACK_ENEMIES[U], PATROL_TOWN[F] w10, SIT_ON_THRONE[N] ; S: PROTECT_ALLIES[U], FINAL_KIDNAPPER_CAGE_JOB[U] w120, FIND_A_DEAD_GUY[N], DEAD_GUYS_GO_IN_THE_POT[N], KILL_A_RANDOM_CAGE_OCCUPANT[N], STAY_IN_HOME[N], PATROL_TOWN[F], ATTACK_ENEMIES[U], RETREAT_HOMETOWN[N], FIND_CAGE_AND_PUT_IN[U] w200
- Cannibals at home-wizard [50607] | - | GOHOME | T2 | clears existing jobs | L: KILL_A_RANDOM_CAGE_OCCUPANT[N], GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED[N]@23-7 w100, PROTECT_OWN_SQUAD[U], STAND_AT_SHOPKEEPER_NODE[N], RETREAT_HOMETOWN[N] ; S: BODYGUARD[U], NOT_BE_UNARMED[N], STAND_AT_GUARD_NODE_HOMEBUILDING[N], GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED[N]@1-4, JOB_MEDIC[U], RETREAT_HOMETOWN[N]
- Creature nest agressive [4015] | - | PATROL_SHORTRANGE | T7 | inh: addon- animal sleep at night | L: PATROL_TOWN[N], PROTECT_ALLIES[U], ATTACK_ENEMIES_AND_NEUTRALS[U]
- Creature nest agressive nocturnal -eat corpses [43980] | - | PATROL_SHORTRANGE | T3 | inh: addon- animal sleep nocturnal | L: ATTACK_ENEMIES_AND_NEUTRALS[U], PATROL[N] w10 ; S: PATROL_TOWN[N], PROTECT_ALLIES[U], SELF_PRESERVATION[U], ATTACK_ENEMIES_AND_NEUTRALS[U], EAT_A_RANDOM_DEAD_BODY[N], PATROL[N] w10
- Creature nest agressive-no sleep [4039] | - | PATROL_SHORTRANGE | T1 | L: PATROL_TOWN[N], PROTECT_ALLIES[U], ATTACK_ENEMIES_AND_NEUTRALS[U] ; S: PATROL_TOWN[N], PROTECT_ALLIES[U], SELF_PRESERVATION[U], ATTACK_ENEMIES_AND_NEUTRALS[U]
- farm animals [43936] | - | - | T2 | L: PATROL_TOWN[N], SELF_PRESERVATION[U], SLEEP_ON_FLOOR[N]
- fish resident [97898] | SIG_CANNIBALS_AT_HOME | GOHOME | T4 | clears existing jobs | L: JOB_MEDIC[U], RELAX_IN_TOWN_PACKAGE[N] w50, PATROL_TOWN[N] w10, PROTECT_ALLIES[U] w50, FIND_CAGE_AND_PUT_IN[N] w200, FINAL_KIDNAPPER_CAGE_JOB[U] w150, ATTACK_ENEMIES_AND_NEUTRALS[U], GET_OUT_OF_BED_IF_ITS_EMERGENCY[U], GO_HOME_AND_GO_TO_BED[N]@23-7 w25, RETREAT_HOMETOWN[N], EAT_A_RANDOM_CAGE_OCCUPANT_MEASURED_RATE[N] w150, FIND_CAGE_AND_PUT_DEADGUY_IN[N] w200
- fish resident lab [1532522] | SIG_CANNIBALS_AT_HOME | GOHOME | T1 | clears existing jobs | L: STAND_AT_SHOPKEEPER_NODE[N], EAT_A_RANDOM_CAGE_OCCUPANT_MEASURED_RATE[N], ATTACK_ENEMIES_AND_NEUTRALS[U], PROTECT_ALLIES[U] ; S: FINAL_KIDNAPPER_CAGE_JOB[U] w150, ATTACK_ENEMIES_AND_NEUTRALS[U], PROTECT_ALLIES[U], EAT_A_RANDOM_CAGE_OCCUPANT_MEASURED_RATE[N] w100, FIND_CAGE_AND_PUT_DEADGUY_IN[N] w200, PATROL_TOWN[F] w2, RELAX_IN_TOWN_PACKAGE[N] w120, JOB_MEDIC[U], STAND_AT_GUARD_NODE_HOMEBUILDING_INDOORS_ONLY[N] w110
- fishman patrol aggressive [96358] | SIG_CANNIBAL_START_PATROL | - | T1 | L: PATROL[N] w50, PROTECT_OWN_SQUAD[U] w200, ATTACK_ENEMIES_AND_NEUTRALS[U] w200, ASSAULT_FORTIFICATIONS_PREFER_GATES[U] ; S: FOLLOW_SQUADLEADER[N] w100, ATTACK_ENEMIES_AND_NEUTRALS[U] w200, PROTECT_ALLIES[U], ASSAULT_FORTIFICATIONS_PREFER_GATES[U], FIND_CAGE_AND_PUT_IN[N], FINAL_KIDNAPPER_CAGE_JOB[U]
- fog prince [42041] | SIG_RETREAT_CANNIBAL_RAID | GOHOME | T1 | clears existing jobs | L: NOT_BE_UNARMED[N], PATROL[N], PROTECT_OWN_SQUAD[U], EAT_A_RANDOM_CAGE_OCCUPANT[N] ; S: NOT_BE_UNARMED[N], PROTECT_OWN_SQUAD[U], FOLLOW_SQUADLEADER[N], FOGMAN_WORSHIP_VICTIM[N] ; SL: FOLLOW_SLAVEMASTER[N]
- fog prince resident [44889] | SIG_HANG_OUT_AT_BAR | - | T1 | inh: fog wander kidnap  -base | L: RELAX_IN_TOWN_PACKAGE[F], EAT_A_RANDOM_CAGE_OCCUPANT[N] ; S: JOB_MEDIC[U], RELAX_IN_TOWN_PACKAGE[N], PATROL_TOWN[N] w25, FOGMAN_WORSHIP_VICTIM[N]
- fog resident [44897] | SIG_HANG_OUT_AT_BAR | - | T3 | inh: fog wander kidnap  -base | L: JOB_MEDIC[U], RELAX_IN_TOWN_PACKAGE[N], PATROL_TOWN[N] w25 ; S: JOB_MEDIC[U], RELAX_IN_TOWN_PACKAGE[N], PATROL_TOWN[N] w25, FOGMAN_WORSHIP_VICTIM[N]
- fog squad return home [55623] | SIG_RETREAT_CANNIBAL_RAID_TO_NEAREST_NEST | GOHOME | T2 | L: FIND_CAGE_AND_PUT_IN[N] w200, FOGMAN_WORSHIP_VICTIM[N], TRAVEL_TO_TARGET_TOWN_FAST[N], ATTACK_ENEMIES[U], RETREAT_HOMETOWN[N], FINAL_KIDNAPPER_CAGE_JOB[U] w150
- fog squad wandering [42039] | - | - | T2 | inh: fog wander kidnap  -base | L: PATROL[N] ; S: FOLLOW_SQUADLEADER[N] w50, FOGMAN_WORSHIP_VICTIM[N]
- fog tower [53087] | - | - | T1 | inh: fog wander kidnap  -base | L: EAT_A_RANDOM_CAGE_OCCUPANT[N] ; S: FOGMAN_WORSHIP_VICTIM[N], STAND_AT_GUARD_NODE_HOMEBUILDING[N] w11
- fog wander kidnap  -base [42038] | SIG_RETREAT_CANNIBAL_RAID | GOHOME | T0 | clears existing jobs | L: NOT_BE_UNARMED[N], PROTECT_ALLIES[U], ATTACK_ENEMIES_AND_NEUTRALS[U], FINAL_KIDNAPPER_CAGE_JOB[U] w150, FIND_CAGE_AND_PUT_IN[N] w200, ASSAULT_FORTIFICATIONS_PREFER_GATES[U] ; SL: FOLLOW_SLAVEMASTER[N]
- King feeding time [96079] | - | PATROL_SHORTRANGE | T1 | clears existing jobs | L: PATROL[N], PROTECT_OWN_SQUAD[U], EAT_A_RANDOM_CAGE_OCCUPANT[N] w200
- megabeast nest [50989] | - | - | T2 | inh: addon- animal sleep at night | L: PROTECT_ALLIES[U], ATTACK_ENEMIES_AND_NEUTRALS[U], STAND_AT_GUARD_NODE_HOMEBUILDING[N] w10
- robot ambush [95513] | - | TRAVEL_TARGET_FAST | T0 | L: INVESTIGATE_ALARMS[U] w10, SELF_PRESERVATION[U], PROTECT_ALLIES[U], ATTACK_ENEMIES_AND_NEUTRALS[U]
- robot ambush -guard posts [95532] | - | TRAVEL_TARGET_FAST | T1 | L: INVESTIGATE_ALARMS[U] w10, SELF_PRESERVATION[U], PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING_INDOORS_ONLY[N], ATTACK_ENEMIES_AND_NEUTRALS[U]
- robot ambush hidden indoors [95533] | - | TRAVEL_TARGET_FAST | T2 | inh: addon- get rid of intruders | L: INVESTIGATE_ALARMS[U] w10, SELF_PRESERVATION[U], PROTECT_ALLIES[U], STAND_AT_GUARD_NODE_HOMEBUILDING_INDOORS_ONLY[N] w1, ATTACK_ENEMIES_AND_NEUTRALS[U]
- robot building guards [48677] | - | - | T9 | L: TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U], STAND_AT_GUARD_NODE_HOMEBUILDING_INDOORS_ONLY[N]
- robot building guards w/turrets [1532817] | - | - | T1 | L: TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME[U] w20, STAND_AT_GUARD_NODE_HOMEBUILDING_INDOORS_ONLY[N] w10, MAN_A_TURRET_ON_BUILDING[U]
- robot static aggressive [47957] | - | - | T4 | L: ATTACK_ENEMIES_AND_NEUTRALS[U]
- South drone sacrifice [96080] | SIG_RETREAT_CANNIBAL_RAID_TO_NEAREST_NEST | GOHOME | T6 | inh: addon- night shifts | L: FINAL_KIDNAPPER_CAGE_JOB[U], FIND_CAGE_AND_PUT_IN[N] w200, FOGMAN_WORSHIP_VICTIM[N], TRAVEL_TO_TARGET_TOWN_FAST[N], ATTACK_ENEMIES[U], RETREAT_HOMETOWN[N], PROTECT_ALLIES[U], JOB_MEDIC[U], STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE[N] ; S: FINAL_KIDNAPPER_CAGE_JOB[U], FIND_CAGE_AND_PUT_IN[N] w200, FOGMAN_WORSHIP_VICTIM[N], TRAVEL_TO_TARGET_TOWN_FAST[N], ATTACK_ENEMIES[U], RETREAT_HOMETOWN[N], PROTECT_ALLIES[U], JOB_MEDIC[U], PATROL_TOWN[N]
- South drone sacrifice farmer [96138] | SIG_RETREAT_CANNIBAL_RAID_TO_NEAREST_NEST | GOHOME | T0 | inh: addon- night shifts | L: FINAL_KIDNAPPER_CAGE_JOB[U], FIND_CAGE_AND_PUT_IN[N] w200, FOGMAN_WORSHIP_VICTIM[N], TRAVEL_TO_TARGET_TOWN_FAST[N], ATTACK_ENEMIES[U], RETREAT_HOMETOWN[N], PROTECT_ALLIES[U], JOB_MEDIC[U] ; S: FINAL_KIDNAPPER_CAGE_JOB[U], FIND_CAGE_AND_PUT_IN[N] w200, FOGMAN_WORSHIP_VICTIM[N], TRAVEL_TO_TARGET_TOWN_FAST[N], ATTACK_ENEMIES[U], RETREAT_HOMETOWN[N], PROTECT_ALLIES[U], JOB_MEDIC[U], AUTO_LABOURING_MINES[N], AUTO_LABOURING_MINES_PRETEND[N]
- South drone throne room [96081] | SIG_RETREAT_CANNIBAL_RAID_TO_NEAREST_NEST | GOHOME | T1 | inh: addon- night shifts | L: SIT_ON_THRONE[N] w200, STAND_AT_GUARD_NODE_HOMEBUILDING[N] w2, PROTECT_OWN_SQUAD[U] ; S: FINAL_KIDNAPPER_CAGE_JOB[U], FIND_CAGE_AND_PUT_IN[N] w200, FOGMAN_WORSHIP_VICTIM[N], TRAVEL_TO_TARGET_TOWN_FAST[N], ATTACK_ENEMIES[U], RETREAT_HOMETOWN[N], PROTECT_ALLIES[U], JOB_MEDIC[U], BODYGUARD[U] w10, STAND_AT_GUARD_NODE_HOMEBUILDING[N] w10
- wander nests eat prisoners [42036] | - | - | T0 | inh: Cannibal patrol map (short range) | L: EAT_A_RANDOM_CAGE_OCCUPANT[N]
- wolf patrol aggressive day (no smell) [96239] | SIG_START_PATROL | - | T1 | inh: addon- animal sleep at night | L: PATROL[N]@0-50 w50, PROTECT_ALLIES[U], ATTACK_ENEMIES_AND_NEUTRALS[U] ; S: PROTECT_ALLIES[U], FOLLOW_SQUADLEADER[N], ATTACK_ENEMIES[U], EAT_A_RANDOM_DEAD_BODY[N]

### Empty records (8)

- A [3011] | - | - | T0
- AI_PACKAGE [14549] | - | - | T0
- AI_PACKAGE [1535069] | - | - | T0
- AI_PACKAGE [49580] | - | - | T0 | inh: addon- wandering slaver base
- AI_PACKAGE [54543] | - | - | T0 | inh: Guard town
- AI_PACKAGE [96077] | - | - | T0 | inh: Guard building, capture and loot
- AI_PACKAGE [96152] | - | - | T0
- nthnthnth [96450] | - | - | T0

## 5. Who carries which packages

Role is the `NPC class` of the first character in the template's leader, squad, choose-from list or second squad list ("ANIMAL" when the template lists animals; "unknown" when it lists no characters). Numbers are package refs (templates).

| role | templates | most common packages (refs) |
|---|---|---|
| BANDIT | 184 | hostile occupy town 28; passing town assault then occupy 28; Patrol map (short range) 22; Patrol map (short range) LOOTING 17; Patrol map: Aggressive (short range) 15; Guard building, capture and loot 13; Cannibals at home 11; Cannibal patrol map (short range) 9; Patrol map aggressive (short range) LOOTING 9 |
| MILITARY | 182 | Patrol map (short range) 52; Guard building, residents 10; Guard town 9; hang out in a bar 8; Gate guard -no turrets 8; Gate guard  -no turrets -arrests 8; hostile occupy town 7; passing town assault then occupy 7; Storage Guard 7 |
| ADVENTURER | 123 | hang out in a bar 57; Patrol map (short range) 10; Wandering from town to town 9; Patrol map (short range) antislave 7; Patrol map (short range) LOOTING 6; Guard building, residents 4; At home nest -human 2; wander town as a squad 2; building resident, workers2 and guards1 2 |
| TRADER | 96 | Shop 52; Shop-24hr 34; Wandering from town to town 7; hang out in a bar 7; worker fighter indie resident 1; building resident, workers2 and guards1 1 |
| CIVILIAN | 91 | Civilian 15; working mines and farms 13; hang out in a bar 12; Shop 10; Guard building, residents 6; Shop-24hr 4; Patrol map (short range) 3; building resident, workers2 and guards1 3; Goat Herder 2 |
| ANIMAL | 86 | animal patrol aggressive 29; animal patrol neutral 8; Creature nest agressive 7; animals in building, hostile 6; robot static aggressive 4; robot building guards 4; Creature nest agressive nocturnal -eat corpses 3; Patrol map (short range) animal 2; Blood Hunter nocturnal 2 |
| unknown | 68 | Wandering from town to town 1; hang out in a bar 1; Patrol map (short range) 1; Civilian 1; police station patrol 1 |
| DIPLOMAT | 52 | noble house 20; hang out in a bar 9; Guard building, residents 7; throne room / king 5; Patrol map (short range) 2; Shop-24hr 2; building resident, workers2 and guards1 2; throne room king and attendant 2; wander town as a squad 1 |
| SLAVER | 36 | Slaver deliver to work camp 8; Slaver Wandering from town to town 8; hang out in a bar with slave gathering 7; manhunters patrol 6; Slaver deliver to nearest depot 6; Cage Warden 4; slave worker day guard 3; Guard building, residents 2; Shop 2 |
| NONE | 17 | hang out in a bar 6; Civilian 2; Wandering from town to town 2; Storage Guard 1; Patrol map (short range) LOOTING 1; Patrol map (short range) 1; throne room / king 24hr nosleep 1 |
| SLAVE | 14 | Slave only squad 6; Patrol map (short range) LOOTING 3 |
| LAW_ENFORCEMENT | 10 | police station patrol 3; empire police station 2; hang out in a bar 2; Police Station 2; police patrols 1 |

Faction view. A template belongs to the faction in its own `faction` field; when that is empty, to the factions whose lists name it (squads, squad default, residents, bar squads, roaming squads, default resident)
or to the faction that owns a town listing it (residents, bar squads, roaming squads, default resident). By all those links 223 templates are reached by more than one faction and 104 by none.
Selected factions, most common packages first (count of templates). Second column: templates (templates with a package).

| faction | templates (with packages) | packages |
|---|---|---|
| United Cities | 86 (75) | Patrol map (short range) 14; noble house 12; Shop-24hr 7; Shop 6; Civilian 5; Gate guard -no turrets 3; hang out in a bar 3 |
| The Holy Nation | 72 (61) | Patrol map (short range) 14; Shop 10; throne room / king 4; hang out in a bar 4; Storage Guard 4; Gate guard  -no turrets -arrests 3; Shop-24hr 2 |
| Shek Kingdom | 45 (39) | Patrol map (short range) 11; hang out in a bar 6; Shop 4; Guard building, residents 4; Civilian 3; guard town - lawful arrests 3; Shop-24hr 3 |
| Traders Guild | 30 (28) | noble house 8; Shop 7; hang out in a bar 3; Wandering from town to town 2; Patrol map (short range) 2; Guard military patrol base 2; throne room king and attendant 2 |
| Free Traders | 21 (18) | Shop 7; Shop-24hr 3; hang out in a bar 2; Wandering from town to town 1; Gate guard  -no turrets -arrests 1; farm shop 1; building resident, workers2 and guards1 1 |
| Slave Traders | 32 (27) | Slaver deliver to work camp 9; Slaver Wandering from town to town 9; hang out in a bar with slave gathering 7; Cage Warden 4; slave worker day guard 3; Shop-24hr 3; hang out in a bar 2 |
| Mercenary Guild | 10 (9) | hang out in a bar 4; Go home everybody 3; Guard building, residents 2; Wandering from town to town 1; At home nest -human 1; Squatters 1; Shop 1 |
| Police | 3 (3) | police station patrol 3 |
| Tech Hunters | 46 (37) | Shop 14; hang out in a bar 11; Shop-24hr 4; Wandering from town to town 3; Squatters 3; Patrol map (short range) 1; Gate guard  -no turrets -arrests 1 |
| Anti-Slavers | 26 (22) | Patrol map (short range) antislave 7; Guard building, residents 4; hang out in a bar 2; Shop-24hr 2; patrol town 24hr 2; Civilian 2; Gate guard  -no turrets -arrests 1 |
| Bounty Hunters | 5 (5) | hang out in a bar 3; Wandering from town to town 1; At home nest -human 1; Patrol map (short range) LOOTING 1 |
| Cannibal Hunters | 6 (6) | At home nest -human 1; hang out in a bar 1; Wandering from town to town 1; Guard military patrol base 1; Patrol map (short range) 1; Gate guard -no turrets 1; building resident, workers2 and guards1 1 |
| Nomads | 7 (7) | building resident, workers2 and guards1 3; Goat Herder 2; Goat Herder camp 1; Wandering from town to town 1; hang out in a bar 1 |
| Drifters | 34 (34) | hang out in a bar 29; Patrol map (short range) 1; Shop-24hr 1; wander town as a squad 1; Patrol map (short range) LOOTING 1; Patrol map aggressive (short range) LOOTING 1; Wandering from town to town 1 |
| Flotsam Ninjas | 30 (25) | hang out in a bar 7; Shop 3; Civilian 3; Guard building, residents 3; Shop-24hr 3; Patrol map (short range) 2; working mines and farms 1 |
| Deadcat | 32 (24) | Shop 9; Civilian 3; hang out in a bar 3; Shop-24hr 2; worker fighter indie resident 2; Gate guard -no turrets 1; Patrol map (short range) 1 |
| Swampers | 14 (14) | Shop 9; Civilian 1; worker fighter indie resident 1; hang out in a bar 1; Shop-24hr 1; Gate guard -no turrets 1 |
| Empire Peasants | 40 (34) | Shop 6; Shop-24hr 6; hang out in a bar 3; Civilian 3; Squatters 3; homeless town vagrants- protect squad 2; working mines and farms 2 |
| Kral's Chosen | 26 (22) | Patrol map (short range) 5; Shop 3; hang out in a bar 3; Guard building, residents 2; Shop-24hr 2; guard town - lawful arrests 1; building resident, workers2 and guards1 1 |
| Shinobi Thieves | 8 (8) | hang out in a bar 3; Guard building, residents 3; Guard building 24hr service w/patrol 1; Wandering from town to town 1; Guard building 24hr service 1 |
| Dust Bandits | 5 (5) | Patrol map (short range) LOOTING 3; hostile occupy town 3; passing town assault then occupy 3; Patrol map: Aggressive (short range) 1; At home nest -human 1; disband / refugee 1; Guard building, capture and loot 1 |
| Starving Bandits | 5 (5) | Patrol map (short range) LOOTING 3; hostile occupy town 3; passing town assault then occupy 3; Patrol map: Raiders 1; Patrol map aggressive (short range) LOOTING 1 |
| Outlaw | 8 (6) | Slave only squad 4; Patrol map (short range) LOOTING 1; hang out in a bar 1 |
| Rebel Farmers | 11 (11) | Patrol map aggressive (short range) LOOTING 5; hostile occupy town 4; passing town assault then occupy 4; At home nest -human 1; throne room / king 1; building resident, workers2 and guards1 1; Guard town small-time no shifts 1 |
| Black Dragon Ninjas | 2 (2) | Patrol map: Aggressive (short range) 1; At home nest -human 1; disband / refugee 1; hostile occupy town 1; passing town assault then occupy 1; Guard building, capture and loot 1 |
| White Eyebrow Clan | 2 (2) | Patrol map: Aggressive (short range) 2; At home nest -human 2; disband / refugee 2 |
| Skeleton Legion | 7 (7) | Patrol map: Aggressive (short range) 6; hostile occupy town 3; passing town assault then occupy 3; robot building guards w/turrets 1 |
| Skeleton Bandits | 6 (4) | Patrol map (short range) 2; throne room / king 1; Guard building, residents 1; building resident, workers2 and guards1 1; hostile occupy town 1; passing town assault then occupy 1; Guard building, capture and loot 1 |
| Reavers | 23 (18) | Guard building, capture and loot 10; Patrol map reavers 3; Gate guard  -no turrets -arrests 1; throne room / king reavers 1; Squatters 1; patrol town 24hr 1; Cage Warden 1 |
| Manhunters | 7 (6) | manhunters patrol 4; Slaver deliver to nearest depot 4; Guard town 1; Guard building, capture and loot 1 |
| Slave Hunters | 2 (2) | manhunters patrol 2; Slaver deliver to nearest depot 2 |
| Cannibals | 16 (13) | Cannibals at home 10; Cannibal Raid Retreat 5; Cannibal patrol map (short range) 5; Cannibals at home-wizard 2; Cannibals at home- lab 1; Patrol map (short range) 1 |
| Fogmen | 12 (10) | fog resident 3; fog squad wandering 2; fog squad return home 2; Cannibal Raid Retreat 1; Cannibals at home 1; Cannibal patrol map (short range) 1; fog prince 1 |
| Skin Bandits | 6 (6) | Cannibals at home- skinbandits 3; Cannibal patrol map (short range) 2; Cannibal Raid Retreat 2; Cannibals at home- skinbandits hidden 2; Cannibals at home- skinbandits THRONE 1 |
| Crab Raiders | 23 (21) | Patrol map (short range) 9; hostile occupy town 3; passing town assault then occupy 3; farm shop 2; building resident, workers2 and guards1 2; throne room / king 1; Guard building, residents 1 |
| Southern Hive | 21 (19) | Patrol map (short range) 6; South drone sacrifice 6; hostile occupy town 6; passing town assault then occupy 6; robot building guards 3; working mines and farms 2; Guard town 2 |
| Western Hive | 15 (15) | working mines and farms 4; Wandering from town to town 3; hang out in a bar 3; Patrol map (short range) LOOTING 3; Shop-24hr 2; throne room queen western 1; Patrol map (short range) 1 |
| Wolves | 7 (7) | Creature nest agressive nocturnal -eat corpses 2; Blood Hunter nocturnal 2; Blood Hunter day 2; wolf patrol aggressive day (no smell) 1; passing town assault only 1 |
| Skimmers | 3 (3) | Creature nest agressive nocturnal -eat corpses 1; animal patrol aggressive 1; animal agressive patrol nocturnal 1 |
| Spiders | 10 (9) | animal patrol aggressive 4; animals in building, hostile 3; Creature nest agressive 1; bugmaster 1; passing town assault only 1 |
| Crabs | 10 (6) | Creature nest agressive 3; animal patrol aggressive 3 |
| Wildlife | 8 (8) | Patrol map (short range) animal 2; animal patrol aggressive 2; patrol map (defensive only) 2; animals in building, hostile 2 |
| Herbivore | 7 (7) | animal patrol neutral 6; Patrol map (short range) 1 |
| Old Machines | 16 (16) | animal patrol aggressive 7; robot static aggressive 4; Patrol map (short range) 1; Guard building 24hr service 1; robot ambush -guard posts 1; robot ambush hidden indoors 1; Patrol map: Aggressive (short range) 1 |

Package stacks on one template (package [priority], highest first), by number of templates:

- 21: Wandering from town to town [1] > hang out in a bar [0]
- 11: hostile occupy town [2] > passing town assault then occupy [1] > Patrol map (short range) LOOTING [0]
- 8: hostile occupy town [2] > passing town assault then occupy [1] > Patrol map aggressive (short range) LOOTING [0]
- 7: Slaver deliver to work camp [2] > Slaver Wandering from town to town [1] > hang out in a bar with slave gathering [0]
- 6: Cannibal Raid Retreat [2] > Cannibal patrol map (short range) [1] > Cannibals at home [0]
- 6: hostile occupy town [2] > passing town assault then occupy [1] > Patrol map (short range) [0]
- 6: Slaver deliver to nearest depot [1] > manhunters patrol [0]
- 5: hostile occupy town [3] > passing town assault then occupy [2] > South drone sacrifice [1] > Patrol map (short range) [0]
- 4: hostile occupy town [2] > passing town assault then occupy [1] > Patrol map: Aggressive (short range) [0]
- 3: hang out in a bar [1] > Go home everybody [0]
- 2: fog squad return home [1] > fog squad wandering [0]
- 2: passing town assault only [1] > Patrol map (short range) running [0]
- 2: disband / refugee [2] > Patrol map: Aggressive (short range) [1] > At home nest -human [0]
- 2: Cannibal Raid Retreat [2] > Cannibal patrol map (short range) [1] > Cannibals at home- skinbandits [0]

The `AI packages` refs also store val1: 100 on 61 refs (Shop 33, Shop-24hr 13, Patrol map (short range) 12, Guard building, residents 3), 0 on the rest; fcs.def gives no meaning for it.

Roaming (homeless) spawns: 74 BIOME_GROUP records list 653 templates with a weight (val0); by package set, share of the total weight 6463:

- 15.6 percent: Patrol map (short range)
- 12.9 percent: animal patrol aggressive
- 12.3 percent: Patrol map aggressive (short range) LOOTING + hostile occupy town + passing town assault then occupy
- 9.5 percent: Patrol map (short range) LOOTING
- 7.3 percent: Patrol map (short range) LOOTING + hostile occupy town + passing town assault then occupy
- 4.3 percent: Patrol map: Aggressive (short range)
- 3.8 percent: Wandering from town to town + hang out in a bar
- 3.4 percent: Blood Hunter nocturnal

Town lists (TOWN records, 346): `residents` on 274 towns (1197 refs), `bar squads` on 109 (481 refs; val0 number, val1 percent chance),
`roaming squads` on 50 towns (60 refs; fcs.def: "the roaming squads that actually leave town and do stuff, they are tied to the town population"), `default resident` on 99.
FACTION `roaming population` ("number of NPCs in roaming squads; adds this number to the max population count for every town to allow short-range roaming squads to appear around the towns"): 5 on 4 factions, 34 on 1 factions, 50 on 96 factions, 100 on 1 factions, 500 on 1 factions.
Squad flags that steer movement: `patrol approaches towns` True on 931 templates ("for randomly patrolling squads, whether they go for nearby towns, hostile or otherwise"); `roaming military` True on 67;
`force speed` (MoveSpeed WALK 0, JOG 1, RUN 2, GROUPED 3, NO_SPEED_CHANGE 4): 0 on 3, 1 on 4, 2 on 10, 3 on 846, 4 on 96 templates; `public day` True on 859, `public night` True on 51;
`blood smell mult` non-zero on 16 templates (1.0 on 4, 2.0 on 2, 3.0 on 1, 4.0 on 9 templates; wolves, beaks, leviathans).


## 5b. Campaign phases, unique squads, contracts

FACTION_CAMPAIGN (179): key ASSAULT_TOWN 159, DEFEND_TOWN 13, TRADER_VISIT 7; `is hostile` True on 146,
`target characters` True on 70, `territorial triggers` True on 69. `travel speed loaded` 0 on 8, 1 on 34, 2 on 4, 3 on 1, 4 on 132 campaigns and `travel speed unloaded` 0 on 8, 1 on 128, 2 on 37, 4 on 6 campaigns (MoveSpeed numbers); `num forces` from 2 to 80.
Each phase names a package: `pt1 AI leader` / `pt1 AI others` (gathering), `pt2 AI leader` / `pt2 AI others` (assault), `retreat AI ...`, `victory AI leader`; a campaign without its own value takes it from `inherits from`. Combinations (campaigns):

- 71 ASSAULT_TOWN: pt1 leader = Military Assemble leader; pt1 others = Military Assemble forces; pt2 leader = Military Assault Town; retreat leader = Retreat and refresh; victory leader = Retreat and refresh
- 30 ASSAULT_TOWN: pt1 leader = Military Assemble leader; pt1 others = Military Assemble forces; pt2 leader = Military Assault Town; retreat leader = Retreat and refresh; victory leader = campaign victory occupy town
- 14 ASSAULT_TOWN: pt1 leader = Military Assemble leader; pt1 others = Military Assemble forces; pt2 leader = Assault Town and loot food; retreat leader = Retreat and refresh; victory leader = Retreat and refresh
- 12 DEFEND_TOWN: pt1 leader = Military Assemble leader; pt1 others = Military Assemble forces; pt2 leader = campaign protect player base; pt2 others = campaign protect player base; retreat leader = Casual Raid Retreat [passive]; retreat others = Casual Raid Retreat [passive]
- 8 ASSAULT_TOWN: pt1 leader = Military Assemble leader; pt1 others = Military Assemble forces; pt2 leader = Cannibal raid assault town; retreat leader = Cannibal Raid Retreat; victory leader = Cannibal Raid Retreat
- 6 ASSAULT_TOWN: pt1 leader = Military Assemble leader; pt1 others = Military Assemble forces; pt2 leader = Military Assault Town; retreat leader = Normal Raid Retreat [passive]; victory leader = Cannibal Raid Retreat
- 6 TRADER_VISIT: pt1 leader = Military Assemble leader; pt1 others = Military Assemble forces; retreat leader = Casual Raid Retreat [passive]; victory leader = Casual Raid Retreat [passive]
- 4 ASSAULT_TOWN: pt1 leader = Military Assemble leader; pt1 others = Military Assemble forces; pt2 leader = Military Slave Raid; retreat leader = Cannibal Raid Retreat; victory leader = Slaver deliver to nearest depot
- 4 ASSAULT_TOWN: pt1 leader = Military Assemble leader; pt1 others = Military Assemble forces; pt2 leader = Loot food then run away (non violent); retreat leader = Normal Raid Retreat [passive]; victory leader = Loot food then run away (non violent)
- 1 ASSAULT_TOWN: pt1 leader = Military Assemble leader; pt1 others = Military Assemble forces; pt2 leader = Military Assault Town; retreat leader = Cannibal Raid Retreat; victory leader = Cannibal Raid Retreat
- 1 ASSAULT_TOWN: pt1 leader = Military Assemble leader; pt1 others = Military Assemble forces; pt2 leader = campaign protect player base; pt2 others = campaign protect player base; retreat leader = Casual Raid Retreat [passive]; retreat others = Casual Raid Retreat [passive]
- 22 campaigns have no phase package.

UNIQUE_SQUAD_TEMPLATE (2: "UNIQUE bandit test", "General Epson Army"): a `fallback AI package` ("Patrol map (short range)", "Go home everybody"), `persistent` True, `replacement time` 2 and 6 hours, `missions` (DIPLOMATIC_ASSAULTS).
SINGLE_DIPLOMATIC_ASSAULT (11): `AI packages`, `delivery AI package` (8: "Diplomat Mission", "Diplomat Mission (running)", "Assault target squad", "Assault target squad (agg)"),
`fallback AI package` (7: "Retreat and refresh" or "Go home everybody"), `is aggressive` True on 11, `repeat timer hours min/max` from 10 to 1000.

Contracts (dialogue lines with the `AI contract` ref: package plus hours in val0), 169 refs: "Bodyguard" for [1, 2, 3, 6, 10, 12, 24, 36, 48, 72] hours; "contract Mercenary outpost guard" [48, 96, 144, 192]; "Slave only squad" [12];
"Escaping slave- ..." packages [0, 1, 2, 4]. Dialogue-line refs that swap a package: `change AI` 190 refs
(Escaping slave- run away solo 168, Escape prison and attack target 12, Escaping slave- base 5, ex slave 2), `set AI package` 4 refs (Go home everybody 2, Assault target squad (agg) 1, Leader flees while guards fight 1),
`delivery AI package` 16 refs (Go home everybody 7, Retreat and refresh 4, Assault target squad (agg) 2, Assault and kidnap 1, Leader flees while guards fight 1, Loot food then run away 1).


## 6. Day and night in the data

No schedule record is in use (DAY_SCHEDULE is referenced by nothing, AI_SCHEDULE is empty). Time of day appears in four places.

1. Hour windows on package task lists. Windows other than "always" with the tasks they gate (list entries):

| window (from-to hour) | tasks |
|---|---|
| 0-0 | ATTACK_TROUBLE_MAKERS 10, PROTECT_OWN_SQUAD 2, PATROL_TOWN, FOLLOW_SQUADLEADER |
| 23-7 | GO_HOME_AND_GO_TO_BED 6, LOCK_ALL_MY_DOORS_FROM_OUTSIDE 2, LOCK_ALL_MY_DOORS |
| 23-6 | GO_HOME_AND_GO_TO_BED_SECURE 3, GO_HOME_AND_GO_TO_BED 2, SLEEP_ON_FLOOR 2, LOCK_ALL_MY_DOORS |
| 8-22 | SIT_ON_THRONE 6, OPEN_UP_SHOP_DOORS 2 |
| 8-20 | STAND_AT_GUARD_NODE_HOMEBUILDING 3, SHOPPING 2, OPEN_UP_SHOP_DOORS |
| 23-11 | STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE 3, GO_HOME_AND_GO_TO_BED 2, MAN_A_TURRET |
| 23-8 | GO_HOME_AND_GO_TO_BED 2, GO_HOME_AND_GO_TO_BED_SECURE 2, GET_OUT_OF_BED_IF_ITS_EMERGENCY |
| 11-23 | GO_HOME_AND_GO_TO_BED 3, STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE 2 |
| 12-22 | PATROL_TOWN 2, STAND_AT_GUARD_NODE_HOMETOWN_OUTSIDE, MAN_A_TURRET, GO_HOME_AND_GO_TO_BED |
| 20-8 | GO_HOME_AND_GO_TO_BED 3, LOCK_ALL_MY_DOORS |
| 5-22 | GATHER_SLAVES_FROM_CAGES, WORK_THE_SLAVES, AUTO_LABOURING_MINES, AUTO_LABOURING_MINES_PRETEND |
| 12-24 | STAY_IN_HOME 2, PATROL_TOWN 2 |
| 0-6 | LOCK_ALL_MY_DOORS 2, GO_HOME_AND_GO_TO_BED_SECURE |
| 0-50 | PATROL 3 |
| 24-12 | PATROL_TOWN 2, STAY_IN_HOME |
| 0-280 | WANDERING_TRADER 2 |
| 6-23 | OPEN_UP_SHOP_DOORS, SLEEP_ON_FLOOR |
| 21-8 | GO_HOME_AND_GO_TO_BED_SECURE 2 |
| 0-23 | HUNTING_BLOODSMELL 2 |
| 23-5 | GO_HOME_AND_GO_TO_BED 2 |
| 22-24 | LOCK_ALL_THE_CAGES 2 |
| 10-19 | GO_HOME_AND_GO_TO_BED 2 |
| 19-21 | LOCK_ALL_THE_CAGES 2 |
| 22-6 | LOCK_ALL_MY_DOORS, SLEEP_ON_FLOOR |
| 7-23 | STAND_AT_SHOPKEEPER_NODE, OPEN_UP_SHOP_DOORS |
| 1-9 | GO_HOME_AND_GO_TO_BED 2 |
| 22-10 | GO_HOME_AND_GO_TO_BED |
| 10-22 | GO_HOME_AND_GO_TO_BED |
| 6-24 | STAND_AT_SHOPKEEPER_NODE |
| 8-17 | SHOPPING |
| 22-5 | SLAVE_GET_IN_MY_MASTERS_CAGE |
| 21-7 | GO_HOME_AND_GO_TO_BED_SECURE |
| 7-20 | OPEN_UP_SHOP_DOORS |
| 1-4 | GO_HOME_AND_GO_TO_BED |
| 12-15 | PATROL_TOWN |
| 14-23 | STAY_IN_HOME |
| 8-23 | FOLLOW_SQUADLEADER |
| 6-22 | PATROL_TOWN |
| 8-19 | RELAX_IN_TOWN_PACKAGE |

Sleep entries by window (task, from-to hour, entries): GO_HOME_AND_GO_TO_BED 23-7 x6; GO_HOME_AND_GO_TO_BED_SECURE 23-6 x3; GO_HOME_AND_GO_TO_BED 11-23 x3; GO_HOME_AND_GO_TO_BED 20-8 x3; GO_HOME_AND_GO_TO_BED 23-8 x2; GO_HOME_AND_GO_TO_BED_SECURE 21-8 x2; GO_HOME_AND_GO_TO_BED 23-6 x2; GO_HOME_AND_GO_TO_BED 23-5 x2; GO_HOME_AND_GO_TO_BED 10-19 x2; SLEEP_ON_FLOOR 23-6 x2; GO_HOME_AND_GO_TO_BED 23-11 x2; GO_HOME_AND_GO_TO_BED_SECURE 23-8 x2; GO_HOME_AND_GO_TO_BED 1-9 x2; GO_HOME_AND_GO_TO_BED 22-10 x1; GO_HOME_AND_GO_TO_BED 10-22 x1; GO_HOME_AND_GO_TO_BED_SECURE 0-6 x1; GO_HOME_AND_GO_TO_BED_SECURE 21-7 x1; SLEEP_ON_FLOOR 22-6 x1; GO_HOME_AND_GO_TO_BED 1-4 x1; SLEEP_ON_FLOOR 6-23 x1; SLEEP_ON_FLOOR 0-24 x1; GO_HOME_AND_GO_TO_BED 12-22 x1.

Shift patterns by package name (as stored):
- "Guard town shifts -base": leader guard post 8-20 and bed 20-8; squad half 1: post outside 12-22, patrol 12-22, turrets 12-22, bed 23-11; half 2: patrol 12-22 (w80), bed 12-22, post outside 23-11 (w20), turrets 23-11.
- "addon- night shifts": leader bed 23-8; squad bed 22-10; second half bed 10-22. "addon bedtime at night (unsecure)": bed 23-8. "addon- lockup and sleep at night": doors locked 22-6, secure bed 21-7, shop doors open 7-20.
- "Shop": shopkeeper node 6-24 (w80), doors locked 0-6, shop doors open 6-23, secure bed 23-6. "Shop catun": 7-23 / locked 23-7 / bed 23-6. "Civilian": doors locked 20-8, open 8-20, secure bed 21-8, squad shopping 8-17.
- "empire police station": squad stays home 12-24 and patrols 24-12, second half the reverse. "Guard military patrol base": leader post 8-20, bed 20-8; squad post outside 11-23; second half bed 11-23 and post outside 23-11.
- "throne room / king": throne 8-22 (w200). "slave worker day guard": gather slaves 5-22 (w100), work the slaves 5-22, bed 23-6 (w25); slaves labour 5-22 (w200 and w150), return to cage 22-5 (w50).
  "town thugs night patrol + day bar": relax 8-19 (w100). "Cage Warden": leader bed 23-5, lock cages 22-24; squad bed 10-19, lock cages 19-21. "Storage Guard": shop doors open 8-22, doors locked from outside 23-7.
- Animals: "addon- animal sleep at night" sleep on floor 22-6; "addon- animal sleep nocturnal" sleep 6-23 (w100); "Patrol map (short range) animal" sleep 23-6 (w200); "Blood Hunter ..." patrol 0-50 (w50) and smell hunting 0-23 (w4).

2. Squad flags `public day` and `public night` ("if the squad has a home building, sets it public or private"): see section 5.

3. CONSTANTS (one record): `sunrise` 5, `sunset` 23, `night darkness` 0.35, `days per year` 100, `max num attack slots` 1, `max squad size` 20, `max squads` 10, `max faction size` 30,
   `prison time` 1, `knockout time base` 20, `starvation time` 60, `bed hunger rate` 0.33.
4. Dialogue: DC_TARGET_LAST_SEEN_X_HOURS_AGO, DC_NUM_DIALOG_EVENT_REPEATS, `repetition limit` on dialogues and lines (hours), SINGLE_DIPLOMATIC_ASSAULT `repeat timer hours`.


## 7. Alarm, flee and help flags

### 7.1 Faction flags

fcs.def: `run away ratio of squad size` "if we have less than 70% of our men we flee" (0-1); `run away ratio relative to enemy` "2.0 means we need to outnumber our enemy 2 to 1, otherwise we flee; 0.5 means the enemy has to outnumber us 2 to 1".
Both are 0 on 92 of 103 factions. Non-zero (squad / enemy): Bloodraiders 0.3/0.2; Police 0.3/0.3; Starving Bandits 0.5/0.5; Cannibals 0.3/0.3; Dust Bandits 0.3/0.2; Outlaw 0.3/0.2; Fogmen 0.3/0.3; Vagrants 0.5/0.5; Grass Pirates 0.3/0.2; Yabuta Outlaws 0.3/0.2; Bar Thugs 0.5/0.5.

Other faction fields (factions not listed have the default):
- `heals strangers` True on 21 ("gives first aid to unconscious strangers/neutrals we find"): Anti-Slavers, Cannibal Hunters, Deadcat, Drifters, Empire Peasants, Fisher, Flotsam Ninjas, Free Traders, Medics Guild, Megacity, Mongrel, Nomads, Police, Shek Kingdom, Skeletons, Tech Hunters, The Holy Nation, Trade Ninjas, Traders Guild, United Cities, Western Hive.
- `anti slavery` True on 40 of 103 ("doesn't use or sell slaves and doesn't rat out escapees"): Ancient Ruins, Anti-Slavers, Bar Thugs, Berserkers, Black Desert Ninjas, Broken Ones, Cannibal Hunters, Crab Raiders, Deadcat, Drifters, Fisher, Flotsam Ninjas, Free Traders, Grass Pirates, Holy Nation Outlaws, Machinists, Medics Guild, Mercenary Guild, Mongrel, Nameless, Nomads, Old Machines, Outlaw, Rebel Farmers, Rebel Swordsmen, Rebirth Slaves, Red Sabres, Sand ninjas, Scavengers, Shek Kingdom, Shinobi Thieves, Skeletons, Slaves, Starving Bandits, Swamp Ninjas, Tech Hunters, The Gorrillo Bandits, Trade Ninjas, Vagrants, Western Hive.
- `not real` True on 30 ("actions against this faction won't be seen as crime or aggression"): Ancient Ruins, Bar Thugs, Broken Ones, Crabs, Crimper, Drifters, Fishmen, Floodland Ruins, Fogmen, Gorillos, Gutters, Herbivore, Land Bat, Megacity, No Faction, Old Machines, Raptors, Rebirth Slaves, Second Empire, Second Empire Exile, Skeleton Legion, Skimmers, Slaves, Spiders, Swamp Creatures, The Old Empire, Thrall Masters, Vagrants, Wildlife, Wolves.
- `offers bounties` True on 5: Police, Republic of Tertius, Shek Kingdom, The Holy Nation, United Cities.
- `squad formation` MILITARY on 22: Ancient Ruins, Black Dragon Ninjas, Broken Ones, Cannibal Hunters, Crab Raiders, Flotsam Ninjas, Kral's Chosen, Mongrel, Old Machines, Second Empire, Second Empire Exile, Shek Kingdom, Skeleton Bandits, Skeleton Legion, Skin Bandits, Southern Hive, The Holy Nation, The Old Empire, Thrall Masters, United Cities, United Heroes League, White Eyebrow Clan; CARAVAN on: Free Traders, Nomads, Traders Guild.
- `enemy classification` ("max relation to consider as enemy, attack on sight"; stored default -10): Cannibals 0; Fogmen 0; Slaves -99; Scavengers -30. `business relations` ("min relation to do business"; default -5): Cannibals 0; Fogmen 0; Scavengers -20.
- `fundamental type` (CharacterTypeEnum): BANDIT 38, CIVILIAN 25, NONE 11, ADVENTURER 11, MILITARY 8, SLAVER 4, LAW_ENFORCEMENT 2, TRADER 2, SLAVE 2.
- `legal system` ("who this faction uses to report and enforce crimes and bounties"): Bounty Hunters -> United Cities; Empire Peasants -> United Cities; Free Traders -> United Cities; Machinists -> United Cities; Medics Guild -> United Cities; Republic of Tertius -> Republic of Tertius; Shek Kingdom -> Shek Kingdom; Slave Traders -> United Cities; Tech Hunters -> United Cities; The Holy Nation -> The Holy Nation; Traders Guild -> United Cities; United Cities -> United Cities.
- `trustworthy` (-100 to 100): Bloodraiders -100, United Heroes League -100, Cannibals -100, Fogmen -100, Yabuta Outlaws -100, Dust Bandits -50, Western Hive -50, Outlaw -50, Southern Hive -50, White Eyebrow Clan -50, Black Dragon Ninjas -50, Grass Pirates -50, Police 50, Deadcat 70, Megacity 70, Cannibal Hunters 80, Fisher 100, Anti-Slavers 100.
- `AI fallback` ("fallback AI if we can't do anything else. Something easy like run away or fight to the death") is set only on the "generation template" faction ("Go home everybody"). `AI Goals` only on "Nameless" (PROTECT_ALLIES).

Personality (PERSONALITY, 31 records; refs from CHARACTER, SQUAD_TEMPLATE, FACTION): four tag lists `always`, `common`, `rare`, `never`. Tag numbers stored: 1 (HONORABLE), 2 (TRAITOROUS), 5 (SMART), 6 (DUMB), 9 (BRAVE), 10 (FEARFUL), 14 (MANIACAL) (header enum PersonalityTags; 3, 4, 7, 8 are unnamed placeholders there).
226 of 639 characters carry a personality ref; the commonest: Brave 33, Random 29, Smart Doc Type 28, Crazy 23, Honorable 17, Traitorous 17, Fearful 15, Dumb 13. 3164 DIALOG_ACTION records test the tag (DC_PERSONALITY_TAG), so the tags select which dialogue line, and with it which action, is used.
Examples: bandit types: common FEARFUL/MANIACAL/DUMB/BRAVE/TRAITOROUS, never HONORABLE, rare SMART; Traitorous: always TRAITOROUS; Honorable: always HONORABLE, never FEARFUL/TRAITOROUS/MANIACAL/HONORABLE; Fearful: always FEARFUL; Dumb: always DUMB; Crazy: always MANIACAL, never FEARFUL; Brave: always BRAVE; Shek Working Class Standard: always FEARFUL; Not fearful: common HONORABLE/TRAITOROUS/BRAVE/MANIACAL/DUMB/SMART/HONORABLE, never FEARFUL; Smart Doc Type: always SMART, never DUMB/TRAITOROUS/MANIACAL.

### 7.2 Character flags

`NPC class` ("classifies this NPC type, so the AI knows who's who"): ADVENTURER 165, MILITARY 151, BANDIT 101, TRADER 63, CIVILIAN 61, DIPLOMAT 46, NONE 18, SLAVE 15, SLAVER 14, LAW_ENFORCEMENT 5. `assigns bounties` True on 59 characters ("can put a bounty on someone he sees committing a crime"), on 0 animals; `wears uniform` True on 88 ("clothing is branded as a faction uniform").
84 characters also store `is law enforcer`, `is military`, `is peaceful`, `diplomatic status` and `armour level` (fields not described in fcs.def). True: law enforcer Holy Priest, High Inquisitor Seta, High Inquisitor Valtena; military Holy Priest, Fark Guard, Empire Bounty Hunter, High Inquisitor Seta, High Inquisitor Valtena; peaceful Holy Citizen, Bar fly, Garret, Suspicious Settler; diplomatic status Buzan, Dimak, High Inquisitor Seta, High Inquisitor Valtena.
Character-level `AI Goals`, task (percentage) : characters: Static guard- building (100) x43: Sword for hire 15, Sword for hire 10, Outpost guard, Medics guard, Sword for hire; Follow leader (100) x5: Medics guard, Buzan, Pet Dog, Cornelius, Settler's Pup; Protect allies (100) x3: Outpost guard, High Paladin, Protector Of The Flame; Protect allies (200) x2: Bodyguard adv, Bodyguard; Bodyguard for leader (100) x2: Medics guard, Mongrel crazy; Stay home, sit around, use stuff INDOORS (100) x2: Warrior doctor, Miner; Shopkeeper (100) x1: Recruitment guy; Shopping (100) x1: Miner; Static guard- town (100) x1: Shek Dueler.

### 7.3 Tasks and packages for alarms, help and flight

| task | data |
|---|---|
| INVESTIGATE_ALARMS / INVESTIGATE_ALARMS_ALLIES_ONLY | urgent; 14 and 21 package entries; weight 10 wherever a weight is set |
| PROTECT_ALLIES / PROTECT_ALLIES_STAY_IN_TOWN | urgent; 127 and 3 entries; enum comment "fighting when allies are fighting" |
| PROTECT_OWN_SQUAD / SELF_PRESERVATION | urgent, target SELF; 82 and 9 entries |
| ATTACK_TROUBLE_MAKERS (record "Law enforcer") | urgent; 28 entries, 10 of them with window 0-0 |
| TERRITORIAL_AGGRESSION_BUT_DONT_LEAVE_HOME | urgent; 47 entries |
| JOB_MEDIC | urgent (113 entries) and "Medic non-urgent" (15) |
| FIND_AND_RESCUE_LEADER / FIND_AND_RESCUE_IF_THERES_BEDS / FIND_BED_AND_PUT_IN | non-urgent; 7, 1 and 7 entries; enum comment on FIND_AND_RESCUE: "pickup wounded buddies" |
| GET_OUT_OF_BED_IF_ITS_EMERGENCY | urgent; 40 entries |
| RUN_AWAY / RUN_AWAY_HOMETOWN / RETREAT_HOMETOWN / TOTAL_ESCAPE | 5, 12, 24 and 2 entries; enum comments: RUN_AWAY_HOMETOWN "panicked", RETREAT_HOMETOWN "organised"; RUN_AWAY, RUN_AWAY_HOMETOWN and RETREAT_HOMETOWN end by REMOVE_MINE_ONLY |
| HUNT_BOUNTIES, PICKUP_INTRUDERS, TAKE_INTRUDER_OUTSIDE, FIND_CAGE_AND_PUT_IN | arrest, intruder and cage handling; 4, 10, 6 and 37 entries |

Packages that store flight or retreat shapes: "Leader flees while guards fight" (leader RUN_AWAY_HOMETOWN + RUN_AWAY, squad ATTACK_ENEMIES), "Go home everybody" (leader RETREAT_HOMETOWN + PROTECT_ALLIES; squad FOLLOW_SQUADLEADER, PROTECT_ALLIES, FIND_AND_RESCUE_LEADER, RETREAT_HOMETOWN),
"Retreat and refresh" (RETREAT_HOMETOWN, FIND_BED_AND_PUT_IN, JOB_MEDIC; signal SQUAD_NOT_INTACT; unloaded GOHOME; no squad template lists it; campaigns name it as retreat and victory package and SINGLE_DIPLOMATIC_ASSAULT as fallback),
"Loot food then run away" (and "(non violent)"), "Cannibal Raid Retreat", "Normal Raid Retreat [passive]", "Casual Raid Retreat [passive]", "disband / refugee", "Escaping slave- ...". The data does not store how a faction run-away number selects one of these packages.

### 7.4 Dialogue events and actions (alarm, flee, help, arrest)

A dialogue is attached to an event through DIALOGUE_PACKAGE `dialogs` (val0 = event number; event names are the header enum EventTriggerEnum, listed with comments in fcs_enums.def). Each cell counts the dialogues of that event that contain at least one line whose effects list the action (empty = none). Events with none of these actions are left out.

| event | dialogues | ATTACK_CHASE_FOREVER | CRIME_ALARM | MASSIVE_ALARM | RUN_AWAY | GO_HOME | ARREST_TARGET | ASSIGN_BOUNTY | FLAG_TEMP_ENEMY | FLAG_TEMP_ALLY | SUMMON_MY_SQUAD | THUG_HUNTER | ATTACK_STAY_NEAR_HOME |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NONE | 16 | 10 | 1 |  |  |  | 1 | 1 | 1 |  | 1 |  |  |
| PLAYER_TALK_TO_ME | 199 | 59 | 19 | 1 | 8 | 15 | 11 | 7 |  | 3 | 4 | 3 | 1 |
| ANNOUNCEMENT | 5 | 1 |  |  |  | 1 |  |  |  |  |  |  |  |
| I_SEE_NEUTRAL_SQUAD | 251 | 85 | 10 | 2 | 15 | 9 | 5 | 1 | 5 | 3 | 4 | 7 | 2 |
| _5 | 13 | 10 |  |  | 2 | 1 |  |  |  |  |  |  |  |
| THIEF_CAUGHT_STEALING_FROM_ME | 35 | 26 | 19 |  | 4 |  | 3 | 1 | 3 |  |  |  |  |
| SHOO_FROM_MY_BUILDING | 34 | 24 | 14 |  | 6 |  | 2 |  |  |  |  |  |  |
| UNLOCK_MY_CAGE_OR_SHACKLES | 63 | 12 | 1 |  | 15 | 7 |  |  | 16 | 25 |  |  |  |
| I_DEFEATED_SQUAD | 60 |  |  |  |  |  | 1 |  |  |  |  |  |  |
| INTRUDER_FOUND | 17 | 15 | 6 |  | 1 |  |  |  | 2 |  |  |  |  |
| HEALING_OTHER_FINISHED | 15 | 1 |  |  |  | 1 |  |  |  |  |  |  |  |
| BEING_HEALED_FINISHED | 31 |  |  |  |  | 1 |  |  |  |  |  |  |  |
| GET_UP_FIGHT | 50 | 2 |  |  | 2 | 1 |  |  |  |  |  |  |  |
| GET_UP_UNNECCESSARY_FIGHT | 17 | 1 |  |  |  |  |  |  |  |  |  |  |  |
| HARRASSMENT_SHOUTS | 6 | 5 |  |  |  | 1 |  |  |  |  |  |  | 1 |
| SPEECH_INTERRUPTED_ATTACKED_BY_TARGET | 26 | 11 |  |  | 1 |  |  |  |  |  |  |  |  |
| SPEECH_INTERRUPTED_ATTACKED_BY_STRANGERS | 24 | 9 | 1 |  | 2 |  |  |  |  |  |  |  |  |
| CONTRACT_JOB_ENDED | 13 | 1 |  |  |  | 1 |  |  |  | 1 |  |  |  |
| BETRAYAL | 12 | 9 | 1 |  | 4 |  |  |  |  | 1 |  |  |  |
| I_SEE_UNIFORM_IMPOSTER | 8 | 7 | 4 |  |  |  | 3 |  | 2 |  |  |  |  |
| ESCAPING_SLAVE_SPOTTED | 6 | 4 | 3 |  |  |  |  |  | 2 |  |  |  |  |
| SHOUT_AT_SLAVE_WORKER | 2 | 1 |  |  |  |  |  |  |  |  |  |  |  |
| ESCAPED_EX_SLAVE_SPOTTED | 13 | 6 | 7 |  | 2 | 1 | 3 |  |  |  |  |  |  |
| WITNESS_GENERIC_ASSAULT | 30 | 16 | 24 |  | 9 | 6 | 7 | 1 |  |  |  |  |  |
| WITNESS_LOOTING_ALLY | 31 | 29 | 19 |  | 1 |  | 4 |  |  |  |  |  |  |
| WITNESS_THIEF_OR_LOCKPICK | 30 | 18 | 23 |  | 5 | 3 | 6 |  |  |  |  |  |  |
| BOUNTY_SPOTTED | 14 | 6 | 3 |  |  |  | 5 |  |  |  |  |  |  |
| ESCAPED_PRISONER_SPOTTED | 3 |  | 2 |  |  | 1 | 3 |  | 1 |  |  |  |  |
| BOUGHT_ME_FROM_SLAVERY | 8 |  |  |  |  |  |  |  |  | 5 |  |  |  |
| SLAVE_ESCAPE_OPPORTUNITY_SAVIOR | 8 |  |  |  | 6 | 7 |  |  |  | 8 |  |  |  |
| SLAVE_ESCAPE_OPPORTUNITY_ALONE | 5 |  |  |  | 4 | 4 |  |  |  | 4 |  |  |  |
| ASSASSINATION_FAILED | 12 | 11 | 8 |  | 3 |  |  |  |  |  |  |  |  |
| EATING_MY_CROPS | 16 | 15 | 7 |  | 2 |  |  |  | 2 |  |  |  |  |
| KIDNAPPING_MY_ALLY | 11 | 10 | 9 |  | 2 |  |  |  |  |  |  |  |  |
| USING_MY_TRAINING_EQUIPMENT | 6 | 5 | 6 |  |  |  |  |  |  |  |  |  |  |
| GIVE_UP_CHASE | 11 |  |  |  |  | 7 |  |  |  |  |  |  |  |
| I_SEE_ENEMY_PLAYER | 36 | 29 | 2 | 1 | 1 |  |  |  |  |  | 1 |  | 2 |
| I_SEE_ALLY_PLAYER | 38 | 1 |  |  |  | 1 |  |  |  | 1 |  |  |  |
| I_SEE_ILLEGAL_PLAYER_BUILDING | 1 | 1 |  |  | 1 | 1 | 1 | 1 |  |  | 1 |  |  |

Dialogue actions are DIALOG_ACTION records that carry `action name` (8501 records). Actions the data uses for behaviour: ATTACK_CHASE_FOREVER, GO_HOME, CLEAR_AI, THUG_HUNTER, FOLLOW_WHILE_TALKING, FLAG_TEMP_ALLY / FLAG_TEMP_ENEMY, ARREST_TARGET, ARREST_TARGETS_CARRIED_PERSON, ASSIGN_BOUNTY,
CRIME_ALARM, MASSIVE_ALARM, RUN_AWAY, SUMMON_MY_SQUAD, OPEN_NEAREST_GATE, ATTACK_STAY_NEAR_HOME, ATTACK_IF_NO_COEXIST, KNOCKOUT, MAKE_TARGET_RUN_FASTER, DECLARE_WAR, END_WAR, ASSAULT_PHASE, RETREAT_PHASE, VICTORY_PHASE.
Event enum comments: SOUND_THE_ALARM, ANNOUNCEMENT, BAR_TALK, LAUNCH_ATTACK, ENTER_BIOME, ENTER_TOWN, SQUAD_BROKEN, I_SEE_ILLEGAL_PLAYER_BUILDING, I_SEE_PLAYER_NICE_BUILDING, CROWD_TRIGGERED are marked "not currently used" (or "Not currently used"); SOUND_THE_ALARM has 0 dialogues.
The line ref `crowd trigger` (93 refs) names a dialogue that plays for onlookers ("Charge! crowd trigger", "Charge! Holy nation crowd trigger", "Crowd trigger reavers battle cheer", "Big grim Hounds cheer"); the line ref `interrupt` (161 refs) names a dialogue that interrupts the current one.
Condition records in DIALOG_ACTION by condition (records): DC_PERSONALITY_TAG 3164, DC_IN_COMBAT 1105, DC_IS_RUNNING 280, DC_BROKEN_LEG 223, DC_BROKEN_ARM 196, DC_SQUAD_IS_DOWN 189, DC_IS_KO 174, DC_IS_ENEMY 162, DC_IS_ALLY 250, DC_IS_OUTNUMBERED 93, DC_IM_UNARMED 87, DC_STRONGER_THAN_ME 67, DC_WEAKER_THAN_ME 59, DC_NEARLY_KO 54, DC_COPS_AROUND 50, DC_WITHIN_TOWN_WALLS 47, DC_STARVING 45, DC_HAS_ILLEGAL_ITEM 41, DC_IS_SNEAKING 10, DC_I_SHOULD_HELP_THIS_GUY 10, DC_I_HATE_THIS_GUY 112, DC_I_LOVE_THIS_GUY 106, DC_BOUNTY_AMOUNT_ACTUAL 129, DC_BOUNTY_AMOUNT_PERCEIVED 1, DC_IS_IMPRISONED 1002, DC_IS_SLAVE 418, DC_SQUAD_SIZE 574, DC_RELATIONS 433.

## 8. Sight, hearing and noticing in the data

Everything the loaded data stores about perception:
- RACE `vision range mult` ("multiplier for how far they can see, ie to detect other characters"): 1 on 41, 0.5 on 5, 2 on 3, 1.25 on 2, 0.6 on 1, 0.75 on 1. Not 1.0: Skeleton 1.25, Swamp Turtle 0.5, Robot Spider Worker 0.5, Scorchlander 1.25, Hive Worker Drone 0.5, Crab 0.5, Big-Bones 0.6, Hive Worker Drone South Hive 0.5, Screamer MkI 0.75, Soldierbot 2, Skeleton Log-Head MKII 2, Skeleton MKII Screamer 2. No base distance is stored, only the multiplier.
- ANIMAL_CHARACTER `smell blood` ("the smell threshold for hunting behavior to trigger; essentially the number of corpses") and `smell eggs` ("the number of eggs in the zone"), blood/eggs: Beak Thing 15/2; Mountain Dog 10/0; Bonedog 10/0; Pet Dog 6/0; Settler's Pup 6/0; River Raptor 10/0; Swamp Raptor 10/0; Blood Spider 0/5; Skin Spider 0/5; Skimmer 0/5; Boneyard Wolf 10/0; Horse Dog 10/0; 31 animals 0/0.
- SQUAD_TEMPLATE `blood smell mult` ("attraction to the smell of blood and death; 1 is a moderate effect, about 4 is very strong; negative makes the squad avoid dangerous zones"): see section 5. The task HUNTING_BLOODSMELL (record "Smell Hunter", weight 4) is used by "Blood Hunter day" and "Blood Hunter nocturnal".
- Events named "I_SEE_*" (comments in fcs_enums.def): I_SEE_NEUTRAL_SQUAD "triggered every time I see a neutral NPC squad; more likely to trigger when on-screen; not allies or enemies; triggered often"; I_SEE_RAGDOLL "every time I see a KO'ed target";
  I_SEE_ENEMY_PLAYER and I_SEE_ALLY_PLAYER "every time I see an enemy / allied squad; more likely to trigger when on-screen"; I_SEE_ANIMAL_SQUAD; I_SEE_UNIFORM_IMPOSTER ("neutral character wearing armour looted from my buddies; a character needs `wears uniform` for its armour to be tagged as a uniform; only for military/police types");
  BOUNTY_SPOTTED ("I recognised someone has a bounty and is wanted; won't trigger for allies"); WITNESS_GENERIC_ASSAULT, WITNESS_LOOTING_ALLY, WITNESS_THIEF_OR_LOCKPICK; ESCAPED_EX_SLAVE_SPOTTED; ESCAPED_PRISONER_SPOTTED; INTRUDER_FOUND ("somebody inside their locked, private building"); ALMOST_WOKE_UP ("sleeping, but something almost woke me up"). Dialogue counts per event are in 7.4.
- Dialogue conditions that touch noticing: DC_TARGET_IN_TALKING_RANGE (450 records), DC_TARGET_LAST_SEEN_X_HOURS_AGO (248), DC_IS_SNEAKING (10), DC_IS_INDOORS (37), DC_IN_MY_BUILDING (399), DC_COPS_AROUND (50), DC_MET_TARGET_BEFORE (146).
- Other distances stored: BUILDING_FUNCTIONALITY `use range` (20 by default: "max distance character can be from building origin to use it"), FACTION_CAMPAIGN `range near` / `range far` (metres from the faction's home base for territorial triggers), TOWN `town radius mult`, `bird attractor` radius, weapon `range`.
Not stored in the loaded data: a hearing field, a sight angle or light factor, a crime-witness radius, a shout or alarm radius, a per-faction or per-character notice time, a stealth detection value, any threshold at which a civilian flees.

## 9. Merged build differs (fact only)

Installed set: the 667 lines of mods.cfg applied in order over the same four files (the KMM_* files from the installed mods folder).
- AI_PACKAGE 219 -> 526 (307 new); AI_TASK 124 -> 183 (59 new); no vanilla package or task is removed; 134 vanilla packages and tasks have changed fields or lists.
  SQUAD_TEMPLATE 959 -> 4214; FACTION 103 -> 379; AI_SCHEDULE 0 -> 0; DAY_SCHEDULE 3 -> 3.
- Mods that create the most packages and tasks: Kaizo.mod 77, Dark Hive.mod 24, KMM_Town.mod 22, Talkative Kenshi.mod 19, TK Clean Fix.mod 19, SquadAutonomy.mod 16, Symbiosis.mod 15, Band of Exiles.mod 14. Mods that change most vanilla packages and tasks: NPCs Do Repairing.mod 89, Kaizo.mod 46, Unofficial Patches for Kenshi.mod 31, Symbiosis.mod 12, SCAR's Better ai for NPCes.mod 9, CrunkTweakCompilation.mod 8.
- Records created by the KMM_* mods: KMM_Town 22 packages and 1 task (variants named by role and shift, for example "KMM patrol town 24hr [watch:night_shift]", "KMM hang out in a bar [bar_regular:night_owl]"; task "KMM go to the bar and drink" with enum GO_TO_THE_BAR_AND_DRINK);
  KMM_Behavior 2 packages ("KMM Retreat and refresh", "KMM hold the road"); KMM_Fix 3 packages ("KMM rival prospecting (looting, long range)", "KMM rival prospecting aggressive (long range)", "KMM rival roaming (long range)").
- Task enums used by merged tasks and by no vanilla task: BEAT_CAGE_OCCUPANT, COLLECT_OUTPUT_RESOURCE_BUILD_MATS, DITCH_ALL_RESOURCES, FIND_AND_RESCUE, FIRST_AID_ORDER, FIRST_AID_ROBOT, GET_OUT_OF_BED_ONCE_HEALED, GO_TO_THE_BAR_AND_DRINK, JOB_REPAIR_ROBOT, MELEE_ATTACK, OPEN_DOOR_HERE, OPEN_FORTIFICATION_GATE, REPAIR, SPLINT_JOB, STRIP_TARGETS_WEAPONS, UNJAM_ALL_MACHINES, USE_TRAINING_DUMMY, WANT_TO_FILL_MACHINE.
- Signal use in merged packages: SIGNAL_NONE 291 of 526; next: SIG_START_PATROL 37, SIG_HANG_OUT_AT_BAR 32, SIG_OUT_OF_DANGER 24, SIG_AT_SAFE_TOWN 22.
- Factions with a non-zero run-away ratio: vanilla 11 of 103, merged 94 of 379; `heals strangers` True: vanilla 21, merged 69.
  Vanilla factions whose stored run-away values differ in the merged set: 33 (for example United Cities 0 -> 0.4/0.6, Dust Bandits 0.3/0.2 -> 0.6/1.5, The Holy Nation 0 -> 0.3/0.3).
- CONSTANTS: `night darkness` 0.35 -> 0.42; `max num attack slots` 1 -> 5; `max squad size` 20 -> 50; `max squads` 10 -> 20; `max faction size` 30 -> 256; `sunrise` and `sunset` unchanged (5 and 23).
- Vanilla squad templates whose list of AI packages differs in the merged set: 212 of 959.
