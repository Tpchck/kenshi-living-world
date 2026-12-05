> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Law and crime beyond bounty hunting (brainstorm front, 29.11)

Scope: slavery, prisons, sentences, bail, informants, fences, guard corruption, religion enforcement, assassins and
thieves, rackets, vigilantes, justice between NPC factions. Bounty hunting, robbery, harvesting, posters, contraband per
item, smuggler routes and turf are ADR 0013 and are not repeated. Nothing here is built.

Marks: [data] read in the merged data on 29.11; [doc] from docs/vanilla or docs/engine; [guess] not checked.
"Placed N" = squad templates referenced by a town, faction or biome list. Gate = steps of ADR 0011 (1 described,
2 placed in the loop, 3 not already there, 4 not refused, 5 whose side, 6 own system, 7 engine). ASK ALONE = it changes
how the player's characters are treated. Effort S/M/L. Value 1-5.

## What the data holds and barely uses [data]
- Dialogue effects by number of lines using them: FREE_TARGET_SLAVE 1, SLAVES_SELLING 3, PLAYER_SELL_PRISONERS 3,
  PRISONER_BAIL 5, ENSLAVE_CARRIED 5, GIVE_TARGET_MY_SLAVES 6, TAG_ESCAPED_SLAVE 9, SLAVES_BUYING 9, CLEAR_BOUNTY 14,
  REMOVE_SLAVE_STATUS 26, THUG_HUNTER 38, KNOCKOUT 41, ARREST_CARRIED 57, ASSIGN_BOUNTY 121, ARREST_TARGET 248.
- Conditions with no user: IMPRISONMENT_IS_DEATHROW, CAN_AFFORD_BOUNTY. Near none: SCREW_THIS_GUY_OVER 1,
  TARGET_IS_SLAVE_OF_MY_FACTION 6, IMPRISONED_BY_OTHER 14.
- Legal systems: eight (United Cities, Holy Nation, Shek, Tertius, Southern Hive, Shem Residents, Cult of Fluorite,
  Clownsteaders). Mongrel, Flotsam Ninjas, Anti-Slavers, Shinobi Thieves and Swampers have none. 15 faction records
  offer bounties, 80 carry the anti-slavery flag.
- Placed squads by task: law enforcer 487, liberate captives 103, capture slaves 54, confiscate stolen goods 46, police
  free prisoners 43. Only 26 squad templates carry a prisoner list (one of them police or barracks by name).

## Ideas

### 1. The Inquisition on the roads
- Loop, noticed: Holy patrols stop non-humans and prosthetic bearers who are NPCs, beat or shackle them; inquisitors are
  met outside their halls.
- Exists: roaming inquisitor templates are placed only a few times (phoenix-alive roam 3 biome entries, valtena-alive 1,
  plain roam 1 bar list); most inquisitor templates are residents [data]. Condition HAS_ROBOT_LIMBS has 197 users;
  campaign "HN Assault (trigger) race removal" exists [data]. Holy treatment of players: ref/factions-world.md s.4 [doc].
- Lever: data: more biome entries under the existing world states; EV_I_SEE_NEUTRAL_SQUAD lines for non-player targets
  (race, robot limb) with arrest or attack. Arrest of an NPC target is unproven (ADR 0013, recognition).
- Risk: thins travellers near Holy land; new records. NPC targets only; any change to the player's lines ASK ALONE.
- Sign: non-humans in Holy cages or shackles in a save; inquisitor platoons in Holy biomes.
- Gate: 1-4 ok, 5 NPC, 6 ok, 7 open (NPC arrest). Effort M. Value 5.

### 2. Abolitionists hunt where the columns walk
- Loop, noticed: slaver caravans are ambushed on their own routes; freed people appear; slaver ground is contested.
- Exists: "Slaver caravan" has 10 town roaming and 5 biome entries; "Anti-slaver warrior patrol" 2 biome and 1 bar entry;
  "Patrol map antislave" holds liberate captives [data]. The chronicle already says "struck a slave column" from a dice
  roll with no squad behind it (KMM_Conductor_World, slaves_freed) [read in code].
- Lever: data only: biome entries for anti-slaver patrols in the slaver biomes, same Tinfist / Longen states. The
  abstract line is then replaced by a read of real squads (idea 6).
- Risk: slave supply drops, caravan wipes (respawn covers). Low crash risk.
- Sign: former-slave state on characters far from the player; anti-slaver and slaver platoons in one zone.
- Gate: 1-7 ok (new game). Effort S. Value 5.

