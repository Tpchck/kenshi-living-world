---
name: stream-fix
kind: data
pillar: infra
status: on
switch: "rules/streams/fix.json: 30 sections with enabled flags (icon_fix, race_unlink, race_placeholders, ck_off, owner_restore, pa_zone, asset_fix, font, text_en,
  production_cap, vendor_cash_cap (till), income_caps, house_price, survival_start, castaway_world, test_start, race_anim_auto, atmosphere, zone_fix, race_link, faction_merge, junk_unlink,
  homeless_faction, xp_curve, rivals, reactive_world, vanilla_combat, race_part_health, race_editor, town_squads, campaign_audit, relation_check); rules/streams/lorefit.json: absent_subjects"
files:
  - "tools/streams/fix.py"
  - "tools/streams/ck_off.py"
  - "tools/streams/synergy.py"
  - "tools/streams/living.py"
  - "tools/streams/castaway.py"
  - "tools/streams/pa_zone.py"
  - "tools/streams/rw_world.py"
  - "rules/streams/fix.json"
  - "build/KMM_Fix/KMM_Fix.mod"
  - "build/KMM_Fix/icons"
  - "build/KMM_Fix/leveldata"
  - "tools/build/icon_fix.py"
  - "tools/build/zone_fix.py"

depends_on: ["all earlier streams", "rules/living.json", "rules/synergy.json"]
last_verified: 2026-11-23
---
# Stream fix

Integrator stream. Parts with their own file: synergy, living, castaway, pa_zone, rw_world (see stream-synergy, stream-living, stream-castaway,
stream-pa_zone, stream-rw_world).

## Purpose
- Compatibility between the hundreds of merged mods, readable text and icons, a stable start, a darker desert, and the data of the world reactions (synergy / living) in one
  place.

## How it works
- Order in `build()`: race_link, faction_merge, junk_unlink, homeless_faction, xp_curve, rivals, text_en, vendor_cash_cap, production_cap, owner_restore, race
  animations;
  atmosphere (seasons, weather, biomes); starts (Castaway, test_start); icon_fix, zone_fix (zone leveldata), asset_fix (maps mesh paths found nowhere),
  font_fold (text into the game font range
  32-126 and 8127-8217), forbidden_races, ck_off (Children of Kenshi out of the game), rw_world, synergy, living, pa_zone, elite_trophy last.
- `vanilla_combat` (playtest 27.11; just before ck_off): six CONSTANTS moved by Combat Tweaks back to vanilla; combat anatomy hit chance (val0) of the 78 races
  MEGA - Item Integration Patch edits back to the value before that layer (part health stays); blood, heal and bleed rate of the three Astartes races.
  Test: tools/test/test_vanilla_combat.py.
- `vanilla_combat` is switched off (ADR 0008 amendment 2).
- `race_part_health` (ADR 0008 amendment 2): every body part of Astartes (Elite) x1.5 health, hit chance untouched; NPC of the
  race too. `race_editor`: 54 races lose `playable`; records and characters stay; the build fails when a listed race is
  gone or a menu start forces one. A race group left with no playable member is normal (vanilla Southern Hive).
  Test: tools/test/test_race_rules.py. Sign: creator list and Elite part maxima in a new game.
- `astartes` (playtest word 29.11: humans, but wary ones; tools/streams/astartes.py, fixed sids 796000-796999): every
  dialogue condition that admits Greenlander admits the three Astartes races; rare wary barks of bystanders, guards and
  traders; extra low-chance street checks for Astartes targets. No new hostility or relation change. Sign: a wary line
  near the squad; test tools/test/test_astartes.py.
- `xp_curve`: CONSTANTS for growth on stronger foes (XP ratio bonus). `rivals`: Q1 rival templates (seekers, rivals.json) and their data.
- `rivals.peers` (switch `rivals.peers.enabled`; off with `rivals`): three weak bands of nobodies in rags, "Ragged
  treasure hunters", "Ragged scavengers", "Ragged travellers" (sids 802000-802021). Each copies a rival squad's faction
  and AI packages (long-range wandering, bar) with a leader and 1-3 or 1-4 followers copied from a weak fighter: rags, a
  club, stick or plank of the lowest makers, one basic first aid kit. 12 fixed biome weights, 27 in all, only where the
  source squad already spawns; not shifted by relics `rival_danger`. Report: `peers_bands`, `peers_biome_refs`,
  `peers_biome_weight`, `peers_biome_without_source:*`. Whether the same band lives on out of sight is unproven, and
  nothing here makes survivors grow. Test: tools/test/test_peers_limbs.py.
  Passive sign: the same named band type in two places in saves (tools/kmod.py); the same squad in two saves days apart,
  moved or with changed members.
