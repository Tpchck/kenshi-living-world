# Master Roadmap v3.1 - v6.0: Systemic Grimdark Platform

Long-range architectural blueprint for `c:\KenshiModMap` built on Meitou (`Meitou.Simulation`, `Meitou.Game`, `ModApi` native UI, status effects, and Vulkan renderer). Every milestone connects existing systems into closed, emergent gameplay loops while enforcing strict GTX 1650 (4 GB VRAM) performance invariants.

## v3.1: Live Telemetry Calibration & Regional Identity
- **Data-driven tuning**: calibrate `usedGearSellMult`, `priceGlutGain`, `wearPerHit`, `fearSkillGap`, `shortageTargetWeight`, and `DirectorTraffic` caps against 10-30 day simulation logs.
- **Regional silhouette audit**: ensure Border Zone, Swamp, Great Desert, Cannibal Plains, and Ashlands each have distinct encounter pacing, visual atmosphere, and economic specialization (no mod-soup spawns).
- **Mod Settings UI integration (`ModSettings.mod`)**: expose live sliders/toggles for `grimdark`, `economy`, `warband`, `reputation`, `survival`, and `surgery` directly in the in-game Options -> Mod Settings menu.

## v3.2: Scarcity, Craft Identity & Native Status Effects
- **Crafted vs. scavenged gear (`ITradePriceFilter` + `ItemInstance.Maker`)**: freshly forged player/smith gear (`Maker` present) keeps wholesale value (bounded by local market glut), while bloodstained corpse loot stays taxed as scrap (`usedGearSellMult`), giving smithing and trade caravans real purpose.
- **Native Meitou Status Effects (`ModContext.AddStatusEffect`)**: surface invisible systemic state directly in the character HUD with standard tags (`derived`, `fatigue`, `rest`, `illness`, `no-cure`):
  - `Battle-Worn Armour` (derived when `GrimdarkCombat` wear >= 15%).
  - `Expedition Exhaustion` / `Well-Rested` (long wasteland treks vs. town rest).
  - `Marked by the Watch` (carrying stolen/contraband goods in a heated town).
  - `Wasteland Fever / Infection` (untreated severe bleeding in swamps/cannibal lands, curable with medkits + rest).
- **Hostile biome expedition pressure (`INeedRateFilter` + `IArmourFilter`)**: Ashlands, Deadlands, Venge, Sonorous Dark, and The Crater accelerate hunger drain and armour corrosion slightly, making `EYES`/`NECK` respirators and staging outposts essential.
- **Faction standing tiers (`Reputation` + `Economy` + `Hunters`)**: turning in 3+ bounties for a faction unlocks Trusted Hunter (`0.90x` shop discount, lower crime heat); systematic raiding brands the squad Notorious Outlaw (`1.35x` buy / `0.50x` sell, targeted `Hunters` contracts).

## v3.5: Logistics Warfare, Persistent Scars & Underworld Risk
- **Campaign supply lines & guerrilla attrition (`Director` + `Economy` + `Survival`)**: major faction assaults spawn physical supply caravans feeding the besieging force. Intercepting a supply train inflicts hunger drain (`INeedRateFilter`) and morale collapse (`SurvivalFeature`), enabling a small guerrilla squad to break a 60-man siege.
- **Wasteland famine & refugee cycles (`Economy` -> `Director` + `Traces`)**: prolonged multi-town shortages or sacks spawn refugee columns on roads, inflate neighboring food prices, and draw bandits/cannibals toward weakened trade routes.
- **Persistent scars & named vendettas (`Nemesis` + `Surgery` + `Warband`)**: strong NPCs who survive losing a limb remember who maimed them and return weeks later with crude prosthetics and a personal vendetta.
- **Underworld black-market premium (`Town Heat` + `IGoodsTakenObserver` + `contraband`)**: severe city lockdown (`Heat > 0.70`) intensifies watch checks while outlaw fences (Shinobi, Swamp) pay a `1.3x` danger premium for contraband and medical kits smuggled into besieged/locked-down cities.
- **Late-game money sinks**: spend cats on real world leverage — bribing watch captains to clear `Town Heat`, funding faction truces, hiring elite expedition escorts, and bankrolling recovery of sacked towns.

