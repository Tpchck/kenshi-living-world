> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Synthesis: one build queue from the brainstorm of 29.11

Merged from the 15 front files of this folder, docs/decisions (0008-0013, refused list), docs/state.md, docs/concept.md and
the git log up to 2373d08 (29.11 10:40). Nothing in the queue is built, reviewed or seen in game. Items are leads: each still
passes the gate of docs/decisions/0011, and every fact behind it is rechecked in the data when it becomes a task. Values,
effort and proof marks are taken from the source files (the higher value where they differ).

Sources: BP bases-progression, CB combat-body, XS cross-synergy, EW ecology-world, ET economy-trade, EC engine-capabilities,
FW factions-world, IF immersion-feedback, LC law-crime, LE lore-events, MA mod-adaptation (T = top-15 task), NL npc-life,
OA own-modules-audit (R = repair row), RP races-progression, SG slots-race-gear. Numbers are the item numbers there.

Columns: V value 1-5; E effort S/M/L. Proof: `P` lever seen working in a log or save; `D` vanilla data lever, effect not seen
in this build; `R` needs a data or save read first; `U` unproven engine behaviour or call; `M` written module, effect unseen.
Player: `-` NPC and world side; `note` world law that also reaches the player, say it plainly; `ASK` asked alone (section 4).
Wave: A, B, C (section 3), Q (waits for section 4), L (later, low value), X (section 5).

## 1. Ideas, merged

### World, factions, war
| id | idea | sources | V | E | proof | lever | player | wave |
|---|---|---|---|---|---|---|---|---|
| W1 | War bands of warring powers on their shared border | FW1 | 5 | M | D | biome spawns | note | A |
| W2 | A fallen leader leaves a changed land: wild beasts return, hungry columns and ex-servants walk | EW2, LE12, FW18 (vanilla states) | 5 | M | D | state-gated biome spawns | - | A |
| W3 | A conquered or sacked town looks and works differently: variants, trade, guards, road patrols, ruins picked over | FW2, BP1, BP2, BP5, IF10, FW18 (own states) | 5 | M-L | U (no variant flip seen) | town variants, `ws_set` | note | B |
| W4 | Prove the war lever, or build sieges from proven parts | FW3, EC A5 | 5 | S/M | U | campaign call probe | - | B |
| W5 | Every reported war leaves an engine mark | FW4 | 4 | S-M | M | Conductor | - | C |
| W6 | The winners stay in the taken place | FW5 | 4 | M | U | occupation package | - | B |
| W7 | Weakened, headless or split powers show it: crisis, opportunists, splinter bands, vassals leaving | FW6, FW7, FW8, FW11 | 4 | M | U (bridge state) | reserved states + spawns | - | B |
| W8 | An emptied town is fought over | BP7 | 5 | M | M | Siege, Conductor | - | C |
| W9 | Campaigns on named people: death and jail triggers, vendettas, avengers, rescues | EC B1, FW9, FW10, RP R18 | 3 | S | U | campaign fields | note | B |
| W10 | Audit dead and silent campaigns, connect the safe ones | FW17, LE17, IF14 | 3 | S | R | data | ASK if aimed at the player | A |
| W11 | One checked relation table of the powers | FW19, MA T13 | 3 | S | R | data | note | A |
| W12 | Losses shrink a faction: fewer squads, thinner caravans | FW12, ET5, XS14 | 4 | S/M | U | prosperity read | - | C |
| W13 | Visits and envoys between NPC towns | FW16 | 3 | M | U (arrival) | travel package | - | B |
| W14 | Service raises rank in the great powers | FW14 | 3 | M | R | dialogue | ASK | Q |
| W15 | Reputation talk between rivals | FW15 | 1 | S | R | dialogue | - | L |
| W16 | Peer warbands: other nobodies who start like the player | RP R1 | 5 | M | D (persistence U) | extend `rivals` | - | A (growth: C) |

