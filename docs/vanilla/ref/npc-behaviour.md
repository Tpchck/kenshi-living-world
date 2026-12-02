# How vanilla NPCs behave (descriptive)
Sources: kenshi.zone pages (slug in brackets), the game's own help texts and developer change notes, the first-pass notes. Numbers are leads until
checked in the game files. "Unverified" means the source itself says so or only player reports exist.

## Noticing and reacting
- A crime counts only if an enforcer sees it; unseen, only a short "committing a crime" status appears [bounty-crime].
- Trespass: by day most NPCs ask to leave several times before reporting; at night they do not [bounty-crime].
- Any melee swing at someone, hit or not, makes that squad treat the attacker as an enemy for about 7 hours; the crime
  needs a landed hit [combat]. A non-enforcer fighting an enforcer is always the one charged [bounty-crime].
- A convincing faction uniform (hat and top) makes members treat the wearer as theirs; the impersonated faction and its
  allies see through soonest [bounty-crime].
- Guards asleep can be knocked out and stripped; they do not pick the weapon back up on waking [prison-escape].
- A cage owner who sees lockpicking treats the prisoner as an escaping slave, drags them out and beats them; sneaking,
  running or straying from the master count as suspicious [prison-escape, slavery].
- Shops mostly close at night; private buildings resent visitors [game help].

## Guards, soldiers, police
- Empire patrols: sergeant, 1-3 scouts, 5-8 samurai, 1-4 recruits; gates have better guards; watchtowers keep day and
  night shifts [samurai, guard-outpost].
- Samurai offer a lone traveller an escort along their patrol; a starving squad is asked to show 2,000 cats or is
  arrested; some give food instead [samurai].
- Holy Nation: sentinels guard gates, paladins lead patrols and garrisons; they question outsiders, speak only to human
  men, attack on some answers; paladins and samurai carry first aid and get back up [paladin, samurai].
- Armies of the Holy Nation number twenty or thirty with a few strong fighters in front [paladin].
- Police put arrested characters in cages; in slaving lands they may pass them to slavers [knockout-death, slavery].
- Allies: gate guards stop searching, members give food and medicine, fight beside the player, bandage the downed, ignore
  bounties, and may come when an allied holding is attacked [faction-relations].

## Travellers and hunters
- Tech hunters bandage strangers lying on the road, take no slaves, start neutral [tech-hunters].
- Mercenaries walk routes and camp; hired by the day (about 2,000 per head) to escort or guard; carry first aid
  [mercenary-guild].
- Nomads roam with animals, trade livestock, oppose slavery, do not report escapees [nomads].
- Bounty hunters recognise a United Cities bounty (from 1,000, some at any sum), chase to cage the target [bounty-hunters].
- Manhunters and slave hunters patrol in squads of 5-14 for escaped slaves, aim to knock out, not kill; also take weak
  travellers [manhunters, slavery].
- Slave traders do not attack a neutral player but pick up anyone unconscious nearby; they raid bases near their posts
  [slavery].
- Reavers carry off anyone fallen near their patrols and force captives to serve [reavers].

## Bandits and the starving
- Dust Bandits extort: road toll (500; less provokes them), base fee every two days; their camps send raiding parties
  [dust-bandits].
- Starving bandits ask for food first, attack if refused, take mostly food; large groups attack towns they pass and may
  stay on as occupiers; they are spawned malnourished; feeding them can buy a day of escort [starving-bandits].
- Ordinary bandits take gear and leave, usually without killing; animal companions are often butchered [knockout-death].
- Cannibals, fogmen, starving bandits attack regardless of relations [confusable-mechanics]; cannibals cage and eat,
  fogmen drag away, skin bandits use the peeler [knockout-death]. Cannibals retreat after about 30% losses [first pass].
- Base attackers rout below about 20% strength [first pass].

## In a fight
- Attacked characters decide whether they can be struck at; one humanoid at a time engages a target; others circle
  [combat].
- Downed characters who are still conscious play dead until the enemy leaves; medics with the job get up to help
  [game help, knockout-death].
- Characters with enough toughness get up and fight again by themselves [knockout-death].
- Diplomatic persons are mostly spared by ranged fire; their guards retaliate one at a time in a defensive posture
  [faction-relations].
- No cover system: ranged groups stand and shoot [combat].

