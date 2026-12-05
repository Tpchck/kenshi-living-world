# Kenshi: the map of the game (vanilla, descriptive)
The entry page of docs/vanilla/. How the game works and is played; no evaluation, no proposals. Numbers come from player
sources; what was checked against the game data, and with what result, is in check/. Detail: ref/ (one file per topic) and the first-pass notes here.

## 1. Premise and world
- No main quest, levels, classes or victory screen; the player is a nobody and sets their own goals. NPCs follow the same
  growth, injury and hunger rules as the player; the world does not scale to the player.
- A map about 29.5 km square on a moon; day 18 h (05:00-23:00), night 6 h; a day is about 44 real minutes at 1x speed.
- History: First Empire, then the Second Empire of the skeleton Cat-Lon, then the wasteland; told only through ruins,
  books, dialogue and terrain.
- Three large powers (Holy Nation: Okran faith, racial and gender oppression; United Cities: nobles, guilds, slavery;
  Shek Kingdom: warrior honour) and many small groups (tech hunters, ninjas, cannibals, bandits, skeletons, hives).

## 2. The engine of a run: use makes skill
- 30-odd skills, each grows only by doing it. Gain shrinks as the level rises ((1 - level/101)^2); a stronger opponent
  gives up to about 6x. Race sets learning speeds.
- Consequence for play: weak or poor gear, penalties and heavy loads train faster; being hit trains Toughness; losing a
  fight is a normal source of growth.

## 3. Fighting
- Higher attack takes the initiative more often (about 67% at +10, 92% at +100). Block chance 70% at equal skill, clamped
  5-95%, about 91% at +20 defence.
- Armour works per covered part: cut and blunt resisted in percentages, harpoons by flat points. Heavy armour costs attack
  speed, running and stealth.
- Orders shape a fight: block, passive, taunt, hold, chase, ranged; pause is the player's main tool.
- One exchange: the attacked side decides whether it can be struck at; block or dodge; only then armour, toughness, part.
  A blocked blow does nothing. Weapon users block, only the unarmed dodge; a staggered fighter cannot parry.
- Usually one humanoid strikes a target at a time (a few large beasts two or three); crowds win by staggering and by
  hits gathering on one part. Being attacked by many also gives more experience (counted up to five).
- Toughness scales damage taken from about 1.65x (0) to 0.35x (100) and the stagger threshold.
- Melee weapons are six skill classes with their own counters (katanas humans, hackers armour and robots, blunt
  captures, polearms beasts, heavy per-blow damage), crossbows and unarmed apart; quality grades change damage up to
  about fivefold (formula not in data). Piercing is stopped by
  flat armour points; blunt is left as temporary stun and does no lasting injury.
- Every melee blow marks the attacker as an enemy of that squad for about 7 hours; a crime needs a landed hit.

## 4. After the blows: the survival chain
- Vitals (head, chest, stomach) at zero: unconscious. Death: a vital below minus its maximum, blood loss, wound
  degeneration, starvation. Limbs far below zero are lost (a game setting; the option text says below -100,
  guides say minus the part's maximum).
- Cuts bleed and do not heal without first aid; blunt damage recovers by itself. Wounds worse than 20% of a part keep
  worsening; a bed stops it. Beds heal 8x, camp beds 4x.
- Unconscious is usually not death. What matters is who finds you: bandits rob and leave; police jail; slavers enslave;
  cannibals carry off to eat; animals eat; skin bandits take to the machine; allies (a second person) bandage.
- Playing dead and a passive "hidden medic" are the standard recoveries.
- Limbs are replaced by bought or crafted prosthetics; skeletons are repaired with kits and repair beds, do not eat.

## 5. Hunger
- 300 maximum (internal 3.0); about 60 h per 100 points at default settings. Eats automatically below about 250; below 200
  stats fall; below 100 fainting (these thresholds are not in data); zero kills. Rest lowers use, loads raise it. Race: Greenlander 1, Scorchlander 0.9, Shek
  1.25, Hive 0.5, Skeleton 0.

## 6. Money and goods
- Sources: ore mining, scavenging after others' fights, bounties, trade between towns (price differences by trade culture,
  contraband highest), theft and fencing, farming and crafting, ruin loot.
- Selling: trade goods full price, loot and stolen goods about half, used gear about a quarter; traders carry limited cash.
- Sinks: food, medical kits, recruits, gear, buildings, blueprints and research artefacts, limbs, mercenaries, taxes,
  memberships, bail.

## 7. People: the squad
- Recruits from bars (priced or free unique characters), slaves bought or freed, animals; mercenaries are hired for a time.
- A second member is the first real safety. Jobs (shift-click, ordered list) automate mining, farming, hauling, crafting,
  medicine and rescue.

