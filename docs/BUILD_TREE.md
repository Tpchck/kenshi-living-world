# BUILD_TREE - build menu and research tree (stream BUILD, 2026-11-16)

Files: generator `tools/streams/build.py`, rules `rules/streams/build.json`, test `tools/streams/test_build_menu.py`. The stream runs right after `tech` (`tools/build/kmm_build.py` DATA_STREAMS) and sees the merged chain vanilla, then 663 mods, then KMM_Tech (counts are of 16.11). It creates no new records: only deltas to existing RESEARCH and BUILDING records.

Marks: "(data)" = checked in data, "(code)" = checked in KenshiLib headers, "?" = engine behaviour inferred.

## How the game decides what shows in the menu

- A building is visible to the player if a researched research unlocks it (`RESEARCH.enable buildings`). Buildings no research unlocks (town houses, NPC furniture) do not reach the menu. (data: vanilla NPC buildings are not in research; code: `Research::isBuildingResearched`, Research.h:53).
- A menu item = the tab `building category` + the group `building group`; variants of one group are paged by arrows (`BuildModeWindow::BuildingGroup`, `buildingTypePrev/Next`, gui/BuildModeWindow.h). Vanilla holds Stone Mine I-VI and Camp Bed that way. These fields are interface-only (fcs.def: "category it is listed in").
- The Castaway start (fix.json `survival_start`) sets no research. As with Rock Bottom, the vanilla `_Default Start` stays (5359-gamedata.base). ? engine, from the data of vanilla starts.
- A `blueprint only` research does not appear without a blueprint seller (vanilla carriers of knowledge: shops, NPCs).

## Rules (build.json)

| Code | Rule | Lever |
|---|---|---|
| D1 | Exact clone (everything equal except name, description, layout, price; function by content, instances too): only the canonical one is visible | the reference is removed from enable buildings; the clone's research gets the canonical one |
| D2 | Near-duplicate: one menu item. Key: a working building (mining, research table, production, generator, bed, training, stall, bench, furnace, turret, battery, repair bed, farm) by function without mesh; a limited storage by "what it stores"; decor, light, furniture by mesh set | `building group` (+ `building category`) |
| L | The layout of the mods "Buildings Category Tweaks - *" is senior: if the last writer of a category or group is BCT the field is not changed. Free variants join the BCT tab and group | - |
| C | Merge scattered tabs: SC * to vanilla, Storage tabs to STORAGE, Beekeeping, Cloaks, FIRELOCKS, =Trash= to FURNITURE - Trash, WH40k tabs and KMM_Tech benches to one tab RELICS | `building category` |
| R1 | One building, one research between different families (vanilla = 4 vanilla files). The earliest stays: start, level, the building mod's research, vanilla. Duplicates inside one family are the author's design (Flour Storage in three vanilla ones) and are left | enable buildings |
| R2 | A dead end (no content, not a prerequisite, not a level upgrade) is hidden | `blueprint only` |
| R3 | `is level upgrade` only on vanilla Tech Levels; removed on Sensible Training (Dodge/Martial Arts III) and Soulbody (SC Automatic Flour Grinding), otherwise the table level was raised around the books | value |
| R4 | Relic ones: mods wh40k_imperial_forces, TEXT TEXTURE (40K Related Research), 40K Necrons, Death Korps of Krieg and categories /40K, WH40k, Necron/ go to level 6, category Relics, roots require Relic Studies (KMM_Tech). Free ones get a price: Ancient Science Book x6, Engineering Research x4, 20000 | level, category, requirements, cost, money |
| R5 | Foreign technology (Soulbody, soul crystals) not before level 4 | level |
| R6 | level >= level of prerequisites; an energy consumer not before the first generator. Levels only go up. An upgrade target before its base is not an error (vanilla builds it directly) | level |

## Result on the merged chain (offline run of all streams in memory)

| | before | after |
|---|---|---|
| buildings in the menu (records) | 5134 | 5126 (8 exact clones hidden) |
| menu items (tab + group) | 1583 | 1573 |
| tabs | 83 | 53 |
| near-duplicate classes in different items | 452 category violations, 194 groups | 0 (257 classes merged) |
| BCT layout exceptions (a duplicate in two pinned tabs) | - | 10 (e.g. Camp Storage in CAMPING and BSS storages in STORAGE - Old) |
| research below the level of its prerequisite | 28 | 0 |
| mod "level upgrades" | 3 | 0 |
| relic research not behind Relic Studies | 22 | 0 |
| cross references of research to one building removed | - | 144 |
| dead-end research hidden | - | 1 (Primitive Tech, Less Early Raids: the start already gives it all) |

Menu items are about as many as before: exact duplicates and scattered variants are merged (food/ore storages from vanilla, BSS, Soulbody, Forgotten Buildings in one item), while Clutter's display weapons were regrouped from "by kind" groups into "by weapon" groups (the kind is paged by arrows). Vanilla levels moved only for two researches that Crafting Redux put behind its own steps (Advanced Weapon Smithing to 4, Advanced Weapon Grades to 5): they could not be learned earlier anyway.