### 3. Holy slavecatchers put on the map, Rebirth convoys seen
- Dropped 01.12 (lore check): the template is a Rebirth resident already (housemate of the garrison 49395); nothing in data supports a roaming catcher.
- Loop, noticed: escapees on Holy land are chased; convoys empty local cells toward Rebirth and can be broken.
- Exists: "Holy Slavecatchers" has no town or biome entry (only a housemate link); "Holy Prisoner Caravan" 6 entries,
  "Holy Rebirth Caravan" 1; packages "Holy Slaver grab all the local prisoners" and "deliver to work camp" [data].
- Lever: data: biome entries under the Phoenix state.
- Risk: the template lacks a faction link, check how a spawn assigns one [guess]; catchers also take an escaped player
  more often -> ASK ALONE on frequency.
- Sign: Holy slave platoons carrying captives in a save.
- Gate: 1-4, 6, 7 ok; 5 ask on frequency. Effort S. Value 4.

### 4. Escaped slaves go somewhere
- Loop, noticed: runaways walk toward Spring, the Flotsam village, Mongrel or Shek ground instead of only looting where
  they spawn; havens fill; catchers follow.
- Exists: many escapee spawns (Escaped holy servants 13 biome entries, Holy Nation slave escapees 12, UC escaped slave 6)
  on "Patrol map (short range) LOOTING" [data]; Mongrel takes escapees [doc]; town-to-town travel is vanilla.
- Lever: data: a travel package for part of the escapee templates. Off-screen travel of that package is proven
  (engine/npc-control.md); which towns it picks is a guess.
- Risk: starving squads die on the way (accepted tone); haven growth unverified.
- Sign: escapee platoons in or near haven towns in a save.
- Gate: 1-6 ok; 7 open (destination pick). Effort S. Value 4.

### 5. Cells are not empty
- Loop, noticed: police posts, barracks and bandit holds have prisoners with a face: talk, buy, free (a crime), watch
  them run when guards fall.
- Exists: squad template prisoner list used by 26 templates; opportunistic escape packages ("Prisoner (opportunistic)",
  "captured NPC") used by only 2 squads [data]; freeing prisoners is a vanilla crime [doc].
- Lever: data: prisoner lists on police and barracks templates, drawn from existing bandit and escapee characters with
  the opportunistic package.
