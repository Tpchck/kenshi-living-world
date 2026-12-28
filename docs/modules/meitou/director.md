---
name: Director
kind: meitou feature
pillar: P1, P3
status: Observed on Meitou v0.55.1 (`KMM_Meitou 1.0.0`, API 11): `w12_v0551_48h` (48 h, exit=0, stderr=0 B, 0 faults, 41/41 first calls ok: traffic 86, caravan_arrived 7, caravan_lost 1, scouts 2, campaigns_started=3); `w12_v0551_reload` (4 h reload: traffic 3, relief_caravan 1); `w9_soak_72h` (72 h: traffic 86, caravan_arrived 18, caravan_lost 1, relief_caravan 1, scouts 2)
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
Factions pick a war on a hostile town out of the player's sight; a few game days before it, scouts stand near the town; then the war comes as Meitou's own campaign. Meitou fights, moves, resolves and changes the owner; the director only decides and starts. Cadence of `final.md` row A7: first action about day 2, then one faction action every `4 +- 2` game days (`config/director.json`). Second part: the world's own road traffic (`DirectorTraffic.cs`).

## Reads (engine state, hourly, one pass: platoons then towns)
- `world.Platoons.All`: per faction platoons and members (`Platoon.Faction`, `Size`, `Position`; dead, imprisoned, wild skipped).
- `PopulationData.Sites` and `CampaignTown.OfSite(i).Owner(world, data)`: towns owned per faction; an owner change since the last census is a `town_taken`.
- `FactionRelations.IsHostile`, `PopulationData.IsPlayerFaction` (player towns are Meitou's war manager's, never ours), and `DiploSystem.HasActivePact(a, day)` (factions with an active pact do not pick or launch war plans against the player or player allies).
- `IRaidObserver.RaidEnded` (campaign endings): counters per faction, saved.
- `KmmEvents` cursor (`ReadWorldEvents`): `shortage` (marks target town vulnerable for `shortageWindowDays` 5.0 with `shortageTargetWeight` 1.8) and `boss_down` (marks owner faction vulnerable for `bossDownWindowDays` 10.0 with `bossDownTargetWeight` 2.0).
- Config input from the build's data: `data/runtime/conductor.json` faction `wealth` and base `strength`/`towns`, `campaigns.json` faction lists `assault` and `raid` (checked with `PopulationSystem.CampaignOf`).
- Publishes `DirectorFeature.ReadTerritory()` (top 12 non-player factions by towns/strength) and `DirectorFeature.ReadCaravans()` (live caravans with `DestTown` and `Cargo`) for the HUD and rumors; both cleared in `Ready()`.

## Decides and acts (decision -> lever -> what the player sees)
| decision | engine lever | seen in the world |
|---|---|---|
| a faction with enough members and a hostile weaker town in range (weighted pick, `Kmm.Roll`) | `PopulationSystem.SpawnPlatoon` (scouts, maxMembers 3, ring round the walls), `HoldPlatoon(world, id, modId, true)` + `SendPlatoon` to the town | a small hostile party stands near the town days before the war |
| build-up over (`buildupDays +- jitter`) and target still hostile (not blocked by active pact) | holds released, then `RequestCampaign(world, faction, campaignId, CampaignTown.OfSite(site), 0)` | the campaign column; Meitou resolves it (`truce_halted_plan` cancels if a pact covers player/ally target) |
| a town changed owner (census diff) | `PlayerRelations.Add(world, relations, newOwner, oldOwner, relationDeltaTaken, cause, log)` | the two factions grow hostile |

Events published (`KmmEvents`): `campaign` (A attacker faction index, B site index, Text campaign id), `town_taken` (A new owner, B site index, Text `"director"`), `caravan_arrived` (A faction, B `DestSite`, Value men, Text cargo), `caravan_lost` (A faction, B `dest` or `-1`, Value day, Text cargo), `supply_cut` (A faction, B `-1`, Value day, Text tag when a caravan is lost during an active plan or campaign).

## War: how candidates and starts work
- Targets are settlements only (`TownType` `Town`, `Village`, `Outpost`, `Military`; not ruins, labs, towers) of a faction with at least `minTargetMen` (6) men; the weight falls past `ratioKnee` (3.0), favours takeable variants (`takeableWeight` 5.0 via `TownFacts.VariantOf`), penalises hopeless garrisons (`hopelessWeight` 0.1 via `TownFacts.Garrison`), and weighs `ShortageUntil` / `BossDownUntil`.
- One war per faction: Meitou's `Queue` refuses a request while an active campaign of the faction was already triggered. The director asks a faction only when its war manager (`PopulationSystem.Wars`) has no active campaign and no request; a refusal is retried every 6 h up to `retryHours` (24) with the reason logged (`WhyRefused`).
- Campaigns are chosen to fit: hostile, not aimed at characters, `NumForces * forceFit` (`0.6`) within the faction's men, world states passing; assaults (`HasPt2`) first, the faction's last campaign last.
- New active instances in `PopulationSystem.Wars[f].Actives` are logged as `campaign started ... platoons= men=/required= ours=`.

