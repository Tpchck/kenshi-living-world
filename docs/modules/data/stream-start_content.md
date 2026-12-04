# Stream start_content

Code: tools/streams/start_content.py. Rules: rules/start_content.json. Concept: docs/ideas/start-content.md (playtest 04.12).
Test: tools/streams/test_start_content.py. Called by fix.build before recruits. Data only; no new record, no sid range.

A mod's start squad whose start town is the mod's own town is listed in that town's `residents`: Progenitor with the Cyborg
Praetorian Guard in The Eternal Laboratory (Hive Cybernetics), the Red Remnants in Black Scratch (Radiant Ancient Hive; Queen
Fayane is dropped from the squad, she stands in the vanilla vault prisoners squad). The recruits stream reads the new residents
as reachable characters afterwards. Rows with a missing record are skipped.

Switch: `enabled`. Counters: startc_added, startc_dropped, startc_skip, startc_off.
Faction: the squads carry no faction ref on purpose. 1609 of 2699 town resident templates in the merged data have none (the town's faction applies; docs/vanilla/ref/ai-packages-data.md "faction that owns a town listing it"), so no ref is added.
Passive sign: build report counters; in game the squads stand in those towns. Unproven in game.
