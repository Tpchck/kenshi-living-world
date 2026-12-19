---
topic: build map, layers, owner of each loop, risks
last_verified: 2026-12-18 (layers and loops read from the tree; what is proven in game is only in docs/state.md)
---
# Architecture

## Flow
Third-party mods + our data mods (FCS records) give the engine its world -> Meitou runs it (squads, campaigns, shops, relations, bounties)
-> the code mod reads engine events and state and answers with engine actions. There is no model of the world beside the engine's: an own
number (a town's store, a rival's grudge) is only an input of a decision (docs/ideas/meitou-design.md, rules of every feature).

## Layers
| layer | where | owner doc |
|---|---|---|
| mod chain and merge | tools/build (kmm_build, merge_mods, mods_cfg), rules/load_order.json, rules/excluded_mods.json | docs/modules/data/stream-core.md |
| data streams | tools/streams/*.py + rules/streams/*.json, rules/living.json, rules/synergy.json -> build/KMM_* | docs/modules/data/ |
| data of the code mod | tools/conductor and some streams -> data/runtime/*.json, packed by tools/meitou/build_mod.py | docs/modules/meitou/ |
| code mod | meitou/KMM_Meitou (C#) -> build/KMM_Meitou; one folder of Features/ per feature, registered in KmmMod.cs; switches in config/features.json | docs/modules/meitou/ |
| load order on Meitou | tools/meitou/mods_cfg.py + rules/meitou.json (drop, ports) | rules/meitou.json `_doc` |
| engine pin | one Meitou release in state/meitou_bin/<version>; the code mod builds against it | docs/state.md |
| checks | tools/verify_all.py (offline), tools/meitou/run.sh + run_report.py (headless game) | docs/TESTING_AND_LOGS.md |
| world reference | tools/world_ref.py -> data/world_ref.json, written by every build; `world_ref.py q TEXT` | its docstring |

## Engine calls of the code mod (used in reviews)
- Read: observers and state only.
- Action: a campaign, a spawn, an order to a squad, a town's version, a relation delta, a bounty, a world state, a price filter, a flee
  request. The first use in a run logs `first <call> ok` or `failed`; each action logs `acted <lever>`.
- Patch (Harmony): only where the API has no way; named in the feature's doc.

## One loop, one owner
The engine's own loop comes first; a feature decides only what the engine leaves open; the data rows execute.
| loop | decides | executes (data / engine) |
|---|---|---|
| people of the roads | director | biome spawn tables, faction templates, the engine's off-screen travel |
| wars between factions | director (who, when), siege (the verdict) | campaign records, town versions by world state |
| flight and shelter | survival | faction run away ratios of the data |
| hunting the weak | hunters | spawned bands, the engine's contracts and bounties |
| rival of the player | nemesis | the engine's squads; the synergy revenge campaigns and posters are data of their own |
| gangs and towns | racket (rounds, raids), fates (after the chief's fall) | reserved world states that open squads and dialogue |
| recruits and relics | rivals | bar squads, containers of the ruins |
| trade | the engine's shops and pools; economy for the price only | economy and town streams |
| the world in words | rumors (events of the code mod), synergy reactions (data) | dialogue conditions and world states |
| pacts and debts | diplomacy | KMM_Diplo dialogue |

Index with pillar: docs/modules/README.md.

## Invariants of the build
- A green verify writes logs/verify_ok.json (hash of the build scripts, streams and rules); `kmm_build --install` refuses a changed tree; one
  build or verify at a time (logs/.build.lock); tests may not change rules/, build/ or tools/streams.
- Generated sids never move: registries are append-only, tools/build/sid_lock.py compares a build with the installed mods.
- The same tree gives the same mods, byte for byte.

## Risks
1. Meitou changes fast: the newest release is taken first and faults are fixed forward (0019 point 4); rules/engine_register.json says what it took over from the mods.
2. A record the original engine tolerated can fault or do nothing on Meitou: only a run shows it.
3. A feature proven on short test cadences may never act on the shipped ones: state.md keeps the two apart.

## Levers in data, by mechanic (catalogue; each row needs its own switch and sign)
| mechanic | felt result | lever |
|---|---|---|
| combat growth | a strong rival is the way to grow | CONSTANTS SKILL_DIFFERENCE_XP_RATIO_MULT_BONUS, XP_HIT_*; hunts by DC_SQUAD_SIZE / PLAYER_TECH_LEVEL |
| recognition | a beaten enemy knows you | DC_HAS_TAG LT_DEFEATED_MY_SQUAD_ONCE / LT_SQUAD_LOST_TO_ME_ONCE, DC_MET_TARGET_BEFORE, DC_I_HATE_THIS_GUY |
| revenge without a base | hunts start by dialogue | trigger campaign from a monologue (pattern: vanilla "Noble interrupted by player"); chance per day works only for territorial campaigns |
| medicine | passers-by heal the wounded | FACTION heals strangers, FIRST_AID between factions, doctors in bars |
| hunger | a hungry town shows it | ws "town starving" -> override town; DC_STARVING lines |
| law | each culture has its own bans | ITEMS_CULTURE illegal/forbidden, fences in bars, HUNT_BOUNTIES by region |
| slavery | markets fill with the world's prisoners | Anti-Slaver campaigns on ws "player ally", slave caravan templates |
| trade | prices differ by region | ITEMS_CULTURE trade prices by regional production |
| consequences | after a boss dies the region changes | SQUAD_TEMPLATE ws "boss dead" in homeless spawns |
| bases and raids | the raid matches the base | territorial campaigns by target population / tech level |
| daily life | work by day, bar at night | AI_PACKAGE hour windows |
| travel | the squad speaks of the land | arrival dialog with ws player ally/enemy |
| research | tech is taken from the strong or from ruins | blueprint only + carriers (bosses, ruins) |

Survivors in bars: strength follows the dead leader's tier T1-T4; bar chances 5-8 % common, 2-4 % veteran, 3 % "returners" only at T4; bars of
the 2-3 nearest towns of the leader's region; records: docs/modules/data/stream-living.md.
Reactive World (Shidan, 1358096888) with its FASTR and CATO patches is the only external world overhaul taken: pure data (world states,
override town). Not taken: Realpolitik, Living World, UWE, Genesis, Faction Upgrade, SentientSands.
