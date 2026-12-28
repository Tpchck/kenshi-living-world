---
name: Siege
kind: meitou feature
pillar: P1, P5
status: Observed on Meitou v0.55.1 (`KMM_Meitou 1.0.0`, API 11): `w12_v0551_48h` (48 h, exit=0, stderr=0 B, 0 faults, 41/41 first calls ok: siege_relief_needed 3, sack 1, events=4 tracked=4 arrived=3 failed=2 sacked=1 gone=1); `w9_soak_72h` (72 h: siege_relief_needed 2, sack 1); `ApplyTownVersion` town transfer and bar veteran world-state observed on earlier runs
switch: meitou/KMM_Meitou/config/features.json "off": ["siege"]
files:
  - "meitou/KMM_Meitou/Features/Siege/SiegeFeature.cs"
  - "meitou/KMM_Meitou/Features/Siege/SiegeConfig.cs"
  - "meitou/KMM_Meitou/Features/Siege/Veterans.cs"
  - "meitou/KMM_Meitou/config/siege.json"
---
# Siege (design row "siege", docs/ideas/meitou-design.md)

## Idea in play
The director (or a racket raid) requests an engine campaign against an NPC town (event `campaign`: A attacker faction index, B site index, Text campaign id). Siege follows that campaign and owns its result: Meitou runs the march and the assault, while Siege adjudicates the outcome at the walls. If the attackers outnumber the garrison and a faction variant (`override town`) exists, the town switches via `ApplyTownVersion`; if no variant exists, the town is sacked; if the defenders hold, the garrison takes wear. No second battle model: counts come from real platoons.

## Reads
- `KmmEvents` kind `campaign` (cursor, once per game hour).
- `PopulationSystem.Wars` (`WarManager.Actives`, `.Requests`): matching `CampaignInstance` (`Phase` 0 travel, 1 at target, 2 ended, `ArrivedAt`, `Platoons`, `Leader`).
- `world.Platoons`: campaign platoons within town `Radius + reachMargin` (`800`) against resident platoons (`Origin == site`, owner's faction, not in a campaign). When an unloaded town has no resident platoons, `TownFacts.Garrison(data, site) - WearNow(...)` stands in, floored by `defenderFloor` (`4`).
- `TownFacts.VariantOf` (`TownSite.Record.OverrideTown` and `TownData.Faction`): first candidate variant owned by the attacker.
- `PopulationData.IsPlayerFaction`: player towns are never followed, taken, or damaged.

## Decides and acts (decision -> lever -> what the player sees)
| decision | lever | seen |
|---|---|---|
| follow a campaign on an NPC town (`maxActive` 4, `cooldownDays` 30 or `heldCooldownDays` 5) | state in `SiegeState.Active` (records `StartedHostile = Relations.IsHostile(attacker, owner)`) | map lines (`ReadLines()`) and intel (`ReadIntel()`) up to 6 active sieges |
| alliance or truce ends hostility mid-march (`IsAlly(a, owner) \|\| (StartedHostile && !IsHostile(a, owner))`) | retires campaign (`Phase = 2`), drops siege, publishes `siege_end` (`Value = 0`, `Text = "truce"`) | `acted truce_halted_siege`; marches from non-hostile starts are not false-halted |
| besieger reaches the walls (`Phase >= 1 \|\| ArrivedAt >= 0`) | counts `s.Att`, publishes `siege_relief_needed` (`A = attacker`, `B = site`, `Value = s.Att`, `Text = townName`) | `acted siege_relief_needed`; Contracts spawns blockade-runner tasks |
| after `siegeHours` (8) at the walls or `Phase >= 2`: `Att >= minAttackers` (6) and `Att >= ratio * max(Def, defenderFloor)` (`1.3 * max(Def, 4)`) and variant exists | `PopulationSystem.ApplyTownVersion(world, site, variant, keepResidents=false)` (unloaded zones only, retried hourly up to `takeRetryHours` 24) | town switches to attacker's variant; `town_taken` emitted by Director's census |
| siege won, no variant for attacker | `TownPurses.Of(world, site, owner).MoveTo` moves `sackShare` (`0.5`) of town purse cats (`Int128` proportional share) to leader platoon; garrison worn; `siege_end` `"sacked"` | raiders carry plundered cats; Economy drains all 4 shop categories by `sackDrain` (`0.8`) |
| siege fails (`fall == false`) | garrison loses `Att * wearShare` (`0.6`), mending over `wearMendDays` (`20`); `heldCooldownDays` (`5`) | weakened garrison makes the next siege easier |
| garrison still lacks >= 1 man after a siege | `Veterans.cs`: claims `74` `veterans.json` world states (`"KMM veterans in <town>"`); sets state true and spawns bar squad via `SpawnPlatoon` in already-built towns; despawns when whole | maimed defenders sit in the town's bar until the garrison recovers |
| old residents left homeless by `ApplyTownVersion` | `ITownSwitchObserver.TownSwitched` -> `RehomePlatoon(world, platoon, nearestUnloadedOwnTown)` | survivors relocate to another town of their faction |

Events published (`KmmEvents`): `siege_relief_needed` (on arrival at walls), `siege_end` (`A` attacker, `B` site, `Value` `1` won / `0` held or truce, `Text` `fell|sacked|held|truce`).

## Arrival, End & Reload
A campaign with a `dialog announcement` stays in `Phase 0` off screen waiting for speech, so Siege treats `ArrivedAt >= 0` as arrival and retires finished sieges to `Phase = 2`. Marches exceeding `marchDays` (8) are retired and dropped; unstarted requests exceeding `requestWaitHours` (72) are dropped. `Ready()` resets cursors, counters, `Veterans.Reset()`, and refreshes/clears `SiegeFeature.ReadLines()` and `ReadIntel()`.

## Cost & Signs (`logs/kmm_meitou.log`)
Per game hour: one event read, `Count` / `Step` over up to `maxActive` (4) open sieges, `PublishMapLines`, and `Veterans.Step`.
- `siege veteran states claimed 74`; `siege follow siege N: <faction> -> <town> campaign=<id>`; `skip campaign ... : <why>`.
- `siege N at the walls: <faction> -> <town> phase=<p>`; `acted siege_relief_needed N: <faction> -> <town> att=<n>`; `acted truce_halted_siege N: ...`.
- `verdict siege N: <faction> -> <town> attackers= defenders= need= fall=`; `acted sack siege N: ... cats <n>`; `acted ApplyTownVersion ...`; `acted RehomePlatoon ...`.
- `siege day N: events= tracked= skipped= open= arrived= fell= failed= version_ok= version_wait= sacked= rehomed= gone=`.
