---
topic: items, inventories, containers, shops/vendors/prices, money, hiring/slavery trade, research, dialogue, messages, map, save files
sources: core/economy_player.md, core/data.md (trade/dialogue/research parts), core/fcs_limits.md (dialogue/save parts), ENGINE_MAP.md (dialogue/storage
  parts), DECISIONS.md (save rules)
last_verified: 2026-11-23
---

> Reference on the original engine, read through KenshiLib, KenshiLua and the game's data. The calls and our old modules named here do not exist on Meitou; its own behaviour: [meitou.md](meitou.md).

Tags: [game] seen in a game log or a real save; [code] present in KenshiLib header / KenshiLua binding / fcs.def; [?] guess or untested.
Doc keys: B = BindingsReference.md, C = CallbacksReference.md, D = DialogueScriptingBridge.md, E = EnumsReference.md, Cn = ContainersReference.md (KenshiLua
  docs).
Callback kinds: Notify = observer (return false stops later Lua handlers only); Override = non-nil return replaces the engine value.

## 1. Items and inventories
- Price = FCS `value` x quality/material/manufacturer; weapons and armour have their own formulas; exact formula closed [?].
- `InventoryItemBase::getValueSingle(bool isPlayer)` virtual; overridden in Weapon, Armour, BlueprintItem, MapItem, MoneyItem [code].
- Other price points: `getValueAll`, `getAvgPrice`, `getMaxAffordableNum(cash,isPlayer)`, `getTooltipTradeValue`, protected `merchantPriceMod()` [code].
- Lua: `getValueSingle`, `getAvgPrice`, `merchantPriceMod` readable [code]; Override `InventoryItemBase::getValueSingle(self,isPlayer,defaultVal)->integer`
  [code].
- Override fires per inventory cell (very hot): answer from a cache table only, never walk the world [code].
- Items: `createItem(gd, hand|nil, nil, nil, -1, nil)` + `Inventory:addItem(item,qty,dropOnFail,destroyOnFail)` [game: restock, envoy items].
- `createItem` accepts a nil hand (createRandomSquad does not) [game].
- `getAllItems()` returns an engine container (lektor); `removeItemAutoDestroy`, `removeItemDontDestroy_returnsItem`, `tryAddItem`, `getNumItems` [game].
- `Inventory:equipItem(item)` takes 1 arg; `Character:equipItem(section,item)` takes 2 [code]; equip on NPC works under pcall [?].
- `Character:giveItem(item,dropOnFail,destroyOnFail)` [code]; no `giveMoney`; `Character:takeMoney(n)` negative n untested [?].
- `hasRoomForItem`, `getTotalWeight`, `isAContainer`, `isAShop` (Building) [code]; `isAShop` absent on RootObject [game: error].
- Item fields `InventoryItemBase.quantity/isEquipped` [game]; `isResearchArtifact` [code]; `Item::isStolen`, `properOwner` [code].
- Native `Character::equipItem` RVA 0x5DB600, `Inventory::equipItem` 0x74B440: not needed, Lua suffices [code].

## 2. Containers and storage
- FCS ITEM: `item function`, `persistent` (ItemPersistence: delete rule on unload), `stackable`, `quality`, `charges`, `profitability`, `production time`,
  `food crop` [code: fcs.def].
- FCS ITEM `trade item`: player always sells at full price [code: fcs.def].
- FCS CONTAINER (backpack): `storage size width/height`, `stackable bonus minimum`, `encumbrance effect`, `stealth mult`, `athletics mult` [code: fcs.def].
- ITEM_PLACEMENT_GROUP: lists items/clothing/weapons/armour blueprints/blueprints/maps/containers (v0 = chance); `min/max respawn time` hours [code].
- ITEM_PLACEMENT_GROUP = world loot and container contents, respawns in the world [code].
- Building inventory: `Building:getInventory`; shop buildings via `getHandle():getBuilding()`, `isAShop`, `getTown` [game: restock shop].
- `getObjectsWithinSphere`: real call has 6 args (out-lektor first); B lists 5 (out-params are omitted in B) [game].
- Create a lektor once, `:clear()` before reuse; never in every tick [game: lektor BUF:clear; Cn].
- Engine containers are userdata: `pairs/ipairs/#/toTable` work, `next()` fails [game].

## 3. Shops, vendors, price multipliers
- Trader squad = SQUAD_TEMPLATE `is trader` + `vendors` (VENDOR_LIST); every `vendors refresh time` hours `ActivePlatoon::refreshInventory(firstTime)`
  regenerates [code].
- Building shop: `ShopTrader` (inventory, `updateInventory`), `ShopTraderInventory::updateInventory` [code].
- Core points: `refreshInventory(bool)` RVA 0x4FEE60, `_forceRefreshInventory`, `getHasVendorList`, `getHasSpecialItemsList`, `setupTraderBuildings`,
  `Platoon.traderInventoryRefreshTime` (TimeOfDay), `canRefresh`, `regenerates` [code].
