# Changelog

Dates are 2026. Newest first. Status and what is confirmed in game: docs/state.md.

## v1.1.0, 2026-12-28: Meitou v0.55.1 & Living World Loops Release
- **Engine Upgrade (`Meitou v0.53.0 -> v0.55.1`)**:
  - Upgraded pinned engine binary, `KMM_Meitou.csproj`, `meitou.json` (`>=0.55.1`, API 11 unchanged), `tools/setup_wizard.py`, and `rules/engine_register.json` (`802` rows / `0` errors, `631` active mods, `ChangedRecordType: 0`).
  - Audited updated `Hivers - Collection Pack.mod` (`3530054318`): all `11` DDS textures properly compressed (`DXT1`/`DXT5`, full mipmaps, `<= 2048px`), `0` non-ASCII names.
- **Living Economy, Caravans, Contracts & Rumors**:
  - Tracked caravan destination (`DestSite`) and cargo across saves; `caravan_arrived` restores town stock (`+0.25`) and clears shortages, while `caravan_lost` drains stock (`-0.18`). Fixed missing-cargo fallback on lost caravans (`"goods"` instead of platoon tag).
  - Added `caravan_escort` alongside `caravan_raid`, plus reactive `racket_cleanup` and `blockade_runner` contracts, covering all `8` dynamic contract kinds (`relief`, `caravan_escort`, `caravan_raid`, `blockade_runner`, `racket_cleanup`, `siege_bounty`, `nemesis`, `relic_intercept`).
  - Upgraded bartender contract pitches with priority sorting and compass bearings; expanded local rumor pools for caravan arrivals/losses, Relic Champions, `racket_refused`, and natural abandoned-town phrasing (`town_abandoned`); removed dead `%DEF%` templates from `town_taken`.
- **Diplomacy, Truces, Sieges & Rackets**:
  - Exposed thread-safe pact and toll-pause snapshots in `Diplomacy` so `Director` skips/cancels plans and `Siege` halts active marches mid-way on ally status or broken hostility (`siege_end` with `"truce"`), preserving hostile racket raids (`StartedHostile`).
  - Emitted `siege_relief_needed` on wall arrival and `racket_extorted` / `racket_refused` events into `Chronicle`, `Contracts`, and `Rumors`; persisted real extorting gang names (`TownTaxedBy`) for `Racket` intel rows.
- **Nemesis, Outposts, Rivals & Fates**:
  - Added deterministic Nemesis epithets (`the Dread`, `the Butcher`) across dossier rows, map markers, 3D overhead tags, rumors, and rematch barks.
  - Added non-hostile caravan routing to public player outposts (`Hamlet` / `Stronghold`), and hooked repelled outpost raids into `Warband` peak power and `Reputation`.
  - Surfaced live rival Relic Champions (with DB relic names and 3D tags; verified `champion=True` returning home across reload), `DaysInState` for faction fates, and `Hunters` `no_hunter` breakdown (`hostile`/`size`/`range`) with widened `hunt_reach` (`12000 -> 15000`).
- **Immersion, Combat Debriefs, Standing Pricing & Docs Sync**:
  - Expanded `shot_sounds` from `94` to `104` active firearms (`24/24` WAVs, `skipped=0`).
  - Fixed `RegionalPocketsSystem` initial sweep and `ResolveRegion` null-field handling, and expanded verified lore pocket items from `64` to `76` unique SIDs.
  - Added region and primary enemy faction tracking to `Grimdark` battle debriefs, outpost/standing-aware squad armour repair pricing (free in public `Hamlet`/`Stronghold`, `-50%` private camp, `-25%` Trusted Hunter, `+25%` Notorious Outlaw), and standing-aware Watch bribery (`1,000 / 1,500 / 2,500` cats).
  - Synced all `17` module docs (`docs/modules/meitou/*.md`), `README.md`, `docs/PLAYER_GUIDE.md`, and `meitou/KMM_Meitou/tips.txt` to `KMM_Meitou 1.1.0` and `Meitou v0.55.1`.
