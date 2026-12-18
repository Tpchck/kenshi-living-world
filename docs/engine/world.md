---
topic: factions, relations, towns, world event states, biomes/spawns/nests, time, weather, global constants, bounties/prisons/slavery (Kenshi 1.0.65 core)
sources: world.md, ENGINE_MAP.md, OVERHAUL_PATTERNS.md, ARCH.md (19.11 decisions, hunting world), project engine-traps list
last_verified: 2026-11-23
---

# World

> Reference on the original engine, read through KenshiLib, KenshiLua and the game's data. The calls and our old modules named here do not exist on Meitou; its own behaviour: [meitou.md](meitou.md).

Tags: [game] confirmed in game logs/saves, [code] seen in headers/bindings only, [?] unverified.
Lua access: `getGameWorld()` -> `GameWorld`; `.factionMgr:getFactionByStringID(sid)` -> `Faction`. [code] B
C++ globals `ou` (GameWorld), `con` (GlobalConstants), `shou` (SharedKing -> `townList`), `options` are unreachable from Lua. [code] Globals.h:29-36
Paths: K = tools/ref/KenshiLib/Include/kenshi.

## Faction relations
- `FactionRelations::_factionRelations`: map Faction* -> `RelationData`. [code] FactionRelations.h:105
- `RelationData`: `relation` (float), `trustPositives/Negatives`, `percievedStrength`, bools `alliance/peaceTreaty/war/coexists`, `stateVariables`
  map<string,int>. [code] FactionRelations.h:79-96
- No record -> `defaultFactionRelation`. [code] FactionRelations.h
- Methods: `getFactionRelation`, `setRelation`, `affectRelations(Faction*,amount,mult)`, `affectTrust`, `getRelationData`,
  `isEnemy/isAlly/isCoexisting`. [code] FactionRelations.h:30-98
- Methods: `setEnemy`, `declareWar`, `setNoLongerEnemies`, `update`, `getRelationsData(map&)`, `affectReputation(p,amount)`. [code]
  FactionRelations.h:26-66,101
- Lua: `FactionRelations` B 5854-5897; `RelationData` B 5899-5921, all RW. [code]
- `setRelation` from Lua with rollback works. [game] probe in log
- Relation range of the core (ours uses -100..100) is unverified. [?]
- Who writes `percievedStrength` is unknown. [?]
- The engine itself calls `affectRelations(p, FactionEvent, mult)` on attacks, kills, healing, capture. [code] FactionRelations.h:39-56
- `FactionEvent` values: ATTACKED_US_DEFENSIVELY 0, ATTACKED_US_AGGRESSIVELY, DEFEATED_ONE_OF_US_*, KILLED_ONE_OF_US_DIRECTLY 4,
  KILLED_ONE_OF_US_INDIRECTLY. [code] E 1773
- `FactionEvent` continued: EXECUTED_ONE_OF_US, AIDED_US_IN_BATTLE, FIRST_AIDED_US, TAKEN_TO_BED, DEFEATED_AN_ENEMY, KILLED_AN_ENEMY, CAPTURED_US 12.
  [code] E 1773
- Notify `FactionRelations::affectRelations(self, otherFaction, eventType, multiplier)`; observer only. [code] C
- Suppressing the event is impossible; compensate with an opposite delta after it. [code] C preamble
- `playerRank`, `globalReputationTrust`, `globalReputationForBadassery`; dialogue checks via
  `checkStateCondition(DialogConditionEnum,ComparisonEnum,val,yourFaction)`. [code] FactionRelations.h:68,96,97,104
- Semantics of reputation fields are unverified; read first. [?]
- Faction data lives in the save: relations persist, data changes do not reset them. [game] project engine-traps list
- Relations treaty flags (`alliance`, `peaceTreaty`, `war`) are written by modules; effect on engine AI is unverified. [?]

## Faction composition
- `Faction` holds `activePlatoons/unloadedPlatoons`, `factionOwnerships`, `myLawEnforcementFaction`, `_antiSlavery`, `tradeCulture`, `raceSelector`,
  `buildingSwaps`, `spawnTimeStamp`. [code] Faction.h
