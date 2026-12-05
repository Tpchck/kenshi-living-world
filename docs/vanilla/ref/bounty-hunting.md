# Bounty hunting in unmodded Kenshi: observed and described behaviour (descriptive)
What public sources say the game does with bounties: who reacts, where, and what happens next. Game data records are not
read here. Companion notes: factions-world.md sections 6 and 8, npc-behaviour.md.

## Source tags
- [kz:slug] kenshi.zone page (data-oriented wiki). Read in condensed form: short quotes are as returned and were not
  compared with the raw page. Its research notes separate what it ties to game data from what it does not.
- [cl x.y.z] developer change notes shipped with the game (changelog.txt). They give intent and fixes per version;
  a later version may change an earlier note. A "fixed X" note shows that X happened before that version.
- [pot] / [gpot] the game's English text templates (main.pot / gamedata.pot). gamedata.pot holds names, descriptions and
  posters but no spoken dialogue.
- [dev blog] lofigames.com early post: a plan, not proof of shipped behaviour.
- [st:ID, date] Steam discussion thread that was opened. Player report: UNVERIFIED unless said otherwise.
- [excerpt] search-engine summary of a page that was not opened. UNVERIFIED, and weaker than an opened player report.
- [guide:site] third-party written guide. No proof given: UNVERIFIED.
- Not readable or not used: Fandom and reddit (not opened). The Steam site answered "too many requests" on a guide late
  in the work (guide 1745616624), and no Steam page was opened after that. nexusmods (second request), iskmogul,
  namu.wiki and tvtropes refused. A kenshi.wiki page and two guessed kenshi.zone slugs did not exist, modsk.ru did not
  resolve, and a pikabu guide came back with unreadable text.

## 1. Three things that look alike
- Bounty: a number filed under a faction's law after an enforcer sees a crime, or set on some NPCs when they appear
  (section 3). Each is collected only from the posting faction [kz:bounty-crime].
- Bounty Hunters: one faction with its own squads. It posts no bounties and sides with United Cities law
  [kz:bounty-hunters].
- Fights with another cause: factions hostile by relation or hostile regardless of relation, slave catching, raid
  campaigns, crimes witnessed on the spot (section 8). None of these needs a bounty.

## 2. Who reacts to a bounty on the player

### Recognition rules
- Needed bounty by observer: police and enforcers any; ordinary adventurers 1,000; soldiers 2,000-4,000; civilians
  10,000; slaves never [kz:bounty-crime]. The page does not say which named NPC (samurai, paladin, mercenary, gate
  guard) falls in which group.
- Conditions given in its data section: the target's disguise is not valid, the target is not being carried and "you are
  in the player faction"; the observer must not treat the target as an ally [kz:bounty-crime]. The page gives these as a
  rule about recognising the player's characters and says nothing on NPCs recognising NPCs.
- Recognition takes time (perception timer base 5) and runs about twice as fast far off screen, so a short town visit can
  pass unnoticed [kz:bounty-crime].
- The game's stat text lists "Avoiding discovery when you have a bounty" next to sneaking and disguise, helped by
  darkness and special gear, hindered by encumbrance, heavy armour and wounded legs or torso [pot, stats window].
- Disguise: hat plus uniform top (value above 0.6) works; slaves cannot use it; the impersonated faction and its allies
  see through soonest [kz:bounty-crime]. Disguise quality uses unmodified stealth [cl 1.0.52; the game's tutorial also
  names the Stealth stat, pot].
- One player was attacked by Shek while the game said they were "bounty hunting": the cause turned out to be armour that
  partly disguised him as Holy Nation, against which he had a bounty [st:2146469724200879405, Apr 2020].
- Faction scope: bounties belong to factions; a Holy Nation crime does not make one wanted in the Empire or Shek Kingdom
  [cl 0.93.22]. United Cities law also covers Traders Guild, Slave Traders, Tech Hunters and Medical Guild
  [kz:bounty-crime, factions-world.md section 6].
- Allies of the player ignore bounties, but not crimes they witness [kz:faction-relations]. A player says an ally does not
  arrest a character wanted by that same ally [st:3879343828489474597, Sep 2023].

