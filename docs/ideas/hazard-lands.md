> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Hazard lands: the unprepared suffer, the natives are adapted (concept, 04.12)

Playtest word 04.12: "if you go somewhere without preparing, you'll surely get it in full. And treat the NPCs deliberately
too: only random passers-by should die in locations with aggressive weather, while the main population of those lands is
adapted to survive there. This is detailed work."

## What the merged world holds (read 04.12, docs/vanilla/ref/places-creatures.md section 2)
- Lethal: burning (permanent cut damage): Venge SkyBeams 3-7.5, fire twisters, steam vents, lightning strikes.
- Knock-out: acid (stun on every part; Burning Forest 2.5, Sonorous Dark 5.0, Forbidden Isle, Cheaters Run, Greyshelf, Royal
  Valley 2.5; acid coasts 1.0) and gas (stun; Deadlands and Iron Valleys 2.33 with ~1600 small clouds, The Black Desert and Fog
  Islands 1.0, Ashlands 0.7). A body knocked out in the wild is found by beasts, cannibals, skinners and slavers: that is how
  an unprepared squad "gets it in full" in Kenshi, and the build's hunters (P2) already work that loop.
- Dust: a combat and aim penalty only (Dangerous Hazards raises it to 4-5 in the deserts).
- No global constant sets weather damage; how weather strength and the season limit combine is not read. Strengths stay.

## Natives already adapted (immune race, or worn protection >= 0.6 against the land's hazard)
Roaming spawns of the core lands, by squad count: Ashlands 28/28, The Black Desert 11/11, Deadlands 20/21, Venge 13/13,
Forbidden Isle 9/9, Greyshelf 15/15, Cheaters Run 6/6, Leviathan Coast 13/13, Royal Valley 6/6, Sonorous Dark 19/20, Burning
Forest 12/13, Iron Valleys 36/38. The unfit in Fog Islands, Dreg and Howler Maze are escapees, fugitives, lost drones and
slaves: the passers who are meant to die there.

## Gaps (natives that are not adapted)
- Sonorous Dark: "Space Necromancer Skinning Wanderer" (11 % of the land's spawn weight, no acid protection).
- Acid coasts (Stormgap Coast, The Crags, The Pits, Greenbeach, Northern Coast): reaver patrols, Skeleton Bandits (race
  list Greenlander only; their HQ Iron HQ is in The Crags), Skull Collector raids, Crab Raiders of Crab Town.
- Iron Valleys: Sailback Poachers; Burning Forest: gurobu.
- Town people of hazard towns who stand outside (gate guards, patrols): Brink, Eyesocket and the UC fishing village (acid),
  Mongrel (gas), Narko's Trap (acid, gas), Rust HQ guards (gas: check the race list first, Rusty Raiders are robots).
The audit counted only roaming spawns and listed residents. Characters with no race read the faction's race list, and are
immune only if every race of the list is.

## Rule
1. Native = the squad's faction holds a town in the land or is among its owners, or the squad spawns only in lands of the same
   hazard. Everyone else is a passer and is left as the data made them.
2. A native template without protection gets the land's own protective piece in its clothing list, chosen from what the
   adapted natives of the same land (or the same faction elsewhere) already wear. No new item; gear by place (concept rule 6).
3. The player meets the same land: a hazard land's own towns sell the protection their natives wear (shop lists by place).
   Where a town sells none, its kit is added from the natives' list. Nothing is given, warned or marked (concept rule 7).
4. No change to strengths, immunities, the owner's settings or the player's squad.

## Lever and owner
Data only. Stream wardrobe (rules/streams/wardrobe.json, gear by place) adds the clothing rows; stream economy adds the
shop rows. One worker after the install of 04.12 (both files are read by that build). Test: the stream's own test plus a
build counter of native templates adapted and shops given kit; the audit re-run shows every native squad >= 0.6.
Passive sign in game: natives of the acid coasts and Sonorous Dark seen in coats and masks; a passer squad knocked out in
acid or gas and taken by locals.

## Status (04.12, copies)
Rule 2 is built (stream wardrobe, `hazard_lands`) with two guards: a piece goes only into an empty or cloth-only slot (armour class T0; catalog tier does not
decide), never over armour; and a template that any squad outside the land's natives also uses is never changed: it is copied (sid key `haz:<land>:<template sid>`,
the registry of bar_caps, no new range) and the copy is swapped into the land's native squads only: in place when the land alone holds the squad, else into a copy of
the squad (`haz:<land>:<squad sid>`) that replaces the original in the land's own biome spawns and towns. Originals stay as the data made them.
Adapted on the merged data (28 hazard lands, 302 native squads): 5 template copies, 7 squad copies, 6 squads swapped in place, 7 list swaps, 0 templates edited in place.
- Samurai (Stormgap Coast), squad City Tax Collectors (Brink): Iron Hat with Face Plates (belt slot).
- Rusty Raider, Rusty Sergeant, Rusty Ranger (The Black Desert), squads RRsquadhomeless1/2/3 and the Hire squads: Mask Type III. Rusty Captain, squad rusty HQ squad: Fog Mask.
Left, by native member row (stream run: armour 29, no source 11; the names below are from the base view, one row per land):
- armour in every slot that could carry a piece: Flotsam Genin, Ninja, Novice (Cannibal Plains); Cloud Ninja, Cloud Ninja Genin, Sultan Guard (Deadlands); Deadcat Ranger,
  Drug Peddler and Enforcer, Goat Herder, Nomad Exotic Animal Trader, Steel Mercenary, Steel Raider (Dreg); Surgeons Guard (Greyshelf, Leviathan Coast, Royal Valley);
  Cloud Ninja, Cloud Ninja Genin, Frontline Holy paladins, Holy Sentinel, Inquisitor Tarlan, Poachers (Iron Valleys); Deadcat Ranger, Nomad Child (Northern Coast);
  Space Necromancer - The Skinner (Sonorous Dark); Noble Captain and Hunter, Police Chief, Samurai (plain, Bowman, Police, Rogue Captain, Sergeant), Shop Guard,
  Tribute Prefect (Stormgap Coast); Skeleton Bandits, Skull collectors (The Crags).
- no source piece: Skeleton Bandit Sniperbot, Totebot, Upgraded (Greenbeach, The Pits East); Wulfs (Leviathan Coast); Southern Surgeons Guard (Royal Valley); Moon Knight,
  Scrawny Skull Collector, Skull collector, Slaver Caravan Boss and Guards, Spade, Shop Guard (Stormgap Coast); Skull collectors (The Unwanted Zone).
These natives cannot be adapted by data without moving armour (not allowed) or inventing a piece. Shops: the five hazard-land towns whose clothing shops sell no
protection (Settled Nomad Village, Hilt, Airnagard, Dangerous Trap, Skinhouse HQ) stay as they are: every one of their lists is shared with towns outside the hazard,
so the player buys protection elsewhere; no list copies. A real build appends 12 keys `haz:*` to rules/synergy_sids.json (the test uses a scratch copy). Test:
tools/test/test_hazard_lands.py. Not read in game.
