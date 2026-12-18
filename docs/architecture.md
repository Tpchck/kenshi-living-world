---
topic: build map, call classes, owners of each loop, risks
replaces: the early core architecture note (in git history, commit 5f40079)
last_verified: 2026-12-05
---
# Architecture

## Flow
Data (FCS records in 21 KMM_* mods, about 16 of them carrying data records (the others are Lua-only: Conductor, Native, Rumors, Stock, Tempo), over the merged mod load order (count: README.md)) give the engine its world → the engine runs it (squads, campaigns,
shops, relations, bounties) → the Lua runtime (~40k lines under build/, tests in `_dev` included) and KMM_Native read engine state and pull vanilla levers.
A module decides with its own logic; the engine executes (docs/decisions/0001, docs/concept.md rules 1–5).

## Call classes (used in reviews)
- R0 read: engine state only.
- LV vanilla lever: relations (delta), AI package, campaign, bounty, world state, speed, run away.
- OBJ object change: items between inventories, squad spawn, faction or name change. A new OBJ call needs a review and a probe.
- OWN own numbers the engine does not have (Conductor model). Allowed as a decision input; its result must go through LV or OBJ.

## Layers
| layer | where | owner doc |
|---|---|---|
| mod chain and merge | tools/build (kmm_build, merge_mods, mods_cfg), rules/load_order.json, rules/excluded_mods.json | docs/modules/data/stream-core.md |
| data streams | tools/streams/*.py + rules/streams/*.json, rules/living.json, rules/synergy.json | docs/modules/data/ |
| runtime modules | build/KMM_*/scripts/init/*.lua, switches in rules/features.json `runtime_off` | docs/modules/runtime/ |
| native plugin | tools/cpp/kmm_native → build/KMM_Native/KMM_Native.dll | docs/modules/runtime/native.md, docs/engine/lua-and-native.md |
| checks | tools/verify_all.py (tests, lua_lint, guards), tools/session_report.py, KMM_Probe | docs/modules/runtime/probe.md |
| world reference | tools/world_ref.py → data/world_ref.json, written by every build; `world_ref.py q TEXT` (who owns, lives, roams, starts where) | tools/world_ref.py docstring |
Index of every module and stream with pillar and status: docs/modules/README.md.

## Target on Meitou (decision 0019; in progress)
| layer | where | replaces |
|---|---|---|
| mod chain, merge, data streams | unchanged: tools/build, tools/streams, rules/ | - |
| runtime | one code mod `KMM_Meitou`: meitou/KMM_Meitou (C#, net11.0) → build/KMM_Meitou (meitou.json, KMM_Meitou.dll, empty KMM_Meitou.mod); one tick system per ported module, registered in KmmMod.cs | build/KMM_*/scripts (Lua) |
| engine access | Meitou's simulation types and code-mod API (systems, dialogue conditions and effects, save data, Harmony) | tools/cpp/kmm_native and KenshiLua |
| tests | headless Meitou runs: tools/meitou/run.sh (log, the mod's kmm_meitou.log) | tools/harness (original engine), Lua tests on engine stubs |
| engine pin | one Meitou release in state/meitou_bin/<version>; the mod builds against it (`MeitouDir`) | env_baseline of the original engine |
A ported module's Lua is turned off under Meitou by `replacesScripts` in meitou.json. The replaced layers leave the tree at the switch.

## One loop, one owner
The module decides; the data rows execute; no second copy of the same squad or event.
| loop | decides (runtime) | executes (data / engine) | open work |
|---|---|---|---|
| rival and revenge on the player | Nemesis, Outlaws | synergy revenge + ladder campaigns, vanilla bounties, posters | Traces skips a hunt when a vanilla campaign already runs (T-001 H) |
| wanted men | Outlaws | synergy posters, `unfairAddToBounty`, HUNT_BOUNTIES hunters | — |
| elite squads | Elite (faction wealth → ws lock) | FACTION special squads, ws "player enemy" in the elite stream | one gate: the module decides, the data lock executes (elite.md "C5 merge") |
| town trade | Stock, Town (porters) | shoppingecon, FixShoppingWages, vanilla restock | status in docs/modules/README.md |
| squads in the world | Traces, Siege, RelicRace, Herds, Fates, Veterans | biome homeless spawns, Faction Caravans, campaigns | persistent squads only (concept rule 2): Siege and RelicRace spawn through Traces — owners in docs/modules/README.md |
| bars and survivors | Veterans (who enters, from real events) | living survivors rows, 75 bar squad rows | status in docs/modules/README.md |
| world reaction in words | Rumors (which event) | synergy reactions, BAR_TALK / I_SEE dialogue with world states | Rumors is its own mod, KMM_Rumors |
| flee and shelter | Self (when, where to) | faction run away ratios (flee.json from the behavior stream), RETREAT_AND_REFRESH | shelter status in docs/state.md |

## Risks, by priority
1. Conductor state from a save reload (R1): restored through the world-loaded gate (status in docs/state.md). Every module with S.ext state depends on it.
2. Crashes: a runtime cause was Town addItem with destroy. Ticks during save import
   are closed by the KMM_Gov load gate. Data causes: template copies, empty shops; their invariants live in verify_all.
   Build gates (verify_all, kmm_build): a green verify writes logs/verify_ok.json (hash of build scripts and rules) and
   `kmm_build --install` refuses a changed tree; one build or verify at a time (logs/.build.lock, a dead pid's lock is
   removed); one writer file per engine mutator (rules/engine_owners.json); a cap of world states with a lua script
   (same file, limits; an over-cap build stops with FREEZE GUARD); tests may not change rules/, build/ or tools/streams
   (a stray .tmp fails verify); tools/test/test_hygiene.py bans `or true` asserts (known rows shrink).
3. The main loop (growth through rivals): status in docs/state.md; the modules run with `runtime_off` empty.
4. VRAM: the constraint is a 4 GB GPU; KMM_Vram (docs/modules/vram.md: 4096 px sources at 2048 except armour and weapons, particle budget) answers it; sign: no nvlddmkm 153.

## Deepening vanilla: levers by mechanic (catalogue; each row needs its own switch and sign)
| mechanic | felt result | lever |
|---|---|---|
| combat growth | a strong rival is the way to grow | CONSTANTS SKILL_DIFFERENCE_XP_RATIO_MULT_BONUS, XP_HIT_*; hunts by DC_SQUAD_SIZE / PLAYER_TECH_LEVEL |
| recognition | a beaten enemy knows you | DC_HAS_TAG LT_DEFEATED_MY_SQUAD_ONCE / LT_SQUAD_LOST_TO_ME_ONCE, DC_MET_TARGET_BEFORE, DC_I_HATE_THIS_GUY |
| revenge without a base | hunts start by dialogue | trigger campaign from a monologue (pattern: vanilla "Noble interrupted by player"); chance per day works only for territorial campaigns |
| medicine | passers-by heal the wounded | FACTION heals strangers, FIRST_AID between factions, doctors in bars |
| hunger | a hungry town shows it | ws "town starving" → override town; DC_STARVING lines |
| law | each culture has its own bans | ITEMS_CULTURE illegal/forbidden, fences in bars, HUNT_BOUNTIES by region |
| slavery | markets fill with the world's prisoners | Anti-Slaver campaigns on ws "player ally", slave caravan templates |
| trade | prices differ by region | ITEMS_CULTURE trade prices by regional production |
| consequences | after a boss dies the region changes | SQUAD_TEMPLATE ws "boss dead" in homeless spawns (278 of 754 already on ws, as counted in docs/modules/data/stream-living.md) |
| bases and raids | the raid matches the base | territorial campaigns by target population / tech level |
| daily life | work by day, bar at night | AI_PACKAGE hour windows |
| travel | the squad speaks of the land | arrival dialog with ws player ally/enemy |
| research | tech is taken from the strong or from ruins | blueprint only + carriers (bosses, ruins) |
Survivors in bars: survivor strength follows the dead leader's tier T1–T4; bar chances 5–8 % common,
2–4 % veteran, 3 % "returners" only at T4; bars of the 2–3 nearest towns of the leader's region; records: docs/modules/data/stream-living.md.
Reactive World (Shidan, 1358096888) with its FASTR and CATO patches is the only external world overhaul taken: pure data
(world states, override town). Not taken: Realpolitik, Living World, UWE, Genesis, Faction Upgrade, SentientSands.