- **Critical & Runtime Safety Fixes**:
  - Fixed `kmm.grimdark` hit filter multiplying negative incoming `Cut` damage from modded weapons, keeping negative fields untouched so Meitou's validator never disables the filter; verified all remaining parallel filters are safe.
  - Prevented `Siege` from falsely halting neutral/racket raids on truce checks, skipped `nofac` placeholder factions in road patrol generation, skipped tiny-site inner-ring spawn warnings in `DirectorTraffic`, and filtered out busy hunter squads already carrying `Ai.Contract`.
- **Release Certification (`Meitou v0.55.1`, `KMM_Meitou 1.1.0`, `606720 B`)**:
  - `verify_all.py`: `OK` (`88/88` tests, `0` errors, `1` expected warning for updated `Hivers - Collection Pack.mod`). `upgrade_check.py`: `PASS`.
  - `w15_v0551_drive` (active drive): `exit=0`, `stderr=0 B`, `0` faults, `41/41` first calls ok, `nemesis` born in combat, `siege veterans=1`, `rivals expedition_out/back/home=1`, `caravan_arrived=17`, `caravan_relief=13`.
  - `w16_v0551_96h` (96h / 4 days): `exit=0`, `stderr=0 B`, `0` faults, `0` engine errors, `43/43` first calls ok, `hunters failed=0` across all 4 days, `director RequestCampaign=1`, `caravan_arrived=30`, `caravan_relief=25`, `rivals champion=True`, `grimdark` alive all 96h.
  - `w16_v0551_reload` (4h from `kmm_test_rel11`): `exit=0`, `stderr=0 B`, `0` faults, `0` engine errors, `9/9` first calls ok, `siege: ApplyTownVersion 1`, `director: town_taken 1`, clean persistence (`contracts=4`, `economy=32`, `fates=3`).

## v1.0.0, 2026-12-27: Meitou v0.53.0 Production Hardening Release
- **Runtime Hardening (`KMM_Meitou 1.0.0`, API 11, 23 features / 21 ON by default, 20/20 `IStateHashed`)**:
  - Buffered, rotating `Kmm.Log` (`4 MB -> kmm_meitou.prev.log`, flush on urgent/16 lines/2s/exit) and central `Kmm.IsFeatureEnabled` registry so disabled features (`sanity`, `trauma` in `config/features.json`) leave zero phantom UI or console artifacts.
  - Added `RegionalPocketsFeature` (`IWorldReady`, single DB SID validation across 64 verified SIDs, scratch buffer reuse, live counters, `KmmSettings.RegionalPockets`, `kmm pockets`, `kmm features`).
  - Fixed silent `config/siege.json` deserialization bug (`snake_case` -> `camelCase` matching `SiegeConfig`; removed 3 obsolete gate keys).
  - Hardened all 7 parallel filter systems with atomic `Interlocked.Exchange` flags and finite/overflow numeric guards (`ITradePriceFilter`, `IJobScoreFilter`, `ITargetScoreFilter`); added overflow-safe `Int128` purse transfers (`TownPurses`), `TryResolveNext` generational checks (`DiploSystem`, `Hunters`), `IWorldReady` resets across `Rumors`, `Surgery`, `Director`, `Siege`, `Fates`, `Nemesis`, `Rivals`, `Contracts`, `Reputation`, `Economy`, `Grimdark`, `Warband`, `Sanity`, `Trauma`, `Survival`, and `KmmNameTags.ClearAll()`.
  - Completed `IStateHashed` coverage (`Economy`, `Grimdark`, `Contracts`, `Reputation`).
  - `Chronicle` 8-tab HUD: gated disabled features cleanly, cached tab IDs/labels, and surfaced live `DirectorFeature.ReadTerritory()` (`DOSSIER`) and `DirectorFeature.ReadCaravans()` (`INTEL`).
  - Updated `tips.txt` to match active defaults, `Field-Patch Armour` (75%/100%), `Envoy's Seal` diplomacy, and `Regional Pockets`.
