# State (the only status file)

Meitou v0.38.1 pinned (`state/meitou_bin/v0.38.1`); `KMM_Meitou.dll` (`335360 B`, 18 features, 36+ native hooks, 7-tab Vulkan `WORLD CHRONICLE`) built and installed;
`rules/engine_register.json` tracks `808 rows for Meitou v0.38.1, errors 0`, `649` active mods (`6` meme/bloat/arcade mods dropped;
8 crowd-stacking town mods unified under `town_crowd_cap` with `max_filler_v0: 2` and `max_any_v0: 3` via `set_refs` — The Hub trimmed `347 -> 129` NPCs, Skyscrap `59 -> 23`, 18 roaming-spawn mods normalized under `roaming_spawn_unifier`, and iconic strongholds Rebirth / Blister Hill / World's End / Mongrel / Admag / Tengu's Vault fortified under `stronghold_fortification` in `KMM_Fix`).
`KMM_TexFix v3` installed (`681` DDS, `-7280.9 MB`). `verify_all: OK` (`87/87` tests), `upgrade_check.py`: `PASS`, `ChangedRecordType: 0`.
Sole visible player start: `Wasteland Drifter` in The Hub (stats 1, rags, 500 cats, human race selectable); Three Primarchs (`Castaway`) disabled.
Calibrated 1080p GTX 1650 (4 GB VRAM) profile (`rules/gfx_presets/vram_4gb.json`): `68–74.6 FPS` in The Hub (including close-up), `79–112 FPS` in Bast / Squin / Rebirth / World's End / Stack / Heng, VRAM `67.8%–77.5%`. Curated proof shots in `state/perf_lab/` and `state/v60_proof/`.

