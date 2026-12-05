# WH_LAYER - the WH layer on top of the base (2026-11-11)

> A snapshot, not canon and not a fact reference: numbers, compositions and regions below were taken 11.11 and are out of date (a check on 26.11 found mismatches in almost every section). Current world facts: `python -I -X utf8 tools/world_ref.py q TEXT` (data/world_ref.json, written by every build). Canon: LORE.md. Kept for history. The KMM_Glue module described here is no longer in the build (T-002 removed it); the streams that now own the same ground are Fix and Relics (docs/modules/data/stream-fix.md, stream-relics.md).

Tools used: `tools/kmod.py` (reading) and since-removed analysis scripts. The per-mod overlap lists below are the first version's, complete.

## Result
- Build then: vanilla (4) + base (713 mods of collection 2839009285) + WH layer (10) + KMM_Glue. All 727 foreign files were read with kmod and matched **byte for byte** on rewrite.
- **No harmful conflicts.** The WH mods overwrite no field that the base changes in vanilla records; they delete no base reference; 0 broken references. All overlaps are **appends to shared lists** (vendors, craft stations, biome spawns, weapon types at manufacturers). Kenshi merges such lists by target, so every mod's contribution survives.
- **One real overwrite:** the MEGA patch `Pathfinding - Collection Pack` already edits the Necrons and Astartes races (`pathfind acceleration` 20 to 24, `water avoidance` to 9), but in the official order it loads before the WH mods, which restore their own values (8 values, 4 races). So KMM_Glue wrote the base values back.
- `Animation - Collection Pack` also contains these 4 races beforehand, as a stub with FCS defaults (`bleed rate 1.0`, `playable False`). The WH mods override it - as intended, no restore needed. Its `animation files` references survive the merge, so the MEGA compatibility animations for Necrons/Mark-X work.
- sid collisions (the same "new" record in two mods): only those 4 races (the base expects them) and the service record `9-mapdata` (ZONE_MAP: map bounds, equal in 5 mods). Harmless.
- Waaagh! = `OrcRaceReview.mod` is the sought base orc race (CORE.md section 10 closed).

## Order of the WH layer (after the base, before KMM_Glue)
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

Where the WH mods already exist in the world without Glue: **Necrons** - biome spawns + their own town; **Mark-X** - 94 squads, some in the spawns of 6 biomes and in bars; **Waaagh!** - only its own town (no roaming bands); **Imperial Forces / Death Korps / Steel Legion** - only player starts, their squads have no faction.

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



## KMM_Glue (historic) - what it did
| Block | What | Scope |
|---|---|---|
| Cuts by role | `money min/max` by `NPC class` (CharacterTypeEnum from KenshiLib), raise only; slaves and OT_NONE untouched | 1936 characters |
| The weak avoid the strong | 41 OT_BANDIT factions: flee thresholds >= 0.5 / >= 1.3; mutual `coexistence` with 9 strong ones (UC, Shek, Tech Hunters, Astartes x4, Necrons, Imperial remnants) | 41 + 9 factions |
| Imperial remnants | new faction "Imperial Expedition Remnants" (Manhunters frame, mutual relations: enemies of Greenskins/Necrons/Chaos/Cannibals, friends of Astartes); 2 patrols (Commissar+Guardsmen, Death Korps), spawn weight 1 in Border Zone, Okran's Pride, Heng, Ashlands | 1 faction, 2 squads |
| Orc warband | "Greenskin Warband" (Big 'Un + Bolt Boys + Wanderers, Dust Bandits raider AI), spawn weight 2 in Stenn Desert, Spider Plains, Bonefields | 1 squad |
| T0 | Scavenged Guardsman Armor, Failing Lasgun, Jammed (AM WH40k) Chainsword: same models, stats x0.3-0.7; "worn kit" fighters in the second halves of patrols; 285 bandits get T0 armour in their clothing at weight 3 | 3 items |
| Base values back | 8 values of the Pathfinding pack | 4 races |
The file had 2023 records (9 new, 2014 deltas), 323 KB, 166 dependencies in the header. fcs.def validation: 0 errors; 946 warnings, all about obsolete fields inherited from the source records.

## Risks and what to watch in a test
- How `coexistence` works for enemies is not known exactly (fcs.def: "usually do not attack neutrals without reason"); the effect may be soft.
- Cuts: money grows for about 1900 NPCs, so loot is richer.
- The Imperial patrol characters were taken from the player's starting squads (Commissar, Guardsman, DK Soldier); as NPCs they may behave oddly in dialogue.
