---
topic: platoons, squads, AI packages, tasks, signals, campaigns, spawning, unique squads, smells (Kenshi 1.0.65 core)
sources: ai_squads.md, ENGINE_MAP.md, OVERHAUL_PATTERNS.md, ARCH.md (19.11 decisions, hunting world), project engine-traps list
last_verified: 2026-11-23
---

# Squads and AI

> Reference on the original engine, read through KenshiLib, KenshiLua and the game's data. The calls and our old modules named here do not exist on Meitou; its own behaviour: [meitou.md](meitou.md).

Tags: [game] confirmed in game logs/saves, [code] seen in headers/bindings only, [?] unverified.
Headers carry GOG 1.0.65 addresses; the installed game is Steam 1.0.65 (currentVersion.txt), so addresses shift (~+0x4B0) while names and field offsets hold. [code]

## Platoon, ActivePlatoon, UnloadedPlatoon
- Every squad is a `Platoon` of a faction. [code] Platoon.h:80-194
- Loaded zone: the platoon has an `activePlatoon` with live characters. Unloaded: a compact `unloadedPlatoon` moved by the engine. [code] Platoon.h
- Transition: `Faction::activatePlatoon/deactivatePlatoon`, `Platoon::activate/deactivate`. [code] Faction.h:141-142, Platoon.h:146-147
- Non-persistent squads (`_persistentSquad=false`) are deleted on unload (`reCheckPersistenceOnUnload`). [code] Platoon.h:179
- Persistent squads live in the save in `Faction.unloadedPlatoons`. [code] Faction.h:153
- `isPersistentSquad/setPersistentSquad`, `isResidentSquad`, `hasNeverBeenActivated`. [code] Platoon.h:165-169
- `SquadType`: SQ_RESIDENT=1, SQ_ROAMING=2 (as passed by createRandomSquad). [code] E SquadType, Enums.h:919
- `messageOnActivation`: CM_REFRESH / CM_DECIMATE / CM_DELETE / CM_EMPTY. [code] Platoon.h:12-19,178
- With CM_DECIMATE the engine should thin a squad on load; effect unknown. [?]
- `canRefresh/regenerates`, `needsNewCharacters`, `isDead`, `imprisoned`, `malnourishedLevel`, `declareDead/undeclareDead`. [code]
  Platoon.h:98,99,148,149,164,177,187,188
- `blackboard` (read-only in Lua), `hasCampaign()`, `isUnique()` -> UniquePlatoon. [code] Platoon.h:108,118,119
- `getOwnerships()`: home town, occupied town, money, slaves; `setHomeTown(TownBase*, SquadType)`. [code] Platoon.h:32-78
- Patrol: `getPatrolInfo`, `setupPatrolSettings(min,max)`; roaming area `get/setRoamingMapArea(AreaBiomeGroup*)`. [code] Platoon.h:159-162
- ActivePlatoon: `getMemory()`, `teleport(pos)`, `setSquadLeader`, `isWholeSquadDown`, `currentGoal`, `refreshInventory`. [code] Platoon.h:213-274
- Lua: Platoon fields RW except `blackboard` (B 10595); ActivePlatoon (B 614). [code]
- `unloadedPlatoon`, `patrolSettings`, `currentSpawnArea` are lightuserdata only; their fields cannot be read. [code] B
- Faction squad lists: `Faction:getActivePlatoons()/getUnloadedPlatoons()` (`lektor<Platoon*>`, 1-based). [code] B 5673, ContainersReference
- Position of an unloaded platoon via `RootObjectBase::getPosition()`; is it current for unloaded squads is unknown. [?]
- Lua can read `Platoon.isDead/imprisoned/_characterCountCurrent/malnourishedLevel/squadTemplate`. [code] B 10595
- Callbacks: `Faction::createNewEmptyActivePlatoon`, `Faction::destroyPlatoon`, `ActivePlatoon::_NV_addActiveObject/_NV_removeObject`. [code] C
- Callbacks: `Platoon::taskIsComplete`, `Platoon::_NV_loadFromSerialise`, `Building::setResidentSquad`, `PlayerInterface::createSquad` (player only). [code] C
- `Platoon::taskIsComplete` for unloaded platoons is unknown. [?]
- Override `Platoon::_CONSTRUCTOR(faction, squadTemplate, platoonState, position, persistent...)` can replace template/position of any vanilla squad
  at creation. [code] C
