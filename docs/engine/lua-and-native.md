---
topic: KenshiLua runtime (sandbox, callbacks, threading, handles), confirmed/unconfirmed call ledger, KMM_Native plugin (hooks, RVAs, exports, build)
sources: early notes on the call ledger, engine map, plugin and toolchain facts, live rules and engine traps (merged into this file; older copies in git history); docs/architecture.md (call classes)
last_verified: 2026-11-23
---

Tags: [game] trace of a successful pass in a game log; [code] present in a binding/header/doc with matching signature; [?] no trace or semantics unknown;
  [bad] refuted.
Docs: B = BindingsReference.md, C = CallbacksReference.md, Cn = ContainersReference.md, D = DialogueScriptingBridge.md, E = EnumsReference.md, U =
  UnboundReference.md (KenshiLua workshop docs).
Call class: Ch = read only; Pr = vanilla lever (relations, AI package, campaign, bounty, world state, speed, flee); Mu = object mutation (items, spawn,
  faction/name change); Own = our own world model.

## 1. KenshiLua environment
### 1.1 Sandbox and publication
- Scripts `<mod>/scripts/init/*.lua` load at start; log in `KenshiLua.log` of the workshop mod folder [game].
- Every init script runs in its own sandbox: a module is invisible to others unless published with `rawset(_G, "KMM_X", M)` [game]; stubs do not catch a
  missing publication.
- Read others' globals with `rawget(_G, ...)`; a missing engine global (e.g. ManagementScreen) is a logged miss, not a reason to self-disable [code: rule].
- `require`/`dofile` work inside the mod's `scripts/` [game: data modules]; shared data via `_G.X = _G.X or {}` [code: D].
- `loadstring` is limited, so state is read with our own parser [?].
- Main chunk has a 200-local limit [code: Lua 5.1 limit, noted in our runtime].
- `io.open` writes files (chronicle, debug.log) from inside functions [game]; the linter forbids `io.open`/`os.*` at top level except the native adapter,
  `data_string`, and unguarded handlers.
- Lint (tools/build/lua_lint): top-level `Events.on` only for GameWorld::charsUpdate, PlayerInterface::serialise, PlayerInterface::loadFromSerialise,
  Character::_NV_hitByMeleeAttack, MyGUI::Gui::eventFrameStart [code].
- Second argument of every `Events.on` must be `guarded(...)`; other events register inside a function from the first tick or are added to
  `ALLOWED_TOP_EVENTS` [code].
- Engine containers are userdata: `pairs/ipairs/#/toTable` work; `next()` raises; never create a container each tick [game].
- A Lua table `{x,y,z}` is accepted as Vector3 for `createRandomSquad` [game]; for `addOrder`/`amputate` [?].
- Out-parameters passed by reference are omitted in B: `getObjectsWithinSphere` is documented with 5 args, real call `(out,pos,r,type,max,skip)` [game].
- Methods of an ancestor work on a descendant (`RootObjectBase:getFaction` on Character) [game: brawl logs].
- Faction has no `getGameData`; use `f:getData()` or `f.data` [game]. RootObject has no `isAShop`; go `getHandle():getBuilding()` [game].
- Globals `getGameWorld()`, `getPlayerInterface()` (not in B, string in DLL), `KenshiLua.log(s)`, `Events.on/off`, `lektor.new("RootObject*")` [game].
- Global `kenshi` (D) does not exist [game]; `getSharedKing/getGlobalConstants/getOptions/getInputHandler` strings are in KenshiLua.dll, not in B [?].
- Enum globals `TaskType`, `MessageLogColor`, `CharacterPerceptionTags_LongTerm`, `itemType` [code]; use in game [?].

### 1.2 Callbacks
- Two kinds: Notification (`Events.on(name, fn(self,...))`, `return false` stops later Lua handlers, never interrupts the engine) and Override (a non-nil
  value of the right type replaces the engine result; nil keeps `defaultVal`) [code: C].
- `Events.off(id)` removes; do not keep pointers from a callback between ticks (object may die): store `hand`/ID [code].
- Threading (C): the Lua runtime is single-threaded; handlers run only when the engine raises the event on the Lua owner thread [code].
- Events raised on worker threads: a handler registered the usual way is skipped (Notification) or the engine keeps its default (Override); the log
  warns once per event ("raised on a game worker thread ... none is registered"). Register `Events.on(name, fn, { workerThread = true })` (only for events whose
  entry in the CallbacksReference of the Lua plugin says "Worker threads: supported") and the handler runs for calls from both threads, one at a time. Such a
  handler may only read its arguments, compute, write plain values (names, `hand:toString()`, numbers) into its own Lua tables and log; it must change no game
  state and touch no interface; objects may be gone later, so keep handles, not objects; keep it O(1) (the game waits). To act, queue and drain on the main
  thread (bounded queue, count drops). Used by Deeds (affectRelations, notifyCrimeWitnessed), Outlaws b1 (notifyCrimeWitnessed), Conductor (`_NV_hitByMeleeAttack`:
  `KC.on_hit_w` queues, `KC.hit_drain` acts), Diplo (`Dialogue::_checkCondition`, reads only), Self (`MedicalSystem::canGetUpWakeUp` override, reads only), Nemesis (`CharStats::xpFirstAid` queues debts, `xpLockpicking` keeps a timestamp); signs in docs/modules/runtime/deeds.md [code, not yet seen in game].
