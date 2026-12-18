# Recognising a wanted character: recognition, searches, fame, posters

Lua and plugin files named here belonged to the original-engine layer (readable at the tag `v1.3-original`).

Companions (not repeated here): bounty-hunting.md (who reacts and what happens next), bounty-data.md (arrest tasks,
BountyManager, bounty fields), gear-circulation.md (uniforms), docs/engine/npc-control.md (moving NPCs).

Read 28.11. V = vanilla four core files; M = V plus the 667 lines of the installed mods.cfg.

Tags: [data] records read with tools/kmod.py; [code] fcs.def / fcs_enums.def / KenshiLib header / binding docs;
[game] seen in our logs or saves; [kz] kenshi.zone page (read condensed, a fan wiki, not checked in game);
[cl] changelog.txt shipped with the game; [txt] the game's interface text (main.pot); [?] unverified.

## 1. The engine rule

Recognition is engine code. When it succeeds, the looker gets dialogue event EV_BOUNTY_SPOTTED (44): "I recognised
someone has a bounty and is wanted. Won't trigger for allies" [code]. Reactions are that dialogue; no data record
holds the recognition rule itself.

| factor | what is known | source |
|---|---|---|
| looker | police / enforcers: any bounty; adventurers: from 1,000; soldiers: from 2,000-4,000; civilians: from 10,000; slaves: never | [kz bounty-crime] |
| looker, observed | `getBountyRecognitionThreshold()` returned 1000 for two Shinobi Thieves leaders and 10000 for Blood Raider, Yabuta and other bandit leaders (logs/outlaws.log, 16-26.11). The value did not follow their bounty (300-700), so it reads as the character's own threshold as a looker. Bandit class behaves like civilian (inference) | [game] |
| time | recognition builds up ("perception timer", base 5, units not stated); about twice as fast far off screen | [kz] |
| who is watched | conditions: disguise not valid, not being carried, looker does not treat him as an ally, target "in the player faction" | [kz] |
| NPC targets | not established. The kz wording is player-only; no data dialogue on this event requires or excludes the player (except "Thug spots bounty") | [?] |
| distance, line of sight, hearing | SensoryData keeps per-pair data (canSee, canHear, FOVScore, alarmState, perceived faction); `getVisionRange(inTown)`; RACE "vision range mult" is the looker's range (1.0 for 41 of 53 V races) | [code][data] |
| light | "If the NPC is in the light and you are standing in darkness, he can't see you ..." (0.98.22, about sight in general) | [cl] |
| skill | interface lists "Avoiding discovery when you have a bounty" beside sneaking and disguise: aided by darkness and "special gear", hindered by encumbrance / heavy armour and wounded legs or torso | [txt] |
| disguise | player only. Hat 0.4 + body 0.4 + legs 0.2, x0.1 if body or legs are missing or the body is another faction's; above 0.6 counts [kz]. 0.98.0 said "over 40%" [cl]. Uses unmodified stealth (1.0.52) [cl]. Seeing through it runs on an alertness timer (0.74.11) [cl]. Details: gear-circulation.md | |
| allies | the event does not fire for allies | [code] |

NPC class of typical lookers (M and V agree) [data]: Samurai, gate guard, Holy Sentinel, Paladin, Hundred Guardian,
Shop Guard, Shinobi Guard = MILITARY; Samurai Police, Police Chief = LAW_ENFORCEMENT; Bounty Hunter, Drifter =
ADVENTURER; Empire Peasant = CIVILIAN; Barman = TRADER; Dust Bandit = BANDIT. With the kz table a gate guard or
samurai does not recognise a bounty under 2,000; only police do.

Engine members involved [code]: `BountyManager::getPercievedBounty(Character* whosLooking)`,
`getBountyRecognitionThreshold`; `SensoryData::disguiseMods`, `spottedSuspiciousPeople` (SpottingPeopleMgr: timed
"spot" entries); `StateBroadcastData.looksLike_bounty, disguiseQuality, disguiseFaction, disguiseBlown,
looksLike_clothingArchetype, NPCType`.