- Methods: `getFactionSize` :108, `getActivePlatoons/getUnloadedPlatoons` :106-107, `countPopulation(TownBase*)` :81, `getNumPlatoons` :117. [code]
- Methods: `getProsperityMultiplier` :66, `getLawEnforcementFaction` :125, `getBuildingReplacement` :132, `warMgr` :133, `tradeCulture` :134. [code]
- `FactionManager::getAllFactions`, `areAnyHostileCampaignsRunning`. [code] Faction.h:189,194
- Lua B 5673-5779. Callbacks: `Faction::createNewEmptyActivePlatoon`, `destroyPlatoon`, `PlayerInterface::encounterFaction`. [code] C
- Overrides: `Faction::getBuildingReplacement(building,defaultVal)`, `Faction::chooseARace`. [code] C 751-752
- `Faction::destroyPlatoon` callback marks a squad lost. [code] C
- Raw-offset reading of platoon lists by the plugin duplicates Lua `getActivePlatoons/getUnloadedPlatoons`; Lua iteration over unloaded lists untested. [?]
- Faction relations to player may be influenced by data "heals strangers" lists and `faction.campaigns`. [code] fcs data
- `FactionLeader`: `faction`, `biomeTerritory`, `worstEnemy` (RW in Lua), `setNewLeader(Character*)`, `getEnemyMissionTargetList(out,mission)`.
  [code] FactionLeader.h:17-22, B 5803-5819
- Effect of writing `worstEnemy` on missions is unknown. [?]
- Unique NPC state (DEAD/ALIVE/IMPRISONED) lives in a registry tested via `WorldEventStateQuery.uniqueNPCsAre`; no registry write from Lua. [code]
  WorldEventStateQuery.h:9-14,30-31

## Prosperity
- `ProsperityManager{actualProsperity (double), maxProsperity}` inside `Faction::diplomatMgr`. [code] FactionUniqueSquadManager.h:12-27
- `notifySquadDefeated(template)` and `notifySpecialNPCDead(npc)` lower it; `update(time)` presumably restores. [?]
- `Faction::getProsperityMultiplier()`; effect on spawn size/frequency unknown. [?]
- Lua B 11251 (Prosperity), B 5978-6021 (UniqueSquad, `respawnTimer` RW). [code]
- Faction money: `factionOwnerships:getMoney()`. [code] Faction.h:129

## Wars and campaigns
- `FactionWarMgr` per faction; see squads-ai.md (Campaigns) for fields, phases and `triggerCampaign`. [code]
- `FactionWarMgr::periodicUpdate` rolls campaign starts from `CampaignData.triggerChancePerDay01` and range/population/tech limits. [?] FactionWarMgr.h:41
- `nextUpdateTime`, `campaignRequests{timeToStart,data,target,homeBase,enemy,numAttempts}`, `getNearestTown`, `getTownsInBiome`,
  `isBiomeHomeTerritory`. [code] FactionWarMgr.h:57-80
- `FactionWarMgr:getNearestTown` returns `TownBase*`; call `:isTown()` -> `Town*` to read `Town.playerTownLevel`. [code] B 15531, 15351
- Campaign victory/loss triggers chain campaigns (revenge until win). [code] Campaign.h:110-111
- Vanilla wars (e.g. bandits vs hubs) run as `activeCampaigns`; readable from all factions. [code] B 6023
- `CampaignInstance.currentPhase` polled: VICTORY of CONQUER_TOWN is a native capture signal. [?] not tested
- Territory campaigns respect `biomeTerritories` and `biomeNoGoZones` (AreaBiomeGroup lists). [code] FactionWarMgr.h:54-55
- Campaign start by territory/tech/population requires a player base nearby. [game] 18.11 data analysis

## Towns: ownership and occupation
- Owner: `RootObjectBase::owner` (`getFaction()`); faction town list `FactionWarMgr.myTowns`; `TownBase.factionsResidentHere`. [code]
  RootObjectBase.h:72, Town.h:262
