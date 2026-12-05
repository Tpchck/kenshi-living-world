> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Townsfolk: a civilian stratum in the towns of the larger factions

Playtest 01.12: split town people into permanent townsfolk (peasants, citizens, villagers) and the rest; settle plain
civilians where a faction's lore has them, for fullness, with no overlap with vanilla or other mods and a low load.

## What is there (research 01.12, merged data)
- Vanilla already has the stratum as templates; towns hold people in `residents` (v0 count), `default resident`, `bar squads`.
  - United Cities: UC Citizen 54021 ("Civilian family UC" 54022, in 17 towns), Citizen 465 (1125, 1122).
  - Empire Peasants (faction 51646): Empire Peasant 51648, Peasant Farmer 54296, Farmer 1206; templates 56208, 54302, 56207.
  - Holy Nation: Holy Citizen 43349/40558 (43350, 40559), Holy Farmer 43929 (43930, 43928, 43931).
  - Swampers: Swamper Non-Gang 49311 (49312, 56173). Hub: hub squatters 44426. Anti-Slavers: unarmed 62177 (64397,
    1532829). Tech Hunters: Drifter 2205 (3950, 2206). Nomads and the Western Hive are already full.
- Mods already feed the same lists (Kaizo 29 civilian templates in 63 towns, More Workmen bar workers in 52, Holy
  Villages 19, Towns Expansion, CitizensRedux 8, Reactive World squatters). Our town stream adds nobody: it re-roles
  residents (worker, craftsman, civilian, bar regular, watch), sets `regenerates` and the night addon.
- Thin towns (civilians, estimate): UC Catun 0, Heft 1, Stoat 1, Ska 1, Sho-Battai 2, Outlands Fishing Village 2;
  Holy Mines 0; Swamp Village 0, Mud Town 2; Empire Village 0; Flotsam Village 0.

## Who gets the stratum (lore check 01.12)
- United Cities: 54022 "Civilian family UC", 54020 "Civilian solo UC small", Citizen 465 templates. Catun with care.
- Empire Peasants: 54302 "Farm hut UC", 56207 (Peasant Farmer); never 56208 "peasant vagrants" (beggars, bar_caps).
- Holy Nation: 40559 "Civilian solo holy -small" in towns; 43930 (7-10 farmers) only in farm villages.
- Swampers: 49312 "Swamper resident solo" only (56173 is a smuggler caravan).
- Hub: 44426 squatters, Hub only. Tech Hunters: 2206 "Drifter solo", towns of type 2-3 only, never type-1 outposts.
- No: Shek (warrior culture, no vanilla civilian; mod Shek Peasant and Kaizo squatters stay theirs), Flotsam (no
  civilian template; Holy Farmers there invert the lore), Anti-Slavers (62177 is the diplomat class, no civilian
  template), Traders Guild, Southern Hive, Cannibals, Reavers, Skin Bandits, Kral's Chosen, Berserkers, mod gangs.
- Thin by design, never filled: Holy Mines (labour and prison site), camps (type 9), outposts (type 1). Empire Village
  and Ska are not found by name: counted from data, not from this list.

## Lever (data only, town stream)
- A `townsfolk` part of tools/streams/town.py: for each placed town of a listed owner whose merged civilian count
  (vanilla + mods, counted by the civilian templates above and the mod civilian templates) is under the floor (6),
  add `residents` links to the owner's vanilla civilian template until the floor; a cap per town (+4) and in total.
  Variant towns (malnourished, destroyed, overrides) get the same rule from their own counts; ruins and camps never.
- No new characters or templates. The new residents take our existing roles, `regenerates` and the night addon.
- Switch and counters `town_folk_*`; one test.

## Risks and signs
- Towns already in the save may keep their stored residents (vanilla stores town population): the sign may need a
  regenerated or newly visited town. Unproven.
- CPU: live characters exist only in the loaded zone; +4 civilians per thin town is small; unmeasured.
- Passive sign: the civilian template of the owner among a thin town's residents in a save (save-inspect).
