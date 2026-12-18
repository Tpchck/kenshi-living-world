# Glossary

Terms used across the code and documents, defined from the code and the docs they live in. "Owner" is the project's maintainer and only player; "playtest" is the word used for the owner's requests and sessions.

## Data side

- **FCS** - the Forgotten Construction Set, Kenshi's data editor, and by extension the data model it edits: typed records (TOWN, FACTION, SQUAD_TEMPLATE, AI_PACKAGE, DIALOGUE, WORLD_EVENT_STATE and so on) with scalar values and typed reference lists. The field definitions are in the game's `fcs.def`. See [engine/data-fcs.md](engine/data-fcs.md).
- **.mod** - a binary data file of the FCS: a header, a list of records (type, id, name, sid, change flag, values, references, instances). The game folds every active mod over the vanilla data in load order. This repository reads and writes it with `tools/kmod.py` and never stores one.
- **sid** (string id) - the identity of a record, `<number>-<file>` such as `791000-KMM_Behavior.mod`. Saves refer to records by sid, so a sid must keep its meaning (see the sid-lock rule in [../CONTRIBUTING.md](../CONTRIBUTING.md)). A change flag says whether a mod creates a record (0, 2) or edits one (1, 3); an edit of a missing sid is skipped by the game.
- **stream** - one generator in `tools/streams/` plus its rules in `rules/streams/<name>.json` that writes the records of one concern into a `KMM_*` mod (fix, relics, wardrobe, economy, behavior, traces, tech, build, diplo, town, elite, atlas, and others). Each has a file in [modules/data/](modules/data/). Streams run in a fixed order in `tools/build/kmm_build.py` and get a switch (`enabled` flags) and counters.
- **KMM_*** - the mods this project generates: the data mods (Fix, Core, Relics, Wardrobe, ...) and the code mod `KMM_Meitou`. `KMM_Merged` is the merge of small third-party data mods. Index: [modules/README.md](modules/README.md).
- **sid registry, sid lock** - append-only files in `rules/` (`synergy_sids.json` and others) that hand out the sids of created records so numbers are never reused; and `tools/build/sid_lock.py`, which refuses a build in which an already installed record changed sid, type or name. A deliberate shift is accepted per mod in `rules/sid_lock_accept.json` (ADR 0005). New records take the fixed sid range of their task, never the sequential registry.
- **manifests** - generated fingerprints: `rules/installed_manifest.json` (mod list and hashes of the last install), `rules/merged_manifest.json` (hashes of the sources of KMM_Merged).
- **load order, mods.cfg** - the list of active mods in the game folder (`Kenshi/data/mods.cfg`); the game folds mods over vanilla data top to bottom, so a later mod wins. `tools/build/mods_cfg.py` generates it (base list, war-themed layer, extra mods, then our `KMM_*` in the order of `rules/load_order.json`) and checks it before a build: every mod on disk, dependencies earlier, nothing excluded. It is written only through the generator. See [modules/data/stream-core.md](modules/data/stream-core.md).
- **dedup** - removing duplicates: in data, `tools/dedup_canonical.py` writes `rules/dedup_canonical.json` (exact clones and recolours of items) that the wardrobe and economy streams read so a family counts as one item; the first analysis of duplicates between mods is [DEDUP.md](DEDUP.md) (historic).
- **RELIC, T0-T5 tiers** - the one tier scale of arms and armour computed by `tools/arms_audit.py` from item stats: T0..T4 are percentiles of the slot's own vanilla models, T5 starts above the vanilla ceiling of the slot, RELIC above that again (`ceil_slack`). The wardrobe and relic streams give gear by tier, place and rank ([concept.md](concept.md) rule 6, [modules/data/stream-wardrobe.md](modules/data/stream-wardrobe.md)).
- **AI package** - an `AI_PACKAGE` record of the FCS: the behaviour a character or squad runs (patrol, guard, flee, work, hour windows). See [engine/squads-ai.md](engine/squads-ai.md).
- **world state (ws)** - a named boolean of the engine (`WORLD_EVENT_STATE` record) that gates city variants, squad spawns, campaigns and dialogue lines. The code mod sets only states reserved for the build. See [engine/world.md](engine/world.md).
- **campaign** - an engine war or hunt run by a faction's war manager (a `FACTION_CAMPAIGN` record); the director and racket features ask for one with `RequestCampaign`. See [engine/world.md](engine/world.md).
- **lever** - an engine call or data field that really changes the world (a relation delta, an AI package, a campaign, a bounty, a world state, a spawn). Every decision of a feature must name its lever; a decision without one is not done (ADR 0017, [architecture.md](architecture.md)).
- **carrier** - in the tech stream, "remote carrier" is the item that holds a blueprint ([modules/data/stream-tech.md](modules/data/stream-tech.md)).

## Runtime side (Meitou and the code mod)

- **Meitou** - the open reimplementation of the Kenshi engine the build runs on ([engine/meitou.md](engine/meitou.md)). The pin is the one release the build is made and tested against.
- **code mod** (`KMM_Meitou`) - the C# mod in `meitou/KMM_Meitou`, loaded by Meitou's mod API. Its parts are features.
- **feature** - one folder of `meitou/KMM_Meitou/Features/` with one concern (director, siege, nemesis, ...), its config `config/<id>.json` and its switch in `config/features.json`. Index: [modules/README.md](modules/README.md).
- **observer** - the engine's interface through which a feature hears of an event (a hit, a knockout, a death). Features listen; they do not poll.
- **off-screen tier** - Meitou's own simulation of squads out of sight: they travel, fight and heal as platoons.
- **platoon** - a squad of the world as the engine keeps it, loaded or not.
- **headless run** - the game run without graphics by `tools/meitou/run.sh`, n game hours as fast as the machine can ([TESTING_AND_LOGS.md](TESTING_AND_LOGS.md)).
- **shipped config, test cadence** - the config the player gets, and a copy with shortened intervals used only in a run; a result under the second proves the chain, not the pace.
- **Harmony patch** - a change of a method of the engine at load; the last lever, used only where the API has no way.
- **data of the code mod** - `data/runtime/*.json`, written by the generators and packed into the mod by `tools/meitou/build_mod.py`.

## Process side

- **pillars P1-P5** - the five purposes every module or stream must serve: P1 the world lives without the player, P2 outside the walls is dangerous for everyone, P3 consequences stay, P4 growth through rivals, P5 the town is a shelter under pressure. Defined in [concept.md](concept.md), ADR 0003 and 0004.
- **signs** - passive evidence that a mechanic works, read from a save or a log of a run: the engine's own log line, a record in the save, a counter. An `acted <lever>` line of ours points at the fact, it does not prove it (concept rule 5).
- **ADR** - an architecture decision record in [decisions/](decisions/); the latest decision wins; the index is [decisions/README.md](decisions/README.md).
- **seen in a run** - the top of the ladder written, built, installed, seen in a headless run; a feature counts as done only at the last step ([state.md](state.md)).
