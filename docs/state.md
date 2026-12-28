# State (the only status file)

Meitou v0.55.1 pinned (`state/meitou_bin/v0.55.1/Meitou-0.55.1-win-x64`); `state/harness_src` at `v0.55.1`.
`KMM_Meitou.dll` (`1.1.0`, API 11, `606720 B`, `0` errors / `0` warnings, **21/23 features ON by default** (`sanity` and `trauma` optional in `config/features.json`), **20/20 `IStateHashed`**, `19` `MOD SETTINGS` incl. `RegionalPockets`, `ItemArmourDurability`, `CombatTrauma`, `DynamicContracts`, `ExpeditionFatigue=false`, `BattleDebriefs`, `SanitySystem`, `HarshWeatherHazards=false`; buffered rotating `Kmm.Log`; `Kmm.IsFeatureEnabled` UI/console gating; `shot_sounds` `104` guns / `24` WAVs via `AddShotSound`, tracers & scorch decals; `AddMedicalMeter` `4/4` slots; `Chronicle`=`N` 8-tab HUD with `Territory & Power`, `Tracked Caravans`, `DOSSIER`, `INTEL`, `JOBS`; `kmm` console incl. `features|pockets`) built cleanly via `build_mod.py`.
`rules/engine_register.json`: `802 rows for Meitou v0.55.1, errors 0`, `631` active mods in `build/meitou_mods.cfg` (`47` dropped in `rules/meitou.json`, incl. `REALISTIC BLOOD RETEX.mod`, `0` missing ports, `64` merged in `KMM_Merged`, `112` in `excluded_mods.json`). Duplicate `MeitouNitoryu.mod` removed (superseded by `Nitoryu.mod` built-in `enths0.nitoryu`).
Dropped on 26.12 (16 total): 9 bloat/built-in (`Copper drill`, `Clown`, `Lolu_Table_Figures`, `Dropped in Style`, `Firefly`, `MoodShadows`, `Ganondrf`, `More Combat Stance MIA+`, `Heavy weapon combat stance [MCS patch]`) + 7 stacked animations (`DigCombatAnimation`, `GROUNDED2`, `Great Anims Mod`, `Yet More Idle Animations`, `YMIA AGO Edition`, `YMIA AGO BC Patch`, `BouncingDancePrisonersDanceAction`).
`TEXT TEXTURE.mod` 26.12 update translated (`13` `dict_sid`, `14` `dict`); `CHANGE_RENAMED` (`0x2`) bug fixed in `kmm_build.py` + `fix.rename_auto` (`TEXT TEXTURE` `0x2`: `149 -> 289`, `225-KillerRobot` `Rogue Constructs` `0x3`, restoring English names & `PowerArmourRx` matching in Meitou); `stronghold_fortification` before `bar_caps.apply()`; `hivers_west` corridor `0.13 -> 0.21`.
`KMM_TexFix v4` installed (`681` DDS, `-7280.9 MB`). 26–27.12 wardrobe/lore/asset/balance pass #4 installed (`KMM_Fix.mod`, `88/88` `verify_all` tests passed, `0` errors, `upgrade_check: PASS`): `tex_fix: 7`, `TRUE MISSING MESH: 0`, `MISS ICON: 0`, `neg_price: 0`, `Clown` orphan refs `96 -> 0`, `race_dropped_anims_stripped: 812`, `HN+Fogmen` non-Skeleton limbs stripped (`33` clones), `Shrieking Bandits` `0` limbs, regional climate wardrobe weather protection (`Dust`/`Acid`/`Rain` across coats, bandanas, wraps, rags, swamp hats, regional helmets; Dust coverage e.g. Dust Bandits `13->17/22`, Rebel Farmers `9->20/24`, HN `24->38/45`, UC `41->52/69`, Shek `16->27/31`, Swampers `3->10/11`, Red Sabres `0->8/10`), Balance Pass #4 clamps (`arm_stealth=0`, `arm_assass=0`, `wpn_bleed=0`, `bag=0` extreme outliers left; `LIMB_REPLACEMENT` `<=1.35`, `ARMOUR` stealth `<=1.45` / heavy mech `<=0.90`).
Sole visible player start: `Wasteland Drifter` at Border Zone crossroads (`Rebel Base`, 300 cats, rags, Standard First Aid Kit, Dried Meat, stats 1, Athletics 5, human race selectable, `missing_refs=0`); Three Primarchs (`Castaway`) disabled.
All control scripts migrated from removed `--control-dir` to TCP `--control-port` (`ctl_tcp.py` with disconnect fast-fail, `run.sh`, `fps_bench.py`, `stress_72h.py`, `drive_actions.py`, all 6 `live_*.py`).
Tuned `rules/gfx_presets/vram_4gb.json` (v14) preserved for GTX 1650 (4 GB VRAM, `rayQueries: false`): `1920x1080`, `fpsLimit: 60`, `frameGeneration: false`, FXAA (`1.0x`), `Tex: Char 2 / Obj 2 / Ter 1`, `2x` shadows (`2000`, `Simple shadow filter: 1`), `Obj 2800 / Char 1850`, `Terrain mat: 6000`, `Impostors: 2400/3200` (`32 MB`), `dxseba.brutality.stock` wet pools/rivers off; `modSettings` synced across `ultra_max`, `vram_8gb`, `vram_12gb`.