- Lua: `ActivePlatoon:getIsTrader()` [game]; `refreshInventory(bool)`, `traderInventoryRefreshTime` RW [code]; native refresh under a crash guard worked
  [game: stock.log trader restock].
- Override `ShopTrader::_CONSTRUCTOR(self,character,defaultVal)` [code]; `Character::isATrader` [code].
- Ware lists: VENDOR_LIST (`items/clothing/weapons/blueprints/...` v0 = weight, `items count`) [code].
- Town markup: `Town::getLocalTradePriceMult(GameData*)` RVA 0x92BDE0, `getFactionTradeCultureMult`,
  `TradeCulture::getTradePriceMultiplier/hasTradePriceMultiplier/setupTradeCulture` [code].
- `Platoon.priceMultWhenITrade` (offset 0xE8) RW from Lua; write confirmed, visible effect in the open window untested [game: write; ?: effect].
- Per-item multipliers: `Town.tradeGoodsMults` (unordered_map GameData*->float, 0x4B0), `TradeCulture.tradeGoodsMults` (std::map, 0x90) [code].
- `tradeGoodsMults` exists on `Town` only, not `TownBase`; `Ownerships._homeTown` returns TownBase, call `:isTown()` first [code].
- Reading `Town.tradeGoodsMults` from Lua never reached data (probe: no home town) [?]; writing the map from Lua untested [?].
- Whether a changed price shows in an already-open trade window without reload [?].
- `Town.tradeCulture` is a per-town copy of the faction culture (change it there, not on Faction, or all faction towns change) [code].
- ITEMS_CULTURE (FCS): `trade prices` (ITEM, percent, default 100), `illegal goods`, `forbidden items`, `illegal buildings`, `happy buildings` [code].
- ITEMS_CULTURE set on FACTION.`trade culture` or TOWN.`trade culture`; on a town only price multipliers work; culture without prices changes nothing [code].
- CONSTANTS price fields: `trade profit margins`, `loot price mult*`, `*_price mult` [code].
- Illegal/stolen: `TradeCulture::isItemIllegal`, `Platoon::iBuyStolenGoods/iBuyIllegalGoods` (flags `_iBuyStolenGoods/_iBuyIllegalGoods`),
  `sellingUniformDetectionCheck`, `smugglingTradeCheck` [code].
- Lua: `_iBuyStolenGoods` RW; Override `Platoon::iBuyStolenGoods(self,item,defaultVal)`, `Platoon::iBuyIllegalGoods(self,defaultVal)` [code].
- Notify `Character::_NV_smugglingTradeCheck`, `Item::_NV_notifyTheftFrom(self,victim)` (victim may be a container); `TownBase:isIllegal(item)` [code].
- Artifact value: `Town::getItemArtifactsMin/MaxValue`; SQUAD `gear/item artifacts base value`; if a town has max and no resident has base below max,
  artifacts vanish [code].

## 4. Money and trade window
- Squad cash in `Ownerships.money`; vendor pays from its own cash, so "vendor out of cash" is a vanilla limit on player sales [code].
- Cash API: `Ownerships:getMoney/addMoney/setMoney/takeMoney`, `Platoon::getMoney/addMoney/setMoney`, `takeMoneyByForce`, `Inventory::getMoney/takeMoney`,
  `ShopTrader::takeMoney/getMoney` [code].
- `Ownerships:addMoney` working: project note only [?]; `getMoney` on Character/Inventory [code].
- Notify `Character::_NV_takeMoney(self,amount)` fires on any change (noisy) [code].
- `MoneyItem` is the coin item; `DC_PLAYERMONEY` sees only cats on the account, not money items [code].
- Trade window: `ForgottenGUI::showTradeWindow(hand a, hand b, TradeWindowType)` (TW_MONEY_TRADING/TW_LOOTING/TW_AUTO), `showTraderInventory(owner)` [code].
- Notify `ForgottenGUI::_showTradeWindow(self,a,b,tradeType)` (a/b -> `:getCharacter()`), `ForgottenGUI::showTraderInventory`,
  `InventoryGUI::TradeResult::showMessage` [code]; registration ok [game].
- Override `Inventory::buyItem(self,item,sendingTo)->Item` exists; observe only (return nil), never substitute the item [code].

## 5. Hiring, contracts, slavery
- Bar recruits: TOWN `bar squads` -> `Town::spawnTheBarFlies()` RVA 0x9FB570 on town load (`townLoadedEvent`, `chooseResidents`) [code].
- Recruit dialogue: condition `DC_IS_RECRUITABLE`, `DC_PLAYERMONEY`; actions `DA_TAKE_MONEY` + `DA_JOIN_SQUAD_WITH_EDIT/DA_JOIN_SQUAD_FAST`, or window
  `CHOOSE_RECRUITING` [code].
