# Outpost (`kmm.outpost`)

Player outposts integrated as Living World nodes (`v6.0`).

- Observes `world.Buildings.Towns` (`PlayerTown`, excluding placed-town twins) and `ITownLifecycleObserver`.
- Publishes `outpost_founded` and `outpost_lost` to `KmmEvents`, consumed by `RumorsFeature` and `ChronicleFeature`.
- Exposes `OutpostFeature.NearestPublicOutpost(...)` so world systems can recognize open-to-public player settlements.