- `Platoon::PLATOON_LOAD_DISTANCE` is the distance at which squads load. [code] Platoon.h:191
- Squad leader accessors used widely: `getSquadLeader`, `getSquadLeader_theRealOne`, `ActivePlatoon.squadleader`. [game] many modules
- Squad leader change is not death; check death by character handle. [game] project engine-traps list
- Name/ID: `Platoon.stringID`, `getPlatoonStringID()`. [code] B 10650
- Faction squad counters: `Faction::getNumPlatoons(template,tempsOnly,hometown)`, `countNumSquads`, `countPopulation(TownBase*)`. [code] Faction.h:81,82,117

## Spawning
- `RootObjectFactory` (`GameWorld.theFactory`) builds squads from SQUAD_TEMPLATE: race (`Faction::chooseARace`), gear, size x sizeMultiplier, home,
  AI goal. [code] GameWorld.h:100
- `createRandomSquad(faction,pos,homeTown,maxnum,home,squad,owner,maparea,_activePlatoon,permanentsquad,AItarget,targetTown,sizeMultiplier,squadType,is
  JustARefresh)` 0x583290. [code] RootObjectFactory.h:48
- `createRandomUnloadedSquad` is the same without activePlatoon/sizeMultiplier. [code] RootObjectFactory.h:49
- `createRandomSquad` works from Lua; spawns appear near the player. [game] debug.log 14.11 "trace column: Mongrel ... at 4489 from player"
- `AItarget` must be a real hand; nil raises an error. [game] DECISIONS
- Vector3 may be passed as a table `{x,y,z}`. [game] Veterans use
- `createRandomUnloadedSquad` in Lua is not yet exercised. [?]
- Other factory calls: `createRandomCharacter(faction,pos,owner,template,home,age)`, `create(data,pos,...)`, `createItem(gd,...)`. [code] B 11939-11961
- Spawned non-persistent squads: `permanentsquad=false`, `squadType=2` (SQ_ROAMING) for traces. [game] KMM_Traces spawn
- Empty platoons: `Faction::createNewEmptyUnloadedPlatoon(template,pos,forceChars,persistent)`, `createNewEmptyActivePlatoon`,
  `createPlatoonUnloaded/Auto`. [code] Faction.h:73-77
- Faction self-spawn: `spawnSquadMissionsUpdate`, `_spawnASquad(listname,sizeMult)`; protected, not in B. [code] Faction.h:145-146
- `_spawnASquad` appears in B 5673 per the world notes but is protected; callability unknown. [?]
- Towns spawn residents and bar regulars: `TownBase.residentsSpawned`, `Town:spawnTheBarFlies`. [code] B 13428, 13551
- Biomes spawn roaming squads through `AreaSector`/`currentSpawnArea` and `ZoneManager::spawnChecksUpdateThreaded`. [code] Platoon.h:181, ZoneManager.h:348
- Override `Faction::chooseARace(character,squadTemplate,defaultVal) -> GameData` reshapes spawn composition. [code] C Override section
- Override `Platoon::_CONSTRUCTOR` fires on every spawn; needs a very cheap filter. [?]
- Persisting a roaming rival: `permanentsquad=true` or `setPersistentSquad(true)` makes the engine store and move it unloaded. [code]
  Platoon.h:167-168; behavior [?]
- Unloaded spawn far from the player then lets it travel via UPJOB_TRAVEL_TARGET. [?] not tested in game
- Spawned squads, towns and faction relations live in the save; changing data does not reset them. [game] project engine-traps list

## AI packages (Blackboard / AIPackage)
- Each Platoon has a `Blackboard` holding `AIPackage`s by priority (`packagesMain`). [code] AI/Blackboard.h:55-187
- Active package sets mission (`missionTown/missionTarget/missionEmployer`), speed, enemy/neutral scoring, `unloadedMode`, `leadsToPackage`. [code]
  AI/AIPackage.h:50-113
- Package sources: squad template (`addPackages`), faction (`addFallbackPackages`), campaign (`CampaignData.aiPackages[Phase]`), contract. [code]
  Blackboard.h:88-89, Campaign.h
- `createNewPackage(key,data,priority,giver)`, `addPackages`, `addFallbackPackages`, `replaceAIPackage(GameData*)`, `replacementAIPackageSID`. [code]
  Blackboard.h:63-90
