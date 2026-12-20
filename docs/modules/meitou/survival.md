# Survival (`kmm.survival`)

Morale routing, harsh-biome expedition pressure, supply-line starvation, and medical/rest realism (`config/survival.json`).

- Implements `ITickSystem`, `INeedRateFilter`, `IHeldStateObserver`, `IHealthChangeObserver`, `IChooserOwner` + `IGoalDesireFilter`, `IWorldReady`, `IModSaveData`, and `IStateHashed`.
- Breaks squads below their faction's `RunAwayRatioOfSquadSize` (`FleeRequest` + retreat package); Holy Nation squads hold the line at `0.55x` ratio (fanatic discipline).
- Modulates hunger drain (`INeedRateFilter`): combat (`1.25x`), bleeding (`1.12x`), towns & player outposts (`0.85x`), `Well-Rested` (`0.90x`), harsh edge biomes (`1.20x` outside towns/outposts), and `supply_cut` war attrition (`1.35x`, milder `1.15x` for Hivers).
- Boosts first-aid/splint/repair goal desire (`IGoalDesireFilter`) for bleeding fighters (`1.35x`) and player squad medics (`1.20x`, Close-Ranks cohesion).
- Registers native Meitou StatusEffects: `Wasteland Exposure` (`kmm.wasteland_exposure`), `Well-Rested` (`kmm.well_rested`, 12 h after bed rest), and `Shock & Blood Loss` (`kmm.blood_shock`, blood < 25, clears >= 50).
- Publishes `player_imprisoned`, `player_escaped`, `prisoner_freed`, and `near_death` to `KmmEvents`.
