---
name: stream-town
kind: data
pillar: P1
status: on
switch: "rules/streams/town.json (tasks, bar_task, vanilla_share, roles, pcr); no enabled flag"
files:
  - "tools/streams/town.py"
  - "rules/streams/town.json"
  - "build/KMM_Town/KMM_Town.mod"

depends_on: ["runtime Town (planned)", "CitizensRedux mod"]
last_verified: 2026-11-23
---
# Stream town

## Purpose
- Residents of towns live by a schedule: work or apprentice at a bench, storage, patrol, shopping, bar in the evening, sleep, wake at alarm.

## How it works
- New AI_TASK "KMM go to the bar and drink" (GO_TO_THE_BAR_AND_DRINK has no record in vanilla) and AI_PACKAGE variants: clone of the resident package (all
  goals and addons kept)
  plus schedule goals from vanilla AI_TASK records.
- Existing SQUAD_TEMPLATE residents (TOWN / FACTION residents, bar squads, housemates): only the "AI packages" link changes, replaced by a variant with the
  same priority;
  variant by `crc32(sid)` among [vanilla, A, B]. Traders, caravans (roaming) and KMM_* records are not touched. `pcr`: 4 explicit squads from CitizensRedux.
- Vanilla buildings, furniture, BUILDING_FUNCTIONALITY, TOWN and foreign overrides stay.
- The Lua half (porters) was cut in wave 1; this stream writes data only (docstring).

## State and switches
- Rules only. `regen` (rules/streams/town.json, `enabled`): world cycle L1, `regenerates` true on every resident template of a living town (docs/ideas/world-cycle.md); not on uniques, roaming squads, KMM_* records or templates used only by ruin, lab or camp towns (types 4, 9, 0, 10). Report counters `regen_*` (templates, had, set, skip_*). Existing spawned residents keep their old package until respawn.

## Known defects and their root cause
- None recorded for data. A prior Town runtime crash (17.11) is not related to this stream.

## Signs in save/log
- Resident squads of a town refill slowly after losses; build report counters `regen_set_*`.
- Residents in a bar in the evening (observable; planned T-003 acceptance); kmod.py shows package ids of resident squads.

## Duplicates
- Mods Live Streets, Citizens Redux and Idle Stands run schedule packages too; one owner per squad by the `crc32` choice and the PCR list.