## Meitou v0.51.0 Benchmarks (`hub-spin` 1724x1053 & live 6-region 1080p, `state/perf_lab/`)
| run | build | tier / view | FPS | GPU / CPU ms | sim ms/tick | VRAM peak |
|---|---|---|---:|---|---:|---:|
| v051_van_potato | vanilla (0 mods) | Potato (0.75x) | 152 / 141 | 6.32 / 4.66 | 1.35 | 1455 MB (35%) |
| v051_van_low | vanilla (0 mods) | Low (1.00x) | 71 / 64 | 14.96 / 7.50 | 1.40 | 1820 MB (44%) |
| v051_mod_low | modded (640) | Low (1.00x) | 70 / 66 | 14.65 / 7.34 | 1.38 | 1852 MB (45%) |
| v051_van_medium | vanilla (0 mods) | Medium (1.00x TAA) | 37 / 36 | 27.07 / 12.06 | 1.48 | 2549 MB (61%) |
| v051_mod_medium | modded (640) | Medium (1.00x TAA) | 36 / 33 | 30.01 / 12.19 | 1.47 | 2648 MB (64%) |
| v051_fg_bz_multiregion | modded (632, FG ON) | Rebel Base wide / close (1080p) | 99.1 / 89.4 GPU | 10.09/16.59, 11.19/44.02* | — | 70.8%-70.1% (`x1.00`) |
| v051_fg_bz_multiregion | modded (632, FG ON) | Hub / Squin / Stack (1080p) | 68.2 / 87.9 / 106.4 GPU | 14.66/22.63, 11.38/40.74*, 9.40/22.80 | — | 78.1%-81.2% (`x1.00`) |
| v051_fg_bz_multiregion | modded (632, FG ON) | Heng / Mongrel (1080p) | 94.9 / 90.3 GPU | 10.54/29.55, 11.08/15.19 | — | 81.3%-79.5% (`x1.00`) |
| v051_4gb_perf_final | modded (633) | Hub wide / close (1080p) | 62.7 / 87.3 GPU | 15.96/69.51*, 11.45/17.90 | 0.41-4.69 | 73.5%-73.5% (`x1.00`) |
| v051_4gb_perf_final | modded (633) | Squin / Stack (1080p) | 95.0 GPU / 107.8 live | 10.53/30.93*, 9.28/8.55 | 0.17-1.22 | 76.7%-75.5% (`x1.00`) |
| v051_4gb_perf_final | modded (633) | Heng / Mongrel (1080p) | 98.5 GPU / 97.0 live | 10.15/21.02*, 9.33/10.31 | 0.13-0.56 | 76.6%-77.6% (`x1.00`) |

`*` first-window settle spikes right after load/teleport (`world loaded in 48.8 s`, down from `73.2 s`). Steady-state Stack hit `107.8 FPS` (`GPU 9.28 / CPU 8.55 ms`) and Mongrel `97.0 FPS` (`GPU 9.33 / CPU 10.31 ms`), with VRAM `73.5%-77.6%` (`ranges x1.00`) everywhere.

