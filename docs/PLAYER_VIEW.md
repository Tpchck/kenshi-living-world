# PLAYER VIEW — Kenshi through the eyes of the player

Read on the original engine: what the Lua runtime did is history here; what acts on Meitou is in docs/state.md and docs/modules/meitou/.

What a player of this build meets and feels, in plain words. Only what the repository data or docs/engine/ confirm; a line
without support is not here. Tags follow docs/engine/: [game] seen in a log or save, [code] present in headers/bindings/fcs.def,
data = read from the built world. Tone: docs/decisions/0006. Reader tool: `python -I -X utf8 tools/lore_read.py TEXT [--fcs]`.

## The frame
The player is one warband among many. Everything on screen is real engine state: other squads trade, hunt, flee and capture
without the player (docs/concept.md P1). Outside the walls is dangerous for everyone (P2), the dead and the defeated leave
traces (P3), strong enemies come back (P4), a town is a shelter under pressure (P5).
Source: docs/concept.md pillars; docs/decisions/0004.

## Races (bodies as built, numbers from the built world)
- Greenlander: the most numerous race, farmers; the record calls them aggressive and easily led. hunger 1.00, heal 1.00, bleed 1.00.
- Scorchlander: free-minded, bad with rules and religions, traders and smiths by the record. hunger 0.90, heal 1.10.
- Shek: warrior society, external skeletal plates as natural armour. hunger 1.25, heal 0.80, bleed 0.90, strength 1.10, dexterity 0.80.
- Hive (Worker, Soldier, Prince): drones bred to serve a Hive; free ones wander or hire out; Princes run a Hive. hunger 0.5-0.6,
  Prince bleed 0.30 and max blood 50.
- Skeleton: robots of unknown origin, sentient, "brutally effective warriors". hunger 0, bleed 0.10, heal 2.00, is robot.
- Cannibal: "partially devolved humans" who eat mostly human flesh. hunger 1.00.
Mods add many more races and children's variants; Fishman and Mist are not loaded (docs/state.md).
Source: `lore_read.py <race> --fcs` (RACE records: Greenlander 17-gamedata.quack, Scorchlander 18019, Hive 18960/18961, Cannibal
2603 in gamedata.base; Shek 5276-chareditor.mod; Skeleton 17946, Hive Prince 5346-stick_people.mod).

## Factions (facts of the build, not a whole map)
- The Holy Nation: faith and law. 30 towns in the build, capital Busted Wall (conductor data). Offers bounties, heals strangers,
  not anti-slavery. Ranks run Convert to Hero of Light; the negative ranks include Heathen, Skeleton-Lover, The Devil.
- United Cities: 25 towns, capital Tengu's Vault, offers bounties; ranks Foreigner to General, criminal ranks to Enemy of the State.
  Allied to Slave Traders, Police, Traders Guild; its race list holds Greenlander, Scorchlander, Shek, Skeleton and Hive types.
- Shek Kingdom: 5 towns, capital The Great Fortress, anti-slavery, offers bounties; roams Stenn Desert (43 %) and Spider Plains.
- Traders Guild: capital Resort Island, allied to the Mercenary Guild, Imperial Bank and Guild of Surgeons.
- Tech Hunters: capital Flats Lagoon, 10 towns, anti-slavery; allied to Cyber Punks, Free Traders and Cannibal Hunters.
- Slave Traders: capital Eyesocket, 8 towns including Slave Farm; allied to Imperial Lords, Manhunters, Police; United Cities
  lists them as an ally.
- Skeletons: capital Black Desert City, 5 towns. Dust Bandits: Dust King Tower, roam Shem (24 %). Western Hive: 3 towns.
- Mercenary Guild: no towns of its own, anti-slavery.
Every faction also keeps a relation table, campaigns (raids, revenge, tribute visits) and the regions it roams.
Source: `lore_read.py <faction> --fcs`; data/world_ref.json.

## Hunger
Every race has a `hunger rate` (above); load, running and work at machines raise it, a heavy pack raises it again. Skeletons need
no food.
Source: docs/engine/characters.md "Hunger" [code]; race data above.

## Wounds, blood, limbs
Each body part carries flesh, stun, bandaging and wear; blood loss at a race-specific bleed rate collapses a character, and knock-out runs on a timer. Limbs have four states: original, stump, replaced, crushed. Robot limbs exist in play:
427 characters of the merged world roll them from a limb-replacement table, and the build adds robot limbs to vendors and some
squads. Treatment is first aid, rigging and doctoring; many factions heal strangers in safe towns and between factions.
Source: docs/engine/characters.md "Body parts", "Limbs and robotics" [code]; data-fcs.md 3.4 (427 characters); world.md and
squads-ai.md (heals strangers, 21 factions [game]); docs/state.md (robot limbs on NPC and in packs seen).