- **Tooling, Presets & Playtest Tuning**:
  - Fixed `setup_wizard.py` prebuilt path to package `tips.txt` and generate `sounds/` WAVs, clean stale `config/`, and update fallback pin to `v0.53.0`.
  - Fixed `upgrade_check.py` `shot_sounds.json` failure accounting (`fails += 1`) and tolerant JSONC parsing.
  - Synced `modSettings` (`dxseba.workforcats`, `dxseba.brutality.stock`) across `ultra_max.json`, `vram_8gb.json`, and `vram_12gb.json`; preserved tuned `vram_4gb.json` (v14), `REALISTIC BLOOD RETEX.mod` drop, corpse bed filter (`ReputationFeature`), and robot medkit skip (`tools/streams/medkits.py`).
- **Build state**: Meitou `v0.53.0`, `631` active mods (`build/meitou_mods.cfg`), `802` register rows / `0` errors, `KMM_TexFix v4`. Latest 48h soak: `p27_soak_48h_v053` (`exit=0`, `stderr=0 B`, `0` faults).

## v3.0, 2026-12-19: Grimdark Realism, Anti-Inflation Economy, Wardrobe Overhaul & Living World Synergy
- **Wardrobe Slot Hygiene**: excluded 69 belt-slot mini-helmets/mini-hats/duplicates (`Hats.mod`, `Lolulile Customized Headgear integration.mod`, `Hive_hats.mod`, `wheat staw cape.mod`, `GotGear_V1.mod`, `Oni Hat`) from general pools while preserving race-locked Soldierbot/Hive belt helmets; moved 22 verified respirators, gas masks, goggles, eyepatches, and mouth-only masks into `EYES` (`3x1`) and `NECK` (`2x2`) via `slots_ext` (`48` total); lowered `options_per_slot.armour:belt` (`4 -> 2`) and `bandit_relic` (`T3 -> T1`).
- **Grimdark Realism & Combat (`GrimdarkCombatFeature` + `relics`)**: raised `RELIC` / Power Armor protection targets and pierce resistance; added `firearms_grimdark` pass in `tools/streams/relics.py` boosting weak black-powder/shoddy firearms; added `GrimdarkCombatFeature` (`IArmourFilter` ceramite floor + unconditional defence clamp, `IBlowReactionFilter` Power Armor anti-stagger, `ICombatHitFilter` lethal projectile bleed/shock, `ICombatHitObserver` battlefield armour wear with automatic town/field recovery, and `IExperienceFilter` anti-cheese progression).
- **Anti-Inflation Economy & Scarcity**: added `usedGearSellMult = 0.55` on player weapon/armour resale and steeper local market saturation (`priceGlutGain = 0.7`, `priceMin = 0.45`) in `EconomyFeature`; added `Town Heat` (`ICrimeObserver` + `IGoodsTakenObserver` unseen thefts) with bar rumors and bounty heat relief (`-0.35`); tightened pocket loot (`wardrobe.loot`), house containers (`fix.json house_loot` `mult 2.0 -> 1.2`), lair barrels (`treasure.tiers`), NPC cash floors (`economy.json`), and `Director` road traffic (`worldCap 120 -> 75`, `landlessCap 40 -> 24`, `refillDays 3 -> 5`).
- **Living World Synergy & New `KMM_Meitou` Features (`264704 B`, 15 features, 22 native hooks)**:
  - `ReputationFeature`: bounty fame + heat relief (`IBountyPaymentObserver`), hostile/allied diplomatic shock rumors (`IRelationChangeObserver`), and war mobilization arms drain + rumors (`IWarObserver`).
  - `WarbandFeature`: hourly player strength census, renown milestone rumors, and cowardly bandit deterrence (`ICombatEngageFilter`).
  - `DirectorFeature` / `DirectorTraffic`: `shortage` (`1.8x`) and `boss_down` (`2.0x`) war targeting + automatic friendly `relief_caravan` routing to starving towns.
  - `SurvivalFeature`: O(1) wasteland hunger exhaustion (`INeedRateFilter`); `surgery.json`: expanded grimdark maimers (`Manhunters`, `Slave Hunters`, `Reavers`, `Skin Bandits`, `Fogmen`).