## v4.0: In-Game Living World Chronicle & Custom Grimdark UI
- **Fog-of-War World Chronicle (`IUiExtension` / `meitou-ui-modding.md`)**: native Vulkan GPU ledger panel recording ONLY intelligence the squad actually heard in bars (`Rumors`), witnessed, or bought from scouts (town shortages, active wars, `Town Heat`, fallen bosses, warband renown). Entries age over time, turning tavern visits into genuine reconnaissance.
- **Custom Grimdark UI Theme (`ui-theme.json`)**: dedicated ash/rust/brass/blood theme tailored for Meitou's native GPU HUD (`context.MeitouUi.AddTheme`).
- **Automated Meitou Upgrade & Benchmark Pipeline**: one-command CI gate checking port compatibility, `ChangedRecordType == 0`, 4-region GPU VRAM/FPS benchmarks, and all `KMM_Meitou` hook smoke tests for every future Meitou engine update (`v0.39+`).

## v5.0: Autonomous AI Goals, Squad Tactics & Dynamic Soundscape
- **Custom AI Goals & Job Scoring (`IModGoal`, `IGoalDesireFilter`, `IJobScoreFilter`, `ITaskHandler`)**:
  - Squad-level tactical behavior: wounded fighters seek cover/medics, scavengers strip fresh battlefields dynamically, townsfolk shelter indoors during raids/acid storms.
  - Economic NPC jobs: towns in shortage prioritize food/farming production; towns at war prioritize weapon/armour smithing.
- **Dynamic Audio & Atmosphere (`IModSoundAssets`)**: distinct atmospheric cues for heavy Power Armor footsteps/deflection, distant gunfire crack, war horn/alarm in besieged towns, and bar rumor ambience.
- **Deep Diplomacy & Coalition Wars (`ICoalitionObserver`, `IWarObserver`)**: multi-faction alliances forming organically against runaway empires or an overwhelmingly powerful player faction.

## v6.0: Full Sandbox Simulation Platform ("Living Continent")
- **Multi-generational world cycles**: full rise-and-fall loop where fallen cities are resettled by rival factions or squatters over months, new minor warlords rise from surviving `Nemesis` captains, and the continent never stagnates into an empty wasteland.
- **Player Empire / Outpost Geopolitics**: player bases become full nodes in `Director`, `Economy`, and `DirectorTraffic` — attracting friendly trade caravans, war refugees seeking shelter, rival tax collectors, and coalition crusades if the player monopolizes relic tech or food supply.
- **Zero-compromise performance ceiling**: full GPU/CPU profiling pass per release, LOD/impostor distance calibration (`render-distance-benchmark.md`), `KMM_TexFix` pipeline automation, and 60+ FPS stability at 1080p on 4 GB VRAM hardware across every biome.