- `replaceAIPackage` works from Lua. [game] "pkg ok" in logs 15-18.11
- Setting `bb.targetTown` and finding towns for retreat are single-probe items. [?]
- Contracts: `setContractJob(collection,giver)`, `_setContractJob(pkg,hours,giver)`, `endContractJob`, `contractJobWasBetrayal`. [code] Blackboard.h:65,75,76
- Contract classes: Contract_Timed, Contract_UntilOutOfDanger, Contract_UntilExSlave, Contract_HiredAlly, Contract_DefendPlayerBase;
  `Campaign_DefendPlayerBase`. [code] AI/Contract.h, Campaign.h:200
- Reads: `getCurrentAIPackageName`, `getMissionTarget(who)`, `getMissionTown(fallbackHome)`, `targetTown`, `targetZoneHunting`, `moraleIsBroken`.
  [code] Blackboard.h:91,122-132
- `Blackboard:runAway()` squad flight. [code] Blackboard.h:154; used in game by Self [?] no log confirmation
- Lua: Blackboard RW (B 2226), AIPackage (B 1143); `Character:getBlackboard()`, `Platoon:getBlackboard()`. [code]
- Package GameData fetched like squad templates: `gw.gamedata:getData(sid,type)`. [code] B
- Packages are AI_PACKAGE records in FCS data. [code] fcs.def
- A package can fall back to the faction fallback; behavior for replaced packages unknown. [?]
- No package is assigned by the modules besides runAway and `replaceAIPackage` probes. [?] module use

## Signals (BlackboardSignalFunctions)
- 34 signals; E:181. [code] Blackboard.h:17-53
- Patrol and wander: SIG_START_PATROL, SIG_START_PATROL_RUNNING, SIG_WANDERING_TOWN_TO_TOWN, SIG_HANG_OUT_AT_BAR. [code]
- Raid and slaving: SIG_RAIDING_WEAK_VILLAGES, SIG_SLAVER_SHIP_TO_WORKCAMPS, SIG_SLAVER_SHIP_ANYWHERE_CLOSE, SIG_GATHER_UP_ALL_LOCAL_PRISONERS. [code]
- Diplomacy and escort: SIG_DIPLOMAT_MISSION, SIG_BODYGUARD, SIG_DEFEAT_SQUAD, SIG_REFUGEE_DISBAND. [code]
- War: SIG_PASSING_BY_TOWN_ASSAULT, SIG_OCCUPY_CONQUERED_TOWN, WAR_GATHER_FORCES, WAR_ASSAULT_TOWN, WAR_BATTLE_MEETING. [code]
- Player base: SIG_DEFEND_PLAYER_TOWN_TIMED, SIG_DEFEND_PLAYER_TOWN_CAMPAIGN, SIG_TIMED_CONTRACT; SIG_AT_SAFE_TOWN. [code]
- Cannibal raids retreat to a nest. [code] Blackboard signals
- Vanilla package `RETREAT_AND_REFRESH` (SIG_SQUAD_NOT_INTACT, GOHOME, Go Home Town, Medic, pick up leader) exists but no SQUAD_TEMPLATE uses it.
  [code] fcs data
- Homeless squads may lack a home; retreat packages may then fail. [?]

## Tasks and goals (TaskType, GOAP)
- Character AI (`AI` -> `AITaskSytem` : `OrdersReceiver`) picks a goal from `goals[5]` and `squadAIPackage[5]`, then GOAP builds the chain. [code]
  AI/AITaskSystem.h:160-161
- `TaskPathfinder::solve`; `TaskData` requirements/results; `TaskRepertoire`. [code] AI/TaskPathfinder.h:52, Tasker.h:33-110
- Player orders are `orders`; work is `jobs/permajobs`; engine ranks player orders highest and releases them poorly. [?]
- Squad jobs: `Blackboard::addSquadJob(SquadMemberType,TaskType,subject,pri,weight,targeting,ending,start,end)`, `addRequest`; lists
  `leaderJobs/squadJobs/signalJobs`. [code] Blackboard.h:108-162
- Squad job has `endTime` and end event (TEE_REMOVE_WHOLE_SQUADS). [code] Blackboard.h:113
- `Character::addGoal(t,subject)`, `addJob(t,subj,shift,addDontClear,loc)`, `addOrder(destBuilding,t,subj,shift,clear,loc)`,
  `setDestination(pos,shift)`. [code] Character.h:409-483
