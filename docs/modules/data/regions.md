# Region table (data/regions.json)

Written by `python -I -X utf8 tools/regions.py` (T-009 step 0), read only over the current build (`build/KMM_*.mod` applied).
`--print` prints the summary without writing. Every later loot and wardrobe step reads it through `regions.load()`.
`data/` is not tracked: the file is generated.

## Join
| Field | Source |
|---|---|
| region | BIOME_GROUP (not NONE, not REMOVED); cell lookup with `tools/areas.py` RegionMap (areasmap.tga) |
| `owners` | FACTION `biomes` (vanilla and mod owners) |
| `present` | BIOME_GROUP `homeless spawns` (weight > 0, not deleted): faction of the squad (squad `faction`, else majority of its members), share of the spawn weight, squad count, mod share |
| `towns` | placed towns (`gen_conductor.town_positions`: vanilla and mod level data) whose position falls in the region: owner, type code (TownType enum), mod flag |
| `nests` | BIOME_GROUP `nests` (weight), the nest town's owner and type, its TOWN `loot spawn` lists: draws `[v0, v1]`, item count, total weight, mod share, top 200 entries `[category, item sid, weight]` |
| `climate` | every BIOME_GROUP field whose key matches rain, acid, season, temperature, weather, wet, storm, snow or dust, as the data holds it |
| `civilized` | a town of a faction listed in `rules/streams/fix.json` `pa_zone.civilized_factions`, of a type in `pa_zone.town_types`, stands in the region; otherwise remote |
| `mod_share` | `spawns`: mod share of the homeless spawn weight; `nest_loot`: mod share of the nest loot weight (mod = record not from a vanilla data file, `_shared.is_vanilla`) |

## Notes
- A vendor list is N weighted draws (`draws`), not a chance per item: `weight` is the sum of `v0`.
- Towns that only exist as nests have no position; they are listed under `nests`.
- Gaps the table does not fill yet: seasons and acid rain come only from fields the BIOME_GROUP record carries; the civilized flag is computed, not saved by the game.
