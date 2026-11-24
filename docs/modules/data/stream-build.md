---
name: stream-build
kind: data
pillar: infra
status: on
switch: "rules/streams/build.json (no enabled flag)"
files:
  - "tools/streams/build.py"
  - "tools/streams/test_build_menu.py"
  - "rules/streams/build.json"
  - "docs/BUILD_TREE.md"
  - "build/KMM_Build/KMM_Build.mod"

depends_on: ["stream tech", "tools/fast/lo.py"]
last_verified: 2026-11-23
---
# Stream build

## Purpose
- The player's build menu has one entry per kind of building and a single research tree: no duplicate wall, door or table from ten mods.

## How it works
- A building shows if a reachable research enables it (`RESEARCH.enable buildings`); menu entry = (building category, building group).
- A duplicate is hidden by removing its link from `enable buildings` (towns and saves still reference the building sid); near-duplicates share one native
  `building group` (variants cycle with arrows); an empty research gets `blueprint only`; research levels only go up; relic mod technologies stand behind
  Relic Studies.
- Analysis (`World`) is shared by the generator and tools/streams/test_build_menu.py. Records are never deleted.

## State and switches
- Rules only; vanilla buildings stay in their category (project rules: dedup does not move vanilla buildings).

## Known defects and their root cause
- None recorded.

## Signs in save/log
- Build menu in game (not read passively); verify_all test_build_menu green.

## Duplicates
- Stream tech and stream fix (`production_cap`) touch buildings as well; build owns visibility and groups, tech owns new buildings.
