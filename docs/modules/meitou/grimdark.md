---
name: grimdark
kind: meitou feature
pillar: P2, P4
status: Verified on Meitou v0.55.1 (`w12_v0551_48h`, 48 h: `proj_boosted=66`, `wear_hits=2689` on day 3; `IPartMaxFilter`, `IExperienceFilter`, `ITargetScoreFilter`, `ICombatSpeedFilter`, `ICombatHitFilter`, per-item `ArmourDurability`, `bloodied_edge`, `scrap armour`, `BattleDebriefs` logged; `0` faults + `w12_v0551_reload` `0` faults). Also verified in 72 h soak (`w9_soak_72h`, v0.53.0: `proj_boosted=31`, `wear_hits=1487`).
switch: meitou/KMM_Meitou/config/features.json "off": ["grimdark"]
files:
  - meitou/KMM_Meitou/Features/Grimdark/GrimdarkCombatFeature.cs
  - meitou/KMM_Meitou/Core/ArmourDurability.cs
  - meitou/KMM_Meitou/config/grimdark.json
---
# Grimdark Combat (`kmm.grimdark`)

Grimdark combat realism, ceramite/power-armour ballistics, tactical targeting, battlefield wear, and skirmish debriefs (`config/grimdark.json`).

- **Interfaces (`GrimdarkCombatSystem`)**: `ITickSystem`, `IModSaveData`, `ICombatHitFilter`, `IArmourFilter`, `IBlowReactionFilter`, `ICombatHitObserver`, `IKnockoutObserver`, `IExperienceFilter`, `ITargetScoreFilter`, `ICombatSpeedFilter`, `IPartMaxFilter`, `IEquipObserver`, `ICharacterSpawnObserver`, `IWorldReady`, and `IStateHashed`.
- **Ballistics & Hit Validation (`ICombatHitFilter`)**:
  - Boosts projectile bleed (`1.25x`) and adds pierce stun (`+0.08 * Pierce`).
  - Applies `Iron Will` (`+12%` melee when `SanitySystem` is active) and symmetrical `Bloodied Edge` last stand (`+10%` melee when non-animal attacker is alive with `5 < Blood < 42` and not Shattered Mind); bloodied victims (`Blood < 42`) take `+10%` stun, and `Scrap` armour (`cond < 20%`) adds `+20%` bleed and `+15%` stun.
  - Negative-field validator safety fix: `HitLanding` only mutates and writes back `PendingHit.Packet` when fields actually changed and all resulting values (`Cut`, `Blunt`, `Pierce`, `BleedMultiplier`, `Stun`) are finite, keeping projectile lethality and wear stable across 48 h (`w12_v0551_48h`: `proj_boosted=66`, `wear_hits=2689`) and 72 h (`w9_soak_72h`: `proj_boosted=31`, `wear_hits=1487`) soaks.
- **Ceramite Deflection & Armour Durability (`IArmourFilter`, `IBlowReactionFilter`, `IEquipObserver`, `ICharacterSpawnObserver`)**:
  - Power Armour regex floor (`minCut=0.86`, `minBlunt=0.72`, `minCutIntoStun=0.82`) with unconditional defence clamp (`Cut <= 0.9`, `Blunt <= 0.8`, `Pierce >= 0`, `CutIntoStun <= 1`), anti-stagger (`Light->None` below `1.2x` threshold, `Heavy->Light` below `1.6x` threshold), and optional metallic deflection glow (`CeramiteFlash`).
  - Per-item `ArmourDurability` (`KMM_Dur` item tag, `0–100%`, `Pristine`/`Scarred`/`Battered`/`Ruptured`/`Scrap`, defence multiplier `1.00` down to `0.55`) when `ItemArmourDurability` is enabled, including faction-seeded NPC spawn wear (bandits `25–58%`, major factions `84–100%`, uniques `92–100%`), plus legacy per-character wear fallback when disabled.
  - Daily maintenance restores player armour (`+5` field / `+15` town / `+25` outpost per day in per-item mode; `WearRecoverFieldPerDay` / `WearRecoverTownPerDay` / `1.25x` outpost in legacy mode).
- **Standing- & Outpost-Aware Squad Repair (`HandleSquadRepair`, `HandleFieldPatches`)**:
  - Field patching restores `+25%` up to `75%` in the field (4 h cooldown) or full `100%` in towns/outposts.
  - Squad repair (`RepairSquadArmourCommand`) restores all damaged equipped armour within `1600m` to `100%` from a base quote of `max(300, missing * 16)` cats: **free** inside a player-built public `Hamlet` (6+ buildings) or `Stronghold` (15+ buildings), **`-50%`** (min 100 cats) in a private camp/outpost, **`-25%`** with `Trusted Hunter` standing, and **`+25%`** with `Notorious Outlaw` standing.
- **Battle Debriefs (`ICombatHitObserver`, `IKnockoutObserver`)**:
  - When `BattleDebriefs` is enabled, tracks player skirmishes (flushed after `0.35` game hours of quiet, min `120` total damage) with `Location` (town/outpost + biome `Region` via `BiomeGroupAt`), primary enemy faction (determined by hit-count plurality across `_battleFacHits`), damage dealt/taken, hits landed/taken, wear events, and KOs inflicted/suffered; publishes `BattleReportRow` (latest 5) to `Chronicle` `DOSSIER` and `battle_summary` to `KmmEvents`.
- **Combat Curves (`IExperienceFilter`, `ITargetScoreFilter`, `ICombatSpeedFilter`, `IPartMaxFilter`)**:
  - Anti-cheese XP: training dummy `0.65x`, stealth/assassination/thievery `0.75x` (`lvl >= 40`) / `0.55x` (`lvl >= 65`), wounded combat/injury grit `1.15x`.
  - Tactical targeting (`1.18x` vs staggered, `1.15x` vs bleeding, Shek `1.15x` vs MA >= 50, turrets `1.20x` vs elites), `1.15x` projectile velocity, `0.90x` attack/block speed under heavy bleeding (`> 0.25`), and Toughness vitality (`+10%` at `>= 60`, `+18%` at `>= 85`, `-10%` when `ReallyHungry`).
- **Native HUD & Effects**: registers `Battle-Worn Armour` (`kmm.battle_worn_armour`, Bad), `Ceramite Plate` (`kmm.ceramite_plate`, Good), and the `Armour` medical gauge (`AddMedicalMeter`).
