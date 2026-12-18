---
name: Director
kind: meitou feature
pillar: P1, P3
status: written, built clean, not yet run in Meitou
switch: meitou/KMM_Meitou/config/features.json "off": ["director"]
files:
  - "meitou/KMM_Meitou/Features/Director/DirectorFeature.cs"
  - "meitou/KMM_Meitou/Features/Director/DirectorConfig.cs"
  - "meitou/KMM_Meitou/config/director.json"
---
# Director (design row "director", docs/ideas/meitou-design.md)

## Idea in play
Factions pick a war on a hostile town out of the player's sight; a few game days before it, scouts stand near the town; then
the war comes as Meitou's own campaign. Meitou fights, moves, resolves and changes the owner; the director only decides and starts.
Replaces the old Conductor's model battles (dropped: a second world model). Cadence of final.md row A7: first action about day 2,
then one faction action every 4 +- 2 game days (config).

## Reads (engine state, hourly, one pass: platoons then towns)
- `world.Platoons.All`: per faction platoons and members (`Platoon.Faction`, `Size`, `Position`; dead, imprisoned, wild skipped).
- `PopulationData.Sites` and `CampaignTown.OfSite(i).Owner(world, data)`: towns owned per faction; an owner change since the last
  census is a `town_taken`.
- `FactionRelations.IsHostile`, `PopulationData.IsPlayerFaction` (player towns are Meitou's war manager's, never ours).
- `IRaidObserver.RaidEnded` (campaign endings): counters per faction, saved.
- Config input from the build's data: `KMM_Conductor/conductor.json` faction `wealth` (strength factor), `campaigns.json`
  faction lists `assault` and `raid` (campaign ids; each checked with `PopulationSystem.CampaignOf`).
- Own numbers (strength = (members + townWeight * towns) * (1 + wealth/wealthDiv)) are decision input only.

## Decides and acts (decision -> lever -> what the player sees)
| decision | engine lever | seen in the world |
|---|---|---|
| a faction with enough members and a hostile weaker town in range (weighted pick, `Kmm.Roll`) | `PopulationSystem.SpawnPlatoon` (scouts, maxMembers 3, ring round the walls), `HoldPlatoon(world, id, modId, true)` + `SendPlatoon` to the town | a small hostile party stands near the town days before the war |
| build-up over (buildupDays +- jitter) and target still hostile | holds released, then `RequestCampaign(world, faction, campaignId, CampaignTown.OfSite(site), 0)` | the campaign column; Meitou resolves it |
| a town changed owner (census diff) | `PlayerRelations.Add(world, relations, newOwner, oldOwner, relationDeltaTaken, cause, log)` | the two factions grow hostile |
Events published (`KmmEvents`): `campaign` (A attacker faction index, B site index, Text campaign id), `town_taken` (A new owner,
B site index, Text "director"). Meitou file:line of each lever: modding.md "World hooks" (RequestCampaign, SpawnPlatoon), "Driving
NPCs" (HoldPlatoon, SendPlatoon), "Relation changes" (R2_meitou_world.md section 3; A1_core.md: PopulationCampaigns.cs:1546,
PopulationRoaming.cs:1665, Relations.cs:50). Signatures read from the pinned v0.33.0 DLLs (SpawnPlatoon has no SpawnOptions overload there).

## Cost
Per game hour: one pass over all platoons and all sites (a few hundred), no per-record work at load. Per decision (every 4 +- 2
days): one candidate scan (factions x sites), at most 1 + scouts spawn calls. No platoon observer registered (it costs a per-tick
platoon scan inside the engine).

## Signs (passive; Meitou's own log and the save prove, our lines point at them)
`logs/kmm_meitou.log`:
- `director data wealth=N campaign factions=M` once.
- `director decision day=D: <faction> -> <town> ... campaign=<id> due day X` and `director acted scouts spawn=<id> ... spawnedDistToTown=<n>`.
- `first SpawnPlatoon|HoldPlatoon|SendPlatoon|RequestCampaign|PlayerRelations.Add ok|refused|failed`: once each.
- `director acted RequestCampaign ... ok=<bool> scoutsFound=<n> nearestScoutDist=<n>`; `acted town_taken`; `acted relation_delta`.
- `director day N: platoons= members= towns= decisions= no_target= scouts= campaign_req= campaign_ok= campaign_fail= plans_open= plans_cancel= town_taken= rel_deltas= raids_won= raids_lost=` once per game day.
In the save: the mod sidecar (next action day, plans, last owners, raid counters); scouts carry `Platoon.ModTags["KMM_Meitou"] = "dir<n>s<k>"`.

## Unproven (no Meitou run yet)
- `RequestCampaign` against an NPC-owned town: R2 says the war manager rolls only against player towns and the request pass applies
  "the game's gates"; whether an NPC target passes is unknown (the `first RequestCampaign` line says). If refused, the build-up
  still shows but no war follows: then the war must be driven by `StartContract` on a held platoon (Next).
- Map coordinates: scouts are placed at `Vector2(Site.Position.X, Site.Position.Z)`; the spawn line prints the distance to the town.
- `SpawnPlatoon` with `homeSite` = a site the faction owns (or -1 when none) and a faction squad template that is roaming military;
  `CampaignTown.Owner` value for an ownerless town (assumed negative); `FactionIndex` of an unknown id (assumed negative).
- `PlayerRelations.Add` called from a tick `Inputs` phase with `RelationCauseType.Deed`.
- Scouts after release run Meitou's roaming AI as a persistent platoon (`ModSpawned`); not seen.

## Next (decisions without a proven lever, not done)
- `AddWorldState` for build-up states (needs a WORLD_EVENT_STATE record from a data stream; none exists for the director).
- Expeditions and settlers as real platoons to ruins or free sites (event `expedition` reserved); trade flow (`ITradeObserver`).
- Prices up before a war (belongs to the economy feature's price filter, reading the `campaign` event).
- Reading the player-region bias of the old Conductor (T-015) is dropped: the director acts on the whole map by distance.
