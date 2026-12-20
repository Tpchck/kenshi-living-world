# Warband (`kmm.warband`)

Player warband as a living geopolitical actor (`config/warband.json`).

- Implements `ICombatEngageFilter`, `IRecruitObserver`, `IWorldReady`, `IModSaveData`, and `IStateHashed`.
- Runs an hourly combat-power census blending mean squad skill (`0.65`) and top champion (`0.35`), publishing renown tier milestones (`veterans` / `warband` / `legend`) to `Rumors` and `Chronicle`, and exposing live `LivePower` / `LiveTier` to the Vulkan `WORLD CHRONICLE` HUD.
- Deters weak cowardly bandit factions from suicidally initiating attacks on strong player warbands (`ICombatEngageFilter`), while fearless, military, police, and active campaign squads never back down.
- Tracks companion recruitment and departure (`IRecruitObserver`) immediately in `Chronicle` (`recruit_joined` / `recruit_left`) and refreshes warband strength.
