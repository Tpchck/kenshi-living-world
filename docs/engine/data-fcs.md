---
topic: FCS data model (.mod records), change/REMOVED semantics, load order, resource lookup, what data alone can do
sources: early reference notes on data, FCS limits, change/REMOVED rules, data decisions, load order and record fields (merged into this file; older copies in git history); docs/MOD_SET.md (change/REMOVED rules)
last_verified: 2026-11-23
---

> Reference on the original engine, read through KenshiLib, KenshiLua and the game's data. The calls and our old modules named here do not exist on Meitou; its own behaviour: [meitou.md](meitou.md).

Tags: [game] seen in a game log or a real save; [code] present in fcs.def / fcs_enums.def / KenshiLib header / tools reader; [exe] key string found in
  kenshi_x64.exe; [?] guess.
Note on [exe]: a found key string proves the engine reads the key; a missing string proves nothing (MSVC inlines keys <= 15 chars, some keys are built from
  pieces).
Vanilla record counts: SQUAD_TEMPLATE 965, FACTION 103, TOWN 348, BIOME_GROUP 77, AI_PACKAGE 220, AI_TASK 126, FACTION_CAMPAIGN 180, WORLD_EVENT_STATE 152
  [code: kmod over gamedata.base+rebirth+Newwworld+Dialogue].
More counts: DIALOGUE 1904, DIALOGUE_LINE 22828, DIALOG_ACTION 21179, DIALOGUE_PACKAGE 293, RESEARCH 185, VENDOR_LIST 159, ITEMS_CULTURE 12,
  ITEM_PLACEMENT_GROUP 21, ARTIFACTS 1, CONSTANTS 1 [code].
UNIQUE_SQUAD_TEMPLATE 2, SINGLE_DIPLOMATIC_ASSAULT 11 [code]. fcs.def defines 119 type groups; some keys live on shared groups such as [ITEM,MAP_ITEM] [code].

## 1. .mod record semantics
### 1.1 Records and change flags
- `.mod` = list of records: type, id, name, stringID (sid), `save_data`/change flag, `values` (scalars), `refs` (typed lists with v0/v1/v2), instances [code:
  tools reader].
- `change` bit 1 = CHANGED (1 CHANGED, 3 CHANGED|RENAMED); bit 2 = RENAMED; change 0 = NEW; change 2 creates a record too [code].
- Change record applies: scalar values replace by key; refs merge by target (a ref with the DELETED marker values removes the target); name replaced [code].
- A mod edit of a sid that does not exist with `change & 1` is skipped; the game logs "Item X modified by M does not exist" [game: 54 of 54 warnings
  predicted, 2026-11-19].
- Change 0 and 2 create the record even if absent: 24 268 sids exist only through change 2, with no warnings [game].
- Core files (gamedata.base, Newwworld, Dialogue, rebirth) mark every record as changed: strict skip rule is not applied to them in our reader [code].
- Same-sid deltas from several mods fold in load order: scalar values last wins; refs and instances sequentially; first delta's change flag kept (merge tool)
  [code].
- `.mod` format version 17 (merge tool output) [code]; dependencies/references headers are merged without the source mods [code].

### 1.2 REMOVED / DELETED
- `"REMOVED": True` deletes a record (1921 records in 740 vanilla/workshop files); `"DELETED": True` is our builder's delete marker (never appears in
  third-party files) [game: matches the log; code].
- A record with REMOVED leaves the world; a later edit of it counts as an edit of a missing record (skipped if change & 1) [game].
- Only a creating record (change 0 or 2) later in the chain brings the sid back [code].
- Our stream reader keeps REMOVED records visible as plain values so sequential `KMM_*` sids do not shift; the game-semantics reader deletes them;
  `ghost_filter` cuts what the game removes at write time [code].
- A delta that edits a record removed earlier in the chain is dropped when writing [code].
- Deleting a known technology (RESEARCH) may break a save [?]; new records are always safe [?].

### 1.3 Template copies
- A change record holds only the changed fields; copying it as a template gives a stub (missing footprint/mesh/item function): resolve the record with its
  pending change applied over the context record [code].