- `TownBase::setFaction(faction, ap)` is the direct lever; high risk (shops, guards, save). [code] Town.h:161, B 13612
- Occupation: `TownBase.occupiers`, `addOccupier/isOccupied`, `Ownerships.occupiedTown`, `declareOccupiedTown(t)`, `getOccupiedTownFaction()`. [code]
  Town.h:269-272, Platoon.h:55-72
- `TownBase::hasResidentHQ`. [code] Town.h:179
- `TownList::getAllTownsOf(out,Faction*)` only via `shou` (plugin). [code] Town.h:537-538
- Ownership change by occupation effect on UI/guards: unknown. [?]
- `TownBase:setDead()` (B 13643) destroys a town; irreversible in save. [?]

## Town types
- `TownType`: TOWN_NEST 0, TOWN_OUTPOST 1, TOWN_TOWN 2, TOWN_VILLAGE 3, TOWN_RUINS 4, TOWN_SLAVE_CAMP 5. [code] Town.h:25-37
- `TownType` continued: TOWN_MILITARY 6, TOWN_PRISON 7, TOWN_NEST_MARKER 8, TOWN_POI 9, TOWN_NULL. [code] Town.h:25-37
- Ruins are TOWN records with furniture buildings holding container inventories; they contain loot that vanilla NPCs with LOOTING do not carry away. [?]
- Ruins loot does not refill by itself. [?]

## Town variants and world event states
- `WORLD_EVENT_STATE` is a query, not a stored flag, and is not written to the save. [code] WorldEventStateQuery.h
- Fields: `uniqueNPCsAre/AreNot` (0 dead, 1 alive/ok, 2 imprisoned), `towns` (town state, e.g. DEAD), `isAllyOf`, `isEnemyOf`, `playerInvolvement`.
  [code] WorldEventStateQuery.h:16-42
- FCS offers "NPC is / NPC is NOT", "player ally / player enemy" (v0=1 yes, 0 no), "player involvement", "town okay". [code] fcs.def
- `WorldEventStateQuery::isTrue`; `checkAllStatesInObject(obj, listname)`. [code] WorldEventStateQuery.h:16-58
- Lua cannot set a world state; only inputs (relations, NPC life) can be changed, or `isTrue` replaced by a plugin hook. [code] B 14616, 14641
- Plugin hook on `isTrue`/`getFromData` overrides results by stringID. [game] "WorldEventStateQuery::isTrue hook installed" in log
- Hook hit counts (effect in game) are not confirmed. [?]
- Shared states are read by many records (squad templates, dialogue lines, campaigns); a false override can disable vanilla campaigns. [game] data
  analysis 16.11, 45 states
- 152 vanilla WORLD_EVENT_STATE records. [game] data read via kmod
- States gate: city variants, squad spawn (121 vanilla templates carry `world state`), campaigns (`worldStateRequirements`), dialogue lines. [game]
  data read via kmod
- Town override: TOWN "override town" -> list of TOWN variants; each variant has `faction`, `residents`, `bar squads`, `default resident`, `roaming
  squads`, `loot spawn`, `type`, `world state`. [game] data read via kmod
- Variant conditions combine by AND; `world state` v0=1 must be true, v0=0 must be false. [game] data read via kmod
- Variants chain (a variant can have its own `override town`). [game] data read via kmod
- Engine fields: `Town.replacementTown` (RW), `notifyRepopulation(GameData*)`, `ZoneManager.updatedTownOverrides`, `isMyOldHomeTownStillValid`.
  [code] Town.h:349-353, B 13435/13473