## The people on the roads (pillars P1, P2)
Four kinds, each squad persistent, replaced `refillDays` (`5 +- 1.5`, elites `21`) after its loss while its home stands (`State.Lost` is saved):
- `pat` patrols and `car` caravans of every real, non-player, non-`nofac` faction with towns and a walking patrol template: `worldCap` (75) shared by strength, 1 to `factionCap` (5) each, `caravanShare` (0.3) of them caravans;
- `eli` one squad of the best for each faction of `eliteMinWealth` (1500), two for the `eliteTopTwo` (3) richest, at its greatest town (`eliteUnits` in `director.json`);
- `wil` the landless (bounty hunters, slave hunters, gangs): `landlessCap` (24) shared by the weight of their bands in BIOME_GROUP `homeless spawns`, at most `landlessFactionCap` (3) each, gated by their template world states.
- Walk & routing (`SetOut`): squads move by their AI package (`Platoon.Package`, `Job`). After `restHours` (5) at a town or home, a `TravelTarget` caravan checks:
  1. `PickReliefTown`: any non-hostile town within `60000` with an active `ShortageUntil` -> sets `DestSite` and `Cargo = "food"` (`acted relief_caravan`).
  2. Public player outpost visits: if `OutpostFeature.HasAnyPublicOutpost` and not hostile to the player, checks public Hamlets (`TierNum == 1`, 25% chance) or Strongholds (`TierNum >= 2`, 40% chance) within `45000` (`Kmm.Roll` salt 59) -> routes to `p.Point` with `DestSite = -1`, `Cargo = "food"` (`acted outpost_caravan`).
  3. Otherwise calls `PopulationData.TraderTown(...)` and assigns `DestSite` and `Cargo` (`food`, `weapons`, `armour`, `contraband`).
- Caravan tracking & losses: `TrafficSquad` stores `DestSite` and `Cargo` (hashed in `IStateHashed`). Reaching within `max(Radius, 500) + 150` of `DestSite` publishes `caravan_arrived` (cargo defaults to `"food"` if empty) and increments daily `car_arrived`. A missing caravan (`Missing >= 2`) publishes `caravan_lost` (cargo defaults to `"goods"` if empty) and `supply_cut` if the faction has an active plan or campaign.
- Spawning (`SpawnTraffic`): at most `seedPerHour` (6) spawns per game hour. Non-landless squads at towns with `Town.Radius >= 250` try an inner-ring spawn (`0.3 * r` to `0.9 * r`) first without counting inner-ring misses; tiny sites (`Radius < 250`) skip directly to the outer-ring fallback (`1.2 * r` to `1.2 * r + 4000` via `SpawnTagged`), so `spawn_fail` reflects real outer-ring failures.
- Tags (`Platoon.ModTags["KMM_Meitou"]`): `pat|car|eli|wil<n>`, `dir<n>s<k>` for war scouts (the only ones held).
- Template source (`Core/FactionTemplates.cs`): FACTION `residents`, `squads`, `squad default`, `special squads`; TOWN `residents`, `roaming squads`, `default resident` of the faction's towns; templates whose `faction` field is the faction.

## Cost & Reload
Per game hour: one pass over all platoons and all sites, a squad lookup by tag, at most `seedPerHour` (6) spawns. `Ready()` resets cursors, caches, counters, `_live`, `_noGround`, `_baselined`, `_walkLogged`, `_first`, `_failSeen`, and published snapshots cleanly on world reload.

## Signs (`logs/kmm_meitou.log`)
- `director data wealth=N campaign factions=M` once.
- `director decision day=D: <faction> -> <town> ... campaign=<id> due day X`; `director acted scouts spawn=<id> ... spawnedDistToTown=<n>`.
- `first SpawnPlatoon|HoldPlatoon|SendPlatoon|RequestCampaign|PlayerRelations.Add ok|refused|failed`.
- `director acted RequestCampaign ... ok=<bool> scoutsFound=<n> nearestScoutDist=<n>`; `acted town_taken`; `acted relation_delta`; `acted truce_halted_plan`.
- `director acted traffic <tag> ...`, `traffic lost <tag>`, `acted caravan_arrived`, `acted caravan_lost`, `acted supply_cut`, `acted relief_caravan`, `acted outpost_caravan`, `campaign started ...`.
- `director day N: platoons= members= towns= decisions= no_target= scouts= campaign_req= campaign_ok= campaign_fail= campaigns_started= (ours M) wars_active= requests_open= plans_open= plans_cancel= town_taken= rel_deltas= raids_won= raids_lost= | traffic pat= car= eli= wil= seeded= lost= refilled= set_out= from_home= away= spawn_fail= car_arrived=`.

## Future / Deferred
- `AddWorldState` for build-up states (needs a `WORLD_EVENT_STATE` record from a data stream).
- `ITradeObserver` director-level trade flow adjustments.
