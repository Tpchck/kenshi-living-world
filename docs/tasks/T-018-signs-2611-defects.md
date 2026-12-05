---
id: T-018
status: installed 2026-11-27 06:02 (steps 1-6); signs wait for a new game or a long session
block: signs of the playtest session 26.11 22:39..23:03 (new game, save "Ordo Hermeticum")
decision: docs/decisions/0001 (fix at the cause), 0004, 0005
install: one build after all steps, game closed
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-018. Defects the 26.11 evening session showed besides the crash (crash: T-017)

## Steps (one commit each)
1. Starting bar and relics (ADR 0004). Flats Lagoon bar squads include "The Strange Merchant Squad 01 Selling Power
   Armor" (1997-TEXT TEXTURE.mod); the save's Tech Hunters_13 holds "The Unyielding Terminator Blueprint"
   (161-TEXT TEXTURE.mod). The squad moves out of the town bar to a lore-fitting remote carrier; the relic guard counts
   inventories and vendor lists of bar squads, not only worn gear.
2. Relic carriers. Talon Armor MkIV (464-Expanded Vanilla Armor.mod, RELIC in rules/gear_world_lock.json) sits in
   Tech Hunters_60. By the session read the squad comes to the town bar: tools/streams/bar_caps.py relocate() treats a
   squad spawned only by remote biomes as a far carrier even when its packages send it to town bars. Confirm in the data,
   then exclude squads with town or bar packages from carriers.
3. Culture clash metric. tools/catalog.py keeps only five wearers per item (`worn_by` most_common(5)), tools/gear_freq.py
   counts any other faction as foreign: 406 of the 407 clashes in the save are mostly this. The metric gets the full
   wearer set; the Bar Thugs sign of T-016 is read again after that (their clothing comes from template
   45487-Dialogue.mod).
4. Elite gate squad. Flats Lagoon residents list `KMM Gate Hunter Gate Mercenaries`, the save holds none. Hypothesis:
   `adventurer gate guards` (50395-rebirth.mod, 8 copies) takes every gate building. Confirm, then fix in
   tools/streams/elite.py.
5. Persistent squads leave the engine lists within minutes (The Gorilla Bandits_0 22:53:24, Garrus_0 22:54:25, no world
   reload then). Find which: dead, platoon key renamed, or not kept; Blackshifters_2/3 fall inside a world reload and
   are not evidence.
6. Tick spikes: Stock scan 20..34 ms (target under 16 ms, T-015), Nemesis peak 64 ms.

## Done 27.11
- Step 1: pockets and backpacks of bar squads lose relics above the vendor cap and power backpacks (the squad stays in the bar:
  the blueprint was in a pocket, not worn). Step 2: squads with town or bar AI packages are no far carriers (slots 117 -> 92).
- Step 3: catalog `wearers` holds every wearer faction; foreign culture in the 26.11 save 406 -> 197 (the rest is real or disputed).
- Step 4: our gate entry is one priority above the vanilla one (3 vs 2); unproven how the engine orders it. If no gate hunter
  squad appears, the next lever is the vanilla count minus one in those towns.
- Step 5: a lost persistent squad logs its age, the faction list size and the loaded squads with its template.

## Out of scope
- New content. Shelter and regroup (no successful case yet: Black Dog_0 had no town in reach, then died; next session).

## Acceptance signs (new game, passive)
- Save: the starting town bar holds no RELIC, T5 or power armour, worn or carried.
- Save: a gate hunter squad exists in a town with a gate.
- stock.log: no quantum over 16 ms. Traces: a lost persistent squad names its reason.