### Law, crime, slavery
| id | idea | sources | V | E | proof | lever | player | wave |
|---|---|---|---|---|---|---|---|---|
| L1 | Abolitionists hunt where slave columns walk | LC2 | 5 | S | D | biome spawns | - | A |
| L2 | Inquisitors met on the roads | LC1 (spawns) | 4 | S | D | biome spawns | note | A |
| L3 | NPC arrest on sight: inquisitors stop NPCs, law squads arrest after a won fight, slavers hand in prizes | LC1 (lines), ADR 0013 stage 2 | 5 | M | U | dialogue, packages | note | B |
| L4 | Wanted slaver captains and liberator captains | LC13 | 4 | S | D | bounty fields | - | A |
| L5 | Bounties Galore feeds our one bounty loop | MA T3 | 5 | M | D | synergy, living | note | A |
| L6 | Escapees walk to havens; abolitionists strike off their chains | LC4, LC20 | 4 | S | U (destination, NPC line) | travel package | - | B |
| L7 | Holy slavecatchers and convoys placed | LC3 | 4 | S | D | biome spawns | ASK (frequency) | Q |
| L8 | Cells are not empty; police cells sold to caravans | LC5, LC17 | 4 | M | R | prisoner lists | ASK (LC17) | B |
| L9 | A slave camp rises when its master falls | LC7 | 4 | M | R | town variant | - | B |
| L10 | Gang rackets collect from NPC shops; unrest and racket feed each other | LC12, XS10 | 4 | S | U (line seen firing) | dialogue; model | - | B / C |
| L11 | Patrols free their own from cages | LC8 | 3 | S | U | goal | ASK | Q |
| L12 | Holy cages put heretics to death; keepers beat captives | LC9, CB5 | 3 | S | U | existing tasks | ASK | Q |
| L13 | Ransom, guard bribes, mob justice, bar snitches, thieves' guild cover | LC10, LC11, LC14, LC16, LC19 | 3 | S | U | dialogue | ASK | Q |
| L14 | Chronicle reports only real slave chains | LC6 | 3 | M | U | runtime read | - | C |
| L15 | Bar informer sells a lead or map | LC15, IF15 | 2 | S-M | R | dialogue, map items | - | L |
| L16 | Assassins with a named target; a robbery bounty brings a hunter on the same road | LC18, XS11 | 3 | S-L | U | Traces | ASK if aimed at the player | C |
| L17 | Flotsam writings count as forbidden books | LE9 | 2 | S | D | item culture | ASK | Q |
| L18 | A robbed town stays wary | ET13 | 3 | M | U | theft callback | ASK | Q |

### Economy and trade
| id | idea | sources | V | E | proof | lever | player | wave |
|---|---|---|---|---|---|---|---|---|
| E1 | One proven price lever | ET1 | 5 | S | U (window not read) | runtime | - | C |
| E2 | Caravans carry real cargo | ET3 | 5 | M | P (spawn, addItem), arrival U | runtime | - | C |
| E3 | Caravans die with their masters | ET6 | 4 | S | D | squad world state | - | A |
| E4 | Production comes from what a town has | ET4 | 4 | M | D | build table | - | A |
| E5 | Tax collectors walk the roads with cats | ET8, MA Tax row | 4 | S/M | D (dialogue away from town R) | travelling squad | ASK if it charges the player | A |
| E6 | Beast hazards close a road; escorts after losses; war shortages and spoils; refugees move famine | XS5, XS6, XS7, XS3, ET20 | 4 | M | M | model, Traces | - | C |
| E7 | NPCs sell the battlefield; scavengers get loot goals | ET12 | 3 | M | D (goals) / U (selling) | data, runtime | note | L |
| E8 | Local smiths: stock differs by land | ET14, CB11 | 3 | M | R (T-009 overlap) | vendor lists | note | L |
| E9 | NPC purses: do wages refill them | ET16 | 3 | S | R | save read | - | B |
| E10 | Markets answer volume; supply earns standing (exists: Stock glut and shortage price, player_sold relation; food and medicine weigh 3) | ET2, ET11 | 5 | M | U | runtime | decided 30.11 | done |
| E11 | Faucet outliers trimmed; bank as a risk; one ladder for demanded cats | ET9, MA T7, MA T10 | 4 | S-M | R | data | decided 30.11 | Q |
| E12 | Escort pay tied to real caravans and road danger | ET10, MA T14 | 3 | M | R | dialogue | decided 30.11 | Q |
| E13 | Trade prices for flat places; narrow fences; sort trade visits | ET15, ET18, ET19, BP15 | 3 | S | R | data | decided 30.11 | Q |
| E14 | A late money sink in the world | ET17 | 3 | M | R | research, builds | ASK | Q |

### NPC life and minds
| id | idea | sources | V | E | proof | lever | player | wave |
|---|---|---|---|---|---|---|---|---|
| N1 | Town at night: sleep, evening bar, shift change, off-duty drill and food, road camps | NL1-NL5, CB19, NL17 | 4 | M | M (stream town sign unread) | schedules | - | B |
| N2 | The weak read the room; a body on the ground; witnesses by role; "they are taking one of ours" | NL8, NL9, NL13, NL14 | 4 | S-M | U (events between NPCs) | dialogue packages | note | B |
| N3 | A broken squad does something; beaten bands go home to refit | CB13, RP R2 | 4 | S-M | U | packages, event | - | B |
| N4 | Carry your own: guard help, then retreat and downed pickup | OA 4.1, CB npc-connections | 4 | S-M | U (reader needed) | `brains` items | note | B |
| N5 | Faction temper: when each runs and what it does | OA 4.2 | 3 | M | M | data, Self | note | B |
| N6 | Vanilla memory: read it, then bonds, grudges, debts | NL10-NL12, RP R6, EC B6 | 4 | S-M | U | save read, remember | ASK for join offers | C |
| N7 | Tempers: personality by warband | NL7, RP R15 | 3 | S-M | R (default unknown) | personality refs | note | B |
| N8 | Event desk: the NPC's own dialogue decides for a module | NL15, EC A9 | 4 | S | U | runtime | - | C |
| N9 | Weather drives people in; hired swords rest | NL16, EW11, XS18, NL6 | 2 | S-M | U | data, runtime | ASK for hirelings | L |
| N10 | Disarmed pick up arms; chase give-up; fake sleepers; night knives | CB10, CB14, CB15, CB17 | 3 | M-L | U (task never run) | new task records | note | B (one at a time) |
| N11 | Faction habits and callers by one record; thin dialogue effects and events | EC B3-B6, IF2 | 3 | S-M | U | data | - | B |