## Technical Hook Matrix (`Meitou.Simulation` / `Meitou.Game`)
| Milestone | Feature | Meitou Hooks | Event Bus (`KmmEvents`) | Status |
|---|---|---|---|---|
| `v3.1` | Unified Town Crowd & Roaming Spawn Consolidation | `tools/streams/fix.py` (`town_crowd_cap`, `roaming_spawn_unifier`) | caps 8 crowd mods + normalizes 18 roaming mods | Implemented |
| `v3.2` | Crafted vs. scavenged gear | `ITradePriceFilter` (`ItemInstance.Crafter`) | reads `shortage`, `heat` | Implemented |
| `v3.2` | Native status effects | `ModContext.AddStatusEffect` (`Battle-Worn Armour`, `Marked by the Watch`, `Wasteland Exposure`) | mirrors `Wear`, `Heat`, harsh biomes | Implemented |
| `v3.2` | Faction standing tiers | `IBountyPaymentObserver`, `ICrimeObserver`, `ITradePriceFilter` | publishes `standing_trusted`, `standing_outlaw` | Implemented |
| `v3.5` | Supply trains & guerrilla attrition | `DirectorTraffic`, `INeedRateFilter` (`SurvivalFeature`) | publishes `supply_cut` -> 4d campaign hunger attrition | Implemented |
| `v3.5` | Harsh biome pressure & corrosion | `INeedRateFilter`, `ICombatHitObserver` | Ashlands/Deadlands/Venge/Sonorous Dark/Crater | Implemented |
| `v3.5` | Persistent scars & Underworld premium | `SurgeryFeature`, `EconomyFeature` (`contraband`) | publishes `maimed`; `1.30x` fence premium in lockdown | Implemented |
| `v4.0` | Native Vulkan Chronicle & Grimdark UI Theme | `MeitouUi.AddUtilityPill`, `MeitouUi.AddPanel`, `ui-theme.json` | live World Pulse + `ALL/WAR/ECON/FAME/OUTPOST` tabs | Implemented |
| `v5.0` | Economic AI job mobilization & Coalitions | `IJobScoreFilter` (`EconomyFeature`), `ICoalitionObserver` (`ReputationFeature`) | publishes `coalition_formed`; famine/arms job priority | Implemented |
| `v6.0` | Player outpost as living world node | `OutpostFeature` (`PlayerTown`, `ITownLifecycleObserver`, `world.Buildings.All`) | publishes `outpost_founded`, `outpost_public`, `outpost_tier`, `outpost_lost` | Implemented |
| `v6.1-v7.2` | Tactical AI, ballistics, vitality, medical/rest & outpost trade | `ITargetScoreFilter`, `ICombatSpeedFilter`, `IPartMaxFilter`, `IGoalDesireFilter`, `IBedFilter`, `IHeldStateObserver`, `IHealthChangeObserver`, `IEquipObserver`, `IRecruitObserver`, `ICarryObserver`, `ITownBuildingObserver`, `ITownSwitchObserver`, `DirectorTraffic` | full continent simulation, friendly caravans routed to public player outposts | Implemented |
| `v7.3-v10.2` | Faction identities, 8 fortified strongholds & 6-tab Vulkan HUD | `IDialogueChoiceObserver`, `IFactionChangeObserver`, `IItemUseObserver`, `IItemCreatedObserver`, `ICharacterDeathObserver`, `ILimbObserver`, `stronghold_fortification` (`KMM_Fix`) | live `WAR/ECON/FAME/OUTPOST/INTEL` HUD, 8 fortified bastions, 0 faults / 0 stderr | Implemented |

## Hard Engineering & Performance Invariants
1. **O(1) parallel hooks**: `INeedRateFilter`, `ICombatEngageFilter`, `IExperienceFilter`, and `IArmourFilter` must remain O(1) with zero LINQ allocations and lock-free fast paths (`Volatile.Read` / `ConcurrentDictionary`). `TownAt` runs only on hourly/daily serial ticks or exclusively for `c.IsPlayer`.
2. **Deterministic bounded state**: every persisted collection in `KmmStateSystem` has a hard pruning cap (`<= 512`) and sorted `IStateHashed.Hash` traversal.
3. **VRAM & draw-call discipline**: all third-party textures pass `KMM_TexFix` (`<= 2048px`, DXT, mipmaps); 4-region GPU VRAM stays `< 85%` with zero `vram guard` hits; 4-cascade shadows (`Shadow cascades: 4`), horizon haze illusion (`Full haze distance: 7800` over `5500` draw distance), zero ghost GI / Full-body IK / volumetric raymarching tax on 4 GB VRAM GPUs.
4. **Release gate**: every release passes `verify_all` (0 errors), `upgrade_check.py` (`PASS`, `ChangedRecordType == 0`), a multi-hour simulation run (`0` faults), and a 4-region GPU visual/FPS proof pass.
