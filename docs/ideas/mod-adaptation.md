> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Adapting third-party mechanic mods to this world

29.11, playtest word: many strong third-party mechanics (example: bandits rob the player of cats) are not adapted to the
build's logic, races and other mods. Adapt, do not remove. Third-party files are never edited; every action below is an
override or an addition in our own layer (fix / living / behavior / synergy streams, or the runtime).

This is a list of leads, not tasks. Each one still passes the gate of docs/decisions/0011 (described, placed, not already
there, not refused, whose side) before it becomes a task. Nothing was built, verified or seen in game.

## How the rows were checked
- Mod list and purposes: rules/modules_seed.json. Merged mods: rules/merged_manifest.json.
- Wiring: raw mod files read with tools/kmod.py: record counts by type, dialogue actions with money sums, new races,
  CONSTANTS fields. Race gates also in the stream view and the built KMM_*.mod files. DLL notes: shipped sources and
  configs, only where named.
- Marks: **[d]** read from records or sources in this pass; **[doc]** from a build document; **[c]** catalogue only;
  **[i]** inference, not verified. DLL behaviour without source is [c].
- Short wiring: dlg = DIALOGUE and lines, dpkg = DIALOGUE_PACKAGE, camp = FACTION_CAMPAIGN, ws = WORLD_EVENT_STATE,
  pkg = AI_PACKAGE, bld = BUILDING, res = RESEARCH, squad, char, vend = VENDOR_LIST, DLL.

## Findings that cut across many mods

**X1. The start squad is outside most race-gated dialogue.** The start is three Astartes (Elite) primarchs (docs/modules/data/stream-castaway.md), `401-TEXT TEXTURE.mod`.
`race_link` excludes `astartes|marine` (rules/streams/fix.json), and no built KMM layer adds that race to any dialogue
condition (it appears only in 21 ARMOUR `races` lists of KMM_Wardrobe) [d]. In the stream view, lines whose list names
Greenlander and no Elite Astartes: 232 `target race`, 293 `my race` [d]; all 142 `my subrace` lines that name Greenlander
omit it [d]; 11 `no target race` lines exclude Greenlanders but not Astartes [d]. 168 of the `target race` lines carry
effects or child lines [d]. Most are vanilla (Dialogue.mod), then Talkative Kenshi, LorrMoreConversations,
RecruitPrisoners, Oni, Radiant Ancient Hive, Bounties Galore [d]. Whether another line of the same dialogue covers the
case was not checked line by line [i]. The human race group already holds Astartes [d]; `target race` lists name races
one by one.

**X2. Same family, player gear.** 138 ARMOUR allow-lists in the stream view name Greenlander and not Elite Astartes
(largest: GenMod, Universal Wasteland Expansion), and 8 weapons with a damage bonus against Greenlanders have none
against it [d]. KMM_Wardrobe covers at most 21 armours; the overlap was not counted. Both change what the player's squad
wears and how it is hit: ask alone. LIMB_REPLACEMENT is fine: no limb allow-list admits Greenlander and refuses Elite
Astartes [d].

**X3. Content that came through a start is out of reach.** The menu offers one start. Mechanics delivered only or mainly
by a start (exiled hive queen, cannibal exiles, daemon pack, Necron, Metro, Hunger Wars) need a way in through the world,
or they are dead content [i]. Queen races are also hidden from the creator (`race_editor`).

**X4. The robbery example is already adapted.** `tools/streams/robbery.py` (ADR 0013 stage 3) adds our own looting
dialogue with 56 tiers, replaces the "Money theft" line in 10 of its 12 packages and leaves it in the civilian and
shop-guard packages [doc]. Player only; NPC victims need the runtime. Not confirmed in game.

**X5. Constants.** The merged "Combat Tweaks" writes 5 attack slots, damage resistance +-0.85, carry person 80, kit drain
36, block, bleed and clot values [doc, docs/vanilla/check/our-changes-vs-map.md]. Mods balanced for another slot count or
kit drain sit on these. The withdrawn vanilla returns and the slot count are refused items: adapt the other side only,
and ask where it is the player's squad.

## Table
Effort: S = a few override records; M = a stream block with generation and test; L = runtime, plugin or many records with
design. Value 1-5 is the felt gain in our world. "ok" = nothing to do beyond watching. "(ask)" = touches the player's own
side.

