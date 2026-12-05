---
id: T-016
status: installed 2026-11-26 20:45 (main 193b2f9), signs pending (docs/state.md)
block: playtest 26.11 12:43..13:08 (new game, 2 game days) and the owner's word 26.11 evening
decision: docs/decisions/0001 (fix at the cause), 0005; the owner's word on ore (below)
install: one build after all steps, game closed
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-016. Retreat and regroup, clothing, shop relics, camp leftovers, ore by vanilla levers, visibility count

## Why
Playtest 26.11: no crash, no Lua error, probe 49/49. Not working or wrong:
- Shelter after a flee is never checked: the walk check drops itself in the same scan (KMM_Self.lua), the report counts it
  as done. There is no regroup after a flee.
- Bar Thugs wear enemy-culture clothes (save: foreign_culture 70): a faction without its own culture takes trophy gear
  of every enemy at <= -50, because the trophy filter needs a loot group it does not have (wardrobe.py).
- The test item "Alpha Power Backpack (Superman Test Version)" (180-TEXT TEXTURE.mod, 20x20) is sold in 17 shops: the
  mod adds it to the vanilla "adventure shop" vendor list; rules/excluded_mods.json only keeps it off NPCs.
- The removed Astartes outpost (1033-TEXT TEXTURE.mod) still stands empty near Flats Lagoon: TOWN REMOVED does not take
  the town instance (leveldata.level) and its 97 buildings (zone.36.43.zone) out of the map; the engine still reports a
  town there and the rumor road branch is silent inside it.
- Ore: the owner's word 26.11 — an economy on real mining is not built; its goals (scarce metal, the Iron Famine phase,
  metal price, fights over metal) go through levers that surely work.
- Visibility pct 0 on game day 2 is the news delay working; the count includes events that cannot be told yet or ever.
The knockout window stays as is: the owner's word 26.11, not important; its signs leave the acceptance list.

## Steps (one commit each)
1. KMM_Self: one scan time for shelter stamps, walk check before step; the town name in the shelter line; regroup after
   a flee (a squad back to its task once enough stand and no enemy is close; lever checked in docs/engine); flee tiers
   for factions without an entry from their behavior archetype, not the flat 0.5.
2. Wardrobe: no trophy pool without a loot group; Bar Thugs get a loot group (selfmade, savage); gear_freq treats
   lore_group selfmade as mixed.
3. Economy: items of rules/excluded_mods.json leave every VENDOR_LIST (except the ones marked to stay in their mod's
   shops); a build check: no civilized-town shop sells an excluded or RELIC/PA item.
4. zone_fix: for every camp of relics.json remove_camps, delete its town instance and the buildings its mod placed in
   the town radius (KMM_Fix leveldata, empty-target instances, the same lever CATO V4 and Reactive World use).
5. Ore: the conductor's ore model stands alone (no inputs from real mines); KMM_Ore retired; its signs and docs closed.
6. Rumors: VISIBILITY counts deliverable events only; a town with no speaker does not silence road news and the journal.

## Signs (new game)
`shelter walk ... d1<d0`, `regroup:` lines; save: Bar Thugs foreign_culture near 0; no Alpha backpack in trader
inventories; no buildings at (20746, 53047); VISIBILITY over deliverable events.

## Notes after review (26.11)
- Step 1: regroup is watched, not written: the line comes only once the squad has left its retreat package; if the engine
  never returns squads to their task, the lever is data (an end condition on the KMM Retreat package), not Lua.
  Flee by archetype for factions without a run away value is not done: the flat flee_loss_share 0.5 stays as the rule for
  factions whose data has no value (vanilla leaves the field unset for them).
- Step 2: emptying the trophy of every faction without a loot group was dropped (characters are shared across factions, the
  profiled factions left their tier corridors), and so was a Bar Thugs profile (it moved the shared tier shaping of Starving
  Bandits and Band of Bones); Bar Thugs get no trophy pool through wardrobe.json relations.no_trophy.
- Step 5, paths closed by the retirement (no caller left; the code stays inert in the conductor): player_mined, npc_mined,
  town_mined, base_ore; ore_claim and the ore tax; BASE_ORE and ore_motive; the ore raid on the player's mine (Econ, Sync);
  the mine worth for Nemesis and the base value for Traces. ore_step (demand, supply, stress, famine) runs on.
  KMM_Town: a character at work on any non-machine building is no porter (it asked KMM_Ore before).
