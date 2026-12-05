# Bounty hunting, arrest and caging in the game data and engine headers (descriptive)

Facts only. Two worlds are read with tools/kmod.py:
- V (vanilla): gamedata.base, Newwworld.mod, Dialogue.mod, rebirth.mod.
- M (merged): V plus the 667 lines of the installed mods.cfg, strict apply, KMM_* files from the installed mods folder (read 28.11).
  Records with a KMM_* suffix are the build's own; KMM_Merged is expanded into its source mods only to name who wrote a field.

Field names and enums come from fcs.def, fcs_enums.def and tools/ref/KenshiLib headers. Nothing here was observed in the engine
except the log in section 8. "Placed" = the squad template is referenced by a biome spawn, town (residents, default resident, bar,
roaming), campaign, faction list, road, building, diplomatic or start record. "Road" = a biome homeless spawn. Counts are templates,
not spawn frequency, include world-state variants, and a template "has" a task when any package of its stack (inherited included)
holds it, although the engine runs one package at a time.

Related: [ai-packages-data.md](ai-packages-data.md), [../check/npc-connections.md](../check/npc-connections.md).

## 1. Tasks (AI_TASK) and task types

Class: U urgent, N non-urgent. The comment text is the one written in fcs_enums.def; only types with a comment show one.

| task type (number) | AI_TASK record (sid) | class | in V / M | note |
|---|---|---|---|---|
| HUNT_BOUNTIES (204) | "Arrest bounties" 12587-gamedata.base | U | V, M | the only vanilla record |
| HUNT_BOUNTIES (204) | unnamed "AI_TASK" 1532972-Guild of Surgeons.mod | U | M | on no package, character or faction |
| ARREST_TARGET (203) | no record | | neither | exists as an engine task type and as dialogue action DA_ARREST_TARGET (29) |
| ARREST_TARGETS_CARRIED_PERSON (205) | no record | | neither | dialogue action 30 |
| FIND_CAGE_AND_PUT_IN_IF_BOUNTY (206) | no record | | neither | engine task type only |
| FIND_CAGE_AND_PUT_IN (112) | "... - urgent" 1531905-rebirth.mod; "... - NON_URGENT" 2620-gamedata.base | U; N | V, M | |
| USE_CAGE (107), PUT_IN_CAGE (108) | no record | | neither | engine task types |
| FIND_CAGE_AND_PUT_DEADGUY_IN (281) | "Put carried dead guys in cages" 97899-rebirth.mod | N | V, M | |
| POLICE_FREE_PRISONERS_WHEN_DONE (211) | "police free prisoners" 12822-gamedata.base | N | V, M | releases served prisoners |
| ATTACK_TROUBLE_MAKERS (34) | "Law enforcer" 959-gamedata.base | U | V, M | |
| FINAL_KIDNAPPER_CAGE_JOB (254) | 2617-gamedata.base, 5282-gamedata.base | U | V, M | kidnap and cage (cannibals, slavers and similar) |
| PICKUP_INTRUDERS_BUILDING (223), PICKUP_INTRUDERS_TOWN (273) | 42897-rebirth.mod, 96452-rebirth.mod | N | V, M | pick up an intruder |
| FIND_AND_RESCUE (105) "pickup wounded buddies" | "Rescue squad" (on "addon- rescue squad", Unofficial Patches); "Find and help" 5025162-SCAR's Better ai for NPCes.mod | | M | carries, not an arrest task |
| GO_TO_SOMEWHERE_FOR_DELIVERING_SLAVES (192), GIVE_ALL_MY_SLAVES_TO (194), ..._IF_ITS_AN_IMPORT_TOWN (218) | slaver delivery records | N | V, M | the only "take a captive to another place" tasks; slaves only |

The engine task-type list has no type for delivering or handing over a bounty prisoner (types with DELIVER in the name:
DELIVER_RESOURCES and GO_TO_SOMEWHERE_FOR_DELIVERING_SLAVES). HUNT_MY_THIEF (179) exists as a type with no AI_TASK record in this list.

## 2. AI packages holding arrest and cage tasks

### 2.1 HUNT_BOUNTIES

All entries have window 0-24 and weight 0. "sq/placed" = templates whose stack includes the package.