## 2. Load order and resources
### 2.1 Load order
- Order of mods = order of lines in `data/mods.cfg`; later mod overrides earlier on the same sid [game].
- mods.cfg is written only by the generator: base (official load order) -> WH layer -> EXTRA -> our `KMM_*` (rules/load_order.json) [code].
- Generator checks: mod exists on disk; every dependency present and earlier; no mods excluded by audit; body-file owners; module layer; launcher registry
  `data/__mods.list` knows all mods [code].
- Launcher appends new subscriptions to the end of mods.cfg if the registry lacks them; the generator pre-writes names into the registry [code].
- A crash at load with a ~20-line mods.cfg means the game was started outside Steam; regenerate with the generator [game].
- RE_Kenshi plugins load in mod order after LoadMods; KenshiLua is a base-layer mod loaded earlier; `KMM_Native` must be listed in the "kmm" group of
  load_order.json or the generator will not enable it [code].
- CONSTANTS is one record: per field the later loaded mod wins; KMM_Fix loads after Merged and is the single owner of the xp fields [code].
- Later mods that return a vanilla value over another mod's edit ("rollbacks": 401-403 found) cancel the other mod; most third-party rollbacks are deliberate
  [code].
- Full-record copies (e.g. MEGA Item Integration) revert earlier mods' fields (Capacitor price 2000 -> 150, Kaizo residents) [code].
- Forgotten Buildings overwrites 146 placement fields (`max slope` 9999 -> 45) [code].

### 2.2 Resource lookup
- Mesh/texture/sound resources are found by file name (Ogre), not by mod path; the same name in a later mod overrides the earlier file [?: our check treats a
  same-name different-content resource as an override].
- Our mod-list check allows same-name resource overlap only from a whitelist (`dup_ok`) and forbids third-party mods that ship body base files (masks,
  skeletons) [code].
- Item `icon` is a path `./mods/<mod folder>/<path>`; the game does not draw inventory icons larger than 1024 px (shows blank); icons moved by compilations
  point to folders without the file [game: Southern Bee Larva 1672x2508 blank, Western Bee Larva 113x174 drawn].
- Fix path: downscaled copy (longest side <= 512) at `./mods/KMM_Fix/icons/<mod>/<same path>`, `icon` re-pointed; unmoved files located by longest path-tail
  match [code].
- An override of a heavy texture by a smaller file with the same path and name inside a KMM mod is planned and "must be checked that the override is taken" [?].
- Level-2 / 2048 -> 1024 texture downsizing by copies is on; a crash for the player is worse than losing detail [?].
- Dedup does not move vanilla buildings out of their category [game: build rule].

## 3. Record types and key fields
Fields are FCS keys; v0/v1/v2 are ref values. All [code] (fcs.def) unless marked.

### 3.1 World and squads
- BIOME_GROUP: `homeless spawns` (SQUAD_TEMPLATE, v0 weight), `homeless spawn amount` (squads per zone), `nests` (TOWN weight), `num nests`, `arrival dialog`
  (64 vanilla), `faction gen` (not in exe [?]).
- Homeless squad without `faction` logs `no faction for homeless squad` and is not spawned [game: Ancient Adventurer, V-One Squad [recruitable], 2026-11-14].
- SQUAD_TEMPLATE: `squad/squad2/leader` (CHARACTER min,max), `AI packages` (v0 priority), `faction`, `world state` (121 vanilla), `generation info`
  (FACTION_TEMPLATE), `choosefrom list`, `num random chars`, `roaming military`, `patrol approaches towns`, `blood smell mult`.
- More SQUAD_TEMPLATE: `regenerates`, `gear/item artifacts base value`, `special items`, `prisoners/slaves/housemates`, `vendors`, `buys stolen/illegal`,
  `vendors refresh time`, `dont multiply`, `force speed`, `is trader`.
- New templates are safe; a composition edit shows on new spawns only; a broken CHARACTER ref [?].
- UNIQUE_SQUAD_TEMPLATE + FACTION `special squads`: v0 = copies kept (scaled by faction health/population), `persistent`, `replacement time` (hours),
  `missions` (DIPLOMATIC_ASSAULTS) [code].
- `FactionUniqueSquadManager` handles respawn; only 2 vanilla examples; behaviour on live-save edit untested [?].
- TOWN: `residents` (v0 count, v1 priority), `residents override`, `bar squads` (v0 count, v1 % chance), `roaming squads`, `default resident`, `override town`
  (117 vanilla), `world state` (126), `trade culture`, `gear/item artifacts min/max value`, `loot spawn`, `type`, `is secret`, `unexplored name`.
