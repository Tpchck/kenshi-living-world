# Levers seen in the third-party squad-autonomy plugin (Steam 1.0.65)

Prepared for playtest. Source: static reading of the x64 plugin library only (never loaded, never run). All facts below are
about the game engine as the plugin uses it. Tags: proven = read straight from the instructions and tables of the library;
inferred = deduced from structure, names or the surrounding calls; unread = not looked at. Engine names are KenshiLib
names (headers in tools/ref/KenshiLib/Include); GOG header addresses are never used here as Steam addresses.

## 0. How the plugin is built (needed to read the rest)

- 61 hooks, installed in one batch at start-up: 49 on exported KenshiLib methods (version-proof, resolved by KenshiLib) and
  12 on functions that KenshiLib does not export (addresses added to the exe base). It checks the version string "1.0.65"
  and the platform enum (GOG=0, Steam=1) and carries two address tables, one per platform.
- Every hook that changes behaviour first finds the character's squad (Character::getPlatoon, the ActivePlatoon field
  `me` at +0x78 is the Platoon pointer) and looks it up in a private registry (a vector; entry key = Platoon pointer; entry
  +0x10 = autonomy on; +0x08 = a copy of Faction::isPlayer taken when the entry was made; +0x149 shopping switch; +0x100
  auto speed switch; +0x140..+0x147 combat and guard switches; +0x200..+0x202 loot and storage switches; +0xF8/+0xFC work
  start and end hour). Not registered or not on: the hook calls the original and does nothing else. So the gate is
  "registered by the owner in the plugin's own screen", not "player faction as such". A few hooks have no gate (see table).
- The registry is walked linearly on every call of the hot functions it hooks (getMoney, wantsToEatNow, Tasker::score, the AI
  update calls); the inventory-section hooks only read one flag byte. No lock, no thread-id check anywhere in the plugin code
  (imports contain no mutex; the thread-id import belongs to the C runtime). Meanings of the registry offsets other than +0x08,
  +0x10, +0x149, +0xF8/+0xFC are inferred from the order of its settings screen.
- Steam addresses of engine functions it calls directly (these are Steam 1.0.65 image offsets, taken from the plugin's own
  Steam table; the plugin also holds the matching GOG value, which gives a measured shift per region):

| function (header name or role) | GOG header RVA | Steam RVA | shift |
|---|---|---|---|
| TaskRepertoire::getTaskData(TaskType) | 0x283AD0 | 0x283F40 | +0x470 |
| TaskRepertoire::createNewTask(...) | 0x32E720 | 0x32EB90 | +0x470 |
| TaskRepertoire::taskData (static map TaskType to TaskData) | 0x1CE60F0 | 0x1CE80F0 | +0x2000 (data) |
| MessageBoxManager::createMessageBox | 0x6E63A0 | 0x6E6A90 | +0x6F0 |
| Package_WanderingTrader::activateAndSetup / signalStart / signalEnd / clearMissionTown | not in headers | 0x286700 / 0x286960 / 0x286A10 / 0x288B90 | +0x470 (GOG 0x286290 / 0x2864F0 / 0x2865A0 / 0x288720) |
| Task_MoveToDoor_Gate_ChooseSide_gatePosition, Task_ManTheGate_FindGate, Task_OpenDoor_StartAction / Update | not in headers | 0x332EF0, 0x338650, 0x336FC0, 0x3370B0 | +0x470 |
| Task_ManTheGate_Update, Task_FillMachine_putStolenItemsInStorage, SpeedSelector_getMoveSpeed | not in headers | 0x342BF0, 0x340D40, 0x3429D0 | +0x450 |
| EscMenu | not in headers | 0x916250 | +0x8E0 |

  Reading: the Steam shift is not one constant. Measured shifts are +0x470 for 0x283xxx-0x338xxx, +0x450 for 0x340xxx-0x343xxx,
  +0x6F0 at 0x6E6xxx, +0x8E0 at 0x91xxxx. Our rule of thumb "about +0x4B0" is only an average. A header RVA may be turned into a
  Steam RVA only inside these measured bands, and still needs an in-game trace.

## 1. All hooks

Gate column: "registered squad" = the squad is in the plugin's registry with autonomy on. Reading rule for the table: a hook
that "replaces" does not call the original for a registered squad; a hook that "post-filters" calls the original first.

