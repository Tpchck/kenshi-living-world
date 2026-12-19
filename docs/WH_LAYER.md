# WH_LAYER - the WH layer on top of the base

> Not canon and not a fact reference: numbers, compositions and regions below are not kept current. Current world facts: `python -I -X utf8 tools/world_ref.py q TEXT` (data/world_ref.json, written by every build). Canon: LORE.md. The streams that own the ground of the former KMM_Glue are Fix and Relics (docs/modules/data/stream-fix.md, stream-relics.md).

Tool: `tools/kmod.py` (reading).

## Findings on the overlap
- **No harmful conflicts.** The WH mods overwrite no field that the base changes in vanilla records; they delete no base reference; 0 broken references. All overlaps are **appends to shared lists** (vendors, craft stations, biome spawns, weapon types at manufacturers). Kenshi merges such lists by target, so every mod's contribution survives.
- **One real overwrite:** the MEGA patch `Pathfinding - Collection Pack` already edits the Necrons and Astartes races (`pathfind acceleration` 20 to 24, `water avoidance` to 9), but in the official order it loads before the WH mods, which restore their own values (8 values, 4 races).
- `Animation - Collection Pack` also contains these 4 races beforehand, as a stub with FCS defaults (`bleed rate 1.0`, `playable False`). The WH mods override it - as intended, no restore needed. Its `animation files` references survive the merge, so the MEGA compatibility animations for Necrons/Mark-X work.
- sid collisions (the same "new" record in two mods): only those 4 races (the base expects them) and the service record `9-mapdata` (ZONE_MAP: map bounds, equal in 5 mods). Harmless.
- Waaagh! = `OrcRaceReview.mod` is the base orc race.

## Order of the WH layer (after the base)
Imperial Forces, EN, Death Korps, Steel Legion, Waaagh!, EN, Necrons, EN, Mark-X, EN. Each EN translation stands **right after its original**: the translation header depends exactly on the original, and inside are only changes/renames of its records (309/157/118/1841). Authors: Waaagh! EN says "Load this patch below OrcRaceReview"; Imperial Forces EN says "install the localization mod above the original", read here as "load after it". Necrons EN and Mark-X EN have no order instructions; the header dependency decides. Chaos Demons is not connected (deferred until RE_Kenshi).

## Passports
| Mod (Workshop id) | File | Records | New | Changed | Factions / races | Squads | Starts | Overlaps with base | Broken refs |
|---|---|---|---|---|---|---|---|---|---|
| Imperial Forces (3785967794) | `wh40k_imperial_forces.mod` | 574 | 566 | 8 | none | 2 | Imperial Guard Expeditionary Platoon | 7 | 0 |
| Imperial Forces EN (3787053769) | `wh40k_imperial_forces_EN.mod` | 309 | 0 | 309 | - | 0 | - | 0 | 0 |
| Death Korps (2204309112) | `Death Korps of Krieg.mod` | 32 | 29 | 3 | none | 1 | Death Korps of Krieg Squad | 3 | 0 |
| Steel Legion Armoury (2614426282) | `Steel Legion Armor Mod.mod` | 41 | 37 | 4 | Steel Legion Screamer MkI | 2 | Steel Legion | 4 | 0 |
| Waaagh! (OrcRaceReview, orc base race) (3835702545) | `OrcRaceReview.mod` | 205 | 196 | 9 | Greenskins; Orc | 14 | Wasteland Wanderers | 9 | 0 |
| Waaagh! EN (3836356922) | `OrcRaceReview_English.mod` | 157 | 0 | 157 | - | 0 | - | 0 | 0 |
| 40K Necrons (3595693319) | `40K Necrons.mod` | 170 | 165 | 5 | Space Necromancer; Space Necromancer - Sora Dynasty | 9 | Adventurers searching for rumors of the undead (Story Test) | 5 | 0 |
| 40K Necrons EN (3596387634) | `40K Necrons EN.mod` | 118 | 0 | 118 | - | 0 | - | 1 | 0 |
| 40k Mark-X (3475091710) | `TEXT TEXTURE.mod` | 2591 | 2555 | 36 | Astartes (Elite); (Special Gene Seed); Astartes (The Lost); Astartes Support Level 01; Astartes Support Level 02; Astartes Support Level 03; Astartes Support Level 04; Astartes survivors ... | 94 | 40k Power Armor Test Start; Astartes Valley; Original Astartes Opening; U-Group's Unyielding Terminator Start | 36 | 0 |
| 40k Mark-X EN (3596387397) | `TEXT TEXTURE EN.mod` | 1841 | 0 | 1841 | - | 0 | - | 3 | 0 |