- Recruit price = the `DA_TAKE_MONEY` value on the line (`DialogLineData::getMoneyCostForLine`): static data [code].
- Lua: `Town:spawnTheBarFlies()`, `PlayerInterface:recruit(character,editor)`; Notify `PlayerInterface::recruit(self,character,isEditor)` [code].
- Direct recruiting from Lua changes squad ownership without a dialogue: rejected as unsafe [?].
- Contracts: `CHOOSE_HIRING_CONTRACT` -> `Blackboard::setContractJob(package,giver)`, `contractExpiryTime`, `contractJobNotifyBetrayal` [code].
- Contract classes: `Contract_Timed/HiredAlly/DefendPlayerBase/UntilExSlave`; events `EV_CONTRACT_JOB_ENDED` 30, `EV_BETRAYAL` 31; condition
  `DC_HAS_AI_CONTRACT` 78 [code].
- Slavery trade via dialogue: `CHOOSE_SLAVES_SELLING/BUYING`, `CHOOSE_PRISONER_BAIL`, `DA_PLAYER_SELL_PRISONERS`, `CHOOSE_ANIMALS_BUYING`,
  `DA_ENSLAVE_TARGETS_CARRIED_PERSON`, `DA_FREE_TARGET_SLAVE`, `DA_REMOVE_SLAVE_STATUS` [code].
- Window `CharacterTradingWindow` (show/isVisible/update/close); owner change `Character::changeSlaveOwner`, `isSlave` (SlaveStateEnum 0 NOT_SLAVE,1
  IS_SLAVE,2 ESCAPING_SLAVE,3 EX_SLAVE) [code].
- `Ownerships.slaves`; `Faction::isAntiSlavery`; events EV_INTRODUCING_NEW_SLAVE 35, EV_SLAVE_DELIVERY 39, EV_BOUGHT_ME_FROM_SLAVERY 51 [code]; slave price
  formula not visible [?].
- `setSlaveState` and `isSlaveOf` belong to `StateBroadcastData` (`ch.stateBroadcast`), not Character [code].
- Notify `Character::changeSlaveOwner(self,newOwnerHandle)`, `Character::setChainedMode(self,on,ownerHandle)` (also fires on our own call) [code].
- `setChainedMode(true, <character itself>)` binds the prisoner to himself: engine behaviour unknown [?].

## 6. Research
- `Research` (kenshi/Research.h): `current`, `getCurrentResearchRate`, `researchDeskLevel`, `startResearch`, `completeResearch`, `progressResearch(amount)`,
  `isFinished`, `checkRequirements`, `payCosts`, `hasArtifact` [code].
- Access `PlayerInterface.technology`; cost = artifact items (`ResearchItem::getCostItem/Quantity`); artifact tag `InventoryItemBase::isResearchArtifact`
  [code].
- FCS RESEARCH: `blueprint only` (36 vanilla), `blueprint item`, `requirements`, `cost`, `money`, `time`, `level`, `enable *`, `repeats` [code].
- Blueprint carriers: `CHARACTER.blueprints`, `VENDOR_LIST.blueprints`, `ITEM_PLACEMENT_GROUP.blueprints`, `SQUAD.special items` [code].
- With `blueprint only` the tech cannot be opened by research, only by finding the blueprint [code].
- Removing a known technology breaks the save [?]; new techs are safe [?].
- Dialogue condition `DC_PLAYER_TECH_LEVEL` 12 (levels 1-6) [code].
- Notify `ManagementScreen::researchRemoved/refreshResearchList/...` [code]; `progressResearch` in small steps is the safe partial reward, `completeResearch`
  skips progression [?].

## 7. Mining and production buildings (vanilla engine)
- FCS "Ore mine" functionality: Raw Iron, `production mult` 64/day, 3 workers, Labouring, `world resource mining` = 1 (IRON); copper mine 72/day, 6 workers,
  resource 3 (COPPER) [code: vanilla data via kmod].
- World nodes: Iron Resource `output rate` 1.2, Copper 1.0, Iron Rock 0.4; player drills snap to Iron Resource: Ore Drill 1.25, II 1.4, III Automated 1.4
  [code].
- Town Ore Mine I-III (0.45/0.6/0.75) not available to the player; vanilla has no depletion [code].
- Techs: Ore Mining (level 1), Ore Drill (level 3, Ancient Science Book), automatic drills (level 4-5, AI Core) [code].
- `ProductionBuilding::getMiningResourceLevel` is a plain read of `_resourceMiningLevel`; `getProductionMult` = level x factor; `operate()` multiplies by it;
  auto drills use the same path [code: exe disassembly].