- `owner_restore`: 31 fields returned to KMM_Fix after MEGA Item Integration rolled them back. `race_unlink`: forbidden races (soul bodies) removed from
  spawns.
- Children (T-012 step 1): race_unlink group `children` = name rx (child, juvenile/juvenille, hatchling, kid, teen, names starting with Young) plus the
  race `10-Young_Shek.mod`; the build fails when a spawn path still names such a race, or when one stays playable (`playable_left`, tools/streams/test_races.py).
- Vanilla race by origin (T-012 step 2): `_shared.is_vanilla(ctx, sid)` = a vanilla file loads the record first, not the sid suffix (Greenlander
  17-gamedata.quack, Shek 5276-chareditor, Hive Prince 5346-stick_people were counted as mod races). `race_link` lives in tools/streams/races.py: bases of
  mod races (closest name among races of the same body), then the lists that hold a base get the mod race too; 38 -> 52 mod races linked.
- Broken and copy races (T-012 step 3, races.py): `race_dupes` retargets every list that names a copy (Green Hive Prince = Hive Prince 5346) and hides
  the copy; `race_unlink` group `props` takes debug/prop races (Rusty Raiders Dead Greenlander, Dead Skeleton, Human, skeleton debug) and the two
  Enforcer animal-mesh races out of the spawn paths; `race_anim_auto` also gives a race on a robot/hive mesh the animation list of the vanilla race on the
  same mesh (Steel Legion Screamer MkI) or of a named donor (Thrashers: Screamer MkI, same robot folder; Primordial Hive Praetorian: Hive Soldier Drone);
  `race_traits`: mod races get `gigantic` like the vanilla body (vanilla humans, hives and robots are gigantic, the copies vanished at range), the three
  slot flags of a base found by name or mesh, and the base's heads when they have one head and the same mesh and the name holds the base's name.
- Every fitting slot (T-012 step 4, races.py, rules fix.json `race_slots`): a mod race with a base is written into every `races` / `races exclude` list of
  the base on every ARMOUR and ITEM of the game (mod items and KMM clones too, `race_link.all_origin_types`) and takes the base's three RACE flags, so
  mod = base per slot plus its own exclusions. data/race_slots.json lists allowed items per slot for each mod race against its base (before and after,
  vanilla bodies too); the build fails when a base item is closed to a mod race linked by name or mesh. Monsters (Fishmen, Mist creatures, Lizard Bird,
  Thrashers; `race_slots.monster_rx`) keep items made for them and items their own characters wear in the mods' data, lose the generic gear: RACE flags
  close hat/shirt/boots when no own item exists in the slot, `races exclude` closes the open slots, their characters lose clothing that is not their own
  (weapons stay).
- Equipment-only link (races.py `fit_lists`, rules `race_slots.fit_as`): Astartes, Flayed Man/Woman and Cannibals (with their linked copies) join every
  ARMOUR / ITEM `races` list that lets the Greenlander wear the item. Additions only; exclusions, dialogue, damage bonus and race groups untouched.
  Counters `race_fit_refs:*`; data/race_slots.json rows with base_by `fit`, and the build fails when such an item stays closed.
- Astartes damage bonus (races.py `astartes_bonus`, rules fix.json `astartes_bonus`; playtest 30.11, decision 54): the 8 weapons with a Greenlander `race damage` bonus
  (Pirate Sabre, Pilgrim's Nodachi, Hundred Blade, Kral's Hunger, Forgotten Sabre, Greater Nodachi, Stickman Scimitar, one KillerRobot chainsaw) get the same percent
  for the three Astartes races (24 refs). Own row beside race_link, additions only. Counters `astartes_bonus_refs:*`, `astartes_bonus_weapons`; test tools/test/test_astartes_bonus.py.