- Current variant is stored as `replacementTown` string in GAMESTATE_TOWN. [game] save read via kmod
- When the engine recomputes the variant (zone unload or timer) is unverified. [?]
- Vanilla example: Admag (Shek) -> variants by "Esata is alive" and "Seto is not alive". [game] data read via kmod
- Spawn by state: SQUAD_TEMPLATE `world state` link (e.g. "dust king ALIVE", "Holy Nation devastated"). [game] data read via kmod
- Dialogue gates: DC conditions and DA actions drive relation changes and campaign starts; vanilla uses them for revenge and visits. [game] data read via kmod
- Replacing town data does not reset cities already in the save. [game] project engine-traps list

## Town alarm, population, residents
- `TownAlarmState`: ALARM_NONE 0, ALARM_INTRUDER 1, ALARM_ESCAPE 2, ALARM_ATTACK 3. [code] E 2589-2592
- `TownBase.alarmState` RW; `getAlarmState/setAlarmState`; `Town.alarms: AlarmManager*` (class undefined). [code] Town.h:125-127,288, B 13665-13666
- Engine resets the alarm by itself (observed with a pulse writer). [game] Siege observation
- Population: `TownBase.population` (lightuserdata, unreadable), `residentsSpawned` RW, `defaultResident`,
  `ResidentData{data,buildingsGood/Bad,count,chance,priority}`. [code] Town.h:261,295-314
- Methods: `Town::chooseResidents`, `chooseBuildingForResident`, `spawnTheBarFlies`, `setZonePopulated`. [code] Town.h:346,367-371
- Respawn of the world: `GameWorld::populateMapArea_nonPermanent(zone,howMany,rePopulationMode)`; `GameWorld.tempSpawnsDisableTimer` RW pauses random
  spawns. [code] GameWorld.h:63,124-125, B 6979, 7071
- Changing `ResidentData.count/chance` applies at next resettlement. [?]
- Ownerships `setHomeTown(t,SquadType)` reassigns a loaded squad's home. [code] Platoon.h:57

## Buildings, storage, production, power
- `StorageBuilding::ConsumptionItem{amount,rate,maxCapacity,item}`; filters `limitedByType`, `specialItemTypesOnly`;
  `Inventory::isLimitedSlotCompatible`. [code] StorageBuilding.h:31-92
- `ProductionBuilding.productionState`: STARVED 0, FULL 1, NORMAL 2, IMPOSSIBLE 3; `getProductionMult`, `getMiningResourceLevel`, `isAnyInputsEmpty`.
  [code] ProductionBuilding.h:58-151
- Power: `UseableStuff.powerOn/_isBroken/hungerRate`; `Town::getTotalPower/getRequiredPower/isBatteryMode`. [code] UseableStuff.h, Town.h:426-439
- Turret: `TurretBuilding.gunClass`, `operate`, `calculatePowerMult`. [code] TurretBuilding.h
- Gates: `GatewayBuilding`, `Town.gates`, `gatesAllClosed`; doors: `DoorStuff` lock/unlock/open/close/broken, `gateCode`. [code] GatewayBuilding.h,
  DoorStuff.h
- `Building::isBroken/setBroken`; swaps via `Faction::BuildingSwaps/getBuildingReplacement`. [code] Building.h
- Lua: B 12778, 11139, 13924, 7136, 5557, 2442. [code]
- Callbacks: `ProductionBuilding::_NV_operate`, `FarmBuilding::eat`, `TurretBuilding::_NV_operate`, `Building::_NV_setBroken`, `DoorStuff::lockDoor`. [code] C
- Callbacks: `Building::_NV_setFaction`, `Building::_NV_notifyEffect` (weather on building), `Building::_NV_onBuildingLoaded`. [code] C
- Override `Ownerships::canIUseThisBuilding`. [code] C
- Writing a loaded production building's input `ConsumptionItem.amount` turns `productionState` to STARVED; only loaded buildings; effect [?]
- `Building:getInventory` / `Inventory:addItem` fill shop and storage inventories from Lua. [game] KMM_Stock
- Sphere query chain `getObjectsWithinSphere` -> `Hand:getBuilding` -> `getInventory` works on shops and storages. [game] KMM_Stock
- Whether ruin furniture is returned by the sphere query with type BUILDING=0 is unverified. [?]
- Whole-stack `addItem` quantity semantics unverified. [?]