Where the WH mods already exist in the world: **Necrons** - biome spawns + their own town; **Mark-X** - 94 squads, some in the spawns of 6 biomes and in bars; **Waaagh!** - only its own town (no roaming bands); **Imperial Forces / Death Korps / Steel Legion** - only player starts, their squads have no faction.

## Overlap map with the base (all are appends to lists)
**wh40k_imperial_forces.mod** - 7 records:
- VENDOR_LIST "armour king" - 27 more base mods; shared lists: clothing, containers
- VENDOR_LIST "weapon vendor skeleton city" - 19 more base mods; shared lists: crossbows, weapons
- VENDOR_LIST "ancient lab" - 8 more base mods; shared lists: clothing, items
- VENDOR_LIST "Hi tech junk" - 6 more base mods; shared lists: items
- BUILDING_FUNCTIONALITY "medical crafting" - 4 more base mods; shared lists: item crafts
- VENDOR_LIST "ancient lab ruins" - 3 more base mods; shared lists: items
- VENDOR_LIST "ancient outpost" - 1 more base mods; shared lists: items

**Death Korps of Krieg.mod** - 3 records:
- BUILDING_FUNCTIONALITY "armour leather" - 38 more base mods; shared lists: armour crafts
- BUILDING_FUNCTIONALITY "crossbow smith" - 8 more base mods; shared lists: crossbow crafts
- RESEARCH "Gear Storage" - 5 more base mods; shared lists: enable buildings

**Steel Legion Armor Mod.mod** - 4 records:
- BUILDING_FUNCTIONALITY "armour plate" - 49 more base mods; shared lists: armour crafts
- VENDOR_LIST "armour king" - 27 more base mods; shared lists: clothing
- VENDOR_LIST "armor vendor mongrel" - 24 more base mods; shared lists: armour blueprints
- RACE_GROUP "Skeleton" - 8 more base mods; shared lists: races

**OrcRaceReview.mod** - 9 records:
- BIOME_GROUP "Skinner's Roam" - 35 more base mods; shared lists: homeless spawns
- WEAPON_MANUFACTURER "Homemade" - 20 more base mods; shared lists: weapon types
- WEAPON_MANUFACTURER "Catun Scrapmaster" - 18 more base mods; shared lists: weapon types
- WEAPON_MANUFACTURER "Edgewalkers" - 18 more base mods; shared lists: weapon types
- WEAPON_MANUFACTURER "Skeleton Smiths" - 17 more base mods; shared lists: weapon types
- WEAPON_MANUFACTURER "Ancient" - 17 more base mods; shared lists: weapon types
- WEAPON_MANUFACTURER "Cross" - 17 more base mods; shared lists: weapon types
- WEAPON_MANUFACTURER "Unknown" - 16 more base mods; shared lists: weapon types
- WEAPON_MANUFACTURER "Truth Two-" - 4 more base mods; shared lists: weapon types

**40K Necrons.mod** - 5 records:
- BUILDING_FUNCTIONALITY "armour plate" - 49 more base mods; shared lists: armour crafts
- BIOME_GROUP "Sonorous Dark" - 22 more base mods; shared lists: homeless spawns
- BUILDING_FUNCTIONALITY "robot limb smith" - 13 more base mods; shared lists: robotics crafts
- SQUAD_TEMPLATE "Scraphouse" - 6 more base mods; shared lists: vendors
- BUILDING_FUNCTIONALITY "robotics" - 4 more base mods; shared lists: item crafts

