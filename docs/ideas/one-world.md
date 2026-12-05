> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# One world from all stories: map, frame, links (lead designer, read-only, 04.12)

Method: world_ref (regions, factions), lore_read, the merged world read through gear_reach.build_ctx (records and texts),
data/catalog.json, rules/streams/behavior.json (world_relations), rules/culture.json, rules/lore/*.json, docs/final.md
(Vision, F6), docs/ideas/start-content.md. All counts below were read in this run unless tagged [doc] (taken from a doc, not
re-read) or [?] (needs the lore check). Compass directions are not used: only distances and region names.

## 0. The finding that shapes F6
1. The merged mods almost never name each other. Scan of every dialogue and item text of the non-vanilla records for the
   names of other mods' unique characters: the only real cross-mod names are Bandit Variety -> Marrow Lord (Kaizo unique),
   Rusty Raiders -> Cloud (Bounties Galore name), Dadao -> Xai-Xi, Old Ironsides -> Deimos, RecruitPrisoners -> Stobe's Chosen
   (Rusty Raiders). Most are same-author pairs. So the stories are not woven by their own text.
2. The weave that exists is ours: rules/streams/behavior.json world_relations. One archetype matrix (state, religion, trader,
   bandit, savage, cannibal, robot, monster, imperium, chaos, xeno, underworld) is written both ways between vanilla and mod
   factions, plus pair exceptions; rules/culture.json adds per-faction cases (Necrons = robot kin of Skeletons +20, Rogue
   Constructs robot kin +30 and revenge on their creators, Greenskins +30 with Slave Traders). That is why Cyber Punks, Poachers,
   Desert Divers, White Direwolves, Adventurers Guild, Levi Ronin, Cyborgs, Dark Hive all list the same six enemies
   (Daemons, Flayer Cult, Lost Chaos Space Marines, Midnight Lord, Rogue Constructs, World Devourers). Any new link below is a
   row in that matrix, in culture.json, or a list entry (residents, bar, roaming, vendor, voices). No new module.
3. The weave by place is real and large: in the region data, Oni, Dark Hive, Bounties Galore, Surgeons, Sultans, Waste Fiends,
   Bandit Variety, Skull Collectors and Desert Divers share roaming lists in 9-23 regions each.

## 1. Map of stories (own data in two lines; touches; alone)
Chronology note: no line names a date of a fall (LORE.md "Voices"); "Second Empire" is used as the mods use it.

Spine A, the machines and the old fall (most connected):
- Second Empire / Old Machines / Skeleton Legion / Ancient Ruins (vanilla chain). Old Machines + Second Empire + Skeleton
  Legion + Final Enforcers + Crystal Horde + Soulbodies + Mech Life + Buckets of Rust + The Black Butcher are allies (+ Ancient
  Ruins is enemy of Old Machines, Second Empire, Second Empire Exile, Skeleton Legion). A civil war of the old world already.
  Ashlands region: Old Machines 63 %, Skeleton Legion 29 %, six Ashland Domes, Cat-Lon's Exile. Touches: all below.
- Rebirth (rebirth.mod, vanilla chain): CPU items of the Second Empire (Head of Agriculture, Rhinobot, General Jang, General
  Hat-12, Cat-Lon x2). Touches Titans, Bounties Galore, Endgame Building (below).
- Bounties Galore: boards and bounty uniques; Sovereign (a skeleton bounty hunter under the Second Empire) and Grim (high judge
  of the Second Empire, item CPU of Grim, "could no longer tell the difference"); Baron Samedi, Cult of Goblin, Drug Peddlers,
  Slaves' Martyrs, Sysus Bandits, Witches. Touches: Second Empire (items), Leviathan Ronin (Survivors of Baron Samedi in the
  Hilt bar [?: our bar rows]), Rusty Raiders (map item names Cloud). Alone: Witches, Sysus Bandits (1 town each).
- Rusty Raiders: skeleton rebels, "our rebellion against the Second Empire", capital Rust HQ; allies Dust Bandits (+60 matrix
  exception) and Skeletons; enemies include Second Empire, Skeleton Legion, Red Hive, Southern Hive, Tech Hunters, Anti-Slavers;
  CPU items of Tinfist, Quin, Armour King, Elder, Iyo, Spider Foreman, Thrallmaster, Rust; faction Stobe's Chosen (no relations).
  Touches: Rust HQ bar rows "Survivors of Iron Warrior - Collector" (a Lost Chaos marine) and "Survivors of Sand Ninja Oni"
  [?: bar rows come from our living/traces stream]. Roams The Black Desert, The Iron Trail, Deadlands.
- Leviathan Ronin (+ Reloaded): Levi Ronin (Hilt), Cult of Fluorite, Final Enforcers (Airnagard: outcast Second Empire
  Enforcers, "we claimed it, we did not build it"); Eisarn, a Second Empire smith. Touches Second Empire by faction (Enforcers
  allied to Second Empire, Old Machines, Skeleton Legion), Dark Hive and Desert Divers in the Leviathan Coast roaming list.
- Titans of the Old Empire: weapons "Craft of Ancient Ruins ... feared by the enemies of The Empire"; CPU of Hydraulic Titan.
  Touches Ancient Ruins and Second Empire by item culture.
- Endgame Building / Gaussbow / Craftable Ancient Tech: CPU of the Head of Technology ("remained loyal as the Second Empire
  began to fall"), Gaussbow = Spring Bat body + Second Empire magnets, research AI Cores. Touches Rebirth CPUs.
- Soulbody + Crystal City: The Crater (Crystal Horde 30 %), crystal hives; allied to Old Machines, Second Empire, Fogmen,
  Gutters, Canhead Exiles, Shrieking Bandits. Touches Gutters/Fogmen/cannibals by alliance; Books+ "Tech Hunter's Notes: Crater".
- KillerRobot: Rogue Constructs, Subject Foundry Ruins (Forbidden Isle), Lab Captives, Wolf Guard; culture.json: revenge on UC
  lab creators, kin of Old Machines. Touches Old Machines (spawns 18 % + 18 %), Tech Hunter Deep Expedition.
- Mech-Leviathan, Rust Bucket, Side Quest (Black Butcher), HTDEnforcers (stub Old Machines), Iron/Wheel/Thrasher machine beasts:
  allied to Old Machines / Ancient Ruins. They hang on the spine; each is one or two squads.

Spine B, worlds that came from outside (the Warhammer layer):
- TEXT TEXTURE (40k chapters and Chaos): Astartes survivors, Death Watch, Grey Knight, Imperial Expedition Remnants, Lost Chaos
  Space Marines, Midnight Lord, World Devourers (World Eaters), Flayer Cult, Research Institute Remnants (Backpack), Sharktooth
  Brotherhood. Own words: "lost contact with the fleet", "disappeared 22 Terra hours ago in the warp rift where he landed",
  "if it weren't for that warp storm, there would have been five of you", "a Midnight Lord veteran who returned from the
  Warp". Items: Third Squad Records 00/01/02, Anonymous Records, Guild Records...?, Midnight Lord Pharmacist's Research
  Records, Ken's Notebook, Paladin's Diary, Hidden Records: in the catalog none is worn or sold by anyone (sold_by empty).
  Touches: Khorne's corrupted cannibalistic lair towns (TEXT TEXTURE towns) sit in Fog Islands (w100, beside The Eternal
  Laboratory) and The Iron Trail (w30, at Dark Hive's Strange Place); Rust HQ bar; relics stream. Chapters themselves are placed
  by our relics stream (KMM_Relics factions Ultramarines, Space Wolves, Dark Angels, Black Templars).
- ChaosDaemonsStandalone: Daemons (allies Flayer Cult, Lost Chaos, Midnight Lord, World Devourers; enemy of almost everyone),
  roams Raptor Island 17 %, Howler Maze 3 %; start "The Demon Keeper: a traveler from distant lands, no one knows what brought
  him here". Touches TEXT TEXTURE chaos bloc by alliance only.
- 40K Necrons: Sora Dynasty, Tomb of the Dead (3 residents), phase weapons ("dimensional penetration"); culture.json: kin of
  Skeletons, sworn enemy of Imperium and faith, Tech Hunters are "grave robbers" -60; campaign KMM hunt. Alone in text.
- OrcRaceReview: Greenskins, Gork's Throne 3.7 km from Busted Wall (Holy Nation capital); dialogue "Greenskin Gatecrashers /
  Arrival", campaign "Da Gatecrashers Are Here!"; culture.json: orcs ally Slave Traders. Touches Holy Nation, Slave Traders.
- Metro: weapons (15 in vendor lists [doc]), faction Tunnel Rangers (ally Anti-Slavers, no members); the character Tunnel Rat
  is a member of the squad 锡拳总部 (Tinfist's HQ) at Spring. Touches Anti-Slavers by faction and by squad.
- Dark Hive + Radiant Ancient Hive + Hive Cybernetics + Hiver Expansion + Hive Princesses: Dark Hive (Strange Place; enemies
  Southern Hive, Holy Nation), Red Hive (ally Guild of Surgeons), Cyborgs (The Eternal Laboratory; allies Machinists, Skeletons,
  Tech Hunters), Red Remnants (Black Scratch, [doc]), "Hive Princess Exile Squad" (bar of Spring, leader Hive Princess Exile).
  Touches Surgeons, Tech Hunters, Anti-Slavers (bar), Chaos (enemy).

Spine C, the cannibal and beast side:
- Reactive World: 16 cannibal clans (Cannibal Remnants vs Blind Eyed Kin, Blood Reavers, Bone Eater, Meat Lord's Horde ...), 305
  towns of state variants. Kaizo: Marrow Lord (cannibal boss), Catun Council, Clownsteaders, Holy Nation postwar, 172 towns, 306
  squads. Bandit Variety: Dust Lords/Raiders/Reapers, Blood Butcher, Charred Skull, Gnawed Bone tribes, Iron Company, Ronin clans;
  its text names the Marrow Lord. Skull Collectors (Stobe's Garden/The Outlands). HungerWars: three camps, Starving Bandits.
  Touches: matrix "cannibal" archetype joins them with Cannibals, Hollow Feast, Skull Collectors; Khorne lairs join Canhead Exiles.
- Fauna (Symbiosis + TIHYD + Waste Fiends + Hapless + Mist Ghouls + Lovely Gutter + Great Direwolf + dogs): relations among
  beasts only (Symbiosis table). Hooks to people: Mist Creatures ally Fogmen and Tyrants; Great Direwolf's White Wolf's Respite
  4.1 km from Gork's Throne; Cloak Peddlers ally Gutters.

Spine D, towns and trades (people mods): Guild of Surgeons, Adventurers Guild, Resort Island, Desert Divers, Poachers, Gunsmiths
(Shoddy Firearm), Sultans (Sailback), Cyber Punks (Towns Expansion), Shem, Band of Exiles, Strangers and Freaks, Companion Quest
Morse, Motoko, ChildrenOfKenshi (Orphans ally Anti-Slavers, Drifters, Flotsam, Tech Hunters). Most carry a trade or a recruit, few a story.

## 2. The frame: data lines that already say "it came from outside"
- Ours (tracked, lore-checked): Crumblejon (Tech Hunters) "old things, new things, things that came from nowhere at all";
  "Relics are like old-world finds, except there is no old world behind them"; Finch "it came from beyond the world. I log it
  and walk away"; Bugmaster "Whatever fell out of the sky is not of this world. The spiders feel it in the ground"; Seto "It comes
  from nowhere and goes to nowhere"; Phoenix, Seta, Protector of the Flame: strangers in alien steel, "a sign that the faith will be
  tested"; Mukai "Strange metal comes and goes. The mountain is still here"; Grey Knight Shield Terminator "chaos has found a home
  here" (rules/lore/diplo_lore.json, faction_voices.json).
- The mods' own: warp rift and warp storm (TEXT TEXTURE: Garan Crowe, drop pod, "lost contact with the fleet"); Greenskin
  Gatecrashers Arrival; Demon Keeper "a traveler from distant lands"; Band of Exiles lines about "the Gateway" reached by killing
  the Bugmaster (lore check 04.12: the afterlife of Shek and the Band of Exiles, not a portal to outside); Mysterious Wanderer "what lies beyond those ash clouds in
  the southeast ... ancient machines that have never stopped marching"; Brotherhood of Flesh start "Corrupted by the ashes from the
  southeast"; Necron "dimensional" phase weapons; Lore Starts "The world has ended" (Second Empire soldier, rebellion).
- Dark-Tower-like hooks present: (1) Ashlands: domes, ash, Old Machines 63 %, the Hell armour sets "for Ashlands"; (2) Bugmaster
  and the Gateway (an afterlife, not a portal); (3) Sonorous Dark: Skinhouse HQ, Tomb of the Dead, Barrier Tower, weather records "sonorous dark" with
  Twister-of-fire, lightning rain and Red Rain [?: biome binding by name only]; (4) Soul World crater; (5) Forbidden Isle labs; (6) the
  Second Empire fall itself; (7) Okran as the Holy Nation's word for the outside ("beyond Okran's reach").
- Weather exists as data: Dangerous Hazards (sandstorms, lightning, gas), Twisters of Fire, Ghastly Deadlands (gasraincustom:
  6 characters, 2 squads), Death In The Deadlands patch, Mood Weather (Arm of Okran mist), Crystal City fog. Retracts my earlier
  line that weather has only a vanilla and atmosphere layer.

## 3. Concrete links (lore check 04.12; each on an existing lever)
L1 Spring is already the first knot. Spring squad (leader Tinfist; members Grey, Tunnel Rat [Metro], Anti-Slaver Jonin HQ), faction
   Tunnel Rangers allied to Anti-Slavers, bar row Hive Princess Exile Squad, Shop Crossbow Adv. Lever: faction_voices named entries
   for Tinfist and Tunnel Rat (text only), F1 relic set on Tinfist's CHARACTER. OK as in data.
L2 CPU as the story coin. 17 CPU items of 6 mods share one shape. Checked: the CPUs are death drops of named uniques; there is no
   vendor link to Rusty Raiders. Lever: none beyond the drops (vendor lists not changed).
L3 Dropped: the three brothers and their legions match by name only.
L4 Warp-rift papers (Third Squad Records, Anonymous Records, Guild Records, Hidden Records, Ken's Notebook) are carried by Eckhart,
   Gerold Vane, Iron Warrior Collector, Midnight Lord Karl and Zoran, Apothecary Dacher and vendors. Death Korps Remnant and Imperial
   Relic Detachment do not carry them (claim dropped). Lever: none to add.
L5 Sonorous Dark as one place: Skinhouse (Sonorous Dark I) is 7.0 km from the Tomb of the Dead. No Skin Bandits - Sora Dynasty row in
   data and no carrier of Savant's Notes found (claim dropped); the distance stays a note.
L6 Second Empire as one war: Rusty Raiders hold Second Empire -100 and Skeleton Legion -100 in their own record; Final Enforcers
   hold Second Empire +100 and Skeleton Legion +100, and Rusty Raiders and Final Enforcers -60 both ways. Lever (done): the mirror
   Second Empire / Skeleton Legion -> Final Enforcers +100 in behavior.json world_relations.one_world (they answered none).
L7 Machines in Ashlands: hydraulic titan (Second Empire, Patrol) already stands in the Ashlands homeless spawns, Skeleton Massive in
   Floodlands, Iron Valleys and Obedience. No Titan roams in Ashlands beyond that; Old Machines and Skeleton Legion do. Nothing to add.
L8 Deadlands as the raider road: Rusty Raiders, Mech Life, Mech-Leviathans, Old Machines, Inquisition Purge, Tech Hunter Deep
   Expedition share the Deadlands list; Ghastly Deadlands adds gas rain. OK as in data, nothing to add.
L9 Hive exiles gather at Spring: Hive Princess Exile (Spring bar), Red Remnants, Queen Fayane prisoner at Tengu's Vault; Dark Hive
   enemy of Southern Hive and Holy Nation. OK as in data.
L10 Cannibals and Chaos: Khorne lairs (TEXT TEXTURE) in Fog Islands and The Iron Trail; the matrix row cannibal|chaos exists.
L11 Gatecrash day: "Da Gatecrashers Are Here!" is the mod's own arrival campaign, a territorial campaign; a Greenskin warband already
   roams Bonefields (weight 2 of 288); orcs are partners of Slave Traders. OK as in data.
L12 Stobe: Rusty Raiders' faction Stobe's Chosen has no towns, no squads, no allies and no enemies in data: nothing to link.

## 4. Stand-alone factions with no ally and no enemy (F6 batch 1, 04.12)
Done (rules/culture.json group one_world, switch behavior.json world_relations.one_world.enabled): Empire, Inaba, Nagata, Sanda and
Yoshinaga Ronin (Bandit Variety; five Empire Ronin squads) take the bandit archetype, so the matrix writes their relations to states,
traders and the rest (not-real faction, default 0, no relations before). Final Enforcers mirror, see L6.
Left, with the reason (no kind in data, or the matrix skips the kind by design):
- Beasts: Domesticated Crabs, Boneyard Wolves, Moss Crabs, Waste Fiends, Clawbeasts, Crop Lice, Ogres, Behemoth Remnants, Motoko
  factions (fundamental type 0 or monster): the matrix skips animals and monsters on purpose (behavior.json skip_archetypes,
  type 0); they keep the engine's default.
- Flags with no squad or town: Chakkari, Cloud House, Major Nails, Stobe's Chosen, Old Subjects Stirring, Pirate Boss captured,
  Empty Land, trig1-3, Children of Kenshi states: no kind in data.
- Wanderers of the Waste (Genzee): one squad (Cringe, vendors), no kind in data.
- Floodlands Skeletons already has the robot archetype and takes part in the matrix.

## 5. Roaming squads in no regional list (audit 04.12, nothing added)
The claim did not hold. Titans stand in biome lists (hydraulic titan, Skeleton Massive); Band of Exiles squads are bar squads of towns;
Cyber Punks squads are shop, caravan and building residents of Flats Lagoon and World's Ruin (their caravan has a bar row); Cyborgs
have no squad of their own in data; Great Direwolf and Metro squads are start or bar squads. The Hiver Expansion patrol squads
(Yanshi, Quians, Jaichongs, Tsep, Yama, Tobu, Stias, West Revenge) are the strike squads of their own campaigns (rescue, revenge,
attack): homeless spawns would double them, so they stay with the campaigns. Reactive World is a late layer outside the streams' view.
No file with biome spawns was touched (relics.json spawn_ref_weights stays with its worker).
