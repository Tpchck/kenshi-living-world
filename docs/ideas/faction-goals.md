> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Faction goals: a reason to exist for every faction

Playtest: "does every faction have a reason to exist?", then "if some faction has no goals or lore, create what is missing; complement, do not cut",
then "the exit must be a real, observable mechanic". Home of the values: rules/conductor_world.json (ambition per faction, from `AMBITION` in
tools/conductor/gen_conductor.py), `KC.GL.GOALSET` in build/KMM_Conductor/scripts/init/KMM_Conductor_World.lua (goal kinds per archetype).
Module doc: docs/modules/runtime/conductor.md "Faction wants".

## Rule
- Ambition (expansion, enrichment, faith, revenge, survival) only weights raid, trade, alliance, recruit, hide. A want is the concrete target of a
  goal kind; it ends in a lever the player can see, or it is listed under Next.
- Survival is the truth only for hunted remnants, hermits, refugees, captives. 20 factions keep it; 26 moved by lore and data.
- Excluded: Character Spawner only. Proof from the merged data: no squad template, no character, no relation from any faction, 13 towns whose
  residents are "ZSpawner" and whose world states are "zSpawn *". Every other record that owns squads or members stays an actor (Cyborgs, Blood Wolves,
  Man-eating shark hold towns and relations). The lore check called the "not real" and lab-test records technical; they own squads, so they stay.

## Exits: want -> decision -> lever -> what the player sees
| Want (goal kind) | Conductor decision | Lever | Player sees |
|---|---|---|---|
| hold or take a town (seize_camp, crusade, hunt, spread, defend_lands) | raid, capture | event raid / town_captured: Traces war column and siege (COLUMN_OF), garrison, refugees | an armed column walks to the town; the town changes owner |
| bleed an enemy (revenge, racket, loot_roads) | raid, waylay against the wronged faction | raid column; waylay: Traces ambush near the player | a column at the enemy gate; robbers on the road |
| trade route (trade_route) | own step ships goods between strongholds | event trade_route, Traces vcaravan | a caravan between two towns, prices move |
| relic or ruin (scavenge) | act expedition to the richest ruin | Traces vexpedition squad | a squad at the ruin, ruin loot taken |
| people to take (hunt_travelers, slave raid) | waylay, slave_raid | ambush near the player; slave_raid refugees and column | slavers on the road, refugees from the raided town |
| patrol (state) | own step lowers danger, hire | stronghold_hire garrison | extra guards at a stronghold in danger |

`goal <faction>: <want> -> <target>` (once per faction and want) names the target; `goal <faction>: acted <lever> -> <target>` is the sign that the
exit fired (levers: column, ambush, vcaravan, vexpedition).

## Next (lever missing)
- found: wired 02.12 as a Traces garrison patrol at the ruin site (`goal <f>: acted garrison`); no town variant exists for a site, so no new town.
- pilgrimage: wired 02.12 as a Traces courier from the capital to the stronghold owner (`goal <f>: acted courier`); a religion-archetype squad is not used.
- convert: relation numbers only; lever needed: preachers and recruiters going out (Missionaries and Preacher Cult squads exist in data).
- grow, survive: numbers only; they stay internal.
- Slavers and brokers taking people from a chosen town: slave_raid exists, a want that picks the victim town is not wired.
- Cannibal tribes without towns: their exit is the raid column and waylay only once the tribe reaches a town or a road.