| # | Engine method | What the plugin changes | Gate | Confidence |
|---|---|---|---|---|
| 1 | Character::_NV_giveItem | observer only: after the original it writes a debug line when a registered squad member gives an item; result untouched | registry + log level | proven |
| 2 | AI::scoreShopping | returns 0 (kills the shopping goal) for a registered squad whose own shopping switch is off; else original | registered squad | proven |
| 3 | AI::findShop | original first, then (shopping switch on) replaces the out target with its own shop pick: BF_SHOP building with an inventory, relation check, something on the buy/sell lists, town filter | registered squad | proven (structure); exact filter inferred |
| 4 | AI::boughtShitComplete | never calls the original for a registered squad: shopping off = goal done at once; shopping on = done when the buy and sell lists have nothing left | registered squad | proven |
| 5 | AI::buySomething(Building*) | replaces the vanilla purchase: walks the squad's buy and sell lists against the shop and runs its own transaction routine; original only for unregistered squads | registered squad | proven |
| 6 | ForgottenGUI::changeFontSize (static) | UI: re-lays out the plugin widgets | none (UI) | proven |
| 7 | OptionsWindow::create | UI: adds a settings button under the mods category of the options window | none (UI) | proven |
| 8 | MainBarGUI::_CONSTRUCTOR | UI: creates the main-bar button | none (UI) | proven |
| 9 | MainBarGUI::_DESTRUCTOR | UI: removes it | none (UI) | proven |
| 10 | MainBarGUI::_NV_update | UI: per-frame refresh of the button | none (UI) | proven |
| 11 | MainBarGUI::_NV_autoChangeSelectedObject | UI: follows the selected character | none (UI) | proven |
| 12 | MainBarGUI::tabPlatoonChange | UI: follows the squad tab | none (UI) | proven |
| 13 | PlayerInterface::cycleSquad | UI: follows squad cycling | none (UI) | proven |
| 14 | SquadManagementScreen::SquadCellView::update | UI: per-squad button in the squad screen | none (UI) | proven |
| 15 | SquadManagementScreen::removeSquad | UI side: squad deleted in the screen (registry cleanup inferred) | none | hook proven, effect inferred |
| 16 | EscMenu (exe-internal, Steam RVA 0x916250) | UI/persistence: runs with the escape menu; writes settings (inferred from its calls) | none | inferred |
| 17 | SaveManager::saveGame | before the original: puts every registered squad back on its stock AI package set (clear, fallback packages, replace) and writes the settings file, so the injected set is not saved | all registered squads | proven |
| 18 | SaveManager::loadGame | after a successful original: marks a settings reload as pending | none | proven |
| 19 | SaveManager::execute | after the original: writes settings when a save ran, reloads them once a queued load has finished | none | proven |
| 20 | UseableStuff::_NV_couldIOperate(hand) | replaces the vanilla 'may this character operate this building' check for registered squads while the AI is choosing a goal: by building function (research, training with stat versus level, turret with a switch) | registered squad | proven (structure) |
| 21 | AI::findKOIntruder_town | original, then nulls the found target if that character is being carried | none seen (any AI) | proven |
| 22 | AI::findDisabledAlly | original, then nulls the target if it is from another squad when the 'own squad only' switch is on | registered squad | proven |
| 23 | AI::findSomebodyToLoot | original, then vetoes targets by faction relation, 'not a real faction', loot-permission virtual and looting switches | registered squad | proven (structure) |
| 24 | AI::findMineToWorkAt | replaces the target by the plugin's own labour finder (nearest town, work hours); empty hand if out of hours | registered squad | proven |
| 25 | AI::AIResultsCacher::runTargetFinder | for the bed goals GO_HOME_AND_GO_TO_BED and FIND_BED_AND_PUT_IN it substitutes the plugin's bed finder (paid-bed switch); else original | registered squad | proven |
| 26 | AITaskSytem::periodicUpdate | sets 3 shared TaskData durations, nulls Faction::isPlayer for the call unless the leader has player orders, runs the original, restores both | registered squad | proven |
| 27 | AITaskSytem::choosePermaJob | brackets the original with the isPlayer window (pointer removed or put back by squad state); no other change | registered squad | proven |
| 28 | AITaskSytem::currentActionChecks | original, then cancels the current goal (clearCurrentGoal) outside work hours for work/guard/turret/repair goals, and for the bed goal by wound rules | registered squad, no player order of that type | proven |
| 29 | OrdersReceiver::clearCurrentGoal | vetoes the clear (original not called) when the current goal is a travel or wandering-trader goal | registered squad | proven |
| 30 | AITaskSytem::update4Frame | same TaskData duration bracket as periodicUpdate around the original, plus the gate-closing timer for MAN_THE_GATE | registered squad | proven |
| 31 | Task_MoveToDoor_Gate_ChooseSide_gatePosition (exe-internal, Steam 0x332EF0) | gate guard: side of the gate to stand on | registered squad | inferred (name from plugin message; body only skimmed) |
| 32 | Task_ManTheGate_Update (exe-internal, Steam 0x342BF0) | pure pass-through trampoline; no logic seen | - | proven (no-op) |
| 33 | CharMovement::_NV_setDestination | for MAN_THE_GATE and STAND_AT_GUARD_NODE_HOMEBUILDING_IN_OUT the destination is rewritten to the door position (inside or outside); its failure message wrongly names wantsToEatNow | registered squad | proven |
| 34 | Task_ManTheGate_FindGate (exe-internal, Steam 0x338650) | gate guard: puts the gate building into the task | registered squad | inferred |
| 35 | TaskData::_isRequirementsComplete | for MAN_THE_GATE / STAND_AT_GUARD_NODE_HOMEBUILDING_IN_OUT: requirement met by distance to the door when the 'stay inside gate' switch allows; else original | registered squad | proven |
| 36 | Task_OpenDoor_StartAction (exe-internal, Steam 0x336FC0) | door opening: skipped for locked doors or when the player gave an OPEN_DOOR order; else original | registered squad | inferred |
| 37 | Task_OpenDoor_Update (exe-internal, Steam 0x3370B0) | door opening update variant | registered squad | inferred |
| 38 | Character::_NV_threadedUpdate | sets a process-wide flag byte for the duration of the original when the character's current action or goal is a haul/storage task (COLLECT_OUTPUT_RESOURCE, OPERATE_STORAGE, DITCH_ALL_RESOURCES, PUT_LOOT_IN_STORAGE); after it, for MAN_THE_GATE and the guard-node goals it adds OPEN_DOOR / CLOSE_DOOR orders and fixes their start and end time | registered squad (the flag is read by every inventory hook) | proven |
| 39 | Inventory::takeOneItemOnly | original, then returns null if the flag is set and the returned item is equipped | process-wide flag | proven |
| 40 | Inventory::takeItem_EntireStack | returns false without calling the original if the stack item is equipped | none (no flag check) | proven |
| 41 | InventorySection::canItemGoHere | returns false for an equipped-items section while the flag is set | process-wide flag | proven |
| 42 | InventorySection::_NV_hasRoomForItem | same: false for an equipped-items section while the flag is set | process-wide flag | proven |
| 43 | InventorySection::getValidInventoryPosition | same | process-wide flag | proven |
| 44 | InventorySection::_NV_addItem | same | process-wide flag | proven |
| 45 | AI::findResourceDestinationForMe | sets the 'put resources in storage' mode byte (per squad switch) around the original | registered squad | proven |
| 46 | AI::findResourceDestinationForMyLoot | same, for loot | registered squad | proven |
| 47 | Task_FillMachine_putStolenItemsInStorage (exe-internal, Steam 0x340D40) | wraps the original with the per-squad storage switch for stolen items | registered squad | inferred |
| 48 | Inventory::getResourceItems | post-filters the resource list (food the race can eat, forbidden items) for registered squads | registered squad (via callback character) | proven (structure) |
| 49 | Inventory::getAllStolenItems | post-filters the stolen list by the loot-storage switch | registered squad | proven (structure) |
| 50 | SpeedSelector_getMoveSpeed (exe-internal, Steam 0x3429D0) | when the squad's auto-speed switch is off, replaces the requested speed with the character's own ordered speed (Character virtual getMovementSpeedOrders) | registered squad | proven |
| 51 | Package_WanderingTrader::activateAndSetup (exe-internal, Steam 0x286700) | after the original picks the next town with TownList::getNearishTown from the plugin's target-town list; ends squad actions of the leader | registered squad | proven (structure) |
| 52 | Package_WanderingTrader::signalStart (exe-internal, Steam 0x286960) | travel package start: gated on the squad's members being awake / ready, else original | registered squad | inferred |
| 53 | Package_WanderingTrader::signalEnd (exe-internal, Steam 0x286A10) | travel package end: custom end rule using town type and route index | registered squad | inferred |
| 54 | Package_WanderingTrader::clearMissionTown (exe-internal, Steam 0x288B90) | pure pass-through trampoline | - | proven (no-op) |
| 55 | Tasker::score | original, then per-TaskType multiplier or zeroing by the squad's switches (guard, turret, bodyguard, medic, protect, labour categories, travel); RELAX_IN_TOWN_PACKAGE becomes 0 when findShop finds a shop | registered squad, non-permanent-job tasks | proven |
| 56 | AI::_NV_scoreGoToBed | for a registered squad replaces the bed score: rest when wounded (MedicalSystem::scoreFirstAidNeed against a threshold), sleep inside the work-hour window | registered squad | proven (structure) |
| 57 | AI::_NV_scoreGetOutOfBed | get-up score replaced by wound threshold plus work-hour window | registered squad | proven (structure) |
| 58 | Character::wantsToEatNow | puts the player-interface pointer back into Faction::isPlayer for the original, removes it again after | registered squad (config holds the pointer) | proven |
| 59 | Character::_NV_getMoney | same isPlayer bracket around the original | registered squad | proven |
| 60 | GameWorld::initialisation | after the original: resolves engine data (TaskType table pointers, UI templates) once | none | proven |
| 61 | DialogueWindow::getVisible | null-this guard: returns false if called on a null window, else original | none | proven |