**40K Necrons EN.mod** - 1 records:
- RACE "Space Necromancer" - 1 more base mods; shared lists: various fields

**TEXT TEXTURE.mod** - 36 records:
- BUILDING_FUNCTIONALITY "armour plate" - 49 more base mods; shared lists: armour crafts, backpack crafts
- BIOME_GROUP "Border Zone" - 39 more base mods; shared lists: homeless spawns
- BIOME_GROUP "Vain" - 37 more base mods; shared lists: nests
- BIOME_GROUP "Shem" - 36 more base mods; shared lists: homeless spawns
- BIOME_GROUP "Skinner's Roam" - 35 more base mods; shared lists: homeless spawns
- BIOME_GROUP "Dreg" - 34 more base mods; shared lists: nests
- BIOME_GROUP "Okran's Valley" - 31 more base mods; shared lists: homeless spawns, nests
- BIOME_GROUP "Bonefields" - 30 more base mods; shared lists: homeless spawns
- BIOME_GROUP "Flats Lagoon" - 28 more base mods; shared lists: homeless spawns
- BIOME_GROUP "Bast" - 27 more base mods; shared lists: homeless spawns, nests
- BIOME_GROUP "Cannibal Plains" - 26 more base mods; shared lists: homeless spawns, nests
- BIOME_GROUP "Stobe's Gamble" - 24 more base mods; shared lists: homeless spawns
- BIOME_GROUP "Okran's Pride" - 24 more base mods; shared lists: homeless spawns
- BIOME_GROUP "Leviathan Coast" - 24 more base mods; shared lists: homeless spawns, nests
- BIOME_GROUP "Hidden Forest" - 23 more base mods; shared lists: homeless spawns, nests
- BIOME_GROUP "Sinkuun" - 23 more base mods; shared lists: nests
- BIOME_GROUP "The Iron Trail" - 22 more base mods; shared lists: homeless spawns, nests
- BIOME_GROUP "Northern Coast" - 22 more base mods; shared lists: homeless spawns, nests
- BIOME_GROUP "Purple Sands" - 22 more base mods; shared lists: homeless spawns, nests
- BIOME_GROUP "Fog Islands" - 22 more base mods; shared lists: homeless spawns, nests
- BIOME_GROUP "Venge" - 22 more base mods; shared lists: homeless spawns
- WEAPON_MANUFACTURER "Homemade" - 20 more base mods; shared lists: weapon types
- TOWN "Flats Lagoon" - 19 more base mods; shared lists: bar squads
- BIOME_GROUP "Burning Forest" - 19 more base mods; shared lists: homeless spawns
- BIOME_GROUP "Darkfinger" - 18 more base mods; shared lists: homeless spawns, nests
- BIOME_GROUP "High Bonefields" - 18 more base mods; shared lists: homeless spawns
- BIOME_GROUP "Arm of Okran" - 15 more base mods; shared lists: homeless spawns
- BIOME_GROUP "The Shrieking Forest" - 15 more base mods; shared lists: homeless spawns
- BIOME_GROUP "Berserker Country" - 15 more base mods; shared lists: homeless spawns, nests
- BIOME_GROUP "Sniper Valley" - 12 more base mods; shared lists: homeless spawns
- FACTION "Starving Bandits" - 11 more base mods; shared lists: various fields
- SQUAD_TEMPLATE "Adventurer Lagoon Bar" - 10 more base mods; shared lists: vendors
- BIOME_GROUP "Fishman Island" - 10 more base mods; shared lists: homeless spawns, nests
- FACTION "Fogmen" - 8 more base mods; shared lists: relations
- FACTION "Fishmen" - 6 more base mods; shared lists: relations
- RACE_GROUP "Human" - 4 more base mods; shared lists: races

**TEXT TEXTURE EN.mod** - 3 records:
- RACE "Astartes (The Lost)" - 1 more base mods; shared lists: various fields
- RACE "Astartes (Elite)" - 1 more base mods; shared lists: various fields
- RACE "Astartes (Special Gene Seed)" - 1 more base mods; shared lists: various fields
