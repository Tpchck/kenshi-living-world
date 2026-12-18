---
name: Director
kind: meitou feature
pillar: P1, P3
status: war part seen acting in a headless run (first RequestCampaign ok); traffic written, built clean, not yet run
switch: meitou/KMM_Meitou/config/features.json "off": ["director"]
files:
  - "meitou/KMM_Meitou/Features/Director/DirectorFeature.cs"
  - "meitou/KMM_Meitou/Features/Director/DirectorConfig.cs"
  - "meitou/KMM_Meitou/Core/FactionTemplates.cs"
  - "meitou/KMM_Meitou/Features/Director/DirectorTraffic.cs"
  - "meitou/KMM_Meitou/config/director.json"
---
# Director (design row "director", docs/ideas/meitou-design.md)

## Idea in play
Factions pick a war on a hostile town out of the player's sight; a few game days before it, scouts stand near the town; then
the war comes as Meitou's own campaign. Meitou fights, moves, resolves and changes the owner; the director only decides and starts.
Replaces the old Conductor's model battles (dropped: a second world model). Cadence of final.md row A7: first action about day 2,
then one faction action every 4 +- 2 game days (config). Second part: the world's own traffic (below).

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

## War: what the first runs showed and how it is handled
- Targets are settlements only (TownType Town, Village, Outpost, Military; not ruins, labs, towers) of a faction with at least
  `minTargetMen` men; the weight falls past `ratioKnee` (an extreme ratio is a massacre, not a war).
- One war per faction: Meitou's `Queue` refuses a request while an active campaign of the faction was already triggered (it marks every
  active `Trig` and returns false at the next one: PopulationCampaigns.cs:1421-1428). The director asks a faction only when its war
  manager (`PopulationSystem.Wars`) has no active campaign and no request; a refusal is retried every 6 h up to `retryHours` with the
  reason logged (`WhyRefused`: no war manager, same request waiting, an active campaign already triggered, no home town).
- A request is a start only when `Start` gathers more men than `NumForces * RaidSizeMult` (`Weak` otherwise: the request is retried each
  run up to 100 times, then dropped; PopulationCampaigns.cs:949-957, 1608). Campaigns are chosen to fit: hostile, not aimed at
  characters, `NumForces * forceFit` within the faction's men, world states passing; assaults (with a second phase) first, the faction's
  last campaign last (no more RecruitPrisoners every time).
- The start is read from `PopulationSystem.Wars[f].Actives` (new instance): `campaign started ... platoons= men=/required= ours=` and the
  counter `campaigns_started`. Whether a campaign against an NPC town really marches platoons is the open proof of the next run.

## World traffic (patrols and caravans, pillar P1)
Each faction with towns and a patrol template keeps `want` persistent squads: `worldCap` (120) shared by strength, at most `factionCap`
(8) each, at least 1; `caravanShare` (0.3) of them caravans when the faction has trader templates and there are two reachable
settlements. Patrols walk between the faction's own towns, caravans between settlements not hostile to it. Seeding is spread: at most
`seedPerHour` spawns per game hour, factions in turn, from the first hour. A lost squad (missing 2 hours in the census by tag) comes
back `refillDays` +- jitter later, only while its faction still holds the home town; the lost list is saved.
- Travel: held platoons sent leg by leg (`HoldPlatoon` + `SendPlatoon` to the next town; arrival read from `Platoon.ModArrived` or
  distance under `arriveRadius`, then a wait of 2-8 h, then the next leg). Why not Meitou's own roaming: an unheld mod spawn follows its AI
  package's `unloaded` job (PopulationRoaming.cs:324 `StandIn`: job none with a persistent package, or GoHome, stands still; PlatoonJobs.cs
  `JobOf`: mode 2 patrols a point near home, 4 goes home), so its walk depends on a package the director does not pick. The held leg is
  the same engine travel (`ModTravel`, PopulationRoaming.cs:2027) toward a goal the director names, and loaded, the members run their
  package. Meitou's own choice of next town (4 nearest non-hostile settlements, `ChooseNext`, :643-661) is copied.
- Tags (`Platoon.ModTags["KMM_Meitou"]`): `pat<n>` patrol, `car<n>` caravan, `dir<n>s<k>` war scouts. Other features: a platoon whose
  tag starts with `pat` or `car` (and scouts after the release) is an ordinary platoon of its faction and may be hunted, captured or
  read as a census member; hunters, which skips any platoon with our key, must test the tag prefix of its OWN squads instead.