## 8. Law, crime and captivity
- A crime counts when an enforcer sees it; bounties expire with time (large ones never). Disguise by full faction uniform.
- Prison: wait, bail, or pick the cage. Slavery: shackles, forced work, feeding at starvation level; escape by picking and
  leaving; "escaped" and "former slave" stages; the player can also sell captives.
- Crime and hostility are separate: attacking costs relations even without a witness.

## 9. Factions and the changing world
- Relations from -100 to +100; hostile at -30 or below, ally at +50 (sources; some data use other thresholds). Some groups
  attack even neutrals.
- Killing or jailing named leaders switches world states: towns change owner or are ruined, patrols and spawns change,
  some raids stop, new goods vanish. States load with the zone; generally one way.
- A town picks the version with the most conditions met when its zone loads. Releasing a captured leader rolls most
  effects back; "prosperous" is only relative; some factions can be wiped out, most leave remnants and strongholds.
- Going after a secondary leader while the main ones live brings escalating attack squads. A bought house in a town
  that changes version may be lost (sources disagree).

## 10. Base
- Buy a town house or build an outpost. Research bench, books and artefacts, six tech levels in eight branches.
- Needs land with ore, stone, water, fertility; power; walls, gates, turrets; farms and kitchens.
- Outposts draw raids, tribute demands and tax visits (by region and faction).

## 11. The land
- Regions differ by owners, creatures, weather (acid rain, poison gas, dust), fertility and ore. Ruins hold artefacts and
  blueprints behind locks and guards. Race and relations decide which regions are open.

## 12. The course of a run, as players describe it
survive near a guarded town -> first cats (mining, scavenging) -> food, backpack, a second person -> train, mostly by
losing and with guards' help -> house, research -> more recruits, jobs, trade or theft -> expeditions to ruins -> own
settlement and defence -> factions, bosses, world states -> self-set goals (relics, recruits, conquest of leaders).

## 13. How the parts feed each other
- cats <- ore, loot, bounty, trade, theft, goods; cats -> food, recruits, gear, buildings, limbs, artefacts, tribute.
- food -> healing, travel range, squad size. recruits -> labour, carriers, medics, fighters, food drain.
- fights -> wounds -> medicine, beds, time; fights -> toughness, weapon skills, loot, lost limbs.
- carrying -> strength; running -> athletics -> escape and trade. stealth, locks -> gear, escape, ruins; crime -> bounty.
- artefacts <- expeditions, trade; research -> walls, farms, crafting -> gear -> harder expeditions.
- base -> food, goods, training; base -> raids and taxes. race, relations -> where one may go, who attacks, who serves.
- leaders removed -> world states -> towns, patrols, goods, raids.

## 14. How the world acts on its own (what the sources describe)
- Squads patrol, escort lone travellers, collect tolls and food, hunt escaped slaves and bounty targets, raid towns and
  bases by faction rules (distance, relations, living leaders), pick up and carry off the fallen, bandage their own, and
  fight each other where relations are hostile. Details and open gaps: ref/npc-behaviour.md, ref/factions-world.md.
- Beasts keep to biomes and hours (night hunters, nests that refill and send patrols).
- Towns change only through named characters (world states); factions rarely vanish, they leave remnants and strongholds.

## 15. What players say about the whole
- No scripted ending; routes differ by start, race and taste (guards-and-town, thief, slave-start training, skeleton
  economy, settle-and-wander). Self-imposed rules are common. Reported late game: bosses, faction leaders, raids on
  strongholds, self-set goals; players report few milestones there. Detail: ref/play-styles.md.

## Detail files (docs/vanilla/)
- ref/body-combat.md - melee flow, weapons, armour, martial arts, ranged, wounds, medicine, hunger, skills.
- ref/economy-base.md - money, prices, shops, caravans, research, crafting, farming, base, recruitment.
- ref/factions-world.md - relations, diplomats, every large and small faction, world states, raids, law, slavery.
- ref/places-creatures.md - regions, towns, ruins, creatures and nests, races, starts.
- ref/npc-behaviour.md - how NPC groups act; ref/play-styles.md - how people play.
- ref/ai-packages-data.md - the behaviour packages that exist in the vanilla data, who carries them.
- ref/factions-extra.md, ref/regions-extra.md - minor factions and regions not covered above.
- check/ - the same numbers checked against the game data (one file per area), plus our changes set against this map.
- First pass: body-and-survival.md, combat-and-ai.md, world-and-economy.md, progression-and-races.md,
  gameplay-pipeline.md, ingame-instructions.md (the game's own texts), reading-notes.md.

## Sources of this page
The game's tutorial and help texts; kenshi.zone pages; Steam, GOG and Russian guides, forums and blogs listed in the
ref/ files. Not read: the fan wikis on Fandom and reddit (they refuse automated reading). All numbers are claims of those
sources unless a ref/ file tags them [data]; the checks against the vanilla data are in check/. Many formulas run in the
engine and are in no data file.
