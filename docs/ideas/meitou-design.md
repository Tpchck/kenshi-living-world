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
Off-screen fights by strength, faction wars and campaigns, town pools and regeneration, roads, kidnaps, raids, outpost
life, autonomous squads, town machines with workers and hauling, cannibal eating, about 20 AI fixes, formations, texture
and particle budgets, its own control channel for tests (R2; A2; A6).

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
| id | pillar | the idea in play | reads (engine) | acts (engine) | replaces (old) |
|---|---|---|---|---|---|
| director | P1, P3 | factions grow, fight, take and lose places out of sight; before a war the build-up shows: scouts and patrols near the target, prices up | platoon census per faction, towns owned, raid and fight outcomes (`IRaidObserver`, platoon observers), trade (`ITradeObserver`), relation changes | `RequestCampaign`, `SpawnPlatoon`/`SendPlatoon` (scouts, expeditions, settlers), relation deltas, `AddWorldState` | Conductor, Bridge, Deeds, Gov, Probe, Native ws hook |
| siege | P1, P5 | a strong faction besieges a town: columns at the walls, the gate broken, the town taken and re-dressed | director's goal events, campaign and war outcome (`PopulationSystem.Wars`) | campaign assault, `DamageBuilding` on gates, `ApplyTownVersion` (the D1 variants), `DefectSquad` | Siege |
| economy | P1 | towns run short and it shows: prices climb, traders run out of cash, starving towns stop producing; NPCs and the player under one rule | trade and production (`ITradeObserver`, `IProductionHold`), town pools, NPC hunger (`CharacterCold.FedTo`) | `ITradePriceFilter`, production hold, trader money (`Squad.Money`) | Stock, Tempo till and NPC hunger, Town hunger |
| racket | P1, P4 | gangs grow by crime: wanted bosses with real bounties, protection money from small towns, turf taken by force | crimes (`ICrimeObserver`), bounty payments, platoon census of gangs | `CrimeSystem.AssignBounty`, `SpawnPlatoon` with tags, relation deltas, world states | Outlaws, Turf |
| hunters | P2 | outside the walls the weak are prey: slavers, cannibals and bounty hunters on the roads go for the wounded, the lone and the loaded; beast packs follow prey | squads on roads (census), health and load of characters, roads (`Roads`) | contracts and sends (`StartContract`, `SendPlatoon`), `SpawnPlatoon` on road points | Predators, Herds' pack role |
| survival | P2 | squads break and run by their faction's courage, fall back to the nearest friendly town, the knocked-out lie a while | combat and knockouts (`IKnockoutObserver`, hit observers), faction run-away ratios | `Ai.FleeRequest`, mission town, knockout timer | Self |
| surgery | P2 | amputation and butchery as verbs; NPCs maim the defeated; two prosthetic legs may take boots | menu verbs, captives, limbs (`ILimbObserver`) | `AddCharacterMenuVerbs`, `LimbSurgery.Amputate`, one Harmony patch on the boots rule | Cut, Limbs, Native salvage and limb menus |
| fates | P3 | a gang whose boss falls splinters, gets a successor or dies out; survivors and marauders show up where it happened | deaths, captures, uniques' states (`ICharacterDeathObserver`, `HeldState`, `world.Uniques`) | world states, successor uniques, `SpawnPlatoon` of survivors and marauders | GangFate, the aftermath part of Traces and Fates |
| rumors | P3 | people talk about what really happened nearby | `KmmEvents` and engine observers (raids, deaths, town switches) | NPC speech (`DialogueSystem.Say`) | Rumors |
| diplomacy | P1 | treaties, tribute and payments through dialogue | dialogue conditions and effects | `AddDialogueCondition`, `AddDialogueEffect`, relation deltas, money | Diplo, the 88 pay scripts |
| nemesis | P4 | a strong enemy who beat or lost to the player remembers, comes back with a squad, hunts | hits, defeats, deaths around the player's squad | `SpawnPlatoon`, `StartContract`/`SendPlatoon`, squad memory | Nemesis (rival and named hunters) |
| rivals | P4 | the rich field elite guards, factions take the best bar recruits first, relic expeditions walk to lairs and come back armed | faction census and wealth from director, bar recruits (`IRecruitObserver`) | `SpawnPlatoon`, `PopulationSystem.Defect`, sends | Elite, RecruitRace, RelicRace |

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
| The player's fatigue and slowdown (old Tempo) | playtest word 18.12: "remove the fatigue" |
| KMM_Vram, KMM_Harness, font folding, test start | Meitou has texture and particle budgets, its own test channel, its own font path and custom starts |

## Events between features (`KmmEvents` kinds)
`campaign` (director: A attacker faction, B target town), `town_taken` (director's census: A new owner, B town), `siege_end` (siege: A attacker faction,
B town, Value 1 fell / 0 held), `boss_down`
(fates: A faction, B character), `gang_fate` (fates: Text the fate), `bounty` (racket: A character, Value amount),
`shortage` (economy: B town, Text the good), `rival` (nemesis: A lasting id, Text beat/spared/fled at birth, return, death), `expedition` (rivals/director). A feature
adds a kind here when it publishes one.

## Order of the waves
1. director, economy, survival, fates, hunters, diplomacy (no feature waits for another; events are optional inputs).
2. siege, racket, nemesis, rivals, rumors, surgery.
3. The Meitou mods.cfg: plugin mods covered by a port listed with their Workshop ports, plugin-only mods without worth
   dropped, data-carrying ones kept (A6); the build installs KMM_Meitou.
4. Review before the switch, graphics preset for this machine, the owner's launch set-up; the old layers leave the tree.
