# Feature and stream index

One file per feature of the code mod (`meitou/`) and per data stream (`data/`). Pillars P1..P5 are defined in docs/concept.md; `infra` serves
none directly. What was seen in a run, and on which config, is only in docs/state.md; the status below says whether the part is in the build.

Mod map (which mod owns a record, who changes it after, which of our streams touch it): `python -I -X utf8 tools/modmap.py build`, then
`tools/modmap.py who <sid|name|mod>` or grep a mod name in docs/generated/MODMAP.md (one line per mod).

Switches: a feature by its id in "off" of meitou/KMM_Meitou/config/features.json, its numbers in config/<id>.json; a data part by the `enabled`
flags of rules/streams/*.json, rules/living.json and rules/synergy.json.

## Features of the code mod
| id | pillar | file |
|---|---|---|
| director | P1, P2, P3 | [meitou/director.md](meitou/director.md) |
| siege | P1, P3, P5 | [meitou/siege.md](meitou/siege.md) |
| survival | P2 | [meitou/survival.md](meitou/survival.md) |
| hunters | P2 | [meitou/hunters.md](meitou/hunters.md) |
| nemesis | P4 | [meitou/nemesis.md](meitou/nemesis.md) |
| rivals | P4 | [meitou/rivals.md](meitou/rivals.md) |
| racket | P1, P4 | [meitou/racket.md](meitou/racket.md) |
| fates | P3 | [meitou/fates.md](meitou/fates.md) |
| economy | P1 | [meitou/economy.md](meitou/economy.md) |
| rumors | P3 | [meitou/rumors.md](meitou/rumors.md) |
| diplomacy | P1 | [meitou/diplomacy.md](meitou/diplomacy.md) |
| surgery | P2 | [meitou/surgery.md](meitou/surgery.md) |

## Data streams
Helper scripts belong to the stream that calls them: medkits and `_items` to wardrobe, `_shared` to economy, `ws_own` and `elite_trophy` to
elite, `ck_off` to fix.

| name | kind | pillar | status | file |
|---|---|---|---|---|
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
