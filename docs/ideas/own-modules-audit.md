> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Audit of our own modules and data streams (29.11)

## Basis and limits
- Read: docs/modules, docs/vanilla/check (review-uninstalled, npc-connections, paused-work-gate, open-problems-data), parts
  of the runtime and stream code, rules/, build/kmm_build_report.json, logs/ up to the last launch of 26.11 23:03 (a crash
  about 20 s in: heap corruption, logs/crash.txt). No build, test or save read was done.
- No played session covers anything installed or committed after 26.11 (T-017 onward, ADR 0012, ADR 0013). For that code
  "unproven" is the best possible verdict. Older evidence shows that a path can run, not that today's build is right.
- debug.log and the module logs are cumulative from 12.11, over several worlds. All sessions of 24-26.11 ended before game
  day 13 (conductor.md), so slow loops had no chance to show.
- tools/session_report.py reports the last launch only: its zeros describe the 20 s crash launch, not the 26.11 play.

Verdicts: **working** = the effect shows in a log or probe; **unproven** = loads, effect never seen; **ineffective** = runs,
and the log shows the effect does not happen; **off** = written, disabled by its own defaults; **dead** = removed or no
live code, by decision. A mixed verdict names the half.

## 1. Runtime modules

| module | purpose (docs/modules) | evidence up to 26.11 | verdict |
|---|---|---|---|
| Gov | frame budget, shared NPC snapshot, load gate | mod_Gov ok; load gate lines. Throttle lines of 24+26.11: stock 60, traces 28, town 9, fates 7, recruitrace 7, conductor 6 | working |
| Probe | one-time checks of engine calls | summary ok=47 and ok=39, fail=0 (26.11 22:47, 22:52) | working (one stale check, see RelicRace) |
| Native | hooks Lua cannot make, crash catcher | crash.txt written 26.11; veterans_gate hits=5 (engine asks the plugin's world states) | working; KO hook ineffective (see Self); kept-logs untraced (logs/exit_keep absent) |
| Limbs | boots with two prosthetic legs | "boots slot unlocked" 18-21.11 | working |
| Deeds | engine callbacks become deed events | first callbacks 26.11 13:00 and 22:48 | working; the "needs a real blow" filter unproven |
| Conductor | faction model; relations, campaigns, leader fate in the engine | RELSYNC delta write read back (-10 to 0); "PROSPERITY defeated" act 990 to 980 (pm unchanged); chronicle: outlaw_new 223, deed 151, loot_carried 120, raid 17, treaty 13; no line for a campaign start, town holder change or unseen leader death | relations working; other engine effects unproven |
| Bridge | answers reserved world states; ripple to allies | "ws bridge ok" 11; no "bridge ripple", no weak_on line | states working; weak and ripple unproven |
| Rumors | barmen speak of real events; journal | VISIBILITY day 1-2: shown 2-3 of 11-19, journal 2-3, smalltalk=0 | journal working; spoken lines unproven |
| Stock | town stores, refill of shops | 26.11 restock lines for trader, storage, shop in Flats Lagoon | refill working; drug law and goods choice wrong (R2) |
| Town | porters, production hunger | cumulative: "porter carried ... by foot" 74, "did not reach" 7, U3 starve 89 | working |
| Self: flight | a broken squad runs | "flee: ... by data 0.40" (26.11; the rule line is gone since N5) | working |
| Self: KO window | the beaten stay down | every KO release line has asks=0; 26.11: native=0 hook_calls=0 while override calls=1867 | ineffective |
| Self: shelter | fled squad goes to a town | one "shelter: Drug Peddlers_0 -> ? (town, 5924)"; Black Dog_0 repeatedly "no town in reach"; probe: none=1 | unproven (no arrival) |
| Self: fate log | rout and fate of the beaten | installed 28.11 | unproven |
| Traces | model events appear as squads | native "pkg ok", "persistent ok", "loot carried ... market" lines; TGM price write OK; one bounty hunt skip | spawn, package, price levers working; arrival and survival unproven |
| Traces: weapon pass | NPC takes the best weapon carried | committed, not installed | unproven |
| Outlaws | 8-14 model criminals, gangs near the player | many model lines | model working; native bounty and gang near the player unproven |
| Nemesis | a spared rival returns and grows | nemesis_born 2, said 4, rescue 2, leader_fell 0; 26.11 own bounty line said | speech working; return and growth unproven |
| Fates | named heroes with squads | model lines fate_death, fate_defect, fate_enslaved | model working; no line of a hero squad: unproven |
| Herds | herds migrate, hunters follow, food cheaper | "herd requested", "hunt requested" only | unproven |
| Predators | road nests and ambush | an "ambush ... goes after" line, hold package registered, soul echo spawns | order given; outcome unproven |
| Veterans | battle survivors sit in town bars | "gates: 57"; probe open=0; no "settled" line ever | ineffective so far (R7) |
| Siege | NPC town sieges at the walls | logs/siege.log never created | unproven; no attempt line, cannot tell why |
| Elite | rich hostile faction fields an elite squad | not one "elite gate" line since T-003 | cannot be told from dead (R5) |
| RelicRace | expeditions, champions, ruin loot | expeditions in chronicle (model); one old line "free containers 0, owned 123" (15.11, before the rule change in code) | unproven; probe ruin_containers does not use the module's rule |
| RecruitRace: bar | a rival takes the recruit | "recruit hook ok" only | unproven |
| RecruitRace: slaves | rivals eye and take slaves | 5 of 5 "slave scan" lines: none owned by a loaded trader or slaver, "owner hand ?"; 3 rumour lines | ineffective (R4) |
| Tempo: run fatigue | running slows the player's squad | max_fatigue 0.03, 0.34, 0.14 against slow_threshold 0.5; slow_share 0.00 (day 2 only) | unproven, never reached; player side, ADR 0012 left it |
| Tempo: NPC walk in towns | towns look calm | npc_set 154-243, restored 37-47 | working |
| Tempo: NPC hunger | doc: "NPC hunger drains" | code defaults npc_hunger, npc_feed, slave_hunger, npc_starve = false | off; the doc says otherwise (R8) |
| Diplo | talk and duel with leaders | 137 envoys, seal given; 22.11 DIPLO_COND duel conditions asked | dialogue bridge working; no outcome seen |
| Cut | NPCs harvest and amputate the beaten | committed, not installed | unproven |
| Ore | finite veins | retired (T-016, playtest word) | dead by decision; conductor still exports player_mined and town_mined with no caller module |
| Scenario | test harness | not returned | dead by design |

## 2. Data streams
A stream "lands" when the build report shows its records with fcs_errors 0 (all 13 record streams do). That is not an
effect. docs/state.md confirms in game only build, atmosphere, Formations, KMM_Vram, the data bridge, Reactive World.

| stream | evidence of effect | verdict |
|---|---|---|
| core (4 records) | no log line possible | unproven, unreadable |
| relics | hunters_near: 5 squads within 8000, all looting patrols | unproven |
| wardrobe | older save reads only; weapon variety and guard heavy gear installed 28.11 | unproven; healing between fights never read |
| economy | restock runs on top of it | prices unproven; cash cap partly ineffective: 3 squads with vendor money but no "is trader" are skipped, up to 100,000,000 (open-problems-data 4) |
| behavior | flee "by data" lines | flee working; shelter, hold_road, robbery unproven; brains on since 01.12 |
| traces | probe squad_template ok, templates spawned | templates working; veteran bar rows unproven |
| tech | none | unproven |
| build | confirmed layer | working |
| diplo | conditions asked in game | working as bridge; outcomes unproven |
| town | none | unproven (needs a save: residents in bars at evening) |
| elite | none (overrides never counted) | unproven |
| atlas | none | unproven |
| fix | atmosphere confirmed; start, icons, text not read since | mixed: working / unproven |
| synergy | no revenge campaign or world state read | unproven; posters cannot affect recognition (ADR 0013 facts): flavour only |
| living | none for law, heals strangers, aftermath, bars; street and road_hunters not installed | unproven; "heals strangers" effect marked ? in its doc |
| castaway | needs a new game; none since | unproven |
| pa_zone | build guard only | rule holds in data; in game unproven |
| rw_world | confirmed layer | working |
| stock.py (build table) | drives the runtime stock | goods chosen by wealth tier only (R2) |

Parts without their own module doc: cyber, lorefit, races, gear_balance, guard_stats, loot_places,
bar_caps; robbery, street and poster_wall are rows of behavior, living and synergy. All are imported by a stream (none is
orphaned code). rules/glue_rules.json, named as a second flee source in stream-behavior.md and runtime/self.md, does not
exist: stale text.

## 3. Repairs, ranked by value
Value = how much of the world it unlocks or how sure the defect is. None removes a module.

| # | what | root cause | repair | lever / risk |
|---|---|---|---|---|
| R1 | Silence of a module cannot be read | most loops log only success; gates return before any line; the report reads one launch | in one owner (Gov summary) print each module's in-memory stats every 5 min and at save: tries, last blocking reason; let session_report take a time window over all launches since the install. Needs a task (new log lines). Do it before the first session on the new build, or that session teaches little | runtime, low |
| R2 | Law on drugs and shop goods are wrong | model bans the whole `drugs` category for the Holy Nation pattern (also the Outlaws at The Hub); pick_sid ignores "illegal goods" and "forbidden items" | per-item table built from ITEMS_CULTURE; one legality function for model, sale, price and pick_sid (open-problems-data 2, steps 1-6). Step 5 alone is a safe first slice. Restoring Holy illegal buildings and books touches the player: ask alone | stream + runtime, low-medium |
| R3 | Vendor cash cap misses the outliers | condition is "is trader" | cap every squad with vendor money and a vendor list; correct the stated vanilla basis | data, low |
| R4 | Slave race never happens | the owner of a caged slave is not read (hand prints "?") | find a proven reading of the slave's owner or decide by the cage's town faction; keep the scan line as the sign | runtime; new engine read needs a probe |
| R5 | Elite gate unreadable and maybe never open | order is enmity, wealth >= 1.5 x start, knowledge, cooldown, then the level gate, and only the level gate logs | log the first failing gate per faction once (part of R1); then judge from model wealth whether 1.5 is reachable; keep one gate shared with the stream's lock | runtime, low |
| R6 | KO window does nothing | native hook never called (hook_calls=0): likely a wrong or unused call site on Steam (unverified); Lua override gets calls but never asks for a held man | trace the hook address in game before trusting it; else rely on a lever that has a sign. The playtest word called the window unimportant (T-016): lowest urgency among real defects | plugin, medium |
| R7 | Veterans never settle | depends on a conductor battle whose survivors reach the town pool; no pool entry in any log; cause not traced (short sessions or filter) | add the rejection reason per battle event (R1), then fix the filter | runtime, low |
| R8 | NPC hunger half is off while documented as running | defaults false in kmm_tempo.lua, no override in conductor_params | decide in one place: vanilla hunger and the town store already own food; either write "off, vanilla owns NPC hunger" into the doc, or turn npc_hunger on in its own batch with drained > 0 as sign. Do not delete | doc or runtime |
| R9 | Stock and Traces over budget | 26.11 line: stock avg 1.25 ms over 0.60; "slow quantum scan" lines | split the scan pass further; check Traces after the weapon pass is added to it | runtime, low |
| R10 | RelicRace check misreports | probe counts faction-less containers (1 of 197); module rule counts holders of model towns as strangers | make the probe call the module's rule, so one reading answers | runtime, low |
| R11 | Bridge ripple direction unknown | two engine overloads | no change until a "relation b -> a" line; if allies warm, apply by setRelation (review S3) | runtime |
| R12 | Reader of "caught" exists in several copies | Self fate, Outlaws captive scan, Cut (and Traces) read carried/chained flags under different locks (review S5) | one reader exported by one module with one probe lock; more important now that Cut acts on it | runtime, low |
| R13 | Unpaid items | Shek rumour line fixed; bounty 8,888,888 scaled to 100,000 in the Fix stream (no desk of the data pays it either way); building price scale mixed | keep as in open-problems-data 3-4; price scale: ask first | data |

## 4. Switched-off written work

### 4.1 brains block (rules/streams/behavior.json, master `enabled: true` since 01.12)
Trap: every item inside is already `enabled: true` (seven, with retreat_pickup). Turning on the master switch turns on all
seven at once. Set the item flags first. Shared unproven lever of the pickup items: a changed package and FIND_AND_RESCUE.

| order | item | when | condition and risk | sign |
|---|---|---|---|---|
| 1 | guard_help | final pass | settle whether "pickup wounded buddies" includes an allied player character; if it can, one plain question first. Packages of the player faction are skipped | save: NPC town guard carrying one of his own (no tool matches the carried hand yet: write that reader, or the sign cannot be read) |
| 1 | retreat_pickup + the four campaign retreat packages (npc-connections 2) | final pass only if extended | as written it extends only the shelter package; the campaign packages are not in brains yet. Fewer bodies left for the player after a raid: say so | save after a raid |
| 2 | downed_pickup, revised | after sign 1 | must add put-down task 3391 wherever missing (25 of 32 packages cannot put the body down); first slice only the 7 that can; leave Slaver Wandering and Cannibal patrol out. Check against the new road hunter package copies (stage 1) and slaver capture goals: both also carry people. Weight 80 slows carriers | save: patrol carrying its own |
| 3 | civil_witness | later batch | new records (removal later needs a sid lock acceptance); makes world law react more to the player too; no passive sign | none found |
| 4 | formation | after a plain question | marches Mercenary Guild and Bounty Hunters too: hired fighters may be the player's (review N3). Not a broken loop; drop those two if no answer | none |
| hold | gate_open | not now | no placed template has it today; 72 gate squads would hold gates open against P5 sieges; behaviour on alarm unverified | - |
| hold | skeleton_repair | not now | NPC use of repair is not described: gate step 1 fails. Describe first | save |

For the final pass: it already stacks many unread NPC behaviours (road hunter arrest, street checks, robbery, weapon pass,
Cut). Adding guard_help alone is the most that keeps signs readable, since town guards are outside those loops. Stage 1
and Cut both move or bandage prisoners, so downed_pickup must wait for their signs.

### 4.2 git stash "paused 27.11"
Does not apply whole (conflicts: fix.json, living.py, test_living.py, test_vanilla_combat.py, merged_manifest.json).

| part | state | plan |
|---|---|---|
| race list, Astartes Elite part health | already landed (commit 64b1884) | drop those hunks from any later apply |
| faction temper (exact flee ratios, `retreat`) | install after fix | pin factions by sid ("Gutters" also hits a beast faction); make Self's "surrender" and "avoid" respect "never"; say who owns unlisted 0/0 factions (data or the Lua 0.5: today two sources). Own batch. Mostly makes enemies fight longer than today |
| extortionists near the start (`castaway_intent`) | install after rebase | do not raise the escapee squad unless its dialogue shows a demand; independent lore check; separate batch from temper, so a changed first road is not read as a changed temper |
| cruelty swaps (slaver guards, marauders, reaver loot) | drop as built | reaches 1, 14 (5 arena) and 1 templates; swaps lose goals |
| animal pack flee 0.65 | hold | value contradicts ADR 0010 (half); beast retreat not described |
| vanilla_combat hunks | withdrawn | never reapply (ADR 0008 amendment 2) |

Order after the first session on the final build: guard_help sign, then temper, then extortionists, then downed_pickup.

## 5. Two writers for one loop

| loop | writers | state and what to do |
|---|---|---|
| flight | behavior flee ratios + Self threshold + Self 0.5 fallback + Self avoid/surrender | data should decide, Self execute; fix with temper |
| after a rout | Self shelter, Self fate log, vanilla retreat packages, brains retreat_pickup | keep Self shelter as sole mover of non-campaign squads |
| carrying the beaten | road_hunters packages, slaver goals, downed_pickup, Cut bandage/kill orders, third-party rescue squad package | highest conflict risk; one new carrier lever at a time |
| "is he caught" | Self, Outlaws, Cut, Traces | R12 |
| hunters of the player and bounties | Traces bounty_hunters (sole spawner), road_hunters arrest data, Outlaws manhunt (own criminals only), Nemesis names the hunter | roles are separated in docs; check that Traces' hunter templates carry the arrest copies |
| patrol checks of passers-by | living `law` and living `street` | same event, one stream; set their combined chance and cooldown as one budget |
| wanted names | synergy posters + poster wall, Outlaws posters, Castaway posters | text only; frozen posters must not name a criminal Outlaws has already killed (unverified) |
| revenge | synergy campaigns, Nemesis avenger | settled by revenge.json |
| contraband | ITEMS_CULTURE + patrol dialogues vs Stock model category | R2 |
| bar fighters | traces veteran rows, living survivor bars, Veterans gates, Fates | Veterans gates the data rows; fine, but the gates never open (R7) |
| elite squads | stream special squads + Elite module | one lock; fine, module gate unreadable (R5) |
| trade shelves | vanilla restock, Stock, Tempo (till and restock off) | Stock decides; fine |
| hunger | vanilla, Metabolic Traversal plugin (player run), Tempo (all NPC parts off), Town production starve | R8 |
| siege | Siege module vs vanilla campaigns | roles split by target (player town vs NPC town) |

## 6. Features that today leave no readable sign
These cannot reach "confirmed in game" as things stand.

| feature | why | what would give a sign |
|---|---|---|
| brains pickup items | save "carrying" exists, no tool matches the carried hand | add the match to tools/kmod.py or save_report |
| civil_witness, formation, gate_open | no trace in log or save known | none; accept the playtest word as sign or leave last |
| robbery tiers, road hunter arrest, street checks | data only, no log | save diff: player money to robber money items; NPC with bounty carried or caged far from town; bounty entry after a check |
| weapon variety, heavy gear on guards, capped crown, start kit | data only | one fixed kmod.py save report run by session_report |
| core, atlas, town, tech, elite town variants | data only | the same save report (town packages, town factions); research window is not readable |
| race list, Astartes part health | creator screen and part maxima | part maxima in a new save |
| Siege, Elite, RecruitRace, Veterans, Herds, RelicRace, Fates squads | silence means both "not due" and "broken" | R1 |
| Stock price factor | write line shows set/read once | per-session count in the R1 summary |
| Nemesis growth, Diplo outcomes, Bridge weak | success-only lines, rare triggers | R1 |
| session_report markers | window = last launch | window since install (R1) |

## 7. Status lines in the docs that overstate
- docs/modules/README.md lists nearly every module as "on"; by this audit only the rows marked working above have shown an
  effect.
- runtime/tempo.md names NPC hunger drain in Purpose; since 29.11 the doc and params agree (npc_hunger on, npc_starve off); this line is closed.
- stream-behavior.md and runtime/self.md named rules/glue_rules.json, a file the tree does not hold; the references are removed.
- runtime/relicrace.md still reads as the 22.11 container defect; the later holder rule has no recorded session.
