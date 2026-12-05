---
id: T-022
status: installed 2026-11-27 06:02 (main); signs wait for a new game
block: audit 27.11 blocks D and F: goods and tempo that a player meets in the world
decision: docs/decisions/0001 (fix at the cause), 0005
install: done with T-018 step 6 and T-023
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-022. Quest goods, dead goods and farm tempo

## Done
- Quest items (Morse's Ring, the Red Wine bottles, "A bill for 10,000 cat", CPU Unit) are off the KMM Treasure lists
  (rules/streams/fix.json treasure.exclude_rx). Dead items above 5000 are not handed to shops by theme (economy.json items.intro.max_value).
- Six maps to removed camps, the "fire rain" note and the changelog item 93 leave every shop and loot list; 93 leaves the
  pockets (rules/excluded_mods.json items, economy.json items.intro.inventory_drop).
- Farms of other mods that MEGA never touched grow x5 and are harvested x2 slower (economy.json farm_pace, 38 farms; Wood Farm,
  SC crystal Farm and Pasture stay). The switch is `enabled`.
- Voices for Cyber Punks, Desert Divers and Shem Residents (rules/lore/faction_voices.json).

## Checked and not done (27.11)
- Flats Lagoon artifacts "raised 100x by Towns Expansion": not in the data (no Towns Expansion item above 50000).
- Food prices (Crabmeat Ration, Grand Fish): no per-item price mechanism; a lower outlier ratio would hit other goods.
- Beast speeds (F4): the Pathfinding pack restores clones to their species values; nothing to fix.
- Anatomy (F3): 62 races carry MEGA 60/60/60/60/80, 109 vanilla 80/140/140/40/80. A matter of taste, not a defect; look again
  if combat shows a skew.
- Campaigns E2, E5, E7: each needs a new mechanism (ally campaigns by relations, tribute campaigns for 28 factions, prisoner
  reaction); the audit numbers differ (131 hostile campaigns; tribute victory on 14 of 42 revenge). Not now.
- Heir of a boss (E4): no unique in the data; Nemesis and ladder already cover the role.
- Capture variants (E1): foreign `override town` variants do not forbid our capture; the engine's choice order is unproven
  (docs/engine/world.md [?]); 66 pairs in 30 Reactive World towns are deliberately not linked. If captures are not seen in
  play, put our variant first in the list (tools/streams/ws_own.py).

## Acceptance signs
- A new game: no quest item in the treasure lists, no map to a removed camp in a bar or shop; farms built by the player yield in
  the tempo of the town farms. Voices: the three factions answer "What is the word on the world?" (35 % chance).