## Recent Runs (`state/meitou_runs` & `state/perf_lab`)
| run | what | read |
|---|---|---|
| state/perf_lab/v051_live_extreme_biomes | Meitou `v0.51.0`, `KMM_TexFix v4`, `CHANGE_RENAMED`, `fg=True`, 6 extreme biomes | `rc=0`, `0` faults, `55.6-69.0 FPS`, `GPU 9.90-12.38 ms`, `CPU 14.50-17.99 ms`, VRAM `72.9-74.2%` (`x1.00`) |
| state/perf_lab/v051_live_session | Meitou `v0.51.0`, `KMM_TexFix v4`, `CHANGE_RENAMED`, `fg=True`, Hub/Road/Squin (`36.5 s` load) | `rc=0`, `0` faults, Hub `GPU 8.84-9.19 ms`, Road `9.88 ms`, Squin `12.48-12.80 ms`, `WORLD CHRONICLE` live, VRAM `67.3-78.8%` (`x1.00`) |
| state/perf_lab/v051_live_survival_3d | Meitou `v0.51.0`, `KMM_TexFix v4`, `CHANGE_RENAMED`, `fg=True`, 3-day Hub/Squin/Stack (`35.4 s` load) | `rc=0`, `0` faults, Stack `70.6 FPS` (`GPU 8.64 ms`), `Rogue Constructs` English live, VRAM `68.6-79.8%` (`x1.00`) |
| state/perf_lab/v051_live_pa_en_verify | Meitou `v0.51.0`, `KMM_TexFix v4`, `CHANGE_RENAMED` fix, Deathwing PA | `rc=0`, English PA names live (`0x3`), `53.9-61.2 FPS`, `GPU 12.0-13.65 ms`, VRAM `70.2-72.0%` (`x1.00`) |
| state/perf_lab/v051_live_outpost_econ | Meitou `v0.51.0`, `KMM_TexFix v4`, `fg=True`, Dust/Acid/Outpost | `rc=0`, Dust `GPU 9.99 ms`, Acid `9.88 ms`, Outpost `64.2 FPS` (`Market Calm` live!), VRAM `67.7-72.0%` (`x1.00`) |
| state/perf_lab/v051_live_grimdark | Meitou `v0.51.0`, `KMM_TexFix v4`, `fg=True`, 4 regions (`36.5 s` load) | `rc=0`, Bast/Rebirth/World's End/Hub `GPU 10.57-14.48 ms`, `IPartMaxFilter` `118 HP` live, Well restored, VRAM `76.7-84.5%` (`x1.00`) |
| state/perf_lab/stress168h_v051 | Meitou `v0.51.0`, API 11, 632 mods, 168 h / 7 d (`504,003` ticks) | `rc=0`, `stderr=0 B`, `0` faults, `31/31` first calls ok (`ContestedSneak`, `IHealthChangeObserver`, `RequestCampaign`), `242` acted (`champion=True`, 3 sieges) |
| state/perf_lab/v051_drive_v2 | Meitou `v0.51.0`, API 11, 632 mods, active drive | `exit=0`, `stderr=0 B`, `0` faults, `28/28` first calls ok, TCP fast-fail ok, live prices & violence ok |
| state/perf_lab/v051_final_72h_cert | Meitou `v0.51.0`, API 11, `344576 B` (`AddMapMarkers` + audit), 72 h (`216,003` ticks) | `rc=0`, `stderr=0 B`, `0` faults, `29/29` first calls ok (`ContestedSneak`, `SendPlatoon(home)`, `DialogueSystem.Say`), `192` acted |
| p17_soak_72h_v053 | Meitou `v0.53.0`, API 11, `511488 B`, 72 h (`235,587` ticks) + reload `kmm_test_12h_p17` | `exit=0`, `stderr=0 B`, `0` faults, `19/19` `IStateHashed`, `spawn dur ok`, `battle_summary` live, `wear_hits=3654`, `trauma stored=64->live=5`, `siege sacked=1` |
| p25_soak_120h_v053 | Meitou `v0.53.0`, API 11, `527360 B`, 120 h (`392,643` ticks) + stepped reload `kmm_test_12h_p25` | `exit=0`, `stderr=0 B`, `0` faults, `22/22` ON, `20/20` `IStateHashed`, `4/4` `ModMeters`, `morale 61%` persisted, `trauma 34->live=1`, `champion=1`, `ours_camp=1` |
| w12_v0551_48h | Meitou `v0.55.1`, API 11, `606208 B`, 48 h (`290 s`) + reload `kmm_test_v0551` (`5d549a3a`) | `exit=0`, `stderr=0 B`, `0` faults, `41/41` + `10/10` ok, `0` engine errors, `hunters failed=0`, `caravan_arrived=7`, `sack=1`, `racket=14`, `pockets=4/6` |
| w15_v0551_drive | Meitou `v0.55.1`, API 11, `1.1.0`, `606720 B`, active drive (`1ad8a724`) | `exit=0`, `stderr=0 B`, `0` faults, `41/41` ok, `nemesis` born, `veterans=1`, `rivals` exp out/back/home, `caravan_arrived=17` |
| w16_v0551_96h | Meitou `v0.55.1`, API 11, `1.1.0`, `606720 B`, 96 h (`726 s`) + reload `kmm_test_rel11` | `exit=0`, `stderr=0 B`, `0` faults, `0` engine errors, `43/43` + `9/9` ok, `hunters failed=0` (4d), `RequestCampaign=1`, `caravan_arrived=30`, `champion=True`, `ApplyTownVersion 1` |

