---
name: racket
kind: meitou feature
pillar: P1, P4
status: Observed (headless run of 18.12, 48 game hours from a new game, short test cadences): 13 rounds, 9 refusals, raids asked; a payment out of real purses not seen yet
files:
  - meitou/KMM_Meitou/Features/Racket/RacketFeature.cs
  - meitou/KMM_Meitou/config/racket.json
data: data/runtime/gang_fates.json (which factions are gangs), campaigns.json (their raids)
replaces: Outlaws, Turf
---
# racket

Gap: the engine's racket asks only the player's base. Here the gangs live off the small towns of others.

## Chain
- Every `collect_cooldown_days` a gang sends the free band of its own that stands nearest to a small town (radius up to `small_town_radius`, not
  a gang's, not the player's, not an ally's, not asked for `town_cooldown_days`): `HoldPlatoon` + `SendPlatoon`. No band in the world, no round.
- At the town the engine's relations and one roll decide. Paid: `take_share` of the cats in the town's purses (traders and people) moves into the
  band's purse; whoever beats the band has them. A town whose purses hold too little for
  `take_min` (one never loaded has none yet) pays in goods (`protection_goods`, counter `goods`): economy lowers all its stores by `tributeDrain`. No cats are made,
  no raid follows.
- Either way the event `tribute` (A gang, B town, Value cats, Text cats|goods) is published and rumors tell of it.
- Refused: relations fall by `refuse_delta`, the gang's own raid is asked for by `RequestCampaign`; siege follows it as any war.
- Mark, hold and goal are saved with the platoon (`ModTags["<mod>.racket"]` = town and the hour it gives up).

Bounties are the engine's: the bosses' prices lie in their records. Wars between gangs are the director's.

## Signs
`racket acted round|protection_paid|protection_goods|protection_refused ...`; `racket day n: rounds no_band arrived late paid cats goods refused raids_asked on_the_way`.
