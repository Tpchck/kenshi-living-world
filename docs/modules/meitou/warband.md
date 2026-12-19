# Warband (`kmm.warband`)

Config: `meitou/KMM_Meitou/config/warband.json`.
Hooks: `ICombatEngageFilter`, `IStateHashed`.

## Mechanics
- Hourly strength census: measures the player warband's real combat power (`65%` squad average + `35%` strongest fighter across MeleeAttack, MeleeDefence, Toughness).
- Fear of strength (`ICombatEngageFilter`): when player power reaches `>= 40` and a cowardly bandit (`FundamentalType.Bandit`, `RunAwayRatioOfSquadSize > 0`, not in a campaign or active combat) considers an unprovoked attack on a player fighter with `>= 25` higher combat skill, the weakling backs off instead of suicidally charging veterans. Never blocks player attack orders (`Picked`) or self-defence (`Defensive`).
- Renown milestones: crossing power tiers `40` / `60` / `80` publishes `"warband_renown"` (`veterans`, `warband`, `legend`) to `RumorsFeature`.
