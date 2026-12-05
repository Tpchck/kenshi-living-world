> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Titans Of The Old Empire (workshop 3260271439): built in on purpose

Status: concept, no data written. Facts read from the mod file (203 records) and the installed rebirth.mod; "unsupported"
marks what the data does not show. Playtest word: it must be built in consciously.

## What the mod is
Two giant skeleton races (Skeleton Titan, Skeleton Titan No-Head; both gigantic, no hats, shirts or shoes), five fighters,
four melee weapons, two armours, two robot arms, one unique (Talos), a hire character, 128 dialogue lines. Four fighters
spawn as wild or guard robots; the mod text calls them leftovers that still guard the dead empire.

## Fit with the world (supported)
- Spawn places are Old Empire ruins: Ancient Lab n.2 AI cores, skeleton workshop (rebirth squads, one Broken Skeleton Titan
  each), Floodlands and Obedience homeless (faction Old Machines 42085), Iron Valleys homeless (Old Machines), Ashlands
  homeless (Hydraulic Titan, faction Second Empire 49356), spider factory (Foreman's Bodyguard), tower of abuse (Thrall
  Titan). No faction is added; no relation is edited. Fit is by analogy with the Old Machines and Second Empire lines of LORE.md, not by the text of concept.md (the land presses) and ADR 0006: no mercy, a
  ruin guard is a real threat, not a quest.
- Stats are boss scale: Hydraulic Titan combat 110, strength 110; Broken 70/80; Bodyguard 70/80; Thrall 45/65; Talos 60/75.
  Our stat tiers (wardrobe stat_tiers bounds 22/45/70) put all of them in the top tier; vanilla Skeleton Bandit and
  Upgraded Guard are 50 (strength), so a Broken Titan is a step above anything of the Skeleton Bandits gang.

## Ties and what to do
1. Starts: the mod has two NEW_GAME_STARTOFF (sids 40, 320) and a test character 321 with squad 322. Done by itself:
   tools/streams/fix.py hides every start that is not ours with REMOVED (starts_hidden counter), so both vanish without
   an edit. The test squad and character stay as unused records (no town, no spawn). Nothing to write; the counter will
   show 2 more hidden starts. The same stream skips nothing by mod name.
2. Factions: none added. Fates (ADR 0014/0015) need no entry. Wild titans: Hydraulic Titan (Ashlands) is Second Empire, Broken Titan (Floodlands, Iron Valleys, Obedience) is Old Machines; Drifters are only the hire squad (bar). gang_fates holds Skeleton Bandits, not Old Machines. Unsupported: how Old Machines and
   Second Empire stand to the player or to each other after our relation passes; read them from the merged data before
   any text says "hostile to all".
3. Doubling: the biome spawns add one entry per biome, weight 1 or 2 against the biome list, next to our frontline,
   roads and relics homeless refs (those streams edit the same BIOME_GROUP lists: frontline, roads, relics, base_raids,
   rw_world, pa_zone all add homeless spawns). The mod adds only one ref each, so it does not double ours; risk is that
   bar_caps and visitor_strength cap by squad size and strength: check them in the final pass (already listed). Ashlands
   weight 8 is the strongest: a Hydraulic Titan with stats 110 as a roaming Ashlands squad is the one real danger spike.
   Decision proposed: keep as is, one lore-check of the Ashlands weight.
4. Hire: dialogue text says 25000 Cats (condition and effect 25000); the record name says 10000. The task's "10000" is the
   name only. Seen in bars of Mourn (chance field 100) and Shark (35). Build scale: unsupported check; read economy.py
   price ladder and a hire in vanilla (about 1000-6000 for a squad member, bar squads of rebirth) before deciding. Proposal:
   leave the price (a rare luxury, 25000 is a big sum in our economy), do not touch dialogue. The recruit has stats 50 and
   no armour; a squad of one giant for 25000 is not an exploit.
5. Robots in our systems: the robot section of rules/salvage.json has a per-race rule only for spiders; whether the
   native order counts a modded race as a robot (by the race's own flag or by name) is unsupported: read the plugin
   source before relying on it. One entry per downed robot comes from the native order, no data change.
   Organ and limb cuts on skeletons: titans have the vanilla skeleton combat anatomy refs (parts 28-32, 100, 101), so a limb
   cut uses the same body parts; robot limbs on Hydraulic Titan and Talos (VIS Series Auxiliary Arm, value 6000) are loot
   of the death or a salvage; the arms have custom slots 50, 51 (unsupported: how our limb menu handles slot 50/51).
6. Bounty and wanted: the titans are monsters, no wanted record. The hire character has a plain dialogue package.
   Talos (faction "nofac" squad, dialogues with player) is a unique with a death item (CPU, value 28000); no spawn in
   town, so his own squad 92 is never placed (unsupported: where Talos stands; the mod text gives no place). Keep as is.
7. Gear: weapons Onslaught, Enormous Plank, Broken Titan Plank, Mace (values 220-300; slot 0) are cheap: they are only on
   the titans, not in vendor lists. The wardrobe stream keeps them off normal characters if they are not in a pool; our
   catalog excludes mod items without own mesh (require_own_mesh); these have own mesh. Armour 24/25 (Hydraulic Titan)
   is worn only by the Hydraulic Titan and is not in vendor lists. Both stay out of our slots_ext (it clones only small
   items). No change, no balance entry needed; the pieces drop on death and are heavy loot, as intended.
8. Race: gigantic, no clothing slots: our races stream treats vanilla gigantic meshes only; no edit. The
   carry-person and Astartes rules do not apply (no human body). Unsupported: how carrying and the carrier check of
   liberators see a gigantic race.

## Risks seen in the data
- Record ids mix two file names ("Titans Of The Old World.mod" for 14 sids, "...Empire.mod" for the rest). The game
  resolves by sid string, so it should load; mods_cfg and kmod read them without error. Unproven in game.
- Dependencies are the base trio only; the mod loads late enough. Place after Reactive World is not needed (it edits no
  world state). The three listed compatibility patches (animations) are not in the build; the titans use vanilla
  skeleton animations: unproven how a gigantic race moves.

## Proposal for the lead
Register as is, after the other EXTRA mods, write no Titans data. Items for the lore check: Ashlands weight 8 of the
Hydraulic Titan; the 25000 hire; Talos left unplaced; salvage race match.

## Registered 29.11
lo.py EXTRA before Reactive World (both only add refs; Reactive World adds 3 to Floodlands, change 1 lists add). Mesh paths read ./mods/Titans Of The Old Empire/: the workshop folder holds the files by name (the same shape as Skeleton Frame Cover, whose paths name a folder that does not exist in the workshop); Ogre finds by file name (mods_cfg check 4). Starts: fix.py hides all starts not ours; test records stay unplaced. No salvage or wanted entries: data gives no support.
