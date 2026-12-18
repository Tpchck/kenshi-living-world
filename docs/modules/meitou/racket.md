---
name: racket
kind: meitou feature
pillar: P1, P4
status: written, compiled against Meitou v0.33.0; not yet run headless
files:
  - meitou/KMM_Meitou/Features/Racket/RacketFeature.cs
  - meitou/KMM_Meitou/config/racket.json
replaces: Outlaws (wanted bosses, racket), Turf (gang turf by force); docs/modules/runtime/outlaws.md, turf.md
---
# racket

Concept: docs/concept.md P1, P4; design row `racket` in docs/ideas/meitou-design.md. Gangs grow by crime; the player can collect a boss's head;
small towns pay or are punished; gangs take each other's towns by force.

## Data read
`gang_fates.json` (factions with level "gang": name, chief record) and `campaigns.json` (raid ids per faction), both in the mod's data folder
(already shipped for fates and director). No new data file. Config: config/racket.json (all numbers).

## Levers (decision -> engine lever -> what the player sees)
| decision | lever | the player sees |
|---|---|---|
| a gang's notoriety (a number, decays 3 % a day) grows by its members' crimes by code weight | `ICrimeObserver.CrimeNoted` kind Pending (Meitou CrimeObserver.cs:14, event CrimeTypes.cs:545); culprit's faction read from `CharacterCold.Faction` | nothing yet |
| notoriety >= bounty_at: the boss gets a bounty, paid by the faction hit most | `CrimeSystem.AssignBounty` (Crime/CrimeSystem.cs:312); boss = the data's chief if loaded (`world.Uniques`, UniqueCharacters.cs:127), else the loaded squad leader seen in the crime, else a loaded gang leader | a wanted boss with a real bounty (bounty panel, bounty hunters); `KmmEvents` "bounty" (A boss slot, B paying faction, Value amount) |
| the player (or anyone) collects the head | `IBountyPaymentObserver.BountyPaid` (Crime/BountyPayment.cs:14) clears the gang's notoriety | the gang is quiet for bounty_cooldown_days |
| notoriety >= collect_at: a collector walks to a small town | `SpawnPlatoon` (own faction template, near an existing gang platoon), `HoldPlatoon`, `SendPlatoon` (PopulationRoaming.cs:1665, 1862, 1893); a real persistent platoon | a gang squad walks up to a small town (radius <= small_town_radius, not allied, not the player's) |
| it arrives and the town pays (roll; less if hostile) | real money: `Squad.Money` of loaded town traders and `Platoon.Money` of the owner's unloaded platoons of that town go to the collector's purse (Squads.cs:169, Platoons.cs:87), share take_share, cap take_max | the town's traders have less cash; the gang squad carries it |
| it is refused | `PlayerRelations.Add` gang vs owner (Relations.cs:40) and `PopulationSystem.RequestCampaign` raid (PopulationCampaigns.cs:1546); publishes "campaign", which economy reads to drain the town's food | a raid on the town |
| turf: notoriety >= turf_at and men >= turf_ratio x a hostile gang that holds a town | relation delta + `RequestCampaign` raid on that town | one gang raids another's town; Meitou resolves it |

Held trade through the economy feature is not used: economy listens only to "campaign", which the raid request publishes.

## Signs
Log (logs/kmm_meitou.log): `racket first <call> ok|failed`, `racket acted AssignBounty|collector|protection_paid|protection_refused|turf|head_collected ...`,
daily `racket day n: crimes_seen crimes_gang bounties no_boss refused heads bounty_ended collectors no_base arrived paid refused_towns cats_taken campaigns turf failed active gangs`.
Save: the feature's JSON sidecar (gangs, collectors, taxed towns); a boss with a bounty in the character ledger; collector platoons tagged "collector" with the mod's tag.

## Load and tick cost
Nothing at load (data read once at the first hourly step: two JSON files). Per game hour: one pass over platoons, squads and sites (a few thousand reads, no engine call
unless a gang acts). Observers: one dictionary lookup per crime. Engine calls only on action: AssignBounty, SpawnPlatoon, Hold/SendPlatoon, RequestCampaign, PlayerRelations.Add.

## State and restart
Handles and platoon ids are not saved. A collector's platoon carries the tag `collector:<gang>:<town key>` (mod tag of the mod id; only this prefix is ours). After a load the
collector list is rebuilt from the tags, only their holds are released (other features' holds stay) and they are sent again. An active boss is found again by name among gang squad
leaders; lost for boss_lost_days, the bounty ends. A collector starts from a gang platoon, else a site the gang owns, else the place of its last seen crime (saved per gang).
Template lookup is the one method `Templates` (to be replaced by the shared lookup). Unproven: that ModTags survive a save.

## Unproven (nothing run headless yet)
Every call's first use; that bosses of far gangs are loaded often enough (counter `no_boss`; an unloaded boss waits); that Meitou's Town radius suits small_town_radius 2200;
that town purses are non-zero off screen (counter `paid` vs `refused_towns`); that `CrimeCode` names match crime_weights keys; whether the paying faction books bounties (counter `refused`).
Closed old paths: Outlaws model gangs, native bounty write, racket price marks, Turf drug-market wars and their world states (the stock mark is not rebuilt; prices move through economy).