- **Starts, Mod Audit & GTX 1650 Visual Profile**: disabled Three Primarchs (`Castaway`) and set `Wasteland Drifter` in The Hub (stats 1, rags, 500 cats, human race selectable) as the sole visible player start; dropped 6 meme/arcade/bloat mods (`ORA attack animation`, `MCA Battle Fury`, `Goat is strong animal` + patch, `SuperWell`, `external_muscle_suit_sexy`; `649` active mods, `806` register rows / 0 errors); fixed shadow flickering (`Shadow cascades: 4`), disabled hidden CPU/GPU leaks (`Full-body IK`, `advancedRagdolls`, `Volumetric haze`, ghost GI, `1408 -> 512` blood decals), tightened horizon haze (`7800` over `5500` draw distance), and enabled cheap beauty upgrades (`Advanced materials`, `Ground trails`, `Water foam`, `Polished armour`, `Vignette`).
- **Verification**: `verify_all: OK` (`87/87` tests), `upgrade_check.py: PASS`, `ChangedRecordType: 0`, `v30_gpu_proof` (`GPU=1`, 0 faults, 4 curated 1920x1080 screenshots in `state/v30_proof/`). Added `docs/roadmap_v3_plus.md` (`v3.1 -> v6.0`) and module docs (`grimdark.md`, `reputation.md`, `warband.md`).

## v2.2, 2026-12-19: Meitou v0.38.0 + Brutality, CutEfficiencyRework, contraband & 655 mods
- Added 7 verified mods to `rules/meitou.json` (`add`, `655` active mods, `809` register rows / 0 errors): `Brutality.mod`, `ModSettings.mod`, `CutEfficiencyReworkMeitou.mod`, `MeitouWeaponDodgeGuard.mod`, `SanitationCrew.mod`, `RaidCommander.mod`, and `Worthwhile Hashish Smuggling.mod` (`realistic finances.mod` skipped due to overlap with `KMM_Economy` and `KMM_Fix`).
- Extended `EconomyFeature` (`meitou/KMM_Meitou/Features/Economy/EconomyFeature.cs`) with a 4th `contraband` market category (hashish, alcohol, first-aid kits, splints, repair kits) whose town store drains under campaigns, sieges and gang tribute, driving smuggling price surges.
- Verified on `Meitou v0.38.0` (`20261219_221454_v21_v38_smoke`, `upgrade_check.py`: PASS): `exit=0`, `0` faults, `0` `ChangedRecordType`, all 19 Workshop ports + 6 new C# code mods + `KMM_Meitou` + `Worthwhile Hashish Smuggling` loaded cleanly.

