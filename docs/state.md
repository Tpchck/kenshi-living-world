# State

Installed 2026-11-30 12:25: code of commit e561538 (manifests 6907461). mods.cfg 672. Snapshot before in
backup/releases/ (latest pre_install); mods.cfg copy backup/cfg/mods.cfg.20261130_122523. The owner keeps the save
"Ordo Hermeticum" (Castaway start, 30.11). The 26.11 crash (Platoon method after a second in-session reload; Squad
Autonomy stale registry fits) is still unexplained.

## First session 30.11 11:36-11:58 (save Ordo Hermeticum)
No crash, no Lua error, probes ok. Each load froze about 38 s: every living chief's gang fate "free" state ran a world
state Lua script (~0.55 s of main thread a run, 69 runs); fixed 50a7722 (free states run no script), installed 12:25,
not yet seen. Start confirmed: marker relation 100, bounties 36k/50k/42k. Seen: native drive and routine hooks, WALLET
give, TILL probe and town, road hunter package, a gang chief down (Yabuta), outlaws, Diplo hook. Sign table:
the job tmp signs_20261130.md. Watch next: load time; Deeds got no callback in 22 min (earlier sessions 1-14 min);
Traces ext_rejected 4 with pool 0/12 unexplained; KMM_Cut probe cut_option_a has no getOptions (fallback b works).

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
1. The owner's next session (a couple of game days near Flats Lagoon): tools/session_report.py, then the signs below.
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
