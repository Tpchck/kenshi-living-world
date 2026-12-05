> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# NPC daily life and minds (brainstorm front, 29.11, playtest word)

Nothing here is built. Marks: [data] counted in the game data or the merged set; [doc] from a repo doc; [log] from a game
log; [guess] inference, not checked. Gate = docs/decisions/0011 steps 1-7; "open at N" is the first step not passed.
Effort S/M/L. Value 1-5 (how much the player feels it). Behaviour given to squads is paused (docs/state.md), and unproven
behaviour is not stacked: every item waits for its turn and its own batch.

How the counts were made: the installed 667-line mods.cfg over the four vanilla files (KMM_* from build/), read with
tools/kmod.py. "Town templates" = SQUAD_TEMPLATE named by a TOWN record (1863 with faction lists; residents 1039, bar
squads 629). World-state variants are included. These are templates and template slots, not living NPCs or spawn rates. A
template "has" a task when any package of its stack holds it. A "slot" is template + character + role; its dialogue events
are the character, squad (and leader) and faction-default packages, with inheritance.

## What the data says first
| finding [data] | number |
|---|---|
| resident templates with no sleep task | 406 of 1039 (largest groups by package: 24h shops, gate and storage guards; leader class civilian: only 18 of 95) |
| bar-squad templates with no sleep task | 384 of 629 |
| templates with no hour window on any task (same at noon and midnight) | residents 287 of 1039, bar 154 of 629 |
| town templates holding "go to the bar and drink" / get food at home / training dummy | 195 / 30 / 1 of 1863 |
| templates already on a KMM_Town schedule variant | residents 69, bar 136 |
| characters with a personality | 1214 of 3655; among those placed in town templates: military 113 of 495, bandit 147 of 409, civilian 87 of 140 |
| DIALOG_ACTION records testing personality | 4666 |
| dialogue conditions in the engine list that the data never uses | 1 of 81 (can-afford-bounty); the list has no weather and no time-of-day condition |
| package signal functions never used | 3 of 34 (become ex-slave, raid weak villages, battle meeting): signals are not a spare lever |
| packages with a "Leads to" chain | 4 |
| task types with no AI_TASK record (the engine may still use them inside its own plans) | many; for daily life: TOWN_STALKER, WANDER_TOWN, REST, HUNT_MY_THIEF, EAT_FOOD_ON_GROUND, GET_RE_EQUIPPED, SQUAD_WAIT_FOR_ME, SEEK_AND_TALK_AND_SEND_SIGNAL, RECRUIT_AT_JOBCENTER. Whether any works as a package goal is unverified |

Events the engine's own file marks "not currently used" [doc, ref/ai-packages-data.md s7.4] have only mod dialogues here:
BAR_TALK 1, SOUND_THE_ALARM 4, SQUAD_BROKEN 2, ENTER_TOWN 19. Writing data for them alone is expected to do nothing [guess].

Town slots that LACK a reaction to an event [data]:

| NPC class (slots) | sees an assault | sees theft or lockpick | ally being kidnapped | sees a knocked-out body | acid rain |
|---|---|---|---|---|---|
| civilian (474) | 127 | 128 | 127 | 445 | 474 |
| trader (123) | 52 | 43 | 43 | 122 | 123 |
| military (1357) | 376 | 334 | 336 | 1073 | 1352 |
| adventurer (717) | 154 | 145 | 130 | 715 | 711 |
| law (41) | 0 | 0 | 0 | 13 | 41 |

A missing dialogue event is not proof of no reaction: AI tasks (protect allies, investigate alarms, law enforcer) act
without dialogue.

## Ideas

### A. The clock

#### 1. A town that looks different at night [data]
- Loop and what the player notices: day work, evening off, night sleep. The same people stop standing in the same spot at
  3 a.m.; streets thin out, doors close, thieves get a window.
- Exists: hour windows on package task lists are the only clock in the data; vanilla "Civilian", "Shop", "Guard town
  shifts -base" use them (ref/ai-packages-data.md s6). Stream town already swaps part of the residents to schedule
  variants (modules/data/stream-town.md). 287 resident and 154 bar templates have no window at all.
