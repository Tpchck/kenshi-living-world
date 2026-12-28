---
name: fates
kind: meitou feature
pillar: P3
status: Observed on Meitou v0.55.1 (`KMM_Meitou 1.0.0`, API 11): `w12_v0551_48h` (48 h, exit=0, stderr=0 B, 0 faults, 41/41 first calls ok: 53 factions, 69 heads, 312 world states claimed / 0 refused, 2 markets / 12 states claimed, `PopulationSystem.States.IsTrue` ok, records=3); `w12_v0551_reload` (`fromSave=True: 3 records`, persisted across reload); `w9_soak_72h` (records=3); gang transitions & market state claims observed on `v0.35.0` action runs
files: [meitou/KMM_Meitou/Features/Fates/FatesFeature.cs, meitou/KMM_Meitou/Features/Fates/FatesData.cs, meitou/KMM_Meitou/Features/Fates/Markets.cs, meitou/KMM_Meitou/config/fates.json]
replaces: GangFate, the aftermath part of Traces and Fates (docs/ideas/meitou-design.md)
---
# fates (P3)

When the head of an organised faction falls or is jailed, the organisation's fate plays out by its level (`gang`, `order`, `state`, `hive`, `horde`; ADR 0014, ADR 0015). Serves `final.md` rows A3, C4, B2, and C3.

## Chain per decision
| decision | engine lever (Meitou) | what the player sees |
|---|---|---|
| a head is down, jailed, freed, or respawned | data world state (`down`/`free`/`dead`) read via `PopulationSystem.States.IsTrue`, hourly or immediately when observers fire (`ICharacterDeathObserver`, `IHeldStateObserver`, API 11 `ICharacterSpawnObserver` filtered to `IsUnique` + `IsRespawn`) | `boss_down` event; heads already imprisoned before game start (`State.Before`, e.g. Yabuta Outlaws) do not trigger a fate |
| fate by level (`gang`/`order`: headless, starving, splinter, revived, joined, extinct, slaughtered; `state`: succession, regency, decline, fracture, broken; `hive`: captive, dead; `horde`: normal, thinned, swelling) | faction reserved `ModWorldState` claims (`AddWorldState` + `Set`/`Clear`, 312 states in `gang_fates.json`); squads, campaigns, and dialogue gated by stream `gang_fates` | gated squads stop or appear, raids wait for a successor, starving and split bands roam; `gang_fate` event |
| UI & console visibility | `FatesFeature.ReadFates()` publishes sorted `FactionFateRow(Faction, Level, State, DaysInState)` where `DaysInState = max(0, floor(day - rec.Since))` | Chronicle DOSSIER and `kmm fates` show active faction states and days elapsed |
| who holds a drug market (`turf.json`: 2 markets, 12 states) | `Markets.Step` sets `holds` / `fights` `ModWorldState` flags and stores takeovers in `FState.Holders`: holder keeps control until gone/starved/split (headless holds while others fight), then next standing gang takes over | rival crews, runners, and tolls in the Swamp / Flats Lagoon |

Fates record fall positions from observers (`world.Characters.Next[slot].Position`). Inputs use deterministic `Kmm.Roll`: live/dead platoon census (cached once per hour only when a roll runs), `townlessFood` (0.3) vs `neutralFood` (0.5), `neutralMoney` (0.5), enemies `0`.

## Reload Hygiene & Contracts
- `FatesSystem.Ready(world, fromSave)` resets `_lastDay`, `_lastHour`, `_censusHour`, `_census`, `_towns`, `_first`, `_hot`, and `_n`, re-applies `State.G` world states (`Apply`), and republishes `PublishFates` immediately on load.
- `Markets.Register` validates `turf.json` safely and deduplicates state claims; `Markets.Step` guards empty market keys/faction IDs and only calls `Set` when the state differs from `h.Value(world)`.
- Events (`KmmEvents`): `boss_down` (`A` faction index, `Text` `"chief"`, `"queen"`, or leader name), `gang_fate` (`A` faction index, `B` heir number, `Text` fate name).
- Save & hash (`FState` + `IStateHashed`): `G`, `Used`, `Where`, `Before`, `Fallen`, `Rolls`, `Holders`.
- Switch: `config/features.json` `"off": ["fates"]`; `config/fates.json` (`enabled`, `worldStates`).

## Signs (`logs/kmm_meitou.log`)
- Load: `fates data: 53 factions (gang 29, hive 2, horde 3, order 14, state 5), heads 69, world states claimed 312, refused 0`; `fates markets 2, states claimed 12`; `fates ready fromSave=...: N records`.
- First calls: `fates first PopulationSystem.States.IsTrue ok`, `first ModWorldState.Set ok|failed`, `first ICharacterSpawnObserver ok`.
- Acts: `fates acted world_state set|clear ...`, `fates fate <faction>: <fate>`, `fates acted market <name> passes from ... to ...`, `fates head respawned rec=... fid=...`.
- Daily: `fates day <n>: boss_down= fates= rolls= states_set= states_cleared= deaths_seen= captures_seen= heads_respawned= records=`.

## Unproven / Limits
- A world state set mid-session does not alter already-spawned nests or squads until zones reload or new spawns evaluate conditions.
- `fracture` and `decline` emit `gang_fate` events and inform rolls, while `broken` sets its dedicated world state.
