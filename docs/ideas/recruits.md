> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Recruits: places and prices for the strong (concept)

Batch 1a (rows R8, R11, T5, R9 audit; R7 dropped, section 3; playtest word 30.11, ADR 0016). Built as tools/streams/recruits.py (docs/modules/data/stream-recruits.md); unproven in game. Tags: [d] read in the merged
data (tools loader view: base, late mods and KMM_* applied; counts are of records live in the game, KMM_Fix clones of
bar-capped characters left out unless said), [doc] a repo doc, [guess] design value or unchecked. The audit scripts are not
in the repo; phase 2 makes them the build report (section 8). R12 (choose-recruiting probe) is a probe line since 02.12 (stream
recruits, probes; sign `PROBE r12_recruiting said` in logs/probe.log, unproven until the window is seen); T11 (RecruitRace sees mod uniques) is the stream part `rivals` (names file for KMM_RecruitRace); unproven in game.

## 1. What changes in the world
- The strong are found where the world keeps them and cost what they are worth; today nothing prices a person by skill.
- The captain of the Reactive World mercenary patrol can be hired for days, like the Mercenary Guild captains.
- Characters of the mods and of our own streams that lack the "join after defeat" packages get them like vanilla ones.
- Player side stays as it is: no join line gets a new gate; only the take-money value of lines that already ask money changes (R8), one new
  hire offer appears (R11), more people can be talked into joining after a defeat (T5).

## 2. Facts read from the data
- Join-capable uniques (a join action 3 or 18 below the dialogue of a character, BFS, first path per line): 600 characters,
  490 reachable by a squad source (town list of a placed town, homeless spawn, campaign squad, road or building spawn, faction
  squads, prisoner/slave/choose lists). Of them 139 vanilla, 351 mod (95 are KMM_Fix clones of bar-capped mod characters),
  so 256 mod uniques are the R8 scope. [d]
- Paid or free by combat ((attack + defence) / 2 of the stats link, else `combat stats`), 256 mod uniques: below 30 48 free
  and 54 paid; 30-49 14 and 42; 50-69 19 and 23; 70-89 25 and 12; 90 or more 14 and 5. Strong people are mostly free. [d]
- Price source. Join lines carry no price; the price is the take-money action (DA 8) value on the ref of a line above the
  join, and the PLAYERMONEY condition (cond 2) threshold of the parent line [d]; [doc] engine/items-trade-dialogue-saves.md
  section 5 "price = DA_TAKE_MONEY value on the line". In 186 of 233 paid paths of mod uniques the threshold equals the take.
- The paid price of 87 of the 95 mod uniques that carry a pay line is NOT per character: it sits in the shared lines of
  RecruitPrisoners (17 take-money lines in 11 dialogues of that mod, 138 packages, 1326 carriers): the prisoner in a locked
  cage asks 20000, discounts to 10000 (the personality variants carry 500 .. 100000). Same price for a skill 30 and a skill 100
  character. [d] Own per-character prices exist only in smaller mods (Band of Exiles, Bandit Variety, Strangers and Freaks,
  Weird recruit, Oni, Armor and Weapon Smith Recruits: 3000 .. 50000, no link to skill). [d]
- Vanilla for scale: bar hires 2000-7500 (combat about 10), pro hires 6000-20000, Lord Commander Epson 15000, nobles
  (Longen, Lady Kana, Lord Ohta, The Preacher, Lady Tsugi, Yabuta of the Sands) 100000 for combat 33-60. [d] [doc]
  vanilla/ref/economy-base.md "Recruitment" says prices are unrelated to skill and bargainable. Vanilla uniques stay.
- Gift-only: 39 reachable mod uniques have no join path with a money action and none gated by a cost of effort (cond
  77 recruitable, 63 in a locked cage, 7 imprisoned by target, 64, 59, 62). Most sit behind relation or story gates
  (cond 1, 20, 22, 36); not judged one by one. [d]

## 3. R7 guarded Astartes: dropped (lead decision after the lore check)
- Facts that stay: 16 reachable join-capable Astartes uniques (5 in town camps, 3 as campaign attackers, 8 in KMM_Relics squads);
  15 of 16 need "in a locked cage" (cond 63) on the first path read, only Sinrata has a take-money (no placed source), six have
  a cage-free talk path gated by the unnamed condition 14. [d]
- The weak spot is Silent Camp (type 4): "wandering Ken" is a squad of one, Karl, but no faction owns the camp and Karl has no
  faction ref, so nothing in the data says who would guard it. A guard squad would be invented lore. The camp is left as it is;
  no guard is added, the join lines are untouched, and Astartes strength is untouched. The other four camps already hold 3-24
  guards, and the Relics squads roam with their own escorts (Relics owns them).

## 4. R8 recruit price ladder (mod recruits only)
Scope: unique characters whose sid is not gamedata.base, rebirth.mod, Newwworld.mod, Dialogue.mod (a clone of a bar-capped character
answers for its original through rules/synergy_sids.json). Vanilla stays.
- A strong fighter costs more in this world. Bands by combat (see section 2): below 50 untouched (the RecruitPrisoners base: asks
  20000, discount 10000); 50-69 x2; 70-89 x3.5; 90 and more x5. Every price a line already asks, every PLAYERMONEY threshold above
  it and the same number in the line texts take the factor, rounded (100 below 10000, else 500), never lowered, never above 100000,
  the vanilla noble price (a number already above stays). [guess: factors]
- Only lines that already ask money change. A character with no money line is a free join: it stays free and is counted
  (`ladder_free_b<band>`). A character whose money is another mod's own line keeps it (`ladder_other_price_b<band>`).
