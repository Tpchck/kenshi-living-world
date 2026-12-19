# Reputation (`kmm.reputation`)

Config: `meitou/KMM_Meitou/config/reputation.json`.
Hooks: `IBountyPaymentObserver`, `IRelationChangeObserver`, `IWarObserver`, `IStateHashed`.

## Mechanics
- Bounty fame and Town Heat relief (`IBountyPaymentObserver`): turning in bounties (`>= 1000` cats) publishes `"bounty_paid"` to `KmmEvents`, spreading bar rumors via `RumorsFeature` and cooling `Town Heat` (`-0.35`) in that town via `EconomyFeature`.
- Diplomatic shocks (`IRelationChangeObserver`): crossing hostile (`<= -30`) or allied (`>= 50`) thresholds with any real faction broadcasts `"rel_hostile"` / `"rel_allied"` to `RumorsFeature`.
- War mobilization (`IWarObserver`): observes `world.Players.Wars.All`; new wars publish `"war_started"`, triggering arms stock drain (`-0.20` weapons/armour) in warring factions' towns (`EconomyFeature`) and war rumors in bars (`RumorsFeature`).