## Day and night, animals
- Grouped skimmers sleep buried by day, hunt at night; bonedog packs of several coasts are nocturnal; wolves come at
  night to blood [combat, game help].
- Nests keep a guard that refills and send patrols out [creature-nests].
- Leviathans mostly ignore groups of two or three [game help].

## Character
- Each character carries a personality tag that picks dialogue variants: honourable guards refuse bribes with anger;
  freed slaves stay, leave alone or swear loyalty by personality [personality].
- A character whose template has no personality link still carries one in the save: all 163 such characters found in three
  saves (Ordo Hermeticum, Horus 2, quicksave; matched by unique name against the merged data, none of their factions
  links a personality either) hold a tag of 1, 2, 5, 6, 9, 10 or 14 (counts 31, 17, 30, 24, 38, 21, 2). So the engine rolls
  a personality when none is linked; adding links to unlinked templates would override a roll that already exists, not
  fill a gap (R15 closed, no data change). The roll's weights are not known; only 758 of 2173 templates link one.
  [save, own reading 02.12; GAMESTATE_CHARACTER `personality`]

## After a fight and between factions (search excerpts only, pages not opened)
- The game's AI has goals for finding and rescuing (bandage own, slave or allied members; carry the unconscious to the
  nearest bed), for leaving the bed once healed, and for patrolling by area [wiki AI Goals, excerpt].
- A developer note says a squad stays after a battle and heals itself before moving on [excerpt, unverified]. Players
  report that conscious squad members will not stay in bed while their squad fights [forum, excerpt].
- Rescued strangers often run off; carrying an unconscious stranger can count as kidnapping [forum, excerpt].
- Starving bandits attack towns; townspeople can die over a long game; bandit gangs are hostile to each other; two raids
  on one base can fight each other [forum, trope pages, excerpts].

## Sight, hearing, light (game files and developer notes)
Tags: [cl x.y.z] = the developer change notes shipped in the game folder (changelog.txt, version in the tag); [pot] = the
game's own English text template (locale/en_GB/LC_MESSAGES/main.pot); [excerpt] = a search-engine excerpt of a forum or
wiki page that was not opened (the Steam site refused automated reading); such lines are UNVERIFIED. Both files are written
by the developer and describe intent per version; later notes may change earlier ones.
- Every NPC senses by field of view and line of sight; the first version had sight only, no hearing [cl 0.74.16]. One can
  fight a guard without raising the alarm [cl 0.74.16].
- Hearing came later: a sneaking character is sometimes heard; the chance depends on distance and the sneaker's skill; a
  zero-skill character is "lucky" to cross a shop unnoticed [cl 0.93.21]. Not sneaking makes one easier to hear,
  especially when running behind an NPC [cl 0.98.22]. A fault where a very high stealth stat made NPCs hear you was fixed
  [cl 0.99.4].
- Light rule (0.98.22): an NPC standing in light cannot see a target standing in darkness; an NPC in darkness sees a target
  in light "a mile away"; both in darkness: visible only fairly close [cl 0.98.22]. The game's text: the sun icon of the
  sneak cursor shows the light level, a shaded sun is least visible, "nightfall is prime time for sneaking"; red eye = in
  view of nearby NPCs, blue = out of anyone's line of sight [pot Sneaking]. One wiki excerpt names a yellow eye (in sight
  but not yet seen) [excerpt; DISAGREE with pot, UNVERIFIED].
- Place: harder to see and hear from another building or another floor [cl 0.91.19]. Hearing range is halved when one side
  is indoors and the other is not, halved again if the door is closed; alarm range is halved, again indoors, again with a
  closed door [cl 0.95.7].
- Weather: dust storms strongly cut visibility and hearing range and block tracking by smell; rain cuts them a little;
  goggles help in dust [cl 0.95.7]. Bleeding and corpses give off smell that attracts dangerous animals; wolves hunt by
  smell [cl 0.71.0].
- Gear: chainmail is "a little worse for stealth" [cl 0.98.41]; backpack and armour factors are in body-combat.md. A guide
  excerpt adds carried weight and wounds [excerpt, UNVERIFIED].
