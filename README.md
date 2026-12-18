# Kenshi: Living World

A world layer for Kenshi that turns a large Workshop mod collection into one coherent single-player game in which the world keeps moving without the player. Terms: [docs/GLOSSARY.md](docs/GLOSSARY.md).

The project is moving from the original engine (Kenshi 1.0.65 with RE_Kenshi, KenshiLua and a native plugin; last release v1.3, git tag `v1.3-original`) to [Meitou](https://github.com/VlcekM/MeitouClient), an open reimplementation of the Kenshi engine. On Meitou the project becomes an extension on top of the engine: the same data mods, and one C# code mod (`KMM_Meitou`) in place of the Lua runtime and the plugin. Decision and rules of the move: [docs/decisions/0019-move-to-meitou.md](docs/decisions/0019-move-to-meitou.md).

This project is unaffiliated with Lo-Fi Games, the Kenshi developers, the Meitou developers or any mod author. The repository contains no game files and no mod assets (no `.mod`, no meshes, no textures; `.mod` files and binaries are generated locally and git-ignored). It holds the tooling, the rules that drive it, the runtime source and the documentation. Credits and licences of what it depends on: [THIRD_PARTY.md](THIRD_PARTY.md).

## Engine move (in progress)

- Done: Meitou loads the build's 673 mods in order and runs a new game on them headless; the `KMM_Meitou` code mod (`meitou/KMM_Meitou`, built by `tools/meitou/build_mod.py`) loads and ticks; headless test runs: `tools/meitou/run.sh`.
- Now: every runtime module and data stream is audited against what Meitou already does (port, rewrite on Meitou's API, replace by a Meitou feature, or drop), then ported module by module. A ported module's Lua is turned off under Meitou by the code mod's `replacesScripts`, so the two runtimes never run the same loop.
- At the switch: the original-engine parts leave the tree (the Lua runtime under `build/*/scripts`, the plugin `tools/cpp/`, the original-engine harness `tools/harness/`, the Lua tests and lint, workaround streams Meitou makes moot); they stay readable at the tag `v1.3-original`.
- Meitou changes almost hourly. The build pins one Meitou release, compiles against it and moves the pin only after a headless smoke run on the build's mods.

## Playing (plan, set up at the end of the move)

- Kenshi stays installed from Steam: Meitou reads the game's data from that folder and needs no Kenshi binary changes.
- Meitou is installed through its own launcher (it keeps several versions side by side); you play the release the build was tested on, not the nightly.
- The build installs its mods into Kenshi's `mods` folder and writes the load order through its generator, as now; Meitou reads the same load order. Plugin mods that Meitou has ported are listed with their Workshop ports.
- Meitou keeps its own saves; a new game starts at the switch.
- Until the switch, the v1.3 build keeps working on the original engine from Steam.

## Original-engine build (v1.3, until the switch)

The sections up to "Reading the code" describe the v1.3 build on the original engine; they are rewritten for Meitou as the move lands.

### What it is

The base is the engine's own world: towns, squads, campaigns, bounties, prices. The pipeline joins the Workshop mods into one load order by data, then adds a small runtime that reads vanilla state and flips vanilla levers: residents on schedules, stalls restocked from the town's supply, prices that follow shortage, real bounties on gang leaders, base raids as faction campaigns, dialogue-driven diplomacy. Regions differ in danger and weather, gear is tiered, and relic technology sits at the end of a long research tree. The player is one squad among many.

- Deepen vanilla, do not replace it: everything goes through the engine's own systems (campaigns, AI packages, bounties, relations, hunger, town ownership, trader stock). A new variable appears only when the engine gives no lever.
- One game, not a pile of mods: an offline pipeline dedups items and buildings, fixes broken data and assets, dresses NPCs by culture and region and writes a generated load order. Source mods are never edited.
- Shown, not announced: the world reaches the player through what stands in front of him and in the save (squads on the road, shelves, prices, relations).
- Mission and pillars: [docs/concept.md](docs/concept.md).

### How it compares

People who know Kenshi modding usually ask how this differs from RE_Kenshi. They sit on different layers, and this project runs on top of RE_Kenshi rather than replacing it.

| | RE_Kenshi | KenshiLua | A Workshop collection | This project |
|---|---|---|---|---|
| Layer | Engine extension (C++) | Lua scripting for the engine | A list of mods | A whole game built from mods, plus a world runtime |
| What it changes | How the engine runs: faster loading (compressed heightmap, shader cache, texture codecs), engine bug fixes, settings menu, and a loader for native plugins | Lets mods run Lua scripts against engine objects | Whatever each mod changes, in the order the player picks | What the world does: factions, towns, economy, squads, bounties, raids, rumours, NPC gear |
| Content | None of its own | None of its own | Each mod's own | Generated data mods (`KMM_*`) and runtime modules |
| Conflicts between mods | Not its job | Not its job | Left to the player and the load order | Resolved offline: data merge with an equivalence check, dedup, fixes and a generated load order, checked by tests |
| Ships | Installer and binaries | Workshop mod | Subscriptions | No binaries and no mod files: the tools regenerate everything from your own Workshop folder |
| Needs | Kenshi 1.0.65 (or a supported 1.0.68) | See its Workshop page (id 3817000612) | Usually RE_Kenshi for plugin mods | RE_Kenshi 0.3.5, KenshiLua and the ~650 Workshop mods of the load order |
| Language and licence | C++, GPL-3.0 | A DLL with a Lua API | - | Python (tools, about 58k lines), Lua (runtime, about 36k lines), C++ (plugin, about 4k lines); MIT, plugin GPL-3.0 |

In short: RE_Kenshi makes the engine faster and opens it to plugins; KenshiLua opens it to scripts; this project uses both to turn hundreds of independent mods into one world that runs without the player. Our native plugin (`KMM_Native`) is one RE_Kenshi plugin among others and touches only what the Lua layer cannot reach.

### Status

Version 1 is frozen (2026-12-05): only small fixes at the cause, no new mechanics. The last install (2026-12-15, after the Workshop updates of 2026-12-11) has 672 mod entries (21 of them our `KMM_*` layers, 650 Workshop mods and 1 local mod, `Extra Inventory Sections Plugin.mod`), recorded in `rules/installed_manifest.json`. The local mod is not on the Workshop: it is the Nexus Mods file 1838 (an empty `.mod` plus a plugin DLL), and you place it yourself in the game folder `mods/Extra Inventory Sections Plugin/` (`rules/local_mods.json`). What is confirmed in game and what is not: [docs/state.md](docs/state.md) (status) and [docs/final.md](docs/final.md) (target and backlog). A save written by a newer build may lose objects under an older one. The install of 2026-12-15 renumbered generated records after a large Workshop update: start a new game on it.

Known limit: the native plugin (`KMM_Native.dll`) writes its crash and exit logs to `C:/KenshiModMap/logs` and reads its fallback rules there; the Lua runtime and the Python tools follow the checkout folder (`tools/paths.py`, the generated `kmm_paths.lua`). Clone to `C:\KenshiModMap` if you want the plugin logs, or change the paths in `tools/cpp/kmm_native/src/kmm_native.cpp` and rebuild it.

### Requirements

- Windows and Kenshi 1.0.65 (Steam), started once so the game folders exist. Keep a backup of your saves.
- RE_Kenshi 0.3.5 and KenshiLua (Workshop id 3817000612). Both update themselves from the Workshop; a plugin version change is the first suspect when the runtime stops working.
- The Workshop mods of the load order. They are not distributed here; their names are in `rules/installed_manifest.json` and `rules/load_order.json`, their Workshop ids in [docs/generated/MODMAP.md](docs/generated/MODMAP.md), the removed ones in `rules/excluded_mods.json`.
- Python 3.12+ with the packages of `requirements.txt` (Pillow, numpy).
- The C++ plugin (`tools/cpp/kmm_native`) needs the Visual Studio 2010 toolset and the third-party sources named in THIRD_PARTY.md. It is optional for reading, testing and building the data and Lua parts.

### Quick start

All commands run from the repository root as `python -I -X utf8 <script>`.

1. Configure paths. `tools/paths.py` resolves the game folder, the Workshop folder, the save folder, the KenshiLua folder and the Lua DLL from the environment variables `KMM_GAME`, `KMM_WORKSHOP` and `KMM_SAVES`, then from a git-ignored `kmm.local.json` in the repository root (keys `game`, `workshop`, `saves`, plus opt-in personal checks such as `dust_preset`), then from the Steam defaults.
2. Check the setup: `tools/setup_check.py` reports what is missing. Only if it reports a hash mismatch of the game files, record your own game hashes once: `tools/verify_all.py --init-env` (it rewrites the tracked `rules/env_baseline.json`).
3. First run only, in this order (each step needs the one before): `tools/build/lo.py` (load order, writes `tools/build/out/final_lo.json`), `tools/catalog.py`, `tools/items_audit.py`, then the build `tools/build/kmm_build.py --write all`, then `tools/palette_audit.py` (it reads the built `KMM_Wardrobe`).
4. Verify the tree: `tools/verify_all.py` (Lua lint, engine API audit, offline tests on engine stubs; read-only on the game folders). Most module tests read the generated data of a build, so build first. A failed test leaves its output in `logs/verify_fail_<test>.log`.
5. Rebuild after a change: `tools/build/kmm_build.py --write all` regenerates `build/`. A build also rewrites the tracked `rules/merged_manifest.json` and the `merged` section of `rules/excluded_mods.json`.
6. Install with the game closed: `tools/build/kmm_build.py --write all --install` (runs verify_all, refuses to install on failure, writes mods.cfg through the generator, keeps a pre-install snapshot).
7. After playing, read the session: `tools/session_report.py` (see [docs/TESTING_AND_LOGS.md](docs/TESTING_AND_LOGS.md)).
8. Back out: `rollback.bat` returns the newest pre-install snapshot; `safe_mode.bat` switches every `KMM_*` mod off except `KMM_Merged.mod`, which stays on (it holds small foreign mods merged without our edits; `tools/release.py`), and plays on the plain mods.

None of these tools launches the game.

Known gap on a fresh clone (seen 2026-12-05 in a clean test clone on the author's machine): the build's pre-check stopped with 9 errors about base body files and `mask_default.png` resources of two Workshop mods (Death Korps of Krieg, TEXT TEXTURE), which do not appear in the author's working tree; the cause is not yet found. Terms used here are defined in [docs/GLOSSARY.md](docs/GLOSSARY.md).

### What runs without the game

The offline layer reads FCS `.mod` data with an in-house reader and writer (`tools/kmod.py`). Audits, the whole data build, `verify_all.py` and the tests on Lua engine stubs need the mod files but not a running game. Save reading (`session_report.py`, `save_report.py`, `tools/test/save_replay.py`) needs only files. The Lua runtime, the native plugin and in-game behaviour can only be confirmed by playing: that is why [docs/state.md](docs/state.md) separates "in the build" from "confirmed in game".

### How it works

```
Workshop mods --> tools/ (Python) --> build/KMM_* --> Kenshi/mods + generated mods.cfg
                  read .mod data,      data mods +
                  audit, generate      Lua runtime
```

- Offline layer (`tools/`, `rules/`): reads `.mod` data, runs audits and generates the `KMM_*` data mods from rules (`rules/streams/*.json`, one generator per stream in `tools/streams/`).
- Runtime layer (`build/*/scripts`): Lua modules on KenshiLua. `KMM_Conductor` holds the world model (factions, towns, economy, wars); satellite modules materialise it near the player; `KMM_Gov` is the scheduler and load gate.
- Native layer (`tools/cpp/kmm_native`): an RE_Kenshi plugin on KenshiLib for hooks Lua cannot reach (world states, tooltips, salvage and context menus, routine bias).
- Terms: [docs/GLOSSARY.md](docs/GLOSSARY.md). Structure and call classes: [docs/architecture.md](docs/architecture.md).

### Modules

Runtime modules (Lua; most live in the mod `KMM_Conductor`, a few have their own mod; one file per module in [docs/modules/runtime/](docs/modules/runtime/), full index with pillar and status in [docs/modules/README.md](docs/modules/README.md)):

| Module | What it does |
|---|---|
| Gov, Probe | Frame budget, shared snapshot and load gate; self-check of engine calls at every session start |
| Conductor | World model: factions with wealth, strength, territory and goals, treaties, raids |
| Traces | Makes world events visible near the player as persistent engine squads |
| Siege, RelicRace, Herds, Predators | Sieges as engine campaigns, relic expeditions, migrating herds, road ambushes |
| Outlaws, Deeds, Nemesis, RecruitRace, GangFate | Wanted gangs with real bounties, the engine's deed callback, rivals who remember, bar recruit rivalry, fates of organised gangs |
| Fates, Veterans | Named heroes, survivors in bars |
| Rumors (own mod `KMM_Rumors`) | News from the chronicle |
| Self, Cut, Limbs | Squads that break and run, amputation menu, prosthetic legs and boots |
| Stock, Town, Tempo (own mods) | Town warehouses and trader restock, resident work chains, fatigue and NPC hunger |
| Diplo, Elite (own mods) | Treaties and tribute through dialogue, elite guards of rich factions |
| Bridge, Native (both in the mod `KMM_Native`) | World-state bridge to data; the RE_Kenshi plugin |

Data mods (generated by streams from `rules/`; one file per stream in [docs/modules/data/](docs/modules/data/)):

| Mod | Content |
|---|---|
| KMM_Merged | Small data mods merged into one with an equivalence check (`rules/merged_manifest.json`) |
| KMM_Fix, KMM_Core | Compatibility fixes, texts and icons, stable start, synergy and living data (boss revenge, posters, reactions), pathfinding restore |
| KMM_Cleanup | Map cleanup for a new game (dead and duplicate locations) |
| KMM_Wardrobe, KMM_Relics, KMM_Tech, KMM_Build | NPC gear by culture, region and tier; remnants and relic expeditions; research tree; build menu |
| KMM_Behavior, KMM_Atlas, KMM_Economy, KMM_Traces | Flee thresholds, town factions, money by role, trace squad templates |
| KMM_Vram | Texture and particle budget (4K non-gear textures to 2048) |

`docs/modules/runtime/` also keeps files for modules that are not in the build: Ore (retired 26.11) and Scenario (a test harness without world logic); Turf is written but not listed above (status in the index).

No runtime module is switched off in v1: `runtime_off` in `rules/features.json` is empty and stays as an emergency switch.

## Reading the code

If you want to study it rather than install it, a clone is enough; nothing here needs the game to be read.

1. The idea: [docs/concept.md](docs/concept.md) (pillars and rules), then [docs/architecture.md](docs/architecture.md) (layers and call classes) and [docs/GLOSSARY.md](docs/GLOSSARY.md).
2. How vanilla Kenshi works, as researched for this project: [docs/vanilla/](docs/vanilla/) (player-facing mechanics, checked against game data) and [docs/engine/](docs/engine/) (FCS data, Lua and native calls, addresses).
3. One module end to end: its page in [docs/modules/](docs/modules/), its source in `build/<mod>/scripts/`, its offline test in `build/<mod>/_dev/`. A data stream: its rules in `rules/streams/<name>.json`, its generator in `tools/streams/<name>.py`.
4. The `.mod` format: `tools/kmod.py` reads and writes FCS data without the game's editor.
5. Decisions and why: [docs/decisions/](docs/decisions/) (ADRs; the latest wins), history in [docs/history.md](docs/history.md), what is confirmed in game in [docs/state.md](docs/state.md).

Dates in the docs are day.month of 2026; "playtest" marks a decision taken after a real play session; `[game]`, `[save]`, `[code]` mark where a fact was checked.

## Repository map

- `meitou/` - the C# code mod `KMM_Meitou` (runtime on Meitou); `tools/meitou/` builds it and runs headless Meitou tests.
- `tools/` - pipeline (`build/`, `streams/`), audits, `kmod.py`, offline tests (`test/`), save readers, C++ plugin source (`cpp/`).
- `rules/` - every tunable and registry: load order, streams, conductor parameters, manifests, sid registries.
- `build/` - module sources (Lua, configs, per-module tests in `_dev/`); generated files and `.mod` are git-ignored.
- `data/` - one tracked seed file; everything else is written by builds and ignored.
- `docs/` - documentation; start with [docs/README.md](docs/README.md).
- `CONTRIBUTING.md`, `CHANGELOG.md`, `THIRD_PARTY.md`, `LICENSE`; `rollback.bat`, `safe_mode.bat`.

## Licence and credits

Code and documents written for this repository are under the MIT licence ([LICENSE](LICENSE)), except `tools/cpp/**` (the native plugin source), which is GPL-3.0 ([tools/cpp/LICENSE](tools/cpp/LICENSE)) because it is built on KenshiLib, whose README requires plugins to be GPL-3.0, and `meitou/**` (the code mod on Meitou), which is GPL-3.0 ([meitou/LICENSE](meitou/LICENSE)) because it is built against Meitou and runs in its process (details in [THIRD_PARTY.md](THIRD_PARTY.md)). Kenshi belongs to Lo-Fi Games. The mods this build merges belong to their authors; names, ids and statistics derived from their data appear in `rules/` and `docs/generated/` only as references. Credit goes to the authors of RE_Kenshi, KenshiLib and KenshiLua, whose work made the original-engine runtime possible, and to the authors of Meitou, the engine the project moves to.