- `setupMiningResourceLevel` sets 1.0, then reads `ZoneManager::getResource` (same map as ProspectingWindow) by resource type, biome, position; NPC min 0.5,
  natural node min 0.1 [code].
- It runs on `loadFromSerialise` and on build/replace; `serialise` writes "resource mult"/"mining resource level"; load takes max(map, saved) [code].
- Consequence: a decrease written from Lua is reset by load/rebuild (rewrite after load); an increase would persist [code].
- `ProductionBuilding._resourceMiningLevel` RW from Lua is a working lever [code]; effect in a live game [?].
- `ProductionBuilding.productionState` NORMAL; `Building:isPowerOn/isBroken/isThePlayer`; auto drills have no miner, character polling does not see them [code].
- `CharBody:getCurrentAction()` returns the active Tasker; `Character:getOrdersReciever().orders` (ActionDeque), `.jobs` and `.permajobs`
  expose separate work/order Taskers, whose `key`, `subject` and `currentSubTarget` identify the assigned job and target [code: KenshiLua bindings].
- Mining workers may have an active movement Tasker (e.g. 29/31), so the work target must be resolved from the job Taskers rather than
  assuming the current action is the mining job [?]. The live `LINK worker=... action=... task=... source=... field=... node=...`
  sign in ore.log will confirm this path.
- Mining TaskType 87/152/189 vs 221 PRETEND_TO_OPERATE_MACHINERY [?].
- `RootObjectBase:getName/setName` on Building (labels) [code]; `Tasker.subject` read [?].
- `Notify PlayerInterface::newPlayerTaskSelectedCharacters` reports player orders on nodes [code].

## 8. Dialogue
### 8.1 Structure
- DIALOGUE tree of `DialogLineData`: conditions `DialogCondition{key,compareBy,who,value}`, actions `DialogAction{key,value}` [code].
- Line fields: target/personality flags, race/faction/town/item filters, `worldState` (WorldEventStateQueryList), `campaignTriggers`, `givesItem`,
  `factionRelationEffects`, `chancePermanent/Temporary`, `dialogRepeatMinTimeInHours`, `onceOnly`, `locks/unlocks_*`, `crowdTrigger`,
  `playerInterruptionDialog` [code].
- FCS DIALOGUE/LINE keys: `conditions`, `world state`, `my/target faction`, `my/target race`, `in town of`, `is character`, `target has item(type)`, `has
  package`, `chance permanent`, `chance temporary`, `repetition limit`, `score bonus`, `target is type`, `locked`, `one at a time` [code].
- Effects: `effects`, `trigger campaign` (86 vanilla uses), `AI contract` (169), `change AI` (190), `change relations`, `give item`, `unlocks`/`unlock but
  keep me`/`locks`, `crowd trigger`, `interrupt`, `speaker` [code].
- `chance permanent` is remembered forever; `chance temporary` is not [code].
- DIALOGUE_PACKAGE: `dialogs` (DIALOGUE, v0 = EventTriggerEnum), `inheritsFrom`; attach via `CHARACTER.dialogue`/`dialogue package`/`announcement dialogue`
  [code].
- Dialogue amount (vanilla): DIALOGUE 1904, LINE 22828, DIALOG_ACTION 21179, PACKAGE 293 [code].
- DIALOG_ACTION condition: `condition name` (DialogConditionEnum), `compare by` (0 ==, 1 <, 2 >), `who` (TalkerEnum 0 me / 1 target), `tag`; the threshold is
  v0 of the ref in the parent `conditions` [code: vanilla].
- DIALOG_ACTION effect: `action name` (DialogActionEnum); magnitude is v0 of the ref in `effects` (DA_AFFECT_RELATIONS v0 = +-1..75 in vanilla) [code].
- `lock campaign`/`unlock campaign` exist in fcs.def (one vanilla use) [code]; `set AI package` on LINE is not in fcs.def [code].
- World state in lines: `WorldEventStateQuery` (NPC DEAD/ALIVE/IMPRISONED, towns, alliance/war, player involvement) [code].
- `EV_ENTER_BIOME/ENTER_TOWN` are "not currently used"; use `BIOME_GROUP.arrival dialog` (64 vanilla) [code: fcs_enums].
- No dialogue effect grants XP; XP comes from combat [?].
- Engine memory labels (LT_*) cannot be set by dialogue effects [?].
- Flag memory trick: relation with a dummy faction as a boolean -> world state "player ally" -> line condition [?].
- DC_PlayerMoney, DC_Squad_Size, DC_Players_Best_Town_Level, DC_Player_Tech_Level (1-6) give progress-based branching; NPC stats do not grow by data [code].

