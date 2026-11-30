# State

Installed 2026-11-28 22:05: code of commit 51b2588. mods.cfg 667. Snapshot before:
backup/releases/20261128_220556_pre_install; campaign copy backup/saves/20261127_045827_pre_install. No session since
26.11 (CRASH 23:03:35 in a Platoon method about 1 s after a second in-session reload; Squad Autonomy stale registry fits,
docs/engine/plugin-levers.md section 4 item 4, unproven). Signs need a new Castaway game.

## Written since the install, not built, not seen in game
- Criminal world (ADR 0013): road hunters, street checks, posters, NPC organ and limb cuts, player limb cut (C++), law
  patrols search NPC carriers of banned goods, covered face hides a wanted leader; debt with collectors and messengers.
- Start: three primarchs (Horus, Angron, Perturabo), bounties and skills in docs/modules/data/stream-castaway.md; 0 cats
  (playtest 30.11).
- Hunger and world cycle: NPC hunger, feeding, death by hunger with brakes, food blocs; regenerating residents; beggars and
  starving bandits on the roads. NPC drive and routine probes and log-only hooks (biases off).
- Mods 29.11: Dark Hive patch, Skeleton Frame Cover, Titans, Gastronome Tweaks + 6 patches, Gusoku (ronin clans), straw
  mino cape + neck patch, UITweaks plugin. Pre-final audit 29-30.11 (out/audit_20261130/): mods adapted to each other, mod
  food and medicine in stores, blueprints sold, hands slot bracers, runtime review fixes. Map: docs/generated/MODMAP.md,
  tools/modmap.py who; towns: docs/generated/REGISTRY.md (rebuilt 30.11, compares against the 28.11 build until the next).
- Cohesion 30.11 (7 of 8 links): faction famine = real store shortfall; every culture banning hashish busts drug flows;
  slave hunger losses raise slave raids (zero until slave_caravan is on); famine refugees leave hungry and beg; low food
  around the Starving Bandits' camp raises their raid need; Blackshifter debt continues under the next head. Link 7
  (relic find -> elite) waits for a read of the Elite know gate.
- Economy 30.11 (docs/ideas/economy-map.md, statuses there): finite town tills by size and owner, cap 25,000, daily
  restock outside food stalls; wallets by place; one house price scale; escort, dice, bank and bounty outliers capped;
  pacts, tolls, starving-bandit demands grow with the purse; cats paid for pacts and Diplo arm the taker (sign
  `PAY PROBE`); rich owners refill thin towns faster.

## Full dry run 30.11 (accepted 9730a57)
kmm_build --write all rc=0, 0 errors; KMM_Native 2.10.0 compiled, the dll is in build/KMM_Native. Fixed: 55 vendor refresh errors (F32), PROFILE GAP 8 -> 0 (corridors for shek, hivers_west, bandits_starving),
body masks before the check, 1446 save-compat lines accepted (new game), 190 campaigns start. 185 tests, 12 test-only
fixes. verify_all last left: the old Personalities EXPANDED name in the live mods.cfg (the generator fixes it), api_audit
without tools/ref headers in a tree (run in main), test_wanted (passes alone). The cohesion and economy commits came
after the dry run.

## Next
1. Final pass on the playtest word: lo.py, tools/catalog.py, KMM_Vram first (shrink.py); kmm_build --write all
   --install in main (runs verify_all); install with the game closed. Then the first session: tools/session_report.py.
2. Lore desk: docs/ideas/lore-desk.md, the owner's queue; read it every session and decide.
3. Economy open: the ~3.5 million wallet of one merged character; debt fines by purse; Traces wallets by tier; Tempo
   till after the tills are seen.

## Final pass must check
Counters: till_*, money_place:*, income_cap:*, house_price:*, owner_restore_soft_skip, tk_named, spawn_restore,
race_unlink town removal, slot_count:*, blueprints_placed. Watch "wpn FAIL" (Squad Autonomy flag vs our weapon move).
A crash on saving: first suspect UITweaks save previews (MCM SavePreviews).

## Unproven in game
amputate, NPC kill and first-aid orders, weapon moves, arrest by road hunters, dialogues and tolls between NPCs,
TAKE_MONEY on a short wallet, world state "run lua script" (now also the paying lines), ws_set on our states, debt
campaigns, flesh shop buying, regenerates refill speed, hunger pace, town_mood read, drive and routine hooks, live-goal
task data, NPC carrier search, worn-hat read, giant titan movement, REMOVED towns, beggar replies, fixed vendor money,
refugee package 3951 in the copy, the real DC_STARVING cut. Signs: docs/modules. Installed combat is not vanilla
(third-party layer). XP curve 5/30 kept (ADR 0012). Paused: faction temper, extortionists (git stash "paused 27.11").

## Open problems
- First-call probes: a lock file in state/ after a session = that call crashed. T-009 weapon monotony; ~400
  craft-only pieces have no wearer in data. Pillars P1-P5 (ADR 0007): no passive sign read yet.
- Public repo: local history not pushed; push only on the playtest word. Commit only by explicit paths.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov
clock.