- Risk: population and save size; police may loop on escapers [guess].
- Sign: caged NPCs in town posts in a save; escape lines.
- Gate: 1-4, 6 ok; 5 NPC; 7 open (do listed prisoners land in the building's cages). Effort M. Value 4.

### 6. The chronicle reports only real chains
- Loop, noticed: "taken by slavers", "escaped", "set free" name people who are really shackled, gone or back.
- Exists: KMM_Fates gives heroes an abstract enslaved state with a 15-40 day timed escape; Conductor emits slave_raid and
  slaves_freed by chance [read in code]. isSlave and getMySlaveOwner are already used by Traces [doc engine/characters].
- Lever: runtime: read slave state of loaded and persistent squads; model rolls stay silent, events come from state.
  One loop, one owner (concept rule 4).
- Risk: pcall discipline; unloaded characters may be unreadable [guess]; fewer lines.
- Sign: a chronicle line that matches a slave-state character in the save.
- Gate: 2-6 ok, 7 open (unloaded read). Effort M. Value 3.

### 7. The camp rises when the master falls
- Loop, noticed: after a slave master is dead or jailed his camp swaps to a revolt variant: fewer guards, armed workers,
  or the camp held by escapees.
- Exists: world states drive town variants [doc factions-world s.3]; named slave masters (Grande, Haga, Wada, Ruben)
  [data]; escape-together packages [data]. Existing overrides of the slave camps: not checked.
- Lever: data: town override + world state using existing escapee squads.
- Risk: override on a loaded town; a held prisoner of the player inside. New game.
- Sign: camp owner or residents changed in a save after the master's fall.
- Gate: 1 open (read camp overrides first), 2-6 ok, 7 vanilla mechanism. Effort M. Value 4.

### 8. Patrols free their own from raiders
- Loop, noticed: a patrol breaks a cannibal or slaver cage to take back its people.
- Exists: liberate captives on 103 placed templates (bandits, hive, skeletons, Anti-Slavers among them); no task targets
  own captives only [data; check/npc-connections.md].
- Lever: data: add the goal to some Shek and Holy road patrols.
- Risk: they may free anyone, the player's prisoners too (unverified) -> ASK ALONE.
- Sign: freed members back in a patrol after a raid.
- Gate: 1-4 ok, 5 ask, 7 open (task scope). Effort S. Value 3.

### 9. Purification: a caged heretic does not just sit
- Loop, noticed: in Holy strongholds a caged heretic can be put to death; Holy captivity becomes a countdown.
- Exists: task "Cannibal kill random prisoner when full" (131 templates), "beat a random cage occupant"; Pole of
  Execution and Crucifix buildings are only in player research; condition DEATHROW unused [data].
- Lever: data: the existing kill task on one or two Holy resident templates.
- Risk: kills the player's caged characters -> ASK ALONE (ADR 0013 rule); unique prisoners lost, world states flip.
- Sign: dead NPC in a Holy cage.
- Gate: 5 ASK ALONE, 7 open (task outside eater squads). Effort S. Value 3.

### 10. Ransom from raiders and slavers
- Loop, noticed: a captor boss names a price for a held squad member; money is a second way out beside the lockpick.
- Exists: bail window action on 5 lines (police, inquisitor, Shek); buying a slave free at slave shops [doc]; condition
  IMPRISONED_BY_TARGET, 32 users [data].
- Lever: data: the bail window action on boss talk lines gated on that condition.
- Risk: whether the window works for a faction without a legal system is unverified. Player side: ASK ALONE. It is not a
  surrender action.
- Sign: member freed with money gone in a save.
- Gate: 1, 2, 6 ok; 5 ASK ALONE; 7 open. Effort S. Value 3.

### 11. Guards for sale
- Loop, noticed: in poor or half-ruined towns a guard who catches you sneaking, or finds drugs, can be paid off.
- Exists: "traitorous shopguard bribe" sits only in an unused test package; "Bribe guard intruder shoo --DISCARD--" is
  referenced by nothing; "Drug bust bribe" works on Empire gate guards; "UC extortion rogue" lines exist [data].
- Lever: data: attach the written lines to guard templates of malnourished town variants and swamp towns.
- Risk: a new way out of crime for the player -> ASK ALONE; repeat interrupts need a temporary chance and limit.
- Sign: money taken and no bounty added.
- Gate: 1-4, 6 ok; 5 ask; 7 data. Effort S. Value 3.

### 12. Rackets collect from NPC shops
- Loop, noticed: gang members walk into a shop or bar and demand the "package"; it can end in a fight with guards; swamp
  and border towns feel owned.
- Exists: "swamper gang protection money collection" (target is a trader, in town) on Swamper Gang Member; Stone Rat and
  Black Dog extortion lines and campaigns aim at the player; the Outlaws module runs an abstract racket [data; doc
  underworld-economy].
- Lever: data: copies of the shopkeeper line for Stone Rat, Black Dog and Hound squads that already walk towns; later the
  Outlaws racket reads the same owner (one loop, one owner).
- Risk: town fights, dead traders; the vanilla line's effects are attack and go home only.
- Sign: the line in a town log; dead gang member or trader in a save.
- Gate: 1, 2, 4-6 ok; 3 partly there (extend); 7 open (line seen firing). Effort S. Value 4.

### 13. Wanted slavers, wanted liberators
- Loop, noticed: slaver caravan captains carry a Shek bounty, abolitionist captains an Empire one; road hunters (ADR 0013
  stage 1) get real prey.
- Exists: CHARACTER bounty amount and bounty factions fields [doc bounty-data]; Tinfist is already wanted [doc]; Shek
  offers bounties and is anti-slavery [data].
- Lever: data on caravan bosses and anti-slaver patrol leaders (not the unique world-state bosses).
- Risk: more bounty income for the player by the vanilla road; relations effect of a hand-in applies.
- Sign: a bountied caravan boss caged in a town.
- Gate: 1, 2, 4, 6, 7 ok; 3 check existing random bounties first. Effort S. Value 4.

### 14. Mob justice where there is no law
- Loop, noticed: in lawless or starving towns armed locals answer theft and assault themselves: beat, cage.
- Exists: vigilante dialogues (thief, assault, looter) in a package with 18 users; Vigilante Chief in 4 override
  templates; witness events 41-43 carry 36-40 dialogues each [data]; civilian witnesses in check/npc-connections item 4.
- Lever: data: the vigilante dialogue package on residents of gang and malnourished variants.
- Risk: the player's crimes there gain a reaction -> ASK ALONE; chain brawls.
- Sign: a thief NPC caged in a lawless town.
- Gate: 5 ask, 7 data. Effort S. Value 3.

### 15. The informer in the bar
- Loop, noticed: pay a bar informer for a map or lead: a gang hold, a slaver camp.
- Exists: character "Informant" sits in one Empire peasant bar squad with no dialogue of its own; "Snitch" is unplaced;
  dialogue lines can give items; map items exist [data].
- Lever: data: talk lines with take money + give item (map), more bar entries. A live "where is X" needs runtime text
  change (unproven).
- Risk: low; texts must name only places that exist (lore check).
- Sign: map item bought, in the inventory.
- Gate: 1 open (what map sellers already offer), 2 weak unless tied to bounties, 3 check. Effort S. Value 2.

### 16. Snitches who raise the alarm
- Loop, noticed: certain low-lives recognise a wanted face and shout for the guards; a seedy bar is not safe at a high
  bounty.
- Exists: recognition thresholds per character type [doc recognition]; "Thug extorts bounty" already blackmails a
  bountied player [data].
- Lever: data: bounty-spotted lines with crime alarm on informer characters; same for NPC targets.
- Risk: player treatment -> ASK ALONE; NPC targets unverified.
- Sign: arrests inside bars.
- Gate: 5 ask, 7 open. Effort S. Value 2.

### 17. Cells sold into chains
- Loop, noticed: slaver caravans collect from Empire police cells; a petty criminal ends on a farm; the convoy can be
  broken.
- Exists: "gather slaves from cages if it is an export town" in the work-camp delivery package (16 caravan templates);
  police handing prisoners to Slave Traders is described [data; doc slavery].
- Lever: data: which towns count as export towns, caravan routes. First read in saves whether it already happens.
- Risk: takes the player's jailed characters (vanilla can) -> ASK ALONE.
- Sign: a jailed NPC becomes a caravan's slave between two saves.
- Gate: 3 maybe already there. Effort S to read, M to change. Value 3.

### 18. Assassins with a job
- Loop, noticed: killers go for named heroes and gang chiefs; the region talks about it.
- Exists: "Wandering Assassin" 10 biome entries with ordinary travel, no target; assassination-failed event has 32
  dialogues; Nemesis and Fates keep named people [data; read in code].
- Lever: runtime persistent squad with a target town (spawn proven, arrival never seen); no killer event, so the outcome
  is read from the target's handle.
- Risk: save growth, travel unseen; must not exist only for the player (rule 2).
- Sign: hero death or capture next to an assassin platoon.
- Gate: 1 open (assassins not described), 7 open. Effort L. Value 2.

### 19. Thieves' guild cover
- Loop, noticed: Shinobi members are left alone by town bullies and extortioners; losing standing ends it.
- Exists: paid rank and half-price fences [doc]; Town Thief and Thieves Guild templates; bully lines with the thug-hunter
  action; IS_ALLY condition [data].
- Lever: data conditions on bully and extortion lines. No hiding bonus: recognition is engine-only.
- Risk: player side -> ASK ALONE.
- Sign: only an absence; weak.
- Gate: 2 weak, 5 ask. Effort S. Value 1.

### 20. Abolitionists strike off the chains of those they meet
- Loop, noticed: Anti-Slaver, Flotsam or Mongrel squads clear the slave status of NPC runaways they meet; some walk on
  with them.
- Exists: remove-slave-status on 26 lines (Grey among them); ex-slave-spotted event has 15 dialogues; squad merge action
  [data].
- Lever: data: see-neutral-squad line from abolitionist squads to escaped NPCs with remove status and temporary ally.
- Risk: NPC-to-NPC effect unproven; the player's own route to Grey stays as is.
- Sign: ex-slave NPCs inside abolitionist platoons.
- Gate: 1-6 ok, 7 open. Effort S. Value 3. Pairs with 2 and 4.

## Not proposed
Surrender or mercy actions and killer events (refused). A trial scene: no engine object found; sentence length is an
engine formula [doc]. Per-town law: law belongs to a faction. A legal system for the free factions: havens would become
police states and the player's own crimes there would change.

## Rank (top 5)
1. Abolitionists hunt where the columns walk (2): data only, visible, feeds P1-P3.
2. The Inquisition on the roads (1): religion enforcement the world shows; one engine proof (NPC arrest) first.
3. Escaped slaves go somewhere (4), with 20: chains, flight and haven become one loop.
4. Rackets collect from NPC shops (12): a written line already does it; extend it to the other gangs.
5. Cells are not empty (5): fills prisons, gives rescue and escape something to act on.

Close behind: wanted slavers and liberators (13), Holy slavecatchers placed (3), camp revolt (7).

## First reads before any task (passive)
Saves: who is caged where; slave state of NPCs; whether caravans take from police cells; what Holy convoys carry. Data:
slave camp town overrides; how the slavecatcher template gets a faction; conditions that let the shopkeeper line fire.