## v2.1, 2026-12-19: Meitou v0.38.0, KMM_TexFix v3, wardrobe cleanup & GTX 1650 lock-in
- Upgraded pinned Meitou binary from `v0.36.0` to `v0.38.0` (restoring compatibility with all 19 Steam Workshop code-mod ports updated to `>=0.37.0`); rebuilt `KMM_Meitou.dll` cleanly against `v0.38.0` and updated `rules/engine_register.json` (`802 rows for Meitou v0.38.0, errors 0`).
- Added `tools/meitou/upgrade_check.py` for one-command Meitou upgrade and build-health verification (pinned binary, port `gameVersion` compatibility, `KMM_Meitou` build, `mods_cfg`, `register check`, offline `ChangedRecordType`, `KMM_TexFix`).
- Upgraded `KMM_TexFix` to `texfix-v3` (`MIN_UNCOMP_BYTES` 256 KB, `wpn/Materials/` included, 4K+ DXT capped to 2048px): `681` DDS repaired (`456` uncompressed, `222` oversized 4K, `3` no-mipmaps; `8978.9 -> 1698.0 MB`, saved `7280.9 MB`, 0 errors).
- Dropped `Better Night Sky and Planet Textures.mod` (`-138.6 MB` permanent VRAM) and unused `SquadAutonomy.mod` (+ port `3844431127`) via `rules/meitou.json` (`648` active mods); enabled `rotateItems: true` in `meitou.user.json` and tracked presets.
- Cleaned `KMM_Wardrobe`: excluded 26 feminine dress/skirt/blouse items (`Sahilarious's Feminine Clothes Part 1`, `Upgrades 1`, `Herder's Dress`) from general NPC wardrobe pools (drops NPC character refs from 694 to 6 mod-owned `Herder` characters) and removed the broken Crone `named_pick` (`modestskirt_m.mesh` missing in source mod; `named_pick:mesh_fail: 0`, `verify_all: OK` 87/87, `affected_tests`: 19/19).
- Preserved `KMM_TexFix` inside `kmm_build.install_built` and removed legacy original-engine `rollback.bat` and `safe_mode.bat`.
- Locked GTX 1650 preset (`rules/gfx_presets/vram_4gb.json`, `TAA 0.72`, moving shadows + filter on with 3 cascades, atmospheric haze `1.85 / 10500`, `meitouMainMenu: true`, `rotateItems: true`): verified in `v21_regions_v5`, `v21_bench_v5` (1920x1080: settle 85, idle 91, orbit 83, zoom 53, pan 91, travel 73 fps; VRAM 1705–1856 MB), `v21_final_smoke` (72 h shipped config, 0 faults/errors), and `v21_final_reload` (Day 4 reload across Hub/Shark/Mongrel/Ashlands, 0 red VRAM banners, 0 `vram guard`).
- Verified remaining gameplay tails: Tinfist Skeleton Terminator armour render (`tinfist_spring.png`), siege bar veterans (`SpawnPlatoon veterans 323 of Admag size=3`), paid truce pact (`faction 23`, `1500` cats, days 1–15), and `dxseba.workforcats` initialization.

## v2.0, 2026-12-19: Meitou v0.36.0 build
- Pinned Meitou `v0.36.0` (removed obsolete `v0.33.0` and `v0.35.0` binaries).
- Settled mod set (decision 0020) and v2.0 trim: `rules/engine_register.json` tracks 803 rows (0 errors); 651 mods load in `build/meitou_mods.cfg` after removing 7 redundant/legacy/broken mods (~2.75 GB: `Compressed Textures Project`, `KPM_LEM`, `KPM_Performance_Particles`, `Kenshi Community Loading Screens` via `rules/meitou.json` drop, and `Tribal Hiver Face Paint`, `RadiantFacesHN`, `DarkHiveBirthing` via `rules/excluded_mods.json`). `GotGear_V1.mod` kept (provides locked RELIC `Riot Armour (Lower/Upper)`). Build verified with `profiles 46/46 ok`, 87 build tests and 20 affected tests passing; `rules/streams/wardrobe.json` `remote_relic` corridor set to `0.06`.
- Added `KMM_TexFix` (`tools/meitou/tex_fix.py`): converts 351 broken uncompressed RGBA8 and mipmapless DDS textures in active third-party mods to full-mipmapped DXT1/DXT5 (4944 -> 794 MB, saving 4150 MB) so Meitou's `TextureQuality` and VRAM guard function properly on 4 GB GPUs without touching valid textures.
- Fixed `ChangedRecordType` collision in `QueenBirth.mod` (`11-test.mod` -> `11-QueenBirthStart.mod`, backup in `backup/third_party/QueenBirth.mod`); offline scan across 655 mods reports 0 type collisions.
- Added playable start `Astartes Wanderer` (lone Astartes Elite, stats 1, naked, 1000 cats, The Hub, fixed sids `790101..790104`) in `KMM_Fix.mod` alongside `Castaway`.
- Fixed organ harvesting for self-healing races (such as Astartes Elite) in `SurgeryFeature` via `kmm.surgery.organ.ui` (`IUiExtension`) and a static Harmony postfix on `Meitou.OrganHarvesting.HarvestSystem.CanCut`; verified in headless run `20261219_155415_org_test3` and `20261219_160938_ten36`.
- Added `tools/meitou/region_probe.py` (7-region spawn/visibility probe) and updated `tools/meitou/drive_actions.py` (`work` building query cap and JSON decode guard, `veterans` `worstLimb` check) and `tools/meitou/run.sh` (`NEW_START` support).
- Graphics preset tuned for GTX 1650 (1720x1080) with `KMM_TexFix`: baseline bench `20261219_160543_gfx_b2_beauty_75` measured idle 85, orbit 81, zoom 63, pan 97, travel 96 fps, 0 VRAM guard hits, peak 2507 / end 2082 MB; active preset updated to `logs/gfx_tune/g_balanced_v3.json` (moving shadows and shadow filter restored, Character High / Object Medium textures).
- Verified 10-day baseline progression on v0.36.0 (`20261219_114935_five36` -> `kmm_test_five` -> `20261219_160938_ten36`): exit 0, 0 faults, 27 first calls ok, steady platoon count (429 -> 450), towns changing hands (`town_taken 3`), rumors (`Say 15` shipped / `80` short), expeditions, racket rounds, diplomacy and player violence actions confirmed.
- Synced `docs/LORE.md`, `docs/LORE_ASTARTES.md`, `docs/LORE_CASTAWAY.md` and added historical note to `docs/LORE_FACTIONS.md` (removed retired conductor, finite-ore and trace-incursion descriptions).