- Memory: shop guards go by the last known position when they can neither see nor hear you [cl 0.98.27]; a chase ends when
  the pursuer loses sight [cl 0.93.27; giving up at once was a fault, cl 0.98.52]; a victim of a crime used to "see" the
  criminal afterwards, fixed [cl 0.98.25]. Recognising an escaped slave, like seeing through a disguise, runs on an
  alertness timer [cl 0.74.11]. Knocked-out NPCs no longer spot sneakers [cl 0.70.3].
- Sleepers: NPCs go to bed at night; noise wakes a sleeper; picking a sleeper's pocket alerts them when noticed
  [cl 0.70.0, 0.75.0]; a woken NPC or animal does not at once fall asleep again [cl 0.93.3].
- No source read gives a distance in metres for sight or hearing, or the size of the view cone; the game files hold none in
  readable text. Open.

## Civilians, alarm, guards in town
- Civilians can raise the alarm and call police attention to a crime [cl 0.75.0]. Town guards investigate buildings whose
  doors were left open at night and can recognise intruders [cl 0.93.21]; guards inside buildings and shops quietly follow
  a visitor to keep watch [cl 0.76.6]; gate guards challenge arrivals and recognise intruders and escaping prisoners
  [cl 0.74.0].
- Shopkeepers and their bodyguards do not keep running out to save the town, and town guards do not stray far from town
  while chasing [cl 0.62.0]; patrolling squads were stopped from trespassing [cl 0.95.28].
- Thugs and bandits may harass and rob instead of attacking at once; in town they insult, then ambush outside the gates;
  NPCs follow and chase while they talk and know whether the target is running away [cl 0.70.0]. Town guards that did not
  help or wrongly attacked the player in battles were fixed [cl 0.70.1].
- Fleeing exists: goals named "Running away", "Retreating", "Retreating fast", "Going home", "Self preservation" and
  "Protect allies" [pot, goal names]; an NPC does not try to flee if trapped inside a locked building or closed walls and
  fights instead [cl 0.95.33]. Flee thresholds on kz faction pages: a squad runs when under 30% of its members remain or
  when enemies have five times its number [kz:bloodraiders, kz:outlaw]; run-away ratio 0.3 [kz:grass-pirates,
  unconfirmed]. A "traitorous" personality makes fleeing mid-fight fairly likely [kz:blackshifters, inferred]. No source
  read says that unarmed civilians in general run from a fight, or at what distance.
- Forum reports, UNVERIFIED [excerpt]: bar mercenaries and outlaw-town squatters ignore a brawl or a bandit entry because
  their AI does not trigger on "troublemakers" like ordinary guards; guards come out through the gate in small groups;
  residents "who should be oblivious" run to rescue downed friends; guards and traders sometimes fight each other without a
  visible reason; a city-guard mod author says guards close the gates as soon as they aggro.

## Do guards and soldiers help a downed stranger
- Some passing patrols heal wounded strangers [cl 0.58.0]; patrols of an allied faction heal you [cl 0.59.0]; kindly NPCs
  heal knocked-out neutrals they find [cl 0.74.2]; later they were made "less aggressive about it: they won't bash down
  your gates to heal your enemies" [cl 0.98.5]. Healing or bedding a faction's wounded raises relations [cl 0.26.4].
- Police heal prisoners (fixed twice) and release them [cl 0.98.35, 1.0.9]; cannibals heal captives carried far
  [cl 0.98.34].
- Per group (kz): tech hunters, cannibal hunters (trigger unconfirmed) and trade ninjas bandage strangers; swampers and
  holy-nation outlaws do not [kz:tech-hunters, kz:cannibal-hunters, kz:trade-ninjas, kz:swampers, kz:holy-nation-outlaws].
  Forum: a patrol of samurai heals an injured player, gate guards do nothing; town guards usually heal prisoners when not
  busy [excerpt, UNVERIFIED].
- Goals named "Find and rescue", "Find and put in bed", "Find and rescue leader", "Protect close allies" [pot]; the
  player's rescue job does the same: carries unconscious allies to a bed if one is near [pot, cl 0.28.0].

## How squads, caravans and raids pick where to go
- All NPC squads and patrols persist in the world and wander seamlessly; heavy losses make a faction or town show fewer
  squads [cl 0.58.0]. Lost squads that wandered off the map walk back over a day or two [cl 0.58.3]. Town populations slowly
  regenerate; homeless factions (bandits) do not [cl 0.75.0]. A later forum reply says homeless squads are deleted on
  leaving the loaded area and only town or camp squads are saved [excerpt, UNVERIFIED; dated against cl 0.58.0].