### Body, combat, gear, races, recruits
| id | idea | sources | V | E | proof | lever | player | wave |
|---|---|---|---|---|---|---|---|---|
| B1 | NPCs splint: kits on squads that hold the job | CB1 | 4 | S | U (NPC use) | medkits | - | B |
| B2 | Medicine by rank and place; measure the fall-to-death window | CB2, CB4 | 4 | S-M | R (fate lines) | medkits | note | B |
| B3 | Veterans and gang hands come back with metal limbs | CB6, RP R5 | 4 | S | D | templates | - | A |
| B4 | Limb market follows the knife; surgeons buy limbs and prisoners; organ brokers feed harvest | CB7, XS8, MA T8 | 3 | S-M | M (Cut unseen) | vendors, Cut table | - | B |
| B5 | Crossbow roles by squad purpose; unarmed warbands; proof tokens | CB9, CB20, CB21, EC B4 | 3 | M | R | data | note | L |
| B6 | Armour has a price; natural hides; unarmed unlocks | CB8, CB12, CB20 | 4 | M | D | data | ASK | Q |
| B7 | Gloves clones; oversized plates | SG5, SG7 | 2 | S | R | wardrobe | ASK | Q |
| B8 | Astartes earned, recruit ladder by rank, hire contracts, flesh broker, training caps | RP R7, R8, R11, R12, R17 | 4 | S-M | R | data | ASK | Q |
| B9 | Recruits belong to places; join-after-defeat coverage; rivals see mod uniques | RP R9, MA T5, MA T11 | 4 | M | R | data, RecruitRace | ASK | Q |
| B10 | The world hires mercenaries | RP R10 | 4 | M | P (contract), following U | runtime | - | C |
| B11 | Rivals grow from their wins; the saved name and the taken item | RP R3, IF7, IF8 | 4 | S-M | U | runtime | - | C |
| B12 | Remnants merge; services survive their keeper; body price by race | RP R4, R19, R14 | 2 | S-M | U / R | data | - | L |
| B13 | Start squad meets rivals from its own world | MA T12 | 4 | M | R (lore) | synergy, Conductor | note | B |

### Ecology
| id | idea | sources | V | E | proof | lever | player | wave |
|---|---|---|---|---|---|---|---|---|
| K1 | Blood draws scavengers and eaters, travellers keep away | EW1, CB3, EW13 | 5 | S | D (strength unmeasured) | smell field, hunter packages | note | B |
| K2 | Prey where there are only people; audit which beast fights whom | EW3, EW6 | 4 | M | D | herd weights, relations | - | A |
| K3 | Herds real or silent | EW4, XS2 | 4 | S-M | M | Herds, Traces | - | C |
| K4 | NPC beast hunters; roaming workers on rich bad ground | EW5, EW16 | 4 | M-L | U | relations, roaming | note | B |
| K5 | Beasts older far from walls; a second season; unused creatures; camps; birds | EW9, EW10, EW7, EW8, EW14, EC B7 | 3 | S-M | R / D | data | - | L |
| K6 | Beasts raid fields; the knocked-out are food | EW12, EW15 | 3 | S | U | tasks | ASK | Q |
| K7 | Beast books lead to beasts | LE10 | 3 | S | R | arrival lines | - | L |

### Bases and the long game
| id | idea | sources | V | E | proof | lever | player | wave |
|---|---|---|---|---|---|---|---|---|
| H1 | Strongholds send people out and need feeding | BP3 | 4 | S-M | D | town roaming | - | A |
| H2 | A faction's buildings hold its own things | BP4 | 4 | M | R (fill rule) | item spawns | note | B |
| H3 | Boss trophies as milestones: audit the research chain, fix dead links | BP10 | 4 | S-M | R | tech, synergy | note | A |
| H4 | Others hunt the artefacts | BP9, XS14 | 4 | M | U (arrival) | data, RelicRace | - | B |
| H5 | NPC places visibly work | BP19 | 3 | M | M | Town | - | C |
| H6 | Walls held under attack (check after the turret repair) | BP6 | 2 | S | R | packages | note | L |
| H7 | Ancient books and cores out of town shops; readable research ladder | BP8, BP11 | 4 | S-M | D | data | decided 30.11 | Q |
| H8 | Raids by land, raid outcomes, boss death ends them, treaties lock them, hungry neighbours, culture judges buildings, visitors | BP12-BP16, FW13, XS15, XS17, EC B8 | 5 | S-L | R | campaigns | decided 30.11 | Q |
| H9 | Third-party base rules; hired guard prices | BP17, BP18 | 3 | S | D | data | decided 30.11 | Q |
| H10 | Chronicle of standing | BP20 | 2 | S | M | Rumors | - | L |

