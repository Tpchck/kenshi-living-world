---
name: stream-living
kind: data
pillar: P3
status: on
switch: "rules/living.json: medicine, rumors, aftermath, beasts, bars, law, road_hunters, street, mob, rank, prices, slavery, ko_eat, frontline, roads, bridge (enabled flags)"
files:
  - "tools/streams/living.py"
  - "tools/streams/street.py"
  - "tools/streams/frontline.py"
  - "tools/streams/roads.py"
  - "rules/living.json"
  - "build/KMM_Native/scripts/kmm_bridge_data.lua (generated)"

depends_on: ["stream synergy", "rules/synergy_sids.json"]
last_verified: 2026-11-23
---
# Stream living

Part of the fix stream, right after synergy. Each row has its own switch and counters `liv_<row>_*`. Nothing in the save, nothing spawns from Lua.

## Purpose
- Vanilla mechanics made deeper by data only: the world helps strangers, talks about real events, changes after a boss dies, searches for contraband, prices
  by region, abolitionists react.

## How it works
- Wave A: `medicine` (FACTION `heals strangers` for listed factions, lines `EV_HEALING_OTHER_START` / `_FINISHED`); `rumors` (shopkeepers and barmen talk
  about a dead revenge boss or "Player is enemy of ...");
  `aftermath` (marauders and drifters spawn in biomes where the boss's faction roams, gated by his state; 278 of 754 vanilla spawns are gated this way);
  `aftermath.carrion` (T8): one pack of carrion eaters per dead boss, a copy of the region's own animal-only squad named by `name_rx` (hyenas, jackals, wild dogs),
  gated by the same boss state, only in biomes where the source already spawns, weight x0.4, at most 4 % of a biome's spawn weight; counters
  `liv_aftermath_carrion_squads`, `_carrion_spawns`, `_carrion_none`, `_carrion_skip_cap`; squads named "Carrion pack after <boss>" (15 on the current data);
  `bars` (gang survivors by tier T1-T4,
  up to 4 squads in TOWN bar squads of the 3 nearest towns; recruit 8-5 %, seasoned 5 %, veterans 3-2 %, returners 3 % only T4; may ask to join via
  `EV_GET_UP_PEACE`, `DC_IS_RECRUITABLE`,
  `DA_JOIN_SQUAD_WITH_EDIT`).
- Wave B: `law` (patrols search for contraband by `DC_HAS_ILLEGAL_ITEM`; bounty hunters roam big factions' biomes), `prices` (ITEMS_CULTURE trade prices by
  production), `slavery`
  (territorial Anti-Slavers assault on the ally of Slave Traders). The row `raids` (bigger raid copies for big bases) was removed on the playtest word
  28.11 (docs/decisions/0012); its sid registry keys stay so the numbers are not reused.
- `road_hunters` (docs/decisions/0013, stage 1): the road bounty hunter squads 5337 and 95749 get own copies of their road packages (patrol and town-to-town signals only) with the law add-on goals
  (no hunt task 12587: the line alone decides, as vanilla law road patrols; 1531905 urgent cage, 2791 bed at a weight under the cage, 3391 set down, 1360 medic) and an own leader dialogue package: event bounty spotted, any target type, arrest
  action; bounty below 4000 for 10 % of leaders, 4000-25000 45 %, above 25000 85 % (permanent chance); no added endless chase; not in non-player towns, not while hired; one week between uses (repetition limit 4 = DR_LONG_1WEEK); the vanilla lines 18435 / 18322 on the shared package 10183 still run their endless chase on adventurer targets; fixed sids from 793000; allies, slaves, prisoners and the downed are skipped. Records of the same
  templates in bar lists change with them. Not seen in game: the arrest action without the hunt task, the line between NPCs, where the carrier walks, what a carrier
  does when no cage is found, an arrest and set-down loop (3391 puts a woken captive down; no condition tells a carried target apart), whether the
  captive is bandaged (data cannot order it; task types 170 and 25 have no record in the game). Runtime lever if not: a first aid order (25) to the carrier with
  the captive as subject, unproven (docs/engine/npc-control.md). Sign: a carried or caged bountied character with bandaged wounds in a save. Signs: a
  bountied character carried or caged far from towns in a save; a hunter squad holding a "KMM road hunters" package.
- `street` (ADR 0013 stage 7, playtest word 28.11; tools/streams/street.py): rare random checks by the four law patrol packages inside
  non-player towns, fixed sids 795000-795999 of KMM_Fix.mod. Face check by `DC_BOUNTY_AMOUNT_ACTUAL` tiers (500-4000 chance 10,
  4000-25000 chance 35, above 25000 chance 85: arrest, crime alarm), the vanilla gate search tree for the player target (the
  innocent searched too, contraband by the engine's per-item check), NPC targets get the face check and a flavour line only.
  Dialogue chance 5 (NPC 3), repeat one week, one at a time. The `law` carriers dialogues now fire on roads only
  (`law.roads_only`). Counters `liv_street_dialogues`, `liv_street_records`, `liv_street_missing`; test tools/test/test_street.py.
  The tiers read only `DC_BOUNTY_AMOUNT_PERCEIVED` (40; `street.perceived_gate`, default true; off = the true bounty, 47): the bounty the
  looker perceives, which the engine should lower for a valid disguise or a covered face, so this check sees through nothing vanilla
  recognition hides (R5; the runtime face cover of Outlaws is the same idea for the model). Unproven [?]: no dialogue of the data used
  condition 40 before; a covered face is not read here: no dialogue condition sees a worn hat ("target has item" cannot tell worn from carried), so a masked traveller is checked like a bare one, and only the runtime cover of Outlaws (docs/ideas/face-cover.md) and a native hook on the perceived bounty could change that; if it always reads 0 the face check goes silent (sign: no "I know that face" in any session).
  W14 read: `street.rank_pass` (package -> floor 3 for the Holy Nation Paladin, Empire City Guard and police packages) makes a traveller of
  that faction rank or above get the face-check-only twin "KMM street check (ranked)" instead of face check plus search; counter
  `liv_street_ranked`.
- `beggars` (hunger-world 3.2a, playtest course 29.11; tools/streams/beggars.py, fixed sids 817000-817999 of KMM_Fix.mod): on
  EV_I_SEE_NEUTRAL_SQUAD of the packages Drifter squad, Flotsam Refugee, Wandering citizen and civilian beggar, a starving leader (DC_STARVING on
  the speaker) asks a fed target for food; player target: pay 50 cats (DA_TAKE_MONEY, relations up; a package that already has an equal vanilla pay line, the civilian beggar, is skipped: `liv_beg_vanilla_pay`), take a lone one along (JOIN_SQUAD_FAST),
  refuse (a calm squad may attack); NPC target: a plea and sometimes an attack. The package "starving bandits" demands 150 cats from the
  player (a tenth of a purse of 5k/20k/50k/100k when that is more: rules demand_bands, demand_share). Chances 25 / 8 / 20, one week per speaker. Switch `beggars.enabled`. Counters `liv_beg_dialogues`, `liv_beg_records`,
  `liv_beg_missing`; test tools/test/test_beggars.py. Sign: dialogues named "KMM beg" and "KMM demand" in KMM_Fix.mod; in play, cats leave the
  wallet to a hungry traveller. Unproven [?]: the starvation level read, player replies as speaker 1, a positive relations effect, the join.
- `carriers` (criminal-paths item 6, playtest word 29.11; tools/streams/carriers.py, fixed sids 815000-815299 of KMM_Fix.mod): the same four
  patrol packages also search NPC carriers on roads: a monologue on EV_I_SEE_NEUTRAL_SQUAD, outside non-player towns, leader, target in range, not
  the player, not enemy or ally, not downed or imprisoned, target carries an item its culture bans (DC_HAS_ILLEGAL_ITEM); the line assigns a
  3000 bounty (DA_ASSIGN_BOUNTY) and arrests. Chance 12, one week per speaker. The player is searched by `law` (vanilla tree). Swamp runners and
  smuggler squads that cross UC, Shek or Holy land meet these patrols. Switch `carriers.enabled`. Counters `liv_carrier_dialogues`,
  `liv_carrier_records`, `liv_carrier_missing`; test tools/test/test_carriers.py. Unproven [?]: whether DC_HAS_ILLEGAL_ITEM is read for an NPC
  target, which crime (SMUGGLING or other) and which faction DA_ASSIGN_BOUNTY gives, whether the engine runs the arrest between NPCs. Sign: a
  bountied runner or smuggler under a law faction (UC, Shek, Holy Nation) in a save, caged or dead on a road, after a pass of a patrol.
- `mob` and `rank` (docs/ideas/law-and-rank.md, playtest word 30.11; tools/streams/lawrank.py, fixed sids 819100 and 819240 of KMM_Fix.mod, own switches; reads below):
  `mob`: the own package "KMM witness of a theft" (vanilla thief dialogue 16200, event 43: crime alarm, arrest) on the poor
  United Cities residents (malnourished copies of __world reactions Slavers.mod: civilians, shop and bar staff, storehouse, farm)
  that have no dialogue squad; thieves and squads with a package are skipped. `rank`: a build mechanic; +1 INCREASE_FACTION_RANK on
  the PAY_BOUNTY reply lines of the police and the Holy Nation inquisitors (shared lines), no Shek; lowering and reading follow.
  Counters `liv_mob_squads`, `liv_mob_skip_*`, `liv_rank_lines`; test tools/streams/test_living.py (law_rows). Unproven: the arrest
  between NPCs, the rank cap at `num ranks` (no data field), what +1 does for Police and Levi Ronin speakers. Sign: a thief caged in a
  poor UC town; `playerRank` above start after a hand-in.
- `rank` reads and lowers (W14, 01.12; fixed sids 828700-828701): `lower` puts DA_INCREASE_FACTION_RANK with step -1 (record 828700) on
  every line that books a bounty (DA_ASSIGN_BOUNTY) in the vanilla gate search trees of the Holy Nation (52700) and the United Cities
  (6697, "Drug bust bribe"): contraband found = rank down. `pass` adds `DC_FACTION_RANK (target) < 3` (record 828701) to the same two gate
  dialogues, so a Faithful (Holy Nation) or Soldier (United Cities) traveller is waved through; `street` uses the same floors. Counters
  `liv_rank_lowered`, `liv_rank_pass`, `liv_rank_lower_missing`, `liv_rank_pass_missing`. Unproven [?]: a negative step (no vanilla line uses
  one), that the condition reads the rank in the speaker's faction, the cap. Sign: `playerRank` of the faction falls after an arrest at a
  gate; no search of a ranked player at that gate. Closed with no code (L13 guild cover): the vanilla "Territorial thug" 9851 already
  carries `DC_FACTION_RANK < 1`, so a Shinobi rank spares the player from that thug; IS_ALLY is relative to the speaker, so "allied to
  the Thieves" cannot be asked of a bully of another faction, and the thug-hunter lines are held by bandit characters whose rank is
  not the Shinobi rank.
- `bribe` (L13 guards for sale, 01.12; tools/streams/lawrank.py, fixed sids 828600-828604 of KMM_Fix.mod): the vanilla dialogue 42197
  "Bribe guard intruder shoo --DISCARD--" (no holder in the data) is copied to one own dialogue on event 9 (shoo from my building) in
  the package "KMM guard for sale", held (`dialog squad`) by the guards of the poor United Cities copies (Barracks UC, Police Station
  Tower, Empire Gate guard of __world reactions Slavers.mod) and the swamp gate guards 51836. Only a speaker who is not honourable
  (DC_PERSONALITY_TAG 1, read per character by the engine) takes it; the Holy refusal reply 42207 of the tree is gated to an honourable
  speaker so it is never drawn; the player pays 1000 (TAKE_MONEY) and no bounty is added, the refusal branch of the tree books 500.
  Bounds: chance temporary 40, repetition limit 6 h, the line's own chance permanent 50. A squad whose leader's PERSONALITY lists
  HONORABLE under always is skipped (`liv_bribe_skip_honourable`); most guard leaders have no personality record, so for them only
  the town variants restrict (`liv_bribe_personality_unread`). Not attached: "Drug bust bribe" (already on the Empire gate guards and,
  through `street`, on the town patrols) and "traitorous shopguard bribe" (third-party test dialogue, no package holds it, its event
  condition 17 is not in docs/engine). Switch `bribe.enabled`; counters `liv_bribe_squads`, `liv_bribe_personality_read`,
  `liv_bribe_personality_unread`, `liv_bribe_missing`. Unproven [?]: that event 9 fires for these squads, that two packages on
  `dialog squad` both speak, the pick between our dialogue and the guard's own shoo one. Sign: a cats drop of 1000 with no new bounty
  in a save after a guard's "Leave!"; a "KMM guard for sale" package on the guard squads.
- `frontline` (playtest word 29.11; tools/streams/frontline.py, data only, fixed sids 797000-797999 of KMM_Fix.mod): state-gated biome spawns.
  `antislaver`: 6 Anti-Slaver patrol copies where a master's slave caravan walks, while Tinfist and that master live. `wars`: 2 war bands (Holy
  Nation and Shek in the Border Zone) while both leaders live; the Gulf and Skimsands entries went after the lore check (the Shek reach the
  Gulf in vanilla only after later events; both empires already roam Skimsands). `fall`: 5 freed-slave
  squads after a slave master falls and a starving column in the Great Desert after Longen. `inquisitors`: 5 more biome entries for the two roaming inquisitor templates under their own states (the player meets them in those biomes
  too, as anyone). Caps per group and in total (`total_cap`); counters `liv_frontline_<group>_*`; test tools/test/test_frontline.py. Passive signs,
  new game: an anti-slaver platoon and a caravan in one zone; both war bands' templates in one biome, wounded of one with the other as last
  defeater; after a leader's state turns, the gated platoons in a save; inquisitor platoons in the Bast or Arm of Okran.
- `frontline.hunger` (criminal-paths 4.10; same group switch; no new records, no states): vanilla Starving Bandit squads (1307, 1308, 2852,
  46046) added to 7 regions where at most a quarter of the placed towns (3 or more) make food (rules/town_production.json): Sonorous Dark,
  Stenn Desert, Leviathan Coast, Arm of Okran, Okran's Gulf, Skinner's Roam, Border Zone; only a squad the biome does not list yet.
  Hives and regions of fewer towns are left out. Gang fates (ADR 0015) hold: the horde states thin or swell these squads as the rest.
  Counter `liv_frontline_hunger_biome_spawns` (7); test tools/test/test_hunger_robbers.py derives the region list. Passive sign, new
  game: Starving Bandit platoons in those regions beyond the vanilla list. Not done: a hungry town's own approaches by its Stock
  level (runtime).
- `frontline.liberate` (docs/ideas/criminal-paths.md section 4 item 4 and safe hole 5; own switch; fixed sids 809000-809999 of KMM_Fix.mod; counters
  `liv_frontline_liberate_dialogues`, `_records`, `_missing`; test tools/test/test_liberate.py): one dialogue on EV_I_SEE_NEUTRAL_SQUAD in the
  Anti-Slaver ninja package (all 21 road patrol squads, the 6 frontline copies included, speak from it). Data offers DC_CARRYING_SOMEONE_TO_ENSLAVE
  (46, the slave-shop condition) on the target: the leader attacks (DA_ATTACK_CHASE_FOREVER) a squad whose member carries a person to enslave, player
  and NPC alike (no is-player condition), not in any town, not against allies, enemies (already hostile anyway), loved, knocked out or slaves; chance 70,
  one repeat per 4 limit units, three grim lines. Slaver columns need nothing new: Slave Traders, Reavers and Slave Hunters are already -100 both ways
  and the patrol package holds LIBERATE_ALL_THE_PRISONERS. Hungry bandits dragging a downed victim to a slave shop now draw the patrol the same way.
  Not detectable by data: a slave led on foot in chains (only DC_IS_SLAVE of the target itself, used as an exclusion). Passive signs: Anti-Slaver
  platoons fighting a squad on slave roads (Great Desert, Heng, Grey Desert, Outlands, Stormgap Coast); the carrier's squad dead beside liberators.
  Unproven: whether see-neutral dialogues fire between NPC squads; whether 46 is true while a person is carried and not only on the way to a cage; whether
  the attack effect on a neutral target starts a fight; a freed captive is not scripted (the patrol goal frees prisoners it meets).
- `wardens` (docs/ideas/cages-and-beasts.md; fixed sids 819000-819099; test tools/test/test_wardens.py; counters
  `liv_wardens_{patrols_swapped,free_packages,eat_packages}`): Shek patrols use own copies of road patrol packages 2672 and 5201 with
  LIBERATE_ALL_THE_PRISONERS (they free any captive, the player's too; the Holy Nation keeps slaves and is left out); the Cannibals at home
  packages that hold cages get EAT_A_RANDOM_CAGE_OCCUPANT_MEASURED_RATE (the vanilla task 97900 "at a sensible rate", enum 282, the one the fish residents hold; hours 0-24, weight 100) only where they hold no vanilla
  KILL_A_RANDOM_CAGE_OCCUPANT (enum 135, `eat.skip_enum`): 2677, 50606 and 66542 have it, so cages already empty there and the eat task would double the rate (vanilla refs are not removed, so no replacing); only 1531903 (skinbandits hidden) gets it (`liv_wardens_eat_skipped_kill` 3); captives are eaten over
  time, the player's too; death in cages not built (no day count in data); raptor crop eating is vanilla (race goal 43892); the Moll writings as contraband dropped (zero value). Passive signs: emptied cages after a Shek patrol, captives gone from cannibal cages.
  Unproven in game: both effects.
- `roads` (docs/ideas/synthesis.md wave A, playtest word 29.11; tools/streams/roads.py; each part has its own switch, counters
  `liv_roads_<part>_*`, test tools/test/test_roads.py; new game):
  - `masters` (E3): travelling trader squads without a world state get their faction's named boss: Western Hive (Queen), Grayflayers
    (Big Gray), Hounds (Big Grim), Slave Traders (Longen). 5 squads; the other travelling traders without a state belong to factions
    with no named boss and stay. Sign: after such a boss falls no new platoon of these templates in later saves.
  - `holds` (H1): outposts and military places with residents and no roaming squads get one squad their faction already roams
    elsewhere, one place per region, at most 12 (Narko's Trap stays empty). Sign: a save shows squads with such a home town far from it.
  - `herds` (K2): goats, bulls, garru and swamp turtles regain up to half of their vanilla share in the vanilla regions, a biome gains
    at most 5 % of its weight; the additions override the relic stream's rescaled weights on purpose. Relation audit: no prey faction
    holds a hostile relation, beast factions with an empty table are only counted, nothing written. Sign: herd platoons in those
    regions in saves.
  - `taxes` (E5): "City Tax Collectors (road)" wanders from Stoat, Brink and Drin while Tengu lives; the prefect carries a money item
    of 1000-2500; fixed sids 800000 and 800001. The original package "+City Tax Collector" takes payment from whoever talks to the
    collector anywhere (only the spot-the-player lines are town-bound), so the copy carries the guard packages instead. Sign: such a
    platoon with cats in a save, away from towns.
- `bridge`: reserved WORLD_EVENT_STATE records answered by runtime Bridge; writes kmm_bridge_data.lua.

- Returned limbs (rules/streams/cyber.json `returned`, switch `returned.enabled`; `cyber.returned_limbs`, one limb per
  new record): the seasoned, veterans and returners copies of a dead boss's gang get metal by the gang's culture (or its
  warband group): chance 40, 70, 100; tier ceiling T1, T2, T3, held lower by culture. Holy Nation and cannibal cultures
  get a missing arm instead (veterans and returners, 50 % per record at build time; the data of 29.11 produced none on
  this path). Recruits, other cultures and the warbands' skipped races are unchanged. Report: `limbs_metal:*`,
  `limbs_metal_tier:*`, `limbs_stump:*`, `limbs_unchanged:*`, `limbs_skip_race`.
  Passive sign: a "Survivors of ..." squad member in a save wearing a robot limb or missing an arm.

- Reactive World successors (A19, playtest word 29.11; test tools/test/test_successors.py; new game). Counted in the
  merged data 29.11: successor towns held by another faction than the original belong to 33 owners (counting "No Faction").

  | row | what a successor misses | now |
  |---|---|---|
  | medicine | Kral's Chosen (Shek towns) has no `heals strangers`; it and Empire Peasants, Free Traders (United Cities towns), Flotsam Ninjas, Cannibal Hunters (Holy Nation places) had no healing lines | `medicine.successors`: field and lines, fixed sids 803000-803043 (n 0-4) |
  | bars | a variant with its own bar list stands instead of the town, so its survivor squads vanish | `bars.survivors.successor_towns`: the same squads and chance go into such variants (type 2 or 3, owner not hostile by relation or its default relation, Raptors skipped); the 3-town cap holds |
  | law, street | apart from the Shek Kingdom, the Holy Nation and one Free Traders police squad, no successor town has a squad with one of the four patrol packages. Kral's Chosen has no trade culture and no legal system; its town guard has its own package | not added: no data support |
  | rumors | Kral's Chosen, Free Traders, Empire Peasants and Flotsam Ninjas towns have some squads with the trade packages | unchanged; coverage per barman not checked |
  | prices | Kral's Chosen has no trade culture | not added |
  | road_hunters, frontline, slavery, roads | not tied to a town's owner (biomes, leader states, one faction) | no gap |

  Bandit, cannibal, fogman, machine and ownerless successors get no row. Variants without a bar list of their own are
  left alone ([?] whether the town keeps its list then). With the gangs of 29.11 one town with survivors has an open
  variant: Catun (override prosperous), 3 refs. Passive signs: with that variant active, a "Survivors of ..." squad in the
  Catun bar under the Free Traders; a "KMM heals stranger" line from a member of one of the five factions after first aid
  on a player character. Counters `liv_medicine_successors`, `liv_medicine_successor_heals_on`,
  `liv_bars_successor_bar_refs`.

- Third-party mod factions (playtest word 29.11, synthesis A2; test tools/test/test_successors.py; new game).
  `medicine.modded`: Guild of Surgeons, Red Hive, Desert Divers, Skeleton Sultans, Dark Hive, Clownsteaders, Cult of
  Fluorite and Levi Ronin already have `heals strangers` in their own records and get the two healing lines, fixed sids
  805000-805073 of KMM_Fix.mod (n 0-7). Passive sign: a "KMM heals stranger" line from a member of one of the eight after
  first aid on a player character. Counters `liv_medicine_modded`, `liv_medicine_modded_no_heals`.
  Checked in the merged data 29.11 and left unchanged:

  | row | mod content | why nothing is added |
  |---|---|---|
  | medicine | Rusty Raiders, Skin Bandits, Oni, Lost Oni, Skull Collectors, Dark Reavers, Steel Raiders, Empire Criminals, Sailback Poachers, Sultans Wares, Final Enforcers, Greenskins, Mech Life, Necrons | their records do not heal strangers |
  | law, street | all mod factions | no squad carries one of the four patrol packages |
  | rumors | all mod factions | no squad carries a trade-role package |
  | aftermath, arrival, bars | follow the synergy revenge bosses | Skull Collectors and Final Enforcers have one; other mod factions need a boss in synergy first |
  | road_hunters | mod hunter squads of Dark Hive and Rusty Raiders | neither has a road package (the Rusty one sits in bars); the two listed squads act on any bounty |
  | roads.masters | Desert Divers, Guild of Surgeons, Skeleton Sultans, Greenskins traders | no alive state of a faction boss in the data; the Holy Nation, Shek, Flotsam and Mongrel mod caravans already carry one, Deadcat and Tech Hunters ones have no named boss |
  | roads.holds | The Apothecary, Leviathons Watch, Airnagard, Noatun, Gork's Throne and other mod places | no town-roaming travel squad of their own faction |
  | slavery, frontline | mod content | no mod slave caravan or second war found for these rows |
  | prices | cultures Levi, Fluorite, skeletons, Human Skins | production of these lands not established; Desert Divers use `empire lawless`, already priced |
  | limb benches | limb and robotics mods | no living row owns benches or research |

- Wave 4b (01.12, fixed sids 829200-829399, no world state, no script, no new engine call):
  - `rumors.papers` (T4, lore-events 7): three plain monologues on the trade packages say where a lore series lies, only where the
    item series is in the special items of a template the data places (Maril's Diary in Mongrel HQ, Ludin's Report in the Hub hideout,
    Captive's Journal in the Cannibal grand wizard of Cannibal Capital); an entry whose item or carrier is missing is skipped
    (`liv_rumors_papers_skip`). Sids 829200 + 2n. Counter `liv_rumors_papers_dialogues` (3).
  - `beasts` (K7, lore-events 10): a vanilla arrival dialog of the biome group Vain, spoken by the player's own people, from the book
    Legend of the Foulhound (area of Vain) and the Foulhound Pack homeless spawn of Vain. The other beast books do not match a spawn
    in the data (Mist Ghoul, Forsaken Howler, Grievewraith, Headless Ancient: reasons in the rules `_doc`) and are not built.
    Sids 829300 + 2n. Counters `liv_beasts_dialogues`, `liv_beasts_biome_links` (1 each), `liv_beasts_skip_no_match`.
  - Closed with no code: L15 (the dialogue action enum 0-59 holds no give-item or map action, so a lead can only be spoken text;
    vanilla barmen already answer rumour and ancient-book questions, the Adventurers Guild and the Books+ bounty notice talkers
    already sell a hunt for money, Talkative Kenshi lines already name places). N11 (faction-level `AI Goals` is set on one vanilla
    faction, Nameless, "Protect allies"; characters and races already carry the tasks, 27 and 128 records; no data shows a faction
    habit the engine does not already run, and the effect of a new faction goal is unproven); the thin dialogue effects (rare
    actions of engine-capabilities B6) stay unbuilt without a probe.

## State and switches
- One enabled flag per row (`road_hunters`, `street` have their own). Records keep sids (registry key prefix `liv:`); survivors records 710803-710818 rewritten in place.

## Known defects and their root cause
- Terminator armour among returners reached other factions' bars (19.11): guard_bars in verify_all fails the build on RELIC, power armour or a forbidden race
  in a KMM squad of another faction's bar (996e688). Since T-006 step 3 the gear of bar squads is checked by the gear map
  (tools/gear_map.py place caps); guard_bars keeps the race and returner checks.
- `heals strangers` effect is unconfirmed in game (ARCH.md "?").

## Signs in save/log
- Wave 4b: a barman line about old diary pages, Hub reports or captives' journals; on entering Vain one of the squad speaks of foulhounds (arrival dialog 829300); build counters above.
- A patrol leader checking a passer-by in a town (chance 5 percent, one week repeat), arrest of a bountied target after an "I know that face" line (agrees with bounty entries in the save); survivor squads in bars after a boss dies; a stranger healed by a faction member (deeds.log FIRST_AID between factions); a hostile reaction line.

## Duplicates
- Runtime Rumors (planned) and Bridge overlap rows `rumors` and `bridge`: data states are the owner, runtime only answers reserved states.

- `prices` flat places (E13, 02.12): three more cultures with no prices of their own get a short gradient: Cult (farming villages of the Preacher
  Cult and Brink Cultists, 7 TOWN records: cheap grain and greens, dear iron), Machinist (cheap parts, dear food), ashland (the Sniper and Barrier
  Tower outposts of Ancient Ruins: food dearer). Trade Ninjas, Mongrel and Resort Island stay as they are (no data on what they make). Counters
  `liv_prices_items` 40, `liv_prices_cultures` 9 on the merged data. Passive sign: those cultures hold `trade prices` in a save.
- `ko_eat` (K6(b), 02.12; test test_wardens.py; counters `liv_ko_eat_{packages,squads,missing}`): the vanilla task EAT_A_RANDOM_KO_BODY (43893,
  enum 233, no vanilla user) is added in place to the package 96239 "wolf patrol aggressive day (no smell)" (3 squads: Wolf, Bloodhound,
  Striped Hound swarms): leader weight 60 under corpses 80 and attack 90, squad weight 0. No new record. The player's downed squad counts as a body.
  Unproven: that the engine runs the task as named. Passive sign: the package holds the task in a save; wolves beside a downed squad's loss.
- L13 guild cover (02.12): closed as vanilla. Shinobi rank already turns the territorial bully off (dialogue 9851, `DC_FACTION_RANK < 1`); the
  UC racists attack by race, not by rank, so a rank pass for them would be invented lore. Ransom still waits for a probe sign.
