> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Ideas: the natural world (creatures, weather, terrain, ruins, regions, travel)

Brainstorm of 29.11 (playtest word). Nothing here is built. Marks: [data] read from the current build data (vanilla, mods and
KMM streams applied) or `data/regions.json`; [doc] from docs/; [guess] not checked. "Gate" = the ADR 0011 steps; "open: N"
means step N still has to be passed. Effort S/M/L, value 1-5. Nothing re-proposes the refused list (docs/decisions/README.md):
no ore depletion, no night windows to strengthen nights, no scaling, no spawns made for the player.

## What the data says (read 29.11)
- 315 ANIMAL_CHARACTER records, 77 BIOME_GROUP, 64 WEATHER, 52 SEASON [data]. No animal carries a bounty (all "bounty
  amount" 0, no "assigns bounties") [data].
- About 320 squad templates carry a non-zero "blood smell mult" (4.0 on 172 of them); the rest are 0 [data].
- Herbivore-only squads are a small part of roaming spawn weight: 0-2% in Great Desert, Stenn, Heng, Bast, Okran's Pride,
  Spider Plains, Ashlands, Deadlands, Cheaters Run, Gut, Iron Valleys; humans are 84-94% in the first five of these
  [data; approximate: classed by animal name, a herd led by a human counts as human].
- Time-weighted weather from season records: acid 100% Deadlands and Iron Valleys, 50% Sonorous Dark, 44% Cheaters Run and
  Forbidden Isle, 31% Burning Forest; dust 100% Purple Sands and The Eye, 62-86% in several deserts; about half of the
  regions have no acid, dust or rain weather type [data; affect type of the WEATHER record only. Gas and burning come from
  EFFECT records: gas in ash flakes, black desert, fog islands and Deadlands gas rain; burning in steam vents, fire twisters,
  sky beams and lightning].
- Most regions have one season [data].
- Regions with no nest entry: Central, Crabby Islands, Desert, Empire, Sniper Valley, Venge [data].
- Of 46 unique animals, only The Beak of Venge, three Mech Leviathans, Matsukaze and "Subject - Prototype MkI" are in
  roaming spawn lists; most others are residents or bar squads of lair, ruin and town records [data].

## Ideas

### 1. The smell of a battle moves squads
- Loop / noticed: P1-P3. After a road fight, looters and starving bands turn up at the site; caravans and herds swing away
  from it. The aftermath becomes a second event.
- Exists: SQUAD_TEMPLATE "blood smell mult"; the field text in the game's definitions: attraction to the smell of blood and
  death, 1 moderate, about 4 very strong, negative makes the squad avoid dangerous zones (docs/vanilla/ref/ai-packages-data.md
  section 7; fcs.def says it is mainly for animals) [doc]. Positive on wolves, Beak Things and others; negative on goat, Garru, bull and a few nomad squads [data].
  Of 533 human squads in roaming lists 512 are at 0; of 69 trader squads there 68 are at 0 [data].
- Lever: data only: negative on traders, caravans, civilians and refugees; +1 to +2 on looters and hungry bands that already
  carry the corpse-looting task [data]. Military unchanged.
- Risk: no crash path known (a vanilla field; the addSmell call is not involved). Caravans could shun towns after sieges.
  Looters may reach the site of the player's own fights, as of anyone's.
- Sign: in saves, trader squads away from fresh fight sites; fate and rout log lines followed by looter squads nearby.
- Gate: open 1 (strength in game and effect on unloaded squads unmeasured). Effort S. Value 5.

### 2. When a master falls, the wild takes the land back
- Loop / noticed: P3, P2. A boss dies or is jailed; later his region has packs and herds where his patrols walked.
- Exists: world states gate roaming squads (361 of 809 roaming squads carry one; 36 animal-only templates are state-gated,
  among them Forbidden Isle bulls and robot spiders) [data]. Stream living already gates survivor squads on a boss's state
  (tools/streams/living.py header) [data]. Vanilla: Deathyards grow after a Hive queen falls; cannibals expand if Tengu dies
  (places-creatures.md 7, 8) [doc].
- Lever: data: copies of existing animal squads, gated on "boss dead or imprisoned", added to that faction's roaming
  regions; only species already listed in the same or a bordering region.
- Risk: low (known spawn path); spawn budget. Check each pair of boss and species against data and lore first.
- Sign: after a leader's death, the gated animal template appears among that region's squads in the save.
- Gate: open 2 (which bosses and regions; never inside towns). Effort M. Value 5.

### 3. A food chain: prey where there are only people
- Loop / noticed: P1, P2, food loop. The player sees herds, sees predators and bandits go for them, finds carcasses.
- Exists: herbivore-only squads are 0-2% of roaming weight in several large regions (above) [data]; vanilla keeps goats and
  Garru as the usual hunting food (places-creatures.md 7) [doc].
- Lever: data: modest herd and family weights, only in regions where the vanilla list or a source already puts that
  species; keep the negative smell value they carry.
- Risk: takes share from hostile squads; measure shares before and after. More free meat eases early hunger: check against
  the intended hardness.
- Sign: herd templates among the squads of those regions in saves.
- Gate: open 1 (per-species table from vanilla files, not from the merged build). Effort M. Value 4.

### 4. Make the migrating herds real or silent
- Loop / noticed: P1, P3. Today the chronicle can say herds moved or hunters brought meat and prices fell when no creature
  ever existed there.
- Exists: KMM_Herds emits herd_move, herd_pred, herd_hunt and herd_glut and raises town food stock for every herd on its own
  route model (build/KMM_Conductor/scripts/init/KMM_Herds.lua, day step), while squads are requested only within near_r
  (45000) of the player [data: code]. Course point 2 (no own world model) and concept rule 5 (proof in the save) [doc].
  docs/vanilla/check/our-changes-vs-map.md C26 marks it DIVERGES.
- Lever: runtime: price glut and news only for a herd or hunter group that was materialised and is still alive in Traces;
  or hand the loop to data (idea 3) and keep the module as the reporter of what exists (one loop, one owner).
- Risk: runtime edit, main-session review; fewer events. Not a switch-off.
- Sign: every herd line in logs/herds.log pairs with a persistent squad that is also in the save.
- Gate: open 7 (check that Traces exposes the alive state for these roles). Effort S-M. Value 4.

### 5. Beast hunting as an NPC trade
- Loop / noticed: P1, P2. Parties with polearms and packs fight beasts away from the player, come to town loaded, sometimes
  do not come back. Polearms already counter beasts (docs/vanilla/map.md 3) [doc].
- Exists: herds.json lists 3 hunter squads [data]; the vanilla counter to cannibals is a hunter group with dogs [doc].
  AI_TASK "loot animals job" exists and no AI package in the build uses it [data]; whether the engine runs it is [guess].
- Lever: data: relations between existing hunter or nomad factions and wildlife factions so their ordinary "attack enemies"
  fires; roaming entries in beast regions; polearms through the wardrobe-by-role path. Butchering waits for proof of the task.
- Risk: relations live in the save (new game); a wildlife faction may also own farm dogs or pack animals: check each.
  The player's own animals must not become targets.
- Sign: hunter squads with beast hides or meat in the save.
- Gate: open 1 and 7. Effort M. Value 4.

### 6. Wild country has its own owners: check who owns each beast
- Loop / noticed: P1, P2. Whether packs, herds and spiders fight each other and passing people, or walk past each other,
  is decided by faction relations.
- Exists: wild roaming weight is split over many animal factions: Herbivore, Old Machines, Spiders, Wildlife, Goats, Crabs,
  Land Bat, Wild Bulls, Skimmers, Wolves, Gorillos, Gutters, Raptors, then mod factions (Tyrants, several hyena and wolf
  factions, Moss Crabs, Carrion Crawlers, Crop Lice) [data]. Their relation table has not been read for this note.
- Lever: data: an audit table (animal faction against animal and human factions); mod beast factions aligned with the
  nearest vanilla one where a blank makes them harmless or makes herds hunt. Base for ideas 3 and 5.
- Risk: relations live in the save (new game). Pets and pack animals must stay with their owners.
- Sign: beast-against-beast and beast-against-NPC fights in saves (dead animals far from the player).
- Gate: open 1 (read the table first; there may be no gap). Effort S audit. Value 3.

### 7. Creatures that exist but never appear
- Loop / noticed: world variety; new things met far from towns.
- Exists: animal records used by no squad: Furbone, Great Direwolf, Houndmaster's Hound, Enraged king, Waste Prowler, Wraith
  Stalker, one Cage Beast record, Skimmer Hatchling, two "Defense" devices [data]. Unique animals with no town, faction or
  biome reference to their squads: Titus, Barnabus, Mr Gigantus, Furbone, Jester, Deimos, Marbas, Maverick, Akita, Enraged
  king, Waste Prowler [data; some may arrive through dialogue, campaigns or game starts: unchecked].
- Lever: data: a lair or nest resident slot in a matching region for those proven unreachable; leave companions of named NPCs.
- Risk: third-party records are only referenced from KMM data, never edited; unused records may carry broken meshes or
  animations (crash when first loaded). Check each against data and lore.
- Sign: the creature's template among zone or squad records of a save.
- Gate: open 1 and 3 (reachability by dialogue, campaigns, starts). Effort S audit, M placing. Value 3.

### 8. Free camps on the long crossings
- Loop / noticed: travel, P1, P2. A fire and a few herders in empty country: a place to stop, and a soft target others raid.
- Exists: vanilla has the Goat Herder's Camp as a free resting spot, and nomads pass through 21 regions
  (places-creatures.md 8) [doc]; package "Goat Herder camp" makes a squad settle outdoors
  (docs/vanilla/ref/ai-packages-data.md) [doc].
- Lever: data: a few herder or nomad camp squads with that package in long empty crossings. Whether a roaming squad with it
  builds anything a traveller can use is unproven; placed camps would need level data (heavier).
- Risk: spawn budget; camps in hostile country die at once (acceptable if seen).
- Sign: herder squads standing in place in remote regions of a save.
- Gate: open 1 and 3 (what the existing nomad squads already do). Effort M. Value 2.

### 9. Beasts grow older and bigger far from walls
- Loop / noticed: P2, travel and training: near towns young animals, in remote regions full-grown ones. One rule for
  everyone; nothing follows the player.
- Exists: age is an animal's level (health, strength, size, speed) (places-creatures.md 7) [doc]; the third number of a
  squad's animal link is the age, 100 adult, 0 baby (fcs.def, SQUAD_TEMPLATE animals) [doc]; 70, 90 and 100 are in use
  [data]. Concept rule 6 does the same for gear; stream relics already grades human squads by region danger.
- Lever: data: that value per squad; where one template serves near and far regions, a cloned template.
- Risk: easier hunting near towns (intended); clones add records.
- Sign: build report of values by region; animal sizes in play.
- Gate: open 2 (which regions count as near). Effort M. Value 3.

### 10. Seasons for regions whose sky never changes
- Loop / noticed: weather and travel: windows to cross, bad weeks to wait out, wind power that varies.
- Exists: 14 regions have one season holding one weather (Swamp, Ashlands, Deadlands, Purple Sands, Black Desert, Outlands,
  Iron Valleys and others); 8 regions already list several seasons, Skinner's Roam three [data]. SEASON carries a weather
  strength minimum and maximum [data].
- Lever: data: a second season built from WEATHER records the region family already uses, or the same weather at lower
  strength. Region identity stays (Deadlands remain acid).
- Risk: changes what a base there needs (a world fact, not a game option). Weather state is in the save.
- Sign: two season names over game weeks in one region of a save.
- Gate: open 2 (name the loop per region; nothing where it is only looks). Effort M. Value 3.

### 11. NPCs wait out the worst weather
- Loop / noticed: P1, travel: squads we lead reach a roof when acid or dust hits; roads empty, then fill.
- Exists: weather is readable from Lua, not writable (docs/engine/world.md, Weather) [doc: code only, not seen in game];
  KMM_Self already gives shelter orders. NPC gear against hazards is NOT a gap: of non-immune roaming humans in sampled acid,
  dust and gas regions 82-100% list at least one protective item (listed, not proven worn) [data].
- Lever: runtime behind a first-call probe, only for squads the runtime already orders.
- Risk: an untraced call can crash; our order competes with vanilla packages. Animals take no weather damage [doc].
- Sign: log: weather type read, shelter order, the squad in a town during the storm.
- Gate: open 7. Effort M. Value 2.

### 12. Beasts that raid fields
- Loop / noticed: P1, P2, farm loop: raptors and hungry herds go for crops, farm guards fight them.
- Exists: task FIND_CROPS_TO_EAT reaches only 2 roaming squads ("wild pack beast herd", "wild goats ravenous horde")
  [data]; raptors eating crops and hemp counts as a crime to NPCs [doc].
- Lever: data: the crop-eating package on River and Swamp Raptor groups in their own regions.
- Risk: it reaches the player's farms too: ASK ALONE.
- Sign: animal squads beside NPC farms in saves; farm guard fights.
- Gate: open 5. Effort S. Value 3.

### 13. Blood hunters region by region
- Loop / noticed: P2: in some wilds a bleeding party is tracked, in others nothing reacts.
- Exists: 14 packages carry smell hunting, on 102 roaming squads [data]. The share of predator roaming weight with it
  differs: Burning Forest 100%, Purple Sands 91%, The Hook 59%, Okran's Pride 25%, Leviathan Coast 18%, robot-heavy
  Ashlands 4% [data; rough animal class]. Vanilla ships it as two "Blood Hunter" packages [doc]. Each animal record also
  has "smell blood", the threshold in roughly corpses before hunting starts, and "smell eggs" (fcs.def) [doc]; many beasts
  have 0 [data]. Pairs with idea 1.
- Lever: data: the day or nocturnal Blood Hunter package for living pack predators that lack it; robots stay as they are.
- Risk: an injured player squad is found more often, like anyone. Harder travel. No night strengthening intended.
- Sign: predator squads at fresh fight sites.
- Gate: open 2 (list predators per region; some mods may leave it off on purpose). Effort S. Value 3.

### 14. Birds as the far warning
- Loop / noticed: travel: circling birds tell a careful traveller where something big walks, and he can route around.
- Exists: ANIMAL_CHARACTER "bird attractor" on only 8 records (Leviathan kinds, Swamp Turtle, Cleanser Unit, others), 6
  WILDLIFE_BIRDS records [data]; fcs.def gives the same link to buildings and map features, with radius and bird count [doc].
- Lever: data: the link on large predators and unique beasts, and on KMM-owned camp or nest buildings (flocks over a
  cannibal yard or a den). On an animal it follows the live creature; it does not follow corpses [guess].
- Risk: small; drawing cost with big packs.
- Sign: only visible in play; no log or save sign (weak).
- Gate: open 2 (close to looks). Effort S. Value 2.

### 15. The knocked-out are food
- Loop / noticed: P2, consequences: a lost fight against some beasts is not safe just because the squad is down.
- Exists: task EAT_A_RANDOM_KO_BODY has no carriers (docs/vanilla/ref/ai-packages-data.md task table) [doc]; Beak Things
  already go for the downed, raptors and Bonedogs only for corpses [doc].
- Lever: data: the task on chosen pack predators.
- Risk: changes how the player's squad dies: ASK ALONE. More dead NPCs means less capture and rescue.
- Sign: eaten NPCs in the fate log.
- Gate: open 1 and 5. Effort S. Value 2.

### 16. Work parties where the riches are dangerous
- Loop / noticed: P1, P2, economy: miners and gatherers go into rich bad ground with guards; bandits and beasts get someone
  to hunt besides travellers.
- Exists: 25 ENVIRONMENT_RESOURCES records set ore, farm and water per region (rich-but-no-food Pits, uninhabitable) [data];
  mods add quarry workers [data]; looting patrols already prospect (stream behavior).
- Lever: data: roaming work squads with a travel-and-work package near rich remote ground. Whether roaming NPCs use resource
  nodes away from a town is unproven. Ore does not run out (refused, not touched).
- Risk: spawn budget; idle workers that do nothing visible.
- Sign: worker squads in remote regions carrying ore.
- Gate: open 1 and 3 (what vanilla town miners already do). Effort L. Value 2.

## Looked at: no gap, or not proposed
- Hazard protection of roaming NPCs: mostly present (idea 11) [data].
- Region arrival lines: only The Desert, Akakus and Rim Sands lack them [data].
- Corpse eating by roaming squads: widely present (109 roaming squads); corpse looting too [data].
- Trophies from legendary beasts: already there. Their death items carry unique goods (King Gorillo claws 10,000 each, Great
  White skin and claws, Primeval and Violet skins 5,000, Horn of the Megaraptor, AI Core from The Beak of Venge, Pelt of the
  Blackhound valued 150,000) [data]. Open side note: that pelt's value is far above ordinary shop cash; price against the
  money rules belongs to the economy front.
- Lairs changing hands when a legendary beast dies: no support. The world-state condition "NPC is / is NOT" takes a
  CHARACTER only (fcs.def), and no world state in the build names an animal [data]. "town okay" and human leaders remain
  (idea 2).
- Animal bounties: no animal record carries one; whether a payout would work is unknown.
- Nest counts and refill: a game setting (nest multiplier) and vanilla refill; not touched.
- Ore depletion, night windows to strengthen nights, scaling to the player: refused.

## Open checks before any of this becomes a task
- Species and region pairs (ideas 2, 3, 7, 9): check them against region owners, residents and spawn lists, and the build's lore.
- Shares above were computed over the merged build with an approximate animal class; recompute per species before data.
- In-game strength of "blood smell mult" and its effect on unloaded squads (ideas 1, 13).

## Top 5
1. Idea 1, battle smell moves squads (one vanilla field, small, turns every fight into an aftermath).
2. Idea 2, the wild takes back a fallen master's land (proven spawn gating, lasting consequence).
3. Idea 4, herds real or silent (removes events with nothing behind them).
4. Idea 3, prey where there are only people (the base the other creature loops stand on).
5. Idea 5, NPC beast hunters (NPC-against-beast life away from the player).
