# Robbery: how NPCs take cats and goods from beaten characters

Lua and plugin files named here belonged to the original-engine layer (readable at the tag `v1.3-original`).

28.11. Facts and levers only; no code, data or game file was changed. Companion topics (equipment use and selling, organ
and part harvesting, bounties) are in other files.

Tags: [data] read from the installed load order (4 base files + 667 mods, tools/kmod.py); [code] engine headers or
KenshiLua docs, never traced by us; [game] seen in our logs or the save "Campaign C" (26.11); [cl x] the game's
changelog.txt, version x (developer intent for that version); [kz:slug] kenshi.zone page; [excerpt] search summary of a
page that was not opened (unverified); [infer] my reading, unverified.

## 1. Short answer
- Vanilla data takes no cats from a downed character: none of its dialogues on the looting events (16 and 18) or on
  "I defeated squad" (60) has a money action [data].
- In this build one third-party mod, "Money theft.mod", adds it: fixed sums in tiers, through a line the robber says
  while looting. Player only; no NPC-from-NPC cats robbery was found in data or code of ours.
- Goods are taken by AI tasks. Which item is picked is decided by engine code; AI_TASK and AI_PACKAGE records hold no
  item filter [data].
- Nothing read so far shows the cats robbery having happened in the campaign.

## 2. Cats

### 2.1 Engine paths
| what | detail | tag |
|---|---|---|
| Player wallet | save record CAMERA, value "player money" (36160 in the save read); `Character:getMoney` returns it, the player platoon's own `Ownerships` money reads 0 | [game] probe.log 16.11 `money=516 via=Character:getMoney ownerships=0` |
| NPC money | per squad: PLATOON value "money" (208 platoons: 66 at 0, median 1000, max 70322); engine `Ownerships.money` | [game] save; [code] Platoon.h |
| Starting NPC money | CHARACTER "money min/max" (max > 0 on 3508 of 3637 records) | [data] |
| Money as an object | `MoneyItem` (item function ITEM_MONEY 14); CHARACTER and VENDOR_LIST "money item min/max/prob" (114 and 74 records with a chance) | [data], [code] |
| Dialogue action | DIALOG_ACTION `TAKE_MONEY` (8) on a line; the amount is the integer on the line's effect reference; no fraction or formula field | [data], [code] Dialogue.h |
| Functions | `Character::takeMoney/getMoney`, `Ownerships::takeMoney/takeMoneyByForce/getMoney/addMoney/setMoney`, `Inventory::takeMoney/getMoney`, `DialogLineData::getMoneyCostForLine` | [code] |

No engine function or data field was found that moves cats as part of looting by itself. What `TAKE_MONEY` does when the
wallet holds less than the amount, and whether it credits the speaker's squad, is not established.

### 2.2 Looting events
Dialogue events EV_LOOTING_WEAPON_ONLY (32) "only taking their weapon because I need it or I'm in a hurry" and
EV_LOOTING_EVERYTHING (33) "just taking everything I can ... or because he's dead"; target is the victim [data:
fcs_enums.def]. Merged world: 22 dialogues on event 32, 24 on 33; the only money action among them is one mod dialogue
listed on both. Event I_DEFEATED_SQUAD (15, 148 dialogues) has no money action [data].

### 2.3 "Money theft.mod" (Workshop 2888373595, author Batrach, chain position 565 of 671)
Records: DIALOGUE `11-Money theft.mod` "looting money", 102 lines, 142 conditions/actions, items 553-556, changes to 12
dialogue packages. Only later edit by another mod: KMM_Fix sets the icon of item 553 [data].
- Dialogue: monologue, for enemies, "chance permanent" 60 (fcs.def for lines: whether the character has the option at
  all, saved forever; the same keys sit on this DIALOGUE), "chance temporary" 80 (whether it is used) [data].
- Conditions: target IS_PLAYER, target in talking range, target knocked out (IS_KO), player money > 50 [data].
- Branches: target squad size, then (small squads) the player's best town level, then money held; the take line carries
  `TAKE_MONEY`, its child line is spoken by the target and has "give item", so the same sum lands on the robber as money
  items [data; the direction of "give item" is infer]. 13 of 15 take lines match to the cat; the 750 and 50 lines give
  749 and 49 [data].