## Move to the Meitou engine (prior work)
- The project moves from the original engine to Meitou and becomes an extension on top of it (docs/decisions/0019): the data mods stay, the Lua runtime and the native plugin are replaced by one C# code mod, `KMM_Meitou` (GPL-3.0, `meitou/`). The last original-engine release is tagged `v1.3-original`.
- `KMM_Meitou` skeleton: loads in Meitou and ticks a system in a headless new game on the build's 673 mods; `tools/meitou/build_mod.py` builds it, `tools/meitou/run.sh` runs a headless Meitou test.
- Every runtime module and data stream is audited before its port: port, rewrite on Meitou's API, replace by a Meitou feature, or drop.
- The old layer is gone from the tree: the Lua runtime, the native plugin, the test harness of the original game, their tools, tests and docs. The data mods are byte-identical before and after. The JSON the code mod reads is built into `data/runtime`.

## v1.1, 2026-12-15
- Workshop updates of 11.12 (6 mods, TEXT TEXTURE the largest): its new texts in English (names, descriptions, places, dialogue), its power and Terminator armour read as RELIC, its new factions get wealth rows and gear profiles; generated record ids renumbered (start a new game).
- Power-armour zones: squads of our layers keep their room in remote biomes first; with no room left they take the slot of a third-party squad that also spawns elsewhere (the Astartes orders had been dropped).
- NPC weapon moves read the held weapon by the item handle and the two weapon slots (R2; unproven in game).
- Town staff no longer receive RELIC or T5 pieces from the wardrobe's stat window.
- Repository: README compares the project with RE_Kenshi, KenshiLua and a plain Workshop collection and adds a reading guide; save names of playtests replaced by neutral labels; the unused Russian rumour locale removed (in-game texts are English only).

## v1 freeze, 2026-12-05
- Development frozen on the install of 05.12 18:19: only small fixes at the cause, no new mechanics.
- World state is loaded without the engine load event: the event `PlayerInterface::loadFromSerialise` stopped reaching Lua after a KenshiLua update of 26.11, so KMM_Gov now calls one world-loaded list per world epoch and the conductor adopts the saved model file (R1; unproven in game).
- NPC weapon moves read the held weapon through the inventory section (the plain inventory answer was false for an equipped weapon; R2; unproven in game).
- Session reader: an NPC named ErrorCode and "errors 0" counters are no longer read as errors.
- Public repository pass: MIT licence (GPL-3.0 for the native plugin source), third-party notice, contributing guide, glossary, all text in English, one path config for tools and runtime (the native plugin keeps a fixed log folder), a setup check and a first-run order.