- Checks: tools/build/lua_lint.py rule `worker_event` requires `{ workerThread = true }` (or a `-- main: why` mark on the call) for every event the CallbacksReference marks "Worker threads: supported"; rule `worker_mutator` forbids engine mutators (addItem, setMoney, affectRelations, ...) inside an inline workerThread handler; tools/session_report.py turns each "worker thread ... no handler / none is registered" line of KenshiLua.log into an ERROR line. Test: tools/test/test_lint_rules.py.
- Proof: `MedicalSystem::canGetUpWakeUp` runs on a worker thread; the Lua override saw only main-thread calls and zero asks during 7 holds -> answered
  natively (ko_hold) [game].
- `_NV_*` = hook on the non-virtual body of a virtual method; behaviour not described in C; may not fire if a subclass overrides [?]; only
  `Character::_NV_hitByMeleeAttack` confirmed [game].
- Hot callbacks (`hitByMeleeAttack`, `_NV_takeMoney`, `xpFirstAid`, Inventory section callbacks) must be O(1) and in `guarded` [code].
- Override constructors (`Platoon::_CONSTRUCTOR`, `ActivePlatoon::_CONSTRUCTOR`, `ShopTrader::_CONSTRUCTOR`) can replace the created object: do not touch
  without need [code].
- Counts in docs: 663 notification + 212 override callbacks (later doc: 702 notification) [code].
- Events used and their state:
  - `GameWorld::charsUpdate (self)` tick [game]; `PlayerInterface::serialise/loadFromSerialise` [game: told-list saved and read back].
  - `Character::_NV_hitByMeleeAttack (self,cutDir,damage,attacker,attack,comboID)` [game: brawl lines].
  - `CharStats::xpFirstAid (self,patient,time,medicStat)`, `CharStats::xpLockpicking (self,lockLevel,success)`, `Character::setChainedMode
    (self,on,ownerHandle)`, `ForgottenGUI::showTradeWindow (self,a,b,type)`: registration [game], firing [?].
  - `MyGUI::Gui::eventFrameStart (time)` [?].
- Wanted but absent as callbacks: who-killed-whom (use `lastGuyWhoDefeatedMe`), mercy, character/squad unload, cage state, crossbow shot, end of KO [code].
- Detect-act events [code]: `MedicalSystem::knockout(self,skill)` (self.me), `Character::declareDead`, `Character::_NV_ImStealingDoYouNotice`,
  `Item::_NV_notifyTheftFrom`, `Character::changeSlaveOwner`, `PlayerInterface::recruit`.
- More [code]: `ActivePlatoon::_NV_removeObject/_NV_addActiveObject`, `Character::_NV_setFaction`,
  `FactionRelations::affectRelations(self,other,eventType,mult)`, `BountyManager::notifyCrimeWitnessed`, `PlayerInterface::encounterFaction`,
  `Character::pickupObject/getPickedUp`.
- More [code]: `Faction::createNewEmptyActivePlatoon/destroyPlatoon`, `PlayerInterface::createSquad`, `Character::_NV_init`,
  `Character::_NV_loadFromSerialise(PostCreationStage)`, `Building::_NV_setFaction/_NV_onBuildingLoaded`.
- More [code]: Overrides `Character::_NV_isItOkForMeToLoot`, `CharStats::getStat(statType,unmodified,defaultVal)`, `MedicalSystem::canGetUpWakeUp`,
  `Faction::chooseARace`, `Platoon::iBuyStolenGoods/iBuyIllegalGoods`, `InventoryItemBase::getValueSingle`.

### 1.3 Handles, identity, pcall
- Wrap every engine call in `pcall`; `rawget(_G,...)` for optional globals [code: rule].
- Character/platoon keys: `hand:toString()` [game]; `tostring(hand)` is not allowed; `hand` members `fromString`, `getCharacter`, `getPlatoon`, `getTown`,
  `getBuilding`, `isValid`, `isNull`, `setNull` [code].
- `createRandomSquad` rejects a nil hand ("KenshiLua.hand expected"); make an empty hand with `setNull()` on a copy of a carried-object/slave-owner hand
  [game]; `createItem` takes nil hand [game].
- `RootObject:getInstanceID()` -> `InstanceID{uid,baseIndex,modIndex,modified}`; `GameSaveState.instanceID` is the same string [code].
- Re-find a loaded character: scan `getCharacterUpdateList()` comparing `getInstanceID().uid`, or `getCharactersWithinSphere`; unloaded characters cannot be
  found from Lua [code].
- `Character:getIDForMemoryTagging()` is the vanilla long-memory key [code]; `GameData.stringID` of a unique NPC = identity, of a random one = shared template
  [code].
