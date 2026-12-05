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

## Folders and files

| Path | What it holds | Kind |
|---|---|---|
| `concept.md`, `state.md`, `final.md`, `architecture.md` | Mission and rules, status, backlog, structure | current |
| `decisions/` | ADR 0001-0018 and an index; course decisions (the latest wins) | current |
| `modules/` | `runtime/` (Lua modules and the plugin), `data/` (streams), `vram.md`; each file lists purpose, switches, defects, signs | current |
| `engine/` | Engine reference: Lua and plugin levers, characters, squads and AI, world, items and trade, FCS data, with [game] / [code] / [?] evidence tags | current reference |
| `vanilla/` | How vanilla Kenshi works, checked against game files: guides in `ref/`, number checks in `check/`, `gameplay-pipeline.md` (the loops a change must feed) | current reference |
| `generated/` | Tool output: `CLEANUP_PLAN`, `LEVERS`, `MODMAP` and `REGISTRY` (see the banner in each file; do not edit) | generated |
| `PLAYER_GUIDE.md`, `PLAYER_VIEW.md` | What a player meets in the build, in plain words | current |
| `LORE.md`, `LORE_CASTAWAY.md` | Canon of the world and of the start (checked against data) | current |
| `LORE_FACTIONS.md`, `LORE_ASTARTES.md`, `WH_LAYER.md` | Faction notes and the layer of war-themed mods; snapshots, numbers out of date | historic snapshots |
| `MOD_SET.md`, `DEDUP.md`, `CULTS.md`, `BUILD_TREE.md` | Analyses of the mod set (21.11), duplicates (12.11), mod selection (11.11) and the build menu and research tree (16.11) | historic analyses (BUILD_TREE still describes the current stream) |
| `history.md` | Index of removed documents and where to read them in git | index |
| `ideas/` | Design notes and the build queue, by front; `synthesis.md` ranks them | historic (v1 frozen) |
| `tasks/` | Task files T-001..T-025 with steps and acceptance signs | historic |
| `TESTING_AND_LOGS.md`, `GLOSSARY.md` | How to test and read a session; terms | current |

Facts have one home: a number or a name lives in `rules/` and in the doc of its stream or module; other documents point there. World facts (who owns, lives or roams where) are not kept in prose: `python -I -X utf8 tools/world_ref.py q TEXT`.