### By group
- Police and town guards: on a downed wanted or arrested character, they cage him in a police cell until the sentence
  ends; in United Cities and Holy Nation towns he may instead be handed to slavers or made a slave [kz:prison-escape,
  kz:knockout-death, kz:slavery]. "Police can put a bounty on your head and arrest you" [cl 0.75.0]. Police stopped
  taking the weapons of arrested characters unless stolen [cl 0.98.26]. A guide says "peacemakers" who recognise the
  bounty knock the character out and capture him, and he may be sold to slavers [guide:setreadygame].
- Shek gate guards at the Great Fortress "arrest lawbreakers on sight" [kz:the-great-fortress].
- Samurai (United Cities army and police): they arrest criminals in cities. The page paraphrases an offer to let a wanted
  character go for a fine ("Pay the fine, peasant, and I'll let you go..."), without a bounty limit. A separate poverty
  check asks a starving traveller for 2,000 cats or jail [kz:samurai]. A player says samurai sometimes let a bounty
  under 1,000 be paid off, while other groups "just jump" the character [st:1694920442950275054]. The interface has a
  "Pay Bounty" dialogue string [pot]; a character in prison can also be bailed out by another one [cl 0.76.0,
  kz:prison-escape].
- Holy Nation: sentinels file a bounty when they witness a crime [kz:holy-nation]. Paladins question outsiders and attack
  on some answers; the paladin page describes no bounty arrest [kz:paladin]. A player names paladins and inquisitors as
  the Holy Nation's enforcers [st:1694920442950275054].
- Shek patrols and scouts are named by the same player as enforcers [st:1694920442950275054].
- Civilians: can raise the alarm and call police to a crime [cl 0.75.0]; they recognise a bounty only from 10,000
  [kz:bounty-crime].
- Bounty Hunters: neutral until the player's United Cities bounty is recognised. Adventurer-type hunters need 1,000 cats;
  Low and Shek hunters (enforcer type) react to any United Cities bounty. They "shout and chase you to the end, aiming to
  knock you down and put you in a cage for the bounty" [kz:bounty-hunters]. Lines are given only roughly: "you are going
  to a cell today", "your bounty is mine", and one claims to be the champion among bounty hunters. Its research notes
  deleted two claims for lack of data support: that caged players are resold to slavers, and that the faction acts on
  crimes it witnesses. The page does not describe the walk to a cell, the payment, or what the hunters do afterwards.
- Players on Bounty Hunters: they pursue United Cities bounties, not Holy Nation ones; they ambushed wanted characters
  near a base but did not act inside it [st:2146469724200879405]. Near Eyesocket they may come up and make a claim in
  dialogue; at a base they hold back because acting there would be a crime; being found is random; attacking Noble
  Hunters in front of them also sets them off [st:1639792569831508022, Jul 2019]. Another player says they "never chase
  me, even when I'm stood next to them" and links this to an unfinished feature [st:1694920442950275054]. Another asked
  why nobody came for a 5,000 bounty while staying in the town of the crime (the post does not show that any hunters were
  in that town) [st:1639792569831508022]. One player ranks bounty hunters and manhunters as the likeliest to spot
  a wanted character, then special guards, guards and everyone else [st:1694920442950275054].