## KMM_Meitou Systems (23 total: 21 ON by default, 20/20 `IStateHashed`, API 11)
| feature | hooks | v0.55.1 note |
|---|---|---|
| fates | `ICharacterDeathObserver`, `ICharacterSpawnObserver`, `IHeldStateObserver`, `IWorldReady` | API 11 unique respawn hook wired (0 overhead on non-unique spawns) |
| economy | `ITradeObserver`, `ITradePriceFilter`, `IStockFillFilter`, `ICrimeObserver`, `IGoodsTakenObserver`, `IJobScoreFilter` | finite/overflow price guards, level clamp, real shortage shelf trim, `forged` resale |
| hunters / regional_pockets | census + `SendPlatoon` / `StartContract` + `ContestedSneak`; `ICharacterSpawnObserver` | generational `TryResolveNext`, non-zero weight guards; 76/76 verified pocket SIDs + DB validation |
| chronicle | `AddUtilityPill`, `AddPanel`, `AddCharacterStatus`, `IItemUseObserver`, `IItemCreatedObserver` | `Kmm.IsFeatureEnabled` gating, cached tab IDs/labels, live `Territory & Power` + `Tracked Caravans` |
| contracts / trauma* / sanity* | `IKnockoutObserver`, `ICombatSpeedFilter`, `IPartMaxFilter`, `IExperienceFilter`, `ITradeObserver`, `IBountyPaymentObserver` | `JOBS` board; `*` optional (`off` in `config/features.json`), reload-safe cursors & `Ready()` resets |
| grimdark / reputation / warband / director / survival / outpost / surgery / rumors / diplomacy / nemesis / racket / rivals / siege / shot_sounds | 31+ native hooks (`AddShotSound` 104 guns / 24 WAVs) + `KmmEvents` + Harmony (`OrganHarvesting`) | `siege.json` camelCase fix, `TownPurses` `Int128`, corpse bed-filter, atomic parallel flags, `Rumors`/`Surgery` `IWorldReady`, `setup_wizard` tips+sounds |

## Next (Release v1.1.0 Complete — Ready for Playtest)
1. `KMM_Meitou 1.1.0` (`Meitou v0.55.1`, `verify_all 88/88 OK`, `upgrade_check PASS`) is built, installed locally, and tagged `v1.1.0` — launch via `play_meitou.bat`.
2. Run `python -I -X utf8 tools/meitou/check_updates.py` periodically to track `VlcekM/MeitouClient` releases & Workshop updates.