- TownType: 0 NEST, 1 OUTPOST, 2 TOWN, 3 VILLAGE, 4 RUINS, 5 SLAVE_CAMP, 6 MILITARY, 7 PRISON, 8 NEST_MARKER, 9 POI [code].
- `override town`: variant TOWN list, each with its own `world state`; when true the town is populated by the variant (Bark -> prosperous/half
  destroyed/malnourished) [code].
- Town population is stored in the save; whether `residents` edits show after the town refreshes, and whether a new TOWN/nest needs import or a new game [?].
- FACTION: `relations`, `coexistence`, `campaigns`, `biomes/no-go zones`, `squads/residents/squad default`, `special squads`, `legal system`, `offers
  bounties`, `trade culture`, `item spawns *`, `AI Goals` (AI_TASK, v1 priority), `heals strangers`, `trustworthy`, `roaming population`, `max prosperity`,
  `run away ratio *`.
- FACTION `effect of anger/happy`, `emotion fade rate`, `business relations`, `enemy classification`, `rank*`: present in fcs.def, no exe string [?].
- NEW_GAME_STARTOFF: `squad`, `town`, `money`, `research`, `faction relations`; new game only [code].

### 3.2 AI
- AI_PACKAGE: `Leader/Squad/Squad2/Slave AI Goals` (AI_TASK: v0..v1 hour window, v2 weight), `signal func` (SIG_*), `unloaded func` (UPJOB_*), `inherits
  from`, `Leads to` (`AIPackage::leadsToPackage`), `contract end dialog delivery`, `contract end talk passive`, `clears existing jobs`.
- Several packages per squad: higher v0 wins; the squad returns to the lower one when the higher is done [code].
- `unloaded func` = behaviour off-screen: UnloadedPlatoonJob 0 NONE, 1 PATROL_TOWN, 2 PATROL_SHORTRANGE, 3 PATROL_LONGRANGE, 4 GOHOME, 5 TRAVEL_TARGET, 6
  TRAVEL_TARGET_FAST [code].
- `signal func` (BlackboardSignalFunctions): 6 SIG_START_PATROL, 7 DIPLOMAT_MISSION, 8 DEFEAT_SQUAD, 12 BODYGUARD, 16 WANDERING_TOWN_TO_TOWN, 17
  HANG_OUT_AT_BAR, 18 RAIDING_WEAK_VILLAGES, 19-21 WAR_*, 29 PASSING_BY_TOWN_ASSAULT, 30 OCCUPY_CONQUERED_TOWN, SIG_TIMED_CONTRACT (for `AI contract`) [code].
- AI_TASK: `enum` (taskType, ~300), `classification` (taskPriority 0 JUST_ACTION, 1 FLUFF, 2 NON_URGENT, 3 URGENT, 4 OBEDIENCE), `targeting`, `ending` [code].
- Task examples: HUNT_BOUNTIES, LOOT_THE_DEAD, WANDERER, WANDERING_TRADER, PROSPECTING, CAPTURE_NEW_SLAVES, GO_TO_THE_BAR_AND_DRINK, TOWN_STALKER,
  HUNTING_BLOODSMELL; a wrong enum or targeting leaves the squad idle [?].
- New packages are safe; `clears existing jobs` is in fcs.def, no exe string [?].
- Day rhythm by data (day work, evening bar) needs only AI_PACKAGE hour windows; `unloaded func` moves rivals around the world off-screen [code].

### 3.3 Campaigns and world flags
- FACTION_CAMPAIGN: `key` (ASSAULT_TOWN 164 / CONQUER 0 / DEFEND 12 / TRADER_VISIT 4 vanilla), `squads to use`, `num forces`, `territorial triggers` (`chance
  per day`, `range near/far`, `repeat limit`, `target population min`), `target characters` (61 vanilla), `world state` (120), `victory/loss trigger` (v0-v1
  hours, v2 %).
- More: `faction override`, `trigger player ally`, `special leader`, `specific target NPC`, `pt1/pt2/retreat/victory AI *`, `travel speed *`, `ignores nogo
  zones`, `ignores chance mults`, `lock campaign/unlock campaign` (DIALOGUE_LINE).