- A change of squad leader is not death; check death by the character handle [game: rule].
- Never call `addSmell` (crashes in ZoneSmell) [game].
- Pointer fields: `Character.medical` is a member by value; write through `getMedical()` (pointer) [code].
- Game time: `getGameWorld():getTimeStamp_inGameHours():getTotalDays()` [game]; `getTotalHours()` [code].
- `GameData.sdata` is a string map (see items-trade-dialogue-saves.md section 10.2); read cut at 4095 bytes [game].
- KenshiLua cannot create Tasker or AIPackage objects (no constructors) [code]; unloaded squads are driven by the engine via UnloadedPlatoonJob [code].
- No registry of unique-NPC alive/imprisoned state in Lua or headers [code].

## 2. Call ledger (confirmed vs unconfirmed)
Columns: call | class | status | evidence | used by. Status [game]/[code]/[?]/[bad]. "Records only" = confirmed only by project notes, not a surviving log.
Evidence abbreviations: "brawl", "restock", "Gov snapshot", "trace column" are log marker names of our modules.

### 2.1 Globals and entry points
| call | class | st | evidence | used by |
|---|---|---|---|---|
| getGameWorld() | Ch | game | all modules; B/Cn | all |
| getPlayerInterface() | Ch | game | not in B, string in DLL; Envoy Seal, HUNGER calibrated | Conductor, Nemesis, Traces, Tempo |
| KenshiLua.log(s) | Ch | game | [KMM_*] lines in KenshiLua.log | Native, Rumors, Conductor |
| Events.on / Events.off | Pr | game | C | all |
| lektor.new("RootObject*"), :clear() | Ch | game | restock shop | Stock |
| require("kmm_native") / package.loadlib(dll,"luaopen_kmm_native") | Ch | ? | module registered; no Lua call logged; loadlib untested | Native adapter |
| ManagementScreen.getSingleton():addMessage(owner,msg,color) | Mu | game | nemesis.log "chronicle: addMessage ok" (17.11), rumors.log "journal: addMessage ok" | Nemesis, Rumors |
| currentDialogue / currentDialogueLine | Ch | game | Diplo "decision ... trade -> counter_l" | Diplo |
| kenshi.checkLuaScriptReferences() | Ch | bad | global `kenshi` absent | Diplo (lookup) |
| getSharedKing, getGlobalConstants, getInputHandler, getOptions | Ch | ? | strings in DLL, not in B | none |