| package (sid) | list holding the task V -> M | other cage entry | sq/placed V | sq/placed M |
|---|---|---|---|---|
| addon- law enforcement (18887-rebirth.mod) | Leader -> Leader, Squad, Squad2 (writers in M: Kaizo, NPCs Do Repairing) | cage urgent w50 | 18 / 14 | 58 / 43 |
| Gate guard -no turrets -arrests (5216-gamedata.base) | Squad -> Squad | cage urgent w50 | 10 / 8 | 29 / 25 |
| Gate guard -turrets -arrests (1532830-rebirth.mod) | Squad -> Squad | cage urgent w50 | 1 / 1 | 14 / 9 |
| addon- law enforcement- no freeing prisoners (63473-rebirth.mod) | Leader -> Leader | cage urgent w50 | 1 / 1 | 3 / 3 |
| Shem Gate Guards (5008457-Town of Shem.mod) | - -> Leader, Squad | cage urgent w50 | - | 1 / 1 |
| Smart town guard package (5025160-SCAR's Better ai for NPCes.mod) | - -> Squad, Squad2 | | - | 0 / 0 |

Totals, placed templates with HUNT_BOUNTIES: V 24 (30 templates hold it, placed or not), M 81. Road: 0 in V, 0 in M.

Packages that inherit the law add-on (the ones templates actually list): "guard town - lawful arrests" 51422-rebirth.mod,
"Police Station" 18888-rebirth.mod, "police station patrol" 2724-gamedata.base, "empire police station" 52327-rebirth.mod,
"empire vault prison" 62856-rebirth.mod (the no-freeing variant). Their other parts are town parts: guard shifts, shop, patrol hometown,
stay indoors, "Attack enemies- but don't leave town". Unloaded jobs of all packages whose stack holds HUNT_BOUNTIES are NONE or GOHOME, except
"Shem Guards" (Town of Shem, TRAVEL_TARGET). None of them holds a travel, road patrol or wander task.

Content of "addon- law enforcement" in V (Leader list): Law enforcer, put carried dude in bed (w150), put loot in storage (w125),
investigate alarms (w10), police free prisoners, Arrest bounties, confiscate stolen goods (w90), protect allies, corpse disposal
(w200), medic, attack-but-stay-home, find cage urgent (w50), put dead in cages (w100). In M the same set is on all three lists, with
alarms w30, police free prisoners w120 (leader) / w20, lock cages w15 (squad lists), and repair robot.

M change to both gate-guard arrest packages (Unofficial Patches): they also inherit "addon- rescue squad".

### 2.2 FIND_CAGE_AND_PUT_IN

| | packages holding it | placed templates with it | road templates with it |
|---|---|---|---|
| V | 31 | 146 | 53 |
| M | 53 | 505 | 166 |

Largest holders (V sq -> M sq): hostile occupy town 96451-rebirth.mod (36 -> 159); Cannibals at home 2677-gamedata.base (11 -> 147);
Cannibal patrol map 2674-gamedata.base (9 -> 125, urgent weight 200 on Squad in M); Cannibal Raid Retreat 2663-gamedata.base (8 -> 125);
addon- law enforcement (18 -> 58); addon- wandering slaver base 18916-gamedata.base (16 -> 36); Gate guard arrests (10 -> 29);
fog wander kidnap 42038-rebirth.mod (7 -> 28); Storage Guard 40545-rebirth.mod (9 -> 23); addon- slave catching 5461-gamedata.base (6 -> 17).
Third-party additions with 10 or more templates: "addon- take prisoners (new)" 5004672-Bandit Variety.mod (34, creator Kaizo),
"Cult patrol" 81-Minor Faction Overhaul - Preacher Cult.mod (13). Road holders are cannibal, fogman, slaver, fishman, hive, cult and
occupation packages, plus one template on "Wandering from town to town put away prisoners" 5007294-Faction Caravans.mod; no road
template also holds HUNT_BOUNTIES.

Which cage the task chooses is not stored in data. Headers have finders for an owned free cage, a master's empty cage and an unlocked
cage (section 7).

## 3. Where templates with arrest tasks spawn

All carry one of the packages of section 2.1. Spawn contexts are town residents, faction residents / squads / squad default, and a few bar entries.

V placed (24):
| package family | templates (sid) |
|---|---|
| Gate guard arrests | Empire Gate guard -vault 62857-rebirth.mod; Holy Gate Guards 18881-rebirth.mod, narko 51419-rebirth.mod, small 97858-rebirth.mod; Reaver gate guard 96158-Dialogue.mod; Shek Gate Guards 51289-rebirth.mod; adventurer gate guards 50395-rebirth.mod; south hive gate guards 1533870-__SE world states.mod; anti-slaver Gate Guard 1532829-rebirth.mod (turrets) |
| guard town - lawful arrests | Empire Guard 1126-gamedata.base; Holy Guards 1407-gamedata.base; Shek Barracks 1533075-__world reactions W.mod; Shek Town Guard 11627-Dialogue (10).mod and override 1533316-__world reactions Shek.mod |
| police packages | Mercenary Police 1172-gamedata.base, Small 1176-gamedata.base, Police small 1173-gamedata.base; Shinobi Guards 42057-rebirth.mod; Police Station Tower 1120-gamedata.base, (free) 1533695-__world reactions Slavers.mod, (malnourished) 1533541-__world reactions Slavers.mod; Police Barrack (free) copy 1533764-__world reactios swamp.mod; Inquisitor homestation stay 18886-rebirth.mod; tengus vault 56181-rebirth.mod |

M placed (81): the V set (with more town references, e.g. Shek Gate Guards in 58 town resident lists) plus additions by source:
| source | additions |
|---|---|
| Reactive World | Holy Guards variants (Cullen, Lost, Lycus, Rhamiel Remnant, Tavos, Velio), Holy Hub HQ, Kral's Chosen gate and town guards, Shek Town Guard holy, Flotsam Prison |
| Kaizo / Bandit Variety | Clownsteader gate guards, Deadcat ranger station, Police Station Clownstead, Inquisitor barracks, Shek guard variants, Tech Hunter Gate Guards |
| Guild of Surgeons | Gate Guards, Gate Guards many, Guild Police, Platform Guards |
| Towns Expansion, Exile Camp Expanded | Fort Hohen and Harbor gate guards, Mercenary Police Station 109-Towns Expansion.mod, Shek Small Barracks |
| Leviathan Ronin | Enforcer, Fluorite and Levi gate guards, Levi Police Station Tower |
| others | Rusty Raiders (2), Resort Island and its Liberation overrides, Town of Shem (2), Holy Mines, Holy Villages jailhouse, Oni prison, OrcRaceReview, Great Frontiers deadcat gate |
| build (KMM_Elite) | five elite gate squads 146/150/154/158/161-KMM_Elite.mod |
| build (KMM_Traces, KMM_Fix) | copies: two Levi Ronin bar veteran squads, a Police Station Clownstead and a Shek Town Guard copy |

## 4. Bounty hunter squads and characters

### 4.1 Squad templates

| template (sid) | members | packages V | packages M [priority] | placement V | placement M |
|---|---|---|---|---|---|
| Bounty hunters wandering between towns (5337-gamedata.base) | Bounty Hunter leader + 0-5 | hang out in a bar [0], Wandering from town to town [1] | same + KMM Retreat and refresh [2] | road 3 biomes (weights Great Desert 3/436, Heng 3/472, Stormgap Coast 1/129); town bar and faction bar lists | road 34 biomes (30 added by KMM_Fix, 1 by Reactive World, 3 vanilla), e.g. Heng 6/722, Flats Lagoon 5/102; bar lists |
| Bounty hunters (95749-rebirth.mod) | Bounty Hunter + 0-5 | Patrol map (short range) LOOTING | KMM rival prospecting (looting, long range) [1], hang out in a bar [0] | road 3 biomes | road 5 biomes (Arach and Border Zone added) |
| Empire Bounty hunters (10778-Dialogue (10).mod) | Empire Bounty Hunter, Drifter | wandering, bar | same | unplaced | unplaced |
| Bounty hunters low (18475-Dialogue.mod), Solo Shek (18403-Dialogue.mod) | Low / Shek hunters | hang out in a bar | same | unplaced | unplaced |
| Bounty hunter camp for bugmaster (51389-rebirth.mod) | 4-10 Bounty Hunters | At home nest -human | same | roaming of town "Bounty Hunter Camp" | same |
| Bounty hunters town squad (107-Towns Expansion.mod) | 1 + 0-3 | | wander town as a squad | | bar lists (Bark, Clownsteady, Heng) |
| Copy 711423-KMM_Fix.mod of 5337 | | | as 5337 | | bar and faction bar lists |
| KMM_Traces bands, refugees, veterans (176, 178, 180, 182, 185, 1285, 1294) | | | bar, wandering, KMM Retreat and refresh | | unplaced as data (no static reference) |
| other | Jon and Jecht (Towns Expansion), Polpol (Dark Hive, "_attack all"), Skeleton Bounty Hunter (Rusty Raiders, bar), FourBountyHunters (Bounty Hunter Armor, unplaced), start- Hunter (Freelance Hunter) | | | | |

Neither road template holds HUNT_BOUNTIES or a cage task, in V or M. 5337 has "put down carried when able" from the wandering
package (plus bed and downed-leader tasks through the KMM retreat package). "Wandering from town to town" 2675-gamedata.base is
shared by many templates, has signal SIG_WANDERING_TOWN_TO_TOWN and unloaded job TRAVEL_TARGET. M writers on it: Unofficial Patches,
shoppingecon, Kaizo, NPCs Do Repairing.

Of the biomes where 5337 spawns, those that also spawn a template with a bounty-chance member: V 3 of 3, M 33 of 34 (95749: 2 of 3; 4 of 5).

### 4.2 Characters

| character (sid) | NPC class | own bounty fields | dialogue package |
|---|---|---|---|
| Bounty Hunter 14506-gamedata.base | ADVENTURER | amount 2000 fuzz 2000, chance 0 | Bounty Hunter --Needs fixes-- 10183-Dialogue (7).mod |
| Bounty Hunter Low 18474-Dialogue.mod | LAW_ENFORCEMENT | same | Bounty Hunter Low 18416-Dialogue.mod |
| Bounty Hunter Shek 18400-Dialogue.mod | LAW_ENFORCEMENT | same | Bounty Hunter Shek 18406-Dialogue.mod |
| Empire Bounty Hunter 10777-Dialogue (10).mod | MILITARY | none | V none; M "MODRP - Empire Samurai" |
| Bar bounty hunter 10526-Dialogue (10).mod | ADVENTURER | none | V none; M "MODRP - Merc" |

None has "assigns bounties" or character AI Goals. M adds copies in KMM_Traces / KMM_Fix, two in Dark Hive, one in Rusty Raiders
(Skeleton Bounty Hunter), gear dummies in Bounty Hunter Armor and a start character in Freelance Hunter.

## 5. Dialogue: what reacts to a wanted target

How it is stored: DIALOGUE_PACKAGE `dialogs` val0 = event number; DIALOG_ACTION carries conditions ("condition name", "compare by",
"who" = T_ME / T_TARGET / T_TARGET_IF_PLAYER ...) and effects ("action name"). `target is type` (header member forCertainType) is
"Only for target characters of the given type". EV_BOUNTY_SPOTTED enum comment: "I recognised someone has a bounty and is wanted.
Won't trigger for allies. Everyone will react differently to this, they could call DA_CRIME_ALARM, or attack, or call
DA_ARREST_TARGET, or flee, or just say ..."

### 5.1 Hunter lines (event BOUNTY_SPOTTED)

| dialogue (sid) | on package | target bounty | other gates | effect |
|---|---|---|---|---|
| TOUGH bounty hunter (18322-Dialogue.mod) | 10183 (road hunters) | > 35000 | target type ADVENTURER; target not imprisoned, loved, KO; neither in combat; speaker not crippled or squad down | follow while talking, ATTACK_CHASE_FOREVER |
| Tough bounty hunter small fry (18435-Dialogue.mod) | 10183 | 4000 to 35000 | as above, plus speaker is leader; "chance permanent" 50 | ATTACK_CHASE_FOREVER |
| Bounty hunter (10184-Dialogue (7).mod) | 18416 (Low) | > 1; line bands > 7000, 1000-10000, 500-2000 | target type ADVENTURER; leader | ATTACK_CHASE_FOREVER |
| Shek bounty hunter (18333-Dialogue.mod) | 18406 | > 30000 | target type ADVENTURER; leader; talking range | follow, ATTACK_CHASE_FOREVER |

- Conditions and effects of these four are identical in V and M. In M package 10183 also inherits Talkative Kenshi base packages
  (writer on the record: RecruitPrisoners - Tweaks); 5337 gets a second leader package "*Escort Mission", 95749 "*Bodyguard Mission".
- No hunter dialogue has DA_ARREST_TARGET, DA_ARREST_TARGETS_CARRIED_PERSON, DA_PAY_BOUNTY or a DC_IS_PLAYER condition.
- The road package 10183 has I_DEFEATED_SQUAD dialogues (8), none with an arrest action. No attack or arrest line under any event
  of the three hunter packages is conditioned on the target's bounty except BOUNTY_SPOTTED. Their other attack lines are mercenary
  ones (betrayal, ally looted or kidnapped, assassination, crops, skeleton seen).
- Lines use player-name text tokens (/YOURNAME/) in 18322 and 18333.

### 5.2 Other BOUNTY_SPOTTED dialogues

| dialogue (sid) | speakers | target bounty | gates | effect | M change (writer) |
|---|---|---|---|---|---|
| police bounty spotted (12592-gamedata.base) | police package | > 500 | talking range | CRIME_ALARM, ARREST_TARGET | target not slave (Kaizo) |
| Law spots super high bounty (13825-Escapes.mod) | UC and HN military law packages | > 25000 | V: target type ADVENTURER | ARREST_TARGET | target type removed (Kaizo) |
| small fry (13831-Escapes.mod) | same | 1050 to 25000 | target type ADVENTURER | ARREST_TARGET | target not slave (Kaizo) |
| Small bounty (44146-Dialogue.mod) | UC military law package | < 1050 | leader | talk to leader; if target runs ARREST_TARGET (V also ATTACK_CHASE_FOREVER) | not slave; chase removed (Kaizo) |
| Shek law spots bounty (15014-Dialogue.mod) | Shek law | no amount condition | | ARREST_TARGET, CRIME_ALARM | imprisonment gates (RecruitPrisoners) |
| vigilante (16204-Dialogue.mod) | Shop Guard, Shinobi Guard, Tech Hunter Guard, Anti-Slaver family | > 4000 | in non-player town; target ADVENTURER | follow and warn only | |
| Thug spots bounty (44282-Dialogue.mod) | bandit / thug packages | > 1200 | target IS player; in town; cops around | may CRIME_ALARM | |
| Eyegore (56559-Dialogue.mod) | Eyegore | > 10000 | | ATTACK_CHASE_FOREVER | |
| Merc spots bounty (12815-...), Traitor spots bounty (15915-...) | mercenaries, civilians | | | no attack or arrest action | |

M adds four BOUNTY_SPOTTED dialogues (Severin 138-Workshop Severin Instagram.mod, Weird recruit 1535904, Reactive World 4998705,
Radiant Ancient Hive 5008954); none has an attack or arrest action.

### 5.3 DA_ARREST_TARGET by event

| | dialogues with the action | with "speaker in a non-player town" as a dialogue-level condition | with "target is player" at dialogue level |
|---|---|---|---|
| V | 54 | 7 | 3 |
| M | 81 | 11 | 11 |

Events in M: witness assault 7, witness theft 7, witness looting 5, escaped prisoner 5, bounty spotted 5, theft from me 4, imposter 4,
escaped slave 3, shoo 2, player talk 22, see neutral 11, defeated squad 1, others. Third parties with the most new arrest actions
(DIALOG_ACTION records): Social lives (United Cities) 26, Social Lives (Holy Nation) 18, Central Imperial Bank 9, Reactive World 8.

The one arrest on a won fight, V and M: "Law enforcement defeats squad (arrest them)" 13613-Escapes.mod (event I_DEFEATED_SQUAD,
package "Npc MILITARY Law 3"). Conditions: speaker IN A NON-PLAYER TOWN, speaker is leader, speaker not already carrying a live
bounty (DC_CARRYING_BOUNTY_ALIVE == 0), target not only animals. No target bounty or target type condition. "chance permanent" 50,
repetition limit 4 (M: 2, Let's Talk). Holders in M: 137 characters (Samurai family, gate guard, police, Traders Guard,
Levi Ronin Police and others), 96 squad templates; 170 placed templates have it, 27 of them road (United Cities army patrols,
Empire Ronin, noble hunters, Clownstead army). On those road templates the town condition still applies.

### 5.4 Handing over a carried bounty

DA_PAY_BOUNTY or DA_ARREST_TARGETS_CARRIED_PERSON: V 9 dialogues, M 14. Every one that sits in an event package sits under
PLAYER_TALK_TO_ME; the rest have no event. Main record: "police chief bounty" 1826-gamedata.base (conditions
DC_CARRYING_BOUNTY_ALIVE / DEAD in lines; speakers V Police Chief, Vigilante Chief; M also Police Sergeant, _Custodian, Shem Guard
Chief). Others: Inquisitor heretic bounty 49639, Shek law bounty 59330, Bayan 57010 / 1533554. No dialogue has an NPC handing a
prisoner to an NPC. New M pay / take-over actions come from Reactive World, Social Lives (HN), Kaizo, Guild of Surgeons, Brotherhood
of Flesh, Dread Pirate Roberts.

## 6. Bounty fields, faction fields, campaigns

### 6.1 CHARACTER fields

fcs.def: `assigns bounties` "can put a bounty on someone he sees committing a crime"; `bounty amount`; `bounty amount fuzz` "+/-
amount to randomise"; `bounty chance` "0-100 chance of having a bounty"; `bounty factions` "factions it is wanted by. Defaults to the
empire".

| | V | M |
|---|---|---|
| CHARACTER records | 639 | 3637 |
| bounty chance > 0 (with amount > 0) | 117 (116) | 887 (885) |
| chance 100 | 58 | 292 |
| amount min / median / max | 500 / 3000 / 100000 | 180 / 2000 / 8888888 |
| wanted by United Cities / Holy Nation / Shek (listed) | 38 / 26 / 19, no list 63 | 473 / 350 / 241, no list 223 |
| assigns bounties | 59 | 404 |

Bounty characters above the thresholds used in section 5 (counted by `NPC class`; the data does not say that "target is type" reads
this field):

| amount above | V all / class ADVENTURER / wanted by UC or no list | M all / ADVENTURER / UC or no list |
|---|---|---|
| 0 | 116 / 36 / 101 | 885 / 181 / 696 |
| 500 | 113 / 36 / 99 | 852 / 180 / 666 |
| 1050 | 93 / 33 / 80 | 689 / 164 / 531 |
| 4000 | 53 / 9 / 42 | 330 / 48 / 219 |
| 30000 | 16 / 1 / 14 | 64 / 10 / 43 |
| 35000 | 14 / 1 / 12 | 59 / 10 / 38 |

Road templates with a bounty-chance member: V 28 of 211, M 281 of 863; with one whose NPC class is ADVENTURER: V 13, M 47.
The player faction "Nameless" 204-gamedata.base has fundamental type ADVENTURER.

New bounty characters in M by source (creator of the record): KMM_Traces 244 and KMM_Fix 157 and KMM_Elite 40 (build records, many
are copies), Bounties Galore 48, Kaizo 43, Reactive World 27, TEXT TEXTURE 24, Side Quest 15, Dark Hive 13, Towns Expansion 8.
81 vanilla characters differ in a bounty field or list; the writers most often changing them: Bounties.mod 32, More Bountys.mod 31,
Kaizo 16, Side Quest 9, Unofficial Patches 9.

Mods named for bounties: More Bountys and Bounties (edit vanilla characters; create no records); Bounties Galore (WANTED items,
heads, wanted characters, towns, squads, dialogue; no arrest or pay actions; its 5 packages hold no HUNT_BOUNTIES, two witch
packages hold cage tasks); Freelance Hunter (player start); Bounty Hunter Armor (gear, test squad).

CHARACTER `imprisonment triggers` ("faction assault triggered if captured"): set on no character in V or M. `death triggers`: M 8.

### 6.2 FACTION fields

- `offers bounties` ("can put a bounty on your head, use for the major faction"): V 5 (Police 2607-gamedata.base, Republic of
  Tertius, Shek Kingdom, Holy Nation, United Cities). M 15: the 5 unchanged plus Wolven Order, Guild of Surgeons, Levi Ronin, a second
  Holy Nation record (cook_set), Holy Nation postwar and Clownsteaders (Kaizo), Holy Farmers, Shek Ruins, Shek and Holy Nation
  Squatters (Reactive World).
- `legal system` ("who this faction uses to report and enforce crimes and bounties"): Bounty Hunters -> United Cities (V and M).
  United Cities legal system: V 9 factions, M 17.
- There is no "pays bounties" or "bounty hunter" faction field. Payment is a dialogue action (5.4).
- Bounty Hunters 14508-gamedata.base: fundamental type ADVENTURER, enemy classification -10, road preference 0.6; relations V:
  Police 100, Mercenary Police 100, United Cities 60; M adds friendly traders and -60 to -80 to many bandit factions.

### 6.3 FACTION_CAMPAIGN

Relevant fields: `target characters` ("false=only target bases, true=will target characters instead, and can trigger without a player
base"), `specific target NPC` ("the assault will target this specific character ... only triggers if this character exists"),
`special leader`, `squads to use`.

- Vanilla hunt campaigns: Empire elite bounty hunter 60455, (trigger) 61094, (enemy) 95483, small 95994; Eyegore 60456 and 66527;
  Empire hunts player 95995, 95996 (no referrer found); HN Inquisitor hunt family 95488, 1532762-1532765; Shek 5 Invincible hunt 59781,
  66538. All are Dialogue-set records tied to named world states or to loss-trigger chains. The UC ones except 95994 have target
  characters = True; their phases come from "BASE normal assault" (assemble, assault town, retreat and refresh). "Elite Hunter" squad
  61006-Dialogue.mod runs "Patrol map (short range)" and has no arrest or cage task. Their announcements and names refer to the player.
- `target characters` True: V 70 campaigns, M 218.
- `specific target NPC`: V none; M 3 (Hiver Queen Rescue, an unused dust reaper test, HN Assault attack Esata). None is a bounty
  campaign. No campaign field takes a bounty as a target.
- The "KMM hunt: ..." campaigns of KMM_Fix are gated on "player is enemy of X" world states, not on bounties.

## 7. Engine headers (KenshiLib; header names only, behaviour not read from code)

| item | what the header shows |
|---|---|
| BountyManager (Character member `crimes`) | map Faction* -> Bounty; `me`; access pass faction and expiry; committingCrime, crimeAgainstFaction, crimeAgainst, crimeExpiry; prisonSentenceBeganTime, prisonSentenceToServe |
| Bounty | amount, crimes (bit set of CrimeEnum), bountyHasBeenClaimedOnce, bountyAssignmentStartedTime |
| CrimeEnum | enslaving, lockpicking, stealing, murder, assault, assault VIP, slave freeing, smuggling, terrorism, looting, trespassing, escape prison, fencing, farm eating, kidnapping, uniform theft |
| BountyManager methods | getActualBounty(Faction* whosLooking), getPercievedBounty(Character* whosLooking), getBountyRecognitionThreshold, assignBountyForCrimes(enforcer), unfairAddToBounty, clearBounty, getTotalBounty, notifyPlayerClaimBounty / bountyAlreadyBeenClaimedByPlayer, notifyStartPrisonSentence, static getBountyForCrime, getPrisonSentenceInHours(bounty), getBountyExpirationTime(bounty), save / load |
| StateBroadcastData | looksLike_bounty (float), NPCType (CharacterTypeEnum), looksLike_clothingArchetype, disguise fields |
| AI (AI/AI.h) | findBounty(subject, out, justAsking): same shape as other target finders; which task calls it is not in the headers. targetIsArrested, targetIsImprisoned, cagesAreAllFull, final_foundAndPutInCage, scorePutCarriedDudeInCage, scorePutCarriedBountyInCage (no address), findOwnedFreeCage, findEmptyCageBelongingToMaster, findUnlockedCage, _findOwnedCageThing |
| signal functions | TARGET_IS_ARRESTED, TARGET_IS_IMPRISONED, CARRIED_DUDE_NOW_IN_CAGE, CAGES_ARE_ALL_FULL |
| dialogue | actions PAY_BOUNTY, ARREST_TARGET, ARREST_TARGETS_CARRIED_PERSON, ASSIGN_BOUNTY, CLEAR_BOUNTY; conditions CARRYING_BOUNTY_ALIVE / DEAD, BOUNTY_AMOUNT_ACTUAL / PERCEIVED, CAN_AFFORD_BOUNTY; Dialogue::sendEvent(Character*, EventTriggerEnum) |
| tracking | Blackboard has actionTargets (map TaskType -> hand) and getMissionTarget. No member of Bounty or BountyManager stores a hunter, and no header member read here is a "tracker of a wanted character". The headers are partial, so absence is not proof |
| off-screen | UnloadedPlatoonJob: NONE, PATROL_TOWN, PATROL_SHORTRANGE, PATROL_LONGRANGE, GOHOME, TRAVEL_TARGET, TRAVEL_TARGET_FAST. No hunt, arrest or deliver job |
| CONSTANTS | `prison time` ("multiplier for time you have to spend in prison for your crimes") = 1 in V |

DC_BOUNTY_AMOUNT_ACTUAL and getActualBounty take the looker's faction into account by signature; together with `legal system` this
suggests a speaker reads the bounty of his own legal system. Not verified.

## 8. NPC targets: what the data allows and what was logged

Data:
- No hunter or law BOUNTY_SPOTTED dialogue requires the target to be the player (only "Thug spots bounty" does).
- Other events of this kind are used on NPC targets by data: DC_IS_PLAYER == 0 on the target appears under see-neutral-squad
  (V 9 dialogues, M 29) and see-animal-squad, not under BOUNTY_SPOTTED. So the data has no line that proves BOUNTY_SPOTTED fires on
  an NPC; the enum comment says "someone".
- All four hunter dialogues and "small fry" restrict the target to type ADVENTURER. How the engine types a non-player target for this
  is unverified.
- NPC bounties exist from chance fields (6.1) and, per the engine, from assigned crimes.

Log (logs/outlaws.log, the build's passive observer, sessions 2026-11-16 to 2026-11-24 on earlier builds): 21 "captive
carried" event lines and 8 further lines without an event (repeats or the daily cap). A line holds the captive, his faction, a bounty, the carrier, the carrier's faction and a town name.
It does not hold the task or dialogue, the reason, whether the captive ended in a cage, or whether carrier and captive are friends.

| carrier faction (in the log) | captive factions seen | data paths in M that could produce a carry (which one ran is not recorded) |
|---|---|---|
| United Cities (samurai, gate and shop guards) | Manhunters, Free Traders, Bounty Hunters, Guild of Surgeons | 13613 arrest after a won fight (in town only); law bounty / crime dialogues with ARREST_TARGET; HUNT_BOUNTIES + urgent cage task in gate and police packages; FIND_AND_RESCUE through "addon- rescue squad" on shop and guard packages |
| Traders Guild "Shop Guard" | Rebel Farmers | the rescue and intruder tasks of shop packages; "Npc TOUGH Vigilante Law 3" arrest lines (Shop Guard dialogue) |
| Tech Hunters | Empire Peasants, Black Dog | M Waystation town squads: no HUNT_BOUNTIES and no cage task; shop squads hold FIND_AND_RESCUE and PICKUP_INTRUDERS_BUILDING; Tech Hunter Guard has the vigilante arrest lines. M Flats Lagoon also has police station and gate squads with HUNT_BOUNTIES + cage, and one station with 13613 |
| Shinobi Thieves | Rebel Farmers, Free Traders, United Cities | 15 placed own-faction templates: FIND_AND_RESCUE on 4, building intruder pickup on 7, no cage or hunt task; Shinobi Guard has the vigilante arrest lines |
| Manhunters | Rebel Farmers | cage task on 6 of 8 placed own-faction templates (slave and kidnap packages) |

Relations in M between several logged pairs are neutral or friendly (United Cities -> Free Traders 20, back 100; Bounty Hunters ->
United Cities 60; United Cities -> Guild of Surgeons 28), others neutral one way and hostile back (Rebel Farmers -> Shinobi Thieves
-100). A logged carry of a bountied NPC is therefore not by itself an arrest. The logged builds differ from M.

Vigilante arrest lines ("Npc TOUGH Vigilante Law 3" 16181-Dialogue.mod): witness assault 16182 (in non-player town), looting 16225
(one arrest line needs the town), theft / lockpick 16200 and escaped prisoner 13818 (no town condition), imposter 16231.

## 9. Why arrest behaviour is tied to towns in the data

| piece | where it exists |
|---|---|
| HUNT_BOUNTIES task | town gate, guard and police packages only; 0 road templates (V and M) |
| urgent cage task beside it | same packages |
| arrest on winning a fight (13613) | requires the speaker to be in a non-player town |
| several vigilante and law arrest lines | same town condition on some |
| rescue and intruder carry tasks | shop, guard and building packages (also some road packages for other task types) |
| handing a prisoner over for money | player dialogue only |

Road templates do carry people in data through other loops: kidnap and cage (cannibals, fogmen, skin bandits, hive), slaver capture
and slave delivery. These use their own packages and no bounty condition.

## 10. Not found or not verified

- What ARREST_TARGET does after the dialogue line (which tasks it creates, which cage, how far the carrier goes, off-screen fate).
- Whether HUNT_BOUNTIES works in a package used away from a town, and what range findBounty searches.
- Whether BOUNTY_SPOTTED fires between two NPCs, and what "target is type" reads.
- Whether a caged NPC's sentence, release and bounty clearing run for NPC prisoners (headers show sentence members on every
  Character's BountyManager).
- Whether any engine path pays an NPC hunter.
