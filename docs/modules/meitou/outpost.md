# Outpost (`kmm.outpost`)

Player outposts integrated as first-class Living World nodes.

- Implements `ITownLifecycleObserver`, `ITownBuildingObserver`, `ITownSwitchObserver`, `IWorldReady`, `IModSaveData`, and `IStateHashed`.
- Tracks player-built outposts (`world.Buildings.Towns` excluding twins, `world.Buildings.All` completed structures) and publishes `outpost_founded`, `outpost_public`, `outpost_tier` (`CAMP` / `HAMLET` at 6+ buildings / `STRONGHOLD` at 15+ buildings), and `outpost_lost` to `KmmEvents`.
- Publishes `building_ruined` (rate-limited) and `town_override` (Reactive World / Kaizo / KMM town version switches) into `KmmEvents`, triggering market shock in `Economy`, bar gossip in `Rumors`, and entries in `Chronicle`.
- Exposes live `OutpostSnapshot[]` roster and `HasAnyPublicOutpost` for `Chronicle`, `Reputation` (`IBedFilter` visitor hospitality), and `DirectorTraffic` (friendly caravans routed directly to open-to-public player outposts).