- Elite bounty hunters (United Cities): groups of three that chase wanted criminals; campaign figures 15% a day, 2-9 km
  from the player, at most once in 15 days [kz:united-cities]. An elite hunter force also follows some won raids (after
  Noble's Wrath always; after other forces by chance, a day or more later), and elite hunters lead Eyegore's raids if
  Eyegore is gone [kz:eyegore]. These pages do not state the full start condition of the three-man campaign or a
  bounty threshold for it. They are raid campaigns, not the Bounty Hunters faction. Eyegore's pages say "you can
  neither outrun nor escape him" because of his run speed [kz:eyegore].
- Manhunters and Slave Hunters: described as catchers of escaped slaves who also knock out weak-looking travellers
  [kz:slavery, kz:manhunters]. The manhunters page does not say they respond to a bounty [kz:manhunters]. An excerpt
  groups them with Bounty Hunters as going after criminals [excerpt, thread not identified].
- Mercenary Guild: neutral, posts no bounties; no source read says its squads react to anyone's bounty
  [kz:mercenary-guild].
- Reavers, cannibals, fogmen, bandits: their captures and kills are not described as bounty-related by any source read.
- Places without police (the Hub is named): a bounty of that kind cannot be handed in [st:596276966209916071, Jun 2025].
  A faction's bounties stay after it falls, but "nobody accepts them or hunts them", except where its cages survive
  (moderator and a second player) [st:3187988461095987287, Feb 2022].

## 3. NPCs who carry bounties, and who reacts to them
- Sources of NPC bounties: named wanted characters with posters (gamedata.pot carries many poster texts, each with a
  reward; one says "wanted dead", another "must be delivered alive" [gpot]); random bounties on some roaming units and leaders
  [kz:bounty-crime figures in factions-world.md section 6; st:1742227898988060825]; bounties earned in play, including
  NPCs wanted after fighting guards, for example patrols that were beaten after wandering into a town [st:1812044473321795346,
  Apr 2019; st:596276966209916071]. One player says bounties come from being caught breaking the law, and in the same
  post that NPCs "also directly spawn with random bounties sometimes" [st:597390873150388546, Jan 2025].
- Interface: "This character is wanted by the authorities. Turn them in for a reward." and "This character is not wanted
  by the local faction" [pot].
- Attacking a character with a bounty from the observer's own law is not a crime [kz:bounty-crime, factions-world.md
  section 6]; the developer fixed players being tagged criminal for attacking bounties [cl 0.75.3]. Players report that
  guards still defend a target who is not wanted locally or belongs to their faction, and that results in bars are
  unreliable [st:1741105805758740811, Jan and Sep 2019; st:1726450077675247969].
- NPC hunters taking NPC bounties: no developer note, no opened kenshi.zone page and no opened player thread shows a
  Bounty Hunter (or other) squad capturing a wanted NPC and delivering him. What exists:
  - [dev blog, before bounties shipped] carrying was to let "police ... take prisoners ... and bounty hunters to catch you
    alive": the stated target is the player.
  - [cl 0.76.0] "bounty hunters" arrive as one of the groups that sit together in bars. No later note read describes
    their behaviour.
  - The goal list in the interface text has "Bounty hunting", "Arresting", "Put in prison", "Find and put in cage",
    "Capture Target", "Stalking", "Find and kidnap" [pot]. The names do not show which characters hold them or whom they
    can target.
  - [cl 1.0.4] "Slaves can no longer claim bounties on other slaves in a slave camp." Some bounty claim by characters the
    note calls slaves existed; it does not say whether these were player characters or NPCs.
  - A player guesses that roaming hunter squads go after the small random bounties; offered as a guess
    [st:1742227898988060825, Dec 2018].
  - A search summary of namu.wiki says hunters attack and carry off any wanted being and take it to the faction for the
    reward, and fight a wanted player; the page itself refused reading [excerpt, UNVERIFIED].
- Police and NPC outlaws: a player lures bandits into town so police take them "because bandits being in town is illegal";
  the post does not show that a bounty was involved [st:1812044473321795346]. Police cages in Squin held a Cannibal Grand
  Wizard and the Dust King for over 200 days after the player handed them in, and other cages and poles held hungry and
  dust bandits [st:1776010325122772209, Feb 2019]. The post does not say who caged those bandits.

## 4. Where
- Bounty Hunters: bar squads in Heng, the Great Desert and Stormgap Coast areas; roaming squads in Stobe's Gamble, Stobe's
  Garden and the Great Desert that "patrol along the road"; a camp on Watcher's Rim whose members are after the
  Bugmaster's head (100,000) and treat the player as a rival. Wild squads 1-6, low bar squads 3-5, Shek bar squads 1-2
  [kz:bounty-hunters]. Their presence far from these areas is unexplained there. A player lists Crater, Stobe's Gamble
  and Great Desert [st:2146469724200879405]. Clownsteady's bar can hold them (30%) [kz:clownsteady].
- Police: police stations in towns, with a chief or counter, cells and a chest of confiscated weapons [kz:prison-escape].
  Not every town has one [st:1726450077675247969 and st:540732347425403004, early].
- Away from towns: town guards "do not stray far from town while chasing" [cl 0.62.0]; a later fix concerns a guard who
  captured someone outside the town boundary and kept picking him up and putting him down [cl 1.0.37].
- Player bases: see the two player reports above that Bounty Hunters do not act at a base. Raid campaigns (elite hunters
  and retaliation forces among them) are the described way a force comes to the player [kz:eyegore, kz:united-cities].