### Lore, text, feedback
| id | idea | sources | V | E | proof | lever | player | wave |
|---|---|---|---|---|---|---|---|---|
| T1 | Towns frozen by two inquisitors who are not placed | LE1 | 5 | S | D (unspawned counted alive: guess) | town states | - | A |
| T2 | Ilya, Kimura and Hikari: place the missing squad | LE5 | 5 | S | D (chain never run) | one resident or bar entry | - | A |
| T3 | Data bugs: consequences keyed to unplaced twins; items asked for that nothing gives | LE2, LE11 | 3 | S | R | synergy, death items | - | A |
| T4 | Word of the world: town changes, survivors' stories, written history, papers shown, new answers, captor voices | LE3, LE4, LE6-LE8, LE13-LE16, IF6 | 4 | S-M | D | dialogue | - | L (ADR 0008) |
| T5 | One cue per act; what became of those you met | IF1, IF5, XS ladder | 5 | S | U (bubble), M | runtime | - | C |
| T6 | Journal reaches the screen and concerns the player | IF3, IF4 | 4 | S | M | Rumors | - | C |
| T7 | Factions readable by sight (measure a save first) | IF9, CB18 | 4 | M | R | wardrobe, colours | note | L |
| T8 | Aftermath with living actors; refugees as prey, hunters to the battlefield | IF11, XS4, XS9, XS20, MA T4 | 4 | M | U (attack, arrival) | Traces | note | C |
| T9 | Hunger turns into gangs; the front changes who walks; a siege ends by hunger | XS1, XS13, XS12, ET7, MA HungerWars | 5 | S-M | P (spawn, hold) | Traces, model | note | C |
| T10 | Text-only: worn-by tooltips, camp fires, start rules | IF12, IF13, IF16 | 3 | S | D | data | - | L (hold) |

### Third-party adaptation not covered above
| id | idea | sources | V | E | proof | lever | player | wave |
|---|---|---|---|---|---|---|---|---|
| A1 | Reactive World successors get law, medicine, hunters, bars, street life | MA T6 | 5 | L | D | living | note | A |
| A2 | Rows for Kaizo, Rusty Raiders, Surgeons, Brotherhood, Oni, Dark Hive, small factions, caravans, limb benches (one writer per loop) | MA tables and conflicts | 3 | S-M | R | data | note | L |
| A3 | One "Salvage Parts" per body; robot-flagged animals butchered; rows for new races | MA T2, state | 4 | S | R | plugin, rules/salvage.json | note | C |
| A4 | Repair tasks, kits and limbs for robot squads | MA T15, OA skeleton_repair | 3 | S | R (NPC repair undescribed) | behavior | - | X for now |
| A5 | Weapon bonus and other lists that skip the Astartes; dormant queen, daemon and start content; Work for Cats | MA X2, X3 | 3 | S-M | R | data | ASK | Q |

### Engine enablers and module repairs
| id | idea | sources | V | E | proof | lever | wave |
|---|---|---|---|---|---|---|---|
| G1 | Reserved world states answer any runtime fact; script bridge on state change | EC D1, A10 | 5 | S per state | P (plugin override) / U | plugin, data | C |
| G2 | Count-only callbacks (clock, capture, squad life, campaign, base, theft) on one bus | EC A1-A7, D2, D3 | 4 | S-M | U | runtime | C |
| G3 | Knockout credit, squad persistence trace, senses, money and counters | EC C1-C6 | 3 | M-L | U | plugin | C |
| G4 | Panels, right-click verbs, overrides, save ledgers, extension-plugin fields | EC A8, A11-A13, B2, B9, D4 | 2 | M-L | U | mixed | L (verbs and combat fields ASK) |
| M1 | Slave owner read, knockout window, veterans, one "caught" reader, frame budget, relic check, ripple direction | OA R4, R6, R7, R9-R12 | 3 | S-M | M | runtime, plugin | C |
| M2 | Report prints growth per game day and data-only signs | RP R16, OA 6 | 4 | S | R | tools | B (before the playtest) |
| M3 | Doc lines that overstate; bounty 8,888,888 paying desk | OA 7, R13 | 1 | S | R | docs, data | L |

## 2. Done since the brainstorm (committed, not built, not seen in game)

| what | ideas closed | commit |
|---|---|---|
| Slot clones fit their boxes, with a build check | SG1 | c069e6b |
| Astartes, Flayed and Cannibal races wear what a Greenlander wears | SG2-SG4, MA X2 (armour half) | c069e6b |
| "Man the turrets" task gets its vanilla type back | CB16 | 264c9af |
| Vendor cash cap reaches unflagged shops | OA R3 | d5d4b2a |
| Animals are not prey | bug under XS4, MA T4 | 4ad74b1 |
| Brain items switched off singly; only guard help stays ready | OA 4.1 trap | d5794f3 |
| NPC hunger recorded as off | OA R8 | f761a4a |
| Per-item contraband, no banned restock, drug producers from data | OA R2 steps 1-6, part of E4 | 2373d08 |
| Bounty stage 1: road hunters arrest by tier | ADR 0013, hunter half of XS11 | e504677 |
| Stage 3: robbers take almost all cats, more looters | MA X4 (10 of 12 packages) | e7351bd |
| Stage 4: NPCs take the best weapon they carry | part of IF8 | fe827c0 |
| Stage 5: harvest and amputation of the defeated | ADR 0013 | c9066ef |
| Stage 7: street checks and a wall of 900 posters | ADR 0013 | f9eeba0, 639f9c8 |
| Castaway bounties; Astartes Elite part health; short creator race list | playtest word | c4d77e2, 64b1884 |
| Shek rumour no longer names a direction | OA R13 (part) | 224fe50 |

