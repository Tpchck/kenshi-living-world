# Module and stream index

One file per runtime module (Lua, plugin) and per data stream (tools/streams). Pillars P1..P4 are defined in docs/concept.md; `infra` serves none directly.
Each file has the same sections: Purpose, How it works, State and switches, Known defects and their root cause, Signs in save/log, Duplicates.
Status: `on` = in the build and running (runtime_off is empty), `deleted-planned-back` = deleted in a4f55e1 / 44459e8 and returns with T-003.
T-003 modules (Elite, Self, Town, Rumors, Herds, Predators, Fates, Veterans) were installed 24.11 09:48 and run with `runtime_off` empty; `retired` = removed from the build (Ore, T-016); `not returned (T-003)` = a test harness without world logic.
"on" is not "confirmed in game": a status is confirmed only by the signs listed in each file (docs/state.md).

Mod map (which mod owns a record, who changes it after, which of our streams and modules touch it): `python -I -X utf8 tools/modmap.py build`, then `tools/modmap.py who <sid|name|mod>` or grep a mod name in docs/generated/MODMAP.md (one line per mod); the world entities registry is tools/registry.py.

Switch keys: runtime modules are stopped with an entry in `runtime_off` of rules/features.json (the name as given to `KMM_Gov.run`, lower case);
data parts use the `enabled` flags of rules/streams/*.json, rules/living.json and rules/synergy.json.

Files live in two folders: `runtime/` (Lua modules, the plugin and the deleted modules) and `data/` (streams; helper scripts are grouped into the stream that
calls them:
medkits and `_items` into wardrobe, `_shared` into economy, `ws_own` and `elite_trophy` into elite, `ck_off` into fix).

| name | kind | pillar | status | file |
|---|---|---|---|---|
| Conductor | runtime | P1 | on | [runtime/conductor.md](runtime/conductor.md) |
| Traces | runtime | P1 | on | [runtime/traces.md](runtime/traces.md) |
| Nemesis | runtime | P4 | on | [runtime/nemesis.md](runtime/nemesis.md) |
| Outlaws | runtime | P4 | on | [runtime/outlaws.md](runtime/outlaws.md) |
| Siege | runtime | P1 | on | [runtime/siege.md](runtime/siege.md) |
| Turf | runtime | P1 | written (ADR 0013 stage 8) | [runtime/turf.md](runtime/turf.md) |
| RelicRace | runtime | P3 | on | [runtime/relicrace.md](runtime/relicrace.md) |
| RecruitRace | runtime | P4 | on | [runtime/recruitrace.md](runtime/recruitrace.md) |
| Stock | runtime | P1 | on | [runtime/stock.md](runtime/stock.md) |
| Diplo | runtime | P1 | on | [runtime/diplo.md](runtime/diplo.md) |
| Elite | runtime | P4 | on | [runtime/elite.md](runtime/elite.md) |
| Tempo | runtime | infra | on | [runtime/tempo.md](runtime/tempo.md) |
| Self | runtime | P2 | on | [runtime/self.md](runtime/self.md) |
| Cut | runtime | P2 | written (ADR 0013 stage 5) | [runtime/cut.md](runtime/cut.md) |
| Deeds | runtime | P3 | on | [runtime/deeds.md](runtime/deeds.md) |
| GangFate | runtime | P3 | written (ADR 0014, 0015) | [runtime/gangfate.md](runtime/gangfate.md) |
| Limbs | runtime | infra | on | [runtime/limbs.md](runtime/limbs.md) |
| Gov | runtime | infra | on | [runtime/gov.md](runtime/gov.md) |
| Probe | runtime | infra | on | [runtime/probe.md](runtime/probe.md) |
| Bridge | runtime | P3 | on | [runtime/bridge.md](runtime/bridge.md) |
| Native | native | infra | on | [runtime/native.md](runtime/native.md) |
| Town | runtime | P1 | on | [runtime/town.md](runtime/town.md) |
| Ore | runtime | P1 | retired 26.11 (T-016) | [runtime/ore.md](runtime/ore.md) |
| Rumors | runtime | P3 | on | [runtime/rumors.md](runtime/rumors.md) |
| Herds | runtime | P2 | on | [runtime/herds.md](runtime/herds.md) |
| Predators | runtime | P2 | on | [runtime/predators.md](runtime/predators.md) |
| Fates | runtime | P3 | on | [runtime/fates.md](runtime/fates.md) |
| Veterans | runtime | P3 | on | [runtime/veterans.md](runtime/veterans.md) |
| Scenario | runtime | P1 | not returned (T-003) | [runtime/scenario.md](runtime/scenario.md) |
| stream core | data | infra | on | [data/stream-core.md](data/stream-core.md) |
| stream relics | data | P4 | on | [data/stream-relics.md](data/stream-relics.md) |
| stream wardrobe | data | P4 | on | [data/stream-wardrobe.md](data/stream-wardrobe.md) |
| stream economy | data | P1 | on | [data/stream-economy.md](data/stream-economy.md) |
| stream behavior | data | P2 | on | [data/stream-behavior.md](data/stream-behavior.md) |
| stream traces | data | P1 | on | [data/stream-traces.md](data/stream-traces.md) |
| stream tech | data | P3 | on | [data/stream-tech.md](data/stream-tech.md) |
| stream build | data | infra | on | [data/stream-build.md](data/stream-build.md) |
| stream recruits | data | P4 | on | [data/stream-recruits.md](data/stream-recruits.md) |
| stream start_content | data | P4 | on | [data/stream-start_content.md](data/stream-start_content.md) |
| stream diplo | data | P1 | on | [data/stream-diplo.md](data/stream-diplo.md) |
| stream town | data | P1 | on | [data/stream-town.md](data/stream-town.md) |
| stream elite | data | P4 | on | [data/stream-elite.md](data/stream-elite.md) |
| stream atlas | data | P1 | on | [data/stream-atlas.md](data/stream-atlas.md) |
| stream fix | data | infra | on | [data/stream-fix.md](data/stream-fix.md) |
| stream cyber (runs inside fix) | data | P3 | on | [data/stream-fix.md](data/stream-fix.md#cyber-layer-and-beast-hunters-in-the-fix-stream) |
| stream synergy | data | P3 | on | [data/stream-synergy.md](data/stream-synergy.md) |
| stream living | data | P3 | on | [data/stream-living.md](data/stream-living.md) |
| stream wanted | data | P3 | on | [data/stream-wanted.md](data/stream-wanted.md) |
| stream gang_fates | data | P3 | written (ADR 0014, 0015) | [data/stream-gang_fates.md](data/stream-gang_fates.md) |
| stream castaway | data | P1 | on | [data/stream-castaway.md](data/stream-castaway.md) |
| stream pa_zone | data | P2 | on | [data/stream-pa_zone.md](data/stream-pa_zone.md) |
| stream rw_world | data | infra | on | [data/stream-rw_world.md](data/stream-rw_world.md) |
| turf | data | P1 | written (ADR 0013 stage 8) | [data/stream-turf.md](data/stream-turf.md) |
| grimdark | data | P4 | written (F5) | [data/stream-grimdark.md](data/stream-grimdark.md) |
| base_raids | data | P1 | written (criminal-paths 4 items 8-10) | [data/stream-base-raids.md](data/stream-base-raids.md) |
| war | data | P1 | written: a war campaign per landed faction that has none | [data/stream-war.md](data/stream-war.md) |
| medical | data | P1 | written (substances 5-6: Apothecary grey list, Flesh Shop black list) | [data/stream-medical.md](data/stream-medical.md) |
| debt | data | P2, P3 | written (docs/ideas/debt.md) | [data/stream-debt.md](data/stream-debt.md) |
| KMM_Vram | assets | - | written 01.12 (4K non-gear textures to 2048, weather particle budget) | [vram.md](vram.md) |
