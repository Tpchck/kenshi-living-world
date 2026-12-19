---
name: Siege
kind: meitou feature
pillar: P1, P5
status: Observed: on v0.33.0 (18.12, short cadences) Skinhouse (Sonorous Dark I) fell to its besieger by ApplyTownVersion; on v0.35.0 (20261219_004056_ten_days, 240 h) 2 sacks, no town changed hands; 20261219_052821_batch2, shipped config: Admag held against Band of Bones and the state of veterans in its bar was set, the squad itself not seen
switch: meitou/KMM_Meitou/config/features.json "off": ["siege"]
files:
  - "meitou/KMM_Meitou/Features/Siege/SiegeFeature.cs"
  - "meitou/KMM_Meitou/Features/Siege/SiegeConfig.cs"
  - "meitou/KMM_Meitou/Features/Siege/Veterans.cs"
  - "meitou/KMM_Meitou/config/siege.json"
---
# Siege (design row "siege", docs/ideas/meitou-design.md)

## Idea in play
The director requests an engine campaign against an NPC town (event `campaign`: A attacker faction index, B site index, Text
campaign id). Siege follows that campaign and owns its result: Meitou runs the march and the assault, but its war manager never
changes an NPC town's owner. At the verdict, if the attackers at the walls outnumber the garrison, the town gets the attacker's own
variant (`override town` record); if not, the garrison is worn and the town holds. Gates and walls are the engine's assault's.
No second battle model: the counts are real platoons.

## Reads
- `KmmEvents` kind `campaign` (cursor, once per game hour).
- `PopulationSystem.Wars` (`WarManager.Actives`, `.Requests`): the `CampaignInstance` with the same faction, `Target.Site` and
  `CampaignId`; `Phase` (0 travel, 1 at the target, 2 ended), `Platoons`, `Leader` (PopulationCampaigns.cs:63, 227-231).
- `world.Platoons`: campaign platoons within town radius + `reach_margin` of the town (`Size`, min 1 each) against platoons with
  `Origin == site`, owner's faction, not in a campaign. `defender_floor` stands in for a town never loaded (no residents off screen).
- `TownSite.Record.OverrideTown` (the build's variants of the town, FCS `override town`) and `TownData.Faction`: the variant of the
  attacker is the first candidate whose faction is the attacker. No json is shipped; the data comes from the merged game data.
- `PopulationData.IsPlayerFaction`: player towns are never followed, taken or damaged.

## Decides and acts (decision -> lever -> what the player sees)
| decision | lever | seen |
|---|---|---|
| follow a director campaign on an NPC town (max 2 open, 30 days per town) | none (state in the sidecar) | nothing yet |
| after `siege_hours` at the walls, or when the campaign ends: attackers >= `min_attackers` and >= ratio x max(defenders, floor) and a variant exists | `PopulationSystem.ApplyTownVersion(world, site, variant, keepResidents)` (PopulationSystem.cs:1316; unloaded zones only, retried hourly up to `take_retry_hours`) | the town is the attacker's, new residents of its faction when the zone loads |
| siege won, but the data has no version of the town for the attacker | `sack_share` of the cats in the town's purses goes into the leader platoon's purse (Core/TownPurses.cs), the garrison is worn, economy empties the stores by `sackDrain`; the owner stays | rich raiders on the road, dear and empty shops, people talk of it |
| siege fails | the garrison lacks `wear_share` of the attackers' number, mended over `wear_mend_days` | the next siege may win |
| a garrison still lacks men after a siege (held or sacked) | the world state "KMM veterans in <town>" (data/runtime/veterans.json, stream traces) true until the wear is mended | the maimed soldiers of the town sit in its bar: the engine makes them when it first builds the town, the code mod (`SpawnPlatoon`) in a town already built, whose bar squads the engine never makes again; they go, out of sight, when the garrison is whole |
| old residents left homeless by the change | `ITownSwitchObserver.TownSwitched` then `RehomePlatoon(world, platoon, nearestTownOfTheirFaction)` (TownSwitch.cs, PopulationSystem.cs) | survivors turn up as guests in another town of their faction |
Events: publishes `siege_end` (A attacker faction index, B site, Value 1 won / 0 held, Text fell|sacked|held). The owner change itself is
published as `town_taken` by the Director's census (DirectorFeature DiffOwner, with the relation delta); Siege publishes nothing for it.
Not used: `DefectSquad` (loaded squads only; the town is unloaded when it falls), `IRaidObserver` (player towns only).

## Arrival and end (Verified in the source, PopulationCampaigns.cs UpdateArrival, RemoveEnded)
A campaign with a `dialog announcement` stays in phase 0 until its leader has spoken it, with no time limit, and the leader of an unloaded platoon never does: off
screen it would stand at the walls for good and keep its faction's war manager busy. Siege takes `ArrivedAt` as the arrival and ends the campaign with the verdict
(`Phase` 2, the engine then frees the platoons after 3 hours). A march longer than `march_days` is called off.

## Cost
Per game hour: one event read, and per open siege (max 2) a scan of the war managers' actives and of all platoons. Nothing at load,
no observer on platoons. Calls per verdict: at most 1 ApplyTownVersion (+ hourly retries), one RehomePlatoon per
homeless platoon.

## Signs (passive; `logs/kmm_meitou.log`)
- `siege follow siege N: <faction> -> <town> campaign=<id>`; `skip campaign ... : <why>`; `siege N at the walls ...`;
  `verdict siege N: attackers= defenders= need= fall=`.
- `first ApplyTownVersion|RehomePlatoon ok|refused|failed` once each; `acted ApplyTownVersion`, `acted RehomePlatoon`; `veteran states claimed N`, `acted veterans sit in|leave the bar of <town>`, `acted SpawnPlatoon|DespawnPlatoon veterans`, `veterans of <town> not made`.
- `siege day N: events= tracked= skipped= open= arrived= fell= failed= version_ok= version_wait= sacked= rehomed= gone=`.
- Save: the mod sidecar (open sieges, last verdict per town); the town's `replacementTown` is the attacker's variant (Meitou save);
  the director then logs `acted town_taken`.

## The garrison (data, kmod on the merged load order)
- Defenders of a town nobody has loaded: the resident table the engine would house (`ResidentHomes.Entries`: the faction's residents unless `residents override`, then the
  town's; v0 squads of each template), without traders and dwellings (designation 9). Admag about 50 men, Blister Hill about 100, a village a dozen. Core/TownFacts.cs.
- A siege the town held wears it: `wear_share` of the attackers' number is missing from the garrison and mends over `wear_mend_days`; the next siege may come after
  `held_cooldown_days`. A city falls to a war of several marches, a village to one.
- 546 of 1477 TOWN records have an `override town`; the director weighs up the towns the attacker has a variant of (`takeableWeight`) and the ones his march can storm.

## Unproven
- Whether a campaign's platoons stay near the walls long enough for the count (a run saw `RequestCampaign` ok, no raid end in 3 days).
- Whether the town's owner follows the variant's `faction` in `SetReplacement` (it does by PopulationData.cs:SetReplacement) and how
  many towns have a variant of the attacker at all (`sacked` counts those without; they do not change hands).
- Failure leaves the engine's campaign alone: no survivor squads of the besiegers are made (Next: needs a lever).
- Verdict thresholds (`ratio`, `siege_hours`) are tunables, not data.