### 2.2 Methods (by use)
| call | class | st | evidence | used by |
|---|---|---|---|---|
| getPosition, getAllPlayerCharacters, getData, getGameData, getInventory | Ch | game | brawl near; Envoy Seal; trace column; restock | most modules |
| isDead, isDown, isUnconcious, isInCombatMode, isPlayerCharacter, isAnimal, getRace | Ch | game | Gov snapshot; brawl; fearless | Gov, Self, Conductor |
| getHandle, getName, getFaction, getPlatoon, getPlatoonStringID, getIsTrader | Ch | game | stock key, null_hand; squad key; restock trader | many |
| getFactionByStringID, getTimeStamp, getTimeStamp_inGameHours, getTotalDays | Ch | game | trace column; [day N] in logs | Conductor, Gov, Traces |
| getCurrentTownLocation, getCharacterUpdateList, getBlackboard, getStats, getMedical | Ch | game | restock; Gov; flee:; HUNGER | Gov, Self, Tempo |
| getSquadLeader, getTotalHours, getActivePlatoon, getBody, getCurrentAction | Ch | ? | no trace | Fates, Nemesis, Outlaws, Ore, Town |
| Platoon:getSquadLeader | Pl | game | outlaws.log 17.11 "native bounty ok on <leader>", nemesis.log 24.11 leader lines | Outlaws, Nemesis, Traces rekey |
| isUnique, getOwnerships, getMoney, getRelationData, getFactionRelation, lineOfSightCheck | Ch | ? | no trace | Conductor, Gov, Traces, Tempo |
| getMovementSpeed, getMovementSpeedOrders, getMovementSpeedInjuryMultiplier, getTotalWeight | Ch | ? | no trace | Tempo |
| getCurrentWeatherAffectStatus/Strength, getValueSingle, getSpeaker, getOriginalGameData | Ch | ? | no trace | Traces, Diplo, Town |
| getStringID (DialogLineData), Dialogue.me | Ch | game | Diplo decision (bridge) | Diplo |
| getNearestTown (FactionWarMgr, 1 arg), FactionWarMgr.myTowns | Ch | ? | TownList variant (5 args) unreachable; returns TownBase*, call :isTown() -> Town for playerTownLevel | Conductor, Siege, Traces, Elite |
| getBuilding, getTown, hasFaction, isAShop, getObjectsWithinSphere (6 args) | Ch | game | restock shop in <town> | Stock |
| getProductionBuilding, isValid, key(), isTown, isResident, isATrader, getItem | Ch | game | stock.log "U3 town=… starved=0/6" (15.11: production buildings found through it), Town craft cycles | Ore, Town, Diplo |
| toString (hand key) | Ch | game | hand keys in logs | Ore, Stock, Town |
| getAllItems, getNumItems, removeItemAutoDestroy, removeItemDontDestroy_returnsItem, tryAddItem | Mu | game | restock; Town cycle | Stock, Town, Diplo |
| createItem (hand nil ok), addItem | Mu | game | Envoy Seal; restock +N | Conductor, RelicRace, Diplo, Stock |
| equipItem (Inventory 1 arg / Character 2 args) | Mu | ? | no trace | Conductor, RelicRace, Traces |
| createRandomSquad (15 args, AItarget hand required) | Mu | game | trace column/band/caravan | Conductor, Traces, Elite |
| setName | Mu | ? | no surviving trace | Fates, Nemesis, Outlaws |
| setChainedMode(on, ownerHand) | Mu | ? | our owner = the prisoner himself; call fires `Character::setChainedMode` (guard flag) | Conductor |
| isChained() | Ch | bad | no such method; field `isChained`, method `isChainedMode()` | Conductor (probe) |
| declareDead, uniqueStateUpdate | Mu | ? | no trace | Conductor, Traces, Tempo |
| setRelation(f,v) | Pr | ? | records only (probe) | Conductor |
| declareWar, setNoLongerEnemies, RelationData.alliance/peaceTreaty/war (RW) | Pr | ? | no trace; war cascade to allies unknown | Conductor |
| triggerCampaign (overload [2], 7 args) | Pr | ? | no trace; itemType FACTION_CAMPAIGN 93 | Conductor |
| runAway (Blackboard) | Pr | game | flee: lines | Self |
| Platoon.speedOverride RW, CharStats.moveSpeed RW | Pr | game | npc_set=...; min_speed_mult=0.88 (read back) | Tempo |
| MedicalSystem.hunger/fed RW (via getMedical) | Pr | game | HUNGER probe hunger=... fed=... (scale ~300; direction in calibrations mixed) | Tempo, Conductor |
| calculateHungerMult | Ch | game | HUNGER probe magic= | Tempo |
| Platoon.priceMultWhenITrade RW | Pr | game | write ran before the TGM probe | Traces |
| Town.tradeGoodsMults | Pr | bad | receiver is TownBase in our code; field exists on Town only; probe saw no home town | Traces |
| Ownerships._homeTown | Ch | ? | returns TownBase (`:isTown()` first) | Traces |
| Ownerships:setHomeTown(TownBase,SquadType), addMoney | Mu | ? | addMoney records only | Traces, Tempo |
| Character:addOrder(dest,t,subject,shift,clear,loc) / OrdersReceiver:addOrder(t,hand,loc,clearOld,shift) | Pr | ? | shift/clear order reversed | Predators |
| attackTarget | Pr | ? | no trace | Traces |
| unfairAddToBounty(f,amount); crimes:_getHighestBountyFaction/getActualBounty/getTotalBounty | Pr | game read / ? write | bounty_hunt reads | Outlaws, Traces |
| TownBase:setAlarmState / alarmState | Pr | ? | no trace | Siege |
| ActivePlatoon:refreshInventory(bool), Platoon.traderInventoryRefreshTime | Pr | ? | engine refresh under guard seen in restock | Stock |
| rememberCharacter(who, tag) | Pr | ? | two overloads by enum type; integer may bind to ShortTerm; verify with getCharacterMemoryTag | Nemesis |
| say(s) | Mu | game | say=ok x16 (bubble visibility ?) | Rumors, Nemesis |
| sayALine | Mu | ? | no trace | Nemesis |
| showPlayerAMessage_withLog | Mu | ? | no trace | Diplo, Rumors |
| MedicalSystem.knockoutTimer/unconcious (write on ch.medical) | Pr | ? | written on a by-value copy; use getMedical() | Self |
| amputate(RobotLimbs::Limb,bool,Vector3) | Mu | ? | data path via LOCATIONAL_DAMAGE preferred | Veterans |
| setSlaveState / isSlaveOf | - | bad | belong to `ch.stateBroadcast`, not Character | none |
| getFirstOrder / clearOrders | - | bad | belong to OrdersReceiver, not Ownerships | none |
| sdata:toTable(), :size(), :has() | Ch | game | told-list loaded via toTable | Conductor, Rumors |
| sdata[key] read/write | Mu | game | Rumors; Conductor via parts (read cut 4095) | Conductor, Rumors |
| GameData.data_string | - | bad | attempt to index field | none |
| toString on hand keys | Ch | game | hand-keys | Ore, Stock, Town |