- Lua: all bound (B 3277, 10252); callbacks for `addGoal/addJob/addOrder/removeJob`. [code] C
- `AI::setAggressionLevel`, `setManuveringFreedomLevel` (HOLD_GROUND/STAY_CLOSE/ROAM_FAR), `setCenterOfMovement(Target)`. [code] AI/AI.h:205-209
- TaskType values: MOVE_ON_FREE_WILL 1, MELEE_ATTACK 4, ATTACK_ENEMIES 16, RAID_TOWN 18, PATROL 22, ATTACK_TOWN 23, WANDERER 24. [code] E 1025
- TaskType values: MOVE_CUS_ORDERED 29, PATROL_TOWN 36, BODYGUARD 45, TRAVEL_TO_TARGET_TOWN 53, TRAVEL_TO_TARGET_TOWN_FAST 130. [code] E 1025
- TaskType values: TOWN_STALKER 165, HUNTING_BLOODSMELL 176, HUNT_BOUNTIES 204, TRAVEL_TO_TARGET_PACKAGE 215, ASSAULT_FORTIFICATIONS_PREFER_GATES
  270. [code] E 1025
- Other TaskTypes: FIND_AND_KIDNAP, LOOT_THE_DEAD, HUNT_MY_THIEF, FIND_CAGE_AND_PUT_IN_IF_BOUNTY, HOLD_POSITION. [code] E
- `TaskData::isResultsComplete` and `findTarget` are not bound. [code] UnboundReference 517-528
- `addOrder(nil, PATROL_TOWN | HOLD_POSITION, nil, false, true, pos)` is used for ambush squads, behind a crash guard. [?] KMM_Predators
  (no log line shows the order taking effect yet; KMM_Town porters use MOVE_CUS_ORDERED under the shared lock state/probe_addOrder)
- Ambush target is set via `AItarget` of the factory. [game] STATUS
- Other character commands: `attackTarget`, `removeJob`, `clearAllAIGoals`, `reThinkCurrentAIAction`, `Character:setFaction(faction, activePlatoon)`.
  [code] B 3205-3337
- `HUNT_BOUNTIES` goal makes a hunter search targets with `AI::findBounty`. [code] AI/AI.h:403; behavior with `addGoal` [?]
- Vanilla hunters: manhunter patrol / slave hunters (SQUAD_TEMPLATE 63476, 55017), cannibal patrol (2674, Find and kidnap), LOOTING (5201), reavers
  (65273). [game] fcs data via kmod
- Hunters' tasks do not restrict the target to the player. [code] fcs data

## Unloaded platoon behaviour
- Faction ticks `updateUnloadedPlatoons` -> `Platoon::periodicUpdate_unloaded`; characters are not simulated. [code] Faction.h:143, Platoon.h:157
- `UnloadedPlatoonJob`: UPJOB_NONE 0, PATROL_TOWN 1, PATROL_SHORTRANGE 2, PATROL_LONGRANGE 3, GOHOME 4, TRAVEL_TARGET 5, TRAVEL_TARGET_FAST 6. [code]
  E 1799-1805
- Source of the job: active package `unloadedMode`, campaign `getUnloadedPlatoonBehavior/travelSpeedUnloaded`, or `FactionWarMgr::getMyUnloadedAI`. [code]
- When the player approaches `PLATOON_LOAD_DISTANCE`, the squad loads at its current position. [code] Platoon.h:191
- Readable from Lua: `bb:getUnloadedPlatoonJob()`, `warMgr:getMyUnloadedAI(p)`. [code] B
- No callback when an unloaded squad arrives. [code] C
- Zones: 64x64 grid, activated by camera, player character or town (`ZoneActivationType`). [code] ZoneManager.h:80-85,423
- `ZoneMap:isActive()`, `ZoneManager:getZoneMap(pos)`, `getAllActiveZones`; `_activate` not bound. [code] B 14678, UR 559

## Campaigns (FactionWarMgr / CampaignInstance)
- Each faction has `warMgr` with `possibleCampaigns`, `campaignRequests`, `activeCampaigns`, `forces`, `myTowns`, `biomeTerritories`,
  `biomeNoGoZones`. [code] FactionWarMgr.h:19-83