- Lever: data. Extend stream town's variants to the flat peaceful templates (civilians first; never gates, law, ambush or
  nest packages). Own AI_PACKAGE on templates is proven to become the squad's current package in saves
  (engine/npc-control.md 1.5); the effect of each added task is not proven.
- Risk: spawned residents keep the old package until respawn. A sleeping shopkeeper blocks trade at night. No crash known.
- Passive sign: save made at night: resident platoons with a KMM variant as current package, characters at beds. Reading
  "in bed" from a save is not written yet.
- Gate: passes 1-4; first read the missing sign of stream town itself (step 6 of "done"), then widen. Effort M. Value 4.

#### 2. The evening bar fills and empties [data]
- Loop: work, bar, rumours and recruits, home. The player notices a full saloon after dark and a quiet one in the morning.
- Exists: vanilla has the task type GO_TO_THE_BAR_AND_DRINK with no record; the build added the record (stream town);
  195 of 1863 town templates hold it. Arriving travellers already relax at the bar and wait for morning (developer note
  0.95.15, ref/npc-behaviour.md).
- Lever: data: an evening window of the bar task for resident workers and off-duty soldiers, in the variants of item 1.
- Risk: more armed people in one room; may add brawls inside walls (P5). Whether the task works at all is unread.
- Sign: save in the evening: resident platoon members inside the bar building (needs a position-to-building match).
- Gate: open at 1 (what the bar task makes an NPC do is not described). Do with item 1. Effort S. Value 3.

#### 3. Watches that change, not posts that never sleep [data]
- Loop: guard, shift change, sleep; stealth, escape and siege timing. The player sees one watch relieve another and learns
  when a gate or store is thin.
- Exists: "Guard town shifts -base" and "addon- night shifts" split a squad in two halves with offset windows
  (ref/ai-packages-data.md s6). 126 of 254 military-led resident templates have no sleep task.
- Lever: data: second-half sleep and post windows copied from the vanilla shift package.
- Risk: thins walls at night (P5); not the refused "night makes defenders stronger" item. Single-member posts cannot be
  split. Must keep "get out of bed when in trouble".
- Sign: two saves, noon and night: different members of one guard platoon in bed. No reader yet.
- Gate: passes 1-3; open at 6 (does the build want weaker night walls: decide before building). Effort M. Value 3.

#### 4. Off-duty fighters train and eat [data]
- Loop: idle time becomes visible activity (dummies, food), a cure for "wooden dummies" in barracks.
- Exists: USE_TRAINING_DUMMY and AQUIRE_FOOD_AT_HOMEBASE have records; 1 and 30 town templates hold them.
- Lever: data: low-weight goals for bar squads and barracks off the watch.
- Risk: NPC use of dummies is third-party and unread; whether NPCs gain skill from it is unknown; NPCs may walk to a dummy
  they cannot reach.
- Sign: none reliable.
- Gate: open at 1. Effort S. Value 2.

#### 5. Road squads make camp at night [data][guess]
- Loop: travel, night camp, ambush or thief at the camp (P2). The player meets a sleeping caravan with a poor watch.
- Exists: floor sleep with a night window exists for animals ("Patrol map (short range) animal", sleep 23-6);
  mercenaries "walk routes and camp" in the guides (ref/npc-behaviour.md); the wandering package shops 8-20.
- Lever: data: copy of a road package with floor sleep for one half of the squad; new package, chosen templates only.
- Risk: slows travel; off-screen jobs ignore hour windows [guess]; a sleeping squad may die at once to wildlife.
- Sign: save taken at night near a road squad: part of the platoon asleep outside a town.
- Gate: open at 3 (check whether vanilla campers already cover it) and at 1 for camping. Effort M. Value 3.

#### 6. Hired swords who are more than statues [data]
- Loop: bar and outpost life. 88 characters carry their own "stand at the guard node" goal, 65 of them in 42 town
  templates [data]; a character goal applies whatever the squad package says.
- Lever: data: remove or lower the character goal where a squad package already gives posts and rest.
- Risk: vanilla sets this on "Sword for hire" on purpose; hire behaviour may depend on it -> contracted mercenaries touch
  the player's side -> ASK ALONE for any hireable one.
- Sign: none reliable.
- Gate: open at 1 (why vanilla pins them is not described). Effort S. Value 2.

### B. The mind