### 2.3 Fields
| field | class | st | evidence | used by |
|---|---|---|---|---|
| GameWorld.factionMgr, .gamedata, .theFactory | Ch | game | trace column | Conductor, Traces |
| Faction.data (f:getData() or f.data) | Ch | game | brawl, fearless faction | Conductor, Self |
| Faction.warMgr (getNearestTown, myTowns RW lektor) | Ch | ? | no trace | Conductor, Siege, Traces, Elite |
| Faction.relations (setRelation/declareWar/getRelationData) | Pr | ? | probe records only | Conductor |
| Faction.myLawEnforcementFaction | Ch | ? | no trace | Traces |
| Character.crimes (BountyManager) | Ch | game | trace bounty_hunt | Traces, Outlaws |
| Character.isOnScreen | Ch | ? | no trace | Conductor |
| CharStats.me (in xpFirstAid callback) | Ch | ? | no trace | Nemesis |
| Platoon.squadTemplate.stringID, Platoon.isDead, ActivePlatoon.me, .isPlayer | Ch | game (`ap.me`) / ? | Gov snapshot | Gov, Fates, Outlaws, Elite, Tempo |
| InventoryItemBase.quantity / isEquipped | Ch | game | restock | Stock, Traces |
| GameData.stringID / .name | Ch | game | everywhere | all |
| RaceData.robot, race.data.name | Ch | game | fearless (robot), (race:...) | Self |
| TownBase:hasGates(), getPositionOutsideTownGates(dist), getRadius(), getPosition(), getName() | Pr | ? | KenshiLua docs B:15417-15568 only; first call in T-007 (KMM_Traces gate_point, probe "town_gate", lock around every call, only for towns in the loaded area); meaning of `dist` and the result for a town without gates unknown | Traces |
| Tasker.subject (hand) | Ch | ? | no trace | Ore, Town |
| ProductionBuilding._resourceMiningLevel RW | Pr | ? | engine analysis supports; "nodes in state=0" in all sessions | Ore |

## 3. Engine API facts for actions (from docs)
- `createRandomSquad` argument order (15 args), returns Platoon [game]:
  `(faction,position,homeTown,maxnum,home,squad:GameData,ownr,maparea,_activePlatoon,permanentsquad,`
  `AItarget:hand,targetTown,sizeMultiplier,squadType,isJustARefresh)`
- Our working call: AItarget = player handle, squadType = 2 (SQ_ROAMING), sizeMultiplier 1.0 sends a squad to the player [game].
- `squad` = SQUAD_TEMPLATE GameData (itemType 52) to force a template [code]; `createRandomCharacter(...)`, `create(data,position,...)` [code];
  `createRandomUnloadedSquad`, `Faction:createNewEmptyUnloadedPlatoon` [code, never called].
- Orders [code]: `Character:addJob(t,subject,shift,addDontClear,location)`, `addGoal`, `addOrder`, `setDestination(pos,shift)`, `attackTarget`,
  `clearAllAIGoals`, `reThinkCurrentAIAction`; TaskType values in data-fcs.md section 4.
- `Character:setFaction(faction,activePlatoon)`, `faction.relations:setRelation/affectRelations/affectReputation/affectTrust/declareWar/setNoLongerEnemies`
  [code].
- `Character:teleport(moveBy)` takes an offset, not a coordinate; `GameWorld:findValidSpawnPos(pos,centerArea)` [code].
- `TownBase:setFaction(faction,activePlatoon)` changes the owner permanently in the save [code, ?].
- Bounty: `BountyManager:unfairAddToBounty(enforcer,amount)`, `clearBounty`, `getPercievedBounty(whosLooking)` [code].
- `FactionRelations::affectRelations` and `BountyManager::notifyCrimeWitnessed` are the best "what the player did to a faction" points [code].
- Weather: `Character:getCurrentWeatherAffectStatus/Strength`; weather cannot be written [code].
- `isSlave()` returns SlaveStateEnum [code]; slave market without `changeSlaveOwner` is rumor-only [code].
- Orders from Lua for an unloaded platoon are impossible (AI tasks live in ActivePlatoon/Blackboard) [code].
- `ActivePlatoon.currentGoal` (Tasker*, +0xC0) RW in Lua; wrong TaskType or target hangs squad AI [code].
- Documentation counts: 419 classes, 9108 members in B; our use about 3-5% of world classes [code].

## 4. KMM_Native plugin
### 4.1 Build and load
- Mod `KMM_Native`: `KMM_Native.dll`, `RE_Kenshi.json` ({"Plugins":["KMM_Native.dll"]}), `kmm_native.json`, `scripts/init/KMM_Native.lua`, empty
  `KMM_Native.mod` [code].
- Plugin API: RE_Kenshi + KenshiLib `AddHook` (MinHook multihook, unique id per call, so several plugins may hook one target) [code].
- Toolchain: Windows SDK 7.1 / VC++ 2010 SP1 x64 (tools/cpp/kmm_native/build.bat), MSBuild-free `cl`/`link`; KenshiLib needs the VS2010 (v100) compiler [game:
  DLL runs].
- `kmm_native.cpp` builds without Boost (`kenshi_decl.h` declares only needed exports, linked via KenshiLib.lib); `salvage.cpp` and `snapread.cpp` use full
  KenshiLib + MyGUI + Ogre headers and Boost 1.60 headers [code].
