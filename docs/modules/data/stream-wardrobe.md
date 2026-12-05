---
name: stream-wardrobe
kind: data
pillar: P4
status: on
switch: "rules/streams/wardrobe.json: vanilla_reweight, medkits, slots_ext, dedup_pools, stat_tiers, unique_relics, identity, coherence, disguise, palette,
  set_packages"
files:
  - "tools/streams/wardrobe.py"
  - "tools/streams/medkits.py"
  - "tools/streams/_items.py"
  - "rules/streams/wardrobe.json"
  - "build/KMM_Wardrobe/KMM_Wardrobe.mod"
  - "data/catalog.json"
  - "build/KMM_Conductor/wardrobe_tiers.json"

depends_on: ["stream relics", "tools/items_audit.py", "tools/arms_audit.py"]
last_verified: 2026-11-23
---
# Stream wardrobe

## Purpose
- Characters dress by what their faction owns, makes, trades or loots; the rich look rich, bandits rarely carry a relic (1 in 45000).
- Patrols and guards of big factions can heal after the first fight (medkits and first aid skill).

## How it works
- Faction pool = own production (items of the culture by catalog plus unused items by style affinity) + trade with neighbours (relation >= `trade_min`)
  + trophies of enemies (<= `trophy_max`) + homemade for the poor. Tiers by stats (data/catalog.json), range of tiers by faction wealth.
- Adds variants to the CHARACTER slots they already have (silhouette kept), weights by wealth class; elite gets 1 to 2 faction marks (slot replaced whole).
  Fields: CHARACTER clothing, weapons, crossbows, weapon level, armour grade, armour upgrade chance; VENDOR_LIST clothing.
- `medkits` (medkits.py): kits into CHARACTER inventory of patrols (Basic x1 at 100 %, leader Standard x2-3, elite Advanced); STATS `medic` raised to
  `medic_min`
  (a shared STATS is cloned); Hives get the Beeswax kit.
- `slots_ext` clones (eyes/neck) are offered to races on the human, Shek (bone_male) and hive (Cute_Hive_*, Hivers_PrincessRM) meshes (`human_mesh_rx`, T-012 step 4); queens, progenitors, soul bodies and children stay out (`human_deny_rx`); fix `race_link` then writes the mod races beside their base.
  A clone bigger than its plugin box (`sections`: eyes 3x1, neck and gloves 2x2) gets its footprint cut to the box (`slotx_footprint_fitted`); the build
  fails on any ARMOUR of those slots that does not fit (`SLOT FOOTPRINT`).
- Crossbow roles (B5, rules `weapons.crossbow.roles`): a faction whose own squad templates already carry crossbows (>= 15 % of >= 8 members; 13 factions in the
  merged data) gives characters of its guard and soldier roles (the gear-map role of their squad) one crossbow with chance min(0.2, share * 0.5), on top of the
  8 % `new_share`; WH factions excluded; owners keep their variants. Counters `crossbow_role_factions`, `stat:crossbow_role_candidates`. Test
  tools/test/test_wardrobe_roles.py. Proof tokens (CB21): closed, a live or dead bounty turn-in already proves the deed (combat-body.md 21).
- Wealth rows (A2): Rusty Raiders, Guild of Surgeons, Cyber Punks, Skeleton Sultans T2/T3, Clownsteaders (Kaizo) T1/T2 in `factions`; before, they took the
  default mid T0/T1 window. Variants are only added, no worn item is removed. Not given a row: bandit-type factions (a row would move them from poor to mid).
- `bare_hands` (rules `bare_hands`, B6 b / CB20): bare-hand fighters the lore already gives. Data shows Tinfist (unarmed 110), the Anti-Slaver unarmed
  templates (80, 60) and Gorillo Bandit (no weapon refs, unarmed 30); only the Gorillo STATS and character level are raised to 60 (never lowered, only if no
  user of the STATS is armed). Fishmen Hunters hold a spear in data and stay as they are. NPC side only: the player's move unlock levels are not touched.
  Counters `bare_hands_raised`, `bare_hands_stats_raised`, `bare_hands_armed_skipped`, `bare_hands_missing`. Sign: a Gorillo Bandit in a save with unarmed 60 and
  no weapon. Not proven: how much the level changes fights.
- HANDS clones (B7, 30.11): the empty `gloves` section of the last save came from the 13.11 switch-off (4x6 body bracers cut to the 2x2 box, copy replacing the
  body piece); five copies came back 30.11 and the merged data holds no other bracer-sized ARMOUR (the Swamper "with Bracers" pieces are whole bodies, the power
  gauntlets are WH belt items and stay out). So there is nothing more to clone; the next save shows whether the five reach wearers. Oversized plates: blocked, no record found.
