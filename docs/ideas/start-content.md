> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Content that only a game start delivers (inventory, stage 1)

Playtest 04.12: unused content of the hidden starts goes into the game; demons, Necrons and the rest act from day one; no new
decisions, only what the mods already made. This overrides the 29.11 line "dormant queen and daemon content stays closed"
(synthesis A5; mod-adaptation X3 and the line near 203). The player's creator race list stays as it is.

Method (the merged view of the build, 04.12, 159 NEW_GAME_STARTOFF records, 11 of them vanilla): a start squad is "start-only"
when every record that points at it is a start. A character is start-only when it sits only in start-only squads. A town is
"placed" by `gear_reach.placed_towns`. Start records carry only `squad`, `town`, `faction relations`, `research`, `force race`.

## Finding 1: most of the X3 list is already in the world
The mods put their world content (towns, roaming and homeless squads, factions) outside the start; the start only adds the
player's own squad. So the hidden start hides almost nothing of the world.

| Piece | Source mod | Already live (data) | Dead (start-only) |
|---|---|---|---|
| Daemon pack | ChaosDaemonsStandalone | faction Daemons, 3 races, 3 roaming squads in homeless spawns of Fog Islands, Raptor Island, Howler Maze | start squad Daemonic Companions (Demon Handler, a Greenlander): the player's own squad, no world content |
| Necron | 40K Necrons | town Tomb of the Dead (placed), faction Sora Dynasty, 5 squads (base, throne, HQ, 2 wandering in Sonorous Dark homeless spawns) | 4 test squads, 1 test character (Story Test Minifigure) |
| Hunger Wars | HungerWars | 3 camps (placed, in homeless spawns of Skinner's Roam, Northern Coast, Shem, Okran's Gulf, Spine Canyon), 3 camper squads | Marco and Forvel (squads of the two start walks; start sets relation 50 to Starving Bandits / Vagrants) |
| Exiled hive queen (Fayane) | Radiant Ancient Hive | Queen Fayane is a prisoner in the vanilla squad "Tengu's vault prisoners" (Tengu's Vault), slaver squads, Clutch, Bluerain | Red Remnants: Lumion (prince), Akusa, Jiyha, Xceio, Calir, Neeroi: 6 unique characters, only in the start squad (start town Black Scratch) |
| Cannibal exiles | SimpleCannibalism | nothing: the mod has no town, faction or world squad | Queen Darkfinger, Cannibal Start, Cheat Cannibal in squad start-cannibals; the start's -100 relations (Cannibal Hunters, Cannibals, Anti-Slavers, Deadcat) are the player's own, not world content |
| Metro | Metro | 15 ranged weapons and their ammo (tihar, ak-2012, railgun, valve mk I-IV, vsv, revolvers, shotgun) sit in vendor lists (地铁货单; edited Shop weapons Ronin, Shop Crossbow Adv, weapon vendor skelet) and in crafting functionality; character Artyom (unique, join dialogue) is in squads incl. one under the vanilla edit 锡拳总部 [?] | 11 empty CHARACTER shells, faction 游骑兵 (no member, no relation), 4 research records Metro Weapon I-IV that nothing grants or requires (users: none) [?: whether the tech tree lists them by itself] |
| Dark Hive | Dark Hive | 19 towns (16 placed), 5 factions, 42 live squads | Doctor (unique, faction Dark Hive, in no squad), start Adventurer |
| Hive Cybernetics | Hive Cybernetics | faction Cyborgs, town The Eternal Laboratory (placed; no residents list, faction holds 4 residents, 1 bar squad, recruit lists) | Progenitor (unique, Hive Prince Progenitor, with Cyborg Praetorian Guard) and the Wandering Cyborg squad |
| Titans Of The Old Empire | Titans | roaming hydraulic titan and massive skeleton squads in homeless spawns, Recruits Skeleton Titan in Mourn and Shark | Talos (unique, Skeleton Titan, squad Talos Squad: no user), 2 debug start squads |
| 40k Astartes (TEXT TEXTURE) | TEXT TEXTURE | 23 factions, 24 towns, 63 live squads, Midnight Lord, Grey Knights, Death Watch | 23 start-only characters, 4 unique: Grey Knight Shield Terminator, 2 Imperial Guard Achilles, Midnight Lord Karl's [?] |
| Rusty Raiders, Brotherhood of Flesh, Hiver Expansion Alliances, Town of Shem, Morse, Holy Villages/Mines, Leviathan Ronin, Orc Race, Annex Fishman Island, Settled Nomads, KillerRobot | each mod | their towns, factions and squads are placed (12/12 towns of Rusty Raiders, 2/2 Skinhouse, 6 live Hiver squads, Sukui, 13 Orc squads, 46 Ronin squads) | each: only the player's start squad (1 to 9 per mod) |

The other ~100 start squads are the player's own character (Wanderer, Ronin, Musketeer, Beekeeper, test teams of weapon and
limb mods): the mod's author wrote them as the player, nobody lives in the world from them. There is no world content to add;
they stay closed (rule: no invention).

