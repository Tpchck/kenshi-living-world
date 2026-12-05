> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Roadmap 01.12: how far the end is (read-only)

Inputs: docs/ideas/synthesis.md section 1 (111 ids), docs/state.md, docs/decisions/README.md, ADR 0016, map_audit_A/B/C.md
(this folder), git log since 29.11 up to 0892384 (01.12 13:14), docs/vanilla (map.md, gameplay-pipeline.md, ref/*).
Installed: up to c9401d6 (01.12 13:01). Committed after the install, not installed: 4694989, ddf94a2, 7381fde, 42e0389,
c3f2891, 0892384.

Status keys: BUILT (commit) = written and committed, not yet confirmed in game unless said; PARTLY = part built, the rest named;
DUP = vanilla already does it (file:line); REFINE = vanilla has the lever but thin, refine it (no new system);
OPEN = nothing written; DROPPED = removed by a decision. Lever: D data, P proven runtime, U unproven engine behaviour.
AP = docs/vanilla/ref/ai-packages-data.md, NB = ref/npc-behaviour.md, FW = ref/factions-world.md, EB = ref/economy-base.md.

## 1. Item table

### World, factions, war
| id | status | evidence / what is left | vanilla ref | left: lever, size, owner |
|---|---|---|---|---|
| W1 | BUILT | 6ec047a frontline `wars`; cut to the Border Zone pair by lore check 3ac2c32 | | |
| W2 | BUILT | 6ec047a frontline `fall` + living `aftermath` | | |
| W3 | PARTLY | scavengers, conquerors' caravans on vanilla variants 69dcba9; own-faction patrol templates a58d79e; own ws_set flip unproven | FW:117 version choice | D, M, stream elite; waits for the ws_set sign |
| W4 | BUILT | Siege module (410f9dc 19.11, triggerCampaign); proof only | | sign in section 3 |
| W5 | BUILT | 3a541f7 | | |
| W6 | DUP | winners occupy: "campaign victory occupy town" 97241, "hostile occupy town" 96451 (SIG_OCCUPY_CONQUERED_TOWN) | AP:379, AP:412 | |
| W7 | BUILT | 1e1e9be, e6e66cd, eb0e2f0 (GangFate, ADR 0014/0015) | | |
| W8 | DUP | passing bandits conquer towns (game option) + occupy packages; Siege stays as written, no growth | NB:167-169, AP:412 | |
| W9 | DUP | retaliation campaigns after named leaders; rescue raids after a kidnapped Queen; NPC vendettas = Nemesis | FW:152, FW:119, map.md:78 | |
| W10 | BUILT | 71310a5 campaign audit | | |
| W11 | BUILT | 71310a5 relation audit | | |
| W12 | DUP | heavy losses make a faction or town show fewer squads | NB:148-149 | |
| W13 | DUP | wandering squads reach a town, shop, relax at the bar; WANDERING_TRADER, TRAVEL_TO_TARGET_TOWN | NB:152-154, AP:120-122 | |
| W14 | DONE (data) | a8985ee +1 rank on a bounty hand-in; nothing reads it, no lowering (audit B b2) | | D, M, living `rank` + street/carriers (FACTION_RANK condition) |
| W15 | DROPPED (no data; ally ripple) | reputation talk between rivals | | D text, S, Rumors/dialogue (low) |
| W16 | BUILT | d9c2087 `rivals.peers` | | |

### Law, crime, slavery
| id | status | evidence / what is left | vanilla ref | left |
|---|---|---|---|---|
| L1 | BUILT | 6ec047a antislaver patrols | | |
| L2 | BUILT | 6ec047a inquisitors | | |
| L3 | BUILT | e504677 road hunters, 357608b carriers, street `chance_npc`, a8985ee mob; slavers taking the downed is vanilla | NB:25, NB:37 | |
| L4 | BUILT | d3f6b59 (stream-wanted A08) | | |
| L5 | BUILT | d3f6b59 (Galore targets already had native rewards; two added) | | |
| L6 | DUP | "Escaping slave" packages travel out on SIG_OUT_OF_DANGER; nomads do not report escapees | AP:239, AP:389, NB:33 | |
| L7 | DROPPED | lore check 01.12: the template (Bandit Variety, not vanilla) is already a Rebirth resident (housemate of the garrison 49395), with no faction link and no data for roaming | docs/ideas/law-crime.md:51 | D, S, living `frontline` |
| L8 | DUP | police pass caged people to slavers in slaving lands; slaver caravans gather from export towns | NB:25, NB:157-159 | |
| L9 | DONE (data) | escaped slaves at the 6 vanilla slaver camps whose master fell 69dcba9 | FW:80, FW:132 (vanilla overrides after Longen/Tinfist) | D, M, stream elite/lorefit; U until ws_set sign |
| L10 | BUILT | c82df06, 14984ff, Outlaws racket; rackets confirmed in game (state.md) | | |
| L11 | BUILT | ea87585 Shek patrols free the caged | | |
| L12 | DONE (data) | 97900 is already the measured-rate task (enum 282); Holy death dropped by the lore check (Holy Nation enslaves, KILL is a cannibal task) | ea87585 cannibal eating (only 1531903; 42e0389 skips packages with the vanilla kill); no day gate, no Holy death | gate = EAT_A_RANDOM_CAGE_OCCUPANT_MEASURED_RATE AP:219; Holy = KILL_A_RANDOM_CAGE_OCCUPANT AP:225; beating on escape is vanilla NB:13-14 | REFINE, D, S, living `wardens` (cannibals) + stream town (Holy keepers) |
| L13 | PARTLY | guild cover closed as vanilla (Shinobi rank, c74c407); ransom = bail probe line f910c21 (U) | bribe lines exist, honourable guards refuse NB:68 | D, S-M, living street; ransom = bail window probe (U) |
| L14 | DONE (KC.WAR.backed) | chronicle tells only real slave chains | | P runtime, S, Conductor chronicle (text side) |
| L15 | CLOSED (no give-item action; barmen and boards sell leads) | bar informer sells a lead | | D dialogue, S-M (low) |
| L16 | BUILT | assassins with a named target 1e5e977 (avenge, bounty 20000+, captured town) | | U (arrival), M, Traces |
| L17 | DROPPED | ADR 0016 "Removed: Moll letter contraband"; stream-living.md:110 (zero value) | | |
| L18 | BUILT | 14baec9 heat + fence flip, 7381fde real fence keeps buying, a7057a9 wary shops | | |

### Economy and trade
| id | status | evidence / what is left | vanilla ref | left |
|---|---|---|---|---|
| E1 | BUILT | Stock price_x through TGM, town price probe 5782c7e; proof missing ("shown x1.30") | | sign only |
| E2 | DUP | Guild caravans carry 45-50 items restocked daily; model cargo stays model | EB:95 | see repair R2 |
| E3 | BUILT | 07a0923 roads.masters | | |
| E4 | BUILT | 07a0923 production from buildings | | |
| E5 | BUILT | 07a0923 roads.taxes | | |
| E6 | BUILT | road hazard memory, caravan wait and escort 1e5e977; routing around not done (road_plan) | samurai escort travellers NB:20 | U (arrival), M, Traces/Conductor |
| E7 | DUP | LOOT_THE_DEAD on 14 packages; NPC selling of loot unproven, not pursued | AP:166 | |
| E8 | CLOSED (culture shop lists, T-009 step 3) | local smiths: stock by land (T-009 overlap) | | D, M, economy.py vendor lists (+weapon_share read) |
| E9 | BUILT | 799d5ba purses by wealth, f38cac9 fixed purses | | |
| E10 | BUILT | 9ac80ce | | |
| E11 | DONE (data) 22792c3: 13 vanilla pay dialogues carry the pay script; | faucets e900189, bank d8f7f07, ladder 412623a/c84893c, min 500 cats 4694989, debt exempt a7bdd89; vanilla payments (tax, tribute, toll dialogues) never reach KC.PAY.credit (state.md Next 2; audit C last row) | | U ("run lua script" on a pay line), M, Conductor_World + payscript.py + base_raids |
| E12 | CLOSED 01.12: escort pay lines are gated by the player's money only, no dialogue condition reads a region; cap e900189 stays | escort payout capped e900189; pay by road danger and real caravans not done | hire/escort prices EB:292-297 | REFINE, D, S, fix_income (fix hub) |
| E13 | DONE | flat-place prices Cult, Machinist, ashland c74c407 | | D, S, living `prices` |
| E14 | BUILT | f28c8f0 five repeatable researches | | |

### NPC life and minds
| id | status | evidence / what is left | vanilla ref | left |
|---|---|---|---|---|
| N1 | REFINE | native routine hooks log-only (rules/features.json:12 routine_bias false); drive bias on 0892384 | "addon- night shifts" 14461 GO_HOME_AND_GO_TO_BED@23-8 AP:288, sleep windows AP:660-699, shops close at night NB:15 | D, S-M, stream town: night-shift addon on resident packages lacking one |
| N2 | BUILT | Self `avoid` (weak read the room), a8985ee mob, 42e0389 brains `civil_witness` | civilians alarm NB:113-133 | |
| N3 | DUP | "Retreat and refresh" SIG_SQUAD_NOT_INTACT; RETREAT_HOMETOWN 23 packages | AP:437, AP:173 | |
| N4 | BUILT | 42e0389 brains items reach the build (vanilla FIND_AND_RESCUE tasks attached) | AP:156-159 | not installed |
| N5 | DONE (U) | flee ratio only from data, Self reads it (no own number); beast tier; temper paused (stash 27.11) | FACTION run away ratio (data) | P, S, KMM_Self.lua |
| N6 | DUP | "you saved my life" joins, freed slaves join by personality; grudges = Nemesis | EB:278, EB:283 | |
| N7 | VANILLA 02.12 | the engine rolls a personality for characters without a link (163 in saves, 7 tags; docs/vanilla/ref/npc-behaviour.md) | NB:68 | D (default unread), S, traces/wardrobe identity |
| N8 | OPEN | event desk | | U, S, Diplo (low) |
| N9 | DROPPED | 2c7ffc4 weather has no data lever; hireling rest goes with N1 | | |
| N10 | PARTLY | fe827c0 best carried weapon; night knives, fake sleepers held (synthesis.md:378) | | held |
| N11 | CLOSED (no habit outside the engine) | faction habits by one record, thin dialogue effects | | U, S-M (low) |

### Body, combat, gear, races, recruits
| id | status | evidence / what is left | vanilla ref | left |
|---|---|---|---|---|
| B1 | BUILT | wardrobe medkits (dd908d7 25.11), 05edcf8 healing lines | JOB_MEDIC 113 packages AP:162 | |
| B2 | DONE (kits); fall window unmeasured | kits by rank `medic_min`; fall-to-death window not measured | | R save read, S, tools |
| B3 | BUILT | d9c2087 | | |
| B4 | BUILT | bc882c2 flesh shop, cyber stream, c9066ef harvest | | |
| B5 | DONE (crossbow roles; proof tokens closed, CB21) | unarmed warbands e98b027; crossbow roles, proof tokens not done | | D, M, wardrobe (low) |
| B6 | BUILT | e98b027 unarmed level; hides DUP (2f4d0e7: vanilla part health covers them); armour cost refused (ADR 0016) | | |
| B7 | BUILT | e98b027 glove clones, aad75fa bracers; plates blocked (name not found) | | |
| B8 | PARTLY | R12 probe line f910c21 (U) | | D (R7) S-M; U probe (R12) S; recruits.py |
| B9 | PARTLY | f5cb2ad coverage T5, audit R9; T11 RecruitRace sees mod uniques written (rivals names file + eligible), unproven in game | | P poll + setFaction probe sign, S, KMM_RecruitRace.lua |
| B10 | BUILT | RecruitRace mercenary watch, setContractJob (recruitrace.md:26) | | |
| B11 | BUILT | Nemesis growth (nemesis.md:22), fe827c0 | | |
| B12 | DONE | remnants join 1e1e9be, services outlive keeper f23b705; body price by race is vanilla | EB:283 slave price x race factor | none left |
| B13 | DROPPED | lore check 01.12: the Castaway Hub rivals went on 26.11 (castaway.py:1-8), no world is named in data; start squad meets rivals of its own world | | D, M, castaway/fix `rivals` + lore check |

### Ecology
| id | status | evidence / what is left | vanilla ref | left |
|---|---|---|---|---|
| K1 | DONE (data) | addSmell forbidden; vanilla blood hunting exists on 2 packages | HUNTING_BLOODSMELL AP:224, AP:464-465; ingame-instructions.md:71 | D, S, behavior stream (attach the vanilla task to carrion and pack predators) |
| K2 | BUILT | 07a0923 roads.herds, 42e0389 land legs | | |
| K3 | BUILT | 3a541f7 | | |
| K4 | DONE b1e4fb3 (hunters only; relations live in the save: new game) | NPC beast hunters (relations from hunter factions to wildlife factions, ecology-world.md:80-82); roaming workers dropped by the lore check 01.12 (node use away from towns unproven) | | D relations + roaming, M, fix relations; U effect |
| K5 | DONE (data) | six unused wild squads placed bccb8cd | | D, S-M (low) |
| K6 | BUILT | (b) wolf patrol eats KO bodies c74c407 (U) | EAT_A_RANDOM_KO_BODY 0 users AP:221 | U probe, S, living |
| K7 | DONE (Vain foulhound; other books have no spawn) | beast books lead to beasts | | D text, S (low) |

### Bases and the long game
| id | status | evidence / what is left | vanilla ref | left |
|---|---|---|---|---|
| H1 | BUILT | 07a0923 roads.holds | | |
| H2 | BUILT (data) | fill rule read 705d81a, a2b84bc; homes stock the culture shop list (stream-economy.md); house loot x2 71e11bd, ruin loot x1.5 aad5565; item spawns fields wait for a save town | | D (fill rule unread), M, loot_places.py |
| H3 | BUILT | d3f6b59 research links | | |
| H4 | BUILT | 1aaedb3 relic expeditions, RelicRace | | |
| H5 | BUILT | Town "a town at work" (town.md:22) | | |
| H6 | DUP | turret tasks; "Man the turrets" type restored 264c9af | AP:88 | |
| H7 | BUILT | d8f7f07 | | |
| H8 | BUILT | 4ee55d7 land/chief/outcome, 235e2ab, a7057a9 pact, c84893c; items 5-7 DUP (a7bdd89, base-neighbours.md:95) | EB:250-268 | |
| H9 | BUILT | d8f7f07 guard hire, e900189 house price scale | | |
| H10 | CLOSED (standing already in Rumors) | chronicle of standing | | P text, S, Rumors (low) |

### Lore, text, feedback
| id | status | evidence / what is left | vanilla ref | left |
|---|---|---|---|---|
| T1 | BUILT | 71310a5 | | |
| T2 | BUILT | 71310a5, 3ac2c32 | | |
| T3 | BUILT | d3f6b59 (stream-wanted A17) | | |
| T4 | DONE (papers rumours) | word of the world: survivors' stories, papers, captor voices | | D dialogue, M (ADR 0008: last) |
| T5 | DONE (met weight; acts already cue) | one cue per act; fate of those you met | | P (`say`), S, Cut/Traces/Nemesis/Rumors |
| T6 | DONE (daily on-screen echo) | Rumors visibility (T-015 L1), 88aae62; channel read-back not done | | P, S, KMM_Rumors |
| T7 | DONE | Bar Thugs own the Iron Dome already, Cyber Punks only the shared dustcoat | | R save first, M, wardrobe (low) |
| T8 | DONE (U) | f23b705 refugees, 4ad74b1; columns and caravans as prey, carrion packs 59168db; hunters to battlefields = LOOT_THE_DEAD; refugee package vanilla | AP:166, AP:386 | U (attack/arrival), M, Predators |
| T9 | BUILT | fd130d5, f23b705, frontline `hunger`; siege by hunger DUP (starving bandits stay as occupiers) | NB:44-45 | |
| T10 | PARTLY | item lines (craft culture, wearers) a58d79e; camp fires wait for a count of camps without fire; start text held (ADR 0008) | | D, S (hold) |

### Third-party adaptation; engine and repairs
| id | status | evidence / what is left | vanilla ref | left |
|---|---|---|---|---|
| A1 | BUILT | 571add9 successor rows (stream-living.md:137) | | |
| A2 | DONE (five wealth rows) | rows for Kaizo, Rusty Raiders, Surgeons, small factions | | D, S-M (low) |
| A3 | BUILT | 445d72a | | |
| A4 | DONE (robot kits and limbs) | 42e0389 brains `skeleton_repair`; kits and limbs for robot squads not done | | D, S, cyber stream |
| A5 | DONE 01.12: Work for Cats wage 6-60 cats an hour (was 20-200; workshop ini, backup in backup/third_party; a mod update restores it) | 2f4d0e7 weapon bonus on Astartes; dormant queen/daemon content stays closed (931919f); Work for Cats wage now allowed (memory 01.12 "any files", backup) | | D third-party .ini, S |
| G1 | BUILT | Bridge, plugin ws override; ws_set on our states unproven | | sign |
| G2 | DONE (U) | worker-thread hooks f2980e6, 147a84a; count-only bus 4bef3b1 (27 keys, hot ones off; sign `hookbus day:`) | | U, S-M, KMM_Gov.lua (hub) |
| G3 | PARTLY (U) | KO window proven 30.11; native 2.12.0 ce5e75f: knockout credit, persistence trace, money hooks (sign `PROBE trace_*`); senses off (hot threads); C6 not done | | U plugin, L |
| G4 | PARTLY | player limb verb 775671c; panels, verbs, ledgers not done | | U, L (low) |
| M1 | BUILT | 86def32, c9d8fcf | | |
| M2 | BUILT | 4276b99, c4d415a | | |
| M3 | DONE | absurd bounty scaled e900189; doc lines match the data a58d79e | | docs, S |

### Repairs from today's map audits (not synthesis ids)
Fixed since the audits: Dust demand visit and tax ws filter and contraband factor (4694989), sea mask and fence (7381fde),
beggar and cannibal doubles, face check needs a perceived bounty, herd legs, brains on (42e0389), veterans/castaway docs.
| id | left | ref | lever, size, owner |
|---|---|---|---|
| R1 | KEPT 02.12 (more possibilities: our world may end them, the fall feeds T8 aftermath); four factions vanilla never wipes (Berserkers, Band of Bones, Anti-Slavers, Flotsam) can go extinct | rules/gang_fates.json:5 `never: []`; FW:120 | D, S, gang_fates |
| R2 | DROPPED 01.12: the Conductor cannot read vanilla world states (ws_get sees only ours) and a data death state costs ~0.55 s per load at FREEZE GUARD 151/160; model Guild/Slave Traders caravans may outlive Longen and the masters (unverified; conductor_world.json:22720 names Longen) | EB:95, FW:85 | P, S, Conductor Econ ROADS |
| R3 | DONE 22792c3 (claim, tax, mined hooks, params and rumour removed); ore claim and ore tax are dead paths since Ore was retired (owner's removal: close every path) | audit B b1; KMM_Conductor_Sync.lua:345-390 | P, S, Conductor |
| R4 | DONE bda4287 (enemy offer at 3x); pact offered only by 13 leaders and only to non-enemies; may reach no criminal player | audit B b4 | D, S, base_raids/diplo |
| R5 | DONE (disguise: condition 40 only, since 01.12; covered face: no dialogue condition reads a worn hat, so the street check cannot see a mask; unsupported in data, see docs/ideas/face-cover.md) | audit B section 3 | D, S, street.py |
| R6 | DONE b1e4fb3, bda4287; docs: cyber stream row missing in docs/modules/README.md; flee.json 56 vs doc 149; diplo.md Duplicates empty; map premise "one attacker" vs installed 5 | audit A b4, c1; audit C | docs, S, README hub |

## 2. Counts
| status | n |
|---|---|
| BUILT | 50 |
| PARTLY | 25 |
| DUP-VANILLA | 12 (plus DUP parts inside B6, B12, E13, H8, K6, T8, T9) |
| REFINE (vanilla lever) | 4 (L7, N1, N7, K1; plus the refine parts of L12, E12) |
| OPEN | 18 |
| DROPPED | 2 (L17, N9; plus dormant content of A5, held parts of N10) |
| total | 111 |
Remaining work = 18 OPEN + 4 REFINE + the left part of 25 PARTLY (about 14 of them hold real work) + 6 repairs: about 42 pieces,
most of them S.

## 3. Waves (at most 4 workers; no shared file; hubs once per wave)
Hubs: KMM_Gov.lua, rules/living.json (+ tools/streams/living.py), tools/streams/fix.py, docs/modules/README.md.

### Wave 1: NPC and world behaviour on vanilla levers (data), runnable now
| worker | items | holds | size |
|---|---|---|---|
| 1a living hub | L12 cannibal day gate (MEASURED_RATE in place of the plain eat), L7 Holy Slavecatchers placed, E13 flat-place prices, K6(b) one KO-body probe record (last) | rules/living.json, living.py, frontline.py, test_wardens.py, test_living.py, stream-living.md | M |
| 1b behavior | K1 HUNTING_BLOODSMELL on carrion and pack predators (brains attach path) | rules/streams/behavior.json, behavior.py, stream-behavior.md | S |
| 1c town | N1 night-shift addon on resident packages that lack one; L12 Holy keepers' KILL task; routine hooks: root decision (vanilla shifts own the night, hooks stay probe) | tools/streams/town.py, rules/streams/town.json, rules/features.json, stream-town.md | S-M |
| 1d Conductor Lua | E11 item 20 vanilla payments arm the shared pause; R2 model caravans follow Longen/masters; R3 close the dead ore paths | KMM_Conductor_World/Sync/Econ.lua, KMM_Diplo.lua, payscript.py, base_raids.py, rules/base_raids.json, conductor.md, stream-base-raids.md | M |
Lore check: one, over L7 and L12 Holy.

### Wave 2: law, recruits, fates
| worker | items | holds | size |
|---|---|---|---|
| 2a living hub | L13 bribe, snitch, guild cover (ransom probe last); W14 rank reader and lowering; R5 disguise in the face check | living.json, living.py, street.py, carriers.py, lawrank.py, stream-living.md | M-L |
| 2b recruits | B8 R7 guards at Astartes camps, R12 choose-recruiting probe | recruits.py, rules/recruits.json, test_recruits.py, stream-recruits.md | S-M |
| 2c runtime | B9 T11 RecruitRace mod uniques (after the setFaction sign); N5 Self reads the data flee ratio, no second trigger; R1 never-extinct four | KMM_RecruitRace.lua, KMM_Self.lua, rules/gang_fates.json, gang_fates.py, their docs | M |
| 2d fix hub | E12 escort pay by road danger; B13 start rivals of their own world (lore check); A5 Work for Cats wage (backup first); K4 beast-hunter relations; R4 pact reach; R6 docs incl. README row | fix.py, fix_income.py, rules/streams/fix.json, castaway.py, diplo.py, docs/modules/README.md | M |
Lore check: one, over B13, R7 camps, L13 places, K4.

### Wave 3: after signs from the owner's play (unproven levers)
| worker | items | needs first | holds | size |
|---|---|---|---|---|
| 3a elite | W3 rest (sacked town trade, guards, patrols), L9 camp of the freed | ws_set on our states seen | elite.py, ws_own.py, lorefit.py, their rules | M-L |
| 3b Traces | E6 road closure and escorts after losses, L16 assassins, T8 prey rest | arrival of a sent squad seen | KMM_Traces.lua, KMM_Predators.lua, traces.md | M |
| 3c data | E8 local smiths, H2 faction building stock, N7 personality by warband, A4 robot kits | none (data), but low urgency | economy.py, loot_places.py, traces.py, cyber.py | M |
| 3d Gov | G2 count-only bus, G3 plugin traces (only what the signs ask for) | the hook signs of wave 1-2 | KMM_Gov.lua, KMM_Native | L |

### Wave 4: feedback and texts (ADR 0008: after mechanics)
| worker | items | holds |
|---|---|---|
| 4a Rumors | T5 cue per act, T6 read-back, L14 real slave chains, H10, W15 | KMM_Rumors.lua, Conductor chronicle |
| 4b living hub | T4 word of the world, L15 informer, K7 beast books, N11 dialogue effects | living.json, living.py |
| 4c wardrobe/data | T7 readable factions (save first), B5 crossbow roles, K5, A2, T10 | wardrobe.py, wardrobe.json, synergy |
| 4d tools | B2 fall-to-death window (save read), N8 event desk, G4 | tools/, Diplo |

## 4. Written but unproven in game, and the passive sign of each
Keystones: (K1) ws_set on our states unlocks GangFate, pact, Turf, LINKN, Bridge; (K2) arrival of a sent persistent squad;
(K3) triggerCampaign; (K4) a dialogue firing between two NPC squads. One sign of each settles many rows.
| item | passive sign |
|---|---|
| ws_set on our states, "run lua script" (K1) | KMM_* states set in the save (save_report); the script's own log line after a flip |
| GangFate, Turf, pact | gang state lines after a chief falls; turf state/toll lines; pact stats > 0, pact_base_skip / pact_tax_skip |
| LINKN town variants (W3) | a town's replacementTown is ours after a logged change |
| Siege, W4, debt campaigns (K3) | "campaign: triggerCampaign ok", a campaign in WAR_SAVESTATE; siege.log owner change; debt messenger then collectors |
| declareDead | trace line after a model leader fall (lua-and-native.md:139) |
| tolls, beggars, carriers, road hunters, mob (K4) | line fired between NPC squads in debug.log; a bountied NPC caged after it; money moved |
| beggar replies, real DC_STARVING cut | beggar pay/join line; demand only from starving speakers |
| TAKE_MONEY on a short wallet | wallet_skipped, no crash |
| amputate verb; NPC Cut | Cut line with reason in debug.log; a limb missing on a downed NPC in a save |
| NPC kill and first-aid orders | deeds/cut order lines; a bandaged NPC in a save |
| weapon moves | `wpn probe` without `wpn FAIL`; an NPC holding a better weapon |
| worn-hat read | Outlaws "hidden by helmet" line |
| fixed vendor money, flesh shop buying | vendor cash equal across saves; flesh shop till change, sold_rel |
| regenerates refill speed, town_mood | Town regen counter; resident counts in two saves; town.log mood |
| hunger pace, NPC hunger | tempo pace_opt; caged_unfed, caught_up, refugee_food_removed |
| drive hook (bias on 0892384, not installed) | `DRIVE day N: marked>0 biased>0` |
| routine hook | stays off (rules/features.json:12); none |
| tick binding | `tick:` with a module name in crash.txt, or no tick error |
| ally ripple timing | ripple_clamped |
| giant titan movement, REMOVED towns | titan position differs in two saves; no squad of a removed town |
| wardens: Shek liberation, cannibal eating | emptied cages after a Shek patrol; captives gone from 1531903 cages |
| town heat + fence (14baec9; 7381fde not installed) | heat line in the town log; a stolen sale refused; `fence_flag` probe |
| recruit ladder, contracts, join coverage (f5cb2ad) | paid recruit and cats gone; `contractjob` in a save; join after a defeat |
| mob alarm, rank (a8985ee) | a thief caged in a poor UC town; playerRank above the start value |
| money sink research (f28c8f0) | a repeat bought in the save |
| demand ladder (412623a, c84893c; 4694989 not installed) | `pay:` lines; toll offer waits out the pause |
| brains eight items (42e0389 installed 13:32; blood_hunt after) | brains_* counters in the build report; a town guard carrying one of his own |
| Vram (4926ca9) | no device hang (c4d415a sign); vram probe lines |
| Nemesis ActivePlatoon (b0792fd) | no "mk nil"; rivals with keys in nemesis log |
| E1 price path | "shown x1.30" in the trade window probe |
| Fates, Veterans, Herds, Predators, RelicRace champion | fates.log after 17.11; settled veteran; herd/predator squads near the player; champion arrival |
| relation fixes | rel_vanilla_skip, own_shift, after_refresh / no_stamp, rich_cats, base_fail |
| PAY PROBE, legendary_* counters | their lines (unread so far) |
About 45 rows; the keystones K1-K4 decide about half of them.

## 5. Estimate
- Code queue: 4 waves. Waves 1 and 2 (8 workers, all on vanilla levers or proven runtime) can run now and carry every
  remaining item of value 4-5. Wave 3 waits for keystone signs from play; wave 4 is texts and low-value rows. At the pace
  of 29.11-01.12 (two to three waves a day) the queue is empty in 2-3 lead sessions plus one final pass, if wave 3 is not
  blocked by a missing sign.
- Done (confirmed in the owner's play): far. About 45 written items have no sign; one normal session showed about ten
  layers (30.11). Frequent signs (wallets, tolls, beggars, hunger, heat, recruits, brains) need 2-3 sessions. Rare-event
  rows (leader falls, sieges, town flips, cage deaths, campaigns) need the owner's campaign to reach those events; some may
  stay unproven for weeks. If K1 (ws_set) fails, GangFate, pact, Turf and LINKN need a root fix, i.e. one more wave.
- Honest: code end in about 4 waves; confirmed end is set by play, 3-5 sessions for the common signs and an open tail.
