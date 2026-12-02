# State

Installed 2026-12-02 16:38: code of commit 256bac2, verify green. KMM_Native.dll 2.11.0
(drive_bias on, routine_bias off). The owner keeps the save "Ordo Hermeticum" (Castaway start).
Third-party edit (owner, 01.12): WorkForCats.ini of workshop 3802290991, WageAtSkill0 20 -> 6, WageAtSkill100 200 -> 60;
backup backup/third_party/WorkForCats_20261201/. A Steam update restores the old values.
02.12: Traces and Fix sid shifts accepted (rules/sid_lock_accept.json, ADR 0005); corridors Dark Reavers 0.07, Red Hive 0.09.

## Built in the 01.12 wave (git log --since=2026-12-01)
- 01.12 wave (installed, detail in git log): demand ladder, Living thief alarm / rank / bribes, townsfolk and night shift,
  Rumors echo, Self flee, blood_hunt, hunter-beast relations, robot loot, wild ecology, tech money sink, recruit pay,
  wardrobe crossbows and signature pieces, Vram 4K->2048, Native 2.11.0 (drive bias on, routine off).
- 02.12: prices for Cult, Machinist and ashland; one aggressive wolf patrol eats knocked-out bodies (K6, the player's too);
  six unused wild squads in remote biomes of their kin (K5); ruins loot x1.5, at least two picks (`ruin_loot_*`).
  Town houses: resident squad fill total x2, own house lists x2 (`house_loot_*`). T7 closed (no own piece left).
- 02.12b: Traces road hazards (caravans wait, then go escorted) and assassins with a named target (avenge, bounty 20000+,
  captured town); elite: scavengers, escaped slaves, conquerors' caravans on vanilla town variants; probe lines R12 recruiting
  (flesh broker) and L13 bail (slaver greeting): a crash right after the recruiting line = remove it.

- 02.12c (not installed yet: install of 02.12 cancelled, tree edited during verify; all tests green): Gov count-only hook bus
  (`hookbus day:`), Native 2.12.0 (trace_id/take/stats; DLL in build/KMM_Native, rebuilt), Elite item lines "Craft of X." /
  "Worn by A and B.", N5 flee by data ratio only (no ratio = hold), player actor (strength band, actor_rival -> assassins),
  T8 prey takes whole caravan columns, carrion aftermath (15 squads), faction goals (every faction with a presence has an
  ambition and a want; levers: column, ambush, caravan, expedition; `goal <f>: <want> -> <t>` and `goal <f>: acted <lever>`).
- Process: tools/affected_tests.py (every test that names a changed file; builders run it once before the report).

## Passive signs to read next
town_folk_*, liv_bribe_*, liv_rank_*, journal echo ok / FAILED, war_held, cyber_robot_*, wild_age_*, night_skip_wanderer, liv_ko_eat_*, wild_unused_*, ruin_loot_*,
hazard cell, caravan wait / escort, assassin order / sent, PROBE r12_recruiting / l13_bail, town_variants_*,
base_raids_offers_enemy, PAY PROBE (no pact yet); earlier: `tick:` in crash.txt, rel_vanilla_skip, pact_base_skip,
wallet_skipped, caged_unfed, own_shift, ripple_clamped, sold_rel, rich_cats, base_fail, `hook call reached Lua`, wpn probe,
legendary_* counters, wpn FAIL. A crash on saving: first suspect UITweaks save previews.

## Unproven in game
amputate, NPC kill and first-aid orders, weapon moves, arrest by road hunters, dialogues and tolls between NPCs,
TAKE_MONEY on a short wallet, world state "run lua script", ws_set on our states, debt campaigns, flesh shop buying,
regenerates refill speed, hunger pace, town_mood read, drive and routine hooks, NPC carrier search, worn-hat read,
giant titan movement, REMOVED towns, beggar replies, fixed vendor money, the real DC_STARVING cut, the tick binding,
ally ripple timing, wardens and cage eating packages; new: townsfolk in old saves, bribe event 9, negative rank step,
perceived bounty condition 40, on-screen journal echo, second season, age above 100, robot kits used by repair, enemy pact
offer, blood_hunt, night addon, hunter-beast relations, wolves eating downed bodies, unused squads' meshes, ruin
picks as min..max. Installed combat is not vanilla (third-party layer). XP curve 5/30 kept (ADR 0012). Paused: faction temper, extortionists (git stash "paused 27.11").

## Next
1. Exit waves (ADR 0017, docs/ideas/exit-audit.md "Fix waves"; 102 WIRED / 17 PARTLY / 12 NONE): waves 1, 2, 3 at once
   (disjoint files, file lists in the audit), then 4 (Gov hook bus subscribers), then 5 (Rumors told list). Wave 1 starts
   from the goals already wired (docs/ideas/faction-goals.md); its goal Next: found, pilgrimage, convert, slaver victim town.
2. Then one final pass: build, verify, install, manifests commit.
3. Read the next session: tools/session_report.py (signs above, plus hookbus day, goal ... acted, actor_rival).
4. Earlier queue: H2, R12/L13 probe lines, B9 T11 setFaction sign, G2-G4, N8; recruits / Astartes; checks 6, 8, X3.

## Open problems
- First-call probes: a lock file in state/ after a session = that call crashed. T-009 weapon monotony; ~400 craft-only
  pieces have no wearer in data. Pillars P1-P5 (ADR 0007): no passive sign read yet.
- Public repo: local history not pushed; push only on the playtest word. Commit only by explicit paths.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov
clock; 30.11 start, hunger, tills, wallets, rackets, nemesis birth, worker-free load (8-9 s).
