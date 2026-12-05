# DEDUP - duplicates in the build and merge candidates (2026-11-12)

> Historic analysis of 12.11. Later work built on it: KMM_Merged (merge of small data mods with an equivalence check), `rules/merged_manifest.json`, `rules/excluded_mods.json`, the catalog exclusions. Numbers are of 12.11 and are not kept current.

Method: one offline pass over 789 files (4 core + 785 from mods.cfg, 0 read errors) through `tools/kmod.py`. The scripts lived in a temporary folder `dedup/` (scan.py, scan2.py, an3..an7.py). Nothing in the build was changed. Numbers come from .mod data; the effect on wardrobe pools and load time is estimated, not measured.

## 1. Summary of findings

| # | Finding | Numbers |
|---|---|---|
| 1 | New ARMOUR/WEAPON/CROSSBOW/ITEM records in mods (the data has no separate BLUEPRINT type) | 8437 (ARMOUR 7200, ITEM 818, WEAPON 332, CROSSBOW 87). Vanilla for comparison: 513 |
| 2 | Of these, in one mod, Animation - Collection Pack (MEGA AIO, 48 MB) | 6401 (76%) |
| 3 | Exact clones: all lines, numbers and references equal; name, description and sometimes price differ | 806 groups, 3181 extra records (ARMOUR 2976, ITEM 205); 3003 of them in ACP |
| 4 | Same mesh and visual, different stats (variants, not clones) | 507 groups, 5239 records beyond the first (ACP 4798) |
| 5 | Same name and type on different records | 135 groups, 145 extra (ACP 124); only 12 groups between mods |
| 6 | "Recolour" families (names like Name (Black)/(Blue), colored, [alt]) | 329 families, 1692 extra; records with colored/[alt]/dyed in the name: 1040 (ACP 1030) |
| 7 | Clones between different mods | 11 groups, almost all ITEM notes, books, heads (harmless) |
| 8 | Mod items with the same visual as a vanilla one | 3482 (ACP 3301); with the same stats too 171; with the same name 23 |
| 9 | (record, field) pairs written by 2 or more mods | 17715: equal value 2038 (empty duplication), different 15677 (overlap) |
| 10 | Mods with at least 95% of their field edits overridden later (from 15 edits) | 18; fully repeating the winner: Better Storage System - Upgradeable Tiers (344 of 344), SCAR's pathfinding fix (52 of 54) |
| 11 | Pairs of small mods with at least 60% shared edited records | 166 pairs, mostly a cluster of about 10 animation mods sharing 29 records |
| 12 | Merge candidates: pure data mods without resources, without references to them, not KMM | 166 of 770 (apart from 50 empty author separators); under 500 records: 155 (7940 records, 1.98 MB); INT_MAX deletions in them: 0 |
| 13 | Of the 155: no later conflicts from other mods | 86 (3838 records) safe at once; 69 have a later edit of the same fields by another mod |
| 14 | Small mods with resources (meshes, textures), without dll/json/lua and without references | 123; merge only if resources stay in the source folder, not recommended |
| 15 | Mods with dll/json/lua | 52, do not touch |

## 2. Item duplicates: what hurts

Clones come almost entirely from one mod, Animation - Collection Pack (ACP): the authors ship one item under dozens of names. Examples: 132 samurai helmets, 129 samurai armours, 128 Holy Chest Plate (Black/Blue/Green...), 38 Cargopants [padded] (colours), 27 Samurai Helmet A (colored)/[alt]. Checked by hand on the Samurai Armour group: only name and description differ.

Harmful:
- Wardrobe pools (KMM_Wardrobe): 2976 armour clones blur the choice. An item's chance in a pool follows the number of records, so a group of 129 clones weighs as 129 different items. The most noticeable harm.
- Shops and vendor lists: clones clutter the range. Moderate.
- Blueprints and crafting: craft shortcuts on clones add menu rows. Small (RESEARCH duplicates were not counted).
- Loot picking in Economy by pools: moderate.

Harmless:
- ITEM clones (205): notes, books, letters on a shared mesh (item_parchment 78, item_book 34 and more) with different story text.
- Visual equals vanilla but stats differ (3311 of 3482): variants, not duplicates.
- Name matches with vanilla (23, e.g. Ninja Zukin, Severed Cannibal *): look by hand; the replacement is usually intended.

## 3. Duplicate functions and field conflicts