## Prices and law
- Price = base x `Town.tradeGoodsMults[item]` (`getLocalTradePriceMult`) x faction `TradeCulture` x global `PRICE_*`; order unknown. [?]
  Town.h:376-377,474-475
- `TradeCulture.tradeGoodsMults`, `illegalItems`, `forbiddenItems`, `illegalBuildings`, `happyBuildings`; `TownBase::isIllegal(Item*)`. [code]
  TradeCulture.h:13-22, Town.h:153
- Lua: `tradeGoodsMults` RW map GameData -> float (B 13464, 13823); `TradeCulture` B 13812; `isIllegal` B 13607. [code]
- Indexing the userdata map by GameData key from Lua is untested. [?]
- `Platoon.priceMultWhenITrade` per trader works. [game] KMM_Traces
- Override `Platoon::iBuyIllegalGoods`, `iBuyStolenGoods`, `InventoryItemBase::getValueSingle(isPlayer,default)`. [code] C
- `Town.tradeCulture` -> `TradeCulture` per town. [code] Town.h:475

## Loot and ruins data
- TOWN link `loot spawn` -> VENDOR_LIST (val0..val1 maybe min..max picks; `items` val0 weight; `items count`, `money item prob/min/max`). [?] gamedata.base
- 'bandit camp loot' 2..11 and 'nest loot items' use this. [game] data via kmod
- Engine: `Town::distributeArtifacts` (protected), `Town.artifacts`, `addArtifactItem`, `spawnDebris(...,spawnItems)`,
  `Inventory::fillFromVendorList(GameData*,Faction*)`. [code] Town.h:246,275,276,292, Inventory.h:134
- Storage BUILDING "Storage: X" has `functionality`=Resource storage, `limit inventory` -> ITEM, `itemtype limit`; accepts only its material. [game]
  data via kmod
- Whether loot spawn respects the storage filter is unverified. [?]
- A loot spawn is generated once when a zone is first populated; new data affects only new zones/new games. [?]
- Town container fill (02.12, fcs.def and data): a building's containers take the list of its squad, SQUAD_TEMPLATE `vendors`
  (v0 share), with `vendors fill total amount` (default 15, total maximum of items) and `vendors refresh time` (24/96 h). The
  FACTION `item spawns *` fields are only the fallback ("overridden if the squad has a vendor list", fcs.def:1019-1024). Resident
  squads carry "house contents" 42076-rebirth.mod (18 non-trader templates: Civilian family UC 54022, shek resident 51317,
  farm village residential 43930). [data] VENDOR_LIST `items count` (default 40) caps by space. [data]
- "all trade goods" 1013-gamedata.base: linked by no record; its name stands once in kenshi_x64.exe among the TOWN loader
  strings, so it is likely the engine's last fallback, found by name (never rename it). [?] Engine: Inventory::fillFromVendorList
  (one list or a list of lists), ActivePlatoon::refreshInventory(firstTime). [headers]
- Skeleton or bandit residents do not disable loot. [?]

## Biomes, homeless spawns, nests
- `AreaBiomeGroup` is the biome area class; `Platoon.get/setRoamingMapArea`, `FactionWarMgr.biomeTerritories`, `biomeNoGoZones`, `getTownsInBiome`.
  [code] Platoon.h:161-162, FactionWarMgr.h:54-58
- Biome spawns create roaming squads via `AreaSector`/`currentSpawnArea` and `ZoneManager::spawnChecksUpdateThreaded`. [code] Platoon.h:181, ZoneManager.h:348
- FCS BIOME_GROUP has "homeless spawns" with weights per squad template; vanilla hunter squads sit in these lists. [game] data via kmod
- Weighted by sum: ~56% bandits, ~15% slavers, ~14% cannibals in homeless spawns. [game] data weights, 22.11
- Vanilla spawns use weights 63476, 55017 (manhunter/slaver), 2674 (cannibal), 5201 (looting), 65273 (reavers). [game] data via kmod
- Nest towns: TownType TOWN_NEST (0) and TOWN_NEST_MARKER (8); `GameplayOptions.numNestsMult`. [code] Town.h:25-37, GameplayOptions.h
- 'nest loot items' lists exist for nests. [game] data via kmod
- Zones: 64x64 grid, `ZoneManager` via `GameWorld.zoneMgr`; `ZoneMap` per zone. [code] ZoneManager.h:423
- Zone activation by camera, player character or town (`ZoneActivationType`). [code] ZoneManager.h:80-85
- Unloaded zones/ruins are not held in memory by the core. [?]