## 5. What they say and do
- Say: Bounty Hunter lines only in rough paraphrase (section 2). Camp hunters talk about the Bugmaster without helping
  [kz:bounty-hunters]. Samurai fine offer in paraphrase [kz:samurai]. A character caught in a crime shows "He might end
  up with a bounty on his head if he can't vanish" [pot]. Exact spoken lines are not in the text templates read.
- Knock out and cage: the described end for a wanted player is a knockout followed by a cage [kz:bounty-hunters,
  kz:prison-escape, guide:setreadygame].
- Execute: no source read says police or bounty hunters execute anyone for a bounty. Cannibal killing of captives is a
  different behaviour [kz:knockout-death].
- Sell or enslave: police may pass prisoners to slavers [kz:slavery, kz:prison-escape]; slavery state now survives a police
  arrest so that slaver caravans can collect or the sentence can be waited out [cl 1.0.37]. A player saw slave traders
  break into a United Cities police station, strip and chain prisoners, among them a 10,000 bounty and criminals, while
  the sergeant told them to feed them [st:1776010325122772209]. A player reports handed-in bounties later seen as slaves
  on the way to Rebirth (not followed up) [same thread]. Hunter resale of a caged player: removed by kz for lack of data.
- Care: police heal prisoners and release them (fixes [cl 0.98.35, 1.0.9]); they no longer free prisoners who merely have
  no bounty [cl 0.96.13]. Faults where law officers or slavers re-arrested a released character because they remembered
  him [cl 0.96.14], and Shek guards attacked over an old deed [cl 0.95.41], were fixed.
- Release: bounties under 10,000 wear off; from 10,000 they do not; sentences above 25,000 are for life
  [kz:bounty-crime]. Players report small bounties released and leaders kept; one reports the Shek releasing the Dust
  King within a day [st:1776010325122772209; st:1742227898988060825].

## 6. Carrying captives to police and collecting money
- The player's route is documented by the developer and the game: knock out, carry to a police station, talk to the chief
  or use one of the station cages [cl 0.31.0, 0.58.5; pot "How to do bounties"]. Own cages pay nothing and each character
  pays once [cl 0.32.0, 0.90.7]; releasing a prisoner no longer allows a second claim [cl 0.95.6]. Shek guards were added
  as collectors [cl 0.95.37]. Full pay alive, half dead [kz:bounty-crime; several threads]; one player says alive is
  required except for King Gurgler [st:596276966209916071] while a moderator there says corpses pay half.
- Whether placing a target in a police cage pays: yes in [cl 0.31.0] and several players; "unconfirmed" in
  [kz:bounty-crime]; some players report no payment or a lost bounty [st:596276966209916071]. Relation effect of caging:
  players disagree (loss, or money without relation gain) [st:1741105805758740811; st:3879343828489474597]; kz gives a
  relation cost for caging a faction's member [kz:faction-relations].
- Police and a carried captive: "Police can't steal your bounties anymore when you walk into town" [cl 0.75.2]. Players
  report guards chasing a carrier and taking the captive or weapons [excerpt, st:1606022547922420525], a captive labelled
  "kidnapped" keeping guards hostile [excerpt, st:3954784199555584548], and a police chief who walks out with the guards
  "bounty hunting" while still carrying the character he was handed [excerpt, st:3131667021987368702]. A related report:
  the chief keeps holding the prisoner and puts him down only when bandits near the gate [st:3879343828489474597].
  Fixes for law officers not delivering captives to cages: [cl 0.91.16, 0.99.14, 0.99.24].
- NPC hunters collecting money: no source read describes an NPC receiving a reward.

## 7. Following a target over distance
- No source read describes a squad that looks for a particular wanted character across the map because of his bounty.
- Bounty Hunters: recognition on sight, then chase [kz:bounty-hunters]; being found is called random
  [st:1639792569831508022]; a player's answer is that nobody comes unless someone spots the character
  [st:1694920442950275054].
- General chase rules: a chase ends when the pursuer loses sight [cl 0.93.27; giving up at once was a fault, cl 0.98.52];
  more on sight and memory in npc-behaviour.md. Goals "Stalking" and "Blood tracking" exist [pot]; dust storms block
  tracking by smell [cl 0.95.7]. No source ties either goal to bounty hunters.
- Distance forces that are described: elite bounty hunter and retaliation campaigns (section 2) and raid campaigns in
  general [cl 0.76.0].
