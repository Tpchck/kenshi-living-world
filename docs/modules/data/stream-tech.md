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
- Relics are reached through a research tree "Relics" over Crafting Redux: research relics -> expedition kit (T0-T1) -> forged armour (T2) and weapons (T0-T2)
  ->
  reconstruction of a cogitator (new component Relic AI Core) -> relic gear T3. Only Imperial (human) gear from the wardrobe catalog.

## How it works
- Only new records: RESEARCH, BUILDING, BUILDING_FUNCTIONALITY, ITEM. Anchors are Crafting Redux researches when present, else vanilla ones (`anchors`).
- Blueprints and crafted items map to catalog items; third-party relic technologies sit behind Relic Studies (stream build).

## State and switches
- Rules only. A research already finished in a save stays.

## Known defects and their root cause
- None recorded.

## Signs in save/log
- The research tree shows "Relics" in the research window (kmod.py: RESEARCH records in KMM_Tech).

## Duplicates
- Stream build orders the same research tree (levels, hiding duplicates); stream synergy `loot` gives boss blueprints for his own gear. One owner per research
  record: tech creates, build orders.
