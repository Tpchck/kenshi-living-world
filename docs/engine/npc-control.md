---
topic: control levers over existing NPC squads and characters (movement, goals, tasks, orders), evidence per lever
sources: KenshiLua BindingsReference/CallbacksReference (workshop 3817000612), tools/ref/KenshiLib headers, build/*/scripts, logs/, 33 saves read
  with tools/kmod.py, merged AI_PACKAGE/AI_TASK/SQUAD_TEMPLATE of the installed 667-line mods.cfg
last_verified: 2026-11-28
---

# NPC control levers

> Reference on the original engine, read through KenshiLib, KenshiLua and the game's data. The calls and our old modules named here do not exist on Meitou; its own behaviour: [meitou.md](meitou.md).

Out of scope: bounty data, robbery, gear and item persistence, harvesting.

Marks: PROVEN = the effect, or an engine read-back, is seen in a game log or a save. UNPROVEN = the runtime has the call but nothing shows
its effect ("never ran" = no log line reaches it). UNUSED = no runtime code calls it.

A PROVEN assignment is not a proven behaviour. Most squad levers are proven only up to "the engine holds the value".

## 1. Levers

Names are Lua binding names. Headers: AI/Blackboard.h, AI/AIPackage.h, AI/AITaskSystem.h, AI/AI.h, Character.h, Platoon.h, FactionWarMgr.h,
Campaign.h. Header addresses are GOG; the Steam build is shifted, so only the bound calls are listed.

### 1.1 Squad packages (Blackboard, from `Platoon:getBlackboard()` or `Character:getBlackboard()`)

| lever | signature | runtime use | mark | what is shown, limits |
|---|---|---|---|---|
| replace package | `replaceAIPackage(GameData AI_PACKAGE)` | Traces `NAT.pkg`, Outlaws `M.mat`; Nemesis `N.appr_pkg`, Predators, RecruitRace (these three never ran) | PROVEN assignment | read back by name in logs; `replacementAI` + `currentPackage` stay in saves. Does not create hostility. A replaced package is held in the saved board and does not end by itself (review finding, modules/runtime/self.md) |
| read package | `getCurrentAIPackageName()`; `getCurrentPackage().packageData` | Traces (name); Predators, Self (data) | PROVEN name; data read UNPROVEN | `PROBE hunters_near ok ... [Patrol map (short range) LOOTING=2]` |
| contract job | `setContractJob(GameData dialogueLine, hand giver)` | RecruitRace mercenary hire | PROVEN assignment and expiry | log 15.11 hired and ended; save holds `contractjob = 5090` (Bodyguard) meanwhile. Following the giver not observed |
| contract by package | `_setContractJob(GameData pkg, int hours, hand giver)`; `endContractJob()` | RecruitRace fallback; end: none | UNPROVEN (never needed) / UNUSED | |
| add packages | `createNewPackage(signal, data, priority, giver)`, `addPackages(data)`, `addFallbackPackages(data)` | none | UNUSED | the only way to add instead of replace |
| target town | field `targetTown` (TownBase, RW) | Self shelter | UNPROVEN | one write returned without error (`shelter: Drug Peddlers_0 -> ? (town, 5924)`), the walk left the scan; no sign of movement |
| retarget a package | `getCurrentPackage().missionTarget / .missionTown / .unloadedMode` (RW) | none writes | UNUSED | the candidate for changing a target after spawn |
| hunting zone | field `targetZoneHunting` | none | UNUSED | |
| flight | `runAway()`, `runAwayCheck()` | Self | UNPROVEN | 277 `flee:` lines, call returns; no line shows the squad leaving or regrouping |
| squad jobs | `addSquadJob(memberType, TaskType, subject hand, priority, weight, targeting, ending, startH, endH)`, `clearAllTheJobs()`, `addRequest(...)` | Predators, off by `squadjob=false` | UNPROVEN, never ran | serialised by the engine with the board (header `_serialiseJobList`), so a hold must be removed by us |
| unloaded job read | `getUnloadedPlatoonJob()`; `warMgr:getMyUnloadedAI(platoon)` | none | UNUSED | |

### 1.2 Creation, destination, persistence (factory, Platoon, Faction)

| lever | signature | runtime use | mark | what is shown, limits |
|---|---|---|---|---|
| spawn with destination | `theFactory:createRandomSquad(faction,pos,homeTown,max,home,squadTemplate,ownr,area,activePlatoon,permanent,AItarget hand,targetTown,sizeMult,squadType,isRefresh)` | Traces (all module requests), Elite, Veterans | PROVEN spawn and stored `target town` | AItarget must be a hand (nil raises). Spawns near the player only (no far spawn tried) |
| spawn on a target | same, `AItarget` = a character's hand, package 2957 | Traces bounty hunt, ambush, prey | PROVEN assignment; attack not observed | `native bounty_hunt ... pkg ok 2957 (current Assault target squad)`; no log or save shows what the squad then did |
| spawn unloaded | `createRandomUnloadedSquad(...)`, `Faction:createNewEmptyUnloadedPlatoon(template,pos,chars,persistent)` | none | UNUSED | |
| move into a new squad | `createNewEmptyActivePlatoon(...)` + `Character:setFaction(faction, activePlatoon)` | RecruitRace | UNPROVEN, never ran | no `recruit taken` line |
| town object | `faction.warMgr:getNearestTown(pos)`; `warMgr.myTowns` | Traces, Self, Conductor | PROVEN (returned towns end up stored as targets) | nil for a faction with no town (`shelter_town ok 1233-gamedata.base -> nil`) |
| home town | `getOwnerships():setHomeTown(town, SquadType)` | Traces refugees | PROVEN by saves | Sand Ninjas_5 and Blackshifters_1: `hometown` equals `target town`; a spawn given only a target keeps `hometown` empty |
| keep squad | `setPersistentSquad(bool)`, `isPersistentSquad()` | Traces registry (Outlaws, Nemesis, Fates, Herds through it) | PROVEN flag; survival mixed | see 4. Caps: own 4, ext 12, keep 16, columns 6, outlaws 12, nemesis 6, recruit 6 |
| loaded speed | field `Platoon.speedOverride` (MoveSpeed, RW) | Tempo (town walk) | PROVEN write read back | `npc_set=243 npc_restore=37 ... disabled=none` |
| home/roam settings | `chooseNewHome()`, `notifyMissionEnded()`, `setupPatrolSettings(min,max)`, `setRoamingMapArea(a)` | none | UNUSED | area is lightuserdata |
| move by hand | `RootObjectBase.pos` (RW), `ActivePlatoon:teleport(pos)`, `Character:teleport(offset)` | none | UNUSED | whether `pos` is authoritative for an unloaded platoon is unknown |

### 1.3 Character orders and goals (loaded characters only)

| lever | signature | runtime use | mark | what is shown, limits |
|---|---|---|---|---|
| move order | `addOrder(nil, TaskType.MOVE_CUS_ORDERED (29), nil, false, true, pos)` = `(destBuilding, t, subject, shift, clear, location)` | Town porters | PROVEN | stock.log: 81 `porter carried ... by foot`, 7 `porter did not reach`; arrival counts only within 600 of the trader. Position passed is an engine Vector3; one NPC, no followers examined; order re-issued up to 2 times if he stops |
| hold / patrol order | same with HOLD_POSITION (30) / PATROL_TOWN (36), position as a Lua table | Predators fallback | UNPROVEN, never ran | |
| order by hand | `OrdersReceiver:addOrder(t, subject hand, location, clearOld, shift)` | none | UNUSED | argument order differs from Character; how to reach the object from Lua not checked |
| goal | `addGoal(TaskType, subject)` | Outlaws `hunt_goal` (HUNT_BOUNTIES 204) | UNPROVEN, never ran | no `hunt goal` line in outlaws.log |
| job | `addJob(t, subject, shift, addDontClear, location)`, `removeJob(t)` | none | UNUSED | permanent jobs are saved per character |
| walk to point | `setDestination(pos, shift)` | none | UNUSED | |
| attack | `attackTarget(Character)` | Traces visible ambush | UNPROVEN, never ran | no `visible ambush` line |
| area leash | `getAI():setCenterOfMovement(pos)`, `setCenterOfMovementTarget(hand)`, `setManuveringFreedomLevel(HOLD_GROUND/STAY_CLOSE/ROAM_FAR)` | Predators | UNPROVEN, never ran | |
| reset | `reThinkCurrentAIAction()`; `clearAllAIGoals()` | Town, Diplo; none | UNPROVEN (runs after porter walks, effect not read); UNUSED | |
| raw goal | field `ActivePlatoon.currentGoal` (Tasker) | none | UNUSED | documented hazard: wrong type or target hangs the squad AI; do not use |
| bounty search | `AI:findBounty(hand, justAsking)` | none | UNUSED | |

### 1.4 Campaigns

| lever | signature | runtime use | mark | what is shown, limits |
|---|---|---|---|---|
| queue campaign | `warMgr:triggerCampaign(target, GameData, minTime, maxTime, homeTown, forceDuplicate, triggeringFaction)` | Conductor `CA.fire` (raid, tax, alliance), Siege | UNPROVEN, never ran | no `campaign: triggerCampaign` line; none of 33 saves has an active or requested campaign (vanilla ones included). Launched only near the player |
| direct campaign | `triggerCampaign(target, CampaignData, home) -> CampaignInstance`; `endCampaign`, `addToCampaign(platoon, leader)`, `changePhase(p)`, `getCurrentCampaign(platoon)` | none (`hasCampaign` read in Self) | UNUSED | callbacks exist: `CampaignInstance::changePhase / victoryEvent / lossEvent / addToCampaign` |

Data says military campaigns aim at the player's town; NPC-against-NPC use is unconfirmed (data-fcs.md 3.3, modules/runtime/siege.md).

### 1.5 Data levers (new records, no runtime call)

| lever | mark | notes |
|---|---|---|
| own AI_PACKAGE attached to SQUAD_TEMPLATE with priority, hour windows, signal, `unloaded func` | PROVEN | KMM_Town packages are `currentPackage` of many platoons in saves; behaviour of each task is a separate question |
| `KMM Retreat and refresh` (signal 5, on 279 templates), `KMM hold the road` | UNPROVEN | hold record loads (`PROBE ambush_squadjob ok hold package ... loaded`); no platoon in 33 saves runs either (only two saves are newer than the records) |
| DIALOGUE_LINE `change AI`, `AI contract`, `delivery AI package`, `trigger campaign` | engine does this in vanilla (saves show 5402 as a replacement); our runtime has no direct use | fires only when the line is spoken |

## 2. Key log and save lines

- `2026-11-26 22:55:22 [KMM_Traces] native refugees 48743-Dialogue.mod: pkg ok 16849-gamedata.base (current disband / refugee)`; saves
  quicksave and Campaign C (26.11 23:02, 23:03): Blackshifters_1 `replacementAI = currentPackage = 16849`.
- `2026-11-15 18:51:20 ... native refugees 1085-gamedata.base: ... persistent ok key Sand Ninjas_5`; test saves 6/7/9 (19:30..19:44):
  still persistent, same package and target town, 80k..130k from the player.
- `2026-11-16 21:48:12 package ok racket 5504-gamedata.base on Skemon the Leech`; test save 5 (22:08): Shinobi Thieves_3 persistent
  with replacement 5504.
- `2026-11-15 18:25:04 [KMM_RecruitRace] merc hired Hargrin ... via setContractJob`; `18:42:48 merc contract ended`.
- `2026-11-26 13:00:40 TRADE porter carried metal (42160-gamedata.base) 2451 to the caravan by foot` (stock.log).
- `2026-11-26 22:53:24 [KMM_Traces] native lost ext:outlaw key The Gorilla Bandits_0: not in faction lists 3 times - slot freed`.

## 3. Vanilla packages and tasks that go somewhere (merged build)

T = squad templates that list the package. Off-screen job: NONE, PATROL_TOWN, PATROL_SHORTRANGE, GOHOME, TRAVEL, TRAVEL_FAST.

| package | what it does | off-screen | T | note |
|---|---|---|---|---|
| 14545 base- travel to target town (slow) | leader TRAVEL_TO_TARGET_TOWN | TRAVEL_FAST | 0 | needs a target town; assigned by Traces |
| 14546 base- travel to target | leader TRAVEL_TO_TARGET_PACKAGE | TRAVEL | 0 | needs a mission target; not used |
| 16849 disband / refugee | travel to mission target, signal REFUGEE_DISBAND | TRAVEL_FAST | 36 | used by Traces |
| 2675 Wandering from town to town | wandering trader, SHOPPING 8-20, picks its own towns | TRAVEL | 319 | used by Outlaws, Traces, RecruitRace |
| 5201 Patrol map (short range) LOOTING | patrol, attack, loot the dead | PATROL_SHORTRANGE | 185 | used by Traces columns, Outlaws racket |
| 2957 Assault target squad | DEFEAT_SQUAD on the mission target, signal DEFEAT_SQUAD | TRAVEL | 0 | used by Traces; the Outlaws use never ran |
| 63476 Slaver deliver to nearest depot | GO_TO_SOMEWHERE_FOR_DELIVERING_SLAVES, GIVE_ALL_MY_SLAVES_TO | TRAVEL | 15 | slaves, not bounty captives; never assigned by us |
| 3396 Slaver deliver to work camp | gather, deliver, hand over at import town | TRAVEL | 20 | same |
| 19 packages with HUNT_BOUNTIES (police, gate guards, stations) | arrest and FIND_CAGE_AND_PUT_IN locally | NONE or GOHOME (one mod package TRAVEL) | 105 uses | town-bound |

- FIND_CAGE_AND_PUT_IN is in 99 packages. FIND_CAGE_AND_PUT_IN_IF_BOUNTY, ARREST_TARGET and ARREST_TARGETS_CARRIED_PERSON are in none
  (the engine or dialogue issues them).
- No ready package carries a bounty captive to a police station in another town.
- SHOPPING is in 60 packages; the TaskType list has no selling task. PUT_LOOT_IN_STORAGE (83 packages) stores at home.

## 4. Off-screen behaviour

- Unloaded squads have no characters and take no orders. What the engine moves is the platoon, by the package `unloaded func`, a campaign, or
  the war manager.
- Long travel is seen: save Run B4 -> Run B6 (19.11, 18 minutes) Tech Hunters_2 went (48099,-42336) -> (61290,-31012) and Drifters_14
  went to (61300,-31000), both persistent on 2675, 58k..93k from the player in all four saves of the series.
- Squads farther than 30k from every player character in both saves of 7 save pairs (persistent): moves over 6000 only under TRAVEL (4 of 99);
  none under GOHOME (1658), NONE (512), PATROL_TOWN (76), PATROL_SHORT (31). Moves up to about 5500 occur under any job, so short moves
  cannot be attributed (camera or an earlier visit may have loaded the squad). 4 of 11 non-persistent NONE rows also moved far: treat these
  counts as indicative.
- Not shown: arrival of any squad we sent (14545, 16849, 2957); TRAVEL_FAST movement (Sand Ninjas_5 stood still over three saves, whether it
  had already arrived is unknown); following a moving target off-screen; movement of PATROL_SHORTRANGE squads.
- A package with NONE (manhunters patrol 55017, many police packages) should not travel off-screen by the data [not tested].
- Persistence survival: kept in one case for 50 minutes of saves; lost in four `native lost` cases within 5..23 minutes (Wildlife_1,
  Cannibal Hunters_0, The Gorilla Bandits_0, Garrus_0). Cause unknown: destroyed or renumbered (T-018 step 5).
- No callback reports arrival or unload. `Platoon::taskIsComplete` is hookable; whether it fires unloaded is unknown.
- Reading an unloaded platoon position from Lua (`getPosition`) is not confirmed; saves do store it.

## 5. What survives zone unload and save/load

| thing | save/load | zone unload | basis |
|---|---|---|---|
| replaced package (`replacementAI`) | yes | yes for persistent squads | saves, section 2 |
| non-persistent squad itself | in the save while it exists | engine may delete it on unload | Platoon.h `reCheckPersistenceOnUnload` |
| persistent flag | yes | squad kept, not always found again | section 4 |
| contract job | yes (`contractjob`) | not checked | autosave2 |
| target town, home town, mission town/target | stored per platoon | stored | quick.save PLATOON fields |
| permanent jobs (`pjob`) | yes | not checked | platoon files |
| orders (`tjob`) | stored for player characters (move orders seen); never seen on an NPC | unknown | 33 saves |
| goals from `addGoal` | no goal entry exists in saved character AI | presumably lost | inference from 33 saves |
| squad jobs | serialised per header | unknown | never ran |
| `speedOverride`, leash, Lua tables | not checked | runtime re-applies from string keys | |
| capture | engine replaces the package with `CAPTURED_NPC` and so overrides ours | | saves |

## 6. Crash history and guards

- 16.11: `ZoneSmell:addSmell` -> crash in `ZoneSmell::periodicUpdate`. Banned.
- 26.11 23:03: access violation from Lua in a Platoon method on a pointer kept across ticks and a world reload (T-017). Repair installed 27.11,
  no session has confirmed it. Rule: keep only string keys and handles, resolve at the call, respect the world epoch.
- First-call crash locks (`state/probe_<name>.lock/.off`) guard the new calls. No such file exists now. A lock covers only the first call of
  a session (town gate reads: every call), so it does not exclude later crashes.
- Still untraced and locked: `persist_unloaded`, `held_unloaded`, `held`, `vs_player`, `cap_remove`, `held_hands` (state.md).
- No crash is recorded against `replaceAIPackage`, `addOrder`, `setContractJob`, `setPersistentSquad`.
- The engine reuses platoon keys (`<Faction>_<N>`): identify a squad by key plus squad template (and leader name after renumbering).

## 7. What can be built on proven levers only

| feature | proven part | missing |
|---|---|---|
| robbers stay in the world | persistent flag + 2675 (self-directed travel seen off-screen) or 5201 near a point, registry by key | survival is mixed; expect and handle loss |
| squad sent to a chosen town | spawn with target town, or `getNearestTown`, + 14545/16849; engine stores both | arrival never observed |
| loaded NPC walks to a place, runtime acts on arrival (loot to a trader stall) | porter pattern: move order, distance check, retry, timeout, give-back | sale itself belongs to the runtime; behaviour of the rest of the squad |
| escort | contract job (Bodyguard on a giver) | following not observed |
| scheduled or routine behaviour | own data packages on templates | applies to new squads; per-task effect to be seen |

Not buildable on proven levers: delivering a captive to police; a hunter that follows a wanted target across the map; ordering an already
travelling or unloaded squad to a new destination; NPC war campaigns.

Closest unproven shapes:
- bounty delivery: own AI_PACKAGE (travel to target town + FIND_CAGE_AND_PUT_IN, `unloaded func` TRAVEL) assigned to the captor; or 63476 if
  the captive counts as a slave. Whether the cage task picks a police cage in a foreign town, and whether a carried captive survives unload,
  are unknown.
- tracking: persistent hunter on 2957 with the target as AItarget, or periodic rewrite of `targetTown` from the target's last town.
- selling: walk order to the trader (proven for one NPC), then the item and money transfer.

## 8. Needs a first in-game proof

Each has a passive sign. Unconfirmed behaviour changes are not stacked (project rule): one batch, then its signs.

| order | lever | sign in a normal session |
|---|---|---|
| 1 | arrival of a persistent squad given 14545 / 16849 plus a town | two saves: the keyed squad's position closes on the target town, off-screen and loaded |
| 2 | persistence survival | no `native lost` for a squad with living members; squad present in a later save |
| 3 | `board.targetTown` rewrite on a living squad | save shows the new `target town`, then movement toward it |
| 4 | 2957 against an NPC and against the player, unloaded | saved `mission target` set; distance to the target falls between saves |
| 5 | move order on a squad leader: do members follow, does it survive unload and reload | positions of all members; `tjob` on an NPC in a save |
| 6 | captor with a carried captive on travel + cage package | captive in a police cage in a save |
| 7 | `addGoal HUNT_BOUNTIES` | the existing `hunt goal ... ok` line, then an arrest |
| 8 | `missionTarget` write; replace package on an unloaded platoon | read-back in a save; needs its own crash lock |
| 9 | `triggerCampaign` | `campaign: triggerCampaign ok`, active campaign in WAR_SAVESTATE |
| 10 | squad jobs, leash, `attackTarget`, `setFaction` | their existing marker lines |

## 9. Corrections to older notes

- squads-ai.md "no log line shows an addOrder taking effect": the porter walks do (move order only; the Predators hold order still never ran).
- squads-ai.md / lua-and-native.md: `setContractJob`, `setHomeTown`, `getNearestTown` and persisted `replaceAIPackage` now have evidence (this file).
- `triggerCampaign` remains without any game trace.