## Finding 2: what is really dead and what path exists
The existing engine path for a character in the world is a squad listed by a source (town `residents`, `bar squads`,
`roaming squads`, homeless spawns, faction `squads`, campaign): `tools/streams/recruits.py` `reachable()` reads exactly these
sources, and the recruits stream (T5, R8, R11) and the rival list (T11, `rivals_names`) already treat every character they
reach. So a dead unique becomes a recruit, a rival's pick and a bar face by being listed in one source; no code for the
recruit side.

| Dead piece | Mod's own pairing (data) | Existing path | Needs |
|---|---|---|---|
| Red Remnants (6 hive uniques) | start town Black Scratch (read in the merged start record 5011720); the mod's Clutch workshop squad 5007677 stands there | `residents` of Black Scratch (not a bar); Queen Fayane is dropped from the start squad (she stands in the vault prisoners) | built (stream start_content); faction of the squad is empty, so the town's faction applies [?] |
| Progenitor + Praetorian Guard | start town The Eternal Laboratory (the mod's own town) | `residents` of The Eternal Laboratory (list was empty) | built; unique: ladder R8 prices it |
| Talos | no start town (debug starts) | none of its own | no path (lore check 04.12) |
| Queen Darkfinger, cannibal exiles | none (no town, no faction) | none in the mod | no path; do not invent |
| Marco, Forvel | start towns Holy Mine Ruin / none | none: start walkers | no path |
| Dark Hive Doctor | faction Dark Hive, no squad | none | no path (lore check 04.12) |
| Necron/Daemon/Titan test squads, Metro shells, debug squads | none | none | dead, as the author left them |
| Metro research I-IV | none | a research record is shown by the tech tree through the building list; not checked [?] | check `fcsdef` before any change |

Not start content but orphaned: Band of Exiles (Kimura, Itchy, Madam Crimson, Mosswood; Ilya and Kimura squad, BoR Test),
Blood Carrier (4 Bringers), Bounties Galore and others have no start at all; they are the same class of unplaced squads and
are left out here (a separate inventory if wanted). Towns of Sacred Trash (Den) and Great Direwolf (Drakken) are not placed;
no path in the data.

## Stage 2 (built 04.12)
- `tools/streams/start_content.py`, rules `rules/start_content.json` (switch, rows), one call line in `tools/streams/fix.py` before
  recruits; test `tools/streams/test_start_content.py`. No new record, so no sid range. Doc: docs/modules/data/stream-start_content.md.
- Cost: build time only, 3 record edits (2 `residents` adds, 1 member drop); no runtime, no load cost.
- Not in code: everything marked "no path", the player's own start squads, relations and research of the starts.
- Passive sign: build counters `startc_added` 2, `startc_dropped` 1; in game the Red Remnants stand in Black Scratch and
  the Progenitor in The Eternal Laboratory.

## Left to the lore check [?]
Metro Artyom squad under the vanilla edit and the research records; Astartes uniques of TEXT TEXTURE (their mod's squads are
already placed); the town faction of the added squads.