- `campaignRequests` is typed `unknown` in Lua; the queue cannot be read. [code] B 6023
- Territorial campaigns start by themselves: `triggersRandomly_territorial`, `triggerChancePerDay01`, `triggerRangeNear/Furthest`,
  `triggerTargetTechLevel/Population`. [code] Campaign.h:73-82
- Chance per day works only for territorial campaigns. Those with `target characters` hunt the player's characters without a base
  (35 vanilla, e.g. 95483 Empire elite bounty hunter); range near/far is measured from the faction's own towns, so a faction
  with no town within range never starts it (Castaway raid, save 24.11: listed, 0 started). [code] fcs.def; [game] save 24.11
- Start condition: `worldStateRequirements` (WorldEventStateQueryList). [code] Campaign.h:83
- Forces come from towns with population: `getAllTheForces`, `_generateForcesForTown`, `getMyTownsWithEnoughFreePopulation`. [code] FactionWarMgr.h:59
- `Phase`: GATHERING 0, ASSAULTING 1, RETREATING 2, VICTORY 3, ASSAULT_2_HAPPY 4, ASSAULT_2_ANGRY 5. [code] Campaign.h:15-23
- `WarCampaignEnum`: ASSAULT_TOWN 0, CONQUER_TOWN 1, DEFEND_TOWN 2, TRADER_VISIT 3. [code] E 458
- Per-phase packages: `aiPackagesLeader`, `aiPackages[Phase]`. [code] Campaign.h:108-109
- `victoryTriggers/lossTriggers` start follow-up campaigns (chains); `allyTriggers` bring ally help. [code] Campaign.h:110-111
- Data fields: `specificTargetCharacter` (hunt a named character), `specificLeaderCharacter`, `canTalkToBeforeArrival`,
  `getDialogData(EventTriggerEnum)`. [code] Campaign.h
- Data fields: `manPowerMin/Max/LastCount`, `hasSufficientManpower`, `timeWithNoEnemies`, `factionOverride`, `repeatLimit`, `markOnMap`. [code] Campaign.h
- FCS FACTION_CAMPAIGN fields: key, is hostile, target characters, territorial triggers, chance per day, range near/far, repeat limit, num forces,
  travel speed. [code] fcs.def
- FCS references: squads to use, special leader, faction override, dialog announcement, world state, victory trigger, loss trigger. [code] fcs.def
- FCS "target tech level >=" (player town size 0-3) and "target population min" apply only to territorial campaigns. [code] fcs.def
- `triggerCampaign(target,CampaignData*,home)` -> CampaignInstance; `[2]` queues
  `(target,GameData,minTime,maxTime,hometown,forceDuplicate,triggeringFaction)`. [code] FactionWarMgr.h:43-45
- `endCampaign`, `getCurrentCampaign(Platoon*)`, `areAnyHostileCampaignsRunning(playeronly)`. [code] FactionWarMgr.h:36,37,46
- `CampaignInstance`: `changePhase`, `currentPhase`, `victoryEvent/lossEvent`, `addToCampaign`, `getTargetTown`, `leader`, `membersInOrder`. [code]
  Campaign.h:116-198
- Lua bound: B 6023, 6072, 2944, 2993, 3053; `Phase` E 447, `WarCampaignEnum` E 458. No callbacks on phases. [code]
- `triggerCampaign` overload [2] launch from Lua is not confirmed in game. [?] STATUS
- Overload [2] queues, so launching far from the player might work. [?] not tested
- Monologue-triggered campaigns ("trigger campaign" in dialogue) start hunts or revenge for a player without a base; vanilla example "Noble
  interrupted by player". [code] data
- Campaign chains by data: revenge campaigns re-trigger on loss until victory (Kaizo "Flotsam Assault Revenge Moll"). [game] data read via kmod
- Ally help in data: vanilla "Slave raid" has `trigger player ally` -> ally campaigns (key=2 DEFEND_TOWN, not hostile, special leader). [game] data
  read via kmod
- Hostile campaigns by faction state: faction `campaigns` link lists them. [code] fcs data
- Each campaign needs a reachable start or it is empty data. [?] build invariant

## Bounties and hunters (squad level)
- Witnessed crime -> bounty per faction -> guards and `HUNT_BOUNTIES` squads attack, bind and cage the target (`FIND_CAGE_AND_PUT_IN_IF_BOUNTY`).
  [code] AI.h:403
