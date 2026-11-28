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

depends_on: ["stream-fix"]
last_verified: 2026-11-26
---
# Stream castaway

Part of the fix stream; new game only. The Castaway start is the only start in the menu (Relic Test hidden by REMOVED,
records and sids stay for the save).

## Purpose
- Six primarchs of race Astartes (Elite) (forced in the creator) start at the edge of Flats Lagoon (19462, 47373), playtest
  word 28.11: Horus (leader, bounty 30000), Angron 27000, Perturabo 24500, Konrad Curze 23000, Mortarion 21500, Fulgrim
  18000, each wanted by the United Cities and the Holy Nation; combat 49-55, other fields 46-55, stats randomise 5; 50000
  cats, rags and one junk weapon each (fix.json survival_start; fix.py builds the start). Each has a ready WANTED poster
  (synergy posters) that is never recalculated; editor changes do not reach the data.
- The world flag of the start (tools/streams/castaway.py): a member-less FACTION "Castaways" (relation 0, not real) and a
  WORLD_EVENT_STATE "player ally: marker"; the Castaway NEW_GAME_STARTOFF sets the marker relation to 100, so the state is
  true only in this start. tools/session_report.py reads it to know the start.

## How it works
- Stats: CHARACTER stats randomise 5; the build fails when a combat skill leaves 20-60. Start position by the full-map raster
  calibration on 383 vanilla town instances.
- Nothing else hangs on the flag. The first pressure comes from the vanilla world: bounty hunters are the top roaming spawn of
  the Flats Lagoon biome; Dust Bandits live in the neighbouring Shem biome (11+ km).

## State and switches
- `castaway_world.enabled`, `survival_start.enabled`, `test_start.enabled` in fix.json. Records keep sid (registry key `cast:`).

## Known defects and their root cause
- 26.11 lore check: the Dust Bandit nest, raid, camp and Hub bar rivals (built for the 21.11 start in The Hub, left after the
  start moved to Flats Lagoon on 22.11), the barge, the magistrate's strongbox, the recovery party of UC guards, the barge wreck
  and its talk had no support in the game data; removed. Root cause: lore written without a check against the data
  (a lore idea now gets an independent check against the data before it becomes data).
- The marker is `not real`; that a not-real faction still takes the relation 100 from the start is not seen in game [?].

## Signs in save/log
- Squad of 6 named primarchs in Flats Lagoon, 50000 cats, six WANTED items in the poster shops and boards; the Castaways
  marker has player relation 100; every start character's bounty 15000 or more (session_report T-013 block).

## Duplicates
- None; it is the single owner of the Castaway world flag.
