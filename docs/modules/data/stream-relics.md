---
name: stream-relics
kind: data
pillar: P4
status: on
switch: "rules/streams/relics.json: faction_balance, arms, rival_danger, soul_echo, astartes_chapters, expeditions, hunters, wild_ecology (enabled flags)"
files:
  - "tools/streams/relics.py"
  - "rules/streams/relics.json"
  - "build/KMM_Relics/KMM_Relics.mod"
  - "tools/arms_audit.py"

depends_on: ["stream wardrobe", "stream tech", "WH mods"]
last_verified: 2026-11-23
---
# Stream relics

## Purpose
- Remnants of the Imperium (faction plus patrols in dangerous zones), an ork warband, Astartes chapters and relic expeditions exist in the world as rivals
  worth meeting.
- Danger of rival zones and relic gear tiers are balanced so a strong enemy is a path of growth, a weak one is empty.
- T-003 (P1, the hunted world): outside the walls a weak squad is prey; hunter squads hold a fixed share of the road spawns.

## How it works
- Owns BIOME_GROUP, military and WH SQUAD_TEMPLATE, WEAPON, ARMOUR, CROSSBOW and WEAPON_MANUFACTURER fields of the items themselves.
- `imperial_remnants`: new FACTION from a template with `run away ratio` 0.2 / 0.4, `heals strangers`, `anti slavery`; patrols in zones.
- Tiers of gear, tier clones and T0 items moved to stream wardrobe (DECISIONS 2026-11-11); the arms normalisation plan is `tools/arms_audit.py`.
- `hunters` (T-003): in the 47 biomes that hold a placed outpost, town or village (areas.RegionMap at the town position) the homeless
  spawns of hunter templates (a package of: 55017 manhunters patrol, 63476 slaver delivery, 2674 cannibal patrol, 5201 patrol LOOTING,
  65273 reavers) are raised to `target` 0.275 of the biome's humanoid spawn weight (squads with leader/squad members), one factor per
  biome, at most `max_factor` 3; raise only, no new spawn places. Build of 24.11: 19 biomes raised, 112 entries; hunter share over
  the town biomes 0.344 -> 0.372 (looting patrols count as hunters; biomes already above the target keep their weights). Runs after
  rival_danger, before the WH budget trim. `patrol approaches towns` is left as it is (1 hunter template has it false).
- `expeditions.finds` (criminal-paths item 11, playtest 29.11; `finds_enabled`, fixed sids 815500-815999): the leaders of the Tech Hunter, UC and Holy
  Nation relic parties carry research finds (Ancient Science Book, Engineering Research; the Holy party an AI Core, which its own culture bans), so a
  met party is loot and the items stay in the world. These parties are the data answer to "others hunt the relics": they spawn in the relic regions
  by world state, so no arrival is needed. Counter `expedition_finds`; test tools/test/test_relic_finds.py. Sign: a party leader with the item in a save.
  Unproven [?]: that the engine puts a character's inventory refs into the spawned leader's pack (as it does for named characters with `inventory`).
- `wild_ecology` (K5, `_wild_ecology`, test tools/test/test_wild_ecology.py; ideas ecology-world 9 and 10): far from walls only, the 41 biomes
  with no civilised town (pa_zone zones). `ages`: animal squad templates that only remote homeless spawns or nests use (73 of 723 changed; 575 shared
  with towns, factions, campaigns or starts stay; 67 unused stay) raise adult members aged 50..110 by 15, cap 125 (125, 150, 200 already exist in
  vanilla data); babies stay. `mild_season`: 17 remote biomes with one steady season (strength min = max, with weathers) get a second season, a
  copy at strength 0.4..0.7 (Desert Summer is 0.5..1.0), equal length weight; 12 copies, sids 829400-829499, no new weather record. Counters
  `wild_age_squads/members/shared/unused/nothing`, `wild_season_copies/biomes/skipped`.
  `unused_creatures` (own rules block): six listed wild squads that no record uses (spider crab massive wander, jarraff squad med, Mountain Dog
  nocturnal, Beak Thing Hermit, two Old Machines spider groups) join the remote biomes' homeless spawns where their listed kin squad spawns, at a
  quarter of its weight (at least 1); 21 entries, no new record, no sid. Not placed: shop, test, start, den and nest residents, Skeleton Legion
  and Blood Saviors squads, squads without a faction, and the animal records with no squad (Furbone, Great Direwolf, Waste Prowler, Wraith Stalker,
  Enraged king, Skimmer Hatchling; reach by dialogue or campaign unchecked). Counters `wild_unused_placed/entries/no_biome/missing/now_used`.
  Sign: these beasts met in the kin biomes; unproven that their meshes load (first sight). Unproven [?]: that the engine reads the season length
  numbers of a biome as a relative weight (single-season biomes hold 1, Desert 900 and 300), that the engine accepts a second season, and that a
  squad age above 100 grows the body (125 exists in vanilla). Sign: two season names in one remote region over weeks; bigger animals in remote
  squads of a save. Not done: placing the unused unique creatures (reachability by dialogue, campaigns, starts unchecked).
- `soul_echo`, `rival_danger`, `expeditions` write data the conductor RelicRace and Nemesis read (rivals.json, relicrace.json via tools/conductor/).

## State and switches
- Eight enabled flags in rules/streams/relics.json (wild_ecology also has `ages` and `mild_season`). Nothing in the save except spawned squads that live on.

## Known defects and their root cause
- Hunters pass does not re-check the faction_balance corridors (archetype shares) after its raise; report `hunters:<biome> h/H -> h'/H'`.
- Power armour in civilised zones (21.11): not here but in pa_zone (see stream-pa_zone). Relic gear of the wardrobe sits on vanilla barmen and surgeons:
  handled by pa_zone and living guards.

## Signs in save/log
- Squads of the WH factions in their zones (kmod.py); no relic or power armour in towns of civilised factions (pa_zone.guard).
- Hunters: save, hunter squads near roads and NPC prisoners carried by NPC squads; deeds.log NPC-NPC captures (session_report).

## Duplicates
- Wardrobe owns what a character wears; relics owns the factions and squads. RelicRace moves items at runtime; here they are the records.