### 8.2 Enums (numbers as written in .mod; verified against Enums.h)
- EventTriggerEnum: 1 PLAYER_TALK_TO_ME, 2 ANNOUNCEMENT, 3 I_SEE_NEUTRAL_SQUAD (296 vanilla refs), 4 I_SEE_RAGDOLL, 6 SOUND_THE_ALARM, 8
  THIEF_CAUGHT_STEALING_FROM_ME, 9 SHOO_FROM_MY_BUILDING, 12 BAR_TALK [code].
- 13 UNLOCK_MY_CAGE_OR_SHACKLES, 15 I_DEFEATED_SQUAD, 16 LAUNCH_ATTACK, 17 INTRUDER_FOUND, 18-21 HEALING_*/BEING_HEALED_*, 23-25 GET_UP_*, 26
  HARRASSMENT_SHOUTS, 27 I_SEE_ANIMAL_SQUAD [code].
- 30 CONTRACT_JOB_ENDED, 31 BETRAYAL, 32/33 LOOTING_*, 34 I_SEE_UNIFORM_IMPOSTER, 35-40 slave events, 41 WITNESS_GENERIC_ASSAULT, 42 WITNESS_LOOTING_ALLY, 43
  WITNESS_THIEF_OR_LOCKPICK [code].
- 44 BOUNTY_SPOTTED, 45 ESCAPED_PRISONER_SPOTTED, 46 PRISONER_FREE_TO_GO, 48 ENTER_BIOME*, 49 ENTER_TOWN*, 50 SQUAD_BROKEN*, 51 BOUGHT_ME_FROM_SLAVERY, 56
  ASSASSINATION_FAILED, 58 KIDNAPPING_MY_ALLY, 60 GIVE_UP_CHASE [code].
- 61-65 environment (acid, wind, gas), 66 I_SEE_ENEMY_PLAYER (58 refs), 67 I_SEE_ALLY_PLAYER, 68 I_SEE_ILLEGAL_PLAYER_BUILDING*, 69 BURNING, 70/71
  LOST_LEG/ARM, 72 I_SEE_PLAYER_NICE_BUILDING*, 73 TAKEN_OVER_PLAYER_TOWN, 74 CROWD_TRIGGERED (* not currently used) [code].
- DialogConditionEnum (80): 1 RELATIONS, 2 PLAYERMONEY, 3 REPUTATION, 4/5 CARRYING_BOUNTY_ALIVE/DEAD, 6 FACTION_VARIABLE, 10 FACTION_RANK, 12
  PLAYER_TECH_LEVEL, 13 NUM_DIALOG_EVENT_REPEATS, 18 TARGET_LAST_SEEN_X_HOURS_AGO, 19 IS_LEADER [code].
- 20 MET_TARGET_BEFORE (whole faction), 21 WEAKER_THAN_ME, 22 STRONGER_THAN_ME, 23 HAS_TAG, 24/25 IS_ALLY/ENEMY, 26 PERSONALITY_TAG, 31 IN_A_NON_PLAYER_TOWN,
  33 COPS_AROUND, 35 SQUAD_SIZE, 36 IS_PLAYER, 39 IS_OUTNUMBERED [code].
- 40/47 BOUNTY_AMOUNT_PERCEIVED/ACTUAL, 52/53 I_LOVE/HATE_THIS_GUY, 54 I_SHOULD_SCREW_THIS_GUY_OVER, 55 I_SHOULD_HELP_THIS_GUY, 56 IN_COMBAT, 59 IS_SLAVE, 60
  HAS_A_BASE_NEARBY, 66 CAN_AFFORD_BOUNTY [code].
- 69 HAS_ILLEGAL_ITEM, 71 STARVING, 73/74 TOWN_LEVEL_CURRENT_LOCATION/PLAYERS_BEST_TOWN_LEVEL, 75 IN_A_PLAYER_TOWN, 76 TARGET_CHARACTER_EXISTS, 77
  IS_RECRUITABLE, 78 HAS_AI_CONTRACT, 79 HAS_ROBOT_LIMBS [code].
- DialogActionEnum (60, Dialogue.h): 1 TRADE, 3 JOIN_SQUAD_WITH_EDIT, 4 AFFECT_RELATIONS, 5 AFFECT_REPUTATION, 6 ATTACK_CHASE_FOREVER, 7 GO_HOME, 8
  TAKE_MONEY, 9 GIVE_MONEY, 10 PAY_BOUNTY [code].
- 13 DECLARE_WAR, 14 END_WAR, 15 CLEAR_AI, 17 THUG_HUNTER, 18 JOIN_SQUAD_FAST, 19 REMEMBER_CHARACTER, 20/21 FLAG_TEMP_ALLY/ENEMY, 27
  MERGE_WITH_SIMILAR_SQUADS, 28 SEPARATE_TO_MY_OWN_SQUAD, 29 ARREST_TARGET [code].
