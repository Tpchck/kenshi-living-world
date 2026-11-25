---
name: stream-castaway
kind: data
pillar: P1
status: on
switch: "rules/streams/fix.json castaway_world.enabled and survival_start.enabled"
files:
  - "tools/streams/castaway.py"
  - "rules/streams/fix.json"
  - "rules/synergy_sids.json"

depends_on: ["stream living", "stream synergy"]
last_verified: 2026-11-23
---
# Stream castaway

Part of the fix stream; new game only. The Castaway start is the only start in the menu (Relic Test hidden by REMOVED, records and sids stay for the save).

## Purpose
- Six escaped convicts start in the Flats Lagoon (19462, 47373): an old hand (combat 55 +- 5, bounty 20000 +- 5000), a veteran (45 +- 10, bounty 3000 +- 1000) and four castaways (30 +- 10, bounty 1500 +- 500), 50000 cats, rags
  and one junk weapon. The world has a first pressure: Dust Bandits near The Hub and a first rival in its bar.

## How it works
- Flag: a member-less FACTION (relation 0) and WORLD_EVENT_STATE "player ally: marker"; the Castaway NEW_GAME_STARTOFF sets the marker relation to 100, so the
  state is true only in this start.
  Everything below carries the state in its `world state` (AND):
  nest (copy of the Dust Bandit Camp in the nests of Border Zone, weight `nest.weight`), raid (Dust Bandits FACTION_CAMPAIGN at the player's characters with
  territorial triggers),
  rival (copy of the living bar recruits of a Hub gang, 2-3 members in The Hub's bar). No override of The Hub.
- Stats: CHARACTER stats randomise 9; the build fails when a combat skill leaves 20-60. Start position by the full-map raster calibration on 383 vanilla town
  instances.

## State and switches
- `castaway_world.enabled`, `survival_start.enabled`, `test_start.enabled` in fix.json. Records keep sid (registry key `cast:`).

## Known defects and their root cause
- Earlier starts (Hub, Great Desert) replaced by the Flats Lagoon start (f54d97b). Signs of this start are not yet seen in game (STATUS).

## Signs in save/log
- Squad of 6 in Flats Lagoon, skills inside the template, leader bounty high (15-25k) and others low (1-4k); Dust Bandit Camp in Border Zone; recruits of the Hub gang in The Hub's
  bar.

## Duplicates
- None; it is the single owner of the Castaway world flag. Reactive World towns are not touched.
