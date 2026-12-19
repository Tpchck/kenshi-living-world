# ASTARTES - Space Marine chapters in the living world (A1)

Source: the 40k Mark-X mod `TEXT TEXTURE.mod` (Workshop 3475091710) plus its English translation (3596387397); read with `tools/kmod.py`. Implementation: `tools/streams/relics.py:_astartes_chapters` and `rules/streams/relics.json` "astartes_chapters"; conversations in `tools/streams/diplo.py:astartes_build` and `rules/streams/diplo.json` "astartes_orders"; test `tools/test/test_relics_astartes.py`.

Marks: "(code)" = checked in code or data; "(?)" = not verified.

## Registry
**Factions of the mod:** Astartes survivors (1034, loyalist Ultramarines, town Astartes outpost), The Lost Black Sanctuary (227, Black Templars), Death Watch (463), Grey Knight (759), Lost Warrior (95, start), Astartes Support Level 01-04 (hidden, player support campaigns). Chaos: Lost Chaos Space Marines (143, Iron Warriors "Collector"), World Devourer War Gang (World Eaters), Midnight Lord (Night Lords), Hatred of intelligence, Man-eating shark (heretic terminators). Races: Astartes (The Lost) 139, Astartes (Elite) 401, Astartes (Special Gene Seed).

**Camps of the mod (code):** TOWNs of the mod with squads in bar squads/residents that stand idle with no understandable dialogue (Chinese packages): Astartes outpost 1033 (Flats Lagoon; 7 bar squads + Ultramarines Gatekeeper; KMM_Cleanup also moved Branding Camp 1724 and Silent Camp 947 there), Black Sanctuary Camp 424 (Gut), Death Watch landing point 462 (Howler Maze), Devil's Hideout 758 (Leviathan Coast, Grey Knight), Silent Camp 947 (Sinkuun, Grey Knight), Branding Camp 1724 (Spider Plains, Black Shield). Chaos camps stay as the orders' enemies: The Collector's Nest 794 (Okran's Gulf), Blood Skull Altar / Skull Sentinel (Berserker Country), Human Research Institute (Cheaters Run), Broadcast Camp (Fishman Island).

**Random spawns (code):** the mod's homeless spawns - Ultramarines Patrol 01 (Stobe's Gamble, Burning Forest, Venge, Shem, Bonefields, Flats Lagoon x5, High Bonefields), Extreme Warrior Patrol 02 (Shrieking Forest, Flats Lagoon), Ultramarines patrol (World Eater core: Berserker Country, Purple Sands). `relics.arms` moved them into relic_biomes (3 records each); 30 records in all, all removed.

**Orders with gear (armour/characters):** Ultramarines (20+ items, 15 characters), Space Wolves (terminator set and gloves, 4 characters), Dark Angels (Deathwing terminators, 4), Black Templars (9 characters), Imperial Fists (3 items, unique Enmu), Salamanders (7 items, unique Kam + Dolon), Deathwatch (15, 4 uniques), Grey Knights (8, 3 uniques). Chaos: Midnight Lord 33, World Eater 15, Iron Warriors 4, Man-Eating Shark 7.

**Dangerous biomes with aggressive climate (code, SEASON to WEATHER):** Sonorous Dark (acid rain), Ashlands (ash flakes), Cheaters Run / Forbidden Isle (random acid), Burning Forest (acid), The Black Desert (poison gas), Deadlands (gas rain), Venge (venge beams), Stobe's Gamble / Sniper Valley (volcano ash). All except Cheaters Run are in arms.relic_biomes.

## The orders (design = implementation)
| order (FACTION) | region | enemies nearby | head (unique) | goal |
|---|---|---|---|---|
| Ultramarines (Adeptus Astartes) | Cheaters Run | Night Lords (Human Research Institute), Skin Bandits | Chapter Master Aurelian Varro (clone of Quintus Proctor) | hunt Chaos |
| Space Wolves (Adeptus Astartes) | Sonorous Dark + Ashlands | Necrons (Tomb of the Dead), Skinhouse | Wolf Lord Ragnvald Frostfang | hunt xenos |
| Dark Angels (Adeptus Astartes) | The Black Desert + Deadlands | Rusty Raiders, Black Desert Ninjas, Sailback | Master Zadkiel of the Deathwing | hunt Chaos |
| Black Templars (Adeptus Astartes) | Venge | Oni (Perdition), Thrall Masters | High Marshal Gerold Vane (clone of Eckhart) | hunt Chaos |