- No place shift (the lead dropped it).
- Lever: the price is a ref value on a shared line, so one character cannot be priced alone. Per band one copy of the branch that
  reaches a pay line (the 120 lines of the 17 RecruitPrisoners pay lines, 11 dialogues, the packages); the join lines below stay
  shared; the character's package ref points to the band package. Built: 144 lines, 14 dialogues, 29 packages for the three bands
  on the real data (sids 826000-826479, band span 160).
- Money safety: DA_TAKE_MONEY on a short wallet is UNPROVEN [doc state.md]; a copy keeps threshold == take, so the line is shown
  only when the cats are on the account.
- Result on the real data (test run): 177 characters reach a band (71 / 61 / 45); 80 get a priced copy (41 / 29 / 10), 45 are free
  joins, 52 hold another mod's price.
- Sign: build counters `recruits_ladder_*`; in a save a paid recruit and the money gone.

## 5. R11 hire contracts on captains
- The offer "mercenary shop" (DIALOGUE 5464, package 5463 "mercenary guild"; lines 1 day 6000 .. 8 days 48000) has `AI contract`
  Bodyguard 5090 (24, 48, 72 hours on the refs). It is attached at the SQUAD (`dialog leader`), not the character: 62 squad
  templates carry a hire package. [d]
- Placed squads whose leader or name says mercenary: 27, 14 offer a contract. After the lore check only one gets the package:
  Mercenary patrol (DCR) 4998350 of Reactive World, leader a Mercenary Captain. Left out on purpose: Mercenary wanderers Bast HN
  and UC with the clone 711350 (state soldiers), "Mercenary guard 5 copy" (a garrison), Mercenary camp 51390 (not placed), gate
  guards, police and the Iron Company raiders.
- The squad is a record of a late world mod (Reactive World): the ref is a late edit like the Astartes union
  (astartes._add; counter `contract_late`).
- The price text of the lines stays; economy `guard_hire` already stacks it (6000 a day). The data line `AI contract` was never seen in
  a save here ("vanilla, unseen here"); setContractJob itself is PROVEN (log 15.11 [doc] engine/npc-control.md).
- Sign: a contract in the faction events list, `contractjob` in a save.

## 6. T5 join coverage for KMM and late-mod characters
- RecruitPrisoners + Tweaks and ThanksChumbo: 70 dialogues, 138 packages, 8 and 4 for ThanksChumbo; the Astartes and mod-race
  gates are widened by fix.json `astartes` union. Coverage among reachable non-slave characters: vanilla 317 of 409, other mods
  462 of 1002, KMM 621 of 872. By NPC class vanilla covers 86-97 % of classes 1 (law), 2 (military), 3 (trader), 4 (civilian),
  5 (shop), 8 (bandit); other mods lag. [d]
- Rule: a reachable non-unique, non-slave character of those six classes with no such package gets the most common package set of
  the covered characters with the same race, class and faction; else the same race and class. The class-only fallback is dropped
  (136 characters stay as they are). The refs are the donor's own, no new dialogue. The recruitable test itself (faction under 30,
  average skill under 25, class not enforcer, soldier, merchant or diplomat [doc] economy-base.md) is the engine's, so coverage
  does not make a guard recruitable.
- Result on the real data: 316 characters get a set (232 by faction, 84 by race and class), 137 have no donor, 161 uniques are left
  to R8. Counters `t5_added`, `t5_donor_faction`, `t5_donor_race`, `t5_skip_no_donor`, `t5_skip_unique`.
- Sign: packages on KMM characters in a save; a join line firing after a defeat.

## 7. R9 audit only
Per live placed TOWN record (variants are records of their own): the join-capable characters of `bar squads` and `residents`, owner
faction (first `faction` ref) and race, against the race treatment by faction [doc] vanilla/ref/places-creatures.md section 9
(Holy Nation: Skeletons hostile on sight, Hive hollow and need a human escort), table in rules/recruits.json. Counters
`audit_towns`, `audit_rows`, `audit_mismatch`; the rows go to build/recruits_audit.json when the build writes. No move.
On the real data: 979 town records, 8703 rows, 8 mismatches (Holy Nation owner with a Hive or Skeleton recruit): too thin to
justify a move, so none is made.

## 8. Owner, files, sids, load cost
- Single owner: tools/streams/recruits.py with rules/recruits.json (a switch per part); one call line in tools/streams/fix.py after
  astartes (bar_caps ran before). Sids 826000-826499 in KMM_Fix.mod, band b at 826000 + (b-1) x 160; checked free in the sid registries
  and in the built KMM_Fix. Order: audit, coverage, contracts, ladder.
- Load cost: data only; no runtime call, no per-state script. New records on the real data: 187 (144 + 14 + 29); changed records: 316
  characters (T5), 80 (R8), 1 squad (R11).
- Test tools/test/test_recruits.py runs the stream once on the real merged data.
- Docs: docs/modules/data/stream-recruits.md, one index row in docs/modules/README.md.

## 9. Lore check
Done by the lead before the code (R7 dropped, R11 narrowed, place shift dropped, class-only fallback dropped).

## 10. Unproven or unsupported
- Condition 14 meaning (the six free-talk Astartes). Whether DA_TAKE_MONEY on a short wallet works. Whether the band copy of the
  pay branch plays like the original (never seen in a save). The data contract line in a
  save. First-path BFS: a join line reachable by two parents shows the conditions of the first parent only; the build report
  must recompute with all parents. The town `type` enum. The price numbers and the place steps are design values with only the
  vanilla scale behind them.