- 31 ATTACK_TOWN, 32 ASSIGN_BOUNTY, 33 CRIME_ALARM, 34 RUN_AWAY, 35 INCREASE_FACTION_RANK, 37-39 ASSAULT/RETREAT/VICTORY_PHASE, 45 CHOOSE_RECRUITING, 46
  CHOOSE_HIRING_CONTRACT, 49 CLEAR_BOUNTY, 52 SUMMON_MY_SQUAD, 56 MASSIVE_ALARM, 57 ATTACK_IF_NO_COEXIST, 58 KNOCKOUT [code].
- Memory tags (CharacterPerceptionTags_LongTerm): 1 LT_MY_INTRUDER, 2 MY_LIFESAVER, 3 FREED_ME, 4 STOLE_FROM_ME, 5 MY_CAPTOR, 6 FRIENDLY_AQUAINTANCE, 7
  DEFEATED_MY_SQUAD_ONCE, 8 SQUAD_LOST_TO_ME_ONCE, 9 KILLED_MY_FRIEND, 10 I_SCREWED_THIS_GUY [code].
- DC_HAS_TAG <-> LT tag link [?]; `ActivePlatoon::getMemory` saved with the squad [?].

### 8.3 Scripting entry points
- `Dialogue::_checkCondition(cond,compareBy,val,target,actualTarget)`: Override
  `(self,conditionName,compareBy,val,target,actualConversationTarget,defaultVal)->boolean` [code].
- Called for every line check of every speaker: answer O(1) from a table, return nil for all other codes [code].
- New DialogConditionEnum values cannot be added from Lua; DC_FACTION_VARIABLE compares `RelationData.stateVariables` (FactionRelations) and is not wired to
  Lua [code].
- Start/send: `Dialogue::sendEvent(who,EventTriggerEnum)`, `sendEventOverride(who,what,forceRepeat)`, `runCustomDialog(GameData*)`, `scoreCustomDialog`,
  `makeAnnouncement(GameData*)`, `addConversation(con,ev)`, `addDialoguePackage`, `clearConversationList`, `setLineLocked`, `say(text,line)`, `endDialogue`
  [code].
- Access `Character.dialogue`; `PlayerInterface::triggerAreaArrivalDialogue(area)`; `Character:sendDialogEvent(target,EV_*)`, `sendDialogEventOverride` [code].
- Override `Dialogue::sendEvent(self,who,what,defaultVal)`, `Dialogue::startConversation(self,target,talk,ev,force,defaultVal)`,
  `Dialogue::startPlayerConversation(self,target,talk,defaultVal)` [code].
- Notify `Dialogue::say`, `Dialogue::_doActions`, `Dialogue::_endPlayerConversation`, `Dialogue::endDialogue`, `Dialogue::stopEvent`, `DialogueWindow::show`,
  `DialogueWindow::setNPCText` [code].
- Observe vanilla events (EV_I_DEFEATED_SQUAD, EV_BETRAYAL, EV_BOUGHT_ME_FROM_SLAVERY) via Override sendEvent: read `what`, return nil [code].
- `Dialogue.me` = speaker, `conversationTarget`, `currentLine`; `getSpeaker(TalkerEnum,line,bool)` [code]; `Dialogue.me` read [game].
- Dynamic text: `Dialogue:say(text,line)` (overload 2 = custom text), `DialogueWindow:setNPCText(text)`, `Dialogue.npcReplyText` RW,
  `Dialogue:getWordSwap(key,target,a3,line)` [code]; whether text actually changes [?].
- Lua cannot build player answer buttons [code]. Creating DIALOGUE/DIALOGUE_LINE at runtime via `createNewData` (itemType DIALOGUE 18, LINE 19) is untested
  and a save risk [?].
- "run lua script": line ref -> LUA_SCRIPT record (itemType 322, field `file`) -> on `Dialogue::_doActions` runs `scripts/dialogue/*.lua` with globals
  `currentDialogue`, `currentDialogueLine` [game].
- The bridge needs FCS Extended or our generator; `line:getStringID()`, `currentDialogue.me`, `getConversationTarget()`, `npcReplyText` RW [game: bridge lines
  in log].
- Global `kenshi` (D) does not exist in game ("attempt to index global 'kenshi'"); the bridge itself works [game].
- `Character::say(s)`, `sayALine(line,force)`, `say_WithARepeatLimiter`, `DialogueSpeechBubble(shout,important)`: `say` returned ok x16 [game]; bubble
  visibility, Cyrillic font [?].
- Notify `Character::_NV_say(self,message)`: it catches our own lines too; not a detector [code].
- Vanilla memory: `Character::rememberCharacter(who,LT_*)`, `getCharacterMemoryTag`, `haveMetBefore`, `lastSeenInHoursAgo`,
  `ILoveThisGuyBecauseOfStuffThatHappened/IHateThisGuy...`, `shouldIHelpThisGuy` [code].
