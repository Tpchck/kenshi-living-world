---
name: stream-core
kind: data
pillar: infra
status: on
switch: "rules/streams/core.json reassert_base_values (no enabled flag)"
files:
  - "tools/streams/core.py"
  - "rules/streams/core.json"
  - "build/KMM_Core/KMM_Core.mod"

depends_on: ["Pathfinding - Collection Pack", "docs/WH_LAYER.md"]
last_verified: 2026-11-23
---
# Stream core

## Purpose
- Pathfinding values of the third-party pack that the WH layer overwrote come back, so NPC walk the roads and town streets as the pack intended.

## How it works
- `build()` takes the base mod named in `reassert_base_values.from_mod`, and for each item whose listed keys differ (float32 compare) from the
  final chain it writes the base value back through `s.change`. Only values, no new records.

## State and switches
- Rule file rules/streams/core.json. No runtime part, nothing in the save.

## Known defects and their root cause
- None recorded. Compatibility: changes values of existing records only, so a running save keeps its state.

## Signs in save/log
- build/kmm_build_report.json stream `core` counters; verify_all green. No log line in game.

## Duplicates
- Stream fix `owner_restore` restores fields lost to MEGA Item Integration; core handles the Pathfinding pack. Different fields, different owner each.