- Other characters see a bounty only above the recognition threshold: `getPercievedBounty(whosLooking)`, `StateBroadcastData.looksLike_bounty`,
  disguise. [code]
- Law faction: `Faction.myLawEnforcementFaction`, `getLawEnforcementFaction()`. [code] Faction.h:123-125
- Details of BountyManager API: see characters.md (Bounty). [code]
- Module hunters: custom hunters are spawned when the player bounty is >=5000, polled every 4 game hours. [game] KMM_Traces BNT, debug.log

## Unique squads and prosperity
- `Faction.diplomatMgr` (`FactionUniqueSquadManager`) holds unique templates: `squads` {template, `desiredNumberToHave`, `respawnTimer`,
  `existingSquadsList`}. [code] FactionUniqueSquadManager.h:29-72
- `chooseRandomSquadToSpawn(time)`, `spawnNewUniqueSquad(template)`, `endOfUniqueSquad` on death. [code]
- `ProsperityManager`: `actualProsperity`, `maxProsperity`; lowered by `notifySquadDefeated(template)` and `notifySpecialNPCDead(npc)`. [code]
  FactionUniqueSquadManager.h:12-27
- `Faction::getProsperityMultiplier()` probably scales spawn size/frequency. [?] Faction.h:66
- Lua: B 5978, 6005, 11251; `UniqueSpawnData.currentNumber()/respawnTimer`. [code]
- FCS FACTION "special squads" gives unique squads, count x faction health. [code] fcs.def
- Elite squads spawn via data (FACTION "special squads" + WORLD_EVENT_STATE lock "player enemy: faction") and via Lua factory. [?] design decision,
  data lock not confirmed
- Whether special squads obey the world-state lock without runtime help is unconfirmed. [?]

## Smells (ZoneSmell)
- Each zone has `zoneSmell` with `SMELL_BLOOD_AND_CORPSES`=1 and `SMELL_EGG`=2 (`SMELL_NULL`=0). [code] ZoneSmell.h:7-12, E SmellType
- Messages: `addSmell(SMELLMSG_CORPSE|BLOOD|EGG,key,pos)`; strength via `increaseRate/decreaseRate`; `getGeneralSmellLevel(type)`. [code] ZoneSmell.h:14-71
- Predators with `HUNTING_BLOODSMELL` (176) score `scoreHuntingBlood/scoreHuntingEggs` and walk to the source via `getSmell(posInOut,type)`. [code]
  AI/AI.h:593-595
- `Blackboard.targetZoneHunting` gives a squad a hunting zone. [code] Blackboard.h:123
- Lua `getSmell` returns the position and loses the strength number. [?] B 14957
- `addSmell` key is userdata (lightuserdata of any object). [code] B
- `addSmell` from Lua crashes the game in ZoneSmell; do not use. [game] project engine-traps list
- Smell data hooks exist in FCS: "blood smell mult"; hunter packages with HUNTING_BLOODSMELL (Symbiosis mod has 6). [game] data read via kmod

## StateBroadcastData
- Each character broadcasts `apparentStrength/actualStrength`, `distress`, `intendsToAttack`, `combatTargetsFaction`,
  `looksLike_bounty/intruder/escapedSlave`. [code] StateBroadcastData.h:31-92
- Also disguise fields and `myPersonality` (PT_HONORABLE, TRAITOROUS, BRAVE, FEARFUL), `isAggressor`. [code]
- Lua: `Character:getStateBroadcast()`, `Platoon:getStateBroadcast()` (B 12705). [code]
- Other AIs decide attack/help from this data. [?] inferred

## Retreat to shelter (hunting world)
- Weak or broken squads should flee to nearest town, outpost or ruin, where vanilla encounters resolve (bar, heal, trade). [?] design
- Candidates for retreat target: `Faction.warMgr:getNearestTown(pos)` / `myTowns` with `townType` in TOWN, OUTPOST, VILLAGE, RUINS. [code] FactionWarMgr.h:57
- `TownList:getRetreatTown` / `getNearestTown(pos,...,RUINS=4)` reachable only via `getSharedKing()`. [?] not exposed to Lua
- Packages worth giving: 14545 and 16849 (retreat), `Leads to` 14499 (hang out in a bar). [?] ARCH
- Safe-town meetings run natively: SIG_AT_SAFE_TOWN, bars, `heals strangers` (21 factions), FIRST_AID between factions. [game] deeds.log 15-16.11, 12 cases
- NPC-NPC capture occurred 8 times in the same log. [game] deeds.log 15-16.11
- Homeless spawn weights by BIOME_GROUP in data: roughly bandits 56%, slavers 15%, cannibals 14%. [game] data weights via kmod
- Synergy hunts (29 campaigns) target only the player. [game] build data