- Signature pieces (T7, rules `context.sight`, 01.12): in the save Ordo Hermeticum Cyber Punks (Sleeveless Dustcoat 44 %, Sandogasa), Bounty Hunters (Dustcoat) and
  Bar Thugs (Dustcoat, Duster, Copperplate Sandogasa) wore the same desert coat look, and Free Traders wore Talon Armor MkI like Tech Hunters. Rows add a chance
  (0.5 per character template) at a piece of the faction's OWN culture that few others wear: Bounty Hunters Visored/Tsume/Police Helmet and Police Jacket MkI,
  Machinists Old World Raimant. Variants only, nothing removed, tier cap kept. Not done: Cyber Punks (own only the shared Sleeveless Dustcoat, kept), Free Traders
  (own pieces are backpacks, the backpack stream), Bar Thugs (own pieces Padded Shirt T0 and Iron Dome T2; a test row on Iron Dome gave 0 picks: the tier cap of their poor templates stays below T2). Counters `ctx:sight_<faction>` (offline: Bounty Hunters 5,
  Machinists 2). Sign: Bounty Hunters in a new save show the Police Jacket or a visored helmet more often. Test tools/test/test_wardrobe_sight.py.
- Weapon variants (tools/streams/weapon_share.py, rules `weapons.share`: `enabled`, `added_share` 35): the engine rolls once per
  CHARACTER weapon slot (val1) and walks the list in merge order adding up val2, so a ref past 100 never comes out (checked on
  saves). Per slot with added variants the armed chance stays min(100, old sum plus variants), the variants get at least
  `added_share` percent of it, old live refs shrink to the rest and never grow, old dead refs go to 0; refs keep their place.
  Not dealt: a slot with a live T5 or relic model, a unique with one weapon at 100, a slot with nothing armed before. A later cut
  of a dealt list (place caps, town copies, bar variants) refills the armed chance. Test tools/test/test_weapon_share.py.
