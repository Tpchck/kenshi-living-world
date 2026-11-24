---
name: Rumors
kind: runtime
pillar: P3
status: written (T-003)
switch: "rules/features.json runtime_off: rumors; data twin: rules/living.json row rumors"
files:
  - "build/KMM_Rumors/scripts/init/KMM_Rumors.lua"
  - "build/KMM_Rumors/scripts/kmm_rumors_towns.lua (build/KMM_Rumors/tools/gen_towns.py)"
  - "build/KMM_Rumors/_dev/test_forms.py, test_news.py, test_visibility.py; build/KMM_Rumors/tools/test_rumors_world.py"

depends_on: ["KMM_Conductor chronicle", "stream living"]
last_verified: 2026-11-23
---
# Rumors

Returned in T-003 from the parent of a4f55e1 (v0 with V2 to V6). Reads the conductor journal in memory (chronicle.log is the fallback).

## Purpose
- Barmen and traders speak of real events: a town fell, a caravan was robbed, a boss is dead; a journal line records what the player heard.

## How it works
- Source: chronicle.log (TSV contract of the conductor). Delivery: `Character:say(text)` for an NPC near the player; journal
  `ManagementScreen.getSingleton():addMessage(owner, msg, ML_NORMAL)` (marker `journal: addMessage ok`); small talk of the town on entry (V4).
- Delay: the news travels at `NEWS_SPEED` 18000 units per game day, cap `NEWS_MAX_DAYS` 7; big events and heralds (refugees, caravan nearby) are faster;
  distortion by narrator role (character template name) and distance.
- Heard ids are string keys only (review 3 N3/N4: a number key went through KC.ser %.6g; number keys of an earlier build become strings on
  adoption).
- Told rumours, heralds' news and the forms ledger live in the conductor state `C.state().ext.rumors` (review 2 R2: one save owner,
  saved in parts; the old sdata keys were cut at 4095 bytes). An older save: the old keys are read once at load and move in
  (`told list moved into the conductor state`); after that the old keys are written empty. Mirror: logs/rumors_told.tsv.

## State and switches
- Told-list in the conductor state (`ext.rumors`). Switch `runtime_off: rumors` (KMM_Gov). Language `LANG` "en". Mod KMM_Rumors in rules/load_order.json.

## Known defects and their root cause
- `VISIBILITY day=3 events=0 shown=0` (18.11, 21 lines): not a defect of the module. Rumors stood in runtime_off then (98fb998), the tick never read the
  conductor journal (chronicle.log of that session holds 40 events) and the only lines were written by the save hook. On 16–17.11, with the tick on, 18.5 %
  of the events reached the player (`told event=`, `journal: addMessage ok`). T-003: a save without a read in the session writes `VISIBILITY skipped`.
- Own text through `say` (a vanilla speech bubble) and the vanilla message log; lines in vanilla dialogue for fixed events stay with the living stream.
- T-003 re-wired the Nemesis journal check (journaled, chronicled, greet_said); the module publishes with rawset and reads the conductor with rawget.

## Signs in save/log
- rumors.log `VISIBILITY ... shown > 0`, `journal: addMessage ok`; a rumour line said by a barman with a real event text.

## Duplicates
- Stream living row `rumors` and synergy `reactions` put event-gated lines into vanilla dialogue by data. Data executes lines for fixed events, the module
  only for model events.