In progress: module reporting (OA R1, with the Elite gate line of R5); Astartes counted as humans in race-gated dialogue
(MA X1 / T1, RP R13; both sources ask for a line-by-line sort, and RP marks attack and chase lines as asked alone).
Still unwritten in ADR 0013: stage 2 (in L3), stage 6 (delivery and tracking, waits for an arrival proof), turf and market
wars of stage 8, covered face (asked first). Open from state.md: double "Salvage Parts" (A3).

## 3. Build queue

Waves say what can be written now (A), what waits for one sign of the first playtest (B), and runtime or plugin work (C).
Writing ahead follows the playtest word of 29.11; the build already carries many unread behaviour changes, so every item
keeps its own sign and nothing new may hide one. New records take fixed sids in the stream's registry; "new game" applies.

### Wave A: data only, NPC and world side, no unproven engine lever (in order)

| # | id | work | files and streams | check first | passive sign | V/E |
|---|---|---|---|---|---|---|
| A01 | T1 | Retarget or drop the conditions on Kanobus and Zonaras | rules/streams/lorefit.json, tools/streams/lorefit.py | who sits there; overlapping variants; lore check | matching override town after Valtena, Phoenix or Seta fall | 5/S |
| A02 | T2 | Give "Ilya and Kimura" one resident or bar entry in a United Cities town | rules/streams/fix.json, tools/streams/fix.py | walk the dialogue chain, token and join; lore check on the town | Kimura in a save; later the letter and the state | 5/S |
| A03 | L1 | Anti-slaver patrols in slaver biomes under the same leader states | rules/living.json `slavery`, tools/streams/living.py | biome weights | both platoons in one zone; former slaves far from the player | 5/S |
| A04 | W1 | Patrol copies of standing vanilla wars in shared border biomes (no runtime) | rules/living.json (new row), tools/streams/living.py | how often the pairs already meet; weight caps; lore check | both templates in one biome; one side's wounded with the other as last defeater | 5/M |
| A05 | W2 | After a leader falls: gated beasts, escapees and starving columns on his old ground | living `aftermath`, same files | species per region; third-party rows already doing it; lore check | gated templates in a save after the state turns | 5/M |
| A06 | W16 | Peer bands in rags as clones of the rival squads, fixed biome weights | rules/streams/fix.json `rivals`, tools/streams/fix.py | extend `rivals`, no second writer; save growth | the same named band types in two places in saves | 5/M |
| A07 | L5 | Galore targets get native bounties, wanted factions, wall posters (hunter packages only after the stage 1 sign) | rules/synergy.json, tools/streams/synergy.py, tools/streams/poster_wall.py | bounty sums against our tiers; duplicate posters | a Galore target wanted, carried or caged | 5/M |
| A08 | L4 | Bounties on slaver caravan bosses and anti-slaver patrol leaders | rules/living.json, tools/streams/living.py | bounties they already roll; never state-bearing uniques | a bountied captain caged in a town | 4/S |
| A09 | B3 | Metal or stumps on veteran, survivor and gang templates by faction and rank | tools/streams/traces.py, living `bars` | limb grade by place (concept rule 6) | veterans with limbs in bars | 4/S |
| A10 | E3 | Alive-condition of the faction boss on travelling trader squads without one | tools/streams/living.py or economy.py | only bosses the data already names | no such platoon in saves after the boss falls | 4/S |
| A11 | H3 | Every research item carrier is spawned somewhere; fix dead links | rules/streams/tech.json, tools/streams/tech.py, synergy `loot` | level-file placements before calling a link dead | audit shows no unreachable carrier | 4/S-M |
| A12 | H1 | Camps and forts send roaming squads to their home town | tools/streams/living.py (town roaming) | existing traffic; empty on purpose; per-region cap | squads of that home town far from it | 4/S-M |
| A13 | K2 | Herd weights where the species already belongs; relation audit of beast factions | tools/streams/living.py, fix relations | per-species vanilla table; pets stay with owners | herds among those regions' squads | 4/M |
| A14 | E5 | Travelling copy of the tax collector squads with a money item | tools/streams/living.py | its dialogue away from town must not charge the player (else Q) | such platoon with cats in a save | 4/S-M |
| A15 | E4 | Town production derived from placed buildings and trader lists | tools/streams/stock.py, rules/conductor_world.json (after 2373d08) | towns without buildings keep a floor | mine town restock shows metal | 4/M |
| A16 | L2 | More road entries for inquisitors under existing states | tools/streams/living.py | share of travellers near Holy land | inquisitor platoons in Holy biomes | 4/S |
| A17 | T3 | Skip or repoint unplaced bosses; death items for asked-for heads | tools/streams/synergy.py, living.py | match placed twins one by one; sid keys stay | build counter; item in a save | 3/S |
| A18 | W10, W11 | Reachability audit of campaigns (build check) and relation table check; fix only NPC-side faults | tools/streams/fix.py, tools/world_audit.py | vanilla pair values; twins | build report; campaigns of those ids in saves | 3/S |
| A19 | A1 | Living rows for Reactive World successor towns and factions (largest, last) | rules/living.json, tools/streams/living.py | coverage list first | successor towns with the rows' squads and talk | 5/L |