- Gear balance (tools/streams/gear_balance.py, change records only): `guard_heavy` (ordinary caravan and shop guards by
  `name_rx`: T5 or relic armour with cut bonus >= `min_cut` worn at most `max_share` percent per character, weight moves to the
  slot's heaviest other item; leaders and uniques untouched; weapons have no cut bonus field). The Imperial Crown is capped by its owner, stream relics
  (rules/streams/relics.json `arms.item_scale` entry, `caps`: multipliers 1.35, attack 25, defence 15, unarmed 10, the highest
  of the other relic hats). Test tools/test/test_gear_balance.py.
- Lore profiles (T-006 step 5, rules/streams/wardrobe.json `profiles`): one row per culture (`factions`, `makes`/`wears`/`loots`, `ceiling`, `plain_share`
  for residents and travellers, `shares` per band low T0-T1, mid T2-T3, high T4-T5, relic, `_why`). After the normal pass the stream lowers the weight of
  over-share clothing refs and adds variants of the under-share band (never T5/RELIC, locked models, unique, slave, power armour characters; a slot that
  holds a T5/RELIC/locked model is not diluted). A character shared by several profiled factions keeps the strictest plain-clothing floor.
  Build check: `gear_map.profile_check` fails the build on a gap above `corridor` (+-0.05) per band or on a plain-share shortfall; `build/gear_map.json`
  carries `profile_check`, the summary line prints `profiles ok/total`. Factions with fewer than `min_refs` worn refs are not judged.
- Loot groups (T-009 step 3, tools/loot_groups.py, rules/streams/loot.json): one group per profile culture (what it makes, loots, trades; the lore groups of
  its pockets). The trophy pool reads a faction's own relation list (not mirrored) and keeps only origins the group makes or loots; crossbows, firearms and
  backpacks come from origins the group trades; pocket items (CHARACTER inventory) from the group's lore groups. A filter never empties a slot (whole pool kept).
- Clash fixes (T-009 step 4, rules/streams/wardrobe.json `clashes`): refs to items of data/catalog_excluded.json leave every character (clothing, weapons,
  crossbows, backpack); a character that serves only as resident or traveller is held to the `roles` max_arms of its profile (weights above it go to 1 where
  the slot has another option); a faction of 20 or more members gets own-culture variants in a slot until the expected share of its top item is at or below
  `monotony_max` (clothing only; weapons have their own rule below). Rounds that find no own-culture variant are counted in `clash_monotony_unresolved:<faction>`.
  tools/gear_reach.py also counts crossbows and backpacks (belts and necks were ARMOUR slots already).
- Balance corridor over the world (T-009 step 5, `profiles.freq`): `gear_map.freq_compare` takes the newest save of data/gear_freq.json (tools/gear_freq.py)
  and compares each profiled faction's band shares with the profile corridor and with the gear map of the build. A difference prints with its cause: the map
  outside the corridor (data, already a build error) or the map inside and the save outside (engine spawn or a save of an older build). `build/gear_map.json`
  carries `freq_check`; the summary line prints `save agreement n/m`. `strict` turns a save gap into a build error (off: the save is older than the build).
  A culture may carry its own `corridor` (cannibals 0.10, with `_corridor_why`).
- Craft-only pieces (T-009 step 6, rules `context.craft_only`, 02.12): tools/gear_reach.py lists 281 armour and weapon models that only a research or bench makes
  (no spawned wearer, shop or loot): 101 Imperial (regiment, psyker, priest, chapter kit), 45 civilian, 23 United Cities, 22 Soulbody SS armour, 11 unknown,
  10 Ninja, 6 selfmade, 3 Holy Nation, the rest single pieces. Seven rows give 17 of them (Shrieking Bandit tribe gear, UC samurai helmet and noble dress,
  Western Hive fog mask, Holy Nation lord cloak and Goliath Graver, Tech Hunter masks, Deadcat Farmer Machete) to wearers of their culture beside the normal pass
  (per character template and slot group, `cx_add` with the row's own items, tier cap and race check kept, nothing removed). Left craft-only on purpose: no lore
  group or unknown origin, Imperial regiment kit (the one faction that would wear it does not exist before the late streams), Soulbody SS, Gusoku (gusoku_gate),
  Mongrel Undertaker and Swampers Straw Hat (no own mesh, kept out of every pool), the chain-quest Noble pieces beyond UC rows, paired katana halves. Counters
  `craft_only_items`, `craft_only_rows`, `ctx:craft_<faction>`, `craft_weapon_<faction>`. Sign: in a save a Shrieking Bandit or a UC noble wears one of the pieces.
- Weapon monotony (rules `clashes.weapon_monotony_max` 0.6): a faction of 20 or more members whose top melee weapon holds more than 0.6 of a role (or of the whole
  faction; shares by slot chance, vanilla refs count 100) gets variants of weapons its own people already carry in other templates, of its culture origin or of its
  profile origins (WH weapons only for WH factions, nothing above T4 or above the character's best weapon). Offline cells over 0.6: Preacher Cult 0.64 (to 0.51);
  Skull Collectors 0.77 and Yabuta Outlaws 0.67 have too few members in the faction-level read (22) and no own-culture weapon in data: counters
  `weapon_mono_unresolved:<faction>:<role>`. Counters `weapon_mono_added`, `weapon_mono_cells_over_before/after`. Test tools/test/test_wardrobe_craft.py.
- Staff cap (rules `staff_cap`, ADR 0007 P5): only the listed `characters` (Police Chief 1833-gamedata.base, the T5 Tagelmust of Towns Expansion) of squads in town lists lose clothing refs of
  arms T5 or RELIC, a stand-in of the same slot group (same origin first, T4 at most) fills an emptied slot. Cause found in the 02.12 save: the place caps spare
  guard, soldier and leader roles, and the mods add Onyx Fortress plates (Hapless's Waste Creatures, via the Tech Hunter Gate Guard of Atlas) and a T5 Tagelmust
  (Towns Expansion Police Chief) to vanilla and KMM characters. A first run over every town squad cut 259 refs and broke the gear guard, the world lock and Fix copies. The Onyx Fortress gate guard is a guard and stays. Counters `staff_cap_cut`, `staff_cap_standin`,
  `staff_cap_no_standin`. Sign: session_report staff_overcap lists none of Onyx Fortress or Tagelmust with Face Plates in a new save.
- `slots_ext` and `dedup_pools` are laid out from rules/features.json; `_items.py` is the shared item classifier for economy and audits.
- Writes wardrobe_tiers.json for the conductor (equipment by wealth).
- One tier scale (T-006 step 1): data/catalog.json `arms` (T0..T5 | RELIC, tools/catalog.py from arms_audit.plan t1; belt, neck, backpack and
  crossbow by group percentile), read with `_shared.arms_tier(sid)`; weapon makers ranked in `weapon_level_order` (`_shared.maker_rank(sid)`).
  The build fails on a maker missing from the list or a catalog item without `arms` (`_shared.scale_check`).
- Calibration (T-006 step 2): T0..T4 are percentiles of the slot's own vanilla models, T5 only above the slot's vanilla ceiling
  (rules/streams/relics.json arms `tier_by_group`, `t5_from`); no vanilla model is above T4. Gear map tools/gear_map.py ->
  build/gear_map.json (faction x role x place -> worn refs per arms tier, power armour, RELIC, catalog-excluded worn), base of
  24.11 in data/gear_map_base.json; roles from `gear_map` in rules/streams/wardrobe.json.
- Place caps (T-006 steps 3-4, tools/streams/bar_caps.py, step of the fix stream; rules `place_caps`): bar and town staff squads
  wear nothing above T4, no RELIC, no power armour, makers up to Edgewalkers; town residents except leaders no RELIC. Records held
  only by capped squads are edited in place, shared ones are copied (sid keys `bar:`, `res:`). T-015 D1: the `vendors` lists of bar and staff squads are capped the same way (no RELIC, T5 or power armour for sale in a bar; a shared list gets a capped copy, key `barv:`). Cut models move to remote-zone
  carriers of the same origin (`place_caps.move`, keys `move:`). The gear map check fails the build on a violation; the build report
  build/bar_caps.json lists the cut models. Runtime (T-013 step 1, traces.json `place_cap`): the traces stream clones every runtime
  squad template whose members wear items or makers above the bar cap (`templates`: sid -> capped sid, dead caravan clones count as dead
  too). A clothing slot or the weapon list that the cut would empty gets a stand-in of the same slot or group within the cap (same origin first, then style, then the nearest arms tier, then sid); the build fails if a capped character has none; a stand-in respects the item's `races` / `races exclude` against the character's race (a slot no item fits is left out). Off-world templates (WH factions, Chaos daemons, squads whose gear is mostly imperial, chaos or xenos origin; traces.json `place_cap.offworld`) get no town variant: KMM_Traces drops their march into a civilised town and skips their spawn in the walls or hunt of a player standing in them; KMM_RecruitRace does not take their recruits or give them a platoon in a town. `spawn` returns the effective target town and every caller (refugee home, travel and road registration, events) uses it, so an off-world squad does not walk in; a skipped spawn answers the job `nopoint` (spawn point in the walls, another point next time) or `offworld` (target in a town, the request is dropped). The reason is recorded per template (`faction` or `gear`, the gear share counts all members); the build report lists `runtime_offworld_*` and the tier templates of non-WH factions that are in by gear. KMM_Elite spawns through `KMM_Traces.spawn_place` with its own capped variant (`town_squad` of the elite data). Log sign: `gear by place: <sid> off-world template keeps to remote zones`; counters `gear_offworld`, `offworld_skip`, `offworld_drop`. KMM_Traces `spawn` takes the capped variant when the squad is born inside the walls of a civilised town (walled TownType, not a
  ruin, not a relic-faction town; radius `KC.town_walls_r` per town), or marches to one (`target_town`), or hunts a player character
  standing in one; KMM_RecruitRace asks `KMM_Traces.gear_variant` for its direct platoon. The loot re-equip skips items above the cap in
  the same walls. Log sign: `gear by place: <sid> capped template (spawn|town|target)`; counters `gear_checked/kept/capped`.

## State and switches
- Per-part `enabled` in rules/streams/wardrobe.json (11 flags; crossbow `roles` has its own); features.json keys `slots_ext`, `dedup_pools`. Saves: new variants apply to newly spawned
  characters only.

## Known defects and their root cause
- Terminator armour on Drifters in bars razed a United Cities town (19.11 / 21.11): armour reached non-civilised squads; fixed by pa_zone and the living bar
  guards (996e688, ef8cd80).
- Patrols could not heal (19.11): few kits and low first aid; fixed by `medkits` (9671644). Effect on healing between fights not confirmed in game.

## Signs in save/log
- Extra slots (30.11): the build report holds `slot_count:<eyes|neck|hands|belt_goggles>:<items|npc_holders|shop_lists>` and data/wardrobe_slots.json
  (offline run: eyes 10/67/10, neck 36/197/8, hands 5/123/1, belt goggles 23/169/10). HANDS has five copies (Swamper Bracers and Bark Bracers, Cannibal Spiked
  Vambraces, Moaning and Screeching Vambraces; 2x2, `keep_source`: the body original stays in its pools); an NPC gets one only in a faction that wears the
  original. In a save a character of those factions shows an item in the `gloves` section. Vanilla-mesh recolours (Vanguard HeavyMotor set, Wolf Headgear
  colours, Clown Rags) stay out by the own-mesh rule, on purpose.
- Named picks (playtest 04.12, `unique_relics.named_picks`): exact items for one named unique, past SKIP_RACE, tiers and set rules (weight 100). Tinfist, the Anti-Slaver leader (a Skeleton), wears salvaged Imperial plate (Alarus Terminator Armor and Leg Armor, Black, plus Twin Power Fists on the belt) in place of Dustcoat and pants; Bo gets Talon Armor MkIV; Jaegar swaps Nodachi for Samidare Tachi (takes the Nodachi share of the slot). An item outside the catalog gets the catalog's mesh and skeleton check (tools/catalog.py make_mesh_checker, forced for any mod, meshes looked up in every mod folder); a failing item skips the pick (`named_pick:mesh_fail`, with the item's sid and reason). Report: `named_pick:<name>` counters; data/unique_relics.json rows with level `named`. Everything else with a Skeleton race keeps the skip. Tinfist's inventory (Large Bolt, Slave Brand, Broken Lock, Cat-Lon Socks, Skeleton Repair Kit, death item) is not touched: the stream writes only clothing for him, and no other stream changes his inventory record (tools/modmap.py who Tinfist). Test: tools/test/test_wardrobe_named.py.
- kmod.py: worn items on NPC (see memory "save file evidence"); patrol with kit in inventory; session reports of `heal` lines in deeds.log (FIRST_AID between
  factions).

## Duplicates
- Stream relics owned tiers before 11.11; wardrobe absorbed them. Stream economy `items` owns prices, not wear. Third-party armour mods (OMO, Expanded Vanilla
  Armor) hand out gear too; weights here only add.

Gusoku Armour (docs/ideas/gusoku.md): `own_mesh_ok_mods` exempts only GusokuArmorV1.0.mod from the own-mesh test; `gusoku_gate` places its pieces by name only (Untarnished to the six ronin clans, Rusted legs and boots to Dust, Skeleton and Starving Bandits; Orange and Rusted body and helmet craft only), no style, selfmade, generic or trade route; `rare_items` caps the family at 6. Sign: build report `gusoku_gate_placed` above 0 and `no_own_mesh_excluded` 12 lower than before; a save shows the pieces only on ronin and the three bandit factions.

## Hazard lands (rules `hazard_lands`, tools/streams/_hazard.py, tools/test/test_hazard_lands.py)
Playtest 04.12: the natives of a land with a hurting hazard (acid, gas, burning; dust is only a debuff) are adapted, passers are not. The audit is in
`_hazard.py` (merged base view: weather `affect type` and EFFECT records, season limit, biome seasons; immunity of every race of the character's or faction's
race list; protection = ARMOUR `weather protection amount` x clothing chance). After gear_balance, a non-passer native squad member below 0.6 may get one
source piece per missing hazard (chance 100): first what adapted natives of the same faction in the land wear, then of the land, then the same faction
elsewhere, then an item of the same culture sold in the land; wearer races must share one with the character. Two guards: the piece goes only into an empty
slot or one holding cloth (catalog tier T0 and armour class T0), never over armour (`hazard_armour_left`); a template that any squad outside the land's natives
also uses is never changed (one template record is one body everywhere): with `copy_shared` a copy takes the piece (sid key `haz:<land>:<template sid>`, the registry of bar_caps, `bar_caps.copy_record`) and is swapped into the land's native squads only, in place when the land alone holds the squad, else into a squad copy (`haz:<land>:<squad sid>`) that replaces the original in the land's own biome spawns and towns; without the switch the member is left (`hazard_shared_left`). Native: the squad's faction holds a town in the land or owns the
region (data/world_ref.json, base owner, no variants), or the squad spawns only in lands of the same hazard; a town's own guards and soldiers (NPC class 1, 2)
count, civilians and slaves do not. Passers (rule `passer_name_rx`, `passer_factions`: escapees, fugitives, the wanted) are left. No new item or record.
Passive sign: counters `hazard_lands`, `hazard_templates_adapted`, `hazard_native_squads:<land>`, `hazard_tier:*`, `hazard_copied`, `hazard_copied_chars`, `hazard_squads_copied`, `hazard_squads_swapped`, `hazard_list_swaps`, `hazard_shared_left`, `hazard_armour_left`,
`hazard_no_source`. Switch: `hazard_lands.enabled`. Cost: one pass over the squads, no runtime calls. Status on the merged data: see docs/ideas/hazard-lands.md.
