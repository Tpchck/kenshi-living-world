# GrimdarkCombat (`kmm.grimdark`)

Config: `meitou/KMM_Meitou/config/grimdark.json`.
Hooks: `ICombatHitFilter`, `IArmourFilter`, `IBlowReactionFilter`, `ICombatHitObserver`, `IExperienceFilter`, `IWorldReady`, `IStateHashed`.

## Mechanics
- Power armour ballistics (`IArmourFilter`): pieces matching `powerArmourRx` enforce a grimdark protection floor (`cut >= 0.86`, `blunt >= 0.72`, `cut-into-stun >= 0.82`), turning weak bandit blows aside while leaving anti-armour and relic weapons dangerous.
- Power armour anti-stagger (`IBlowReactionFilter`): cancels light staggers below `1.2x` threshold and downgrades heavy staggers below `1.6x` threshold when ceramite deflects a blow.
- Projectile lethality (`ICombatHitFilter`): boosts projectile bleeding (`1.25x`) and adds shock stun (`8%` of pierce) so unarmored targets drop fast under gunfire.
- Battlefield armour wear (`ICombatHitObserver` + `IArmourFilter`): heavy absorbed hits accumulate wear up to `35%` defence loss; recovers automatically each day (`-22%` in towns, `-8%` in the field). Lock-free fast path when no characters have worn armour.
- Anti-cheese progression (`IExperienceFilter`): curbs training dummies (`0.65x`) and high-level stealth/thievery/assassination grinding (`0.75x` at 40+, `0.55x` at 65+), while rewarding combat/injury survival under bleeding (`1.15x`).
