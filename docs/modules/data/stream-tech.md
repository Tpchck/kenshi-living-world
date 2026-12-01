---
name: stream-tech
kind: data
pillar: P3
status: on
switch: "rules/streams/tech.json (no enabled flag)"
files:
  - "tools/streams/tech.py"
  - "rules/streams/tech.json"
  - "build/KMM_Tech/KMM_Tech.mod"

depends_on: ["stream wardrobe", "Crafting Redux (optional)", "data/catalog.json"]
last_verified: 2026-11-23
---
# Stream tech

## Purpose
- Relics are reached through a research tree "Relics" over Crafting Redux: remote loot yields Relic Studies -> expedition kit (T0-T1) -> forged armour (T2) and weapons (T0-T2)
  ->
  reconstruction of a cogitator (new component Relic AI Core) -> relic gear T3. Only Imperial (human) gear from the wardrobe catalog.

## How it works
- Creates new RESEARCH, BUILDING, BUILDING_FUNCTIONALITY and ITEM records; the sole existing-record edit is the remote carrier's blueprint reference. Anchors are Crafting Redux researches when present, else vanilla ones (`anchors`).
- Relic Studies is blueprint-only and carried by the remote Imperial Remnant Commissar; a town-house research bench cannot open the relic tree directly.
- Blueprints and crafted items map to catalog items; third-party relic technologies sit behind Relic Studies (stream build).

## Late money sink
- `money_sink` in the rules (switch `enabled`, fixed sids 827000-827099 of KMM_Tech.mod): five repeatable researches that improve
  the buildings of a donor research, paid in cats (30000-80000) and rare goods. Concept and unproven points: docs/ideas/money-sink.md.
- Counters: `money_sink_new`, `money_sink_money`. Test: tools/test/test_money_sink.py.

## State and switches
- Rules only. A research already finished in a save stays.

## Known defects and their root cause
- None recorded.

## Signs in save/log
- The research tree shows "Relics" in the research window (kmod.py: RESEARCH records in KMM_Tech).
- Money sink: RESEARCH 827000-827004 in a save; a repeat counter above 1 on one of them.

## Duplicates
- Stream build orders the same research tree (levels, hiding duplicates); stream synergy `loot` gives boss blueprints for his own gear. One owner per research
  record: tech creates, build orders.