### Wave B: one proof from the first playtest, then build

| order | id | the proof: sign to read | unlocks |
|---|---|---|---|
| 0 | M2 | tool only: report reads growth and data signs from saves (write before the playtest) | reading every row below |
| 1 | W4 | "campaign: triggerCampaign ok" or an active campaign in WAR_SAVESTATE | W6, W8, W9 |
| 2 | W3 | a town's `replacementTown` is ours after a logged change | W3 data completion, L9 |
| 3 | N4 | a town guard carrying one of his own (write the reader) | retreat pickup, then downed pickup; never two new carriers at once |
| 4 | E6, L6, W13, H4 | a sent persistent squad closer to its target in two saves, then standing there | escapees, visits, relic parties, escorts |
| 5 | K1 | squads that already carry the smell value or hunter package found at fresh bodies | negative values for traders, positive for looters and packs |
| 6 | B1, B2 | a splint on a non-player body or a spent NPC splint kit; "fate:" outcomes | splint kits; kits by rank |
| 7 | N1 | KMM town variant as a resident squad's current package at night | night, bar and watch schedules |
| 8 | N3, N2 | package and place of a beaten squad in a later save; NPC reaction lines or alarms | refit package, rout lines, witness and body packages |
| 9 | L3 | a "street" or road line firing between NPCs and an NPC carried or caged after it | stage 2, inquisitor lines |
| 10 | W7 | a bridge state line ("weak" on) and the gated squads in the save | crisis, splinters, opportunists |
| 11 | W9 | any campaign instance traced | death and jail triggers, vendettas |
| 12 | L10, L8 | the vanilla shop collection line in a town; who sits in which cage | racket copies; prisoner lists |
| 13 | B4 | a Cut line with its reason in debug.log | organ brokers, surgeons, limb stock |
| 14 | N5, B13 | "flee ... by data" lines still right on this build | temper batch; start rivals as separate batches |
| 15 | H2, E9, N7 | save read: container contents, NPC purses over days, traits on spawned NPCs | building loot, wages, tempers |
| 16 | N10, N11, K4 | one test record per task type, nothing stacked | each its own batch |

### Wave C: runtime and plugin

| order | id | work | touches | needs first | sign |
|---|---|---|---|---|---|
| 1 | in progress | module reporting | KMM_Gov, tools/session_report.py | - | tries and last block reason per module |
| 2 | T5 | one cue per module act; fate of those you met | Cut, Traces, Nemesis, Rumors | "fate:" lines seen | cue line beside the act line |
| 3 | T6 | journal filter, repeat folding, channel read-back | KMM_Rumors, Conductor | - | VISIBILITY line, read-back line |
| 4 | M1 | repairs: slave owner, "caught" reader, veterans filter, budget | Self, Outlaws, Cut, Traces, Veterans, Stock | reporting | per repair (OA R4-R12) |
| 5 | K3, W5 | herd and war news only with a real squad or engine effect | KMM_Herds, Conductor | - | every journal line pairs with the save |
| 6 | T9 | starving gangs near hungry towns, then front tiers, then siege by hunger | KMM_Traces, Conductor | Traces spawn sign | starving platoon during a shortage |
| 7 | E1 then E2 | prove one price path, then real caravan cargo | Traces, Stock, Conductor | trade window read | "shown x1.30"; cargo in a caravan's packs |
| 8 | G1, G2 | world-state bus; count-only callbacks | kmm_bridge, new subscribers | first-call locks | callback counters |
| 9 | T8, E6 | prey list (caravans, refugees), scavengers to battlefields, road closures | Traces, Predators | attack on a target seen | hunter platoon at the target |
| 10 | W8, W12 | emptied town contested; losses shrink factions | Siege, Conductor | siege and prosperity read | siege.log owner change |
| 11 | B11, B10, N6, N8 | rivals grow and carry trophies; mercenaries hired; memory; event desk | Nemesis, RecruitRace | before/after probe on one NPC | save: skills, contract, memory entry |
| 12 | A3 | one salvage entry per body | KMM_Native, rules/salvage.json | - | one menu entry (playtest sees it) |
| 13 | L14, L16, H5, G3 | real slave chains, hunter after robber, working places, plugin traces | several | arrival proof | per item |

## 4. Questions for the playtest word: decided 30.11 (playtest: "decide all development questions yourself"; ADR 0016)

