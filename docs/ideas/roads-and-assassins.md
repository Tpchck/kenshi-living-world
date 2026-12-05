> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Roads closed by beasts, escorts after losses, assassins with a named target (E6 rest, L16 rest)

Playtest 02.12: finish the two Traces rows. Owner: decide every question, the world is cruel, aimed at the player is allowed.
Owner: Traces (KMM_Traces.lua), with one reading helper in KMM_Predators.lua only if needed (not needed: no change there).

## What is there (read 02.12)
- Roads: the conductor plans a trip (`C.road_plan`), Traces spawns the traveller and registers it (`trv_register`); a loaded caravan that
  dies is told by `lost_scan` (`caravan_lost`, with place, faction and the nearest living other squad as killer); a registered traveller
  that dies is counted in `trv_scan` (`traveler_lost`). Nothing remembers WHERE, so nothing changes for the next trip. [code]
- Escort of an NPC party: only the freed-captives column has one (small travel squad, `vfreed`). [code] Vanilla map doc: squads
  "escort lone travellers" (docs/vanilla/map.md:105); mercenaries can be hired for escort (gameplay-pipeline.md:65). [doc]
- Wild beasts: animal squads are plain squads of an animal faction; `Character:isAnimal` is proven and used by `prey`. Whether a beast
  squad is dangerous is read as hostile to the player faction (conductor relation, else engine isEnemy) like `prey_hostile`.
- Assassins: the hunter half is the bounty hunt (bounty tier -> squad tier, target = the player character handle, package 2957
  "Assault target squad", persistent only through the pool rules). Engine data field "specific target NPC" exists for campaigns but
  no faction lists one and it is unproven that a campaign walks at an NPC (docs/ideas/factions-world.md item 9). Assault with a
  character handle as AItarget is the proven assignment; the attack itself is not observed (docs/engine/npc-control.md:43).
  Template "Wandering Assassin" exists in biomes, without a target (law-crime.md item 18).

## E6: road hazard memory, waiting, escorts
- Memory (no second world model: a few cells beside the conductor's road journal, session plus a small save slot
  `S.ext.traces_road`): a cell of 5000 units gets weight when (1) a dangerous beast pack (two or more standing, hostile to the player
  faction) is seen there by the loaded scan, +1, at most once per cell per two minutes; (2) a caravan or traveller died there,
  +2 (`lost_scan` and `trv_scan`). Weight cap 6, a cell untouched for 6 days is dropped, at most 40 cells.
- Closed road: a caravan trip whose straight line from spawn to destination passes within 3500 of cells with total weight >= 4 waits
  (the job is put back by a quarter of a day, twice at most); after the second wait it goes anyway, with an escort. Travellers that
  flee (refugees) never wait: hunger and fire do not. This is the "route around or wait" of the row; routing around by another
  destination is not done (the conductor's plan picks the destination; its code stays untouched).
- Escort: a trip with weight >= 2 on the line, or a faction with two or more caravan losses in the last 8 days, sends its own tier
  squad (two members, travel package to the same town) 60 units beside the caravan, like the freed column. Counter per faction.
- Why it lands: a player on the road meets a caravan with guards where the beasts are, finds a trip delayed in the news-free way
  (no new text), and caravans of a faction that bleeds on one road come with guards.

## L16: assassins with a named target
- Orders (small list `S.ext.traces_road.asn`, at most 12, an order lives 15 days or three squads):
  1. Avenge: the conductor event `leader_killed` with `by_player` -> the faction of the dead leader (`ev.b`) orders an assassin on
     the player squad. The conductor already adds a grudge and a revenge motive; this is the visible hand of it.
  2. Bounty: a faction whose reward on the player squad is at the second bounty tier or more (`BNT.tier` default t2 = 20000, params.traces.bounty.t2 may override) orders one
     assassin on top of the hunters (a quiet one: two members, higher tier than the hunters of the first tier).
  3. Rival: `town_captured` between two NPC factions -> the loser orders a hit on a named (unique) member of the winner's loaded
     squads. Only a target that is loaded near the player can be aimed at (a handle is needed); an unloaded chief cannot be, so this
     kind happens only where the player can meet it. Unproven: that the squad reaches and fights the target.
- Target: the player's character with the highest bounty to that faction (name read from the character), else the camera character;
  or the named NPC. Re-read at spawn time (no handle lives across a wait or a load).
- Squad: tier squad of the faction (two to three members), persistent in the pool `ext` (as the base raid), package 2957.
- Limits: one assassin job at a time; a daily roll (chance 0.35); a faction cools 3 days after a send; none while the faction already
  walks on the player by a vanilla campaign (T-001 H); PACE rules for hostile meetings apply.
- Passive signs: log `assassin sent: <faction> for <avenge|bounty|rival> target <name>`; Traces stats `assassin`; squads named
  "<Faction> assassins"; hazard lines `hazard cell +<w> beasts|loss`, `caravan wait`, `caravan escort`.

## Lore check 02.12
Event names `leader_killed` (by_player, b = own faction) and `town_captured` (a = taker) are in KMM_Conductor.lua:117 and KMM_Conductor_Base.lua:538,666, not only in sim logs. "Beasts close roads" is a new mechanic, not lore from data; assassination and escorts by factions do not conflict with the data.

## Unproven
- That a spawned assault squad reaches and kills its target (attack never observed); that the escort squad keeps pace with a
  caravan (two separate travel packages); `isAnimal` on a large scan (proven per call, new in volume: 80 calls per 30 s).
- Not done: avoiding a closed road by another destination; hazards from unloaded beasts (the model has no beast squads far away).
