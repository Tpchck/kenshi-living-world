# Glossary

Terms used across the code and documents, defined from the code and the docs they live in. "Owner" is the project's maintainer and only player; "playtest" is the word used for the owner's requests and sessions.

## Data side

- **FCS** - the Forgotten Construction Set, Kenshi's data editor, and by extension the data model it edits: typed records (TOWN, FACTION, SQUAD_TEMPLATE, AI_PACKAGE, DIALOGUE, WORLD_EVENT_STATE and so on) with scalar values and typed reference lists. The field definitions are in the game's `fcs.def`. See [engine/data-fcs.md](engine/data-fcs.md).
- **.mod** - a binary data file of the FCS: a header, a list of records (type, id, name, sid, change flag, values, references, instances). The game folds every active mod over the vanilla data in load order. This repository reads and writes it with `tools/kmod.py` and never stores one.
- **sid** (string id) - the identity of a record, `<number>-<file>` such as `791000-KMM_Behavior.mod`. Saves refer to records by sid, so a sid must keep its meaning (see the sid-lock rule in [../CONTRIBUTING.md](../CONTRIBUTING.md)). A change flag says whether a mod creates a record (0, 2) or edits one (1, 3); an edit of a missing sid is skipped by the game.
- **stream** - one generator in `tools/streams/` plus its rules in `rules/streams/<name>.json` that writes the records of one concern into a `KMM_*` mod (fix, relics, wardrobe, economy, behavior, traces, tech, build, diplo, town, elite, atlas, and others). Each has a file in [modules/data/](modules/data/). Streams run in a fixed order in `tools/build/kmm_build.py` and get a switch (`enabled` flags) and counters.
- **KMM_*** - the mods this project generates: data mods (Fix, Core, Relics, Wardrobe, ...) and Lua carriers (Conductor, Diplo, ...). `KMM_Merged` is the merge of small third-party data mods. Index: [modules/README.md](modules/README.md).
- **sid registry, sid lock** - append-only files in `rules/` (`synergy_sids.json` and others) that hand out the sids of created records so numbers are never reused; and `tools/build/sid_lock.py`, which refuses a build in which an already installed record changed sid, type or name. A deliberate shift is accepted per mod in `rules/sid_lock_accept.json` (ADR 0005). New records take the fixed sid range of their task, never the sequential registry.
- **manifests** - generated fingerprints: `rules/installed_manifest.json` (mod list and hashes of the last install), `rules/merged_manifest.json` (hashes of the sources of KMM_Merged).

## Runtime side (Lua on KenshiLua)

- **KenshiLua** - the Lua runtime inside the game (Workshop 3817000612) with bindings to engine objects. Every init script runs in its own sandbox: a module is visible to others only if published with `rawset(_G, "KMM_X", M)` and read with `rawget(_G, ...)`. See [engine/lua-and-native.md](engine/lua-and-native.md).
- **conductor** (`KMM_Conductor`) - the world model: factions with wealth, strength, territory and ambition in numbers; it decides raids, treaties, trade, goals; its decisions must end in an engine lever (ADR 0017). Parts: Base, Econ, World, Sync, Runtime. See [modules/runtime/conductor.md](modules/runtime/conductor.md).
- **Traces** - the module that makes conductor events visible near the player by creating persistent engine squads (refugees, columns, garrisons, hunters of a rival). See [modules/runtime/traces.md](modules/runtime/traces.md).
- **KMM_Gov** (Gov) - the governor: runs every module through `KMM_Gov.run(name, fn)` under a per-frame budget, serves a shared character snapshot, holds the load gate and the world-loaded list, reads `runtime_off`. See [modules/runtime/gov.md](modules/runtime/gov.md).
- **load gate** - the period after a save load or import in which modules and engine hooks stay silent (`KMM_Gov.busy()`); it closed a crash that happened 2 s after importing a save.
- **epoch** - the counter of worlds in one game session: epoch 0 is the first world, each reload opens a new epoch (log line `load gate: world loaded: epoch N`).
- **world-loaded list** - the one list in KMM_Gov (`KMM_WorldLoaded`, `G.on_world_loaded`) that is called once per epoch after the load gate opens; modules that must reset or re-read state after a load (the conductor model, GangFate, Bridge, Probe) subscribe to it, because the engine's own load event stopped reaching Lua after a KenshiLua update.
- **kmmstate** - the file `state/<save>.kmmstate` (and `last.kmmstate`) in which the conductor writes its model next to the save and from which it adopts it after a load (checks a party fingerprint and refuses a future day).
- **runtime_off** - the list in `rules/features.json` of module names (as given to `KMM_Gov.run`, lower case) that are stopped. The only module switch; empty in v1; an emergency stop for one session, with a repair task, never a fix (ADR 0001).
- **Probe** (`KMM_Probe`) - the self-check: at every session start it checks once, read-only, the engine calls the mechanics stand on and writes `PROBE <name> ok|fail|absent|off` lines and a summary to `logs/probe.log`. See [modules/runtime/probe.md](modules/runtime/probe.md).
- **Self** - the module for squads that lose fighters and run (`Blackboard:runAway`), weak bandits avoiding the strong, the knockout window, and shelter after flight. See [modules/runtime/self.md](modules/runtime/self.md).
- **native plugin** (`KMM_Native`) - the C++ RE_Kenshi plugin built on KenshiLib for what Lua cannot do: world-state hooks, tooltips, salvage menu, routine bias. Source in `tools/cpp/kmm_native`; version noted in [modules/runtime/native.md](modules/runtime/native.md).
- **worker-thread callback** - an engine event raised on a game worker thread; a handler for it must be registered with `{ workerThread = true }`, may only read and log, and passes game changes to a queue drained on the main thread.

## Process side

- **pillars P1-P5** - the five purposes every module or stream must serve: P1 the world lives without the player, P2 outside the walls is dangerous for everyone, P3 consequences stay, P4 growth through rivals, P5 the town is a shelter under pressure. Defined in [concept.md](concept.md), ADR 0003 and 0004.
- **signs** - passive evidence that a mechanic works, read from a save or a log after an ordinary session, never from a staged test: a log line, a record in the save, a counter. Each module doc has a "Signs" section; each decision line is paired with an `acted <lever>` line when its exit fires (ADR 0017).
- **R0 / LV / OBJ / OWN** - the call classes of [architecture.md](architecture.md): R0 reads engine state only; LV pulls a vanilla lever (relations delta, AI package, campaign, bounty, world state); OBJ changes objects (items between inventories, squad spawn, faction or name change) and needs a review and a probe for a new call; OWN is a number the engine does not have (the conductor model), allowed as an input whose result must go through LV or OBJ.
- **ADR** - an architecture decision record in [decisions/](decisions/); the latest decision wins; the index is [decisions/README.md](decisions/README.md).
- **freeze** - since 2026-12-05 version 1 is frozen on one install: only small fixes at the cause, no new mechanics ([state.md](state.md)).
- **confirmed in game** - the top of the ladder written, in the build, installed, confirmed in game; a feature counts as done only at the last step (state.md).
