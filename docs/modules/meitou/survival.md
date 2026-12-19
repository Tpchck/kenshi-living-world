---
name: survival
kind: meitou feature
pillar: P2
status: Observed on v0.35.0 (20261219_001022_v35_A, shipped config, 48 h: 11 flights, 8 shelters; 20261219_004056_ten_days, 240 h: 51 flights, 46 shelters)
files:
  - meitou/KMM_Meitou/Features/Survival/SurvivalFeature.cs
  - meitou/KMM_Meitou/config/survival.json
replaces: Self (flee by data, shelter)
---
# survival

Gap: the FCS field `run away ratio of squad size` ("if we have less than X of our men we flee") is loaded by Meitou and never read; its own rule
breaks a squad at one measure for all and is off by default. The build's behavior stream sets the ratio per faction.

## Chain
- Every 90 ticks: an NPC squad in a fight whose standing share falls under its faction's ratio is routed. `AiMind.FleeRequest = FleeAsk.Enemies`
  on each man standing; the engine's FleeSystem runs the flight. Ratio 0 holds to the end.
- The routed squad goes home: `StartContract(squad, "RETREAT_AND_REFRESH", hours)`, the engine's own retreat package. Not for a squad of a campaign
  (it has its own retreat) or on a contract.
- Never: squads with a player's character, a town's own squads, wild squads.

## Signs
`survival acted FleeRequest ...`, `acted StartContract ...`; `survival day n: fled sheltered`.