## Time and speed
- Game time: `GameWorld::getTimeStamp_inGameHours()` -> `TimeOfDay.time` (hours, double). [code] GameWorld.h:238, util/TimeOfDay.h
- `getTotalDays/Hours`, `addHours`, `timeOfDayHasPassed`, `getLengthOfHourInRealSeconds`. [code] GameWorld.h:234-239
- `getTotalDays` readable from Lua. [game] Conductor game_day
- Speed: `setGameSpeed(speed,click)`, `get/setFrameSpeedMultiplier`, `togglePause/isPaused`. [code] GameWorld.h:126-131
- `GameWorld::dailyUpdates()`; contents unknown. [?]
- Hour of day = `getTotalHours() % 24`; where midnight falls unverified. [?]
- Light: `getLightLevel(pos,floor,inside)`. [code] GameWorld.h
- Lua: B 6972-7115, 13219-13250. [code]

## Weather
- `WeatherSystem::getInstance()` -> `ActiveRegionWeather` -> `weatherInstance` -> `weather`. [code] Weather.h:201,214
- `WeatherRegion{seasons,currentSeason,currentSeasonIndex/EndDay,weatherInstance}`; `WeatherInstance{weather,strength,windSpeed,wetness}`. [code] Weather.h
- `Weather.affectCharactersType`: WA_NONE 0, DUSTSTORM 1, ACID 2, BURNING 3, GAS 4, RAIN 5; `affectCharactersStrength`, `wetness`, `dust`. [code] Weather.h
- `WeatherSystem`: `currentRainValue`, `currentWindValue`, `globalWetness`, `heatHazeValue`. [code] Weather.h
- `GameWorld::getWindSpeed(pos)`. [code] GameWorld.h:135
- Weather is readable from Lua (B 14535-14600), not writable (`addWeatherEffect` needs userdata; `weatherUpdated` listener unbound, UR 384). [code]
- `WeatherRegion` is created per `AreaBiomeGroup`. [code] PhysicsCollection.h:67,86

## Global constants and options
- `GlobalConstants` (`con`): `PRICE_GLOBAL_MULT`, `PRICE_*`, `TRADE_PROFIT_MARGINS`, `FOOD_PRICE_MULT`; XP `EXPERIENCE_GAIN*`, `XP_*`,
  `EXPERIENCE_CURVE`. [code] GlobalConstants.h:4-106
- Also `STARVATION_TIME_HRS`, `BED_HUNGER_RATE`, `PRODUCTION_MULTIPLIER`, `BUILD_SPEED_MULTIPLIER`, `RESEARCH_RATE`, `MAX_SQUAD_SIZE`, `MAX_SQUADS`,
  `MAX_FACTION_SIZE`. [code]
- Also `PRISON_TIME_MULT`, `attackDiplomats`. [code]
- Class bound in Lua with RW fields (B 7219) but no instance reachable. [code]
- `GameplayOptions`: `deathFrequency`, `numNestsMult`, `productionSpeed`, `researchSpeed`, `buildingSpeed`, `hungerTime`, `globalDamageMultiplier`,
  `banditsLootPlayer`, `animalsEat`. [code] GameplayOptions.h:5-24
