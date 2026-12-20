# Grimdark Combat (`kmm.grimdark`)

Grimdark combat realism, power-armour ballistics, tactical targeting, and battlefield wear (`config/grimdark.json`).

- Implements `IArmourFilter` (ceramite/power-armour deflection floors + unconditional defence clamp), `IBlowReactionFilter` (power-armour anti-stagger), `ICombatHitFilter` (lethal projectile bleeding & shock), `ICombatHitObserver` (battlefield wear + harsh-biome `+25%` corrosion), `IExperienceFilter` (anti-cheese dummy/stealth curve + wounded grit), `ITargetScoreFilter` (press staggered/bleeding foes, turret focus on elites, Shek honour targeting), `ICombatSpeedFilter` (`1.15x` projectile velocity, `0.90x` severe bleeding fatigue), `IPartMaxFilter` (veteran Toughness `+10%/+18%` vitality vs `ReallyHungry` `-10%` fragility), `IEquipObserver`, `IWorldReady`, `IModSaveData`, and `IStateHashed`.
- Registers native Meitou StatusEffects: `Battle-Worn Armour` (`kmm.battle_worn_armour`, Bad) and `Ceramite Plate` (`kmm.ceramite_plate`, Good).
- Daily armour wear recovery runs at field rate outside towns, town rate in settlements, and `1.25x` workshop rate inside player-built outposts.
