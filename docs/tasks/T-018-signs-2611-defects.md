---
id: T-018
status: ready (waits for the playtest choice)
block: signs of the playtest session 26.11 22:39..23:03 (new game, save "Ordo Hermeticum")
decision: docs/decisions/0001 (fix at the cause), 0004, 0005
install: one build after all steps, game closed
---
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

## Out of scope
- New content. Shelter and regroup (no successful case yet: Black Dog_0 had no town in reach, then died; next session).

## Acceptance signs (new game, passive)
- Save: the starting town bar holds no RELIC, T5 or power armour, worn or carried.
- Save: a gate hunter squad exists in a town with a gate.
- stock.log: no quantum over 16 ms. Traces: a lost persistent squad names its reason.