- Escaping: the "escaped prisoner" state clears on leaving all town ranges; the bounty stays [kz:bounty-crime, pot].

## 8. Fights between NPCs: described causes
No source read shows a road fight between NPCs whose only cause was a bounty.
- Faction relations: pairs start hostile, and some factions attack regardless of relation [kz:faction-relations].
  A forum explanation: NPC factions cannot repair relations, so accidents and lawbreaking add up to on-sight fights
  [excerpt].
- Slavery: slavers pick up anyone unconscious, which draws in the victim's side and the slavers' allies
  [excerpt; kz:slavery for the pickup]. Anti-slavery factions fight to free allies they see captured; enslaving is a crime
  only in anti-slavery towns; guards act only if anti-slavery and the victim is an ally; other law officers stay out of
  slaver conflicts unless allied [cl 0.99.14].
- Crimes between NPCs: "Neutral military NPCs" lost legal immunity outside a town resident faction [cl 0.99.14]. Players
  report NPCs locked in a closing shop being treated as criminals, and stray hits starting faction fights [excerpts].
- Hunters against guards: an excerpt says hunters attacking criminals counts as a crime for guards, who then fight them
  [excerpt, thread not identified].
- Raids and campaigns by NPC factions, including food raids and town assaults (npc-behaviour.md).
- So an observed "capture on the road" can come from slave catching or ordinary hostility; a sighting alone does not show
  that a bounty caused it. The sources give no rule for telling them apart from outside.

## 9. What players say is missing or wrong (reports and wishes, not facts)
- A wish that a bounty be "placed on your head and bounty hunters start to actively track you down" (lofigames forum,
  swillo, Sep 2019, thread t=15402).
- Hunters do not chase, or nobody comes to claim a bounty [st:1694920442950275054; st:1639792569831508022].
- The Bounty Hunter faction does not accept the player's captives; the poster had expected it to take any bounty. Replies:
  it deals only in United Cities bounties and takes them, never buys [st:3187988461095987287]. Another player: the man
  "from the bounty group" does nothing even with prisoners in the prison [st:597390873150388546].
- Bounty targets are met only by chance; small bounties must be found by clicking each person; hunting is poorly
  explained; posters are information only and set no marker [st:1638661595063206576; st:2561864094358725095;
  st:1812044473321795346; st:596276966209916071].
- Small bounties are rare or not worth it; one player calls hunting a side effect of the game treating NPCs and player
  characters alike [st:597390873150388546; st:1638661595063206576].
- Captives vanish, are freed by others or die before delivery [st:2561864094358725095; st:596276966209916071].
- The opposite complaint: reactions are too knowing ("People wander with bounties written on their face like everyone is
  omniscient"), and slavers and guards join at once [st:1750147465521735229, Jan 2020].
- Wishes for a way to surrender to police and pay or serve instead of fighting [excerpt, st:1696043263502411367 and
  st:1473095965299781894].

## 10. Where sources disagree
- Do Bounty Hunters chase: yes, to a cage [kz:bounty-hunters] and players who were ambushed; never, for another player.
  Neither side states a game version, and kz offers no in-game observation.
- Do they act on witnessed crimes: kz deleted the claim for lack of support; that is absence of support, not a test.
- Who is "police", "enforcer", "adventurer" or "soldier" in the threshold table is not defined, so the table alone does
  not give a samurai's or a gate guard's threshold.
- Paying off: a fine offered by samurai [kz:samurai], a limit of under 1,000 [one player], bail by a second character at
  a sheriff or inquisitor, price unconfirmed [kz:bounty-crime].

## 11. Not established by any source read
- Any NPC hunter, guard or other NPC capturing a wanted NPC because of the bounty, delivering him, or being paid.
- What a Bounty Hunter squad does after downing a wanted player: which cage, whether it carries him to town, whether it
  receives money. kz states the intent (cage, bounty) without these steps.
- Whether recognition works on NPC targets at all (kz words its conditions for the player faction).
- Which characters run the "Bounty hunting" goal, and any search radius, tracking or memory specific to hunters.
- Exact spoken lines of hunters and police.
- Thresholds for samurai, paladins, Shek warriors and mercenaries by name.
- Current-version confirmation of player reports; most are from 2018-2022 and name no game version.
