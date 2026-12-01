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
- Three primarchs of race Astartes (Elite) (forced in the creator) start on an open plain on the south-east margin of Stobe's Gamble
  (64742, 74758: 23.8 km from the region centre, 3.3 km from the Sniper Valley border, so zone spawns mix both regions and the first pressure includes Old Machine snipers; fine, it adds pressure; playtest 30.11 evening: no town and near none, reaching civilisation is the first challenge; before it the
  edge of Flats Lagoon), playtest word 29.11 (28.11 had six): Horus (leader, bounty 50000), Angron 42000, Perturabo 36000, each wanted by the United Cities
  and the Holy Nation. Every STATS field is set per brother (members[].stats), 35-55 after stats randomise 2: weapons and
  melee highest, attributes in between, civilian lowest; Angron the melee brute, Perturabo the siege engineer (crossbows,
  turrets, engineering), Horus the even warmaster; totals within 5 % of each other (1470-1472). 0 cats
  (playtest 30.11), rags and one junk weapon each (fix.json survival_start; fix.py builds the start). Each has a ready WANTED poster
  (synergy posters) that is never recalculated; editor changes do not reach the data.
- The world flag of the start (tools/streams/castaway.py): a member-less FACTION "Castaways" (relation 0, not real) and a
  WORLD_EVENT_STATE "player ally: marker"; the Castaway NEW_GAME_STARTOFF sets the marker relation to 100, so the state is
  true only in this start. tools/session_report.py reads it to know the start.

## How it works
- Stats: CHARACTER stats randomise 2; the build fails when a combat skill leaves 20-60, a field leaves stats_limits 35-55
  after the spread, or a member names a field the STATS template lacks. Start position by the full-map raster
  calibration on 383 vanilla town instances.
- Nothing else hangs on the flag. The first pressure comes from the vanilla world of Stobe's Gamble (data/world_ref.json):
  Land Bat squads (16 %), blue Gorillos, Southern Hive scouts, Thrall Masters, Tech Hunter mercenaries, smog spiders; nests of
  Beak Things and acid wasps. Nearest places: an empty Old Empire supply outpost 10.1 km (Sniper Valley), Expedition 5 (Tech
  Hunters) 16.6 km, Spring (Anti-Slavers) and Skinhouse HQ (Skin Bandits) 17.6 km.
- The point: inside the region raster (areasmap) 10 km from every town of the world reference, on the flattest open ground
  of the region's middle by the heightmap (fullmap.tif: 400 m rise 90 units, 3 km rise 792; the old Flats Lagoon start had
  726 and 2672), above the 3 km median, so not a basin a lake could fill. Not seen in game.

## State and switches
- `castaway_world.enabled`, `survival_start.enabled`, `test_start.enabled` in fix.json. Records keep sid (registry key `cast:`).

## Known defects and their root cause
- 26.11 lore check: the Dust Bandit nest, raid, camp and Hub bar rivals (built for the 21.11 start in The Hub, left after the
  start moved to Flats Lagoon on 22.11), the barge, the magistrate's strongbox, the recovery party of UC guards, the barge wreck
  and its talk had no support in the game data; removed. Root cause: lore written without a check against the data
  (a lore idea now gets an independent check against the data before it becomes data).
- The marker is `not real`; that a not-real faction still takes the relation 100 from the start is not seen in game [?].

## Signs in save/log
- Squad of 3 named primarchs in Stobe's Gamble at the start, 0 cats (playtest 30.11), three WANTED items in the poster shops and boards; the Castaways
  marker has player relation 100; every start character's bounty 30000 or more (session_report T-013 block).

## Duplicates
- None; it is the single owner of the Castaway world flag.