- Wandering squads that arrive in a new town shop and relax at the bar, and prefer to wait for morning before leaving
  [cl 0.95.15]. Bar squads go to the bar, or wander and shop if it is full [excerpt, modder reply, UNVERIFIED]. The goal
  "Wandering trader" walks toward nearby villages and towns [excerpt of a wiki goal list, UNVERIFIED]. Wandering traders
  were stopped from entering no-go zones, for example a hive caravan in Holy Nation land [cl 0.96.14]; trade caravans
  heading for bandit hideouts and starting fights was fixed [cl 0.99.13].
- Slave caravans gather slaves and deliver them to work camps; freelance hunters deliver to the nearest slave shop
  [cl 0.96.13]; Holy Nation has a delivery caravan to Rebirth [cl 0.92.0]; slaver caravans do not take cage slaves from
  towns that are not slavery-friendly [cl 0.99.14].
- Long-range travel: the AI paths over unloaded zones [cl 0.75.0]; the player's long walk follows roads [cl 0.76.6].
- Raids are "AI campaigns": fully dynamic missions launched by NPC factions [cl 0.76.0]. Notes on how they move: target
  selection has distance limits [cl 0.96.14]; a campaign leader waits for the rest of his force before attacking and the
  groups are meant to arrive together [cl 0.98.37, 0.98.56]; campaigns redirect if the target base is empty or gone
  [cl 0.98.32]; they go home if the target town is occupied by bandits [cl 0.98.10], though an occupied town no longer
  deters hostile ones, only non-hostile ones (traders, tax collectors) [cl 0.98.33]; a non-aggressive campaign beaten by a
  third party on the way does not trigger a reprisal on the player [cl 0.96.14]; non-violent food raids leave after
  taking food [cl 0.99.24]. Option sliders set frequency and size of base attacks and campaigns [cl 0.98.25]; a separate
  option sets how often passing bandits try to conquer a town: default Normal, calmer than the earlier High; Bombardment
  has no limit; it can be switched off [cl 0.98.41]. Passing random patrols are likely to attack a base or town
  [cl 0.68.0]; hostile patrols were later made 50% less likely [cl 0.74.1].
- Faction pages (kz) give patrol zones and roaming weights per region (places-creatures.md section 4); these show where a
  kind of squad turns up, not the route taken.

## How a beaten squad recovers
- After a battle some die, some lose limbs, others recover and heal themselves or die later; nobody stays unconscious
  forever [cl 0.61.0]. A downed vital below zero worsens until bandaged (see body-combat.md).
- Wounded characters with nothing else to do go to bed by themselves [cl 0.96.5]; bar NPCs heal themselves when wounded
  [cl 0.99.16]; squad members tell each other: one who needs healing asks the squad to halt the patrol, or asks another to
  heal him [cl 0.21.0]; medics heal vital parts first [cl 0.21.1] and were fixed so they do not run off too far
  [cl 0.96.18]. Acid damage was turned into stun damage to stop endless AI healing attempts [cl 0.95.36].
- Goals named "Getting out of bed", "Going to bed", "Hiding", "Going home" [pot]. Players report that conscious squad
  members do not stay in bed while their squad fights (see above).
- Retreat: "Retreating" and "Retreating fast" exist as goals [pot]; defeated campaign squads kept re-activating and
  retreated too early, both fixed [cl 0.98.0, 0.98.34]; dust bandit raids go home after beating the player [cl 0.62.0].
  Cannibals retreat near 30% losses, base attackers rout near 20% [first pass].
- Not found in any source: how long a beaten squad rests, whether it seeks a particular town or bed, or how its numbers
  refill (only the general town regeneration above).

## Remaining gaps
- Sight and hearing distances in metres, the view cone angle, and how skill scales them.
- Whether unarmed civilians flee a fight in ordinary towns, and at what distance guards are called.
- The rule that picks a destination for a wandering squad or caravan, and the route (roads or straight).
- What a beaten NPC squad does next (rest place, duration, refill).
- Why groups differ in healing strangers beyond the pages listed above.
- Steam guides refused for reading (ids 1186776652, 1576181991, 1433767754, 2570870493, 1432209062, 2588054559; the other
  five were not attempted after the refusal) may hold more.
