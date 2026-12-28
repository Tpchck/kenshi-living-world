---
name: hunters
kind: meitou feature
pillar: P2
status: Verified on Meitou v0.55.1 (w12_v0551_48h: exit=0, stderr=0 B, 0 faults; day 1 sent=1 contracts=0 no_hunter=29 range=29 live=1; day 2 prey=80 prey_player=2 contracts=6 done=5 failed=0 no_hunter=74 (hostile=0 size=0 range=74) live=2; w9_soak_72h: 5 hunts, 5 contracts; w12_v0551_reload: exit=0, 0 faults).
files:
  - meitou/KMM_Meitou/Features/Hunters/HuntersFeature.cs
  - meitou/KMM_Meitou/config/hunters.json
replaces: Predators (ambush core), Herds' pack after prey
---
# hunters

Concept: docs/concept.md P2.
Gap: off screen Meitou settles meetings of hostile squads that happen to pass each other; nobody goes after the weak.

Implements `KmmStateSystem<HuntersState>, ITickSystem, IModSaveData, IWorldReady, IStateHashed`.

## Chain (decision -> lever -> what the player sees)
- **Prey census (hourly)**: every non-town, non-wild, non-wildlife squad outside town walls (`TownAt < 0`) is scored by `wounded` (1.5, worst member health), `alone` (1.0 / men), `load` (1.0, `kg / men / load_ref_kg` 60), and `money` (0.5, `Money / money_ref` 20000); unloaded platoons are scored by `alone` and `money` only. If the player is a Notorious Outlaw (`ReputationFeature.ReadStandings()` has `!IsGood`), player prey score gains `+0.25` (capped at `1.0`). Squads >= `prey_min_score` (0.45) are prey.
- **Hunter selection & busy-band exclusion**: up to `max_hunts_per_hour` (4) hunts start per hour. Candidate hunters are free bands (`FactionTemplates.Band`, non-pinned, non-campaign, alive, non-imprisoned, non-captive, non-held, non-player, not already hunting) that have no active `Ai.Contract` (`Squad?.Ai?.Contract is null`), are hostile to the prey, have strictly more members (`Size > prey.Men`), and lie within `hunt_reach` (`15000` in `config/hunters.json`).
- **Execution**:
  - Loaded hunter + loaded prey: sets `ContestedSneak = true` on hunter members and enqueues `StartContract` (`2957-gamedata.base`, `contract_hours` 6, `AnyRange = true`).
  - Unloaded hunter: `HoldPlatoon(world, id, modId, true)`, tags `Platoon.ModTags["<mod>.hunt"] = "1"`, sets `ContestedSneak`, and steers via `SendPlatoon` each hour for `hunt_hours` (10) until prey dies or time expires.
- **No-hunter breakdown**: unmatched prey increments `no_hunter` and classifies the reason as `hostile` (no hostile band), `size` (none larger than prey), or `range` (none within `hunt_reach`).
- **UI, 3D Tags & Events**: publishes `KmmEvents` `"hunter_dispatched"` when prey is player-faction; exposes `HuntLine[]` (`ReadLines()`) and `HuntDossierRow[]` (`ReadDossier()`) to `Chronicle` (`DOSSIER` / map) and `kmm threats`; publishes `"STALKING HUNTER"` orange 3D overhead tags via `KmmNameTags.PublishHunters` on loaded hunter leaders stalking the player.

## Reload & Hashing
`IWorldReady.Ready` clears `_hunts`, daily counters, `_first`, lines, dossier, and hunter 3D tags. On the first hour after load, any platoon still carrying `<mod>.hunt` is released (`ContestedSneak = false`, `HoldPlatoon(..., false)`, tag removed). `IStateHashed.Hash` hashes `0` (active hunts are transient/platoon-tagged).

## Passive signs
Logs: `hunters first SendPlatoon|ContestedSneak|StartContract ok`, `hunters acted hunt|contract platoon ... after ... score ... player=... dist ...`, daily `hunters day <n>: prey=... prey_player=... sent=... contracts=... no_hunter=... (hostile=... size=... range=...) done=... failed=... live=...`.