## Profiles (who they are, what they want, whom they hate; data source in brackets)
Archetype and goal kinds follow `GOALSET`. "(new)" marks a faction whose ambition changed.
- Holy Nation: faith; crusade and pilgrimage to its strongholds [47 towns, Holy Army Patrol squads]. Hates Anti-Slavers and Fogmen [relations].
- United Cities: enrichment; trade routes and held ports [37 towns, Empire Guard squads]. Hates Rebel Farmers, Yabuta Outlaws, Holy Nation Outlaws.
- Shek Kingdom (new): revenge: an old kingdom bled by the Holy Nation, raids and duels for honour (lead 02.12) [docs/vanilla/ref factions-world.md; Shek Dueler, Shek Scout squads]. Hates the Holy Nation.
- Slave Traders, Slave Hunters, Manhunters (new), Hounds: take people [Slaver Shop, Work Camp Gate Guard, slave hunters N/S]. Hate Anti-Slavers.
- Anti-Slavers, Mongrel, Deadcat, Levi Ronin: anti-slavery flag in the record; Anti-Slavers revenge, the rest survival with open doors for escaped slaves.
- Traders Guild, Free Traders (new), Trade Ninjas, Western Hive (new), Gunsmiths (new), Cyber Punks (new), Shem Residents (new), Dark Hive (new): trade
  routes [Caravan, Hiver Merchant caravan, Iron Hearth shop squads, bookshop and robotics shops, Shem Caravan, Queen Caravan]. Exit: vcaravan.
- Tech Hunters, Mercenary Guild (new), Adventurers Guild (new), Iron Company (new), Bounty Hunters (new): hire out and bounty work [recruit campaigns,
  98 characters; wanderers between towns]. Exit: waylay and raid on the bounty's faction.
- Police: survival; no ambition in data, enforces bounties. Cannibal Hunters (new): revenge on the cannibal tribes [factions-extra.md: exists to contain
  Cannibals; Cannibal Hunter Squad nest]. Weak: no named enemy in the record.
- Dust, Starving, Sand, Black Dragon, White Eyebrow, Swamp, Black Desert, Bloodraiders, Red Sabres, Outlaw, Skeleton Bandits, Oni, Sysus, Scavengers, Grass
  Pirates, Gorrillo, Empire Criminals, Steel Raiders: enrichment; loot_roads, racket, seize_camp [camp squads, gate and patrol packages].
- Blackshifters, Stone Rats, Grayflayers, Rusty Raiders, Black Dog, Bar Thugs, Poachers (new), Swampers, Shinobi Thieves: casinos and loans, protection,
  hashish and heists, oily caravans, extortion, bar muscle, carcass trade [squad names Territorial Thug, Black Dog Extortionists, Bonedog Hunters].
- Cult of Fluorite (new), Preacher Cult (new), Missionaries, Cult of Goblin: faith or theft; convert and pilgrimage [Fluorite bar, Cult squad, Missionary].
- Reavers, Crab Raiders, Berserkers, Skin Bandits, Kral's Chosen, Band of Bones, Skull Collectors, Lone Berserker, Fogmen, Fishmen: expansion or revenge;
  hunt_travelers and defend_lands [raid squads, HQ squads]. Skin Bandits and Kral's Chosen keep revenge (Shek split).
- Cannibal tribes and hordes (Bone Eater, Skull Drinker and about 20 more, no towns): expansion; hunt_travelers, seize a free camp [Cannibal raid and
  scrawny squads]. Exit: column and waylay.
- Rogue Constructs (new): revenge on the lab's makers [culture note: -200 to United Cities from the mod]. Old Machines, Second Empire, Skeleton Legion
  (new): expansion; scavenge, defend_lands [robot squads in number].
- Skeletons, Nomadic Skeletons, Nomads, Machinists, Researchers, Wolven Order, Band of Blades, Desert Divers, Crystal Relics, Drifters, Lab Captives,
  Vagrants, Empire Peasants: survival, honest for each (hunted remnant, wanderers, captives, refugees) [squad names; most factions are -100 to Skeletons].
  Researchers, Wolven Order, Band of Blades, Desert Divers, Crystal Relics are one-squad mod records: the data names no enemy or aim.
- United Heroes League (new), Clownsteaders (new): expansion [UC town racist fort patrols; Clownstead army force]. Weak: little data.
- Astartes chapters, Imperial remnants, Midnight Lord, World Devourer War Gang, Daemons, Greenskins, Necromancer: relic goals hunt and spread
  [rules/streams/relics.json, docs/LORE_ASTARTES.md].

Lore check (one pass, 02.12) covered the survival rows and the plainly wrong rows; not checked in game.