- Amounts used: 50, 100, 250, 500, 750, 1000, 2500, 5000, 7500, 10000, 20000, 40000, 60000, 80000, 100000. The money
  items are vanilla Cats (1) and String of Cats (10) plus the mod's Rope of Cats (100), 1,000c, 10,000c, 100,000c.

Sum taken per firing, player best town level below 1. Computed from the records assuming the engine takes the passing
child line with the highest "score bonus" [infer]; columns are the downed player's squad size.

| cats held (just over) | 1 | 2 | 3 | 4 | 5 | 6-10 | 11-30 | 31-50 | 51+ |
|---|---|---|---|---|---|---|---|---|---|
| 50 | 50 | 0 | 0 | 50 | 0 | 0 | 0 | 0 | 0 |
| 500 | 500 | 250 | 100 | 100 | 100 | 0 | 0 | 0 | 0 |
| 1,000 | 1000 | 500 | 100 | 250 | 250 | 100 | 0 | 0 | 0 |
| 2,500 | 2500 | 1000 | 750 | 500 | 500 | 250 | 50 | 0 | 0 |
| 5,000 | 5000 | 2500 | 1000 | 1000 | 1000 | 500 | 100 | 50 | 0 |
| 10,000 | 10000 | 5000 | 2500 | 2500 | 2500 | 1000 | 250 | 100 | 0 |
| 20,000 | 20000 | 10000 | 7500 | 5000 | 7500 | 2500 | 500 | 500 | 0 |
| 50,000 | 40000 | 20000 | 10000 | 10000 | 10000 | 5000 | 1000 | 750 | 0 |
| 100,000 and more | 100000 | 60000 | 40000 | 20000 | 20000 | 10000 | 2500 | 1000 | 0 |

- Town level 1: squads of 1-5 get one common column: 100 / 250 / 500 / 1000 / 2500 / 7500 / 10000 / 20000 (from just over
  500 to 100,000+; nothing at 50). Town level 2 or more: squads of 1-10 get 100 / 250 / 500 / 1000 / 2500 / 5000 / 10000
  (from just over 1,000). Larger squads as in the table [infer from data].
- So the share falls with wealth and squad size: a lone character holding 1,000,000 loses at most 100,000 per firing.
- Other event-33 dialogues sit in the same packages (1-4 per package, e.g. "Bandit loot everything", "Merc looting"),
  so the money line competes with them; how the engine picks is not established. No repetition limit; several looters
  firing in turn is untested.

### 2.4 Who can say the line
- Direct packages (12): starving bandits; Npc THUG / bandit - Base 1; Npc Shek Warrior - Base 1; Npc CIVILIAN Basic 1;
  Dust bandit base; Npc SUNDEMON Base 1; Npc OUTLAW Basic 1; Npc TOUGH Shopguard Basic 1; Npc TOUGH Merc Basic 1; Npc
  MEAN tough - Base; Empire farmer bandit (all on event 33); Npc SKELETON BAD Base 1 (event 32, weapon-only) [data].
- With inheritance: 258 packages, 1428 CHARACTER records, 771 squad templates that override dialogue with one of them,
  15 factions whose default package holds it (Starving Bandits, Sand ninjas, Deadcat, Shek Kingdom, Cannibal Hunters,
  Swampers, Trade Ninjas, White Eyebrow Clan, Black Dragon Ninjas, Black Desert Ninjas, Vagrants, Grass Pirates, Bar
  Thugs, Deadcat Refugees, Gunsmiths) [data].
- The line needs a looting event, so a squad that never loots should never say it [infer]. Road and campaign templates
  where one member has both the line and a loot task: 260 of 1077 (section 4).

### 2.5 Cats demanded from standing characters (not from the beaten)
Separate dialogues with `TAKE_MONEY` on choices the player answers (340 dialogues hold the action in all, 139 of them
vanilla records; not classified one by one). Robbery-like examples and their sums [data]: Dust bandit tax collector
(100, 2000; named "Unfinished", used by a diplomatic assault), Black Dog extortion (700, 2500), UC rogue extortion
(1000-3000), bounty extortion (300-1100), uniform bribe (500-2000), KMM patrol search (500-5000). Dust Bandit base fee
of 2,000 every two days or be looted [kz:dust-bandits].

### 2.6 NPC from NPC
The robbery dialogue requires a player target. No other dialogue or AI task that moves cats between NPC squads was found.
NPC loot of money items (objects) is ordinary item looting. For moving NPC cats the lever seen is `Ownerships` (5.2).

