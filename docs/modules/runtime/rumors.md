---
name: Rumors
kind: runtime
pillar: P3
status: deleted-planned-back
switch: "planned: rules/features.json key rumors (T-003); data twin: rules/living.json row rumors"
files:
  - "git show a4f55e1^:build/KMM_Rumors/scripts/init/KMM_Rumors.lua"
  - "git show a4f55e1^:build/KMM_Rumors/scripts/kmm_rumors_towns.lua"
  - "git show a4f55e1^:build/KMM_Rumors/tools/gen_towns.py"

depends_on: ["KMM_Conductor chronicle", "stream living"]
last_verified: 2026-11-23
---
# Rumors

Source: parent of a4f55e1 (v0 with V2 to V6). Reads logs/chronicle.log written by the conductor.

## Purpose
- Barmen and traders speak of real events: a town fell, a caravan was robbed, a boss is dead; a journal line records what the player heard.

## How it works
- Source: chronicle.log (TSV contract of the conductor). Delivery: `Character:say(text)` for an NPC near the player; journal
  `ManagementScreen.getSingleton():addMessage(owner, msg, ML_NORMAL)` (marker `journal: addMessage ok`); small talk of the town on entry (V4).
- Delay: the news travels at `NEWS_SPEED` 18000 units per game day, cap `NEWS_MAX_DAYS` 7; big events and heralds (refugees, caravan nearby) are faster;
  distortion by narrator role (character template name) and distance.
- Told rumours are kept in the save (`kmm_rumors_told`) and mirrored to logs/rumors_told.tsv.

## State and switches
- Told-list in the save. Planned switch with T-003. Language `LANG` "en".

## Known defects and their root cause
- `VISIBILITY day=3 events=0 shown=0 ...` in every session (rumors.log, 428 lines): no event reached the player. In those sessions chronicle.log held no new
  event
  lines; root cause not determined offline. To check: chronicle path and read offset, event types in the pool, town coordinates in kmm_rumors_towns.lua.
- Own text outside dialogue (`say`) is the pillar risk; T-003 asks for lines through vanilla dialogue (say / I_SEE) where possible.
- Nemesis journal check against Rumors (journaled, chronicled, greet_said) was cut in a4f55e1 and must be re-wired.

## Signs in save/log
- rumors.log `VISIBILITY ... shown > 0`, `journal: addMessage ok`; a rumour line said by a barman with a real event text.

## Duplicates
- Stream living row `rumors` and synergy `reactions` put event-gated lines into vanilla dialogue by data. Data executes lines for fixed events, the module
  only for model events.
