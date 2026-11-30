# State

Installed 2026-11-30 14:38: code of commit 458d079. mods.cfg 672 (copy backup/cfg/mods.cfg.20261130_143857).
The owner keeps the save "Ordo Hermeticum" (Castaway start, 30.11). The 26.11 crash (Platoon method after a second
in-session reload) is still unexplained.

## Sessions 30.11 (save Ordo Hermeticum; tables in the job tmp: signs_20261130b, save_20261130b, perf_20261130b, hair_20261130)
- 11:36-11:58: each load froze ~38 s (gang fate free states ran a world state script each, ~0.55 s a run); fixed 50a7722.
- 12:26-13:05 (one game day): loads 8-9 s (one 20 s), 7 script runs. No crash, no Lua error. Seen: HUNGER/DRIVE/TILL day,
  WALLET give, Deeds callbacks, nemesis born with memory, two UC hunter squads trail the player, rackets, a Diplo duel,
  all four first-hour traces. Start confirmed (marker 100, bounties 36k/50k/42k).
- Fixed after it, installed 14:38, not seen: TGM price probe no longer ends on six road traders (5782c7e); Beak Thing hair
  unlinked (mesh lacks binormals: a render exception each frame, 96% of kenshi.log; 458d079).
- Not seen in one day: beggars, starving bandits, refugees, debt, street checks, law searches, Cut acts, PAY PROBE, Elite.
- Unexplained: Perturabo sentence=45 with no arrest logged; nemesis credits Sarek for a beating by a Great Beak Thing;
  round doublings of non-trader squad wallets (Drifters_15 7000 -> 14000; our code gives at most 6000 at spawn); two 20k
  caravans gone with no event. KMM_Cut probe cut_option_a has no getOptions (fallback b works).

## Installed 30.11, not seen in game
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

## Next
1. The owner's next session: tools/session_report.py; check the 'not seen in one day' list and the unexplained items.
2. Lore requests: docs/ideas/lore-desk.md (the desk session is closed; the owner writes "лор" to the lead).
3. Open: Traces wallet and town till write calls unproven; Starving Bandits demand texts written as bands only.

## Signs to read after the first session
Logs: PAY PROBE, WALLET give, TILL probe, TILL town. Counters: till_*, legendary_*, money_place:*, income_cap:*, house_price:*, owner_restore_soft_skip, tk_named, spawn_restore,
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