## Callback inventory (squads domain)
- Notify: `Faction::createNewEmptyActivePlatoon`, `destroyPlatoon`, `PlayerInterface::encounterFaction`,
  `ActivePlatoon::_NV_addActiveObject/_NV_removeObject`. [code] C
- Notify: `Platoon::taskIsComplete`, `Platoon::_NV_loadFromSerialise`, `Building::setResidentSquad`, `Character::addGoal/addJob/addOrder/removeJob`. [code] C
- Override: `Platoon::_CONSTRUCTOR`, `Faction::chooseARace`, `Faction::getBuildingReplacement`, `Bounty::_CONSTRUCTOR`,
  `FactionUniqueSquadManager::_CONSTRUCTOR`. [code] C 751-808
- Override: `WorldEventStateQuery::_CONSTRUCTOR`. [code] C 819

## Used by
- KMM_Traces: `createRandomSquad` (temporary roaming squads), bounty polling, hunters.
- KMM_Elite: unique squad factory spawn, allied squads by contract.
- KMM_Conductor: `triggerCampaign` overload [2] near player (CA.try/CA.fire), `createRandomSquad` for contract allies.
- KMM_Siege: `warMgr.myTowns`, spawn via Traces request.
- KMM_Predators: `addOrder` PATROL_TOWN/HOLD_POSITION; `getSquadLeader`.
- KMM_Self: `Blackboard:runAway`, flee scan.
- KMM_Outlaws: `unfairAddToBounty`, `getSquadLeader`.
- KMM_Nemesis, KMM_Fates, KMM_RelicRace: `getSquadLeader`.
- KMM_Native: `faction_force` (raw offsets for active/unloaded platoon lists); `WorldEventStateQuery::isTrue` hook.
- KMM_Veterans: `createRandomSquad` with Vector3 table.

## Conflicts
- Claim A (ai_squads): Blackboard/AIPackage are code-only, "no package is assigned anywhere". Claim B (ARCH 22.11): `replaceAIPackage` ok in game
  ("pkg ok" 15-18.11). Evidence supports B for `replaceAIPackage`.
- Claim A (ai_squads lever 8): `ZoneSmell:addSmell` on battle sites. Claim B (project engine-traps list): `addSmell` crashes the game. Evidence supports
  B [game].
- Claim A (ai_squads): `WorldEventStateQuery::isTrue` hook not confirmed in game. Claim B (world notes): "isTrue hook installed" in log. Both true:
  installation confirmed, effect hits not.
- Claim A (ai_squads): chance per day / territorial campaigns include raids on the player base by size and tech. Claim B (ARCH 18.11): they start
  only when the player has a base nearby. Consistent; B is the stricter reading.
- Claim A (ai_squads lever 6): `Faction::chooseARace` is at C:730. Claim B (current CallbacksReference): `chooseARace` is line 751,
  `Platoon::_CONSTRUCTOR` line 775. Old line cites are stale.
- Claim A (ai_squads): `createRandomUnloadedSquad` status "[?]" and spawn far from player works. Claim B (ARCH 22.11): unloaded packages untested.
  Consistent [?].
- Claim A (ai_squads table): `SquadType` SQ_RESIDENT/SQ_ROAMING without values. Claim B (Enums.h): SQ_RESIDENT, SQ_ROAMING in that order; E SquadType
  gives SQ_RESIDENT=1, so SQ_ROAMING=2. Matches the traces use.
- Claim A (ai_squads): campaigns "in game not confirmed". Claim B (OVERHAUL_PATTERNS): vanilla/mod campaigns exist in data and run in the vanilla
  game. Both true: our launch is unconfirmed, vanilla runs.
- Claim A (ai_squads): BountyManager line refs (:26, :30). Claim B (people.md): `getActualBounty` :66. Header BountyManager.h shows :26
  (getActualBounty), :30 (unfairAddToBounty). people.md line refs are stale.