#### 7. Everyone has a temper [data]
- Loop: the same event gets different answers: the coward runs, the brave joins, the traitor takes the bribe. The player
  learns people, not uniforms.
- Exists: 31 vanilla PERSONALITY records (more in the merge) select dialogue lines and, with them, actions. Personality
  tests appear in dialogues of: sees a neutral squad (84), talk to me (71), cage unlock (32), defeated a squad (21),
  gets up to fight (18), sees an assault (15) [data]. Guides: honourable guards refuse bribes (ref/npc-behaviour.md
  "Character"). 382 of 495 town-placed military characters have none [data].
- Lever: data only: add a PERSONALITY reference by warband (ADR 0009 "warbands differ"), using existing records. Named and
  unique characters keep theirs; none is invented for them.
- Risk: how the engine treats a character without a personality is unverified (it may already roll one) -> check a save
  first. Player recruits share these character records -> their lines change -> say so when proposing.
- Sign: weak: personality field of NPCs in a save, if the save stores it (unverified).
- Gate: open at 1 (default for a missing personality). Effort S-M. Value 3.

#### 8. The weak read the room [data][guess]
- Loop: reputation and strength get a response (gap 4 in docs/vanilla/gameplay-pipeline.md: "reputation as a strong squad
  draws no response"). Thugs step aside from a stronger warband and press a weaker one; the same happens between NPCs.
- Exists: conditions "stronger / weaker than me" and "outnumbered", actions run away and go home (297 and 172 line effects
  in the merge), event "I see a neutral squad" with personality tests [data]. Faction flee ratios and KMM_Self act in
  fights only.
- Lever: data: a few dialogue packages for coward warbands (strength test + fearful tag -> run away or go home). No
  scaling and no spawn: only who is met and who walks off.
- Risk: fleeing NPCs mean fewer fights and less training for the player (player side effect: say so). The event fires
  "more likely on-screen" (fcs_enums comment) so NPC-to-NPC use is partial. A run-away that never ends is unverified.
  Do not duplicate the lines of the CATO-type mods already in the build: read them first.
- Sign: no passive sign in a save; a log line would need a runtime watcher.
- Gate: open at 1 (guides do not describe NPCs backing off), 3 to be checked against third-party taunt and threat mods.
  Effort M. Value 4.

#### 9. A body on the ground means something [data]
- Loop: aftermath: fight, body, passers-by decide: alarm, help, walk away, rob. The streets stop ignoring the fallen.
- Exists: event "I see a knocked-out target" (every time one is seen, fcs_enums comment); only 17 dialogues use it; town
  slots lacking it: civilians 445 of 474, military 1073 of 1357, adventurers 715 of 717 [data]. Help and loot by task are
  separate loops (check/npc-connections.md items 1-5: not repeated here).
- Lever: data: per-warband packages: law and military raise the alarm for their own, civilians run or keep away, scavengers
  comment and leave it to their loot tasks. Actions: crime alarm, summon my squad, run away.
- Risk: the player's downed and the player's victims are seen too, so alarms around the player rise -> state it plainly;
  an alarm on every body in a busy town can start a loop or flood guards. Repeat limits are needed. Who counts as "target"
  and whether it fires for friends is unverified.
- Sign: indirect only (guard platoons fighting or carrying near a body in a save).
- Gate: open at 1 (event not described in guides). Effort M. Value 4.

#### 10. Vanilla memory, read before it is used [doc][data]
- Loop: grudges and debts (ADR 0009 "memory"; P3, P4).
- Exists: per-character long memory in the engine: my intruder, my lifesaver, freed me, stole from me, my captor, friendly
  acquaintance, defeated my squad once, lost to my squad once, killed my friend, I screwed this guy; verdicts "I love / hate
  this guy", "should help", "should screw over" (engine/characters.md "Memory tags"). Data reads it: "I hate" 202, "I love"
  135, "met before" 338, "last seen hours ago" 511 condition records [data]. Whether the engine writes the long tags itself,
  between NPCs, or saves them is not confirmed [doc].
- Lever: step 1 is reading only: the save reader lists memory entries of NPCs after a normal session. No game change.
- Risk: none for the read.
- Sign: the read is the sign.
- Gate: it IS step 1 for items 11 and 12. Effort S-M (find the memory block in the save). Value 4 as an enabler.

#### 11. Bonds instead of invented families [data][guess]
- Loop: help and harm make acquaintances. The healed stranger or freed slave later helps, the robbed one calls guards.
- Exists: no family or friendship field was seen in character or squad data; "friendly acquaintance", "my lifesaver" and
  "freed me" are the engine's own bond. 34 line effects use the remember action [data]. Healing already raises faction
  relations (developer note 0.26.4).
- Lever: data: remember-action lines on "being healed, finished" and "bought me from slavery", then help and alarm lines
  testing "I love / should help". NPC-to-NPC and NPC-to-player alike.
- Risk: which tag the action's number writes is unverified; saved in the save, so a wrong tag stays.
- Sign: memory entry in a save (item 10's reader).
- Gate: open at 1 (item 10). Effort M. Value 3.

#### 12. The beaten know your face [doc][guess]
- Loop: defeat, memory, next meeting: attack, avoid or spit, by temper (P4). Between NPC warbands too.
- Exists: Nemesis writes tags through the plugin (KMM_Native.remember_lt); no current log shows a tag written
  (engine/characters.md, lua-and-native.md marks it unverified) [doc]. Condition "has tag" is widely used in dialogue
  [data]; that it reads these memory tags is not confirmed [doc].
- Lever: plugin write (unproven) or data remember-action; data lines on sight.
- Risk: untraced native call on the Steam build -> crash risk, first-call lock needed. One loop one owner: this belongs to
  Nemesis, extend it, do not add a second module.
- Sign: memory entry in a save naming the defeater.
- Gate: open at 1 and 7 (item 10 first). Effort M. Value 4.

### C. Reactions

#### 13. The whole town witnesses, each by role [data]
- Loop: crime or assault, alarm, guards (P5). Extends check/npc-connections.md item 4: that pass covered 67 named civilians;
  across town slots 127 civilian, 52 trader and 376 military slots lack an assault reaction (table above).
- Exists: "civ witness crime" and "Noble witnesses crime" dialogues; developer note: civilians can raise the alarm
  (0.75.0). Whether unarmed people flee is not described.
- Lever: data: existing witness dialogues through two or three new DIALOGUE_PACKAGE records, only for slots with no
  direct reaction AND no alarm task.
- Risk: more reactions to the player's own crimes (world law; say so). New records in the save.
- Sign: none reliable.
- Gate: alarm half passes 1; flight half open at 1. First count how many of the lacking slots also lack an alarm task
  (not counted here). Effort S-M. Value 4.

#### 14. "They are taking one of ours" [data]
- Loop: kidnap or carry-off, the pack comes (ADR 0009 "loyalty to the pack"; P2, P3).
- Exists: event "kidnapping my ally" with actions crime alarm, attack and run away; "summon my squad" action (81 line
  effects). 336 military, 130 adventurer and 127 civilian town slots lack the event [data].
- Lever: data: add the existing kidnap-response dialogues to fighting warbands that lack them; slavers, eaters and law are
  left as they are.
- Risk: the player carrying an unconscious ally of a stranger already counts as kidnapping in forum reports (unverified)
  -> more fights for the player: say so. Fights inside walls.
- Sign: weak (hostile platoons around a carrier in a save).
- Gate: open at 1 (guides do not describe who answers a kidnap). Effort S. Value 3.

#### 15. An event desk for NPC minds [log][data]
- Loop: not a mechanic by itself: it lets a module that already decides (Self, Nemesis, Fates) ask the NPC's own dialogue
  package, with its personality, what to do, instead of scripting the act.
- Exists: Character:sendDialogEvent is bound; one log line of 24.11 shows it accepted for EV_BOUNTY_SPOTTED
  (logs/nemesis.log "said_ev ... vanilla line instead of ..."); Nemesis falls back to own text when it returns false.
  Dialogue lines can also call Lua (82 lines in KMM_Diplo, the bridge), and Diplo hooks a dialogue condition (log 15.11).
- Lever: runtime. Accepted call is shown; that the chosen line's EFFECTS run (go home, run away, alarm) is not shown.
  First use: Self's "squad broke" moment -> the leader answers by temper (rally, go home, run).
- Risk: calls on held pointers across reloads crashed once (keep string handles, T-017); a go-home or run-away action may
  not end by itself.
- Sign: debug.log line with the returned value, then the squad's package or position in a later save.
- Gate: open at 7 (effects unproven); each use must pass 1-6 on its own. Effort S for the proof. Value 4 as an enabler.

#### 16. Weather drives people indoors [data][guess]
- Loop: storm or acid rain: the street empties, guards pull in, travellers press for shelter; a dust storm is a thief's and
  raider's hour (vanilla already cuts sight and hearing in dust, developer note 0.95.7).
- Exists: events acid rain, windy, poison gas have mostly bark dialogues; town slots almost all lack them; no weather
  condition for dialogue and no weather signal [data]. Runtime reads the player's weather
  (getCurrentWeatherAffectStatus, KMM_Traces).
- Lever: data: shelter line with a go-home action on the weather events, if the engine fires them for NPCs; else item 15.
- Risk: whether "go home" ends when the storm ends is unverified; a town frozen indoors would block trade. Race weather
  protection must be respected.
- Sign: save during a storm: resident platoons indoors.
- Gate: open at 1. Effort M. Value 2.

#### 17. Hunger that shows [data][guess]
- Loop: scarcity -> begging, buying, stealing (ADR 0009 "hunger"; P2).
- Exists: dialogue condition "starving" (141 records), starving-bandit packages, Tempo drains NPC hunger on the vanilla
  scale (modules/runtime/tempo.md), Town marks starving productions; only 30 town templates have a get-food task [data].
  The hunger setting itself is not touched.
- Lever: data: get-food goal for poor residents; starving lines for beggars who already exist.
- Risk: NPC starvation may thin towns (what NPCs eat and where is not described) -> do not widen before that is known.
- Sign: hunger values of town NPCs in a save, falling and recovering.
- Gate: open at 1. Effort M. Value 2.

## Looked at and not proposed
- A family or friend model of our own: course 2 (no own world model); item 11 uses the engine's memory.
- DAY_SCHEDULE and AI_SCHEDULE: nothing points at a day schedule and schedules have no records; the fields name building
  layouts, not routines [data/doc].
- More signals as hidden behaviour: 31 of 34 are already used [data].
- Bar talk and rumour lines without effects: surface (ADR 0008).
- Night as a defender buff: refused. Orders over the player's squad: refused.
- Rescue, bed, retreat, looting and gate loops: check/npc-connections.md.
- Traveller errands as a new state machine ("Leads to"): vanilla travellers already shop, drink and wait for morning.

## Rank (value against risk and how far the gate is)
| rank | item | why first | first step |
|---|---|---|---|
| 1 | 1 (with 2) the town at night | visible everywhere, data only, vanilla pattern, extends a stream that exists | read stream town's own sign |
| 2 | 10 then 11 and 12, vanilla memory | free read; opens grudges and bonds without an own model | save reader for character memory |
| 3 | 13 + 14, witnesses and the pack | large counted gaps, existing dialogues reused | count slots that also lack an alarm task |
| 4 | 9, bodies on the ground | the largest gap in the table; reactions everywhere | describe the event; design repeat limits |
| 5 | 15, event desk | one proof unlocks personality-driven choices for modules we already run | one logged call whose effect shows in a save |

Close behind: 8 (the weak read the room, high value, check third-party overlap) and 7 (tempers, makes 8, 9, 13 differ).

#### 15a. Desk proof, built (N8)
- Decision: Diplo's duel answer ("coward" refusal gap, base 15 skill points) is shifted by the asked leader's own CharStats
  MANLINESS (read only, pcall, assumed 0..100, +-10 max, `duel_nerve_k` 0.2): a bold leader accepts a worse match-up, a timid one refuses sooner.
- Lever: the existing reserved dialogue condition code (duel_accept / duel_refuse) answers by that decision.
- Sign: `desk: Diplo asked <npc> -> accept|refuse (own nerve N, coward gap G)`; effect: duel starts or the leader keeps standing (DUEL start / save).
- Unproven: the MANLINESS scale and that it is filled for squad leaders; "unread" means the old gap was used. sendDialogEvent
  vanilla-branch effects stay unproven, so the vanilla condition itself is not read back (the hook only overrides).