World and NPC side is widened; nothing the player can do is taken away; third-party base rules stay.
The lead's decisions of 29.11 further below (numbered 1-56) agree with these and stay the record for their numbers.
1. Raiders of the land the base stands on: yes, the place decides whom you defend against (H8).
2. A gang's raids stop while it has no chief; a successor takes them up again (ADR 0014), not "forever" (H8).
3. Raid outcome stays: winners carry goods or prisoners, the beaten may come back (H8).
4. A pact stops that faction's raids for its term: yes, built (stream-base-raids.md; vanilla tax visits stay outside).
5. Starving neighbours come for the base's food and stop when fed: yes (H8, hunger world).
6. Traders and guests visit the base; a visit can end in a fight: yes (H8, E13).
7. Cultures condemn buildings they ban at home: yes, as relation and visit reactions (H8).
8. Ancient books and AI cores leave ordinary town shops; a few lawless or tech dealers keep them dear: yes (H7).
9. Research tree: dead and doubled entries repaired, soul crystal costs on one scale; nothing removed (H7).
10-13. Third-party base rules (crop speed x5, full refund on dismantling, turrets at research 3-5, recipes, food values,
   squad limits 256/50/20): kept; they are the player's possibilities and show no proven harm (H9).
14. Guard hire prices match their dialogue lines: yes (H9).
15. Building prices of vanilla factions raised x10-20 by a mod: one scale with the mod towns (H9).
16. Traders pay less for a flooded good, more for a scarce one: yes (E10).
17. Food and medicine brought to a needy town raise standing with its faction: yes (E10).
18. Over-generous faucets (escort, bones, bank cashier) trimmed to the economy scale after checking their conditions (E11).
19. The bank is closed to the wanted and to those at odds with the United Cities: yes (E11).
20. Every extortion and toll on one ladder of sums with one shared pause: yes (E11).
21. Escort pay follows real caravans and the road's danger: yes (E12).
22. Flat places get their own prices; fences only in lawless places and the underworld: yes (E13).

Second pass (same rule, 30.11), the rows still marked ASK in section 1:
- W14 service raises rank in the great powers; L11 patrols free their own from cages; L13 ransom, guard bribes, mob justice,
  bar snitches, thieves' guild cover; L17 flotsam writings are forbidden books; L18 a robbed town stays wary; E14 a late
  money sink; B7 glove clones and oversized plates; B9 recruits belong to places, join after defeat, rivals see mod
  uniques; A5 weapon lists that skip the Astartes: yes (dormant queen and daemon content stays closed, as decided 29.11
  below; Work for Cats is a third-party .ini, not changed).
- L12 Holy cages put heretics to death, keepers beat captives: yes under one law (ADR 0013), the player's people too, but
  only after days in the cage, so a rescue or an escape stays possible.
- K6 beasts raid fields and eat the knocked-out: yes under one law.
- B6: natural hides and unarmed unlocks yes; a new cost of wearing armour no (it changes how the squad wears gear).
- B8: Astartes earned, recruit ladder by rank, hire contracts, flesh broker yes; training caps no (they take growth away).
23. Are costly repeatable base upgrades needed as a late money sink? (E14)
24. Should a town where you were caught stealing stay wary for some days and refuse stolen goods? (L18)
25. Can the Holy guard catch your fleeing fighters on the roads more often? (L7)
26. Can patrols that free their own from cages also free your prisoners? (L11)
27. Can a holy fortress execute your fighter in a cage? (L12)
28. Can the jailers of cannibals and slavers beat your captive fighter, up to death? (L12)
29. Should a captor offer a ransom in money for your fighter? (L13)
30. Can a guard be bought off in poor towns? (L13)
31. Should the residents of lawless towns beat and jail thieves themselves, yours included? (L13)
32. Should informers in bars raise the alarm on recognising your wanted fighter? (L13)
33. Should thieves guild members be protected from town bullies and extortioners? (L13)
34. Can guards take your fighter to jail for found rebel papers, as for forbidden books? (L17)
35. Can slaver caravans take your fighter out of a police cage? (L8)
36. Can a covered face hinder recognition of your wanted fighter? (ADR 0013)
37. Can NPCs cut organs and limbs out of your downed fighters, as they do to each other? (ADR 0013 stage 5)
38. Forbid the organ extraction menu on own and friendly characters? (state.md, A3)
39. Give armour with only bonuses a penalty so that gear choice costs something again? (B6)
40. Give shell-less beasts natural armour so that weapon choice against them matters? (B6)
41. Restore the vanilla unlock levels of unarmed moves? (B6)
42. Return part of the bracers to the empty arm slot at the price of moving armour out of the body slot? (B7)
43. Should free Astartes recruits be guarded so that they have to be won back? (B8)
44. Should the price and terms of hiring mod recruits depend on their strength and place? (B8)
45. Are hired-guard contracts needed where there are none now, and a slaver who lets you choose people for sale? (B8)
46. Limit the training machines added by mods so that growth comes mostly from fights? (B8)
47. Can the set of available recruits change by town, by faction and after a fight with you? (B9)
48. Should people you rescued later offer help or to join the squad? (N6)
49. Can service to a great faction raise your rank and change how guards treat you? (W14)
50. Revive the dead campaigns that are aimed at your squad? (W10)
51. Can beasts come to your fields and eat the crop? (K6)
52. Can predator packs finish off your unconscious fighters? (K6)
53. Should mercenaries that you can hire also get the marching formation? (OA 4.1 `formation`)
54. Open the way into the world for hidden content (hive queens, daemons) and let weapons with a bonus against humans work on Astartes? (A5)
55. Should mercenaries hirable in bars rest and sleep instead of standing on post all the time? (N9)
56. Adjust the pay for hire work from the third-party plugin to the incomes of the rest of the world? (A5)