## Recent Runs on Meitou v0.38.1 (`state/meitou_runs` & `state/perf_lab`; `python -I -X utf8 tools/meitou/run_report.py <run>`)
| run | what | read |
|---|---|---|
| 20261219_235711_v30_gpu_proof | `v3.0`, `GPU=1`, Hub/Shark/Mongrel/Ashlands | 0 faults (`stderr=0 B`), `wear_hits=140 worn_chars=27`, 4 shots in `state/v30_proof/` |
| 20261220_005118_v60_gpu_proof | `v6.0`, `GPU=1`, 470 s, AMD FSR 1080p | exit 0, `stderr=0 B`, 0 faults, 18 features on, `VRAM 63.1%`; live `standing_outlaw`, `outpost`, `economy`, `grimdark`, `survival`, `rumors`, `racket` |
| 20261220_005930_v60_fresh_regions | `v6.0`, `GPU=1`, fresh `Wasteland Drifter`, Hub/Shark/Heng/Ashlands | exit 0, `stderr=0 B`, 0 faults; Hub NPCs `347 -> 241` (`-106`), VRAM `74.4%` Hub / `83.7%` Shark / `79.7%` Heng / `78.7%` Ashlands, 0 VRAM warnings; 4 shots in `state/v60_proof/` |
| 20261220_012035_v65_smoke | `v6.5`, fresh `Wasteland Drifter`, 87 s | exit 0, `stderr=0 B`, 0 faults; live `ITownSwitchObserver`, `IHeldStateObserver`, `ICombatSpeedFilter`, `ITargetScoreFilter` |
| 20261220_012923_v67_smoke | `v6.7`, fresh `Wasteland Drifter`, 85 s | exit 0, `stderr=0 B`, 0 faults; live `IPartMaxFilter` (`100.0->90.0`), all 18 features clean |
| 20261220_015625_v76_long_sim | `v7.5`, fresh `Wasteland Drifter`, 20 h stepped (65,446 ticks) | `stderr=0 B`, 0 faults, `26` first calls / `0` failed; `town_override_drain 5`, `proj_boosted=134`, `wear_hits=592`, `traffic 106`, `racket round 10`, `FleeRequest 4` |
| 20261220_021852_playtest_v80 | `v7.8/v8.0`, `GPU=1`, fresh `Wasteland Drifter`, Hub/Squin/Rebirth/World's End/Ashlands | exit 0, `stderr=0 B`, 0 faults; VRAM `71.3%` Hub / `76.2%` Squin / `79.2%` Rebirth (128 NPC) / `78.0%` World's End (155 NPC) / `78.1%` Ashlands; 5 shots in `state/playtest_v80/`; caught & fixed `IPartMaxFilter` `ReallyHungry` bug |
| 20261220_030222_v92_smoke | `v9.1`, fresh `Wasteland Drifter`, 86 s | exit 0, `stderr=0 B`, 0 faults; all 18 features, `ReallyHungry` fix (`100->110` veteran), `IStateHashed` Survival, public outpost hospitality, live `WAR/FAME/OUTPOST/INTEL` HUD |
| 20261220_033826_v100_smoke | `v10.0`, fresh `Wasteland Drifter`, 86 s | exit 0, `stderr=0 B`, 0 faults; `IItemCreatedObserver` masterwork hall-of-fame, `IFactionChangeObserver` unique shifts, `ICharacterDeathObserver` fallen comrades, `ILimbObserver` limb-loss saga |
| 20261220_043832_playtest_v106 | `v10.6`, `GPU=1`, fresh `Wasteland Drifter`, Hub/Mongrel/Admag/Spring/Flotsam | exit 0, `stderr=0 B`, 0 faults; visual `100` HP confirmed (`ReallyHungry` fix); VRAM `72.4%` Hub / `79.2%` Mongrel / `81.8%` Admag / `80.9%` Spring / `81.0%` Flotsam; 5 shots in `state/playtest_v106/` |
| 20261220_044301_v110_72h_geopolitics | `v10.6`, fresh `Wasteland Drifter`, 72 h stepped (235,600 ticks, saved `kmm_test_72h`) | exit 0, `stderr=0 B`, 0 faults, `34/34` first calls ok; `fight 1674`, `shortage 4` -> recovered, `siege sacked 1`, `rivals expedition 1`, `racket 14`, `wear_hits 1326`, `FleeRequest 10` |
| 20261220_045759_v111_actions_stress | `v10.6`, fresh `Wasteland Drifter`, `drive_actions` (`work,violence,trade`) | `stderr=0 B`, 0 faults, `28/28` first calls ok; `town_taken 2`, `rel_hostile 1`, `warband renown 1`, `nemesis 1`, `hunters 1` |
| 20261220_100003_v111_v381_smoke | `v11.1`, Meitou `v0.38.1`, fresh `Wasteland Drifter`, 91 s | exit 0, `stderr=0 B`, 0 faults; all 18 features + 17+ live hooks clean on `v0.38.1` |
| 20261220_101601_playtest_v120 | `v12.0`, Meitou `v0.38.1`, GPU 1080p, Hub/Squin/Stack | exit 0, `stderr=0 B`, 0 faults; live dialogue & ambience, VRAM `72.9%–75.4%` |
| state/perf_lab/08_real_5regions | `v12.1`, real-window GPU 1080p, Hub/Squin/Stack/Heng/Mongrel | `68.8–71.8 FPS` Hub, `105.9` Squin, `107.6` Stack, `103.2` Heng, `86.4` GPU Mongrel; VRAM `70.7%–74.5%` |
| state/perf_lab/survival_3d_v123 | `v12.3`, real-window GPU 1080p, 3-day Hub/Squin/Stack | 0 faults (`kmm_meitou.log`); `67.1` Hub day, `83.0` Squin, `95.1–112.7` Stack; live `director`, `survival`, `grimdark`, `surgery` |
| state/perf_lab/grimdark_live_v123 | `v12.3`, real-window GPU 1080p, Bast/Rebirth/World's End/Hub | `79.1 FPS` Bast warzone, `94.6 FPS` Rebirth fortress, `97.8 FPS` World's End; VRAM `71.4%–76.2%` |
| state/perf_lab/09_hub_crowd_fixed | `v12.3`, real-window GPU 1080p, The Hub after `set_refs` crowd fix | Hub `170 -> 129` NPCs, Skyscrap `59 -> 23`; `67.5–74.6 FPS` Hub close-up (`9.09 ms` CPU), VRAM `67.8%–69.3%` |
| state/perf_lab/extreme_v124 | `v12.4`, real-window GPU 1080p, Shark/Black Desert/Venge/Ashlands/Blister Hill/Admag | 0 faults; `73.3` Shark (rain+swamp), `106.8` Black Desert (acid rain), `111.7` Venge, `104.4` Ashlands, `91.7` Blister Hill, `105.8` Admag; VRAM `68.6%–77.0%` |
| state/perf_lab/pa_duel_v124b | `v12.4`, real-window GPU 1080p, Dust King Tower 1v10+ close-up melee | 0 faults; `60.8–83.7 FPS` in close-up melee (`zoom 52`), VRAM `68.6%` (`2177 MB`) |
| state/perf_lab/outpost_shem_built | `v12.5`, real-window GPU 1080p, Hub storms + player outpost founding in Shem | 0 faults; `68.0` Hub Dust Storm, `67.5` Hub Acid Rain, `100.0–104.5 FPS` Shem player outpost (`Small Shack` placed, `Your Outpost` UI live), VRAM `66.7%–75.0%` |
| state/perf_lab/v130_live_verify | `v13.0`, real-window GPU 1080p, `KMM_Meitou.dll` `325632 B` | 0 faults; `65–72.6 FPS` Hub, `73–98.8 FPS` Border Zone & Squin, VRAM `70.1%–73.4%`; live `ITradeObserver`, `FleeRequest`, `hunters`, `grimdark` |
| state/perf_lab/stress72h_v131 | `v13.1`, Meitou `v0.38.1`, `KMM_Meitou.dll` `326144 B`, 53h stepped (`173,997` ticks) | `stderr=0 B`, 0 faults, `28/28` first calls ok, `189` acted events (`proj_boosted=62`, `wear_hits=546`, `racket=10`, `siege=4`, `rumors=11`, `limbs_lost=33`, `fled=4`) |
| state/perf_lab/v132_verify | `v13.2`, real-window GPU 1080p, `KMM_Meitou.dll` + new bar rumors | 0 faults; `67.8` Hub wide, `72.9` Hub mid, `79.3 FPS` Hub close-up (`12.61 ms` GPU / `9.13 ms` CPU), VRAM `69.2%–70.7%` |
| state/perf_lab/v133_verify | `v13.3`, real-window GPU 1080p, 100% 18-module Chronicle coverage (`328704 B`) | 0 faults; `67.1` Hub wide, `69.0` Hub mid, `76.4 FPS` Hub close-up (`13.09 ms` GPU / `9.35 ms` CPU), VRAM `69.2%–70.7%` |
| state/perf_lab/v140_verify | `v14.0`, real-window GPU 1080p, 7-tab Chronicle + `DOSSIER` (`335360 B`) | 0 faults; `66.5` Hub wide, `67.3` Hub mid, `78.4 FPS` Hub close-up (`12.75 ms` GPU / `9.83 ms` CPU), VRAM `70.7%–72.7%` |

