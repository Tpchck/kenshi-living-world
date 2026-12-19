---
name: fates
kind: meitou feature
pillar: P3
status: Observed on v0.35.0 (20261219_011636_act7, test days of data/gang_fates.json): the chief of the Dust Bandits killed -> headless -> joined, two world states set, NPCs talk of it; 20261219_045445_ports1: headless -> splinter -> revived with a new chief; the drug markets only claimed their states; on the shipped days not seen
files: [meitou/KMM_Meitou/Features/Fates/FatesFeature.cs, meitou/KMM_Meitou/Features/Fates/FatesData.cs, meitou/KMM_Meitou/config/fates.json]
replaces: GangFate, the aftermath part of Traces and Fates (docs/ideas/meitou-design.md)
---
# fates (P3)

When the head of an organised faction falls or is jailed, the organisation's fate plays out by its level (ADR 0014 gang profile,
ADR 0015 levels). This is the port of the old GangFate module: the state machine is kept, its inputs and outputs are the
engine's. Serves final.md rows A3, C4 (one owner after the boss falls), B2 and C3 (survivors and marauders are real platoons).

## Chain per decision
| decision | engine lever (Meitou) | what the player sees |
|---|---|---|
| a head is down or free | the head's data world state (`down`/`free`/`dead`, NPC conditions on uniques) read through `PopulationSystem.States.IsTrue` (Factions/WorldStates.cs:84), hourly or at once after an observer hit; observers `ICharacterDeathObserver` (Bodies/CharacterDeath.cs) and `IHeldStateObserver` (Locks/HeldStateChange.cs:71) only note the place | none by itself; event `boss_down` |
| fate by level (gang/order: headless, starving, splinter, revived, joined, extinct, slaughtered; state: succession, regency, decline, fracture, broken; hive: captive, dead; horde: thinned, swelling) | the faction's reserved world states `AddWorldState` + `ModWorldState.Set/Clear` (ModContext.cs:1157, Factions/ModWorldStates.cs); the data's squads, campaigns and dialogue read them (stream gang_fates) | gated squads stop or appear, raids wait for a successor, starving and split bands roam; `gang_fate` event |
| people of the fate | none of ours: the squads the data gates by that state (splinter bands, the starving, the heir's men) stand in the regions' `homeless spawns` | the wilds of the gang's land fill with them |
| who holds a drug market (Shark, Flats Lagoon; turf.json) | the stream's states "holds" and "fights for" of each gang about it (`Markets.cs`): the holder of the data keeps it until its boss falls; headless, the others fight for it; gone, starved or split, the next gang in line that stands takes it for good | other crews, runners and tolls on the swamp's ground |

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
- Save: JSON of `FState` in the mod's sidecar (records by faction id, successors used, last fall place, roll counters).
- Switch: config/features.json `off: ["fates"]`; config/fates.json `enabled`, `worldStates`.
- Cost: load = one pass over world-state claims (about 300 `AddWorldState`) and the head map; per tick one integer compare; per game hour
  about 100 `IsTrue` reads; a platoon census
  only when a roll is due.

## Passive signs (log kmm_meitou.log and the game log)
- At load: `fates data: 53 factions (...), heads N, world states claimed N, refused 0`; `fates ready fromSave=... records`.
- First calls: `fates first PopulationSystem.States.IsTrue ok`, `first ModWorldState.Set ok|failed`.
- Acts: `fates acted world_state set <faction> <key>=<bool>` / `clear`; decisions `fates fate <faction>: <fate>`.
- Daily: `fates day <n>: boss_down= fates= rolls= states_set= states_cleared= deaths_seen= captures_seen= records=`.
- Save/engine: the faction's reserved states appear in the world states of the save ("meitou world states").

## Unproven (not run in Meitou)
- Whether every head record resolves in `world.Uniques` and whether the data `down` states answer through `IsTrue` as the Lua scripts' conditions did.
- A state set mid-session does not change squads, nests or campaigns already made (modding.md).
- Fracture, decline and hive death have no engine action of their own yet: only the event and, for `broken`, the state (Next: director reads `gang_fate`; an engine lever for a splinter faction waking is not chosen).
- A head already down at world start counts as a fall on the first hour.