### 1.1 Headgear and covered faces
No data field makes any item hide identity [code][data]:
- ARMOUR fields near the subject: `hide hair`, `hide beard`, `hide parts` (mesh only), `stigma` ("associated with a
  certain type of character", a CharacterTypeEnum), `stealth mult`, `perception bonus` (the wearer's own perception),
  `part coverage` (damage). CONSTANTS has no recognition field.
- Basket Hat: stealth mult 1.1, perception -10, hides hair and beard; Samurai Helmet, Police Helmet, Tin Can hide
  both. M has 1,923 hats, 888 hide hair and beard.
- Whether `stealth mult` ("special gear") slows bounty recognition is [?]. It is the only data field that might.
- Whether `stigma` feeds `looksLike_clothingArchetype` and so changes what a dialogue "target is type" reads is [?].
- A covered face counting against recognition is therefore not in vanilla as far as data and headers show.

### 1.2 Tunable or engine-only
| tunable in data | engine only |
|---|---|
| CHARACTER `NPC class` (which threshold group a looker is in), `bounty amount/fuzz/chance`, `bounty factions`; RACE `vision range mult` | threshold numbers per class, perception timer, off-screen rate, light, ally and carried rules, disguise weights |
| every reaction: DIALOGUE on EV_BOUNTY_SPOTTED / EV_I_SEE_UNIFORM_IMPOSTER with `chance permanent`, `chance temporary`, `repetition limit`, `target is type`, bounty amount conditions | whether the event fires at all |

Changing `NPC class` also changes how the AI treats the character, so it is a wide lever.

DC_BOUNTY_AMOUNT_PERCEIVED exists but no dialogue in V or M uses it; the law and hunter lines gate on
DC_BOUNTY_AMOUNT_ACTUAL [data]. So a data line on another event can read the true bounty with no recognition at all.

## 2. Reactions in the data (frequency)
`repetition limit` is an enum: 0 none, 1 = 2h, 2 = 6h, 3 = 48h, 4 = 1 week, 5 once, 6 = 0.2h [code: editor enum
names; the hours are read from the names].

| dialogue (EV_BOUNTY_SPOTTED) | actual bounty | repeat | chance temp / perm | holders | effect |
|---|---|---|---|---|---|
| police bounty spotted | > 500 | 0.2h | 30 / 100 | 13 | crime alarm, arrest |
| law spots super high bounty | > 25,000 | 2h | 100 / 100 | 74 | arrest |
| law spots small fry | 1,050-25,000 | 2h | 30 / 100 | 74 | arrest |
| small bounty | < 1,050 | 6h | 30 / 30 | 61 | talk, arrest |
| bounty hunters (four lines) | > 1 / > 4,000 / > 30,000 / > 35,000 | 2h-6h | 100 / 50-100 | 1-22 | chase |
| merc spots bounty | > 5,000 | 6h | 50 / 20 | 138 | talk only |
| vigilante | > 4,000 | 1 week | 100 / 10 | 28 | follow, warn |

M holds [data]. `chance permanent` is a once-per-character roll kept forever: the data way to say "some people never".

## 3. Searches

### 3.1 Gate searches (vanilla, player only in practice)
| gate | dialogue | where, who | repeat | holders M |
|---|---|---|---|---|
| UC "Empire Gate Guard" | "Gate Guard Search (Empire)" -> "Drug bust bribe" | speaker leader, target outside walls, target is player | 48h | 7 squads, 47 town resident lists |
| HN "Holy Nation Gate Guard" | "Holy nation check part 1" -> "drug check part 2" | outside walls, player, **same race as the guard**, relation < 75, no robot limbs | 6h | 5 squads, 38 |
| Shek "Shek Gate Guard" | "Bag check (Shek)" -> "Bag search (Shek)" | outside walls, relation < 50, not ally; no player condition on the dialogue itself | 6h, temp 30 | 3 squads, 43 |

- The find is decided by DC_HAS_ILLEGAL_ITEM (69) on the target; UC bag branches also read backpacks. Outcomes: bounty
  4,000-15,000, arrest, bribe 2,000, attack [data]. Contraband per culture: ITEMS_CULTURE `illegal goods` (economy).
- No gate search reads the bounty. A 20,000 character with clean bags passes unless the event of section 1 fires.
- "Gate Guard Partner In Crime" (UC) is the paid-guard variant. Greeting lines let the player pass with named
  captives carried.

### 3.2 Street stops outside towns
- "You Stop!" -> "Empire terrorist hunt" (Empire Scout, City Guard, HN Paladin, Free Samurai packages): leader with
  squad > 2, target never met before, speaker **not** in a non-player town, 6h; interrogation, assigns 500-7,500,
  takes money, arrests. A stranger check, not a bounty check [data].
- "Searching player base" / "Inquisitor searching player base": inside player towns only.

### 3.3 Other
- Selling contraband or stolen goods has its own engine checks (`smugglingTradeCheck`, `stolenGoodsDetectionCheck`,
  `sellingUniformDetectionCheck`; message "... has been discovered smuggling ...") [code][txt].
- Police packages hold "confiscate stolen goods"; `AI::findPrisonerWithContraband` exists [data][code].
- No search dialogue in V or M is written for an NPC target (the Shek approach only lacks a player condition). NPC-only see-neutral-squad dialogues exist (5 V, 22 M), so the
  event can be written for NPC targets [data]; whether an NPC target passes bag conditions or can be fined is [?].

### 3.4 Our `law` row (installed)
rules/living.json -> tools/streams/living.py `_law`. Four dialogues "KMM patrol search: ..." (710829, 710832-710834,
KMM_Fix) on the packages Holy Nation Paladin (66 squads, 68 towns M), Empire City Guard (45, 48), police (16, 22),
Shek Hundred Guardian (36, 52) [data].
- Event I_SEE_NEUTRAL_SQUAD; player, in talking range, not enemy, **has an illegal item**; chance temporary 15,
  repeat 1 week; lines copied from the vanilla second-stage search.
- So it is not a random search: it fires only on a carrier, anywhere (town or road), and never on an innocent. It
  does not read the bounty or touch recognition. Copied text still speaks of "entry into town".
- The same row adds bounty hunters to major-faction biomes.
- No log or save sign yet [?].
- With the `street` row (3.5) these carrier dialogues are kept for roads only (`roads_only`): inside a non-player town the
  street dialogues own the search.

### 3.5 Our `street` row (written, not installed)
rules/living.json `street` -> tools/streams/street.py (test tools/test/test_street.py). Per package of the `law` row two
dialogues on EV_I_SEE_NEUTRAL_SQUAD, fixed sids 795000-795999 of KMM_Fix.mod (conditions 795001+, effects 795100+, lines 795200+,
dialogues 795300+): "KMM street check: <package>" (player target) and "KMM street check (NPC): <package>" (target not the player,
monologue).
- Gate: speaker in a non-player town, speaker is leader, target in talking range, target not enemy, not ally, not knocked
  out, not imprisoned, speaker not in combat. Speakers are the four law patrol packages only, never hired or player squads.
- Frequency: dialogue chance temporary 5 (NPC target 3), repetition limit 4 (one week), one at a time. Each speaker rolls
  per see-neutral event, so a street with several patrol leaders can still stack; no town-wide limit exists in data [?].
- Face check (both dialogues): three lines with a higher score, by DC_BOUNTY_AMOUNT_ACTUAL of the target for the looker's
  faction: 500-4000 chance 10 (arrest), 4000-25000 chance 35 (arrest, crime alarm), above 25000 chance 85 (arrest, crime alarm);
  text "I know that face". Same law for the player and for NPC targets; each line also reads DC_BOUNTY_AMOUNT_PERCEIVED, which should respect disguise and face cover [?, unproven].
- Search (player dialogue only): the top lines of the vanilla gate search of the culture (HN part 2, UC "Drug bust bribe",
  Shek "Bag search"), reused as they are, with no illegal-item condition: a clean traveller is searched and passes, the
  vanilla tree decides. What is contraband is the engine's own per-item ITEMS_CULTURE "illegal goods" check.
- NPC target: the face check and one flavour line only; the vanilla search tree is not given to NPC targets.
- Unverified [?]: whether a see-neutral dialogue fires between two NPCs at all (5 V and 22 M NPC-only see-neutral dialogues
  exist); how the engine picks between lines of equal validity (the face tiers carry score 50, the search lines 0, so a
  passed face roll should win and a failed roll falls through to the search); what DA_ARREST_TARGET does to an NPC target;
  whether the search tree answers for an NPC target. The player's squad as target gets the same low frequency.

## 4. Posters

### 4.1 Count and placement [data]
| | V | M |
|---|---|---|
| ITEM records named "WANTED..." | 30 | 135 (134 distinct names): ours 37, Bounties Galore 31, Dialogue 25, others 42 |
| UC list "Wanted posters: UC Traders Guild" | 17 | 90 (+1 other item) |
| Holy Nation list | 9 | 69 |
| Shek list | 14 | 46 |
| Misc list | 9 | 41 |
| Dark Hive list, WantedRusty list | - | 6, 1 |
| in no vendor list | 0 | 5 (board limit only) |
| carried by characters | 0 | 54 characters; 39 carry one naming themselves, the rest mostly their band's |

- The six lists are referenced only by squad `vendors`: 49 shop squads (bars, police stations, slaver barracks,
  black market).
- Bounty Hunter characters carry no posters, except the Skeleton Bounty Hunter (Rusty Raiders; its squad also has the
  WantedRusty list).
- "Guild Board" and three bookshelves allow posters through `limit inventory`: player-built storage, spawns nothing.
- The Holy Nation culture lists "WANTED: Dust King" as forbidden. 12 dialogue lines test "target has item" with a
  poster, 2 give one.

### 4.2 How often a shop shows one
fcs.def: squad `vendors` val0 = "percentage of items from that vendor list"; `vendors fill total amount` = shop
maximum; list `items count` 40; poster footprint 2x2 [code]. Estimate = fill x list val0 / sum of val0 [?: formula
not verified, space also limits].

| shop squad | val0 / sum | fill | refresh h | posters about |
|---|---|---|---|---|
| Shop bar Empire | 5 / 305 | 130 | 16 | 2 |
| Bar indie | 5 / 105 | 70 | 16 | 3 |
| Bar blackmarket | 5 / 575 | 70 | 16 | under 1 |
| Police Station Tower | 20 / 320 | 30 | 255 | 2 |
| Police Barrack, malnourished Police Station Tower | 100 / 100 | 10 | never (99999) | up to the fill |

Campaign save "Campaign C" [game]: 31 poster stacks, 27 different, 26 of them in one zone (36.42), part in
inventories together with food, part alone in containers; four more in squad inventories (Drifters, Outlaws, Tech
Hunters). So posters do appear.

### 4.3 Effect on recognition: none
A poster is an ITEM with function BOOK, value 0, `persistent` 0, and free text. No field or reference links it to a
character, bounty or looker [data][code]. Reward, "last seen" and name are words. Players say the same: information
only, no marker (bounty-hunting.md section 9).

### 4.4 Ours (`posters`, rules/synergy.json -> synergy.py `_posters`)
- One per boss with a bounty and payer who has no poster; vanilla format (race, gender, who he leads, last seen,
  reward); put on the payer's list (val0 100) and on the boards. Non-English names skipped. 37 installed.
- Sids come from the append-only registry rules/synergy_sids.json and registered posters stay candidates, so they
  survive rebuilds. A poster is lost only if its CHARACTER record disappears. The **text is rebuilt every build**
  (reward and place follow the data), so it is not yet "fixed once, may go out of date".
- Working tree, uncommitted on 28.11 (another task): posters for the six start characters with fixed texts from the
  start rules, "Astartes" added to the poster races.

### 4.5 Many more unique posters without crowding shops
- Stock share is set by the list's val0 on the shop squad, not by how many records the list holds. Adding hundreds of
  entries to the existing lists adds variety per refresh and leaves the poster count about the same [code, in-game ?].
  Entry val0 (relative chance) can make old posters rarer.
- Other places, each with its own list so shop stock is untouched: TOWN `loot spawn` (list + max number, scattered
  items); FACTION `item spawns bar / HQ / armoury` (container contents, overridden by a squad list) [code]; squad
  `vendors` on hunter squads with a small list and small `items count` (as WantedRusty) [data, spawn ?]; CHARACTER
  `inventory` gives every entry, so only for one or two fixed posters on a given hunter.
- Never deleted: records stay if the registry keeps them and the text is frozen there. World copies: `persistent`
  (0 none, 1 indoors, 2 in town, 3 always) governs deletion on unload [code]; raising it grows the save [?].
- Existing saves: shops show new entries after their stock refresh [?].

### 4.6 The poster wall (done, stage 7 of ADR 0013)
900 frozen posters (51 real characters, 849 anonymous notices), sids 794000-794999, weights set so the new entries equal the old weight of each
of the four lists; posters stay decoration (4.3). Detail: docs/modules/data/stream-synergy.md. Not verified in game: how the engine weighs list
entries against `items count` (weights are relative per fcs.def), and the refresh of existing shops.

## 5. The start squad (three Astartes (Elite) primarchs, working tree)
Bounties 36,000-50,000 (members: docs/modules/data/stream-castaway.md), fuzz 0, wanted by United Cities and Holy Nation (rules/streams/fix.json).
- All are above 10,000: by the kz table every looker but slaves can recognise them, and the bounty never expires.
  Disguise or being carried are the only vanilla ways out; time spent in sight still matters.
- Lines they meet: UC law "super high" (above 25,000, 100% per check) for all three; hunters' "small fry"
  (4,000-35,000, a hunter has it with 50%) covers none of them above 35,000 (Perturabo 36,000 and up); no 35,000+ hunter line.
- Race 401-TEXT TEXTURE: `gigantic` True (only "prevents the entity from going invisible at long range"), vision range
  1.0, hat, shirt and boot slots present [data]. By `races` / `races exclude` it may wear 1,707 of 1,923 hats, 1,776 of
  1,908 body armours, 1,671 of 1,753 leg items, including Basket Hat, turban, masks, the samurai set and Holy Chest
  Plate. How they look on it is [?].
- No source gives race or size a part in recognition or disguise; size in FOVScore or line of sight is [?].
- The Holy Nation gate check needs "same race as me", so by data it should not stop them [data, subrace reading ?].

## 6. Runtime levers
| lever | use | state |
|---|---|---|
| `crimes:getTotalBounty / getActualBounty(f) / _getHighestBountyFaction` | how famous | [game] probe.log |
| `crimes:unfairAddToBounty(f, n)` | raise a bounty | [game] outlaws.log |
| `crimes:getBountyRecognitionThreshold()` | a looker's threshold | [game] outlaws.log |
| `crimes:getPercievedBounty(looker)` | what this looker sees | [code], never called |
| `getSensoryData():amIAwareOfThisGuy(who, need)` | does the looker notice him | [game] deeds.log "seen src=sense" |
| `canISeeThisGuy(who)`, `getVisionRange` | sight | [code]; canISeeThisGuy used by Nemesis, no trace |
| `Character:sendDialogEvent(target, EV_BOUNTY_SPOTTED)` | start the vanilla reaction on a chosen pair | [game] answered once (nemesis.log 24.11), "not answered" 18.11 and 26.11: the speaker needs a matching line. Player target only so far |
| `Events` override `Dialogue::sendEvent` (workerThread supported) | observe or suppress vanilla EV_BOUNTY_SPOTTED | [code]; whether recognition passes through it, and whether AI arrest ("Arrest bounties" task) also depends on it, [?] |
| `StateBroadcastData.looksLike_bounty / disguiseQuality / disguiseBlown`, `notifyDisguiseBlown`, `isDisguised`, `getApparentFaction` | read or force | [code]; writes are likely overwritten by the periodic update [?] |
| `disguiseMods`, `spottedSuspiciousPeople:spot(h, limit)` | disguise check, recognition timer | [code] |
| worn headgear (inventory section "head") | covered face | section [game, saves]; reading it for this [?] |
| `Character:say` | a looker mutters | [game] |
| KMM_Native hook on `getPercievedBounty` | one place for face cover, fame, posters | [code] header address is GOG; untraced |

## 7. Options per playtest direction

| direction | lever | limits |
|---|---|---|
| posters sold in bars | exists: 49 shop squads; add records to the lists (4.5) | no engine effect |
| posters where hunters appear | small list on hunter squads' `vendors`, town loot spawn, faction bar / HQ spawns | carried copies on spawn [?] |
| many unique, old, never deleted | records into lists; freeze text in the registry | save growth with persistent copies [?] |
| posters raise recognition | only ours: runtime lowers the effective threshold when a poster for that name is on the looker or in his town; or a dialogue face check | posters cannot name the player's character for the engine; renaming a start character does not update a poster |
| not everyone recognises / never | vanilla already: class thresholds; per line `chance permanent` (never) and `chance temporary` (not now) | cannot set a class's threshold or the timer from data; suppressing the event is [?] |
| not at once | vanilla timer, off-screen faster | timer not tunable from data |
| small criminals unnoticed, legendary known | vanilla thresholds; amount bands on dialogue lines (raise "police bounty spotted" 500, law 1,050) | police still see any bounty at engine level |
| basket helmet / covered face hinders | runtime: read head slot, then suppress or delay the reaction; test `stealth mult` on the hat; plugin hook | no data field; a dialogue "target has item" only knows the item is possessed, and whether worn counts [?]. Changes how the player's squad is treated: ask plainly first |
| rare random searches inside towns | guard-package dialogue, see-neutral-squad, `within town walls` / `speaker in non-player town`, low `chance temporary`, repeat 48h or 1 week, `one at a time`; drop the has-illegal-item condition so the innocent are searched too | our patrol rows fire only on carriers; they would double this, so one row should own street searches |
| NPCs searching NPCs | same dialogue with DC_IS_PLAYER == 0, monologue; or runtime say + order | outcome for an NPC target (arrest, fine, seizure) [?]; otherwise theatre |
| a search or face check raises recognition | data: a branch in the search with DC_BOUNTY_AMOUNT_ACTUAL > X and a chance -> "I know that face" -> arrest / crime alarm; runtime: sendDialogEvent BOUNTY_SPOTTED after a search, or a temporary lower threshold | a data branch ignores disguise and face cover; runtime on a pair [?] |
| sensible frequency | repeat enum + temp / perm chances; `one at a time`; one owner per loop; runtime day cap | if repeat is kept per speaker, a street with many guards still stacks; no town-wide limit found [?] |

Not possible or not found: a data field for hiding identity; data tuning of recognition thresholds, timer, distance or
light; posters with an engine effect or posters updating themselves; a vanilla search that looks for a face; any
source showing that NPCs recognise bounties on NPCs.

## 8. Signs still needed
- EV_BOUNTY_SPOTTED seen through a `sendEvent` handler (who, on whom, how often, player and NPC).
- `getPercievedBounty` compared with `getActualBounty` for one pair, with and without a basket hat.
- A patrol or gate search in a normal playtest session (log or save).
- Street row: a "KMM street check" dialogue line in a town (speech in the log or chronicle), a wanted NPC or the player
  arrested by a patrol in a town, a bounty sheet or cage entry in the save for an NPC with a bounty above 500 after a town
  visit; no spam (at most about one check per patrol leader per week).