- `rememberCharacter` has two overloads (ShortTerm/LongTerm enum); a plain integer may bind to the wrong one: use native `remember_lt` [?].
- `Character:getIDForMemoryTagging()` is the vanilla key for long memory [code].

## 9. Messages, GUI, map
- `GameWorld::showPlayerAMessage(msg,queued)` top-of-screen line; `showPlayerAMessage_withLog` adds the log; `sysMessage(SysMessage)`;
  `playNotification(sound)` [code].
- `ManagementScreen::addMessage(owner,message,MessageLogColor)` (ML_NORMAL/ML_PLAYER/ML_SYSTEM), `ManagementScreen.getSingleton()` static [code]; use
  `rawget(_G,"ManagementScreen")` [?].
- `ManagementScreen.getSingleton():addMessage` produced no chronicle lines in logs [?]; `showPlayerAMessage_withLog` effect [?].
- Floating label: `ForgottenGUI::createScreenLabel(text,colour,LabelSize,RisingSpeed)`, `createFloatingLabel`, `ScreenLabel::setTracking(handle,offset)`;
  obtaining a ForgottenGUI instance from Lua only via callback `self` [?].
- `ForgottenGUI:messageBox` is not bound (U); modal windows break pacing [code].
- Map: `TownBase::setDiscovered/setRecentlyDiscovered/setExplored`, `withinDiscoveryRange`, `getMapMarker` [code]; discovery is irreversible for the player [?].
- `MapScreen` (`addSquad/removeSquad`, `setMovementMarker(pos,time)`, `getMarkerColor`), `ManagementScreen.mapScreen`, `addSquadToMap/removeSquadFromMap`,
  `refreshMap` [code]; Notify `MapScreen::getMarkerColor` [code].
- `FactionsScreen` shows `FactionRelations` itself; relation changes made via `FactionRelations` appear in the vanilla window [code].
- `GameWorld::showPlayerAMessage*`, `Character:say` used by rumors module [game: say ok]; messages via `addMessage` [?].

## 10. Save files
### 10.1 Engine save path
- `SaveManager::save(name,autosave)` -> objects write via `serialise/loadFromSerialise` and `GameSaveState` (`states`, `createState/getState(itemType)`) [code].
- Player: `PlayerInterface::serialise/loadFromSerialise(GameData*)`; dialogue locks `Dialogue::save/load`; global `DialogDataManager::save/load`
  (onceOnly/lastTimeSaid); `Research::serialise/load` [code].
- Notify `PlayerInterface::serialise(self,gameData)` / `loadFromSerialise(self,gameData)` [game: saved and read back]; also
  `Character/Building/Platoon/Town::_NV_loadFromSerialise`, `Character::_NV_serialise` [code].
- `_NV_loadFromSerialisePostCreationStage(self,saveState)` gives `saveState.instanceID` ("recognise your own") [code].
- `SaveManager.getSingleton()` (`getCurrentGame` = name of the last loaded game, not necessarily the one being written); never call `SaveManager:save` from
  scripts [?].
- Native `SaveManager::load(name)` exists in the plugin as a smoke test only [code].