## 2026-12-04
- Open world from day one: story acts and cycle phases removed; hunger, relic wear, the night of Chaos and the hunt for wreckage run from the first day, each by its own world state (ADR 0018).
- Exit leftovers: hunter handover of a carried wanted man, broken gate cuts caravans after a siege, founded site town variants through the conductor request API, mine crews via Traces, heroes that defect or run wounded, a lost relic expedition leaves a remnant.
- Session report: combat constants are not compared while the vanilla combat layer is off.

## 2026-12-03
- Knockout notoriety has one owner (the defeated deed); the trace knockout is only counted.
- Journal echo, routine bias and trace hooks of the native plugin confirmed in game.

## 2026-12-01 to 2026-12-02
- Town heat: a witnessed crime of the player heats the town and its fences stop buying stolen goods.
- Demand ladder: a payment to a faction gives one shared pause of its raids and tax collectors.
- Tech: a late money sink of repeatable costly researches.
- Living data: prices for Cult, Machinist and ashland cultures; wolf packs eat downed bodies.
- Relics: unused wild squads join the remote biomes of their kin at a quarter weight; ruins hold more loot.
- Wardrobe sight notes; the Dark Reavers and Red Hive build corridors widened.
- Plugin 2.12 trace hooks (compiled from source, hooks proven 03.12).

## 2026-11-29 to 2026-11-30
- Living: road bounty hunters arrest the wanted by bounty tier (never in towns or when hired); rare street checks and face recognition by patrols in towns (ADR 0013).
- NPCs harvest organs and cut chosen limbs from the defeated; a wall of frozen wanted posters in bars, police posts and boards.
- Astartes (Elite) part health x1.5 and a shorter creator race list.
- Castaway start moved to open ground in Stobe's Gamble (three primarchs, large bounties).
- Native adapter passes drive and routine marks; mod food, drink and medicine reach town stores and caravans; mods adapted to each other (the gun framework owns the muskets).
- Decisions of the playtest: criminal world, gang and faction fates (ADR 0013-0016).

## 2026-11-26 to 2026-11-28
- Lore canon in one set of documents; recurring falls of off-world shards; off-world squads keep to remote zones.
- Crash and defect tasks from the 26.11 sessions; plugin 2.7.2 keeps the game logs at a caught crash and at exit.
- `session_report`: every launch since the last report with its window, health and crash evidence.
- Vanilla reference (docs/vanilla): NPC senses and alarm, AI packages and tasks, combat, economy and faction numbers checked against the installed data.
- Ore module retired (T-016): scarce metal and its pressure stay in the conductor model and the shops.

## 2026-11-23 to 2026-11-25
- Decision records and the concept (pillars, rules): fix modules at the cause instead of switching them off.
- Package 1 (T-001): ten switched-off runtime modules fixed and brought back; `runtime_off` is the single module switch.
- Package 2 (T-003): shelter after flight, hunters at 27.5 % of humanoid spawn weight in biomes with towns, Elite, Self, Town, Rumors, Herds, Predators, Fates, Veterans returned.
- Conductor data split into hand parameters and the generated world; build outputs out of git; one paths module for every tool; dead code removed.
- Gear map (faction x role x place) with the arms scale calibrated per slot; loot facts and varied pockets by data only.