- WarCampaignEnum: 0 ASSAULT_TOWN, 1 CONQUER_TOWN, 2 DEFEND_TOWN, 3 TRADER_VISIT [code].
- Start paths: territorial (player within `range near/far` of faction towns, campaign listed in `FACTION.campaigns`, `chance per day`, `repeat limit` days);
  dialogue `trigger campaign`; chain `victory/loss trigger` [code].
- Phases GATHERING -> ASSAULTING -> RETREATING / VICTORY with their own AI packages; `target characters = true` targets the player squad, no base needed [code].
- Territorial start only if the campaign is in `FACTION.campaigns` [code]; a faction without a raid map point sends no raids; base wealth does not scale raid
  size [?].
- No sieges between NPCs: a military campaign always targets the player's town [?].
- Failure strings (exe): `campaign start failed due to world states or dead leader:`, `error: campaign with [trigger player ally] has no override faction:`
  [exe].
- `FactionWarMgr::triggerCampaign` has 3 overloads; Lua uses overload [2] (7 args); `CampaignData::territorialTriggerScore`; no game trace yet [?].
- WORLD_EVENT_STATE: `NPC is` / `NPC is NOT` (CHARACTER, v0 0 dead / 1 alive / 2 imprisoned), `town okay` (TOWN 1/0), `player ally` / `player enemy`
  (FACTION), `player involvement` [code].
- Used on SQUAD_TEMPLATE, TOWN (spawn and override), FACTION_CAMPAIGN, DIALOGUE, LINE; multiple rows AND together; v0 1/0 = truth value [code].
- State is computed from live game state (`WorldEventStateQuery::isTrue`, `checkAllStatesInObject`), apparently not saved [?].
- `world state` sees: a specific NPC, alliance/war of the player with a faction, town intact/destroyed [code]; the override-town swap fires after the town
  unloads [?].
- SINGLE_DIPLOMATIC_ASSAULT / DIPLOMATIC_ASSAULTS: `main squad`, `AI packages`, `dialogue`, `dialogue squad`, `is aggressive`, `repeat timer hours min/max`,
  `delivery AI package`, `fallback AI package`; used only via UNIQUE_SQUAD_TEMPLATE.missions (2 vanilla) [code].

### 3.4 Dialogue, items, economy, research records
- Dialogue records: see items-trade-dialogue-saves.md section 8 (DIALOGUE, DIALOGUE_LINE, DIALOG_ACTION, DIALOGUE_PACKAGE, LUA_SCRIPT 322).
- VENDOR_LIST / ITEM_PLACEMENT_GROUP / ITEMS_CULTURE / ARTIFACTS / RESEARCH fields: see the same file, sections 3, 2, 6.
- ARTIFACTS lists: `weapons/armours(hq)/crossbows/robotics/items`; CHARACTER shares them via `gear/item artifacts base value` [code].
- CHARACTER (template): `blueprints`, `inventory` (fixed: every entry is given at quantity v0, v1 ignored [game]), `weapons/clothing` (chances), `weapon level`, `armour grade`, `money min/max`, `wages`, `dialogue`,
  `dialogue package`, `announcement dialogue`, `unique replacement spawn` (14 vanilla), `shopping`, `is trader`, `NPC class` [code].
- `money min` was not an exe string but the key exists and is read (built from pieces) [?].
- Locational damage: `CHARACTER."starting health"` -> LOCATIONAL_DAMAGE `val0 < -100` = amputation at start (used for limb replacement) [code].
- NPC robotic limbs: `CHARACTER."robot limbs"` LIMB_REPLACEMENT (val0 quality, val1 relative chance; quality < 0 keeps the own limb); the engine rolls each limb slot (LIMB_REPLACEMENT `slot` 50-53) among the entries of that slot. 427 characters use it in the merged world, all from "NPCs Equip Robot Limbs.mod" (vanilla 0); save 24.11 shows NPCs wearing them [game] (Dummy limbs quality -1 weight 940-980 against 2-60 per robotic entry, about 4 % per limb). A slot with no keep entry always gets a prosthesis. `CHARACTER."inventory"` takes ITEM only (no limbs); limbs travel in VENDOR_LIST `robotics` (shops, loot spawns) and in SQUAD_TEMPLATE `vendors` (stock or camp loot) [game: fcs.def, data scan]. Used by tools/streams/cyber.py (T-014).
- BUILDING_FUNCTIONALITY `world resource mining` (1 IRON, 3 COPPER) sets which map layer a production building reads [code].
- ITEM: `item function`, `persistent`, `stackable`, `quality`, `charges`, `profitability`, `production time`, `food crop`, `trade item` [code].

