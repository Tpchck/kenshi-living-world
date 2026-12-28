---
name: survival
kind: meitou feature
pillar: P2
status: Verified on Meitou v0.55.1 (`w12_v0551_48h`, 48 h: `FleeRequest 8`, `StartContract 8`, day 2 `fled=6 sheltered=6`, `INeedRateFilter`, `IHealthChangeObserver`, `IGoalDesireFilter`, `IHeldStateObserver`, `morale shock on limb loss` logged, `0` faults; `w12_v0551_reload`: `0` faults). Also seen in `w9_soak_72h` (`FleeRequest 10`, `StartContract 9`).
switch: meitou/KMM_Meitou/config/features.json "off": ["survival"]
files:
  - meitou/KMM_Meitou/Features/Survival/SurvivalFeature.cs
  - meitou/KMM_Meitou/Core/KmmSettings.cs
  - meitou/KMM_Meitou/config/survival.json
replaces: Retreat, Wasteland hunger & survival pressure
---
# Survival (`kmm.survival`)

Morale routing, harsh-biome expedition pressure, supply-line starvation, rest/weather realism, and medical/triage priorities (`config/survival.json`).

- **Interfaces (`SurvivalSystem`)**: `ITickSystem`, `IModSaveData`, `IWorldReady`, `IStateHashed`, `INeedRateFilter`, `ICombatSpeedFilter`, `IHeldStateObserver`, `IHealthChangeObserver`, `ILimbObserver`, `IBedRestFilter`, and `IChooserOwner` + `IGoalDesireFilter`.
- **Morale Routing & Limb-Loss Shock (`Judge`, `Shelter`, `ILimbObserver`)**:
  - Evaluates NPC squads every `90` ticks against `FactionData.RunAwayRatioOfSquadSize` (Holy Nation `1083-gamedata.base` holds at `0.55x` ratio), sets `AiMind.FleeRequest = FleeAsk.Enemies`, and defers `StartContract(RETREAT_AND_REFRESH, 12h)` when not on an active campaign or contract (`6 h` cooldown per squad).
  - Non-fearless NPC squads witnessing an ally lose a limb in combat (`ILimbObserver`) suffer immediate morale shock (`FleeRequest = FleeAsk.Enemies`).
- **Hunger & Medical Triage (`INeedRateFilter`, `IGoalDesireFilter`, `IBedRestFilter`)**:
  - Modulates hunger drain: combat (`1.25x`), bleeding (`1.12x`), towns & player outposts (`0.85x`), `Well-Rested` (`0.90x`), harsh edge biomes (`1.20x` outside towns/outposts), and `supply_cut` war attrition (`1.35x`, milder `1.15x` for Hivers).
  - Boosts first-aid, splinting, and leg/robot repair goal desire (`IGoalDesireFilter`) for bleeding fighters (`1.35x`) and player squad medics (`1.20x`, Close-Ranks cohesion).
  - Keeps wounded player animals (`Blood < 85`) resting in beds while in harsh biomes (`IBedRestFilter`).
- **Living/Conscious `Well-Rested` Guard & Captivity Events (`IHeldStateObserver`, `IHealthChangeObserver`)**:
  - Grants `Well-Rested` (`kmm.well_rested`, 12 h, `-10%` hunger drain) only when a player character leaves `HeldState.Bed` to `HeldState.None` while **alive and conscious** (`Dead: false, Incapacitated: false`).
  - Applies `Shock & Blood Loss` (`kmm.blood_shock`) below `25` blood (clears at `>= 50`) and publishes `player_imprisoned`, `player_escaped`, `prisoner_freed`, and `near_death` to `KmmEvents`.
- **Opt-In Harsh Systems (`KmmSettings`, both `false` by default)**:
  - `ExpeditionFatigue = false`: when enabled, tracks `0–100%` fatigue in `State.Fatigue` (building under heavy load `> 55%` capacity, harsh biomes, weather, or combat; recovering in beds `-30`, towns/outposts `-18`, or `Well-Rested` `-4`); `>= 75%` applies `Wasteland Exhaustion` (`kmm.exhausted`), `-12%` attack/block speed (`ICombatSpeedFilter`), `+20%` hunger drain (`INeedRateFilter`), and the `Fatigue` medical gauge.
  - `HarshWeatherHazards = false`: when enabled, evaluates `WeatherSystem.Protection` every 60 ticks (`DustStorm`, `Acid`, `Burning`, `Gas`, `Rain`, and midday `Scorching Sun` in arid biomes), chips flesh/stun in unshielded dust storms, applies combat speed (`0.92x`/`0.94x`) and hunger (`1.25x`/`1.15x`) penalties, and publishes climate readiness (`ClimateReadinessSnap`) plus `Exposure` medical gauge alerts.
- **Native HUD & Effects**: registers `Wasteland Exposure` (`kmm.wasteland_exposure`), `Well-Rested` (`kmm.well_rested`), `Shock & Blood Loss` (`kmm.blood_shock`), `Wasteland Exhaustion` (`kmm.exhausted`), and the `Exposure` and `Fatigue` medical gauges (`AddMedicalMeter`).