### Robbery, bounty, law, crime
| mod | mechanic and wiring | assumes / not fed here | adaptation | eff | val |
|---|---|---|---|---|---|
| Money theft | dlg on looting, TAKE_MONEY 50..100000, 12 dpkg [d] | player only; shares looting events with other lines | Done for 10 packages (X4). Rest: same line for cat-carrying NPCs via runtime money transfer; decide on the 2 packages left | M | 4 |
| Bounties Galore | 58 new items (31 of them WANTED [doc]), 55 chars, 59 squads, 29 towns, 79 dlg with hunts, trade, hand-in sums [d] | no arrest or pay actions, no HUNT_BOUNTIES in its packages [doc]; a second poster and target system beside our posters, Outlaws and road hunters; 17 human-only gates [d] | Its targets join our loop: native bounties and wanted factions on its characters, its squads get our hunter packages, its posters join the poster wall; add Astartes to gates | M | 5 |
| City Tax Collector | 13 squads, dpkg; bounty, crime alarm; changes 10 TOWN [d] | one of three UC money drains (with Social lives UC, Imperial Bank); ignores robbery and bounty state | One tax owner: gate collector squads by ws (starving, war, player ally) and let road bandits rob a returning collector | M | 3 |
| Social lives (United Cities) | 83 take, 33 give, 31 bounty, 26 arrest lines; 16 ws; nobility title [d] | no Greenlander-only race gates; one take line of 2147483647 [d, i: take-everything]; its taxes and bounties know nothing of the fixed start bounties [i] | Check its ASSIGN_BOUNTY sums against our bounty tiers; merge tax timing with the collector | M | 4 |
| Social Lives (Holy Nation) | temples, prayer; 52 take, 18 arrest, 11 bounty lines; 12 ws [d] | written for vanilla human, Shek and hive outsiders; the Astartes start is wanted by the Holy Nation | Add Astartes to the conditions that hold its non-believer branches; wanted-man branch first | M | 4 |
| CAI Anti-Assassinate | reactions to a failed assassination: alarm, summon; words [d] | own alarm beside our street checks | ok | - | 2 |
| Stop shouting at your allies (merged) | guards warn allies before attacking; 22 lines [d] | none found | ok | - | 2 |
| TradeWithThieves, Trade While Disguised, HiveTradePermit (merged) | trade lines, diplomat flag on 53 chars, permit item [d] | 53 diplomat flags weaken theft and disguise consequences that street recognition relies on [i] | Check the 53 against our street row; keep fences, drop the flag on law traders by override | S | 3 |
| shinobipassport; Shinobi Thieves Repair Relations | item or dlg that pays for relations [d] | relations also move through our Diplo, Deeds and temper work | Price by current relation; refuse while a revenge campaign runs | S | 2 |