## 3. Goods

### 3.1 Tasks (AI_TASK holds only enum, classification, targeting, ending [data])
Packages = AI_PACKAGE records referencing the task directly, vanilla -> merged. Class 2 non-urgent, 3 urgent.

| task record | enum | class | packages | note |
|---|---|---|---|---|
| Looting corpses and food `5196-gamedata.base` | LOOT_THE_DEAD 177 | 2 | 12 -> 40 | main road looting |
| Looting weapons (new) `5004669-Bandit Variety.mod` (first in Kaizo.mod) | STRIP_TARGETS_WEAPONS 181 | 2 | 0 -> 5 | third party; reaches more through inheritance |
| Looting food from base(desperate) `2590-gamedata.base` | LOOT_FOOD_AND_STUFF 131 | 3 | 3 -> 4 | raids |
| Looting food from base (nonurgent) `5007599-Kaizo.mod` | 131 | 2 | 0 -> 1 | raids |
| confiscate stolen goods `12829-gamedata.base` | LOOT_STOLEN_GOODS 212 | 2 | 2 -> 3 | police addons |
| Put loot in storage `5232-gamedata.base` | PUT_LOOT_IN_STORAGE 184 | 2 | merged 26 | carrying home |
| Don't be unarmed `5132-gamedata.base` | NOT_BE_UNARMED 42 | 2 | 17 -> 45 | weapon replacement [infer] |
| Slave watching/stripping `5222-gamedata.base` | SLAVE_WATCHING 183 | 2 | slave and cage packages | strips slaves (record name) |
| New slave processing `64613-rebirth.mod` | NEW_SLAVE_PROCESSING 260 | 2 | 2 -> 4 | vault prison, reaver and rebirth slaver patrols |

Enums with no AI_TASK record, so engine- or player-driven if used: LOOT_TARGET 26 (player order),
LOOT_TO_REPLACE_MISSING_WEAPON 178, PROCESS_AND_STRIP_NEW_SLAVE 182.

### 3.2 Packages
- Third-party addon "-addon loot stuff (new)" `5004541-Bandit Variety.mod` (Leader, Squad, Squad2): loot the dead weight
  100, weapon looting 100, don't be unarmed, put loot in storage. Inherited by: Wandering from town to town; Patrol map
  (short range) LOOTING; Guard building, capture and loot; Patrol map (short range) running looting; Patrol between towns
  --EXPERIMENTAL--; Wandering travel with looting; Reaper HQ AI; Wandering (Aggressive); KMM hold the road; KMM rival
  prospecting (looting, long range) [data].
- "-addon loot stuff hungry (new)" `5004759-Bandit Variety.mod`: loot the dead 110, weapons 130, unarmed 10, storage,
  eating food on the ground 230. Inherited by: Starver Patrol (+ aggressive); Squatters and looters; Reaper squatters and
  looters; Escaping slave- protect allies first [data].
- Weight edits: "Patrol map (short range) LOOTING" loot the dead 0 -> 100 (Kaizo.mod); "Patrol map reavers" and "Guard
  building, capture and loot" 0 -> 10; police "confiscate stolen goods" (weight 90) extended from leader to squad
  [data]. Reference fields are hour from, hour to, weight; [kz:starving-bandits] "weight 24" is the end hour.
- Campaign phase packages with a task: loot the dead 2 of 179 vanilla campaigns -> 7 of 534; food 3 -> 5; capture
  7 -> 7; weapon looting 0 [data].

### 3.3 What gets taken
No data filter by value, type or faction exists on these records; the choice is in engine code. Evidence of its shape:
- `AI::findSomeoneToLoot(wantAWeapon)`, `findSomebodyToLoot`, `isItemLootable`, `targetHasBeenLooted`,
  `targetHasBeenLootedOfResources`, `findSomethingToLootFoodFrom`, `findAnimalsToLoot`, `carryingExcessLoot`,
  `Inventory::getExcessLoot`, `Character::isItOkForMeToLoot(victim, item)` [code]. Two modes (weapon only, everything)
  match the two looting events [infer].