### 3.5 CONSTANTS (one record, `110-gamedata.quack`)
- XP: `exp gain multiplier` (3.0), `skill diff xp 2x bonus` (10.0: opponent N levels higher -> x2, rising to about x6), `skill diff xp 0x penalty` (opponent
  20 levels lower -> x0, floor x0.1), `xp rate *` [code].
- Hunger: `starvation time`, `encumbrance hunger rate`, `food quality mult`; prices: `trade profit margins`, `loot price mult*`, `*_price mult`; factions:
  `max squad size`, `max squads`, `max faction size` (<= 256) [code].
- Research: `research rate`, `research level increase rate`; combat and medicine fields; engine class `GlobalConstants`; strings `exp gain multiplier`, `skill
  diff xp 2x bonus` in exe [exe].
- Read at load; save is untouched; one record, last loaded mod wins per field [?].
- We set bonus 10 -> 5 and penalty 50 -> 30 (KMM_Fix, sole owner, loaded after Merged); a "Weaklings give XP" mod edit is overridden on purpose [code].
- `CONSTANTS.damage resistance randomised` is absent from fcs.def [code].

## 4. Enum codes
- EventTriggerEnum (75), DialogConditionEnum (80), DialogActionEnum (60): listed in items-trade-dialogue-saves.md section 8.2 (checked against
  Enums.h/Dialogue.h).
- itemType (E): `LUA_SCRIPT` 322, `FACTION_CAMPAIGN` 93, `DIALOGUE` 18, `DIALOGUE_LINE` 19, `SQUAD_TEMPLATE` 52 [code].
- TaskType (E) used by Lua orders: MELEE_ATTACK 4, CHOOSE_ENEMY_AND_ATTACK 9, ATTACK_ENEMIES 16, FIRST_AID_ORDER 25, LOOT_TARGET 26, STAY_CLOSE_TO_TARGET 31,
  RUN_AWAY 35, GET_NEAR_TO 40, FOLLOW_PLAYER_ORDER 44, BODYGUARD 45, CHASE 46, TRAVEL_TO_TARGET_TOWN 53, DEFEAT_SQUAD 101, FIND_AND_RESCUE 105 [code].
- No STAND_STILL in TaskType; TaskType 87/152/189 and 221 PRETEND_TO_OPERATE_MACHINERY relate to mining work [?].
- SquadType: 2 = SQ_ROAMING [code]; MiningResource enum 1 IRON, 3 COPPER [code].
- FactionRelations.FactionEvent: ATTACKED_US_*, DEFEATED_ONE_OF_US_*, KILLED_ONE_OF_US_DIRECTLY/INDIRECTLY, EXECUTED_ONE_OF_US, AIDED_US_IN_BATTLE,
  FIRST_AIDED_US, TAKEN_TO_BED, CAPTURED_US [code].

## 5. What data alone can do (limits)
"Campaign" column: whether a running save picks it up (new squads, dialogues, campaigns do).
| Mechanic | Data only? | Vanilla tool | Confidence | Running save |
|---|---|---|---|---|
| Rival grows with the player | partly, in steps | squads of 2-3 tiers, dialogue conditions, campaign chain | medium | yes |
| Reward by wealth and squad | partly, in steps, at talk time | DC_PlayerMoney, DC_Squad_Size, DA_ASSIGN_BOUNTY | medium | yes |
| Town changes owner | yes, on a set condition | town override + world state | high | in question |
| Goods shortage | static/steps yes; by stock no | vendor lists, price multipliers, town override | high | after shop refresh |
| Ore depletion | no | none | high | n/a |
| Master/sparring with XP | approximately | strong NPC, DA_FLAG_TEMP_ENEMY, XP multiplier up to x6 | medium | yes |
| Recruit race | "take away" yes; "be first" no | recruit in a rival squad, dialogue conditions | low | yes |
| Rival raids the base | yes | faction campaigns, Trigger Campaign | high | yes |
| NPC remembers a meeting | yes, limited | DC_Met_Target_Before (whole faction), flag via relation with a dummy faction + world state | medium | yes |
- Progress branching: DC_Squad_Size, DC_Players_Best_Town_Level, DC_Player_Tech_Level (1-6); a living NPC's stats do not grow by data [code].
- Left for the runtime: ore depletion, price by stock, smooth growth, wealth counting items, time races, NPC-vs-NPC sieges [code].
- Data-only loop design (rival ladder / tribute or hunt / base raid): a new rival faction, three mechanics in turn, log sign = relation change with a flag
  faction (`flag_rival_met`, `flag_tribute_paid/refused`) [?].
