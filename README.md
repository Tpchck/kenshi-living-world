# Kenshi: Living World

A single-player overhaul for Kenshi 1.0.65 (Steam) that turns a large mod collection into one coherent game where the world keeps moving without the player.

The base is the engine's own world: towns, squads, campaigns, bounties, prices. The build joins about 660 mods into it by data, then adds a small runtime that reads vanilla state and flips vanilla levers: residents on schedules, stalls restocked from the town's supply, prices that follow shortage, real bounties on gang leaders, base raids as faction campaigns, dialogue-driven diplomacy. Regions differ in danger and weather, gear is tiered, and relic technology sits at the end of a long research tree. The player is a speck in that sea, and progression comes from running into all of it.

## Idea

- **Deepen vanilla, don't replace it.** Everything goes through the engine's own systems: campaigns, squad AI packages, bounties, relations, hunger, town ownership, trader stock. A new variable appears only when the engine gives no lever.
- **One game, not a pile of mods.** About 660 Workshop mods go through an offline pipeline that dedups items and buildings, fixes broken data and assets, dresses NPCs by culture and region, and writes a generated load order. Source mods are never edited.
- **Shown, not announced.** The world reaches the player through what stands in front of them and in the save: squads on the road, shelves, prices, relations. Nothing is announced globally.
- **Save-safe.** One long campaign. State lives next to the save and only grows in compatible ways.

## How it works

```
Workshop mods ──► tools/ (Python) ──► build/KMM_* ──► Kenshi/mods + generated mods.cfg
                  read .mod data,     data mods +
                  audit, generate     Lua runtime
```

- **Offline layer** (`tools/`, `rules/`): reads FCS `.mod` data with an in-house reader/writer (`tools/kmod.py`), runs audits and generates the `KMM_*` data mods from rules in `rules/streams/*.json`.
- **Runtime layer** (`build/*/scripts`): Lua modules on KenshiLua. `KMM_Conductor` is the world model (factions, towns, economy, wars, story acts). Satellite modules materialize it near the player.
- **Native layer** (`tools/cpp/kmm_native`): an RE_Kenshi plugin on KenshiLib for the hooks Lua can't reach (context menus, squad orders, tooltips, world states).

## Modules

| Module | What it does | State |
|---|---|---|
| Merged / Fix / Cleanup / Core / Glue | One load order from ~660 mods: data fixes, map cleanup, atmosphere | on (data) |
| Wardrobe / Relics / Tech / Build | NPC gear by culture, region and tier; relic loot; research tree and build menu | on (data) |
| Behavior / Atlas / Economy / Elite | Flee thresholds, town factions and guards, money by role, elite guards | on (data) |
| Town / Stock / Tempo | Resident schedules, production and famine, trader restock, tills and prices | on |
| Diplo | Treaties, tribute and envoys through dialogue (Envoy's Seal) | on |
| Outlaws / Deeds / Self | Wanted gangs with real bounties, the engine's deed callback, squads that break and run | on |
| Siege / Veterans / RelicRace | Sieges as engine campaigns, survivors in bars, relic expeditions | on |
| Conductor / Traces | Faction model and its squads near the player; being reduced chain by chain | on, first-hour staging off |
| Rumors / Nemesis / Fates / Ore / Herds / recruit race | Own text and own storylines without an engine lever behind them | off (`runtime_off`) |
| Native | RE_Kenshi plugin: world-state hook, tooltips, salvage menu, long-term memory | on |

Since 2026-11-16 the build follows a "one world" rule: a link in any gameplay chain must be executed by the engine (data, AI packages, vanilla parameters), and a feature counts as done only when it shows in the game or in a save. Modules that only modelled and staged their own events are switched off by default through `runtime_off` in `rules/features.json` — Rumors, Nemesis, Fates, Ore, Herds and the recruit race. Their code stays in the build; remove a name from the list and rebuild to bring a module back. A player-facing overview (in Russian) is in `docs/PLAYER_GUIDE.md`; the reasoning is in `docs/core/REVIEW_vanilla_20261116.md`.

## Build

Requirements: Kenshi 1.0.65 (Steam), RE_Kenshi 0.3.5, KenshiLua, Python 3.12+.

```
python -I -X utf8 tools/build/kmm_build.py --write all            # generate build/
python -I -X utf8 tools/build/kmm_build.py --write all --install  # + verify_all, install, mods.cfg
python -I -X utf8 tools/session_report.py                         # read logs and the last save after playing
```

The install step runs `tools/verify_all.py` (Lua lint, engine API audit, ~110 offline tests on engine stubs) and refuses to install on failure. The game must be closed.

## Repository

- `tools/` — pipeline, audits, offline tests, save replay
- `rules/` — every tunable: load order, streams, conductor parameters
- `build/` — module sources (Lua, configs, tests in `_dev/`); `.mod` files are generated
- `docs/` — design notes and engine reference (in Russian); start with `docs/STATUS.md` and `docs/core/`

Third-party code (KenshiLib, RE_Kenshi, Boost) and generated data are not included.
