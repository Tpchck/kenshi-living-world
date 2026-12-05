---
name: Fates
kind: runtime
pillar: P3
status: written (T-003)
switch: "rules/features.json runtime_off: fates"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Fates.lua"
  - "build/KMM_Conductor/_dev/test_fates.py"
  - "build/KMM_Conductor/_dev/test_s6_fates_links.py"

depends_on: ["KMM_Conductor", "KMM_Traces", "KMM_Outlaws", "KMM_Nemesis", "KMM_Deeds"]
last_verified: 2026-11-23
---
# Fates

Source: parent of a4f55e1 (696 lines).

## Purpose
- 20 to 40 named heroes (mercenary, gang boss, army captain, relic hunter, trader) rise, found a camp, change faction, get wounded, are enslaved or die.
- Near a hero's place a squad of his faction and tier appears with the hero's name on its leader.

## How it works
- Far world: `S.ext.fates` (about 10 KB). Daily steps for a share of heroes (`step_p` 0.30) by conductor events (faction wins) and chance; every change is
  `C.emit`.
- Visible: `KMM_Traces.request` squad of the hero's tier to his town; leader renamed with `Character:setName` and `ActivePlatoon:setName`.
  Death of the leader (`isDead` or name changed) ends the hero and a new one replaces him.
- S6: heavy deeds of a hero's squad (Deeds `killed`, `executed`, `captured`) against a law faction -> a hero bounty (Outlaws `add_bounty`,
  `unfairAddToBounty`);
  repeat meeting -> native long memory (`KMM_Nemesis.remember` -> `KMM_Native.remember_lt`).

## State and switches
- `S.ext.fates`. Planned switch with T-003. First error disables until restart (logs/fates.log).

## Known defects and their root cause
- No defect recorded. Heroes are model entities; the squad near the player is made by Traces, so it must be persistent with a vanilla AI package (T-003 rule).
- Outlaws hire into a faction and the hunter bounty link were cut with it (a4f55e1) and must be re-wired.

## Signs in save/log
- Past: logs/fates.log `fate_death`, `fate_*` lines (last 17.11). Planned: a named squad leader in the zone, persistent.

## Duplicates
- Stream living `bars` (gang survivors) and stream traces veterans put named fighters in bars by data; Fates owns only model heroes, the bar rows are data.

## Enslaved leaves a caravan (exit wave 3)
Enslaved hero emits a `slave_caravan` event (Traces queues a slaver caravan; log `acted slave_caravan`, stat `slave_trace`; switch `fates.far_trace=false`). Defect (setFaction on a live squad) and wounded (limb lever) have no proven lever: not done.