## Slavery and capture
People are goods and price tags. The engine tracks slave states (free, slave, escaping, ex-slave), chains and shackles, cages and
prison sentences. Crimes include enslaving, slave freeing, kidnapping, assault, theft and murder; a witnessed crime becomes a bounty
with the faction that saw it. Slave Traders keep a slave farm. In the roaming spawn lists of the biomes bandits weigh about
56 %, slavers 15 % and cannibals 14 % [game]. NPC-vs-NPC captures were seen in the logs (8 in one log of 15-16.11) [game].
Factions differ: some are anti-slavery (Shek Kingdom, Tech Hunters, Mercenary Guild), the Holy Nation and United Cities are not.
Source: docs/engine/characters.md "Capture, chains, slavery", "Bounty" [code]; docs/engine/squads-ai.md:226-227 (captures,
weights [game]); docs/engine/world.md:179 (weights [game]).

## Hiring
Hirable people stand in the world as named characters whose dialogue records read "hire me 5000", "hire engineer", "hire doctor
2500", "Swamp Skeleton for hire 2500"; characters carry a `wages` field. A person joins
the player's squad through the engine's recruit call.
Source: data/lore_audit.json (unique characters, dialogue names); data-fcs.md 3.4 (`wages`); characters.md "Recruit" [code].

## Trade
Shops are traders with a vendor list; price is the base value times the town's goods multiplier times the faction's trade culture
(order unknown). Trade cultures list illegal and forbidden items; some traders buy stolen or illegal goods. In the build, a trader's
cash is capped at 25 000 and an ordinary shop has a fixed till by town class and owner (docs/modules/data/stream-fix.md).
Source: docs/engine/world.md "Prices and law"; data-fcs.md (squad template `buys stolen/illegal`); docs/PLAYER_GUIDE.md:31.

## Building and the base
Production buildings read a map layer (iron, copper) and have states starved, full, normal; storage buildings accept only their
material. Each faction sets a `building cost mult` of its own (Holy Nation 15, United Cities 20, Shek Kingdom 10 in the build's
data). ADR 0004 describes the player's base as starting with a house bought in a faction town; raids on a base come from vanilla
faction campaigns: territorial ones start by chance per day, while campaigns with target characters hunt the player's characters
without needing a base. Mods add renting a house and hiring onto an NPC's workbench (in the build, not yet confirmed in play).
Source: world.md "Buildings", squads-ai.md:148-150 (campaign start [game]); decisions/0004; PLAYER_GUIDE.md; data (`building cost mult`).

## Bars and towns
A town has residents, guards and a bar; bar squads come at a count and a percentage chance, and squads walk to the bar to drink.
About a thousand characters sit in bars. The build's intent (ADR 0004) is that a bar and town staff carry no relic, no T5 armour and no power armour,
and that hostile columns stop at the gate, so fights inside happen only after a breakthrough; this is not yet confirmed in game (docs/state.md).
Source: data-fcs.md (TOWN `bar squads`); decisions/0004 (1027 bar characters); concept.md P5; rules/streams/relics.json.

## Fighting
Weapons deal cut, blunt and pierce damage with armour penetration. Knock-out is its own state with a timer, apart from death, and
a defeated character can be taken (see Slavery). An NPC squad that loses a fight runs, by a faction-wide run-away ratio; weak
bandits avoid a squad equipped clearly better. In the build experience grows twice as fast against an opponent 5 skill levels
higher and almost not at all against one 30 levels lower, so the player grows by meeting rivals (P4).
Source: characters.md "Combat state", "KO", "Flee and surrender" [code]; PLAYER_GUIDE.md ("Paths of growth", flee line);
rules/streams/fix.json:764-765 (the build's override of the skill diff xp constants; vanilla values 10 and 20 in data-fcs.md).

## How the player meets the world
The start is Castaway: three wanted Astartes primarchs (Horus, Angron, Perturabo; big bounties, United Cities and
Holy Nation; numbers in docs/modules/data/stream-castaway.md) on an open plain in Stobe's Gamble (since 30.11), no cats, nobody's hero.
The nearest places are an empty Old Empire storehouse (10.1 km), Expedition 5 (Tech Hunters, 16.6 km), Spring (Anti-Slavers)
and Skinhouse HQ (Skin Bandits, both 17.6 km); the first rivals are bounty hunters. Dangerous regions bring stronger roaming squads, and weather calls for fitting armour. Named
people answer "What is the word on the world?" and "And the strange gear, the relics?", with voices per faction. With the Envoy's Seal,
leaders open a diplomacy talk: non-aggression, trade, alliance, oath, tribute. There are no world phases or cycles (ADR 0018):
the world wakes at about day 2 and then runs on its own consequences.
Source: docs/LORE_CASTAWAY.md ("Where they are"); docs/LORE.md ("Start and player", "No turns"); docs/decisions/0018; docs/PLAYER_GUIDE.md ("Road", "Diplomat");
rules/lore/diplo_lore.json; `lore_read.py castaway`.

## Where the data stops
Not confirmed here and therefore not written: faction histories beyond the records, vanilla quest lines, any price in cats for goods,
the exact hunger and bleed curves, whether the build's mod races (outside the list above) keep their vanilla tone.