## Active KMM_Meitou Systems (`v6.7`)
| feature | hooks | verified |
|---|---|---|
| grimdark | `IArmourFilter`, `IBlowReactionFilter`, `ICombatHitFilter`, `ICombatHitObserver`, `IExperienceFilter`, `ITargetScoreFilter`, `ICombatSpeedFilter`, `IPartMaxFilter`, `IEquipObserver`, `AddStatusEffect` (`Battle-Worn Armour`, `Ceramite Plate`) | 0 faults in `v67_smoke`; all core filters observed firing live |
| reputation | `IBountyPaymentObserver`, `ICrimeObserver`, `IRelationChangeObserver`, `IWarObserver`, `ICoalitionObserver`, `IBedFilter` | `standing_trusted`, `standing_outlaw` (live in `v60_gpu_proof`), coalition tracking, outlaw bed refusal / hunter hospitality |
| warband | `ICombatEngageFilter`, `IRecruitObserver`, `IWorldReady`, hourly strength census | renown tiers + recruit events wired to `Rumors` & `Chronicle` |
| economy | `ICrimeObserver`, `IGoodsTakenObserver`, `ITradePriceFilter`, `ITradeObserver`, `IJobScoreFilter`, `AddStatusEffect` (`Marked by the Watch`) | `Town Heat`, `contraband` 1.3x fence premium, crafted vs. scavenged gear, famine/arms job mobilization, post-override `-0.25` market shock, major trade ledger |
| director | reads `shortage` / `boss_down`; relief caravans & `supply_cut` in `DirectorTraffic` | live patrols, caravans, war campaigns, supply-line disruption |
| survival | `INeedRateFilter`, `IHeldStateObserver`, `AddStatusEffect` (`Wasteland Exposure`, `Well-Rested`) | harsh biome hunger/corrosion, supply-cut attrition, bed rest buff, imprisonment/jailbreak events |
| outpost | `ITownLifecycleObserver`, `ITownBuildingObserver`, `ITownSwitchObserver`, `world.Buildings.Towns` | live `TownLoaded` & `TownSwitched`; tracks player outpost founding, public trade, Hamlet/Stronghold tiers, building ruins |
| chronicle | `MeitouUi.AddUtilityPill`, `MeitouUi.AddPanel`, `IItemUseObserver`, `ui-theme.json` | live Vulkan HUD `CHRONICLE` pill + tabbed `WORLD CHRONICLE` (`ALL/WAR/ECON/FAME/OUTPOST`) + live World Pulse |
| surgery / rumors / diplomacy / fates / hunters / nemesis / racket / rivals / siege | full event-bus integration via `KmmEvents` | 0 faults across all runs |
