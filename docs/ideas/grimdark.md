> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Grimdark volume (final.md F5)

Playtest word 04.12: more emotion, harshness, absurdity, cruelty, black humour, mockery, humiliation. Rule: nothing invented, no new
text of ours; the merged mods already carry the content, the work is how often it fires. Read on the merged data (vanilla, 646 base
mods, the KMM layers; 1029 dialogue packages, 5223 dialogues, 60621 lines, 533 AI packages).

## What the data says
- Nothing here is cut by our cleanup: rules/cleanup.json and rules/excluded_mods.json drop no dialogue mod, no stream deletes a
  dialogue or a package. Cruel AI packages (cannibals at home 174 squads, slaver delivery, slave catching, sacrifice) are in use.
- The gate is the event, then three numbers on the DIALOGUE: `chance temporary` (per event, not remembered), `chance permanent`
  (rolled once, remembered: 50 means half of the speakers never say it) and `repetition limit` (hours). 3694 of 3943 listed
  dialogues have permanent 100; temporary is 100 on 2935. The low ones sit on ambient and victory barks.

| group | mod / record | fires now | what keeps it rare | lever |
|---|---|---|---|---|
| victory taunts over the downed ("Bleeeeed for me!", "Say hi to your precious Kral") | EV_I_DEFEATED_SQUAD 148 dialogues, vanilla Dialogue.mod, Band of Exiles, TEXT TEXTURE | temporary 5-25 % on 80 of 148, permanent 50 on 16 | chances, repetition limit 2 (hours) | DONE: floor 60 / 100 (stream grimdark) |
| looting barks ("Cha-ching!", "You won't be needing this anymore") | EV_LOOTING_WEAPON_ONLY 22, EV_LOOTING_EVERYTHING 25 | temporary 2-30 %, permanent 20-50 on 36 of 47 | chances | DONE: same floor; our robbery lines keep 80 |
| torture screams, caged bandit pleas | EV_SCREAMING_TORTURE 44, EV_MARKED_FOR_DEATH 74, EV_UNLOCK_MY_CAGE 99 | permanent and temporary 100 | only the event (a torture or a cage must exist) | none needed |
| slave humiliation (intro "You are now a slave", recapture, shout at worker, delivery, escaped ex-slave) | EV_INTRODUCING_NEW_SLAVE 4, RECAPTURED 6, SHOUT_AT_SLAVE_WORKER 3, SLAVE_DELIVERY 3, ESCAPED_EX_SLAVE 15 (Dialogue.mod, Holy Nation, Reaver, Danny Boy) | 100 % | event only (needs a slaver act in the world) | none; the acts come from slaver AI packages in use |
| cannibal and flesh talk ("This human has tender meat!", eating sounds) | EV_EATING_SOMETHING_SOUNDS 10 (Lvely Gutter, rebirth, Talkative Kenshi), ambient lines | 100 % | event only | none |
| mockery of neutrals, bar chatter, absurd lines (Clown, goats, Geneva Suggestion) | EV_I_SEE_NEUTRAL_SQUAD 844 dialogues, EV_PLAYER_TALK_TO_ME 745; Talkative Kenshi, Live Streets, Lorr, Social lives | temporary 10-30 % on 321 | chance, repetition limit; ambient and not cruel by class | not raised: no clean cruel/absurd class by field (a keyword match is noise); Next |
| lost limb, burning, acid, poison barks | EV_LOST_LEG 25, LOST_ARM 29, BURNING 17, ACID, POISON_GAS | 100 % | the event | none |

## Not reachable by a number (stays listed)
- Packages with cruel content that no character, squad or faction holds: Dialogue.mod "Pro Slave Asshole Npc" (8 dialogues,
  slaver witness and ex-slave lines), "Okranite --Unfinished--" (24, Holy Nation victory, torture, cage lines), "Slaver base
  assault --Unfinished--" (5), "Bandit Raiders --Unfinished--"; Kaizo "Holy Priest reformed". Attaching one to squads is a list
  change in `dialog squad`, which replaces the character's own packages: needs a culture list and a check per squad, Next.
- Unused AI packages that are cruel by name: "Slaver grab all the local prisoners" (vanilla), "wander nests eat prisoners"
  (rebirth), "Dust Reaper Slave AI" (Kaizo). Giving them to squads is a new mechanic (AI assignment), Next.
- lawrank and behavior add `dialog squad` packages to squads; those override the character's own package for the squad's
  speech (fcs.def). Not measured how many mock or victory lines that hides: Next, a count per squad.
- Line text is not touched: no new insult, no taunt of ours.

## Stage 2 (done, data only)
Stream `grimdark` (tools/streams/grimdark.py, rules/streams/grimdark.json, switch `enabled`): events 15, 32, 33 get `chance
temporary` >= 60 and `chance permanent` >= 100 on every DIALOGUE of a package that lists them; KMM records are skipped; only raised.
Chain: decision (victory and looting barks common) -> lever (DIALOGUE chance fields) -> the player hears a victor mock the downed
and a looter gloat on most fights instead of one in eight; the repetition limit and one-speaker rules stay.
Merged data run: 112 dialogues touched (107 temporary, 41 permanent; listed 148 / 21 / 24). Load cost: no runtime, 112 record changes
in KMM_Fix at build only.
Unproven: how the engine picks between several dialogues of a package for one event (the highest floor may crowd out rarer, funnier
ones); read in game as how often victory lines are heard.

## Unused cruel packages (done, data only)
Chain: decision (cruel content the mods carry gets its owners) -> lever (AI packages list of SQUAD_TEMPLATE, `dialogue package` list of
CHARACTER; several per owner are normal: 356 characters hold two, vanilla "Holy Prisoner Caravan" holds the Holy slaver-grab package
above deliver) -> the player sees slavers sweep the cages of a town and cannibal wanderers eat cage occupants; slave-trade guards
shout at escaping slaves; Holy Nation soldiers hunt witches and robots in their own words.
- Slaver grab all the local prisoners (signal 10): added at the next priority to Slave Traders squads that hold "Slaver deliver to work
  camp" (13 squads); the Holy twin to The Holy Nation squads with the same package (1). Squads that already hold either are skipped.
- wander nests eat prisoners (rebirth, signal 0, inherits the cannibal patrol): swaps the plain cannibal patrol on 7 squads that have only
  retreat packages beside it; 40 squads with an at-home package keep their own (a signal-0 package would outrank their home routine).
- Pro Slave Asshole Npc: 5 Slave Traders characters whose packages have neither slave event 36 nor 40 (slaver guards already carry
  "slaver guard MAIN" with those events: duplicate, skipped).
- Okranite --Unfinished--: checked, all 78 lines carry text; 27 Holy Nation characters with a package (civilians, shop and no-package
  ones skipped).
- Skipped and why: Slaver base assault --Unfinished-- (2 spoken lines with empty text: broken); Bandit Raiders --Unfinished-- (no
  faction, race or package filter in its records: no owner named); Holy Priest reformed (a story state of one character line, not cruelty);
  Dust Reaper Slave AI (leader goals are "get in cage" and mining: it would replace a squad's main behaviour); "addon- wandering slaver
  base bugged" (named bugged by its mod).
Unproven: the engine's choice between two signal packages and whether it pools dialogues of two packages of one character (data of 356
characters suggests it); who sends SIG_GATHER_UP_ALL_LOCAL_PRISONERS in this build (the Holy twin runs the same way in vanilla); the
swapped cannibal patrol loses signal 4 (patrol start) and relies on the default (signal 0) selection. Read in game by the squads' package lists in a save.
