> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Thin regions: proposals for the lore check

Source: map audit 01.12 (regions with few spawn entries and none of our rows). Nothing is built; each proposal is one
idea that reuses a mechanic we already have, to be checked by the lore check before any task. Vanilla facts are from
docs/vanilla/ref/places-creatures.md and factions-extra.md (kz = kenshi.zone notes; counts of entries are a proxy,
weights are not density).

## Crabby Islands (361 km2, 2 spawn entries, 1 town)
- Vanilla places: nothing described in docs/vanilla beyond the one residence town (97 % of its ring is sea per the audit).
  Unproven: what the two entries are; check world_ref before any idea.
- Proposal: none until the entries are read. Candidate: a sparse crab-raider boat trade link to Pits East (Crab Town),
  as rumour text only (Chronicle), no squads.

## Howling Maze (872 km2, 14 entries, 4 towns, owner Empire Criminals)
- Vanilla places: island joined by underwater bridges; 19 crab nests, single crabs 95 %, density 2.0; ruined cities Lost
  Town, Archive Town, Looted Ruins; Megacrab (combat 50, MA 60, health x2.2).
- Proposal: scavenger crews of the Empire Criminals that dig the three ruined cities and are hunted by the crabs: a
  weak roaming squad row (Predators already hunts weak squads) gated on the owner alive; gives the Maze a visible
  struggle between the owner and the nests. Reuse: Predators, existing crab squads.

## Royal Valley (936 km2, 18 entries, 1 town)
- Vanilla places: Southern Hive territory; Queen, Elite Droneguards, Pressing Machine; field patrols 90 % Hive;
  knocked-out people carried to sacrifice; "Southern Hive visit" raid 0.4/day while the Queen lives; without her a ruin
  held by Fogmen.
- Proposal: Hive foragers (drone food convoys) along the valley edge toward the Greyshelf hives that Siege and Herds
  already know as weak squads to hunt; when the Queen is gone, the Fogmen ruin gets a Fates row (Faction fates). Reuse:
  Fates, Herds predators.

## Venge (1715 km2, 38 entries, 7 towns, 3 rows of ours)
- Vanilla places: beams by day (05:00-23:00), density 0.6; Weak Thralls 2-22, Beak Things, Iron Spiders; three towers
  (Ruined, Old with Scavengers / Gutterhead, one more); Leviathan remains in the south. Scavengers search corpses and
  food, -100 to all but United Cities.
- Proposal: scavenger corpse-pickers that follow a fresh fight in Venge (Traces "window" near the player) and loot
  the dead: reuses the vanilla Scavenger packages; hunger rule 3.3 already starves them. Check that the audit's
  "hunger squads in no Venge entry" is the cause of the thinness (7 towns, 0 food towns).

## Ashlands (1403 km2, 44 entries, 11 towns, 1 of ours)
- Vanilla places: no towns, lairs or camps; Holy Nation, Shek, Cities, Hive, Skin Bandits never enter; Legion squads,
  Iron Spiders, Screamers; four Ash Domes with remnants; Cat-Lon's exile pit.
- Proposal: none for squads (life is already dense by entries). Candidate: a single rumour row that names the four
  domes after a player kills Cat-Lon (Chronicle), no data change. The "11 towns" of the audit contradict "no towns"
  in vanilla: read world_ref before anything.

## Watcher's Rim (202 km2, 5 entries, Mercenary Guild camp)
- Vanilla places: a ring around the Arach crater; no spawns, only Bounty Hunter camps (4-10, weight 400) and
  Mercenary camps; Bugmaster bounty 100,000 (Shek, Cities).
- Proposal: leave thin on purpose (the ring is a waiting room). Candidate: bounty hunters leaving the camp toward the
  Bugmaster get a Chronicle line when the bounty is claimed; reuses road_hunters and the bounty rows, no new squads.

## Lore check 01.12: nothing built
The regions are not thin: vanilla and the merged mods already fill them. Facts from world_ref:
- Howler Maze: a crab nest, crab raiders, the New Crab Chief and Oni remnants. Of its four towns, only Hideout of Wanted belongs to Empire Criminals.
- Royal Valley: Southern Hive scouts and patrols. The vanilla "Deadhive Overrun South" variant already covers the fall of the Queen.
- Venge: thralls, beam bots and hunters. Scavengers do not roam there.
- Ashlands: 11 mod towns (Ashland Dome I-VI, the Outpost, Cat-Lon's Exile, ruins) and four nests. The vanilla note "no towns" is out of date for this build.
- Watcher's Rim: the bounty hunter and mercenary camp nests. Its towns are Watcher's Camp and a spider camp marker.
- Crabby Islands: crabs and skimmers; left as is.
All squad rows are dropped. None is supported, and each would be a second system next to the vanilla spawns. Text lines only, if a record backs them.
