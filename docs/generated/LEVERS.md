<!-- snapshot of 2026-11-11 (v0) from a tool that has since been removed (T-002 step 8; in git history); do not edit -->
# LEVERS - map of the build's levers (2026-11-11, v0)

> Historic snapshot: values are of 11.11 and out of date; personal hardware and display settings of the author's machine were dropped. Current lever references: [../engine/plugin-levers.md](../engine/plugin-levers.md) and [../engine/](../engine/).

What can be turned without new code: where it lives, the value then, what it affects. Data: the merged context vanilla, then the base (713 mods), then the WH layer, then KMM_Glue.

## 1. Game settings (`Kenshi/settings.cfg`, `kenshi.cfg`, the Options menu)
| Parameter | Then | Affects |
|---|---|---|
| `Squad size multiplier` / `Global population multiplier` | 1 / 1 | squad size and world population: the main CPU/RAM load lever |
| `raidSizeMult` / `raidFrequencyMult` / `attacks` | 1 / 1 / 2 | size and frequency of raids on the player's base |
| `npc range` / `objects view range` / `view distance` | 3250 / 3000 / 5000 | NPC and object simulation and draw distance (performance) |
| `generate distant towns` / `distant town range` | 0 / 6 | distant town silhouettes |
| `Auto save time` | 10 min | autosaves |

The owner's own game settings are never set by the build (CONTRIBUTING.md, section 1).

## 2. RE_Kenshi (`Kenshi/RE_Kenshi.ini`; Options, Mods, RE_Kenshi Settings)
| Parameter | Then | Affects |
|---|---|---|
| `HeightmapMode` | 0 = VANILLA (-1 AUTO, 1 COMPRESSED, 2 FAST_UNCOMPRESSED) | as the collection author requires; Heightmap Fix replaces `fullmap.tif/.cif` |
| `MaxSquadSize` / `MaxSquads` / `MaxFactionSize` / `AttackSlots` (+`...Override`) | -1, Override = true | -1 = values from GLOBAL CONSTANTS (raised by the base, see section 4) |
| `CacheShaders`, `CachePhysXColliders`, `SkipUnusedMipReads`, `SkipSplashScreens` | true | load speed |
| `FixRNG` | true | fixed random generator |
| `EnableEmergencySaves` | true | emergency save on a crash |
| `UseCustomGameSpeeds` / `GameSpeeds` | true / 1, 5, 100, 200, 20 | time speeds (100/200 help to run the world without the player) |
| `IgnoreHash` | false | do not touch |

## 3. Dust (render plugin)
Its configuration lives in the mod's Workshop folder: `Dust.ini` (language and version), one `effects/<Effect>.ini` per effect (key `Enabled=`), presets in `presets/`, logs in `logs/`; the in-game menu opens with F11. Steam may overwrite these files when the mod updates, so keep your own values copied elsewhere. The effects (Bloom, ChromaticAberration, Clarity, Deband, DOF, FilmGrain, Kuwahara, Letterbox, LUT, Outline, RTGI, Shadows, SMAA, SSAO, SSIL, Vignette) differ most in cost: RTGI is the heaviest (its author calls it very expensive for high-end GPUs), then SSIL and PCSS shadows, then SSAO and DOF; the rest are light, and Kuwahara, Outline, Letterbox, FilmGrain and ChromaticAberration are pure stylisation. Memory peak in a test: 7.1 GB working set / 11 GB private; the share of Dust (full-resolution RTGI/SSIL buffers) was to be measured by an A/B run.

## 4. GLOBAL CONSTANTS (CONSTANTS record): what the base changed
164 keys changed, of which 139 are Nitoryu settings (`nitoryu ...`, dual-wield combat). The others:

