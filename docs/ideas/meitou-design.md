---
topic: the build's world layer on Meitou, designed from the concept (decision 0019 rules 6-8)
status: accepted 18.12; features are built in waves, each confirmed by a headless Meitou run
---
# Living World on Meitou: design

Start: docs/concept.md (pillars P1-P5, rules 1-8) and the rows of docs/final.md. Inputs read 18.12: the module audits
and the Meitou research (state/meitou_audit/A1-A6, R1, R2; their facts move into each feature's doc as it lands).
Benchmark of a modern living sandbox (R1, Kenshi 2 taken as a reference, not literally): factions act without the
player and it shows; consequences persist; build-up before change; one rule set for NPCs and the player; an economy that
pushes back; danger with structure; places with life and memory; a bounded simulation; the world measured, not a log line.
Refused from that list: pressure that scales with the player's wealth or damage (concept rules 2 and 6, ADR refusals).

## What Meitou already does (never rebuilt)
Read in its docs and source (state/harness_src/docs/simulation.md "Off-screen tier", PopulationRoaming.cs, PopulationSystem.cs):
- every squad that travels stays in the world out of sight, with its people, wounds and purse (KeepRoamers, KeepWild); it walks by the
  roads to one of the four nearest towns and back, or patrols round its home, by its own AI package; hostile squads that meet fight it
  out by strength; the wounded heal; towns change their version by world state out of sight;
- campaigns: a war manager per faction, columns, the assault on gates, the retreat; started by itself only against the player's towns;
- bounties on the people of law-abiding victims (the bandit leaders' prices lie in their records), jail, kidnaps, the racket on the
  player's base, town pools and refills, shop stock and tills, town machines, cannibal eating, about 20 AI fixes, formations, budgets
  for textures and particles, its own control channel for tests.
What it has not, and the build is for: nobody sets out on the roads in a new game (it fills them from a save or a campaign); factions
wage no war on each other by themselves; a town falls only by the data's world states; prices do not follow supply; a faction's courage
(`run away ratio of squad size`) is loaded and never read; nobody goes after the weak out of sight; no enemy remembers the player;
a leaderless gang lives on as it was.

## Rules of every feature (engineering; a "no" is a crutch, decision 0019 rule 8)
1. It names the engine event or state it reads (an observer, a census of `world.Platoons`, a town's state) and the engine
   action it takes (campaign, spawn, send, defect, town version, relation delta, bounty, world state, dialogue effect,
   price filter, production hold, flee request). No model of the world beside the engine's: an own number (a faction's
   wealth, a town's store) is allowed only as a decision input read from real events, and its result is an engine action.
2. Observers, not polling. A census, where no observer exists, runs at most once per game hour and spreads its work.
3. Determinism: rolls by `Kmm.Roll` (Rng.Hash with the mod's purpose), no wall clock or `Random` in a decision, no world
   access outside the tick, no static world state; per-world state lives in the feature's system
   (`KmmStateSystem<T>`: saved with the game as JSON).
4. Every engine call it relies on is exercised in a headless run before it counts: the first use logs `first <call> ok`
   or `first <call> failed: <why>` once.
5. Signs: one counters line per feature per game day (`<id> day <n>: <counter>=<v> ...`) and one `acted <lever> ...` line per
   engine action. Proof is in the save or Meitou's own log, our line only points at it (concept rule 5).
6. Config in `config/<id>.json` of the code mod (tunables only); the build's existing data (factions, towns, wealth tables,
   variants) read from the data mods' json through `Kmm.DataFile`. No file writes but the log.
7. Events between features go through `KmmEvents` (per world, pulled in the reader's own tick).
8. No texts that tell the player what to do; English only in game.

## Features
A feature stays only with a gap of Meitou behind it, a pillar it serves and a place on the map where it is met (playtest 18.12). What repeated
the engine was cut on 18.12 (next table).
| id | pillar | the gap in Meitou | what it does, with which lever | where it is met |
|---|---|---|---|---|
| director | P1, P2, P3 | empty roads in a new game; no wars between factions | keeps the people of the roads: patrols and caravans of landed factions by strength, the best squads of the richest, the landless out of the regions' own spawn tables (`SpawnPlatoon`, then the engine walks them); picks wars by strength and distance, scouts first, then `RequestCampaign` | the frontiers: Holy Nation against Shek, United Cities and the gangs; every road |
| siege | P1, P3, P5 | an NPC town never falls to a campaign | counts attackers and garrison at the walls; the stronger takes the town as the data's own version of it (`ApplyTownVersion`); a held siege wears the garrison | towns the data gives a second owner |
| economy | P1 | prices do not follow supply | a town's store moves by real deals and by columns on the way; prices by `ITradePriceFilter`; a shortage is talked of | every shop |
| racket | P1, P4 | the engine's racket asks only the player | a gang's own band goes to a small town for money; paid in real cats it then carries, refused: a raid (`RequestCampaign`) | small towns near the gangs' land |
| hunters | P2 | bands attack whom they meet, nobody looks for the weak | a hostile band in reach goes after the wounded, lone, loaded or rich (`SendPlatoon`, `StartContract`) | everywhere outside the walls |
| survival | P2 | the factions' courage is loaded and never read | a squad under its faction's ratio runs (`FleeRequest`) and goes home | every fight in sight |
| fates | P3 | a gang without its head lives on unchanged | splinter, heir, hunger or end by its level: the faction's reserved world states, which open the data's own squads in the spawn tables and dialogue | the gang's regions |
| nemesis | P4 | nobody remembers the player | the man who beat him, or lost and lived, grows, comes back with men | where they meet |
| rivals | P4 | the player alone recruits and digs | a faction takes a bar recruit first; an expedition brings a relic home from a lair | bars; the ruins |
| rumors | P3 | people do not talk of real news | overheard lines about what the features and the engine report | bars, streets |
| diplomacy | P1 | no treaties | pacts, tribute and debts by dialogue codes | the leaders' seats |
| surgery | P2 | slavers and cannibals leave the defeated whole; no boots on prosthetic legs | the engine's own limb surgery by the winner; the player's knife is the mod Execution | anywhere |

## Dropped (each a crutch of the original engine or without worth; decision 0019 rules 6 and 8)
| part | why |
|---|---|
| Conductor's model battles, roads, cargo, population cycle, relation and core sync | a second world model; Meitou fights, roads and pools are real |
| Fates' model heroes, Herds' migration model, Veterans | invented, never seen in game; real fights leave real survivors |
| Traces as "make model events visible" | spawns standing in for events the old engine could not run |
| Gov load gate, snapshot, Probe, Native watchdog, crash catcher, clock | workarounds of the old engine's fragility; the code mod has threads, save data and isolated faults |
| Town porters, routine bed bias, fence flip; Stock shelf materialisation; Tempo NPC walk, shelves, catch-up | Meitou's towns work and haul themselves |
| Elite special-squad lock, Nemesis debtors, appraisal, brain and talk layer, NPC organ harvest, Diplo duel manager, Predators soul echo | never worked in game (logs: 0 spawns, 0 repaid, never fired) or one data line does it |
| Rumors chronicle file, war gate, town small talk | a file channel and a gate for model events |
| Cut 18.12 as repeats of Meitou: the walk of patrols leg by leg, the elite squads' own walk; bounties on bosses; turf wars beside the director's; hunters spawned near their prey, classes and a danger table of regions; trader tills, production hold, hungry residents; gate damage at the verdict; survivors spawned after a boss's fall; the removal veto of rivals | the engine walks, prices, restocks, breaks gates, keeps squads and spawns by world state itself |
| The long knockout of NPCs | a rule for one side only; the engine has one for all |
| The player's fatigue and slowdown (old Tempo) | playtest word 18.12: "remove the fatigue" |
| KMM_Vram, KMM_Harness, font folding, test start | Meitou has texture and particle budgets, its own test channel, its own font path and custom starts |

## Events between features (`KmmEvents` kinds)
`campaign` (director, racket: A attacker faction, B target town), `town_taken` (director's census: A new owner, B town), `siege_end`
(siege: A attacker faction, B town, Value 1 won / 0 held, Text fell/sacked/held), `tribute` (racket: A gang, B town, Value cats, Text
cats/goods), `boss_down` (fates: A faction, B character), `gang_fate` (fates: A faction, Text the fate), `shortage` (economy: B town,
Text the good), `rival` (nemesis: A lasting id, Text beat/spared/fled at birth, return, death), `expedition` (rivals: A faction, B site,
Text out/back/lost), `pact` and `paid` (diplomacy: A faction, Value cats). A feature
adds a kind here when it publishes one.

## Order of the waves
1. director, economy, survival, fates, hunters, diplomacy (no feature waits for another; events are optional inputs).
2. siege, racket, nemesis, rivals, rumors, surgery.
3. The Meitou mods.cfg: plugin mods covered by a port listed with their Workshop ports, plugin-only mods without worth
   dropped, data-carrying ones kept (A6); the build installs KMM_Meitou.
4. Review before the switch, graphics preset for this machine, the owner's launch set-up; the old layers leave the tree.