- Live `GameplayOptions` exists only in `SaveInfo.advanced` and `NewGameOptionsWindow::setOptions`; no global. [?] SaveInfo.h:7-27
- Callback `NewGameOptionsWindow::setOptions` gives the object in the new-game menu only. [code] C
- Changes to constants affect the whole world, not per town; must be re-applied after load (not saved). [?]
- FCS CONSTANTS holds `SKILL_DIFFERENCE_XP_RATIO_MULT_BONUS`, `XP_HIT_*`; build sets them in a KMM mod. [game] KMM_Fix data

## Bounties, prisons, slavery (world level)
- Bounty is per faction; law faction collects; hunters and guards act on it. See characters.md (Bounty) and squads-ai.md. [code]
- Prison time from sentence length x `PRISON_TIME_MULT`; `getPrisonSentenceInHours(bounty)`. [code] BountyManager.h:96-98
- Prisons are TOWN type TOWN_PRISON (7); slave camps TOWN_SLAVE_CAMP (5). [code] Town.h:25-37
- Escape or free-slave events raise `ALARM_ESCAPE`. [?] design intent; engine behavior unverified
- Slavers: `SIG_SLAVER_SHIP_TO_WORKCAMPS`, `SIG_GATHER_UP_ALL_LOCAL_PRISONERS`; `_antiSlavery` faction field. [code]
- Dialogue/crime enums for slavery: see characters.md (Capture, chains, slavery). [code]

## Used by
- KMM_Conductor: `setRelation`, treaty flags, `triggerCampaign`, `game_day`, ws variants via KMM_Native.
- KMM_Native: `WorldEventStateQuery::isTrue` hook (`ws_set`), `faction_force`, `kmm_ws_lut.lua`.
- KMM_Siege: `TownBase.alarmState` pulses, `warMgr.myTowns`.
- KMM_Traces: `priceMultWhenITrade`, `myLawEnforcementFaction`, TGM read probe.
- KMM_Stock: shop/storage inventories via `Building:getInventory`.
- KMM_Town: `ProductionBuilding` work detection, inventories.
- KMM_Outlaws: `myLawEnforcementFaction`.
- KMM_RelicRace: ruin loot (sphere query -> inventory), relic world states.
- KMM_Tempo: game time/pause.
- Build streams (tools/streams fix.py `ruins_fill`): TOWN `loot spawn` data for ruins.

## Conflicts
- Claim A (ai_squads): the `isTrue` hook is not confirmed in game. Claim B (world.md): hook installed, logged. Both true: installed confirmed, effect
  unconfirmed.
- Claim A (world.md): `Phase` and `WarCampaignEnum` numbering from E:447/458. Claim B (ai_squads): same enums cited without values. Consistent.
- Claim A (world.md): faction strength is read by plugin `faction_force` via raw offsets. Claim B (ai_squads): Lua
  `getActivePlatoons/getUnloadedPlatoons` make it redundant. Unresolved; both are 1.0.65 (currentVersion.txt); a one-line log of the Lua iteration decides [?].
- Claim A (world.md): `setRelation` works in game (probe with rollback). Claim B (engine-traps list): relations live in the save. Consistent: writes persist.
- Claim A (ENGINE_MAP/OVERHAUL): world states are not stored in the save. Claim B (world.md): town variant stored as `replacementTown` in
  GAMESTATE_TOWN. Consistent: the state is a query, the chosen variant is saved.
- Claim A (world.md lever list): `TownList` reachable only via `shou` (plugin). Claim B (ARCH hunting world): `getSharedKing()` gives
  `TownList:getRetreatTown`. Binding existence of `getSharedKing` unverified; B is the unproven one.
- Claim A (world.md): "Siege after ALARM_ATTACK pulses, engine resets it". Claim B (world.md lever): "ALARM_INTRUDER/ESCAPE on events" untested.
  Pulse observation [game]; INTRUDER/ESCAPE use [?].
- Claim A (world.md): campaigns respond to base size via tech/population. Claim B (ARCH 18.11): only with a player base nearby. B is stricter; both
  rely on fcs.def.
- Claim A (ai_squads): addSmell usable on battle sites. Claim B (engine-traps list): addSmell crashes. Evidence supports B; do not use.