**Hierarchy:** head (unique, faction importance 100), captain (Captain / Wolf Guard Battle Leader / Dark Angels Captain / Castellan), sergeant (Sergeant / Pack Leader / Deathwing Sergeant / Sword Brother), brothers (Battle-Brother, Veteran, Terminator, Deathwing Knight, Initiate). Ranks are clones of the mod's CHARACTER records (own armour and weapon, race Astartes where the source had none; the record name is the rank, named=false (?)).

**Squads (SQUAD_TEMPLATE, AI "Patrol map (short range)", they do not enter towns):** the head's command squad (unique leader, spawn 1-2), the captain's strike squad, the sergeant's patrol; attached uniques of the mod: Grey Knights Purgation Squad (Garan Crow + 2 Shield Terminators) with the Ultramarines, Deathwatch Kill-Team (Black Shield Captain, Thorfinn, Black Shield) with the Wolves; Black Shield - Brand Warrior in the Dark Angels' inner circle; Emperor's Champion + Imperial Fist Enmu are the High Marshal's retinue. Spawn only through the homeless spawns of the biomes of the order's own region (weights 1-10, 20 records, mass about 150 of about 215000 in total; the share of WH in spawns is 1.49 %, limit 2 %). Rule (playtest: power armour away from civilisation, `pa_zone` in rules/streams/fix.json): the total weight of power-armour squads in a remote biome is at most max(1, 0.2 % of the other spawns): usually one squad of weight 1; an order squad with no room in its own biome walks in the nearest remote biome that has room.

**Relations (FACTION, own record):** base Astartes survivors + UC/HN/Shek -10 (after seed jitter -18..-2, not hostility), Tech Hunters +30, player +5, Black Desert Skeletons -5; the orders among themselves and with Death Watch / Grey Knight / IER / Lost Black Sanctuary / Astartes survivors +80; chaos, necrons, orcs, Hatred of intelligence, daemons -100; cannibals, mist people, fishmen, Skin Bandits, Man-eating shark -60. Missing pairs are written by `behavior.world_relations` by the imperium archetype (the name contains "Astartes"): bandits -40, savages -60, robots -20; states at -5 are not written (|-5-(-5)| < min_delta).

**Mini-lore:** FACTION has no description field in fcs.def (code), so lore lives in conversation: DIALOGUE "KMM Order: <order>" (PLAYER_TALK_TO_ME through CHARACTER "dialogue", condition my faction = order): greeting, who are you, what do you seek (the head's goal), enemies of the faith (threat to heretics, "we do not touch the cities of the plains - yet"), farewell; on all 29 squad members of the orders. The head can become a KMM Diplomacy envoy (envoys p3: unique squad leader).

**Faction behaviour:** on Meitou the orders act through the engine's roaming spawns, real faction relations, and `KMM_Meitou` (`director` campaigns and patrols, `fates` world states when a head falls). The old model-layer camp targets and strength numbers are retired (decision 0019).

## Removed (reversible)
- TOWN REMOVED=true (FCS flag; this is how rebirth.mod removes 89 TOWNs, code): 1033, 424, 462, 758, 947, 1724 - `remove_camps`; to restore, remove the sid from the list. The camp buildings stay empty (only KMM_Cleanup demolishes them, by rules/cleanup.json - foreign ownership, ?).
- Homeless spawns/nests of all Astartes survivors squads (30 records) - `remove_spawn_factions`.

## Engine levers
- Wandering squads of a region: vanilla BIOME_GROUP.homeless spawns (weight, template) - the engine spawns a template squad in the biome (code; `fix.homeless_faction`: no faction, no spawn). Ours: relics.py.
- Faction relations: vanilla FACTION.relations (code). Levers: relations_override; alliance with the player through `KMM_Meitou` diplomacy.
- Hierarchy and inheritance: a vanilla unique CHARACTER does not respawn (code, ?): when an order head dies, `KMM_Meitou` `fates` sets the faction's reserved world state so the data's fallback squads and reactions open.

## Not verified in game (?)
- Squads without a home field really roam their biome with "Patrol map (short range)" and do not leave it (like Imperial Remnant Patrol).
- named=false: the game shows the record name ("Ultramarines Sergeant"), not a random one.
- Kenshi's hostility threshold for -10..-18 to UC/HN/Shek: no attacks expected (hostility from about -50).
- Salamanders (Kam, Dolon) have no order: two fighters are too few for a faction; a candidate for a fifth order. The wardrobe gives the brothers a spare weapon (as for every Astartes), weight 1 against their own.