- Placeholder races (T-010, races.py `unlink_placeholders`, rules fix.json `race_placeholders`, last race step): Animation - Collection Pack races that no
  character, animal, squad, start, faction, race group or building names and that are not playable (1 574 of 1 878) leave the item `races` / `races exclude`
  lists (ARMOUR, CONTAINER, WEAPON, CROSSBOW, LIMB_REPLACEMENT): 541 247 refs -> 86 506 in 2 849 lists. Refs are deleted in this layer (the mod's files stay);
  races and items stay; an allow list never empties (the first dead race stays, 55 lists). Dialogue conditions and the damage bonus are inert and untouched.
  The build fails when a live race would lose a place in a list. The delta adds about 18.7 MB to KMM_Fix.
- English names, one owner: `junk_unlink.rename_auto` (dict by name, dict_sid by sid) through `fix.EnglishNames`. rename_auto applies it to the world;
  `Stream.new/change` (kmm_build) apply it where any stream writes a record, so no KMM_* mod carries a foreign-script name or description
  (a copy of a foreign-named record, a change that carries the name). `names_audit` (last step, sees the late world mods) fails the build on any
  visible name, description or dialogue text in another script unless `names_audit.accept_sids` lists the sid with a reason (empty).
  T-015 D1: `font.field_text` adds the unexplored name of a town and the display name of a campaign to `field_fold`, `font_fold` and `names_audit` (dict of exact foreign text -> English).
  Internal names (vendor lists, campaigns, world states, squad templates, dialogue records) are not drawn and not audited.
- Build fails on: a letter outside the font, a visible text in another script (names_audit), an unmapped missing mesh of a MAP_FEATURES or RACE record, a Castaway skill outside 20-60, a pa_zone violation, a
  KMM campaign without a start.

- Lair treasure by owner (T-009 step 3, tools/streams/loot_places.py): a boss lair of a faction with a loot group (rules/streams/loot.json) draws its four
  KMM Treasure lists from the items of that group (catalog lore_group); a tier with fewer than `lair.min_items` fitting items keeps the common list.
  Sids from the synergy registry (`loot:lair:<culture>:<tier>`, `loot:shop:<culture>`). Ruins stay on the type lists (nearness to a faction needs data/regions.json, open).

- Ruin loot factor (playtest 02.12, rules fix.json treasure.ruins.loot, `ruins_fill`): both bounds of every `loot spawn` pick row of a ruin are
  multiplied by `mult` (1.5, rounded up) and the minimum of the place's main list is at least `min_floor` (2), so fewer containers stay empty;
  the place's own KMM Ruin lists only, no new items. Passive sign: build report `ruin_loot_raised`, `ruin_loot_picks_before/after`
  (ruins touched, sum of max picks); a ruin zone first loaded after the build shows fuller containers. A zone already loaded keeps its stored
  contents (first fill is once per zone). Test: tools/test/test_fix_ruin_loot.py. Town containers: see House loot below.

- House loot (playtest 02.12, rules fix.json `house_loot`, `house_loot`): a building's containers take the vendor list of its resident squad (docs/engine/world.md). Non-trader
  SQUAD_TEMPLATEs reached by a TOWN or FACTION `residents` link, never used as a bar or roaming squad, carrying `vendors`, get `vendors fill total amount` x `mult` (2.0; unset = 15,
  0 stays 0, cap 400); the vendor lists only they use get `items count` x `mult` (cap 100). Shops, traders, bars, caravans, the faction `item spawns *` fallback and "all trade goods"
  are untouched (shared or unproven). Passive sign: build report `house_loot_squads/_fill_raised/_fill_before/_fill_after/_list_raised/_list_shared`; a town zone first loaded after
  the install (or refilled at the squad's `vendors refresh time`) shows fuller containers. Real data 02.12: 424 squads, 404 raised (15 -> 30 typical), 16 zero kept, 41 lists raised,
  135 shared kept. Unproven: that container fill reads the squad total as a count. Test: tools/test/test_fix_house_loot.py.

- Seats nobody holds (`lorefit.absent_subjects`, rules lorefit.json): Kanobus and Zonaras stand nowhere, so their three world states
  ask about Lycus (Okran's Fist) and Tavos (Bad Teeth); Bad Teeth half destroyed (1532979) loses the old condition. Okran's Fist half
  destroyed 1532952 stays impossible (without its old condition it would hold from the first day); the build fails on a changed
  variant true at start. Counters `lorefit_absent_*`. Passive sign (new game): after Valtena, Phoenix or Seta fall, a save holds the
  matching override town of Okran's Fist, Rebirth, Meridin, Watchtower or Bad Teeth.
- `town_squads`: "Ilya and Kimura" (Band of Exiles) gets one bar entry in the Smugglers Bar (the squad's own faction); Hikari's village
  lies north-north-west of it, as Kimura's directions say. Counters `town_squads_*`. Passive signs (new game): Kimura and Ilya in a save at that bar; later
  the "Unsent letter", the item "Quest Completed - Find Ilya's Niece" and the state "Hikari Alive and Free". Not seen in game: the
  letter scene is in Hikari's player package (she must be recruited first; event "I see ally player").
- `campaign_audit` and `relation_check` (last step, read only): report keys `campaigns_*` (starts by kind, templates, dead campaigns by
  name; starts by runtime scripts are not read) and `relation_table_drift` / `relation_drift:*` against the table of twelve powers.
  29.11: 101 campaigns without a start = 41 templates, 58 on the player's side, 2 naming a character (an unconnected Holy Nation march
  on Esata that asks the player to be a Shek ally, and a test record); none connected. Sign: the build report; drift 0.

## State and switches
- Section flags in fix.json. Sids of created records are fixed by append-only registries (synergy_sids.json); KC.VERSION untouched.

## Known defects and their root cause
- Crash 19.11 13:26 in the body update (a Children of Kenshi child picks up a body, shoulder lift animation): no data lever; Children of Kenshi left mods.cfg
  (6e894bf).
- 106 `default_icon.png` not found (19.11): icons by class now (4ac5191). 30 Wander Set Seed starts and 156 foreign starts removed by KMM_Fix (REMOVED flag,
  kmod fixed 278d36e).
- Fixed text: ellipsis, curly quotes, accents folded; names renamed by `rename_auto` (revenge lines quoted a Chinese name, now Reaver Blooded).

## Signs in save/log
- build/kmm_build_report.json; kenshi_info.log "does not exist" near 58 lines and from KMM_* only KMM_Cleanup (2) (STATUS); no MyGUI `default_icon.png` lines.

## Duplicates
- Streams own different record types (see each); fix is the only one allowed to restore a field to its owner (`owner_restore`).

## Fence cash by land (criminal-paths 4.3; tools/streams/fence_cash.py)
Owner: fix.vendor_cash_cap (rules/streams/fix.json `vendor_cash_cap.fences`), after the cap. Fences = traders with a vendor
list that buy illegal or stolen goods (137 squads, 45 live in no placed town and keep the engine rule). By the town they stand in:
strict (its culture bans Hashish) 1500 cats, refresh 72 h; free 6000, 24 h; deep (free and z >= 30000, the south) 18000, 12 h.
Only vendor money 0 is set; fixed values stay. economy.vendor_turnover skips fences (one writer of their refresh).
Where a culture bans and no fence lives nothing is made. Test: tools/test/test_fence_cash.py (19 strict, 26 free, 8 deep).
Stolen goods by place (criminal-paths 4.9; `fences.stolen`, fence_cash.stolen, own switch): `buys stolen` is cleared on 3 ordinary
shops of strict towns and 11 unplaced shops and caravans named by clear_rx; thieves, bars, smugglers and every free or deep fence keep it;
`buys illegal` and the per-item law of stock.py are untouched. Counters `fence_stolen_cleared_strict`, `_unplaced`. Test:
tools/test/test_hunger_robbers.py. Passive sign: buys-stolen count by town in the merged data. A robbed shop that stays wary (restock
mark after a theft) needs the Stock model: the `theft` event and a per-town `short` table exist there, nothing hooks them yet.
Signs: cash of Lagoon and Mourn buyers below its cap after sales, thin cash in lawful-town fences. Unproven [?]: the engine's
use of vendor money when set (default rule 0.25 x stock, 3000..25000) and whether refresh holds a cap of cash.

## Economy caps (economy map 4.1, 4.7, 4.8; playtest 30.11 "no inflation for the player")
- Till (`vendor_cash_cap.till`, fence_cash.till, switch `enabled`): an ordinary shop (trader with a vendor list, not a fence) with vendor money 0 gets
  a fixed till by town class (shops in the town: below 4 village 1500, below 10 town 4000, else capital 10000; a shop in several towns takes the
  largest) times the owner (poor outlaw, reaver, cannibal, peasant factions 0.6; Traders Guild and United Cities 1.2); a shop in no placed town 3000.
  The engine adds +-40 %. `vendor_cash_cap.max` is 25000 (was 100000). Counters `till_village/town/capital/unplaced/total`,
  `till_owner_poor/guild`, `vendor_cash_capped`; on the merged data 302 shops set (49 village, 31 town, 109 capital, 113 unplaced), 46 cut to 25000.
- Roaming purses (`vendor_cash_cap.till.roaming`, fence_cash.roaming, playtest 30.11): a squad with a vendor list, no "is trader" and vendor money 0 re-rolled 3000-25000 per restock (Cyber Punks outposts 20261 -> 25000), the purse a robbery, toll or pact takes. Now fixed: 600 per member x place (rich 1.0 caravan/slaver squads of 3+, wild 0.6, town 0.35 as economy money_by_role.place) x owner mult, rounded to 100, at most 6000; a 4-man wild band holds 1440. Counters `till_roaming`, `till_roaming_rich/wild/town` (merged data: 488 = 5 rich, 59 wild, 424 town). Unproven: that the engine honours vendor money on a squad without "is trader". Tests: test_economy_caps.py.
- Legendary tills (`vendor_cash_cap.legendary`, fence_cash.legendary, switch `enabled`, after the till): nine named traders (skeleton traders of Black Desert City, Armour King, Tech Hunters' trading post and bookshop, Thieves Guild, Science HQ, Gunsmiths hq) get 40000/60000/80000 by rank, an explicit exception to `max`, refresh 12 h, and existing vendor lists as unique stock. Counters `legendary_high/mid/low`, `legendary_lists`, `legendary_missing`; test tools/test/test_legendary.py. Sign: a shop of the list shows its till above 25000 in a save. Relic exemption: rules/elite_trophy.json `legendary` (Armour King keeps its non-WH T5/RELIC pieces; Black Desert shops get a four-piece relic cache, sid 799201-KMM_Fix.mod); counters `elite_trophy:legendary_pieces_kept/legendary_relic_lists/legendary_relic_refs`; test tools/test/test_legendary_relics.py.
  Restock: economy `vendor_turnover.food_rx` (see stream-economy.md). Test: tools/test/test_economy_caps.py.
- Income caps (`income_caps`, tools/streams/fix_income.py, switch `enabled`): third-party lines only, our lines and loans untouched. Escort Mission
  pay <= 6000 (50 lines cut from up to 45000), dice win <= 6400 and stake <= 3200 (the top two rungs of the doubling ladder, number in the text
  follows), bank notes of social lives (UC) lines 130-134 <= 3000 a week (was 1000-10000), `bounty_max` 100000 (World Eater - Case 8888888 -> 100000).
  Counters `income_cap:<name>`, `income_cap_text:<name>`, `bounty_capped`. Read but left: quest rewards of Companion Quest - Morse, Rusty Raiders,
  Brotherhood of Flesh turn-ins 20000, loans of Dialogue.mod, social lives dice lines 10000-50000 (stakes not read). Escort conditions unread.
- One house price scale (`house_price`, fix_income.house_price_scale, switch `enabled`): every faction with a placed city gets its class value
  (capital 20: United Cities, Traders Guild; major 15: Holy Nation, Tech Hunters; regional 10; minor 7.5; small 5); mod-faction cities (13, listed as
  `house_price_default:<name>`) and Anti-Slavers join small; 14 factions rewritten. The player's price change is a data line, not an engine call.
  Passive sign: `building cost mult` of those factions in the merged data; house prices in a town of Oni, Rusty Raiders or Cyborgs near 5 x vanilla base.

## Override audit 29.11 (playtest word: adapt the mods to each other)
Rule per field: a technical fix beats balance; a patch beats its parent; of two balance mods the one whose numbers are its stated point
(rules/modules.json purpose) stays unless our own system sets it on purpose. One decision per item:
- A1 firearms: tools/build/lo.py loads A Standalone Musket Mod before Muskets for Gun Framework, so the framework's whole records win
  (Flintlock 149, Musket 78, Cartridges 82, material 80; numbers sane, none broken). `Gunsmithing` research: Cat-Lon's Gun Framework 4784 is the
  one that enables buildings and crafts; Muskets of Kenshi's 5007649 has no incoming ref and enables nothing (left unreferenced).
  `Gunsmiths` faction: The Shoddy Firearm Mod 5007395 owns the relations (91 refs); BlackPowder's 25 has none (left unreferenced).
  Record removal of a faction or research with the engine flag is unproven, so none is hidden.
- A2 bars: `Bar I` of Shower in the bar (interiors.level) carries 129 refs to Lively Bars records and 26 CMKT stand points, so Shower's bar is
  the Lively Bars bar with a shower; the 18 squad templates stay on `Bar I`. Not seen in game.
- A3 techniques: lo.py PLACE_AFTER puts megakick_anim_fix after Great Anims_Rebalance (still before Sensible Martial Arts): its frame fields win
  on 53660/53661, power, min skill and speed stay with Sensible Martial Arts, then Great Anims_Rebalance.
- A4 More Bountys: kept; it is the only writer of 24 characters' bounty fields (bounty_one_source decides the shared 12).
- A5 `named`: fix.tk_named puts TK Clean Fix's False back on generic characters (not `unique`) after Kaizo, Relatable Bandits or Side Quest
  set it True; KMM_* writes stay. Reports `tk_named_restored`, `tk_named_kept_unique`.
- A6 doors: 58 owner_restore rows give `vertical position tolerance` and `footprint vertical` of Unofficial Patches back over Forgotten Buildings.
- A7 MEGA Item patch: 46 rows return creature STATS (Mist Ghouls, Foulhounds, Motoko, Radiant recruits) to their mods; MEGA keeps refs and
  ids, and its carry-gear numbers (bull armor, scarves) stay as the integration.
- A8 Kaizo over Side Quest: 109 rows return Kaizo's fighter stats and weapon chances; the bounty fields are not touched.
- Rows with `soft` true are skipped and counted (`owner_restore_soft_skip`) when the field matches neither side; modules.py does not call a
  soft row stale. C: the stale row 5219 v:enum is deleted.
- D2: Oodachi, Dried Grand Fish, Dried "Meat", String of Cats and Garru Backpack are deliberate merges (lorefit duplicates, the canonical
  record carries 35, 17, 4, 237 and 21 refs): nothing restored. TEXT TEXTURE clothing (Wardrobe) and PonchoG (Economy) are in the item reach batch.
World audit follow-up:
- race_editor hides Skeleton Titan and Skeleton Titan No-Head. Primordial Hive Praetorian 13-RadiantHiveBirthing is not a copy (other mesh,
  stats, 119 animation files): no race_dupes entry.
- Soul races: race_unlink now sets REMOVED on a town that loses every squad (Crystal City, Strange Crystal 02-05), the lever KMM_Cleanup uses;
  no resident is invented. Counters `race_unlink_towns_removed`, `race_unlink_town_removed:<name>`. Closed paths of the soul bodies: race
  lists, characters, squads, town residents, bars, roaming lists and now the empty towns. Conductor town_info still lists Crystal City until regenerated.
- KMM_Fix spawn cuts: all 33 are race_unlink intent (Young Shek children, soul bodies, prop races). `spawn_restore` gives the 9 biome refs of
  the More Dogs nomad merchants back with More Dogs' own weights (`spawn_restored`). Cuts by KMM_Relics and KMM_Atlas are listed in the report.
  Great Direwolf has no spawn link in any layer: no record invented.

## One source per relic, bar crowd of merged twins (playtest 30.11, duplicate audit)
- `treasure.edge_lairs`: each group has `items` (lair loot, 12% spawn per lair) and `prize` (only the RelicRace champion prize; tools/conductor/gen_relicrace.py
  reads `prize`). The two sets are disjoint (build raises if not); every relic stays findable: lair relics in the lairs, prize relics from a champion's
  body. Counters `edge_relics_lair_only`, `edge_relics_prize_only`, `edge_relics_overlap` (0). Unproven: that a champion appears (no win in relicrace.log yet).
- `faction_merge`: the `bar squads` of a merged twin faction move to the main faction (repointed); a row the main faction already holds, or a ghost target, is dropped.
  Counters `faction_merge_bar_repointed`, `faction_merge_bar_dropped`. Test: tools/test/test_fix_relic_bar.py. Not measured on the merged data (no build run).

## Cyber layer and beast hunters in the fix stream
- Cyber layer (T-014 step 2, ADR 0006; tools/streams/cyber.py, rules/streams/cyber.json, switch `enabled`; called by fix.py after the loot groups,
  test tools/test/test_cyber.py): limb prices by arms tier, one limb shop list per culture, limb loot on slaver and manhunter squads, limbs in lair
  treasure lists, augmented warbands through the vanilla CHARACTER `robot limbs`; returned limbs (`returned`) are described in stream-living.md and
  stream-traces.md. Seeded by `seed`, so a rebuild gives the same world. Counters `cyber_price_*`, `cyber_shop_*`, `cyber_loot_*`, `cyber_lair_*`,
  `cyber_warband_*`, `limbs_*`. Sign: a slaver or manhunter squad shows a robotic limb in its camp loot; a shop of a cultural town lists limbs.
- Robot kits (A4; cyber.json `robots`, `cyber.apply_robots`, fixed sids 829600-829601 in KMM_Fix, test tools/test/test_cyber.py): every non-trader squad with a
  member of a playable robot race (own record or squad race override, not the faction's race list) that carries no repair kit gets the list `KMM Robot repair kits`
  (Skeleton Repair Kit, Authentic Skeleton Repair Kit; chance 50) and `KMM Robot spare limbs` (6 Skeletons-origin limbs up to T2; chance 30) on its `vendors`, so the
  NPC repair tasks (behavior `skeleton_repair`) find kits and a fallen skeleton leaves parts. Counters `cyber_robot_kit_squads`, `cyber_robot_limb_squads`,
  `cyber_robot_limbs`, `cyber_robot_has_kit` (real data 30.11: 69 / 69 / 6 / 156). Load cost: 2 records and 138 ref edits at build, nothing at load or per tick.
  Unproven in game: that the list is carried as pocket loot and that a repair task consumes a kit from it.
- Beast hunters (K4 hunters only, `beast_hunters`, fix.beast_hunters after `rivals`, switch `enabled`, test tools/test/test_beast_hunters.py): Tech Hunters,
  Bounty Hunters and Cannibal Hunters get relation -60 to every wild beast faction, so their ordinary attack-enemies fires on a beast they meet.
  A beast faction is picked by data: it owns animal squads, no squad of people (one `_test` squad aside), no robot, playable or grazer race (special
  food) among its animals; a faction of a person (farm and caravan animals, pets, herders: Nomads, Free Traders, Crab Raiders ...), the umbrella
  `Wildlife` (its Mourn HQ squad runs a shop), herds (Herbivore, Goats, Wild Bulls), crabs and robots are never in it. Skipped by name: Chimpanzees,
  Crop Lice, Striders. A hunter pair that already has a relation is kept. Counters `beast_hunt_factions` 37, `beast_hunt_pairs` 108 (test run on the
  merged data), `beast_hunt_skip:<name>`. No butchering (the loot task is unproven). Relations live in the save: only a new game reads them; a
  running save does not change. Unproven: that a negative relation alone makes hunters attack beasts in the engine. Load cost: none at runtime
  (data only, three faction records).
- Work for Cats wage (A5, third-party file, owner 01.12): the plugin's WorkForCats.ini (workshop 3802290991, UTF-16) was `WageAtSkill0=20`,
  `WageAtSkill100=200` cats per in-game hour; now 6 and 60 (a day of work 144 at skill 0, 1,440 at a master, with the relation bonus up to +20%), so
  hired bench work stays below a mercenary's day (1,000-2,000) and the capped escort (6,000), and a town till stays a finite thing. Original copy:
  backup/third_party/WorkForCats_20261201/WorkForCats.ini. A Steam update of the mod restores the old values. Unproven: that the plugin reads the
  file as the comments say.
- E12 closed without code: Escort Mission pay lines (176) are gated only by the player's money (DC_PLAYERMONEY thresholds 10,000 .. 100,000, the
  rest by the NPC's state); no dialogue condition reads a region, biome or danger, and vanilla hire and escort prices are fixed wages. Pay by road
  danger would need a Lua read of the place, outside this stream; the cap of `income_caps` stays the only change.
