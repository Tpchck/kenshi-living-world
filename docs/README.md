# Documentation

English is the one language of the repository. Documents marked "historic" record why something was decided or tried; they are not a description of the current build. When a historic note and the code disagree, the code and [state.md](state.md) are right.

## Reading order

1. [../README.md](../README.md) - what the project is, how to set it up.
2. [concept.md](concept.md) - mission, the five pillars (P1-P5), the rules; and [GLOSSARY.md](GLOSSARY.md) for the terms.
3. [state.md](state.md) - the only status file: what is installed, what was seen in a run, what is broken. [final.md](final.md) - the target and the one backlog.
4. [architecture.md](architecture.md) - layers, one owner per loop, risks.
5. [decisions/README.md](decisions/README.md) - decision records (ADR); the latest wins. 0019 (the move to Meitou) first.
6. [modules/README.md](modules/README.md) - one file per feature of the code mod and per data stream; [ideas/meitou-design.md](ideas/meitou-design.md) - the design behind the features.
7. [vanilla/](vanilla/) and Meitou's own docs before any mechanics work.
8. [../CONTRIBUTING.md](../CONTRIBUTING.md) and [TESTING_AND_LOGS.md](TESTING_AND_LOGS.md) before changing anything.

## Index: what each doc holds
Open only the line you need. Root files first, then folders.

### Status and rules
- `concept.md` - mission, pillars P1-P5 with signs, the rules (one loop one owner, minimum care, origin budget).
- `state.md` - the only status file: installed build, what the runs showed, open problems, next steps.
- `final.md` - the target and the one backlog, with the status of each row.
- `architecture.md` - flow from data to engine to code mod, layers and their owner docs, one-loop-one-owner table, risks, catalogue of data levers.
- `GLOSSARY.md` - terms of the code and docs (FCS, .mod, record types, owner, playtest).
- `TESTING_AND_LOGS.md` - test commands, headless runs, how to read one.
- `history.md` - removed documents and where they went; read old ones in git.

### Player-facing
- `PLAYER_GUIDE.md` - what is in the build and how it behaves, by area (town, trade, law).
- `PLAYER_VIEW.md` - what a player meets and feels (written for the original engine's build).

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
- `decisions/` - ADR 0001-0019; `decisions/README.md` indexes them, the latest wins.
- `modules/` - `README.md` index with pillars; `meitou/` one file per feature of the code mod; `data/` one file per data stream (`stream-*.md`) and `regions.md`; `vram.md` texture and particle budget.
- `engine/` - reference on the original engine with [game] / [code] / [?] evidence tags. The facts about data and mechanics hold; calls named in them (KenshiLib, KenshiLua) are not available on Meitou, whose own behaviour is documented in its repository (`docs/`, locally state/harness_src/docs):
  - `data-fcs.md` - FCS record model, change/REMOVED semantics, load order, what data alone can do.
  - `world.md` - factions, relations, towns, world states, biomes, spawns, time, constants, bounties, prisons, slavery.
  - `squads-ai.md` - platoons, squads, AI packages, tasks, signals, campaigns, spawning.
  - `characters.md` - stats, XP, medicine, KO, limbs, combat, perception, memory tags, races.
  - `items-trade-dialogue-saves.md` - items, inventories, shops and prices, money, hiring, dialogue, saves.
  - `npc-control.md` - levers over existing NPC squads and characters, with evidence per lever.
  - `meitou.md` - what Meitou is, what we take from it and where its docs are.
- `vanilla/` - how vanilla Kenshi works, checked against game files:
  - `map.md` - entry page: premise, world, systems.
  - `gameplay-pipeline.md` - the playthrough loops a change must feed.
  - `body-and-survival.md`, `combat-and-ai.md`, `progression-and-races.md`, `world-and-economy.md` - mechanics by area.
  - `ingame-instructions.md` - the game's own tutorial and tooltip texts.
  - `reading-notes.md` - notes on one read player guide.
  - `ref/` - one file per topic (AI packages, bounties, economy, factions, gear circulation, body and combat); `check/` - number checks against data and our changes.
- `generated/` - tool output, do not edit: `MODMAP` (mod to stream map), `REGISTRY` (generated ids), `CLEANUP_PLAN`.
- `ideas/` - `meitou-design.md` is in force; the other notes are historic (`ideas/README.md`).

Facts have one home: a number or a name lives in `rules/` and in the doc of its stream or feature; other documents point there. World facts (who owns, lives or roams where) are not kept in prose: `python -I -X utf8 tools/world_ref.py q TEXT`.