### 10.2 GameData.sdata
- `GameData.sdata`: type `unknown` in B; behaves as a string map: `sdata[k]=s`, `sdata[k]`, `:toTable()`, `:size()`, `:has(k)` [game: saved and read back].
- `GameData.data_string` does not exist: "attempt to index field 'data_string'" [game]; the linter forbids it.
- A string read from sdata is truncated to 4095 bytes in KenshiLua although the full key (about 650 KB) is in the save file [game: "deserialize failed:
  len=4095"].
- Therefore write large state in parts of <= 4000 bytes under `<key>.1..N` plus an index key (length, token) and verify each part's length on read [game].
- Writing is not limited: the full string was in `quick.save`; only the Lua-side read is cut [game].
- A pre-split key is read cut to 4095 bytes = the start of the same state; compare the prefix when validating a side file [game].
- Side files (`state/<save>.kmmstate`, `last.kmmstate`) fallback only when the token matches; write them under the name of the save being written, not
  `currentGame` [game: wrong-world load from an old name].
- `io.open` writes files from inside a function (not at top level); the lint rule forbids `io.open`/`os.*` at top level except in the native adapter [game].
- Earlier empty read after load (once) kept the file fallback [game]; reliability of long sdata without parts [?].
- Per-character state: engine memory (LT_*), name, `GameSaveState.states` (`createState/addState/getState`): theoretically extendable, save-breaking risk,
  untested [?].
- Main route: world table in sdata keyed by `InstanceID.uid` [code].

### 10.3 Save freeze and what data edits do not reset
- The long campaign is one save: state version (KC.VERSION) is frozen (the runtime resets all world state on mismatch); new state fields optional; migrations
  in `ensure_slots`; growing lists need pruning [code: DECISIONS].
- Faction relations live in the save (`FactionRelations`): editing `relations`/culture data after start does not change the campaign; new game needed [?].
- Towns and spawned squads live in the save; changing `residents` or adding a TOWN/nest needs a refresh/import or a new game [?].
- Spawned squads keep their template; edits show only on new spawns [?].
- Campaigns, new squads, dialogues are picked up by an existing save [?]; `coexistence` works at once [?].
- `override town` swap fires after the town unloads [?]; town variants in a loaded save [?].
- Dialogue locks and `onceOnly` state are saved by the engine; `WORLD_EVENT_STATE` is computed from live state, not saved [?].
- CONSTANTS are read at load and do not touch the save; one record, last loaded mod wins per field [?].
- NEW_GAME_STARTOFF only affects a new game [code].
- Mod-script overrides (e.g. `ws_set`) live in memory only and must be re-applied after every load [code].
- Plugin note: Nitoryu manual-mode buttons broke saving and are hidden; auto mode kept [game].
- Rule: if the core gives no safe rollback, the lever is off or rumor-only (e.g. no slave market without `changeSlaveOwner`; loot transfer only to a living
  recipient) [code: DECISIONS].
- Persistent squads by mod: registry keyed by platoon key in the state, limited, release loaded only, no pointers between ticks [code: DECISIONS].
- Vanilla timers (restock) are written only after a series of plausible reads; the first observation in a session is not moved [code: DECISIONS].
- Hunger of buildings: change `productionState` and inputs only (with rollback); `productionMult` is not touched since there is no reliable rollback from the
  save [code: DECISIONS].
- Character and platoon keys: `hand:toString()` only (confirmed in game), never `tostring(hand)` [game].
- Pointers from callbacks must not be stored between ticks (object may die); store hand/ID [code].
- Instance identity: `RootObject:getInstanceID()` -> `InstanceID{uid,baseIndex,modIndex,modified}`; `GameSaveState.instanceID` is the same string [code];
  `hand:toString()` stability across loads not in docs [?].

## Used by
- Traces module: `prices()` (priceMultWhenITrade write), TGM probe (Town.tradeGoodsMults), `getValueSingle(false)` read, `_getHighestBountyFaction`.
- Stock module: refresh/restock under a guard, shop inventory handling (`getObjectsWithinSphere`, lektor, `isAShop`).
- Tempo module: `money_min` via `Ownerships:addMoney`; Diplo module: dialogue bridge `on_line`, DIALOGUE/DIALOG_ACTION data, money read.
- Nemesis module: `rememberCharacter`, `ForgottenGUI::showTradeWindow` hook, chronicle via `addMessage`; Rumors module: `say`, `showPlayerAMessage_withLog`,
  sdata told-list.
- Conductor module: sdata state parts (SAVE-PARTS in the persistence layer `PST`), `*.kmmstate` side files, `PlayerInterface::serialise/loadFromSerialise`.
- Ore module: `_resourceMiningLevel`, `setName`, `Tasker.subject`; Town module: bar squads, hauling (`removeItemDontDestroy_returnsItem`, `tryAddItem`).
- Streams: economy (vendor_turnover, ITEMS_CULTURE `trade prices` in the living stream), town (`bar squads`), tech (RESEARCH tree), diplo (DIALOGUE data), fix
  (CONSTANTS xp).

## Conflicts
- Ledger/economy: "Town.tradeGoodsMults is readable/writable" (earlier lever list) vs ledger "wrong receiver class (TownBase) and the probe never read data".
  Evidence supports: field is Town-only [code]; read/write unverified [?].
- Ledger point (`sdata` unreliable, ENGINE_MAP) vs Rumors working. Evidence supports: reads are cut at 4095 bytes, small keys work, large keys need parts
  [game].
- ENGINE_MAP stated `data_string` as a candidate store; ledger shows it does not exist [game]; ledger wins.
- economy_player "ScreenLabel/ForgottenGUI instance from Lua ?" vs table row "code ok": instance access is the unknown part; calls themselves are [code].
- data.md: ITEMS_CULTURE `trade prices` v0 = percent; fcs.def comment says "(val1)". Our living stream writes val0 "as vanilla" [code]; v0 is used, comment
  unconfirmed [?].
- economy_player: `Platoon.priceMultWhenITrade` "code ok, effect in window ?" vs ledger "write [game]" (code ran after the write). Evidence supports: write
  ok, display effect unknown.
- fcs_limits "DC_PlayerMoney sees only cats" vs data.md condition list: not contradictory; both [code], no evidence of money-item counting.
