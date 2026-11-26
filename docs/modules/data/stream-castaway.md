---
name: stream-castaway
kind: data
pillar: P1
status: on
switch: "rules/streams/fix.json castaway_world.enabled and survival_start.enabled"
files:
  - "tools/streams/castaway.py"
  - "tools/streams/castaway_wreck.py"
  - "rules/streams/fix.json"
  - "rules/synergy_sids.json"

depends_on: ["stream living", "stream synergy"]
last_verified: 2026-11-26
---
# Stream castaway

Part of the fix stream; new game only. The Castaway start is the only start in the menu (Relic Test hidden by REMOVED, records and sids stay for the save).

## Purpose
- Six escaped convicts start in the Flats Lagoon (19462, 47373): an old hand (combat 55 +- 5, bounty 20000 +- 5000), a veteran (45 +- 10, bounty 3000 +- 1000) and four castaways (30 +- 10, bounty 1500 +- 500), 20000 cats and the strongbox (30000), rags
  and one junk weapon. The world has a first pressure: Dust Bandits near The Hub and a first rival in its bar.

## How it works
- Flag: a member-less FACTION (relation 0) and WORLD_EVENT_STATE "player ally: marker"; the Castaway NEW_GAME_STARTOFF sets the marker relation to 100, so the
  state is true only in this start.
  Everything below carries the state in its `world state` (AND):
  nest (copy of the Dust Bandit Camp in the nests of Border Zone, weight `nest.weight`), raid (Dust Bandits FACTION_CAMPAIGN at the player's characters with
  territorial triggers),
  rival (copy of the living bar recruits of a Hub gang, 2-3 members in The Hub's bar). No override of The Hub.
- Raid source (T-015 D1, `castaway_world.camp`, `castaway.camp_town`): a territorial campaign starts only within range of a town of its faction, and the only
  placed Dust Bandit town (Dust King Tower) is 73 km from the start. A Dust Bandit camp (TOWN type 9, copy of the vanilla camp: debris, cold fire, loot, roaming raiders)
  is placed by one instance (`2-KMM_Fix-INGAME`, (17551, 150, 36540), 11 km north of the start, flat ground) in the KMM_Fix level file the way the wreck is. The base is
  the bare wreckage, its override variant carries the Castaway state, the faction and the squads. The raid inherits 59669 "BASE normal assault" (range 8000-20000) and has
  its own announcement dialogue with two lines (the hunt announce of Dust Bandits is empty: that gang has no hunt). Marker faction "Castaways": `not real` True (hidden
  from the known factions); the relation 100 from the start stays the lever [?: that a not-real faction still takes the relation is not seen in game, the vanilla Drifters do].
- Wreck (`tools/streams/castaway_wreck.py`, rules fix.json `castaway_wreck`, after castaway.apply): a TOWN of type 9 (the format of the vanilla Dust King Tower, no faction, no
  residents) with debris and debris buildings (barrels, chests, a cold camp), placed by one instance (`1-KMM_Fix-INGAME`, (19395, 168, 47340), 75 m from the start) in
  the KMM_Fix level file `leveldata.level` (the file keep_towns writes; GAMESTATE_TOWN_INSTANCE_LIST). Its `override town` variant carries the Castaway world state and
  the `loot spawn` (VENDOR_LIST "KMM Castaway barge cargo": rags, ration, scrap; plus the vanilla weapon list "Nest loot weapons low" 0-1). The vanilla town override is the gate.
- Talk (same step): monologues on EV_I_SEE_NEUTRAL_SQUAD gated by the Castaway state, chance 12, repetition limit 4: shopkeepers and barmen (diplo package role trade), gate guards
  (role guard) and Nomads (their packages, "my faction") speak of the convicts the sea threw up and the magistrate's strongbox. Counters `cast_wreck_*`, `cast_talk_*`.
  strongbox (T-014 step 3): of the 50000 cats 20000 stay money (`survival_start.money`), the rest is the ITEM "Magistrate's Strongbox" (template Luxury Goods, a box mesh, T-015 D1:
  value 30000, 15 kg, stack 1, trade item) in the old hand's pack (CHARACTER inventory); it is listed in `illegal goods` of the United Cities cultures (faction
  culture "empire", town culture "empire SW override") so guards treat it as contraband (fcs.def ITEMS_CULTURE; on a town culture only price mults may work, [?]); T-015 D1: also in the trade cultures of the Flats Lagoon factions
  (Free Traders `empire but more worldly`, Tech Hunters and Cyber Punks `empire lawless`, Machinists `Machinist`), so the start town does not buy it on day 1; the fence stays the Thieves Guild in The Hub.
  recovery (T-014 step 3): the guards who walked away: a United Cities squad (Magistrate's Guard Sergeant + 2-3 Magistrate's Guards, copies of Samurai Police
  with combat 34 / 26 against 50, armour grade 2 / 1) and a FACTION_CAMPAIGN at the player's characters under the same world state (also "player is ally of UC" = false),
  territorial trigger (range 4000-12000 from the cities' towns, chance 0.25/day, repeat limit 9999 days as the vanilla Empire Visit TaxMan), listed in the UC
  faction campaigns; no victory/loss trigger (no chain). T-015 D1: the guards have STATS records of their own (`recovery.stats_template`, `stat_value`, `combat_fields`): the Samurai Police template carries a STATS ref (KMM_Wardrobe: "KMM patrol 50 ...") and fcs.def applies the `combat stats` fields only "if no stats data assigned", so before the fix the party fought at 50 instead of 26 / 34. The nearest UC town is ~35 km from the start, so the party comes only when the squad walks toward the
  cities. The engine has no world state for an item: the end is range, repeat limit and the party's death.
- Stats: CHARACTER stats randomise 9; the build fails when a combat skill leaves 20-60. Start position by the full-map raster calibration on 383 vanilla town
  instances.

## State and switches
- `castaway_world.enabled`, `survival_start.enabled`, `test_start.enabled` in fix.json. Records keep sid (registry key `cast:`). Strongbox and recovery have their own blocks `castaway_world.strongbox` and `castaway_world.recovery` (no block, no record).

## Known defects and their root cause
- Earlier starts (Hub, Great Desert) replaced by the Flats Lagoon start (f54d97b). Signs of this start are not yet seen in game (STATUS).

- Wreck: placed town type 9 with debris buildings and no prebuilt layout, the variant gate of a placed town and the loot spawn of such a town are not yet seen in game [?].

## Signs in save/log
- Old hand's pack holds "Magistrate's Strongbox", squad money 20000; save: a United Cities squad with the campaign near the cities (not at the shore).
- Squad of 6 in Flats Lagoon, skills inside the template, leader bounty high (15-25k) and others low (1-4k); Dust Bandit Camp in Border Zone; recruits of the Hub gang in The Hub's
  bar.
- The wreck near the start: barrels, chests and a cold camp 75 m west of the start, rags/ration/scrap in the containers; a trader, barman, guard or nomad says a line of the convicts
  (`say` bubble) in the Castaway game. Level file: `build/KMM_Fix/leveldata/leveldata.level` holds `1-KMM_Fix-INGAME`.

## Duplicates
- None; it is the single owner of the Castaway world flag. Reactive World towns are not touched.