- Developer notes: unarmed NPCs loot a weapon if needed, some "just loot everything", NPCs equip looted gear if better
  [cl 0.72.0]; hungry bandits take resources [cl 0.62.0]; bandits take more food and meat from downed animals [cl 0.98.0]
  and food from containers [cl 0.99.20]; weapon looting has a maximum range [cl 0.94.5]; no looting of a carried victim
  [cl 0.74.0] or while playing dead [cl 0.99.12]; NPCs can be tagged looters; looting bandits, criminals or slaves is no
  crime [cl 0.93.16].
- Starving bandits take food (also from pack animals), mostly leave the rest [kz:starving-bandits, marked there as
  unconfirmed against data]. Ordinary bandits take gear and leave [kz:knockout-death].
- Player reports, [excerpt]: NPCs take weapons far more reliably than armour; some say armour looting stopped; a full
  inventory ends the taking; one report of about 40k cats taken by a Dust Bandit camp, another of none (mods unknown)
  ([thread](https://steamcommunity.com/app/233860/discussions/0/2921102177267869524),
  [thread](https://steamcommunity.com/app/233860/discussions/0/1697168437871736937),
  [wiki Hungry Bandit](https://kenshi.fandom.com/wiki/Hungry_Bandit)).
- Game option "Bandits loot the player" (tooltip "Makes life unfair"), `GameplayOptions.banditsLootPlayer` [data:
  main.pot; code]. Which tasks and dialogues it gates, and its value in this campaign, were not established.

### 3.4 Who carries it and what happens after
- The member that runs the task takes the items; packages give the tasks separately to Leader, Squad and Squad2, and a
  few characters hold tasks of their own [data]. How the engine picks among members is not described.
- Items sit in that character's inventory and are saved with the squad. Squads with the storage task move loot home
  [cl 0.98.17 fixed slavers not storing slave loot]. Items carry a proper owner and stolen state (`Item::properOwner`,
  `isStolen`, `notifyTheftFrom`) [code]. Better gear may be equipped [cl 0.72.0].

### 3.5 Already in our runtime
- `KMM_Traces` loot watcher (`loot_scan`): NPC squads standing near a downed character of another faction, away from the
  player (defaults 5000 radius, victim not within 2000 of a player character, 400 s window); counts the inventory gain,
  equips a clearly better looted piece (`Inventory:equipItem`), reports the gain to the economy and a rumour. It moves no
  item itself. 120 "loot carried" lines in debug.log from 13.11 to 26.11 [game: gains seen; the source of each gain is
  not proven]. The equip step has no log line of its own.
- `KMM_RelicRace` moves stacks from ruin containers into a leader (`removeItemDontDestroy_returnsItem` + `addItem`).

## 4. Who robs, who captures, who ignores
Count of squad templates placed on roads or in campaigns, merged world (faction from the template, else the referring
faction list, else the leader). Templates, not spawn frequency; world-state variants included; a package stack
overstates what runs at once; campaigns swap in phase packages. "cats+goods" = one member has both the money line and a
loot task. Goods = tasks 177/181/131. Capture = capture-slaves or kidnap-and-cage.

Totals, vanilla -> merged: templates 262 -> 1077; goods only 52 -> 341; goods and capture 8 -> 32; capture only
28 -> 104; neither 174 -> 600; cats+goods 0 -> 260.

| faction | templates | cats+goods | goods | weapon looting | capture | vanilla: templates / goods / capture |
|---|---|---|---|---|---|---|
| Starving Bandits | 33 | 32 | 32 | 32 | 0 | 5 / 4 / 0 |
| Dust Bandits | 9 | 8 | 9 | 9 | 0 | 4 / 4 / 0 |
| Band of Bones | 7 | 7 | 7 | 7 | 0 | 2 / 2 / 0 |
| Black Dragon Ninjas | 9 | 9 | 9 | 8 | 1 | 1 / 1 / 0 |
| Holy Nation Outlaws | 8 | 8 | 8 | 7 | 0 | 2 / 2 / 0 |
| Rebel Farmers | 7 | 6 | 6 | 6 | 0 | 6 / 5 / 0 |
| Red Sabres | 5 | 5 | 5 | 5 | 0 | 2 / 2 / 0 |
| Bloodraiders | 5 | 5 | 5 | 5 | 0 | 2 / 2 / 0 |
| Swamp Ninjas | 5 | 5 | 5 | 5 | 0 | 3 / 3 / 0 |
| Sand ninjas | 8 | 5 | 5 | 5 | 0 | 2 / 0 / 0 |
| Twinblades | 6 | 5 | 5 | 5 | 0 | 0 / 0 / 0 |
| White Eyebrow Clan | 6 | 5 | 5 | 5 | 1 | 0 / 0 / 0 |
| Flotsam Ninjas | 14 | 6 | 6 | 5 | 0 | 2 / 0 / 0 |
| Crab Raiders | 14 | 4 | 4 | 1 | 0 | 10 / 3 / 0 |
| Kral's Chosen | 9 | 1 | 1 | 1 | 0 | 5 / 0 / 0 |
| Shrieking Bandits | 10 | 0 | 10 | 10 | 0 | 1 / 0 / 0 |
| Rusty Raiders | 11 | 0 | 8 | 8 | 0 | 0 / 0 / 0 |
| Reavers | 5 | 0 | 4 | 0 | 5 | 3 / 3 / 3 |
| Slave Traders | 12 | 12 | 12 | 12 | 12 | 9 / 0 / 9 |
| Southern Hive | 15 | 0 | 12 | 1 | 10 | 7 / 6 / 6 |
| Tech Hunters | 26 | 20 | 25 | 25 | 0 | 4 / 0 / 0 |
| Nomads | 17 | 12 | 12 | 12 | 0 | 4 / 0 / 0 |
| Drifters | 18 | 7 | 11 | 11 | 0 | 4 / 2 / 0 |
| Western Hive | 23 | 0 | 16 | 16 | 0 | 7 / 3 / 0 |
| The Holy Nation | 37 | 8 | 14 | 14 | 2 | 16 / 0 / 1 |
| United Cities | 26 | 1 | 8 | 8 | 0 | 16 / 3 / 0 |
| Shek Kingdom | 21 | 7 | 7 | 7 | 0 | 13 / 1 / 0 |
| Skin Bandits | 9 | 0 | 0 | 0 | 8 | 2 / 0 / 2 |
| Fogmen | 18 | 0 | 0 | 0 | 10 | 6 / 0 / 4 |
| Fishmen | 8 | 0 | 0 | 0 | 8 | 2 / 0 / 2 |
| Canhead Exiles (vanilla Cannibals record) | 16 | 0 | 0 | 0 | 14 | 3 / 0 / 3 |
| Skull Collectors | 6 | 0 | 0 | 0 | 6 | 0 / 0 / 0 |
| Manhunters | 5 | 0 | 0 | 0 | 5 | 4 / 0 / 4 |
| Anti-Slavers | 8 | 0 | 0 | 0 | 0 | 7 / 0 / 0 |
| Old Machines (animals and beasts likewise) | 64 | 0 | 0 | 0 | 0 | 11 / 0 / 0 |

- Travellers, traders and state patrols carry loot tasks in the merged world through the shared wandering packages.
  Whether such a squad loots a neutral or only a hostile downed character is not established.
- Public descriptions of captors (slavers enslave, cannibals and Fogmen carry off, Skin Bandits strip and peel, guards
  jail) agree with the capture column [kz:knockout-death].

## 5. Engine levers

### 5.1 Data
| lever | changes | limit |
|---|---|---|
| Effect value on `TAKE_MONEY` references; the money and squad conditions; extra tiers | sum taken per tier | fixed integers only; "give item" must be edited to match |
| DIALOGUE chances; package lists; competing event-33 dialogues | how often and who | selection rule unknown; "chance permanent" is saved per character |
| AI_PACKAGE task references (task, hours, weight); inheritance of the loot addons | who loots, how eagerly | no item choice; a squad already saved may keep its old package (unverified) |
| AI_TASK classification | priority of looting against other duties | applies to every holder of the record |
| NEW_SLAVE_PROCESSING, SLAVE_WATCHING references | stripping of captives | tied to capture and slave behaviour |
| CHARACTER money and money item fields | what NPCs carry to be looted | spawn-time only |

### 5.2 Runtime (KenshiLua) and plugin
| call or hook | proof |
|---|---|
| `Character:getMoney` on a player character | [game] |
| `Ownerships:getMoney/setMoney` on NPC trader squads | [game] KMM_Tempo "TILL" lines, written value read back |
| `Character:takeMoney` (negative sum too), `Ownerships:takeMoney/takeMoneyByForce/addMoney`, `Inventory:takeMoney` | [code] never traced |
| `Dialogue::_checkCondition` override | [game] KMM_Diplo "DIPLO_COND hook live" |
| `Dialogue::_doActions` notify; line reference "run lua script" (script runs after the line's actions); `DialogLineData.actions`, `DialogAction.key/value` writable | [code]; no trace |
| `Character::_NV_takeMoney` notify (fires on any money change, worker threads) | [code] |
| `createItem` + `Inventory:addItem`; `getAllItems`; `removeItemAutoDestroy` on shop stock | [game] |
| `removeItemDontDestroy_returnsItem` + `addItem` crate to carrier | [game]; a crash on 17.11 (heap corruption) came from destroy-on-fail with a full inventory, noted in kmm_town.lua |
| removing a worn item from a character | never traced |
| `Inventory:equipItem` on an NPC | used by Traces and Conductor; no confirming trace recorded in docs/engine |
| `Item:isStolen`, `getValueAll`, `setProperOwner`, `notifyTheftFrom` | [code]; RelicRace calls the first two, no trace seen |
| `Character:addOrder(LOOT_TARGET)` | no log line shows such an order taking effect |
| `Character::_NV_isItOkForMeToLoot` override (worker threads) | [code]; whether NPC looting asks it is unknown |
| AI loot functions via `OrdersReceiver.aiImplementation` | [code] |
| Native plugin hook on the loot or money functions | header RVAs are GOG; Steam is shifted: untrusted without a trace |

## 6. Options

### 6.1 "Robbers take almost all cats"
| option | lever | risk (crash / save) | cannot |
|---|---|---|---|
| A. Denser and higher tiers in the mod's tree; drop the squad-size and town-level reductions (own override records) | data | low / saved characters keep their rolled dialogue options | an exact share; anything above the top tier unless tiers are added; fire without a looting event; NPC victims |
| B. Widen carriers: more packages, higher chances, remove competing lines, give loot tasks | data | low / package change on saved squads unverified | guarantee that this line is picked; squads that never loot |
| C. After the line, take a share: script on the line or `_doActions` notify, `getMoney` then `takeMoney`; credit the robber squad or hand items | runtime | unproven write on the player wallet; hook may run off the main thread / money change is saved | act when the line does not fire |
| D. Rewrite `DialogAction.value` in memory before the action (e.g. from the proven condition override) | runtime | unproven engine-struct write on a shared line object / value not saved [infer] | guaranteed ordering; independence from the dialogue |
| E. No dialogue: poll for downed player characters with a hostile squad over them, then C's calls | runtime | same unproven write; false positives / saved | know that anyone actually looted |
| F. Plugin hook on loot or money functions | native | highest: untraced Steam addresses / - | be trusted without an in-game trace |

### 6.2 "Strip some better gear"
| option | lever | risk (crash / save) | cannot |
|---|---|---|---|
| A. More squads and higher weight for loot-the-dead and weapon looting | data | low / saved squads unverified | choose items or value; force armour taking |
| B. Strip-captive tasks on more captor packages | data | low data risk; changes capture behaviour (effect on non-slaves unverified) | apply to squads that do not capture |
| C. Move chosen stacks from victim to a robber (`removeItemDontDestroy_returnsItem` + `addItem`, then optional `equipItem`) | runtime | proven only crate to carrier; worn items untraced; full inventory has crashed before / items move permanently | show a looting animation; tag the crime without `notifyTheftFrom`; act on unloaded squads |
| D. Order the robber to loot (`addOrder(LOOT_TARGET)`) | runtime | untraced order / none known | control what is taken |
| E. `isItOkForMeToLoot` override to allow or veto items | runtime | worker-thread hook, hot path / none known | make an NPC start looting; unknown whether consulted |
| F. Plugin hook on the AI's item choice | native | highest / - | be trusted without a trace |

## 7. Not established
- Whether `TAKE_MONEY` in a monologue removes cats in game, and how often the money line wins over other looting lines.
- The effect of "Bandits loot the player" and its current value.
- The engine's item choice: order, value rule, armour, victim faction filter, inventory limit.
- Whether neutral squads loot a neutral downed character.
- Money items 553, 555, 556 (28 stacks) lie in zone files and some NPC squads of the save although only the dialogue
  references them; most likely ordinary money-item generation picked them [infer], not robbery.
- Item 555 "10,000c" carries the description "100,000 Cats" [data].
