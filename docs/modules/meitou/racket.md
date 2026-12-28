---
name: racket
kind: meitou feature
pillar: P1, P4
status: Observed on Meitou v0.55.1 (`KMM_Meitou 1.0.0`, API 11): `w12_v0551_48h` (48 h, exit=0, stderr=0 B, 0 faults, 41/41 first calls ok: `gangs=29 with a raid=21`, round 14, protection_refused 8, protection_goods 6, raids_asked 4); `w9_soak_72h` (72 h: round 14, protection_refused 7, protection_goods 7)
files:
  - meitou/KMM_Meitou/Features/Racket/RacketFeature.cs
  - meitou/KMM_Meitou/config/racket.json
data: data/runtime/gang_fates.json (29 gangs at level "gang"), campaigns.json (21 with raids)
replaces: Outlaws, Turf
---
# racket

Gap: the engine's racket asks only the player's base. Here the gangs extort small NPC towns (`TownType` `Town`, `Village`, or `Outpost` with `Radius <= small_town_radius` `2200`).

## Chain
- After `first_day` (`2`), every `collect_cooldown_days` (`6`) a gang sends its nearest free unloaded band (`FactionTemplates.Band`) to an eligible small town within `reach` (`30000`) — not a gang's, not the player's, not an ally's, and not visited within `town_cooldown_days` (`12`) — via `HoldPlatoon` + `SendPlatoon`, tagged with `ModTags["<modId>.racket"] = "<townKey>|<dueHour>"` (`collect_hours` `36`).
- On arrival within `arrive_radius + town.Radius` (`700 + Radius`), `Settle` records `State.TownTaxed[siteKey]` and `State.TownTaxedBy[siteKey]` (real gang display name from `FactionRecord(gi).Name`, fallback `"Local gang"`), then rolls payment (`pay_chance` `0.6`, or `pay_chance_hostile` `0.2` if hostile):
  - **Paid in cats** (`take >= take_min` `200`): `TownPurses.Of(world, site, owner).MoveTo` transfers `take_share` (`0.15`, capped at `take_max` `6000`) from town trader/resident purses into the band's purse, and publishes `tribute` (`Text = "cats"`, `Value = moved`) and `racket_extorted` (`A = gang`, `B = site`, `Value = moved`, `Text = townName`). Whoever defeats the band can loot the cats.
  - **Paid in goods** (`take < take_min`, e.g. unloaded towns with empty purses): publishes `tribute` (`Text = "goods"`, `Value = 0`) and `racket_extorted` (`A = gang`, `B = site`, `Value = 0`, `Text = townName`); Economy drains all 4 town store categories by `tributeDrain` (`0.30`).
  - **Refused**: publishes `racket_refused` (`A = gang`, `B = site`, `Value = 0`, `Text = townName`), adds `refuse_delta` (`-12`) relation via `PlayerRelations.Add`, and requests one of the gang's `campaigns.json` raids via `RequestCampaign` (publishing `campaign` if accepted, which Siege follows).
- `RacketFeature.ReadIntel()` publishes up to 10 `RacketIntelRow(Town, Gang, OnTheWay, TownX, TownZ)` entries (collectors currently in transit plus towns taxed within the last 3 days using `TownTaxedBy` real gang names) for Chronicle, Rumors, and `racket_cleanup` Contracts; refreshed in `Ready()` and hourly.
- Saved & hashed (`RState` + `IStateHashed`): `NextCollect`, `TownTaxed`, `TownTaxedBy`, `Roll`.

## Signs (`logs/kmm_meitou.log`)
- `racket data gangs=29 with a raid=21`; `first SendPlatoon|RequestCampaign ok|refused`.
- `racket acted round|protection_paid|protection_goods|protection_refused ...`.
- `racket day n: rounds= no_band= arrived= late= paid= cats= goods= refused= raids_asked= on_the_way=`.
