---
name: hunters
kind: meitou feature
pillar: P2
status: Observed on v0.35.0 (20261219_001022_v35_A, shipped config, 48 h: 5 hunts, 3 contracts; 20261219_004056_ten_days, 240 h: 37 hunts, 81 contracts)
files:
  - meitou/KMM_Meitou/Features/Hunters/HuntersFeature.cs
  - meitou/KMM_Meitou/config/hunters.json
replaces: Predators (ambush core), Herds' pack after prey
---
# hunters

Gap: off screen Meitou settles the meetings of hostile squads that happen to pass each other; nobody goes after the weak.

## Chain
- Once per game hour every squad outside the walls is weighed by what shows: the worst wound, how few they are, the load per man, the purse;
  far away only numbers and purse are known. One rule for all, the player's squads included. A squad over `prey_min_score` is prey.
- The nearest free band (three men or more by its template, no trader, more men than the prey) whose faction is hostile to the prey, within `hunt_reach` (12000 since 18.12; 6000 left 516 of 536 prey without a hunter in safe_A),
  goes after it. Out of the world: `HoldPlatoon` + `SendPlatoon` to the prey, each hour to where it is now; the off-screen fight settles it.
  In the world, both loaded: `StartContract` with the package "Assault target squad" (2957-gamedata.base).
- The hold ends after `hunt_hours`, or when the prey is gone. The band is marked in `Platoon.ModTags["<mod>.hunt"]`; a mark found after a load is released.
- Nothing is spawned: who hunts in a region is who lives there (director's landless, the engine's wild squads, patrols at war).

## Signs
`hunters acted hunt|contract platoon ... after ...`; `hunters day n: prey prey_player sent contracts no_hunter done failed live`.
