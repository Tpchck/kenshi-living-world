---
name: stream-town
kind: data
pillar: P1
status: on
switch: "rules/streams/town.json (tasks, bar_task, vanilla_share, roles, pcr; townsfolk, night_addon, regen: enabled)"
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
- `night_addon` (rules/streams/town.json, `enabled`): N1. Resident packages with no sleep routine (own or inherited) get the vanilla addon "night shifts" (14461: sleep 23-8, wake at alarm) by `inherits from`, in a cloned package. Never: guards, patrols, gate keepers, shopkeepers, followers, cage and slaver packages (`skip_tasks`, `skip_names`), uniques, slaves, traders, roaming squads, squads that got a schedule or PCR variant. Counters `night_squads`, `night_packages_new`, `night_pkg_guard|has_sleep|ok`, `night_skip_unique_slave`. Full stream run on the merged data: 58 squads, 4 new packages (vanilla-share bar regulars, market workers); tools/test/test_town_night.py checks the pass alone.
- `townsfolk` (rules/streams/town.json, `enabled`; concept docs/ideas/townsfolk.md): a thin town of United Cities, Empire Peasants, Holy Nation, Swampers or Tech Hunters (towns and villages only, never camps, ruins, type-1 outposts, Holy Mines, shops under `min_members`) gets `residents` links to that owner's vanilla civilian template until its merged civilian count (vanilla and every mod; `residents` v0 copies, `default resident` once, `bar squads` v0 x chance, civilian characters only) reaches the floor 6; at most +4 people per town, 120 in total. Variant towns are judged by their own lists. No new character or template: the linked templates already carry our roles, `regenerates` and the night addon. Counters `town_folk_towns|links|people`, `town_folk_faction:<name>`, `town_folk_people:<name>`, `town_folk_full|skip_kind|skip_empty`. On the merged data: 14 towns, 32 links, 49 people (United Cities 8 towns 31, Empire Peasants 2 towns 8, Holy Nation 2 towns 6, Swampers 2 towns 4; total cap 120 not reached); counting is by expected people (leader plus average of the squad ranges); tools/test/test_town_folk.py. Load cost: none at runtime, 32 extra refs in KMM_Town.mod.
- Rules only. `regen` (rules/streams/town.json, `enabled`): world cycle L1, `regenerates` true on every resident template of a living town (docs/ideas/world-cycle.md); not on uniques, roaming squads, KMM_* records or templates used only by ruin, lab or camp towns (types 4, 9, 0, 10). Report counters `regen_*` (templates, had, set, skip_*). Existing spawned residents keep their old package until respawn.

## Known defects and their root cause
- None recorded for data. A prior Town runtime crash (17.11) is not related to this stream.

## Signs in save/log
- A thin town's residents in a save hold the owner's civilian template (kmod.py on a town not yet visited or regenerated; a stored town population of an old save may keep the old people: unproven); build counters `town_folk_*`.
- Resident squads of a town refill slowly after losses; build report counters `regen_set_*`.
- Residents of the market and bar packages sleep at night (home or bed) instead of walking 24 h; kmod.py shows the "[night]" package names.
- Residents in a bar in the evening (observable; planned T-003 acceptance); kmod.py shows package ids of resident squads.

## Duplicates
- Mods Live Streets, Citizens Redux and Idle Stands run schedule packages too; one owner per squad by the `crc32` choice and the PCR list.