| Constant | Vanilla | Then | Mod |
|---|---|---|---|
| `attack chance factor` | 0.05 | 0.075 | Combat Tweaks.mod |
| `base block chance` | 70 | 85 | Combat Tweaks.mod |
| `bleeding clot rate` | 0.0085 | 0.00525 | Combat Tweaks.mod |
| `block chance increase per 10levels` | 12 | 5 | Combat Tweaks.mod |
| `blunt permanent organ damage` | 0 | 0.125 | Combat Tweaks.mod |
| `bodypart degeneration rate` | 1.5 | 2.025 | Combat Tweaks.mod |
| `carry person weight` | 30 | 80 | Combat Tweaks.mod |
| `damage resistance max` / `min` | 0.65 / -0.65 | 0.85 / -0.85 | Combat Tweaks.mod |
| `exposure max` / `min` | 1.2 / 0.8 | 1.55 / 1.0 | MoodShadows.mod |
| `extra blood loss from bodyparts` | 1.0 | 1.5 | Combat Tweaks.mod |
| `immediate blood loss` | 0.2 | 0.35 | Combat Tweaks.mod |
| `medkit drain 1` | 20 | 36 | Combat Tweaks.mod |
| `min dismantle materials percentage` | 60 | 100 | MEGA - Item Integration Patch.mod |
| `minimum lockpick chance` | 5 | 0 | CrunkTweakCompilation.mod |
| `night darkness` | 0.35 | 0.42 | MoodShadows.mod |
| `skill diff xp 0x penalty` | 25 | 50 | Weaklings give XP.mod |
| `unarmed damage mult` | 0.8 | 0.55 | Great Anims Mod.mod |
| `XP rate medic 1` | 15 | 20 | Combat Tweaks.mod |
| `max faction size` | 30 | 256 | CrunkTweakCompilation.mod |
| `max num attack slots` | 1 | 5 | Combat Tweaks.mod |
| `max squad size` | 20 | 50 | CrunkTweakCompilation.mod |
| `max squads` | 10 | 20 | CrunkTweakCompilation.mod |
| `stumble damage max` | 80 | 120 | Combat Tweaks.mod |

## 5. Options of base mods (config files in their Workshop folders)
Vital-Sense (`mod-config.json`), StackSort (`StackSort.cfg`), Organize-the-Crafting-Stations, Hidden-Faction-Relations, Return to Main Menu (`ReturnToMainMenu.ini`), KenshiExtensionPlugin (`kep_core_settings.json`), AttachmentOptimization, BetterPhysics (`BetterPhysics_Config.txt`), FallDamage (`FallDamage_Config.txt`), GatePushFix, RE_KeepInterior, Work for Cats (`WorkForCats.ini`), Rent House in Your Town (`RentTowerRuntime.ini`), GuardBreakBash, Nitoryu (`Nitoryu.ini`), Metabolic Traversal (`config.json`), SquadAutonomy (`SquadAutonomy.cfg`), FixShoppingWages (`mod-config.json`). Kaizo ships reference notes beside its data (`town overrides.txt`, `world state changes.txt`, `faction specific changes.txt`).

## 6. Levers in data
| Lever | Where | Then | Affects |
|---|---|---|---|
| Spawn weights | BIOME_GROUP `homeless spawns` (val0 = weight), `homeless spawn amount` | 77 biomes, 2879 records; most in The Great Desert (113, weight sum 798), Heng (98, 746), The Hook (94, 2367), Border Zone (84, 192) | who is met how often in a region; KMM_Glue added 11 records of weight 1-2 |
| World states | WORLD_EVENT_STATE + TOWN `override town` / `world state` | 478 states; 353 towns with an override, 773 variants | change of owner and state of towns on the death or capture of leaders |
| Faction relations | FACTION `relations` (-100..100), `coexistence`, flee thresholds | 278 factions, 1168 relations (enmity <= -50: 453, friendship >= 50: 456), coexistence 1825 | who attacks whom; in KMM_Glue 41 weak factions against 9 strong |
| NPC money | CHARACTER `money min/max`, `wages` | KMM_Glue raised the money of about 1900 NPCs by role | loot, buying power |
| Traders | SQUAD_TEMPLATE `is trader`, `vendor money`, `vendors refresh time`, `vendors fill total amount`; VENDOR_LIST | 425 trader squads, 446 lists; `vendor money` = 0 (automatic by list) on 359; refresh every 24 h on 330 | range, traders' money, economy turnover |
| Prices | ITEMS_CULTURE (price multipliers), `food crop` + the global food price multiplier, item `value` | - | regional prices |
| Gear by rank | CHARACTER `clothing`/`weapons`/`weapon level`, `armour grade` | T0 variants from KMM_Glue | gear levels |
| Limits | CONSTANTS `max squad size` 50, `max squads` 20, `max faction size` 256 | see section 4 | simulation ceilings; with the squad size multiplier they set the load |
