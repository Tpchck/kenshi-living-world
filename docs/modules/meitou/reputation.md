---
name: reputation
kind: meitou feature
pillar: P3
status: Verified on Meitou v0.55.1 (w12_v0551_48h: exit=0, stderr=0 B, 0 faults; w12_v0551_reload: exit=0, 0 faults; w9_soak_72h: exit=0, 0 faults). Bounty/crime/amnesty/outpost-defense hooks verified in C# source; await player-driven session.
files:
  - meitou/KMM_Meitou/Features/Reputation/ReputationFeature.cs
  - meitou/KMM_Meitou/config/reputation.json
---
# Reputation (`kmm.reputation`)

Concept: docs/concept.md P3. Living-world memory of player deeds, faction standings, coalitions, wars, and diplomatic interactions.

Implements `KmmStateSystem<ReputationState>, ITickSystem, IModSaveData, IBountyPaymentObserver, ICrimeObserver, IRelationChangeObserver, IWarObserver, ICoalitionObserver, IBedFilter, ICarryObserver, IDialogueChoiceObserver, IFactionChangeObserver, IWorldReady, IStateHashed`.

## Chain & Mechanics
- **Bounty & Crime Standings**:
  - `IBountyPaymentObserver.BountyPaid`: tracks `TotalBountiesPaid` and `BountiesByFaction`; at `>= TrustedHunterBounties` (3, C# default) grants `Trusted Hunter` (`standing_trusted` event). Publishes `bounty_paid` when `Amount >= MinBountyRumor` (1000).
  - `ICrimeObserver.CrimeNoted` (witnessed/booked player crimes): tracks `CrimesByFaction`; at `>= NotoriousOutlawCrimes` (3) marks `Notorious Outlaw` (`standing_outlaw` event) unless `Trusted Hunter` overrides it.
  - Trade & repair integration: `EconomyFeature` and `GrimdarkCombatFeature` read `IsTrustedHunter` (`0.90x` purchase discount) and `IsNotoriousOutlaw` (`1.35x` buy / `0.50x` sell penalty at non-fence shops). `HuntersFeature` adds `+0.25` prey score to player squads when any Notorious Outlaw standing exists.
- **Bed Hospitality & Corpse Guard (`IBedFilter`, parallel pure read)**:
  - Blocks dead bodies (`Medical.Dead`) from being placed in beds (prevents pickup/putdown AI loops).
  - Refuses faction beds to `Notorious Outlaw` player characters; grants faction beds to `Trusted Hunter`; opens beds at public player outposts (`OutpostFeature.HasAnyPublicOutpost`) to friendly non-animal visitors.
- **Diplomacy, Captures, Watch Bribery & Amnesty**:
  - `IRelationChangeObserver.RelationChanged`: publishes `rel_hostile` (`<= -30`) and `rel_allied` (`>= 50`) shocks.
  - `IWarObserver` / `ICoalitionObserver`: detects new wars (`war_started`) and coalitions (`coalition_formed`).
  - `ICarryObserver`, `IDialogueChoiceObserver`, `IFactionChangeObserver`: publishes `target_captured`, `audience_held`, `unique_faction_shift` (each rate-limited to once per day), and `watch_bribed` on bribe/pacify/forgive dialogue choices.
  - `BrokerAmnestyCommand` (`Inputs`): lets an outlaw player in a town pay `4,000` cats to remove 1 crime strike from that town's faction, cools town heat via `watch_bribed`, refreshes standings, and responds via `DialogueSystem.Say`.
- **Outpost Defense Recognition (`Inputs`)**: reads `outpost_raid_repelled` from `KmmEvents` via `_evCursor`, initializes `State.LastDay` if unset, and logs `acted outpost_defense_reputation day=... attacker=... outpost=...`.
- **UI**: publishes `StandingRow[]` (`ReadStandings()`), `LiveTotalBountiesPaid`, and `LiveOutlawFactions` to `Chronicle` (`FAME` tab) and `kmm standing`.

## Reload & Hashing
`IWorldReady.Ready` resets `_evCursor`, daily counters, first-call flags, daily rate-limit stamps (`_lastCaptureDay`, `_lastAudienceDay`, `_lastFacDay`), rebuilds `_bountiesCache` and `_crimesCache` from `State`, and calls `RefreshStandings`. `IStateHashed.Hash` covers `TotalBountiesPaid`, `BountiesCount`, `LastDay`, `KnownWars`, `KnownCoalitions`, `BountiesByFaction`, and `CrimesByFaction`.

## Passive signs
Logs: `reputation first IBountyPaymentObserver|IRelationChangeObserver|IWarObserver|ICoalitionObserver|IBedFilter|ICarryObserver|IDialogueChoiceObserver|IFactionChangeObserver ok`, `reputation acted ...`, daily `reputation day <n>: bounties=... total=... (<cats> cats) rel_shocks=... wars=...`.
