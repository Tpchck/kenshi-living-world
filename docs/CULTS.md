# CULTS - cult mods (2026-11-11), Steam Web API data

> Historic note of the mod selection (11.11); the tools named here (`tools/cults.py`, `cults2.py`, `cults3.py`, `tools/fast/audit_mods.py` writing `tools/fast/out/audit_wave1_cults.json`) were removed in a later cleanup (T-002).

Top 3 current collections (by favourites, updated within a year): MEGA Kaizo/UWE+ 2822248814 (7283 favourites, 680 mods), Lore Friendly RPE 2983145281 (5634, 542), Vanilla Remastered 3276600292 (5076, 165). Our base MEGA Kaizo/Vanilla+ has 2272.
Bias: UWE+ and our base share an author (Anrhaa), their patches overlap; Vanilla Remastered is independent.
Result: cult mods (in 2 or more of 3): 359, in all three: 74; already in our build: 329 (92%). Not in the build: 30, about 20 of them the UWE ecosystem (a total overhaul, rejected when choosing the base).
Candidates considered (audit before inclusion):
- Throes of Obedience 1762149693 - slavery mechanics (vanilla setting)
- Complex AI - Anti-Assassinate 3467763726 - AI
- Settled Nomads Expanded V2 3550526654 - settled nomads, a livelier world
- KPM: Performance Particles 2800302311 - performance; check the overlap with Particles and foliage fix
- Model visuals (for the WARDROBE direction, memory budget): Weapons look metallic 1845960491, Pretty Stuff 3400528309, Dropped in Style 3263005742
- Dropped: Blue Nebulosity (sky), all UWE-*, UPK No Stone Camp patch (needed only with GenMod/UWE)

## Survey of 5 more collections (without the cult mods and without mods of our build)
- Authentic Kenshi 3550504382 (2025-09, 177): bets on Reactive World + economy. Interesting: Racial Diversity 766462696 (mixed races among bandits), NPCs With Robotic Limbs 1778901004, Trade Routes Intensified 1658170081.
- UWE/Kaizo/LF Merged 3211907381 (2025-05, 723): the UWE branch. Interesting: Improve relationships by Healing 1950231883, NPC enjoys more shopping 1616010664.
- Buc Nasty's 1898460183 (2025-06, 368): QoL-heavy, Living World. Interesting: Slopeless 1740462542 (building on slopes).
- Crafting Redux Series 3586168016 (2025-10, 11): a modular rebalance of armour/weapon/robotics crafting with tiers through research; a candidate for the path "relics are reproducible through technology".
- Ultimate Kenshi Experience 2967435666 (2023, outdated): classics - Shops have more money 973017237, shops have more items + 937096807.
Observation: Reactive World and Living World are not in our base (it has Kaizo); they conflict with Kaizo on world states, so they were not taken at that point.

## Audit of 7 candidates (2026-11-11)
All 7 were accepted and stand in mods.cfg after the WH layer (their dependencies are vanilla files only) and above KMM_*. No RE_Kenshi plugins. No broken references, missing dependencies or sid collisions.
| Mod | MB | New / edits | Base values overwritten | Matching files | Broken refs | Decision | Gist |
|---|---|---|---|---|---|---|---|
| [Throes of Obedience](https://steamcommunity.com/sharedfiles/filedetails/?id=1762149693) | 4.0 | 0 / 23 | 0 | 0 | 0 | accepted | slavery mechanics: 23 edits of vanilla records, no overwrites of the base |
| [CAI Anti-Assassinate](https://steamcommunity.com/sharedfiles/filedetails/?id=3467763726) | 0.2 | 42 / 17 | 0 | 0 | 0 | accepted | AI against killing in sleep: 42 new (AI) records, 17 edits, clean |
| [Settled Nomads Expanded V2](https://steamcommunity.com/sharedfiles/filedetails/?id=3550526654) | 0.6 | 15 / 5 | 0 | 15 | 0 | accepted | new nomad settlements: 15 new records + leveldata in its own folder (name matches with UPK/CATO are per-level files, the game merges them by mod) |
| [KPM_Performance_Particles](https://steamcommunity.com/sharedfiles/filedetails/?id=2800302311) | 9.0 | 0 / 0 | 0 | 0 | 0 | accepted | KPM: 278 particle files, no records. "Particles and foliage fix" is not in the build (not subscribed), so KPM stays. 0 shared files with KPM_LEM (Lowpoly Environment Models, base) |
| [WeaponRetexMetalness](https://steamcommunity.com/sharedfiles/filedetails/?id=1845960491) | 31.6 | 0 / 15 | 1 | 0 | 0 | accepted | weapon metal retexture: 15 MATERIAL_SPECS_WEAPON edits, overwrites 1 Side Quest normal map |
| [Pretty Stuff](https://steamcommunity.com/sharedfiles/filedetails/?id=3400528309) | 46.8 | 9 / 71 | 2 | 1 | 0 | accepted | item models (ITEM), 9 new + 71 edits; overwrites 2 fields of Fog Prince Head (Fog Hunt), a visual replacement |
| [Dropped in Style](https://steamcommunity.com/sharedfiles/filedetails/?id=3263005742) | 61.3 | 17 / 182 | 14 | 0 | 0 | accepted | models of dropped items: 17 new + 182 ground mesh edits; overwrites 10 UPK and 4 Hivers ground meshes, which is the mod's purpose |

- Memory budget: the three visual mods are 140 MB of files (with wave 1 of WARDROBE about 1.3 GB against a budget of +2 GB); the real growth is to be measured at start.
- They do not conflict with the wardrobe: they change models, textures and ground meshes of items, while KMM_Wardrobe changes only the clothing lists of characters and traders (different fields).