- Most overlaps are normal: winners MEGA - Item Integration Patch (2793 pairs), Pathfinding - Collection Pack (1153), Buildings Category Tweaks (865 + 669), Hivers/YAKNM - Collection Pack. Of our streams KMM_Wardrobe (1557) and KMM_Economy (816) win; they override Side Quest (400) and Kaizo (342 + 215) by design.
- Largest "one mod overwrites another": Talkative Kenshi by TK Clean Fix (1093 fields), Clutter and Forgotten Buildings by their own Buildings Category Tweaks (865 and 576), Colorfull Animals by Symbiosis - More Animal Colors (405) and Pathfinding Collection Pack (336), More Dogs by Symbiosis - More Dogs (337), RecruitPrisoners by RecruitPrisoners - Tweaks (372). Their field edits are dead but they must not be switched off without a check: they carry new records.
- Fully repeating the winner: Better Storage System - Upgradeable Tiers (all 344 edits) and SCAR's pathfinding fix (52 of 54 equal to Pathfinding - Collection Pack). Candidates to switch off after a check for new records.
- Versions of the same thing: Sharper Blunts and Slightly Adjusted Blunt Weapons (6 records, 100% shared); Xbow_Female_Fix and RadiantFacesHN (5 records, 100%); Yet More Idle Animations in three variants (original, AGO Edition, AGO BC Patch; 94-97% overlap).
- Mods whose field edits are almost all overridden (from 15 edits): Gambling - Dice Odds and Evens (61 of 61), Lolulile Customized Headgear integration (57 of 60), Modified Samurai Armor (41 of 42), HungerWars (38 of 38), Faction Caravans (35 of 36), BBgoatsBeastforge_worldadditions (31), Kit's Weapon Pack (21), Town of Shem (18 of 20), Sugoi Nagai Katana (19), Wandering Swordmen (18), oni_revision (17), Believer + Book Craft (16), wooden_staff (16). What else they do (new records) needs a separate look.
- No "belt slot" cluster: by name only beltonion (3 records) and Vanilla Aesthetic Patch - Oni Hat - Belt Slot hats addition (7 records, VENDOR_LIST); they do not overlap. Repeating economy and trader patches by name: 10, no significant overlap. No duplicate clusters of races, factions or research.

## 4. Merge candidates

Criterion: only .mod/.info/.img/preview as resources, no dll/json/lua, no mod lists it in dependencies/references, not KMM_, not an empty separator. Total 166, of them 155 small (under 500 records).

Saving: mods.cfg slots minus 154 of 785 (about 20%). Data volume is only 1.98 MB of 130 MB, so the gain is per-mod overhead (opening a file, merge block, dependencies), of the order of seconds at start, not measured. The 50 empty author separators can be removed from mods.cfg (no risk, cosmetic).

Risks:
1. Override order: Merged sits at the place of the last participant. 69 of the 155 have a later edit of the same fields by another mod; split them into segments (several KMM_Merged_N) or leave them out. 86 are safe at once. The estimate is conservative: all later mods were counted, not only those between participants.
2. Frozen Steam updates: the copy does not update. Cured by an md5 manifest of the sources (`rules/merged_manifest.json`): on mismatch the generator warns and rebuilds.
3. INT_MAX deletions: the candidates have none, but the generator must carry them as they are.
4. Relative resource paths: the selected mods have no resources; do not include the 123 mods with resources.
5. Dependencies: 59 candidates have dependencies beyond the core; Merged gets their union and sits after all of them.
6. Saves: stringIDs stay (kmod does not rename them) but the mod list in the save changes. For a running campaign this is the main risk: do it before a new start or test on a test save.
7. Header: merge block, last_id and save_count are rebuilt; a round trip is mandatory.

Safe variant (KMM_Merged):
- the generator reads the list `rules/merge_list.json` and takes sources in mods.cfg order;
- records are laid down in sequence keeping change flags and deletions (no folding into one layer);
- dependencies and references are merged (without the participants themselves);
- round-trip check: `kmod.load_chain` for the chain with the sources and the chain with Merged must give the same sids, fields and references; a difference fails the build;
- mods_cfg.py switches the sources off only after the check passes, puts Merged at the position of the last participant, and the "higher" dependency check stays;
- start with the 86 safe ones, add the rest in portions.

## 5. How to decide without editing third-party mods

- One canonical representative per clone group (806 groups): keep the cleanest name; the rest (2976 ARMOUR + 205 ITEM) go into `data/catalog_excluded.json` - the "items outside pools" mechanism already exists (read by `tools/catalog.py` and the ELITE stream). The records stay in the game (saves, NPC loot, references); the harm goes away only in our pools.
- Build the representative list by script from a signature (lines + numbers + references) into `rules/dedup_canonical.json`, so an ACP update needs no hand work.
- Vendor lists: do not add excluded sids to traders of the Economy stream; do not edit foreign lists.
- A fully duplicating mod is switched off through `rules/excluded_mods.json` (as Deathstroke), only after a check: no new records, nobody references it, edits equal the winner.
- Contested fields are fixed by our KMM_* streams (they load last and win under the field-ownership rules).

## 6. Actions by priority (benefit / risk / effort)

1. Exclude ACP clones from wardrobe pools and shops, one representative per group. High / low / S-M.
2. A dedup report in the build checks (group and exclusion counts, `tools/dedup_report.py`). Medium / none / S.
3. Switch off clear full duplicates: Better Storage System - Upgradeable Tiers, SCAR's pathfinding fix, two of three versions of Yet More Idle Animations, one of Sharper Blunts / Slightly Adjusted Blunt Weapons. Small-medium / low after a new-records check / S.
4. Check the 13 "dead" mods of section 3 for new records and switch off the empty ones. Small / medium (lost content) / S-M.
5. KMM_Merged from the 86 safe small mods with a round-trip check: minus 85 slots. Medium / medium (saves, frozen updates) / M-L. After item 1, on a test save; the other 69 in a second stage.
6. Remove the 50 empty separators from mods.cfg. Small / small / S.
7. Do not merge the 123 mods with resources and the 52 with dll/json/lua.

## 7. Limits of the analysis
- Clones are found by value fields and references; a difference only inside .mesh/.dds is not visible except by file name in fields.
- Conflicts are counted per record a mod changes; a second definition of the same sid by another mod counts as a change.
- The data has no separate BLUEPRINT type; RESEARCH duplicates were not counted.
- Load time was not measured.