Counts: 61 hooks = 49 exported KenshiLib methods + 12 exe-internal functions. Of the 61, about 17 are UI or persistence only,
2 are plain pass-through trampolines, and 6 are inventory hooks (5 of them read one shared flag). The rest are behaviour hooks.

## 2. Levers in detail (for NPC behaviour)

Reach column key: FCS = data in the mod editor; Lua = KenshiLua (calls bound in its binding reference, or its two callback
kinds: notification, and override that may change a returned value, main thread unless registered for worker threads); C++ =
only our own plugin (a hook by exported name; MinHook multihook lets several plugins hook one function, each detour calls the
original). Class marks follow docs/engine: Ch read, Pr vanilla lever, Mu mutation.

### 2.1 The master lever: Faction::isPlayer (explains most of the plugin)

- Engine fact (proven by the plugin's structure): Faction has a PlayerInterface pointer `isPlayer` at +0x250. When it is
  non-null the engine treats the faction's squads as player-controlled: the squad's AI does not choose goals by itself, it
  only carries out orders. When it is null the same squad runs the ordinary NPC AI: it picks goals, jobs, shops, beds.
- The plugin gives a player squad NPC behaviour by nulling this pointer during the calls of AITaskSytem::periodicUpdate (when
  the character has no player order), and during choosePermaJob (the permanent-job chooser). It then puts the pointer back. For
  Character::wantsToEatNow and Character::_NV_getMoney it does the reverse: it restores the pointer for the call so the
  player rule answers, then removes it again if the surrounding window is open. That shows both functions read isPlayer
  (inferred; the engine bodies were not read).
- NPC use: nothing to copy blindly. An NPC faction has isPlayer null already, so every NPC AI function the plugin hooks
  already runs for NPCs in its NPC branch. The window trick would only be needed to run player-branch code on an NPC. Do not
  set isPlayer on a real NPC faction: the pointer decides UI, selection and orders for the whole faction.
- Reach: Faction.isPlayer is a Lua field (bound RW) and ActivePlatoon.isPlayer too. A Lua write is a lasting write, the
  bracket that makes the trick safe (set, call, restore) cannot be made around an engine-internal call from Lua. C++ only.
- Thread/crash: the plugin does it with no lock, from hooks that can run on different threads (see 4). Unproven which
  thread AITaskSytem::periodicUpdate runs on; Character::_NV_threadedUpdate is by name a worker-thread call.

### 2.2 Eating and wanting to eat

- Engine calls and data: Character::wantsToEatNow(); RaceData::canEat(food, isAnimal); Inventory::getAllItemsWithFunction with
  ITEM_FOOD (3) and ITEM_FOOD_RESTRICTED (15); goals AQUIRE_FOOD_AT_HOMEBASE (0xF3), GRAB_ONE_FOOD (0xF4), EAT_FOOD_ON_GROUND
  (0x103), LOOT_FOOD_AND_STUFF (0x83); MedicalSystem hunger at +0x60 (header).
- Plugin: does not change the eating decision. It only makes wantsToEatNow answer by the player rule while the AI runs in NPC
  mode (2.1). In Tasker::score it multiplies the score of AQUIRE_FOOD_AT_HOMEBASE and GRAB_ONE_FOOD by 10 for a registered
  squad (so the food goals win against other goals), and in shopping/storage it uses RaceData::canEat to keep only food the
  race can eat. Proven.
- For a non-player: the multiplier works for any AI because Tasker::score takes the AI and the AI gives the character. It
  needs no player status. Whether those two goals are in the NPC's package at all is data (FCS packages). The NPC rule inside
  wantsToEatNow was not read: unknown. So the plugin proves a goal-score lever for food goals, not a hunger threshold lever.
- Reach: FCS yes (package tasks); Lua: Character:wantsToEatNow() is bound (read), it is neither a notification nor an override;
  Inventory::getBestFoodItem is an override callback (which food item is picked), Inventory::buyItem too; C++ for the
  threshold (second hook on wantsToEatNow) and for score multipliers. Thread: AI update (inferred).

### 2.3 Shopping: find shop, score, buy, after purchase

- Vanilla chain (task types FIND_A_SHOP 0x75, SHOPPING 0x76, BUY_SHIT 0x77): AI::scoreShopping(subject, pos) is the desire,
  AI::findShop(in, out, justAsking) fills the target shop and returns a score, AI::buySomething(Building*) runs the purchase at
  the shop, AI::boughtShitComplete(subject, pos) says when the goal is over. A shop is a Building whose special function
  (virtual slot 0x2F0, Building::getSpecialFunction) is BF_SHOP (9) with an inventory (RootObject::getInventory, slot 0x160); the
  shop's keeper is found through Building::getResidentSquadLeader, the town through Building::getRealTown / getTown.
- Plugin: for a registered squad with shopping off it returns score 0; with shopping on it replaces target choice (findShop),
  purchase (buySomething) and end test (boughtShitComplete) with its own versions driven by its buy and sell lists. In
  Tasker::score it turns RELAX_IN_TOWN_PACKAGE into 0 when findShop finds a shop, so an idle squad goes shopping instead of
  relaxing. Proven.
- Price figure (its own helper, proven calls): Platoon::iBuyStolenGoods(item), Platoon::iBuyIllegalGoods,
  Character::getFencingSuccessChance(item, thief), InventoryItemBase::isStolen, Town::getLocalTradePriceMult(item),
  Town::getFactionTradeCultureMult(item), TradeCulture::isItemIllegal / hasTradePriceMultiplier / getTradePriceMultiplier.
- After the purchase (its own routine, proven): it removes the item from the seller side, adds a copy (RootObjectFactory::copyItem;
  stack size Item+0x12C) to the other inventory, moves money with the RootObject virtual takeMoney (slot 0x1B0: a negative
  argument credits, a positive one debits, used as a pair on both parties), refreshes the inventory GUI, plays an audio event on
  the character, shows a floating label, writes a log line. If adding fails it destroys the copy with GameWorld::destroy and a
  reason string. It never sells an item that sits in an equipped-items section (section flag at +0xB4).
- For a non-player: the vanilla chain is the NPC chain; it exists for NPCs by design (it takes AI and Platoon). The plugin's
  replacement is not needed for them; what is useful is that each link can be read and biased. Not read: why vanilla NPCs seldom
  buy food (the engine bodies of scoreShopping and findShop were not read).
- Reach: FCS no (shop stock and prices yes: vendor lists, trade culture). Lua: all four AI calls are bound (AI:scoreShopping,
  AI:findShop(in, justAsking) -> hand, AI:buySomething(shop), AI:boughtShitComplete) and AI comes from Character:getAI(); none is
  an override. Override callbacks that touch trade: Character::getFencingSuccessChance, Inventory::buyItem,
  InventoryItemBase::getValueSingle, InventoryGUI::getTraderPriceMultiplier (UI trading only). Hooking the chain: C++.
  Thread: AI update (inferred). Crash: buySomething and the transaction are mutation, run first only in a state where a loss is
  cheap (a probe NPC).

### 2.4 Selling and money

- Selling is the same routine as buying (2.3); what is sellable is decided by the squad's lists plus a stolen-only mode
  (InventoryItemBase::isStolen) and the shop-willingness calls above. The plugin never sells equipped gear.
- Money: Character::_NV_getMoney is bracketed by the isPlayer window (the answer depends on isPlayer: inferred, probably the
  player's shared cash versus the own wallet). Character::takeMoney is bound in Lua (class Mu); the credit sign convention is
  shown by the plugin's own paired use (negative credits). Character::_NV_takeMoney is a Lua notification (fires on any change).
- For a non-player: money moves on any RootObject by the same virtual, so an NPC wallet can be charged and credited. The
  "TAKE_MONEY on a short wallet" case in state.md is not answered by the plugin (it checks the price before it takes).
- Reach: Lua yes (takeMoney, getMoney bound, notification). Thread: any.

### 2.5 Sleep

- Engine calls: AI::_NV_scoreGoToBed(subject, pos), AI::_NV_scoreGetOutOfBed(subject, pos); goals GO_HOME_AND_GO_TO_BED (0x99),
  FIND_BED_AND_PUT_IN (0x6A), GET_OUT_OF_BED (0x74), GET_OUT_OF_BED_ONCE_HEALED (0x101); StateBroadcastData (AI::getStateBroadcast)
  fields isSleeping (+0xB4, a three-state), lastSlept (+0xC0), homeBuilding (+0x48), currentTownLocation (+0x88);
  MedicalSystem::scoreFirstAidNeed(bool) as the wound measure; AI::AIResultsCacher::runTargetFinder to substitute the bed target.
- Plugin: replaces both scores for a registered squad: go to bed when wounded above a threshold (scoreFirstAidNeed) or when
  outside the work-hour window, get up by threshold or window; swaps the bed target finder for the two bed goals (paid-bed
  switch); and in currentActionChecks it cancels a bed goal by wound rules. Proven (structure; threshold values unread).
  The work-hour test is a small helper: total game hours modulo 24 compared with the start and end hour, with wrap past midnight.
- Three shared TaskData durations (RELAX_IN_TOWN_PACKAGE, GO_HOME_AND_GO_TO_BED, PATROL_TOWN) are overwritten around the AI
  update calls and restored after (it calls TaskData::setDurationBased with its own values; the set values read from the
  constants are: relax min from a config value and spread 4, bed 4 and 4, patrol 0.5 and 2 with the time-based end flag).
- For a non-player: all of it is generic AI code (it takes an AI). A native post-hook on _NV_scoreGoToBed/_NV_scoreGetOutOfBed
  can shift when NPCs sleep without any player status. The TaskData duration is shared per task type, so a change affects every
  character that uses that task at once.
- Reach: Lua: AI:scoreGoToBed is bound (read); TaskData fields durationMin, durationFuzz, isDurationBased, endsAfterTime are
  RW in Lua and Tasker:getTaskData() gives the shared object, so the durations are readable and writable from Lua (global
  effect, class Mu). Score hooks: C++. FCS: package task order and times.

### 2.6 Looting

- Engine calls: AI::findSomebodyToLoot(in, out, justAsking), AI::findDisabledAlly, AI::findKOIntruder_town,
  Character::isItOkForMeToLoot (virtual 0x290; a Lua override exists), Inventory::getAllStolenItems, Inventory::getResourceItems,
  AI::findResourceDestinationForMe / ForMyLoot, goals LOOT_THE_DEAD (0xB1), LOOT_TARGET (0x1A), LOOT_CONTAINER (0x11C),
  PUT_LOOT_IN_STORAGE (0xB8), LOOT_RESOURCE_ITEMS_WE_HAVE_STORAGE_FOR (0xF1).
- Plugin: target finders are post-filtered by nulling the out hand (the simple veto): not from a not-real faction, not a carried
  KO intruder (this one has no gate: it applies to every AI), own squad only for rescue; LOOT_THE_DEAD score is doubled for a
  registered squad with looting on; haul/storage goals set a shared flag that stops the engine from filling or taking from
  equipped-gear sections (see 4).
- For a non-player: the veto pattern (call original, then null the out hand) works for any AI and is the cheapest way to stop an
  NPC from a target class. It cannot add targets; for that the plugin replaces the finder (mine/labour, bed).
- Reach: Lua: findSomebodyToLoot and the others are bound AI methods; isItOkForMeToLoot is a Lua override callback, which is the
  existing safe lever for "may this character loot this item". C++ for finder post-filters.

### 2.7 Path failure

- Engine: AITaskSytem::isPathImpossible(hand target) answers from the AI's failed-target memory; the memory is the Lua-readable
  field AITaskSytem.pathFailures (hand to time). The plugin calls it as a pre-filter in its own target scans (labour, haul,
  rescue, item carry), five scanner functions, so a target that failed recently is not tried again. Proven.
- For a non-player: same data on every AI. Use: read pathFailures to learn what an NPC gave up on, or call isPathImpossible
  before sending an NPC to a target.
- Reach: Lua yes (bound call and field). C++ not needed.

### 2.8 Nearest town

- Engine: TownList::getNearestTown(pos, townOwner, exceptTown, myFaction, townType) (5 arguments; exported; the Lua binding of
  the 5-argument form exists on TownList) and TownList::getNearishTown(myFaction, pos, owner, except, publicOnly, typesMask),
  TownList::getAllTowns, TownBase::squaredDistanceTo, TownBase::getKnownName. The plugin uses getNearestTown inside its labour
  and mine finders and getNearishTown inside the travel (wandering trader) package hook to choose the next stop from its list of
  target towns; FactionRelations::isAlly / isEnemy decide which towns count.
- docs/engine/lua-and-native.md says the 5-argument TownList form is unreachable from Lua; the binding reference lists it, so it
  is [unproven] reachable: needs a first-call probe. The 1-argument FactionWarMgr form is proven in game.
- For a non-player: pure geometry and faction rules, no player status; fine.

### 2.9 Permanent jobs

- Engine: AITaskSytem::choosePermaJob(orderedGoals, alreadyHasGoal, urgentOnes, jobsEnabled); TaskData::isPermaJob and the
  TaskData fields permaJob, permaJob_FixedTarget, permaJob_Associated (all RW in Lua); OrdersReceiver jobs list (+0x70),
  permajobs list (+0x88), doJobsEnabled (+0x35); AITaskSytem task repertoire per character.
- Plugin: brackets choosePermaJob with the isPlayer window (so a player squad may take permanent jobs the way an NPC does),
  and in Tasker::score it leaves permanent-job tasks alone (it returns early for them), so it never fights the engine's own job
  choice. It also converts permanent-job scoring away from the work window with currentActionChecks cancelling the goal.
- For a non-player: choosePermaJob already runs for NPC factions. Lever for us: TaskData (Lua RW) to give a task permanent-job
  status or change its association; changes are global per task type.
- Reach: Lua for TaskData; FCS for packages and jobs; C++ for hooks.

### 2.10 Goal packages (AI package assignment)

- Engine: Platoon::getBlackboard(); Blackboard::clearAllPackages(), Blackboard::_addPackage(GameData package, int priority),
  Blackboard::addFallbackPackages(GameData collection), Blackboard::replaceAIPackage(GameData), Blackboard::getCurrentPackage();
  per-character reset: Character::clearAllAIGoals() and CharBody::endAction() (when the character is awake and not sitting);
  the platoon's stored default package collection (Platoon field +0x108).
- Plugin: "set" = for every member clearAllAIGoals and end the current action unless sleeping or sitting, then clear all
  packages and add its list with _addPackage in priority order; "reset" = clear all, add the stock fallback collection, replace
  with the stock package. It runs "reset" for every registered squad before every save (so the saved game holds stock
  packages) and shows a message if the squad has no stock package. The 11 packages are data (FCS) in its mod file.
- For a non-player: the same Blackboard calls are the NPC package levers. Already bound in Lua (clearAllPackages, _addPackage,
  addFallbackPackages, replaceAIPackage), and replaceAIPackage is proven in our game (docs/engine/npc-control.md). What is new
  is _addPackage with a priority integer and clearAllAIGoals+endAction as a clean switch. Unproven in our game: _addPackage,
  addFallbackPackages, clearAllPackages from Lua.

### 2.11 Other levers seen (short)

- Speed: SpeedSelector_getMoveSpeed (exe-internal, Steam 0x3429D0) takes (selector, character, requested speed); the plugin
  replaces the speed argument with Character::getMovementSpeedOrders (virtual 0x2C8). A native hook can force walking or running
  per character. Lua: Platoon.speedOverride is already proven (Tempo).
- Orders: OrdersReceiver::addOrder(TaskType, hand, Vector3, bool, bool) with OPEN_DOOR (0x48) and CLOSE_DOOR (0x49), then the
  order's start and end time fields (Tasker +0x64, +0x68), then AITaskSytem::setTaskExpiryTimer. OrdersReceiver::hasPlayerOrder
  (TaskType) and hasPlayerOrders() tell player orders from AI goals: the plugin leaves player orders alone everywhere.
- Goal cancel: OrdersReceiver::clearCurrentGoal(bool) after the action check, and a veto on clearing for the travel goals
  (WANDERING_TRADER, TRAVEL_TO_TARGET_TOWN, TRAVEL_TO_TARGET_TOWN_FAST, TRAVEL_TO_TARGET_PACKAGE) so a walking squad keeps its goal.
- Operate check: UseableStuff::_NV_couldIOperate for research, training (stat versus required level through CharStats::getStat)
  and turrets.
- Null-guard: DialogueWindow::getVisible is guarded against a null window (an engine crash site the plugin patches).

## 3. What to take for NPC life, ranked, each with its first-call probe

Rule for every native item: hook by exported mangled name through GetProcAddress (not by a header RVA), the first version only
logs (call original, count and write at most a few lines per session), then a change behind a switch. A lock file marks a call
that started and did not finish; a crash leaves it behind and the next session skips the call (our probe_call pattern).

1. Goal-score bias on the existing vanilla goals (hunger, routine). Hook Tasker::score (exported). Proven by the plugin to work
   (multiplier by task type, zero to cancel, the engine's own chooser honours it) and generic (it reaches the character through
   the AI). For hunger: raise AQUIRE_FOOD_AT_HOMEBASE, GRAB_ONE_FOOD, FIND_A_SHOP, SHOPPING when MedicalSystem.hunger (+0x60) is
   low and the character has no food; for routine: damp RELAX_IN_TOWN_PACKAGE, boost PATROL_TOWN, STAY_IN_HOME. Probe: log-only,
   for the five food and shop task types and RELAX, a line per (task, character) at most once an hour of game time with score,
   hunger, faction, food count in pack; throttle hard (the function is hot). Crash risk low (pure float in, float out).
2. Lua-only read probes before any native work (answers what vanilla does): for one hungry NPC standing in a town, once:
   Character:wantsToEatNow(), AI:scoreShopping(self, pos), AI:findShop(self, true) (justAsking true: no state change), the
   AITaskSytem.pathFailures size, and the current goal key; log one line each. This settles whether the vanilla shopping drive
   fires for NPCs at all (open points 4 and 5 in docs/ideas/hunger-world.md). No mutation; use only pcall.
3. Second hook on Character::wantsToEatNow with an NPC rule (return true below a hunger floor when there is edible food in the
   pack; leave players alone: gate by Faction::isPlayer being null). Probe: log-only first: result, hunger, faction, slave
   state, how often per hour. Risk: a wrong "true" for a character with nothing to eat may loop an eat goal; keep the
   floor and require an edible item (RaceData::canEat).
4. Shop-chain bias: AI::scoreShopping post-hook (multiply when hungry and food-less), AI::findShop post-filter that prefers a
   shop with food (BF_SHOP building, inventory has ITEM_FOOD), keep vanilla buySomething. Probe: first Lua call in item 2, then
   the hook log-only. Do not copy the plugin's own buySomething (it replaces the transaction and carries a destroy path).
5. Routine durations: TaskData durations for RELAX_IN_TOWN_PACKAGE, GO_HOME_AND_GO_TO_BED, PATROL_TOWN via Lua (durationMin,
   durationFuzz, setDurationBased). Probe: read the three values once, log them (the vanilla values are unknown to us), change
   only one task for one in-game day and compare. Global effect on everyone: do it knowingly, never bracket per squad.
6. Bed scores: post-hook AI::_NV_scoreGoToBed / _NV_scoreGetOutOfBed by StateBroadcastData (lastSlept, isSleeping) to make NPCs
   sleep by a clock (night) instead of when the engine feels like it. Probe: log-only of (score, hour, isSleeping).
7. Path-failure use: read AITaskSytem.pathFailures and AITaskSytem:isPathImpossible from Lua when sending porters or squads to a
   town (skip targets on the list). Probe: log size and age of the map for three NPCs.
8. Package switching from Lua: Blackboard:_addPackage(pkg, priority), clearAllPackages(), addFallbackPackages(coll), with
   Character:clearAllAIGoals() and CharBody:endAction(). Probe: one test squad (a spawned throwaway squad), read the current
   package name before and after; the lock-file rule applies.
9. Speed: native hook on the speed selector (Steam 0x3429D0, not exported: needs an in-game trace to confirm the address) or the
   Lua Platoon.speedOverride we already use. Low priority.
10. Not worth taking: the plugin's own buy/sell transaction, the labour finders, gate and door tasks, UI, the isPlayer window
   (it is only for running NPC AI on a player squad), travel package edits (the package tasks exist in data).

## 4. Crash view

Overlap with our native plugin: none by function. KMM_Native hooks GameWorld::_NV_mainLoop_GPUSensitiveStuff,
ContextMenu::showContextMenu (salvage), MedicalSystem::canGetUpWakeUp, the three tooltip-data functions,
WorldEventStateQuery::isTrue and ::getFromData. The plugin hooks none of these. Overlap with our Lua is real in two places.

1. One process-wide byte flag drives five inventory hooks (proven; a sixth, takeItem_EntireStack, has no flag, see item 2). Character::_NV_threadedUpdate sets it for the duration of
   the original when the character's current goal is a haul or storage goal, and clears it after. While it is set,
   InventorySection::canItemGoHere, _NV_hasRoomForItem, getValidInventoryPosition and _NV_addItem answer false for any
   equipped-items section, for any inventory of any character, and Inventory::takeOneItemOnly returns null for an equipped item
   after the original already took it. There is no per-thread state or lock. Character::_NV_threadedUpdate is a worker-thread
   call by its name and by our own trap list; our Lua weapon pass (build/KMM_Conductor/scripts/init/KMM_Traces.lua, weapons in
   hand) calls getSection(slot):addItem and inv:addItem on main, and removeItemDontDestroy_returnsItem. If a registered squad
   member runs a haul goal on a worker thread at that moment, our placement of a weapon into the hip or equipped section can be
   refused; our own fallback then drops the weapon at the character's feet (the code logs "wpn FAIL"). Effect: a lost equip, an
   occasional dropped weapon; not a crash by itself. Only when the player has registered autonomous squads in a haul task.
   The takeOneItemOnly veto after the removal is an item leak: the stack is already taken and the caller is told "nothing".
2. Inventory::takeItem_EntireStack has no flag gate: it returns false for any equipped stack, for every caller. Our Lua does not
   call it (not found in build/ scripts), fine; a future native call of ours would meet it.
3. The isPlayer window has no lock (proven: no mutex imports) and flips a faction-wide pointer from hooks that may sit on
   different threads, and Character::_NV_getMoney is also reachable from UI code. A reader on another thread can see null
   (player faction looks like an NPC faction) for the span of one AI call. The restore step puts the pointer back from a copy
   taken when the squad entry was created.
4. Stale-registry hypothesis for the 26.11 crash (inferred, not proven): the registry stores, per squad, the Platoon pointer as
   key and the PlayerInterface pointer as a copy of Faction::isPlayer. On a load the plugin only marks a reload as pending in the
   loadGame hook and reads its settings file later, in the SaveManager::execute hook, after the engine finished loading. Between
   the engine's world teardown and that reload, old entries stay in the registry; a new Platoon allocated at an old address
   would match an old entry, and the restore step would write the old PlayerInterface pointer into Faction::isPlayer. A crash in
   a Platoon method about one second after a second in-session reload is consistent with this. What would settle it: whether the
   settings loader empties the registry before filling it (the loader at library offset 0x32FD0 was not read to the end).
5. Shared TaskData mutation: periodicUpdate and update4Frame overwrite the durations of three tasks and restore them after the
   original, for every registered squad member, on a table shared by all characters. A concurrent AI update of a non-registered
   character sees the temporary values. If our code also writes TaskData durations (not done today) the two would fight.
6. Hot-path cost, not crash: the registry is a linear scan; the scans run on every wantsToEatNow, getMoney, choosePermaJob,
   periodicUpdate, update4Frame, threadedUpdate and every Tasker::score call. Cost grows with the number of registered
   squads. A frame-time spike near our weapon pass is possible but unproven.
7. Fragile on version: the entry point (startPlugin) fills its address tables only if the version string starts with "1.0.65"
   and always runs the install afterwards; there is no abort. On another build the 12 exe-internal targets stay null (their
   AddHook calls fail with the plugin's own log line) and the 49 exported ones install; code that later calls an exe-internal
   pointer (the shared TaskData lookups in the duration brackets) would call null (inferred). The installed build is 1.0.65 Steam,
   so this does not bite today.
8. The Steam-table shift differs by region (section 0). Our rule "header RVA plus 0x4B0" must not be used to address any of these.
9. Save: before every save the plugin rewrites each registered squad's package set (stock fallback) and writes its side file;
   a save made with the plugin enabled contains stock packages, a save made after the plugin was removed has no trace of it.

## 5. What stayed unread

- The bodies of the engine functions themselves: Character::wantsToEatNow (what the player rule and the NPC rule are),
  AI::findShop and AI::scoreShopping (vanilla), Faction::isPlayer readers. Only the plugin's calls were read, not the exe.
- The plugin's own transaction helper beyond its calls (stack split rules, section choice), the price helper numbers, the
  labour/haul finders in detail (five scanner functions seen by their engine calls only), the gate and door task hooks (bodies
  skimmed), the three UI builders, config file format, language/locale code, the package list in its .mod (read earlier only
  by records).
- Meaning of several registry offsets (+0x143..+0x147, +0x10C, +0x10D, +0x200..+0x202) is inferred from the screen order, not
  from names; the hour fields +0xF8, +0xFC are proven by use.
- Thread of AITaskSytem::periodicUpdate, update4Frame, choosePermaJob: not provable from the library.
- Whether EscMenu (Steam 0x916250) is the escape menu constructor or a method: its name comes from the plugin's own message.
- The settings loader (library offset 0x32FD0) end to end, which decides section 4 item 4.
- Which values the three TaskData durations have in vanilla.