- Ladder idea: kill the leader -> next step takes revenge (world state "leader dead"); spare -> he remembers and offers a recruit or alliance [?].
- Loss trigger -> revenge campaign after N hours: stronger opponent returns [?].

## 6. Data rules from the build
- `homeless spawns` entries without a faction: fix by leader/members faction, else vanilla roaming faction (Drifters/Gutters/No Faction); never remove from
  spawn [code: DECISIONS].
- Wild tribes (Fogmen, Fog Fiends, Cannibals, Bandit Variety tribes): helmet/metal/plate banned from own culture (wardrobe `savage.ban_rx`), only trophy with
  weight `trophy_share` [code].
- CHARACTER.clothing ref with v0 < 0 is the native "[no item]"; do not delete (Armoured Hood on Fogman = variant without helmet) [code].
- Dedup: clones are judged by value fields and refs; a difference only inside .mesh/.dds is invisible except through file names in fields [code].
- Third-party mods are never edited; sequential KMM sids must stay stable across builds (streams sort before rng, deterministic) [code].
- A failed build leaves old `build/*.mod`; check before installing [code].
- Mods with DLL: 39 (RE_Kenshi); with Lua: KenshiLua and Children of Kenshi; GrowthManager CK only touches the player's squad (`setRace`) [code].

## Used by
- Streams: relics (homeless spawns), glue (coexistence), cleanup, merged, town (AI packages, bar squads), economy (vendors, money, ITEMS_CULTURE via items
  helper), elite (special squads, WORLD_EVENT_STATE), traces (squad/character templates), behavior (relations).
- Streams: diplo (DIALOGUE, DIALOG_ACTION), fix (CONSTANTS xp, NEW_GAME_STARTOFF, dialogue fixes), tech (RESEARCH), wardrobe (VENDOR_LIST), atlas (towns).
- Build: `kmm_build` (kmod apply with game semantics, `ghost_filter`), `mods_cfg` generator (load order), `icon_fix`, `merge_mods`, `modules`.
- Conductor module calls `FactionWarMgr::triggerCampaign`; Native plugin overrides WORLD_EVENT_STATE (`ws_set`); see lua-and-native.md.

## Conflicts
- data.md lists as "dead fields" (no fcs.def, no exe): `set AI package`, `delivery AI package`, `effect of anger/happy`, `emotion fade rate`, `business
  relations`, `enemy classification`, `AI_PACKAGE.clears existing jobs`, `repeat timer hours *`.
  fcs.def contains all of them except `set AI package` and `CONSTANTS.damage resistance randomised`; evidence supports: only those two are certainly absent;
    the rest exist but are unconfirmed in exe [code].
- MODULES.md "REMOVED vs DELETED: apply checked only DELETED" (old reader bug) vs kmod now handling both; evidence supports current reader (REMOVED deletes,
  strict skip rule, 54/54 match) [game].
- data.md: ITEMS_CULTURE `trade prices` "v0 = percent"; fcs.def comment "(val1)": stream code writes v0 as vanilla; unresolved [?].
- data.md: `faction gen`, `money min` marked "not in exe" yet read by the engine (key built from pieces); fcs.def has them; treated as read [code].
- data.md claims world-state flags are "not saved ?" while fcs_limits says "town swap after unload / pending in save": unresolved [?].
- fcs_limits says a relation with a dummy faction can act as a flag; data.md does not list it; fcs_limits only (no game trace) [?].
- ARCH (resource override) expects a same-name file in a KMM mod to win; mods_cfg check says same-name overlap overrides the earlier mod; neither verified in
  game [?].