### Decisions on the questions (playtest word 29.11: "decide the questions yourself, logically")

The questions above stay as the record. Rules used: the player is one squad among many and the same world rules reach
them; the land presses, nothing aims at the player; the game's own settings and third-party tuning stay put (ADR 0011
step 3) unless a fault is proven; each yes is built in its wave with its own passive sign, one unproven batch at a time.
- Yes, built when its lever is proven (wave B/C): 1 raiders of the base's own land, 3 outcome of a raid persists, 4 a pact
  stops that faction's raids for its term, 5 hungry neighbours come for food and stop when fed, 6 visitors and guests,
  7 cultures judge forbidden buildings, 14, 16, 17, 18 (after checking conditions), 19, 20, 21, 22, 23 (late money
  sink), 24, 25, 26, 27 (rare), 28, 29, 30, 31, 32, 33, 34, 35, 36 (covered face), 37 (rare, equal rules), 43, 44,
  45, 47, 48, 49, 50 (only campaigns that can be reached), 51, 52, 53, 54 (bonus weapons act on Astartes; hidden
  queens and demons stay closed), 55, 56 (aligned to the world's income), 8 (relic-grade books and cores leave shops,
  ruins give them), 9 (soul crystal prices recomputed, later).
- No, leave as it is: 10 crop speed, 11 full refund, 12 third-party turrets, 13 recipes and squad limits, 39-42 armour
  and unarmed move tuning (changes how the player's squad fights and wears gear; no fault proven), 46 trainers.
- Playtest word 29.11 over the decisions: freedom over sanity. 38 is reversed: the organ and salvage menu stays on own and
  allied characters, and the player gets the same specific-limb cut the NPCs have (a verb on a downed character, same
  rules and risks as for NPCs). Capabilities are not taken away on a hunch.
- Level the price scale of modded cities (15) only in the final price audit, towards the installed vanilla scale.
Q2 (a dead gang chief ends its raids) is answered by ADR 0014 and 0015.

### Ideas noted from a public mod page (an NPC AI rework; its file was not read, nothing is copied)
Check in our data first; if the vanilla records show the same gap, do it with our own records: gate guards and town police
walk back into town instead of standing outside; shop and bar guards keep a day (post, sit, tire in the evening, sleep);
guards treat and carry the unconscious to beds; more NPCs sleep by night or day; the vanilla fault where noble guards kill
slaves at slave camps; hungry or unarmed raiders pick up weapons (ours: NPCs wield the best carried weapon).

## 5. Refused or blocked

| item | state | reason |
|---|---|---|
| Surrender, mercy, consequences of a finishing blow, killer events (incl. use of C2 credit for it) | refused | no engine action or event |
| Scaling to the player; squads made only for the player; raid size by base (ADR 0012) | refused | concept rules 2, 6 |
| Tribute demanded by the player's wealth or town level (XS16) | blocked | sits inside refused scaling and ADR 0012 |
| Alliance campaigns, tribute campaigns for every faction, an heir to a dead boss | refused | audit of 27.11 |
| Ore depletion; night windows to make nights stronger; attacker slot count; vanilla combat returns; weaker Astartes; damage, limb recovery, hunger settings | refused | refused list, ADR 0008 amendments |
| Logic over the player's orders; wages, morale or desertion for the player's squad | refused / only on the playtest word | orders have priority; no vanilla lever |
| Runtime construction, scripted gate breaking, owning a captured city | not proposed | no proven call, save risk |
| Radar or map markers of NPC squads, new sound, loading tips | not possible | no data field, or makes the player the centre |
| Own family model, own day schedules, trial scene, per-town law, law for free factions | not proposed | own world model or no engine object |
| Famine, plague or season-of-war world states; invented raids or camps; content of excluded mods | not possible | the engine has no such state |
| Forced zone activation, constructor overrides, unloaded platoon writes by offset, `addSmell` | blocked | crash or save risk |
| Weather model for unloaded regions (XS18) | blocked | gate step 1 fails |
| Night knives, fake sleepers, new tasks on unused types | held in B | never run; crash or idle squad |
| `gate_open`, `skeleton_repair` (MA T15), cruelty swaps, animal pack flee 0.65 | held / dropped | against P5, NPC use undescribed, swaps lose goals, contradicts ADR 0010 |
| Eyes and neck for skeletons, resized hats and belts, editing the extra-slot plugin | not recommended | design of the mods |
| Animal bounties; lairs changing hands on a beast's death | blocked | no data support |
| Delivery of captives to police and tracking (ADR 0013 stage 6) | blocked | arrival of a sent squad never seen |