- `build_verify.bat` checks declarations against real headers (Boost 1.60) and `static_assert`s `offsetof(GameData, stringID)==0x58` and field offsets [code].
- Test tools: `test_adapter.py` (lua51 sandbox cases), `build_tooltip_test.bat`, `test_salvage.py` [code].
- Class headers are not `dllimport`: `&Class::method` without LTCG yields a local thunk; take the address with `GetProcAddress(KenshiLib.dll, mangled)` [code].
- `GetRealAddress/AddHook` accept only addresses inside KenshiLib.dll; a non-imported address caused an assert and a crash in the smoke test [game].
- Alternative toolchains (C-API fork Erano01, MinGW) are not ready: ABI over STL signatures breaks [code]; installing VS2010 SDK needs manual steps outside
  Steam [?].
- `GetKenshiVersion()` must report "1.0.65" (checked, plugin refuses otherwise); KenshiLua.dll loaded with a supported ABI; `AddHook` SUCCESS [game: "1.0.65
  (expected 1.0.65)"].
- `kmm_native.json` keys: `enabled`, `ws_hook`, `faction_force`, `game_version`, `tooltip_compact`, `ko_hook`, `salvage`, `salvage_rules`, `salvage_off`;
  missing file or enabled!=true -> nothing hooked [code].
- All entry points are in try/catch, engine reads in SEH; errors go to RE_Kenshi log with prefix `KMM_Native` and fail silently [game].
- Load order: plugins load in mod order; `KMM_Native` must be in the "kmm" group of rules/load_order.json; Conductor uses it lazily [code].

### 4.2 Hooks and RVAs
RVAs as in the KenshiLib headers (see 4.5 on the Steam offset).
| target | RVA | purpose | status |
|---|---|---|---|
| WorldEventStateQuery::isTrue | 0x9A6650 | per-stringID world-state overrides | installed [game: "isTrue hook installed"]; fires [?] |
| WorldEventStateQuery::getFromData | 0x9A7DC0 | builds query pointer -> WORLD_EVENT_STATE stringID map | installed [game] |
| InventoryItemBase/Sword/Crossbow::_NV_getTooltipData1 | by mangled export | compact race strings in tooltips | [game: "tooltip compaction hooks"] |
| MedicalSystem::canGetUpWakeUp | by mangled export | KO hold answered natively (ko_hold) | installed; asks counted by ko_stats |
| ContextMenu::showContextMenu | 0x7A5960 | salvage/butcher menu entries | [?] (same technique works in the workshop plugin HarvestOrgans) |
| GameWorld::_NV_mainLoop_GPUSensitiveStuff | 0x7877A0 | frame beat for the hang watchdog; shared with 5 plugins | installed [game: RE_Kenshi log] |
- isTrue: with zero overrides returns the original at once; otherwise looks the query pointer up under a shared lock; no Lua, no allocation on the hot path
  [code].
- Whether `isTrue` is called non-inlined from `WorldEventStateQueryList::isTrue` (0x69DC70): `ws_stats().hits` after `ws_set` will show [?].
- Queries created before the getFromData hook (plugins load after LoadMods) are unmapped: `unmapped_calls > 0` with overrides active means partial; fallback:
  read static map `WorldEventStateQuery::statesData` (RVA 0x2094420) [?].
- Overrides are memory-only; the conductor re-applies them after load (`ws_clear_all`, then `ws_set`) [code].
- Native call used for memory: `Character::rememberCharacter(LT)` RVA 0x6732A0 and `getCharacterMemoryTag` [code]; first LT tag written logged [?].
- Other header RVAs recorded: Character::addGoal(TaskType, RootObjectBase*) 0x5C88A0, AITaskSystem::addGoal 0x5071D0, addOrder 0x507C00, addJob 0x507F50,
  removeGoal 0x506C10, Character::addOrder 0x5D1950, addJob 0x5C8620 [code].
- More: FactionWarMgr::triggerCampaign 0x9C8080, getMyUnloadedAI 0x9C3310, Character::setChainedMode 0x32E0E0, Character::declareDead 0x7A4FA0,
  Platoon::declareDead 0x795E30, undeclareDead 0x7904D0, getSquadLeader 0x791930 [code].
- More: ActivePlatoon::clearAllTheUniqueNPCStates 0x4FEFE0, `_checkForUniqueCharactersOnUnload` 0x9A6970, Character::uniqueStateUpdate 0x5CECF0,
  FactionUniqueSquadManager::endOfUniqueSquad 0x2DE500, ProsperityManager::notifySpecialNPCDead 0x7BF380 [code].
- More: FactionManager::getFactionByStringID 0x2E7570, Character::equipItem 0x5DB600, Inventory::equipItem 0x74B440 [code].
- Field offsets verified by `static_assert`: GameWorld::factionMgr 0x4A8, Faction::activePlatoons 0x208, unloadedPlatoons 0x220,
  Platoon::_characterCountCurrent 0xA0, isDead 0x1F0, imprisoned 0x1F1, lektor<T> (size 0x18, count +8, stuff +16), GameData::stringID 0x58 [code].
- Other offsets: ContextMenuGUI.optionsList 0xF8, optionCoords 0x100, buttonCoords 0x110; Character::myRace 0x2E0, RaceData::robot 0x7C, data 0x40;
  PlayerInterface::selectedCharacter 0xF0; GameWorld::paused 0x8B9; ActivePlatoon.currentGoal 0xC0 [code].
- Double hooks of one target: allowed (multihook); each detour first calls the original, so menu entries of several plugins stack [code]; KillCounter and
  HarvestOrgans share mainLoop and hitByMelee [game].
- Whether the wrong-RVA risk applies to hooks installed here: the GOG-vs-Steam note below [?].

### 4.3 Lua exports (module `kmm_native`, adapter `_G.KMM_Native`)
| export | meaning | status |
|---|---|---|
| ws_set(sid,bool), ws_clear(sid), ws_clear_all(), ws_get(sid)->true/false/nil | world-state override map | hook installed [game]; effect [?] |
| ws_hook_active(), ws_stats() {hooked,get_hook,queries_mapped,overrides,hits,unmapped_calls,tooltip_*} | diagnostics | [code] |
| faction_force(fid) -> {squads,chars,active_*,unloaded_*,dead_squads,imprisoned_squads} or nil | read-only count of platoon lists | [?] races update thread |
| remember_lt(npc,who,tag 1..10), memory_lt(npc,who,tag) | native long-term memory write/read (SEH; fault disables it) | [?] |
| beat() | Lua heartbeat for the hang watchdog (fallback to frame beat) | [code] |
| ko_hold(medical,seconds), ko_release(medical), ko_stats() | answer `canGetUpWakeUp` false for held pointers until deadline (max 16 entries); 2.7.1: per-entry asks, near, miss | [?] |
| `getMedical().knockoutTimer` read before/after `knockoutForceTimer(lim)` (KMM_Self KO hold, T-008) | unit and effect of the force call unverified: the hold line logs `timer=<before>-><after>`; the call is made only when before < lim | [?] |
| snap_read(ch) | one snapshot record per call: false for the player, else x,z,dead,fid-or-nil,pkey; nil,reason on fault | [?] |
| clock() | seconds from QueryPerformanceCounter (os.clock has 1 ms steps) | [?] |
| version() | "2.7.0" | [game] |
| smoke_load(name) | loads a test save, only with a flag file | smoke only |
- Adapter: same functions (`stats` for ws_stats, `getFactionForce`, `has_memory`, `ko_*`, `clock_fn`, `snap_reader`), field `available` (lazy), all in pcall;
  first error disables the adapter; no module = silent no-op [code].
- ws_set whitelist is enforced by the adapter; `unique_set/unique_get` and `orderSquad` were removed (stubs; no native function) [code].
- Salvage (2.4): context-menu entries "Salvage Parts" (downed skeleton, RaceData::robot) and "Butcher" (downed animal) via
  `PlayerInterface::newPlayerTaskSelectedCharacters(KILL_CAGE_OCCUPANT,...)`; loot from rules/salvage.json [code].
- Salvage credit without a melee hook: the character that received the order gets the loot if the target dies within `window_sec` and the orderer is alive, in
  the player faction, within `credit_radius` [code].
- Fallback task for robots/animals: MELEE_ATTACK_ANIMAL (Enums.h); KILL_CAGE_OCCUPANT for humans is [game] in HarvestOrgans, for robots/animals [?].
- Hang watchdog: if the main thread is silent 120 s writes `logs/hang_stack.txt` and `logs/hang.dmp` once per session; frame beat from mainLoop so the
  editor/menus are not mistaken for a hang [game: false alarm fixed].
- Crash catcher: vectored handler plus unhandled-exception filter, writes `logs/crash.txt` and `logs/crash.dmp` via a writer thread with its own stack (stack
  overflow, heap corruption) [code].
- Tooltip compaction: after the original `_NV_getTooltipData1`, race strings are folded in the `std::vector<StringPair>`; `tooltip_compact=false` installs no
  hooks [game].

### 4.4 Rejected / open native tasks
- Unique-NPC state without zone load: no registry of NPC state in headers; `uniqueNPCsAre/AreNot` (+0x0/+0x40) are required conditions, not state; need to
  disassemble `isTrue` 0x9A6650 and 0x9A6970; candidate setter `Platoon::declareDead` [?].
- Writing `Platoon::isDead/imprisoned` of an unloaded platoon is possible but unknown if `isTrue` reads them; no blind offset writes [?].
- Squad orders: no confirmed call template in KenshiLib_Examples; plan: loaded `ActivePlatoon` leader + `AITaskSystem::addOrder` with ATTACK_TOWN or
  MOVE_CUS_ORDERED, test from Lua first [?]; unloaded platoons only via `triggerCampaign` [?].
- Real surrender: `Character:setChainedMode(on,owner)` for loaded only; AI surrender logic not found; ko states experimental [?].
- Smelting: no recipe/hook in data or Lua; better by data (crafting recipes) [?].
- Strength estimate before a fight: Lua for loaded NPCs from CharStats/Inventory; native only if unloaded squads needed (no tier field on unloaded platoons)
  [?].
- Native world-state path for "owner change": find `override` with `faction==F`, `ws_set(sid, want)` for its world states (+ chain states for depth > 0) via
  rules/ws_town_map.json [code].
- Native duplicate of Lua levers not needed: campaigns (Lua `triggerCampaign`), gear (createItem/equipItem), shop inventories (Lua) [code].
- Ore depletion by native hook is unnecessary: field write is enough (see items-trade-dialogue-saves.md section 7) [code].

### 4.5 GOG headers vs Steam addresses
- KenshiLib headers carry RVAs from the GOG build; the Steam exe differs, with a shift of about +0x4B0 seen for a mining function; a native call without a
  trace in the game is not to be trusted [code].
- The shift is not one constant: an installed plugin's own GOG and Steam tables give +0x470 for 0x283xxx-0x338xxx, +0x450 for
  0x340xxx-0x343xxx, +0x6F0 at 0x6E6xxx, +0x8E0 at 0x91xxxx (docs/engine/plugin-levers.md section 0). Hook exported functions by
  name; a header RVA is turned into a Steam RVA only inside a measured band, and still needs a trace [code].
- Mining analysis on the Steam exe (examples): `ProductionBuilding::getMiningResourceLevel` 0x296DF0, `getProductionMult` 0x546CD0, `operate` 0x298700,
  `setupMiningResourceLevel` 0x29C670, `loadFromSerialise` 0x2A23A0, `update` 0x29AD90 [code: disassembly].
- Header RVAs in `Building.h` for similar names differ (getMiningResourceLevel 0x2AAEF0, setupMiningResourceLevel 0x2AAEE0) [code].
- Hooks by mangled export (GetProcAddress into KenshiLib.dll) avoid fixed RVAs [code].
- Hooks at the listed header RVAs installed and the version check passes [game]; correct behaviour of every RVA on Steam [?].
- Risky native calls (doubtful RVA, e.g. `notifySquadDefeated`) go through `probe_call` with a lock file; a crash = off forever [code: DECISIONS].

## Used by
- Modules: Conductor (events serialise/load, sdata parts, relations, campaigns, createRandomSquad, ws_set), Traces (prices, spawns, bounties), Nemesis,
  Outlaws, Fates, Gov, Self (flee, ko_hold), Tempo (hunger, speed, money), Stock (shops), Town, Ore, Diplo, Rumors, Elite, Siege, Predators, RelicRace,
  Veterans.
- Native adapter KMM_Native.lua: ws_set/ws_clear_all, remember_lt/memory_lt, getFactionForce, ko_hold/ko_release/ko_stats, beat, clock, snap_reader.
- Tools: lua_lint, api_audit (unknown methods and signatures), engine_api_usage, session_report, kmod (saves).

## Conflicts
- CONTRIBUTING.md "headers carry GOG addresses, Steam shifted ~+0x4B0, do not trust a native call without a trace" vs PLUGIN.md "RVA 1.0.65 from headers" for
  the hooks. Evidence: hooks installed and version check passes [game]; header RVAs of the mining functions differ from the Steam disassembly; per-hook
  behaviour on Steam is unverified [?]; the safe rule is the project-rules one.
- TOOLCHAIN.md (intelligence note: compiler "not installed, owner installs by hand", recommends v100 toolchain) vs PLUGIN.md/build.bat (DLL builds and loads
  with Windows SDK 7.1 + VC++ 2010 SP1 x64). Evidence: built DLL loads, `KMM_Native` v2.7.0 in game [game]; PLUGIN wins.
- PLUGIN.md "faction_force implemented (REV2)" vs ledger "no one calls it". Evidence: exports exist [code], no trace of use [?].
- PLUGIN.md "unique_set/stubs removed" vs ledger table listing `KMM_Native.unique_set/orderSquad` as stubs: removed; ledger row is stale.
- ENGINE_MAP "sdata unreliable" vs ledger "reads cut at 4095 bytes, small keys fine": evidence supports the truncation [game].
- ENGINE_MAP (4 callbacks used) vs ledger (9 events used): ledger is later and counts events in Nemesis; evidence supports 9 registrations [game for
  registration].
- ENGINE_MAP: `rememberCharacter` usable; DECISIONS: not called from Lua (ambiguous ST/LT overloads), only `remember_lt` natively. Evidence supports DECISIONS
  [code].
- ENGINE_MAP/KENSHILUA_API "no global town list" vs ledger "partly: `FactionWarMgr.myTowns`" [code].
- ledger section 2.7 vs earlier notes: "SharedKing unreachable" is downgraded to [?] (strings exist in the DLL).
- TOOLCHAIN lists "hunger/faction/campaign not verified in game": hunger is [game] since tempo logs; factions/campaigns/bounties still [?].
- Ledger count "49 of 106 methods have a game trace" is a 2026-11-15 snapshot; per-row status in section 2 is the usable data.