## 2026-11-21 to 2026-11-22
- Reactive World with its FASTR and CATO patches; Children of Kenshi removed from the load order.
- Module layer: every mod has a module, resource and rollback whitelists, MEGA rollbacks given back; `kmod` applies REMOVED the way the game does.
- Power armour kept out of civilisation (`pa_zone`).
- Castaway start (spread skills, then six castaways at Flats Lagoon, later three at Stobe's Gamble).
- Item icons by class (MyGUI logged missing default icons 106 times in one session).

## 2026-11-17 to 2026-11-20
- World seed pinned to the build the main campaign started on.
- Load gate in the governor after a crash 2 s after importing a save: module ticks and engine hooks stay silent while the engine loads.
- NPC snapshot rebuilt in slices of 300 per frame (a laggy big town); governor frame budget of 2 ms.
- World state read from the save in parts (KenshiLua reads at most 4095 bytes of a string).
- Boots on prosthetic legs (KMM_Limbs); a heap-corruption crash fixed in the town porters.
- Revenge reaches a player with no base; KMM_Vram (lighter copies of the heaviest textures under the same names, particle budget).
- A crash in the body update while the engine builds an animation traced and worked around.

## 2026-11-16
- Predators module retired after a crash in the engine's smell zones; predator packs trailing herds are off too. Predators are vanilla nests and patrols again. (Listed as on again in docs/modules/README.md; the smell call stays forbidden.)
- Ore: veins deplete and regrow, factions short on metal look for new sites and take other factions' mines; tax collectors come for long mining on someone else's land. (Retired as a module on 2026-11-26.)
- Firearms by region: guns show up where the lore puts them, prices follow.
- Inventory icons: oversized icons downscaled, icons moved by mod compilations relinked.
- Runtime modules publish themselves into the global table, so the self-check sees all of them.
- Build menu: a vanilla building keeps its own category when duplicates fold (plain campfire back under Camping).
- Fates: a hero dies only when the hero dies, not when the engine hands squad leadership to someone else.

## 2026-11-15
- Core-first course: every mechanic starts from an engine reference (now `docs/engine/` and `docs/vanilla/`; the early `docs/core/` references were merged into them).
- Deeds bus: kills, captures and rescues from the engine's relation callback feed rivals, town memory and bounties.
- Nemesis: a rival is born from a beating you survive; debts for first aid and freeing prisoners.
- Self-check module (`KMM_Probe`) runs read-only probes of engine calls at the start of every session.
- Survival start: naked in the desert, no money, skills at 1, hungry.
- Raids on the player's base become vanilla faction campaigns.

## 2026-11-14
- Map cleanup mod (`KMM_Cleanup`): dead and duplicate locations, lone shops become street traders.
- Herds on real regions from the game's biome map.
- Outlaws: rackets, raids on wanted gangs by law enforcement, bounty balance over two simulated years.
- Town trade price multipliers read from the engine.
- Test isolation: stubs no longer write into the real state folder; flaky tests rerun once.

## 2026-11-13
- `api_audit`: engine calls checked against signatures; `session_report` and `save_replay` for offline checks on real saves.
- Performance governor (`KMM_Gov`) with a shared character snapshot and per-module budgets.
- New modules: Tempo (fatigue, NPC hunger), Siege, RelicRace, Fates, Herds, Veterans, Elite, Atlas.
- Story acts on world state ("Twilight of Relics"), strongholds, faction goals, town life. (The acts were removed on 2026-12-04, see below.)
- Wardrobe lore rules: savages without helmets, ninja and samurai sets, pagan items only for tribes.
- Native plugin 2.2: compact tooltips.

## 2026-11-12
- Build pipeline: `kmm_build.py`, generated `mods.cfg` with dependency and order checks.
- Conductor v1–v4: faction state, event bus, utility actions, finite ore veins, succession crises, base raids, chaos cults.
- Stock: abstract town warehouses with eight goods categories, restocking traders.
- Ore v2, relic tech tree on Crafting Redux, native plugin toolchain (KenshiLib, VS2010 toolset).
- World state now persists in saves.

## 2026-11-11
- `.mod` reader/writer (`tools/kmod.py`) validated against `fcs.def`; first generated mod loads in FCS and in game.
- Mod collection as the base, catalog and audits of items, races and factions.
- First streams: conductor and rumors prototypes, glue rules.