### Recruiting, hires, contracts, jobs
| mod | mechanic and wiring | assumes / not fed here | adaptation | eff | val |
|---|---|---|---|---|---|
| RecruitPrisoners | 68 dlg, 42 dpkg, 1 camp; edits 266 chars, 232 squads [d] | 13 human-only gate lines [d]; overlaps our bar survivors who ask to join (split already ruled in T-010 item 15 [doc]); edits law-prison conditions [doc] | Astartes and mod-race lines; our added squads and named gang members get its packages | M | 5 |
| RecruitPrisoners - Tweaks | recruit packages on 420 vanilla chars [d] | mod-race and KMM characters not covered [i] | Same generator pass: give packages to KMM and late-mod humans and hive | S | 3 |
| ThanksChumbo | healing or repair opens recruitment [d] | its character list is its own; more relations come from healing (next table) | Extend to bar survivors and gang remnants we create; robots through repair | S | 3 |
| Adventurers Guild - Lore Friendly | paid search, 4 camp, towns [d] | hires ignore RecruitRace, which takes bar recruits | Let RecruitRace see guild hires, or exclude them on purpose and say so | S | 3 |
| Adventurers Guild - Extra Selection (+ RLBS list) | 85 chars, 56 camp, 39 take lines, one sum of 2147483647 [d] | camp-driven delivery adds 56 campaigns; top-price option [i: a lock sentinel]; race mix predates our unlinks | Audit its recruits against race_unlink; price by the build's cash cap; keep campaigns | S | 2 |
| Escort Mission | 26 squads, 176 GIVE_MONEY lines 500-8000 [d] | pay ignores road danger; road hunters, Outlaws and looting squads do not seek escorts [doc]; a second bodyguard package sits on shared chars [doc] | Escorted clients become robber prey; pay by region danger through ws; escorts as targets in our Traces prey rule | M | 5 |
| Work for Cats (DLL) | hired work at NPC benches, 20-200 cats per hour, relation points [d ini] | wage independent of town prices, hunger and our money by role; relation drip beside Diplo | Config only: wage band against our economy (player money: ask); allow no wanted man in law towns by data [i] | S | 2 |
| Rent Houses (DLL + data) | 9 fixed faction contracts, rent, tenants; ini extension points [d] | contract list knows only its 9 factions [d]; no reaction to war, sacked town or bounty | Our RentContracts/*.ini adds new-city landlords without touching the mod; ws gate on contracts | M | 3 |
| No_generic_recruits_now_unique (merged) | 36 vanilla recruits made unique [d] | RecruitRace and guild assume a supply of recruits | ok; count bar recruit supply from a save | S | 2 |
| Radiant Unique Recruits New Stats | own stat tables [c] | veteran and rival tiers do not read them | ok | - | 1 |
| ExSlaverPlus (merged) | freed slaves riot and join; clears bounty [d] | clearing bounty undoes our bounty law | Keep joining; drop CLEAR_BOUNTY for murder-grade bounties by override | S | 3 |
| Trecherous Southern Hive; Holy Nation Brides; Holy Courtship | recruit, buy, marry events [d] | courtship and brides need a human or hive in the squad; the Astartes start never matches [i] | Leave race rules as lore; check they fire for later human recruits | S | 2 |
| Strangers and Freaks; Band of Exiles; Weird recruit | 18-37 chars, 195-347 dlg, sums 1000-40000 [d] | `my race` human gates 35 and 11 [d]; their recruits are not rivals, veterans or race-for-recruit candidates | Register their uniques in RecruitRace (rival takes them); after-death survivors as in our bars rows | M | 4 |
| Companion Quest Morse; MotokoTheHuntress; Danny Boy | quest chains with ws, own factions [d] | quest factions get no relations from our world [i] | Faction relations in the diplo lore rows; Motoko as a named hunter in the hunter loop | S | 3 |

### Medicine, limbs, organs, butchery
| mod | mechanic and wiring | assumes / not fed here | adaptation | eff | val |
|---|---|---|---|---|---|
| HarvestOrgans (DLL, locally rebuilt) | menu: 4 organ items from downed persons [d, doc] | two "Salvage Parts" entries on robot persons (it and KMM_Native); offered on own and friendly chars; raw killer pointer [doc] | One owner per body class: robots to KMM_Native. Own-squad cutting is a player rule (ask) | S | 4 |
| Crab flag (Newwworld) against KMM_Native salvage | Crab is flagged "is robot" [doc] | crab gets robot loot, meat rules never reached | KMM_Native: treat a named list of robot-flagged animals as Butcher | S | 3 |
| Twinblades Organ Economy | ITEMS_CULTURE ties the 4 HarvestOrgans items to 13 towns, Flesh Broker [d] | good: same items. NPC harvest (KMM_Cut) cannot read town trade culture [doc], so broker demand does not drive who cuts | Broker town list fed to Cut as data (static table) so harvesting clusters near brokers | M | 4 |
| Guild of Surgeons | 63 dlg, 47 squads, 8 pkg; bail, bounty pay, prisoners [d] | knows nothing of Cut victims or amputees; 1 human-only gate | Surgeons buy limbs and prisoners our hunters carry; amputated NPCs seek their packages | M | 4 |
| NPCs Equip Robot Limbs | limbs on 294 chars by chance [d] | list predates late-mod and KMM characters; no link to Cut prosthetic theft | Extend chances to KMM squads by role; trophies via circulation | S | 3 |
| NPCs Have Skeleton Repair Kits; NPCs Do Repairing | kits on 137 chars; 2 tasks on 89 pkg [d] | robot packages of mod factions and our packages lack the task [i] | Add the repair tasks to our road and garrison packages with robots | S | 3 |
| MV Robotic Limbs Extended; Radiant Robot Limbs; Hive Cybernetics; Robotics Redux (+Plus) | 80 and 12 limbs with research; 6 cyborg hive races [d] | two or three research trees for one loop; cyborg races hidden from the creator; limb allow-lists are safe for Elite | One bench and tree owner; cyborg hives get a spawn or bar path | M | 2 |
| SimpleCannibalism | 33 bld, items, research, start [d] | start hidden; its food not in Cut or cannibal pretend work [i] | Cannibal towns stock its goods; Cut drops feed its butcher chain | M | 3 |
| Execution Muffler | one building to kill a prisoner [d] | execution has no consequence (no killer event: refused) | ok | - | 1 |
| More Respect for Healing (merged) | 34 relation lines [d] | relation farm beside Diplo, Deeds and law bans; its rogue list predates mod factions [i] | Add our hostile and warband factions to its exceptions | S | 3 |
| Combat Tweaks; Anti Stun; Sensible Martial Arts (merged) | CONSTANTS and technique values [d] | see X5; owner of kit drain 36 and 5 slots | No change without a plain question | - | - |

### Factions, relations, campaigns, world states
| mod | mechanic and wiring | assumes / not fed here | adaptation | eff | val |
|---|---|---|---|---|---|
| Reactive World (+ FASTR, CATO patches) | 128+ ws, 227 town records, 206 squads, 80 faction records, 189 town edits [d] | strongest vanilla-style reaction layer; its new towns and successor squads lack our packages, hunters, medicine and law rows [i]; T-010 name splits open [doc] | Coverage pass: every RW successor faction gets the living rows (law, heals strangers, hunters, bars); queen-dead state defined twice [doc] | L | 5 |
| Kaizo | 620 squads edited, 307 towns, 101 ws, 33 pkg; 77 relation and 55 take-money lines [d] | its extortion and relation lines run beside robbery, patrol search and Diplo; one extortion owner missing | List its 55 take lines, fit sums to our wallet tiers, gate by faction relation; add Astartes | M | 4 |
| Side Quest | edits 577 chars, 110 squads, 54 vend [d] | character edits overridden by or overriding later gear and stat layers [i] | Audit last-writer on its quest NPC stats and money | S | 2 |
| Unofficial Patches; CrunkTweakCompilation | mass fixes: 456 bld, 222 dlg; squad limits 256/50/20 [d] | limits already counted [doc] | ok | - | 1 |
| Faction Relations - Law and Order | relations on 43 factions [d] | new-start relations only; our diplo lore and per-game variance also write them | One relation table: confirm last writer per pair against diplo lore | S | 3 |
| Not lowering relation by battle | faction importance 0 on 28 chars; final value still 0 [d] | importance drives relation hits that Deeds and synergy rely on | Restore importance on named bosses that must matter (explicit list) | S | 3 |
| Strategic Ambiguity (merged) | removes alliance locks in 184 lines, 4 camp; Reactive World later writes 1 of its campaigns [d] | contradictory alliances now possible while our world reacts to "player ally" | ok; check that one campaign | S | 2 |
| No raids for small bases | edits 35 camp; no later writer found [d] | Less Early Raids and ADR 0012 act on the same loop [doc] | ok | - | 1 |
| HungerWars | 3 towns, 6 squads, migrants [d] | starvation migrants not tied to our "town starving" or Traces refugees | One owner: its squads become the data the hunger ws spawns | M | 4 |
| Brotherhood of Flesh; Skull Collectors | camp for skin bandits and a raid faction [d] | no Cut link (skin bandits take limbs); Skull Collectors get no brains or relations rows [i] | Both into tribes/brains rows; Cut reason "skins" feeds Brotherhood | S | 3 |
| Leviathan Ronin (Reloaded) | 34 camp, 29 squads, new Enforcer race, 10 human-only gates [d] | Enforcer weights added by races_add [doc]; gates skip Astartes | X1 for its gates; ronin as a mercenary rival | S | 3 |
| Hiver Expansion (+ Alliances, assault fix) | 14 camp, 6 ws, 25 dlg; hire and relation lines [d] | praetorians hidden from creator; hive princes diplomacy not in our Diplo | Race gates; its camps checked against the 386-campaign raid load | S | 2 |
| Dark Hive (+ queen guard, DarkHiveBirthing DLL) | new faction, 55 dlg, 43 squads, town [d] | 7 human-only gates; birth needs a recruited queen | X1; confirm it has hunters, trade and relation rows | S | 2 |
| Radiant Primordial Hive (+ patch, birthing DLL) | 4 races, 107 dlg with recruit and slave lines [d] | 12 human-only gate lines; races hidden from the creator | X1; recruit path through the world only | S | 3 |
| Hive Princess; Princesses; QueenBirth (DLL) | races, limbs; birth button for any race whose sid or name contains "Queen" [d source] | queen start and creator race closed: button nearly unreachable | A rare rescued-queen recruit, or leave dormant (playtest word needed) | M | 2 |
| Oni (+ Oni-Nerf) | new robot faction, 45 dlg, arrests, assaults [d] | 10 human-only gates, so patrol lines skip the Astartes squad | X1 | S | 3 |
| Rusty Raiders | 90 dlg, 79 squads, 51 locks, 34 take lines, sums up to 100000, ws and towns [d] | 3 human-only gates; its toll sums ignore our wallet tiers; debug races unlinked already | Tolls to tiered sums; gang rows (Outlaws regions, posters) | M | 3 |
| TEXT TEXTURE (40k Mark-X) | 120 dlg, 94 squads, 15 camp, quest, 3 Astartes races [d] | home of the start race: its own lines name its races, vanilla lines do not (X1) | Use its factions as the start squad's rivals: hunters, posters, Nemesis tags | M | 5 |
| 40K Necrons; Orc (Waaagh!) | races, small squads, a town, trade [d] | outside race_link on purpose; no dialogue, relations or hunt rows for them [i] | Faction relation and war rows so they fight the world; no human dialogue | M | 3 |
| Lvely Gutter Beak Things; Symbiosis; More Dogs | animal invasions via 8 ws; animal pkg and faction edits [d] | Herds and Predators drive the same animals; Traces prey now skips animals | Last-writer pass on animal packages; invasions as a Rumors event | M | 3 |
| Mist Ghouls; KillerRobot; HTD Enforcers; Throes; Chaos Daemons | new enemy races with squads [d] | rows for new bodies not checked [i]; three daemon races give no meat or skin [doc]; daemon start hidden | salvage.json rows per race; daemons need a spawn biome or stay unused | S | 3 |
| AnnexFishmanIsland; Resort Island (+ Liberation) | island changes by ws and building swaps [d, c] | its giant friendly crab and new squads lack our rows | ok | - | 1 |
| Ally Mongrel; Desert Divers; Poachers; Dread Pirate Roberts | small factions with trade or bounty lines [d] | isolated: no hunters, rumours or relations beyond their own | One lore-checked relation row each | S | 2 |

### Ambient AI and town life
| mod | mechanic and wiring | assumes / not fed here | adaptation | eff | val |
|---|---|---|---|---|---|
| Talkative Kenshi (+ Clean Fix) | edits 881 chars, 625 lines, 66 new dlg; war end, thug hunter actions [d] | 62 human-only gate lines (23 speaker, 39 target) [d]; ambient lines include END_WAR | X1; review its 5 END_WAR lines against our relations | M | 4 |
| LorrMoreConversations | 42 dlg of shop talk, remember-character [d] | 51 human-only gate lines; shops never address the Astartes squad | X1 (cheapest visible win) | S | 3 |
| Live Streets | 84 town edits, street trade and recruits [d] | town population against Reactive World overrides: successor towns may lose street life [i] | Check override towns keep its squads | M | 3 |
| CitizensRedux; Travelling Civilians; More Workmen | residents and travellers; 51 town edits [d] | travellers are not in robbery, Escort or Traces prey lists [i] | Give robbers and hunters them as prey by faction relation | M | 4 |
| Faction Caravans | 21 squads, 1 pkg, 1 ws [d] | a third caravan source with Traces wrecks and Outlaw robberies | Outlaws and Traces use its real caravans as targets before spawning their own | M | 4 |
| shoppingecon; FixShoppingWages (DLL) | NPC buying; wage config has override on, value 0 [d] | meaning of the 0 not established; same loop as Stock and Tempo [doc] | Read the plugin's log before touching; then one owner for NPC cash | S | 2 |
| SCAR Better AI; Idle Stands; Lively Bars; shower; pretend-work mods | pkg and tasks, furniture [d] | shared packages our brains rows also edit; race `editor` edits per mod [i] | ok; last-writer check on town guard packages | S | 2 |
| SquadAutonomy (DLL) | 11 pkg, 4 tasks for the player's squad [d] | updated by Steam 26.11, first crash suspect [doc] | Leave alone; player side | - | - |
| PersistentPrisoners (DLL) | player cage prisoners survive unload [c] | helps delivery for bounty | ok | - | 2 |

### Economy, crafting, food, training
| mod | mechanic and wiring | assumes / not fed here | adaptation | eff | val |
|---|---|---|---|---|---|
| Central Imperial Bank | deposit and withdraw lines up to 100000, arrest [d] | a bank shields cats from robbery and from the crown cap; 3 human-only gates; a free safe [i] | Make it a risk: access by UC relation, refused to wanted men; X1. Player money: ask | M | 4 |
| Gambling Dice | 9 take and 9 give lines, 50-12800, 60 towns [d] | pays beyond the dealer's purse [i] | ok | - | 1 |
| Pocket Change | cats on 293 chars [d] | feeds loot and the "poor bandit" test of Cut; robbery stores cats on robbers | Check that its sums do not disable the empty-purse harvest reason | S | 3 |
| Realistic Property Prices; slaver goods sellers | cost multiplier on 103 factions [d] | uneven building cost still open [doc] | Playtest question on price scale already listed | S | 2 |
| PAK Unit; Sailback; Thrasher Sultan | tamable machines, caravans, outpost, hires [d] | caravans absent from robber and escort prey; salvage rows missing [i] | Join caravan target list; salvage rows | S | 3 |
| Grazing; Buzzing; Fishing; Moisture; Mud and Clay | resources, buildings, NPC beekeepers [d] | player production chains; town trade lists mostly vanilla [i] | Give produce a market in our culture rows | S | 2 |
| Better Storage; Armour and Weapon Redux; Rewritten; MEGA patches | storage tiers, benches, research; MEGA edits 932 bld, 478 chars [d] | overlapping research trees; MEGA training and item rarity already in [c] | ok unless a research is unreachable | - | 1 |
| Sensible Training; Leisure Objects; Believer books | dummies, games that train, books [d] | alternative growth against the pillar "grow by rivals"; XP curve 5/30 is ours | Player side: report only | - | 1 |

### Plugins that change play
| mod | mechanic | assumes / not fed here | adaptation | eff | val |
|---|---|---|---|---|---|
| GuardBreakBash; Sparring; It Tickles Me; Nitoryu | combat hooks; GuardBreak has preset ini [d ini], Nitoryu 38 techniques and constants [d] | tuned without our 5 slots in mind [i]; Nitoryu manual mode hidden | Player combat: no change without a question | - | - |
| FallDamage; Metabolic Traversal; Better Physics | damage and hunger by movement; configs [d] | hunger is a refused balance target; FallDamage noise in logs [doc] | none | - | - |
| KillCounter; Extra Inventory Sections; KeepInterior | counters, slots, kept furniture [c] | KillCounter shares a menu hook with salvage [doc] | ok | - | 1 |
| Cat-Lon Gun Framework; Shoddy; Black Powder; Katanas and Firelock | firearms: ammo, benches, vend; Katanas has hire lines [d] | race lists of firearm items need Elite (X2); NPC gunners need ammo supply [i] | Count which of our squads can spawn them | S | 2 |

## Conflicts: two drivers on one loop
| loop | drivers | owner proposed |
|---|---|---|
| salvage on a downed robot | HarvestOrgans, KMM_Native (same caption, one pays) | KMM_Native for robots |
| butcher or salvage of crabs | Newwworld robot flag against salvage meat rules | KMM_Native name list |
| cats from the downed | Money theft (2 packages), KMM robbery | KMM robbery; keep or replace the 2 by choice |
| cats from the standing | Kaizo, Rusty Raiders, Social lives, City Tax, vanilla extortion, KMM patrol search | one sum ladder and one cooldown rule per faction; paused extortionist work overlaps |
| bounty targets and posters | Bounties Galore, our posters and wall, Outlaws, vanilla WANTED | our loop; Galore supplies targets and boards |
| join after defeat or aid | RecruitPrisoners (+Tweaks), ThanksChumbo, bar survivors | split by victim state (T-010 item 15), extend to the third |
| paid recruits and contracts | Guild (2 mods), RecruitRace, Escort Mission, Work for Cats, Rent Houses, vanilla mercenaries | no single owner; make RecruitRace and robbers see them |
| caravans | Faction Caravans, Sailback and Sultans, Traces wrecks, Outlaws robbery | real caravans first, spawned wrecks only without one |
| hunger and refugees | HungerWars, Traces refugees, ws "town starving" | ws decides, HungerWars squads execute |
| animals | Symbiosis, Lvely Gutter, More Dogs, Herds, Predators | data packages move, runtime only picks events |
| NPC shopping and cash | shoppingecon, FixShoppingWages, Stock, Tempo, Pocket Change | open [doc] |
| relations | Law and Order, importance 0, healing, passports, Diplo, Deeds | one table of who may move a pair |
| limb research and benches | MV Limbs, Radiant Limbs, Hive Cybernetics, Robotics Redux | one bench tree |
| death of the hive queens | Hiver Expansion and Reactive World define it twice [doc] | one state |

## Top 15 adaptation tasks
Ordered by felt gain against effort. Each needs the ADR 0011 gate and its own passive sign before building.

| # | task | where | eff | val |
|---|---|---|---|---|
| 1 | Astartes in race-gated dialogue: add the three Astartes sids beside Greenlander in `target race`, `my race`, `my subrace` and mirror `no target race`, line by line. First sort by meaning: lines where a post-human should stand apart stay as they are (lore check). The reason for the `race_link` exclusion must be read first | fix (race_link) | M | 5 |
| 2 | One "Salvage Parts" per body: robots only in KMM_Native; robot-flagged animals go to Butcher; rows for new enemy races | plugin, salvage.json | S | 4 |
| 3 | Bounties Galore into our bounty loop: native bounties, wanted factions, hunter packages, poster wall | synergy, living | M | 5 |
| 4 | Prey list: caravans, escorts, travellers and civilians as targets of looting squads, road hunters and Traces by faction relation | behavior, Traces | M | 5 |
| 5 | Join-after-defeat coverage: RecruitPrisoners and ThanksChumbo lines for KMM and late-mod characters | fix, living | M | 4 |
| 6 | Reactive World coverage: its successor towns and factions get law, medicine, hunters, bars, street life | living | L | 5 |
| 7 | One ladder for demanded cats (Kaizo, Rusty Raiders, taxes, patrol search): sums by wallet band, cooldown per faction | behavior | M | 4 |
| 8 | Organ chain: Flesh Broker towns feed the Cut harvest table; Surgeons buy limbs and prisoners | Cut data, living | M | 4 |
| 9 | Robbery rest: the 2 packages with the old line (decide), and NPC-from-NPC cats under a probe | behavior, runtime | M | 3 |
| 10 | Bank as a risk: access by UC relation and bounty (player money: ask alone) | fix | M | 3 |
| 11 | RecruitRace sees mod uniques and guild hires | RecruitRace data | M | 3 |
| 12 | Start-squad rivals from the 40k factions: hunters and Nemesis tags | synergy, Conductor data | M | 4 |
| 13 | Importance and relation table: restore importance for named bosses; our hostile factions excluded from healing gains; limit bounty clearing on freed slaves | fix | S | 3 |
| 14 | Escort pay and danger: pay by region state, robbers prefer escorts (after task 4) | living | M | 3 |
| 15 | Repair and limbs for our squads: repair tasks and kits on robot-bearing KMM squads, limb chances by role | behavior | S | 3 |

Asked alone, never inside a task above: armour and weapon-bonus race lists for Astartes (X2); organ cutting on own
characters; Work for Cats wages; bank and tax rules on the player's money; anything on combat plugins or constants; a
world path to dormant queen, daemon and start-only content.

## Not covered
Pure visual, animation, armour and weapon packs; start-only mods (hidden starts); translation and text-only packs.
DLL mods without source or config were judged from the catalogue. Effects of race gates, wage override and the second
"Salvage Parts" entry were not observed in game.
