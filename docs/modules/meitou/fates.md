---
name: fates
kind: meitou feature
pillar: P3
status: written, builds; not run in Meitou
files: [meitou/KMM_Meitou/Features/Fates/FatesFeature.cs, meitou/KMM_Meitou/Features/Fates/FatesData.cs, meitou/KMM_Meitou/config/fates.json]
replaces: GangFate, the aftermath part of Traces and Fates (docs/ideas/meitou-design.md)
---
# fates (P3)

When the head of an organised faction falls or is jailed, the organisation's fate plays out by its level (ADR 0014 gang profile,
ADR 0015 levels). This is the port of docs/modules/runtime/gangfate.md: the state machine is kept, its inputs and outputs are the
engine's. Serves final.md rows A3, C4 (one owner after the boss falls), B2 and C3 (survivors and marauders are real platoons).

## Chain per decision
| decision | engine lever (Meitou) | what the player sees |
|---|---|---|
| a head is down or free | the head's data world state (`down`/`free`/`dead`, NPC conditions on uniques) read through `PopulationSystem.States.IsTrue` (Factions/WorldStates.cs:84), hourly or at once after an observer hit; observers `ICharacterDeathObserver` (Bodies/CharacterDeath.cs) and `IHeldStateObserver` (Locks/HeldStateChange.cs:71) only note the place | none by itself; event `boss_down` |
| fate by level (gang/order: headless, starving, splinter, revived, joined, extinct, slaughtered; state: succession, regency, decline, fracture, broken; hive: captive, dead; horde: thinned, swelling) | the faction's reserved world states `AddWorldState` + `ModWorldState.Set/Clear` (ModContext.cs:1157, Factions/ModWorldStates.cs); the data's squads, campaigns and dialogue read them (stream gang_fates) | gated squads stop or appear, raids wait for a successor, starving and split bands roam; `gang_fate` event |
| aftermath where the head fell | `PopulationSystem.SpawnPlatoon` (Population/PopulationRoaming.cs:1665) of the data's own SQUAD_TEMPLATEs gated by that fate state (splinter band, starving poor-gear squad, rival squad on a slaughtered gang's land, host squad when joined, the heir's squad under `led`), at the nearest site to the fall, ring 300-1500 | a real persistent squad of survivors or marauders near the place |

Fates read their place from the observer (`world.Characters.Next[slot].Position`); with no place read the faction's first town is used.

## Kept, trimmed, dropped
Kept: kinds, roll weights, first/roll days of rules/gang_fates.json, restored when the head is free, vanished fates stay, revival
only while the faction holds a platoon or a town, heir fell, joined goes down with its host, fracture-holds rule, deterministic rolls
(`Kmm.Roll`). Dropped (audit A4): horde `raid_food`, conductor model writes (strength, wealth, `alive`), stock drain, `owns_leader`,
the Lua world-state scripts. Inputs rebuilt from the engine: strength = alive share of the faction's platoons (census once per
game hour, only when a roll needs it); food = townless 0.3 else 0.5, money 0.5, enemies 0 (config/fates.json; no model of them).

## Contracts
- Events (KmmEvents): `boss_down` (A faction index, Text "chief", "queen" or the leader's name), `gang_fate` (A faction, B heir number,
  Text the fate: headless, starving, splinter, revived, joined, extinct, slaughtered, restored, heir_fell, succession, regency, decline,
  fracture, broken, regent_fell, captive, dead, freed, thinned, swelling, normal).
- Save: JSON of `FState` in the mod's sidecar (records by faction id, successors used, last fall place, pending spawns, roll counters).
- Switch: config/features.json `off: ["fates"]`; config/fates.json `enabled`, `worldStates`, `aftermath`.
- Cost: load = one pass over world-state claims (about 300 `AddWorldState`) and the head map; per tick one integer compare; per game hour
  about 100 `IsTrue` reads; the template index (one pass over SQUAD_TEMPLATEs) is built at the first aftermath spawn; a platoon census
  only when a roll is due.

## Passive signs (log kmm_meitou.log and the game log)
- At load: `fates data: 53 factions (...), heads N, world states claimed N, refused 0`; `fates ready fromSave=... records, pending`.
- First calls: `fates first PopulationSystem.States.IsTrue ok`, `first ModWorldState.Set ok|failed`, `first PopulationSystem.SpawnPlatoon ok|failed: -1 for <template>`.
- Acts: `fates acted world_state set <faction> <key>=<bool>` / `clear`, `fates acted spawn_platoon <faction> <key> template <id> -> platoon <n>`; decisions `fates fate <faction>: <fate>`.
- Daily: `fates day <n>: boss_down= fates= rolls= states_set= states_cleared= spawned= spawn_failed= no_site= deaths_seen= captures_seen= records= pending=`.
- Save/engine: the faction's reserved states appear in the world states of the save ("meitou world states"); spawned platoons carry `ModSpawned`.

## Unproven (not run in Meitou)
- Whether every head record resolves in `world.Uniques` and whether the data `down` states answer through `IsTrue` as the Lua scripts' conditions did.
- A state set mid-session does not change squads, nests or campaigns already made (modding.md); the aftermath spawn waits `spawnDelayHours` (2) for the population refresh, then relies on the template's `world state` gate seeing the value.
- Template match for `led` is by the heir's name against the template's leader record name.
- Fracture, decline and hive death have no engine action of their own yet: only the event and, for `broken`, the state (Next: director reads `gang_fate`; an engine lever for a splinter faction waking is not chosen).
- A head already down at world start counts as a fall on the first hour.
