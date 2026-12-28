---
name: warband
kind: meitou feature
pillar: P4
status: Verified on Meitou v0.55.1 (w12_v0551_48h: exit=0, stderr=0 B, 0 faults, day 1 power=2.3 peak=2.3 tier=0, day 2 power=0.0 peak=2.3 tier=0; w12_v0551_reload: exit=0, 0 faults; w9_soak_72h: day 1-3 power=1.0 peak=1.0 tier=0 deterred=0).
files:
  - meitou/KMM_Meitou/Features/Warband/WarbandFeature.cs
  - meitou/KMM_Meitou/config/warband.json
---
# Warband (`kmm.warband`)

Concept: docs/concept.md P4. Player warband as a living actor of the world: strength census, renown milestones, banner combat bonus, and weak-bandit deterrence.

Implements `KmmStateSystem<WarbandState>, ITickSystem, IModSaveData, ICombatEngageFilter, ICombatSpeedFilter, IRecruitObserver, IWorldReady, IStateHashed`.

## Chain & Mechanics
- **Hourly Strength Census (`Inputs`)**: scores each living non-animal player-faction member by `(MeleeAttack + MeleeDefence + Toughness) / 3` and blends `(mean * 0.65) + (top * 0.35)` so both squad depth and standout champions count. Assigns individual rank titles (`Recruit` `<20`, `Fighter` `20+`, `Veteran` `40+`, `Champion` `60+`, `Legend` `80+`) via `WarbandFeature.TryGetRank`.
- **Renown Tiers & Outpost Defense Renown**: tracks `PeakPower` and `RenownTier` (`1: veterans >= 40`, `2: warband >= 60`, `3: legend >= 80` in `config/warband.json`), publishing `warband_renown` to `KmmEvents` (`Rumors`, `Chronicle`). Consumes `outpost_raid_repelled` from `KmmEvents` (`_evCursor`) to raise `State.PeakPower` by `+2.0` (capped at `120.0`, logged as `acted outpost_defense_renown`).
- **Warband Renown Banner (`ICombatSpeedFilter`)**: once `State.RenownTier >= 2`, living members of player squads with `>= 3` living members receive the `kmm.warband_banner` (`"Warband Renown"`) status effect (`2.0` h refresh) and `+5%` (`1.05x`, finite-guarded) attack and block speed.
- **Bandit Deterrence (`ICombatEngageFilter`, parallel pure read)**: when `FearEnabled` is true and `_playerPower >= FearMinPlayerPower` (40.0), cowardly (`RunAwayRatioOfSquadSize > 0`), non-campaign `FundamentalType.Bandit` NPCs with `tgtSkill - attSkill >= FearSkillGap` (25.0) hesitate instead of initiating unprovoked attacks on player warband members. Fearless, military, police, and campaign raiders never back down.
- **Recruitment Tracking (`IRecruitObserver`)**: publishes `recruit_joined` / `recruit_left` to `KmmEvents` and resets `State.LastHour` to trigger an immediate census refresh.
- **UI**: exposes `LivePower`, `LiveTier`, and `TryGetRank` to `Chronicle` (`WARBAND` header, character panel tooltips, `ARM` status tooltip) and `kmm status`.

## Reload & Hashing
`IWorldReady.Ready` resets `_deterred`, `_evCursor`, first-call flags, clears member ranks/banner holders, and restores `_playerPower = State.PeakPower`, `LivePower`, and `LiveTier` from saved state. `IStateHashed.Hash` covers `RenownTier` and `PeakPower`.

## Passive signs
Logs: `warband first ICombatEngageFilter deter ok|Warband Renown speed bonus ok|IRecruitObserver ok`, `warband acted renown tier=...|outpost_defense_renown ...`, daily `warband day <n>: power=... peak=... tier=... deterred=...`.
