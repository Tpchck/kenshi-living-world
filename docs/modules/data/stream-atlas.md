---
name: stream-atlas
kind: data
pillar: P1
status: on
switch: "rules/streams/atlas.json: stronghold.enabled, townlife.enabled"
files:
  - "tools/streams/atlas.py"
  - "rules/streams/atlas.json"
  - "build/KMM_Atlas/KMM_Atlas.mod"
  - "data/atlas_report.json"

depends_on: ["tools/areas.py"]
last_verified: 2026-11-23
---
# Stream atlas

## Purpose
- Inhabited TOWN locations without a faction get one; strongholds and shops get a place in the town life map.

## How it works
- `build()` reads TOWN records with `residents`, `roaming squads`, `bar squads`, assigns a faction to locations without one, writes data/atlas_report.json
  (location report).
  Placement and coordinates are not touched. `stronghold` and `townlife` parts feed runtime GOALS (strongholds) and Stock (guild / specialisation of shops).

## State and switches
- Two flags in rules/streams/atlas.json. Output of the report is read by the conductor generators.

## Known defects and their root cause
- Output depends on the world seed (relations, garrisons) which changes per build; records created later (fix, synergy) therefore take sids from append-only
  registries.

## Signs in save/log
- data/atlas_report.json; towns with a faction in kmod.py.

- Shop rotation never takes a shop out of its last town (`townlife_shop_swaps_kept_last_town` in the report).

## Bar crowd owners
- Three writers touch `bar squads`: the third-party mods (the crowd), Atlas (thins it, runs after Traces), Traces (veteran and survivor rows, before Atlas) and
  Fix (after Atlas: only the `town_squads` row of rules/streams/fix.json and drops of refs to merged factions). Atlas has the last word on the count: it sees
  the Traces rows in the merged data and counts the Fix `town_squads` rows as already present (visitor types, unique bar listings), and never trims a row it
  does not own.
- Passive sign, stream counters: `bar_towns_checked`, `bar_towns_over_types_max`, `bar_towns_under_types_min`, `bar_rows_over_cap` (a visitor or recruit
  row above `visitor_cap` or `visitor_chance`), `bar_rows_from_other_kmm`, `bar_rows_pending_from_fix`. Over/over-cap stay 0; under_min shows towns the
  thinning could not refill. Test: tools/test/test_atlas_bars.py. Unmeasured: Fix drops of merged-faction refs after Atlas (about 7 towns end one visitor
  type short in the built files of 30.11; the Fix row itself is [1, 100], above `visitor_chance`, a Fix change).

## Duplicates
- Reactive World owns the towns it overrides (rw_world); atlas does not touch those.
