---
name: stream-gang_fates
kind: data
pillar: P3
status: written (ADR 0014)
switch: "rules/gang_fates.json enabled"
files:
  - "tools/streams/gang_fates.py"
  - "rules/gang_fates.json"
  - "tools/test/test_gang_fates.py"

depends_on: ["stream synergy", "stream living", "KenshiLua (LUA_SCRIPT records)"]
last_verified: 2026-11-29
---
# Stream gang_fates

Part of the fix stream, right after living. Counters `liv_fate_*`. Fixed sids 801000-801999 of KMM_Fix.mod (a block of 50
per gang by its permanent number `n`; two script records and a probe from 801990); the sid registry is not used.

## Purpose
- Everything a player meets of a gang's fate is data gated on world states.

## How it works
- Gates on the gang's own spawned squads (gone; starving; broken ones also led) and on its campaigns: a raid that needs the
  chief down waits for a successor, every other one needs the chief free. Our dialogue triggers get the same.
- New per gang: up to two successors with their squads, road squads and raid copies under `led`, starving squads (halved,
  gear up to T1, no crossbows), half-size splinter bands (also in two neighbouring regions unless they wear heavy gear),
  an enemy squad on the land of a slaughtered gang (scavengers when no hostile faction shares the land), a host squad on
  the land of a gang that joined it. The gone, starving and led states are never true for vanilla.
- Writes build/KMM_Conductor/gang_fates.json for the runtime.

## State and switches
- `enabled` false: no record, the json says disabled. Records leave the mod then: only for a new game.

## Known defects and their root cause
- Three vanilla dialogue lines of the Dust Bandits start their campaign past the gates (not ours to rewrite blind).
- Campaigns shared with another faction's list are left alone (counter `shared_campaign_skipped`).
- Dust Bandits' vanilla "alive" condition counts a jailed king as alive: their road squads stay while he is held.

## Signs in save/log
- Build report `liv_fate_gangs` 18. Save: platoons "... (starving)", "... (splinter)", "... (new chief)", "New ... Chief's
  band"; no platoon of a vanished gang spawned after its end.

## Duplicates
- Stream living aftermath and bars keep their own records (remnants in biomes, survivors in bars); remnants stop when the
  gang starves, gets a new chief or vanishes.
