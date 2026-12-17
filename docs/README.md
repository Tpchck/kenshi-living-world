# Documentation

English is the one language of the repository. Documents marked "historic" record why something was decided or tried; they are not a description of the current build. When a historic note and the code disagree, the code and [state.md](state.md) are right.

## Reading order

1. [../README.md](../README.md) - what the project is, how to set it up.
2. [concept.md](concept.md) - mission, the five pillars (P1-P5), the rules; and [GLOSSARY.md](GLOSSARY.md) for the terms.
3. [state.md](state.md) - the only status file: what is installed, what is confirmed in game, what is broken. [final.md](final.md) - the target and the one backlog.
4. [architecture.md](architecture.md) - layers, call classes (R0/LV/OBJ/OWN), one owner per loop.
5. [decisions/README.md](decisions/README.md) - decision records (ADR); the latest wins. Read the ones a change touches.
6. [modules/README.md](modules/README.md) - one file per runtime module and data stream, with its signs.
7. [engine/](engine/) and [vanilla/](vanilla/) before any mechanics or engine-call work.
8. [../CONTRIBUTING.md](../CONTRIBUTING.md) and [TESTING_AND_LOGS.md](TESTING_AND_LOGS.md) before changing anything.

## Index: what each doc holds
Open only the line you need. Root files first, then folders.

### Status and rules
- `concept.md` - mission, pillars P1-P5 with signs, the rules (one loop one owner, minimum care, origin budget).
- `state.md` - the only status file: installed build, confirmed and unproven in game, open problems, next steps.
- `final.md` - the target and the one backlog, with the status of each row.
- `architecture.md` - flow data to engine to runtime, call classes R0/LV/OBJ/OWN, layers and their owner docs, one-loop-one-owner table, risks, lever catalogue.
- `GLOSSARY.md` - terms of the code and docs (FCS, .mod, record types, owner, playtest).
- `TESTING_AND_LOGS.md` - test commands, how to read a session, logs and reports.
- `history.md` - removed documents and where they went; read old ones in git.

### Player-facing
- `PLAYER_GUIDE.md` - what is in the build and how it behaves, by area (town, trade, law).
- `PLAYER_VIEW.md` - what a player meets and feels, each line backed by data or engine docs.

### World canon
- `LORE.md` - canon of the world, tone, the foreign-war share, numbers with their rules source.
- `LORE_CASTAWAY.md` - the Castaway start: the three Astartes, bounties, surroundings.
- `LORE_ASTARTES.md` - Astartes chapters, their factions and how relics reach them (historic, 15.11).
- `LORE_FACTIONS.md`, `WH_LAYER.md` - faction and war-layer snapshots of 11-17.11; numbers out of date, use `tools/world_ref.py`.

### Mod set analyses (historic)
- `MOD_SET.md` - the merged set as modules, overlaps and effective contribution (21.11).
- `DEDUP.md` - duplicates found in the set and merge candidates (12.11).
- `CULTS.md` - how the mod set was selected from cult collections (11.11).
- `BUILD_TREE.md` - how the game builds its menu and research tree, and the build stream; still describes the current stream.

### Folders
- `decisions/` - ADR 0001-0018; `decisions/README.md` indexes them, the latest wins.
- `modules/` - `README.md` index of every module and stream with pillar and status; `runtime/` one file per Lua module and the plugin (purpose, switches, defects, signs); `data/` one file per data stream (`stream-*.md`) and `regions.md`; `vram.md` texture and particle budget.
- `engine/` - engine reference with [game] / [code] / [?] evidence tags:
  - `lua-and-native.md` - KenshiLua sandbox, callbacks, threads, call ledger, the plugin (hooks, exports, build).
  - `data-fcs.md` - FCS record model, change/REMOVED semantics, load order, what data alone can do.
  - `world.md` - factions, relations, towns, world states, biomes, spawns, time, constants, bounties, prisons, slavery.
  - `squads-ai.md` - platoons, squads, AI packages, tasks, signals, campaigns, spawning.
  - `characters.md` - stats, XP, medicine, KO, limbs, combat, perception, memory tags, races.
  - `items-trade-dialogue-saves.md` - items, inventories, shops and prices, money, hiring, dialogue, saves.
  - `npc-control.md` - levers over existing NPC squads and characters, with evidence per lever.
  - `plugin-levers.md` - levers read from a third-party squad-autonomy plugin.
  - `harness.md` - the session's own hidden test game: kh.py commands and the rules of a run.
  - `meitou.md` - MeitouClient as an outside source of verified engine facts, and what of our build runs there.
- `vanilla/` - how vanilla Kenshi works, checked against game files:
  - `map.md` - entry page: premise, world, systems.
  - `gameplay-pipeline.md` - the playthrough loops a change must feed.
  - `body-and-survival.md`, `combat-and-ai.md`, `progression-and-races.md`, `world-and-economy.md` - mechanics by area.
  - `ingame-instructions.md` - the game's own tutorial and tooltip texts.
  - `reading-notes.md` - notes on one read player guide.
  - `ref/` - one file per topic (AI packages, bounties, economy, factions, gear circulation, body and combat); `check/` - number checks against data and our changes.
- `generated/` - tool output, do not edit: `MODMAP` (mod to module map), `REGISTRY` (generated ids), `LEVERS`, `CLEANUP_PLAN`.
- `ideas/` - design notes and build queue by front (`README.md`, `synthesis.md` ranks them); historic, v1 frozen.
- `tasks/` - task files T-001..T-025 with steps and acceptance signs; historic, opened only to read old signs.

Facts have one home: a number or a name lives in `rules/` and in the doc of its stream or module; other documents point there. World facts (who owns, lives or roams where) are not kept in prose: `python -I -X utf8 tools/world_ref.py q TEXT`.