- Template source (one place, `FactionTemplates`): FACTION `residents`, `squads`, `squad default`, `special squads`; TOWN `residents`,
  `roaming squads`, `default resident` of the faction's towns; templates whose `faction` field is the faction. Classes: patrol = no
  building, not a trader, not unique, roaming military; caravan = no building, trader with vendors, not unique. Verified in the merged
  data (kmod): the Holy Nation's `squads` are civilians and shops, its soldiers (Holy Guardians, `roaming military`) are in `residents`.

## Cost
Per game hour: one pass over all platoons and all sites (a few hundred), a squad lookup by tag, at most `seedPerHour` spawns (8 x
(Spawn + Hold + Send) calls); a squad arriving costs one SendPlatoon; no per-record work at load. Per decision (every 4 +- 2
days): one candidate scan (factions x sites), at most 1 + scouts spawn calls. No platoon observer registered (it costs a per-tick
platoon scan inside the engine).

## Signs (passive; Meitou's own log and the save prove, our lines point at them)
`logs/kmm_meitou.log`:
- `director data wealth=N campaign factions=M` once.
- `director decision day=D: <faction> -> <town> ... campaign=<id> due day X` and `director acted scouts spawn=<id> ... spawnedDistToTown=<n>`.
- `first SpawnPlatoon|HoldPlatoon|SendPlatoon|RequestCampaign|PlayerRelations.Add ok|refused|failed`: once each.
- `director acted RequestCampaign ... ok=<bool> scoutsFound=<n> nearestScoutDist=<n>`; `acted town_taken`; `acted relation_delta`.
- `director day N: platoons= members= towns= decisions= no_target= scouts= campaign_req= campaign_ok= campaign_fail= campaigns_started= wars_active= requests_open= plans_open= plans_cancel= town_taken= rel_deltas= raids_won= raids_lost= | patrols_live= caravans_live= seeded= lost= refilled= arrivals= spawn_fail=` once per game day.
- `director acted traffic <tag> <faction> spawn=.. template=.. home=.. to=..`, `traffic lost <tag>`, `campaign started ...`, `RequestCampaign ... ok=False: <reason>`.
In the save: the mod sidecar (next action day, plans, last owners, raid counters); scouts carry `Platoon.ModTags["KMM_Meitou"] = "dir<n>s<k>"`.

## Unproven (no Meitou run yet)
- `RequestCampaign` against an NPC-owned town: R2 says the war manager rolls only against player towns and the request pass applies
  "the game's gates"; whether an NPC target passes is unknown (the `first RequestCampaign` line says). If refused, the build-up
  still shows but no war follows: then the war must be driven by `StartContract` on a held platoon (Next).
- Map coordinates: scouts are placed at `Vector2(Site.Position.X, Site.Position.Z)`; the spawn line prints the distance to the town.
- `SpawnPlatoon` with `homeSite` = a site the faction owns (the engine returns -1 for a negative home site: PopulationRoaming.cs:1676) and a ring of 0.3-0.9 of the town radius for traffic; the template classes above;
  `CampaignTown.Owner` value for an ownerless town (assumed negative); `FactionIndex` of an unknown id (assumed negative).
- `PlayerRelations.Add` called from a tick `Inputs` phase with `RelationCauseType.Deed`.
- Scouts after release run Meitou's roaming AI as a mod spawn (`ModSpawned`); not seen. Held traffic platoons load as the engine's roaming squads and, held, may not be drafted by campaigns (`Gather` takes free roaming platoons): unknown.
- `SendPlatoon` repeated on a held platoon (the next leg) resets `ModArrived` (PopulationRoaming.cs:1980, read, not seen).

## Next (decisions without a proven lever, not done)
- `AddWorldState` for build-up states (needs a WORLD_EVENT_STATE record from a data stream; none exists for the director).
- Expeditions and settlers as real platoons to ruins or free sites (event `expedition` reserved); trade flow (`ITradeObserver`).
- Prices up before a war (belongs to the economy feature's price filter, reading the `campaign` event).
- Reading the player-region bias of the old Conductor (T-015) is dropped: the director acts on the whole map by distance.
