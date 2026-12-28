---
name: outpost
kind: meitou feature
pillar: P1
status: Verified on Meitou v0.55.1 (w12_v0551_48h: exit=0, stderr=0 B, 0 faults, first ITownLifecycleObserver.TownLoaded & ITownSwitchObserver.TownSwitched ok; w12_v0551_reload: exit=0, 0 faults; w9_reload: TownLoaded ok). Live player-founded outpost caravan routing awaits playtest.
files:
  - meitou/KMM_Meitou/Features/Outpost/OutpostFeature.cs
---
# Outpost (`kmm.outpost`)

Concept: docs/concept.md P1, P5. Player outposts integrated as first-class Living World nodes.

Implements `KmmStateSystem<State>, ITickSystem, ITownLifecycleObserver, ITownBuildingObserver, ITownSwitchObserver, IRaidObserver, IWorldReady, IModSaveData, IStateHashed`.

## Chain & Integration
- **Outpost Roster & Tier Tracking (`SlowWorld`, hourly)**: scans `world.Buildings.Towns` (excluding `Twin` towns) owned by the player faction and counts complete structures in `world.Buildings.All`. Assigns tier `0` (`CAMP`), `1` (`HAMLET`, `>= 6` buildings), or `2` (`STRONGHOLD`, `>= 15` buildings).
- **Lifecycle Events**: publishes `outpost_founded`, `outpost_public` (when opened to public), `outpost_tier` (on tier growth), and `outpost_lost` (when removed) to `KmmEvents`, consumed by `Rumors` and `Chronicle`.
- **Outpost Raids (`IRaidObserver.RaidEnded`)**: detects raids on player outposts (`Town.PlayerTown >= 0` or player-owned site), increments `DefendedCount` when repelled, and publishes `outpost_raid_repelled` or `outpost_raid_lost` (with `"<Town> vs <Attacker>"`) to `KmmEvents` for `Chronicle`, `Reputation`, and `Warband`.
- **World Town Overrides & Ruins**: `ITownSwitchObserver.TownSwitched` publishes `town_override` (`site`, `homeless.Count`, target override name); `ITownBuildingObserver.BuildingRuinChanged` publishes `building_ruined` (rate-limited to once per game day), driving `Economy` shock and `Rumors` chatter.
- **Snapshot for Caravans, Hospitality & UI**: publishes `OutpostSnapshot(Name, Tier, Buildings, IsPublic, DefendedCount, X, Z, TierNum)` via `OutpostFeature.ReadRoster()` and `HasAnyPublicOutpost`.
  - `DirectorTraffic` uses `X`, `Z`, `IsPublic`, and `TierNum` to detour non-hostile caravans within `45000` units to public player Hamlets (`25%` chance) or Strongholds (`40%` chance) hauling `food` (`acted outpost_caravan`), in addition to `TraderTown` fallback.
  - `Reputation` (`IBedFilter`) uses `HasAnyPublicOutpost` to allow friendly non-animal visitors into outpost beds.
  - `Chronicle` and `kmm outposts` display the live outpost roster and defense counts.

## Reload & Hashing
`IWorldReady.Ready` resets `_lastCheck`, `_lastRuinDay`, first-call flags, and immediately rebuilds `OutpostSnapshot[]` from `world.Buildings.Towns`. `IStateHashed.Hash` hashes `State.Known` (`Number`, `Name`, `WasPublic`, `FoundedDay`, `Tier`, `DefendedCount`).

## Passive signs
Logs: `outpost first ITownLifecycleObserver.TownLoaded|ITownSwitchObserver.TownSwitched|ITownBuildingObserver.BuildingRuinChanged|IRaidObserver player outpost raid ok`, `outpost acted Outpost founded|opened to public|grew|lost ...`.
