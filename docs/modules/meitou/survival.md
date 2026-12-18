---
name: survival
kind: meitou feature
pillar: P2
status: written, builds; not run in a headless world
switch: "meitou/KMM_Meitou/config/features.json off [\"survival\"]; tunables meitou/KMM_Meitou/config/survival.json"
files:
  - "meitou/KMM_Meitou/Features/Survival/SurvivalFeature.cs"
  - "meitou/KMM_Meitou/config/survival.json"
replaces: "KMM_Self (flee by data, shelter, KO window); design row docs/ideas/meitou-design.md 'survival'; final.md B3"
last_verified: 2026-12-18
---
# survival (Meitou feature)

## Chain (ADR 0017)
- Decision: a loaded NPC squad in a fight whose standing share of its size falls under its faction's `run away ratio of squad size`
  (FCS: "if we have less than X of our men we flee"; the build's behavior stream raises the ratios per faction) is routed.
  Lever: `AiMind.FleeRequest = FleeAsk.Enemies` on each standing member; Meitou's `FleeSystem.StartRequestedFlights` runs the flight
  (src/Meitou.Simulation/Aggro/FleeSystem.cs:152-154, FleeAsk at Ai/Blackboard.cs:1079-1093, property :1660). Player sees: a gang
  turns and runs from the fight when it lost men. Why own code: the original never reads the ratio (perception.md:237-262) and
  Meitou's `SquadBreak` is off by default (FleeSystem.cs:14-17), so the data had no effect (audit A4).
- Decision: the routed squad falls back. Lever: `StartContract(squadId, "RETREAT_AND_REFRESH", hours)` deferred to the next tick
  (AiSystem.cs:52; package class Retreat: starts when not intact, ends when intact, mission town = home town, ai.md "Package classes").
  Player sees: survivors walk home instead of wandering on. Not done with `Blackboard.MissionTown` (honoured by a retreat start: Unknown).
- Decision: the knocked-out lie a while. Lever: `IKnockoutObserver` (Bodies/Knockout.cs:15) notes the KO and the winner
  (`CharacterCold.DefeatedBy`, CharacterTable.cs:1555); next serial step `MedicalState.KnockOut(seconds)` (Bodies/MedicalState.Hits.cs:480, keeps the
  longer timer). One value for every NPC, whoever struck: `ko_hold_s` (180).

## Never driven
Squads with a player character, town-own squads (guards, residents), wild squads, squads of a campaign (shelter only; they flee), squads
on a contract (no shelter). A faction with ratio 0 holds to the end. The player's characters are never knocked longer.

## Cost
Per 90 ticks: one pass over `world.Squads` (sorted by id) and their members; per tick: a list check. Nothing at load. Engine calls per
event only (flee request per runner, one deferred command per routed squad, one KnockOut per KO).

## Signs
kmm_meitou.log: `first AiMind.FleeRequest ok`, `first StartContract(retreat) deferred ok` (or `... failed: why`), `first MedicalState.KnockOut ok`;
`acted FleeRequest squad N faction F standing a/b ratio r runners k`, `acted StartContract squad N <pkg> <h>h`, `acted KnockOut <name> <s>s`;
daily `survival day D: fled= sheltered= ko_held= ko_seen=`. Proof is in Meitou's own log and the save (a squad's package, KO flag).
Save: the feature's JSON sidecar holds `Until` (squad id -> game hour of the next judgement).

## Unproven / next
- A headless run: that the flight starts from the request, that the package id string `RETREAT_AND_REFRESH` is accepted (a refused id logs in
  Meitou), that a contract on a squad with a running flight behaves, the KO hold by `KnockOut`.
- `run away ratio relative to enemy` (needs an enemy count) and surrender / avoid of the old Self are not ported (Next).
- Squad size baseline is `max(Blackboard.Size, SpawnSize, Members.Count)`; a squad that lost members by removal from the list reads right only through the first two.