## The tree by step (table level = vanilla Tech Level; the number is reachable researches)

- **Step 0. Naked in the desert** (start, 19): Small Shack, Small Research Bench, Stone Mine, Manual Stone Processor, Torch Post, Camp Bed, Vegetable Farm; mod camp items: Primitive Shack/Stone Mine/Stone Processor/**Primitive Iron Refinery** (Less Early Raids), campfires, a stash, seats and shelters (Sensible Nomadism), burials (Tombs), stone piles for the sling, field beds. Ore is hand-mined from natural nodes (Iron/Copper Resource, Iron Rock): nothing to build.
- **Step 1. Farm, household, manual production** (level 1, 246): farms, storage, kitchen, cloth, leather, **Iron Plates** (Manual Iron Refinery and Iron Refinery I-III), windmill and fuel generator, simple walls, beds, Basic Weapon Smithing. Exit: Tech Level 2 (books x6).
- **Step 2. Craft and weapons** (level 2, 288): leather armour, bolts, distilling, smelting, medicine. Exit: Tech Level 3 (books x10).
- **Step 3. Ore by machine, steel, heavy armour** (level 3, 286): **Ore Drill**, Steel Bars, Plate Armour, Electrical Crafting, batteries. Exit: Tech Level 4 (Ancient Science Book x4: ruins and Tech Hunters).
- **Step 4. Knowledge of the ancients** (levels 4-5, 194+83): Semi-/Fully Automatic Ore Drill, Copper Alloys, Iron Plates 5 (Refinery IV), hydroponics, robotics; Soulbody foreign technology (SC drills, smelters, storages) starts here. Exit: Tech Level 6 (AI Core x2).
- **Step 5. AI cores** (level 6, 108 with relics): master tanning (Crafting Redux), skeleton limbs, Hive Cybernetics.
- **Step 6. Relics**: Relic Studies, Expedition Kit, Forge-Pattern Armour / Relic Weapon Patterns, Cogitator Reconstruction, Relic Reconstruction, Relic Foundry Rites (KMM_Tech; the top is forging relics). Behind Relic Studies: WH40k Imperial Forces, Death Korps of Krieg, 40K Related Research (TEXT TEXTURE; the price is found blueprints), Necron research. Menu tab RELICS.

## Border with ore (KMM_Ore was retired 26.11, T-016; the list below is history)

Place in the tree (sids of mining and smelting buildings; yield and depletion belonged to the ore stream):
- start: 13-Less Early Raids.mod Primitive Iron Refinery (manual);
- level 1, Iron Plates: 47237-rebirth.mod Manual Iron Refinery; 42167/42168/42169-gamedata.base Iron Refinery I-III (energy);
- level 3, Ore Drill: 2096-gamedata.base Ore Drill, 56977-Copper drill.mod Copper Ore Drill; Steel Bars: 5007282-Weapon Craft Training.mod Iron Beating Station;
- level 4: 2097 Ore Drill II, 56978 Copper Ore Drill II (Semi-Automatic), 50018-rebirth.mod Copper Alloy Bench, SC Iron/Copper Ore Drill 5008195-198/5008204-207, SC Iron Refinery 5008231/234-236;
- level 5: 2098 Ore Drill III (Automated), 56979 Copper Ore Drill III, 1532831-rebirth.mod Iron Refinery IV, SC Auto Drill 5008199-202/5008208-211, SC Iron Refinery II 5008237-240.
- Ore Mine I-III (2056/2094/2095) are not built by the player: vanilla itself removed the Ore Mining research (rebirth.mod REMOVED); not restored.
- The test holds: manual/primitive smelting not later than automation. SC colour variants are merged into one item; sids intact.

## Save compatibility (one long campaign)

A save stores learned research and placed buildings by sid. The BUILD stream creates no records of its own, so its sids do not drift.

Safe after the campaign started:
- change `building category` / `building group` (interface only), rules D2/C/L;
- add buildings to research, add new research (in KMM_Tech only at the END of the `buildings` and `research` lists);
- raise level and price, add prerequisites to not yet learned research (the learned is not rolled back);
- hide a building from the menu (placed ones stand; new ones cannot be built).

Unsafe:
- delete or rename sids of RESEARCH/BUILDING records; insert or reorder nodes in the middle of `tech.json` (ModBuilder hands out KMM_Tech sids in order: a shift changes the meaning of already learned sids);
- remove a building from a research the player already learned, if no other path to it is open: it disappears from the menu;
- change `is level upgrade` of vanilla Tech Levels and the table level of already learned steps;
- switch KMM_Tech off while relic research is learned (their sids vanish from the data).

## Checks

- `python -I -X utf8 tools/streams/test_build_menu.py`: stubs; `--full`: the merged context, streams tech+build in memory, file writes forbidden; a second run of build on a shuffled record order gives the same mod.
- The full chain of all streams runs through an offline harness with write redirection: 0 field conflicts with other streams, 0 fcsdef errors, 0 broken references, the .mod round trip matches.
- Wiring into mods.cfg: `rules/load_order.json` (list `kmm`) needs `KMM_Build` after `KMM_Tech`.
