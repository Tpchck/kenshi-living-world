# State

Installed 2026-11-30 15:22: code of commit 147a84a (manifests 068d856); f4e6f78 (hunger catch-up) is committed, not
installed. mods.cfg 672 (copy backup/cfg/mods.cfg.20261130_152241). The owner keeps the save "Ordo Hermeticum"
(Castaway start, 30.11). The 26.11 crash (Platoon method after a second in-session reload) is still unexplained.

## Sessions 30.11 (save Ordo Hermeticum; research files in the job tmp: signs_, save_, perf_, odd_, street_, wpn_,
deeds_, hunger_, meshscan_20261130*.md)
- 11:36-11:58: each load froze ~38 s (gang fate free states ran a world state script each); fixed 50a7722, seen fixed in
  12:26-13:05 (loads 8-9 s). Start confirmed (marker 100, bounties 36k/50k/42k). Seen: HUNGER/DRIVE/TILL day, WALLET
  give, Deeds callbacks, nemesis born, UC hunter squads trail the player, rackets, a Diplo duel, first-hour traces.
- Installed after it, not seen in game: TGM price probe skips road traders; Beak Thing hair unlinked and Druid Helm /
  Human Bone Armor female meshes swapped (no binormal: a render exception each frame); nemesis ignores beasts and tells a
  rival once; Cut asks getOptionsHolder first; weapon pass reads equipped weapons (probe `wpn probe`); hunger brake by
  the Conductor strength, eating tries every food item, refugees lose their food; worker-thread handlers
  ({ workerThread = true }, KenshiLua CallbacksReference Threading) for affectRelations, _NV_hitByMeleeAttack (queued,
  drained on the main thread), notifyCrimeWitnessed, Dialogue::_checkCondition, canGetUpWakeUp, xpFirstAid (queued),
  xpLockpicking. Signs: `hook call reached Lua:` lines in deeds/nemesis logs and the module docs.
- Not ours (odd_20261130): Perturabo sentence 45 = vanilla arrest; round wallet doublings = vanilla roaming vendor
  restock (an optional cap for roaming vendors is open); two caravans removed by the engine.
- Street life absent in one day by design (street_20261130): no starving NPC yet, no famine, no law owner on the route,
  no loan taken. Vanilla already makes looting a witnessed crime (500); Deeds now hears it through the crime hook.
- Conflict: new "worker-thread events reach Lua with workerThread" against the rules file trap "Callbacks on worker
  threads do not run Lua: use KMM_Native hooks"; decided toward the documented flag; the rules file line waits for the
  owner's word.

## Installed 30.11, not seen in game
- Criminal world (ADR 0013): road hunters, street checks, posters, NPC organ and limb cuts, player limb cut (C++), law
  patrols search NPC carriers of banned goods, covered face hides a wanted leader; debt with collectors and messengers.
- Start: three primarchs (Horus, Angron, Perturabo), bounties and skills in docs/modules/data/stream-castaway.md; 0 cats
  (playtest 30.11).
- Hunger and world cycle: NPC hunger, feeding, death by hunger with brakes, food blocs; regenerating residents; beggars and
  starving bandits on the roads. NPC drive and routine probes and log-only hooks (biases off).
- Mods 29.11 and the pre-final audit: out/audit_20261130/; map docs/generated/MODMAP.md, towns REGISTRY.md.
- Cohesion 30.11 (7 of 8 links; link 7 relic -> elite waits for the Elite know gate) and economy 30.11 (tills, wallets,
  house prices, capped outliers, paid cats arm the taker): statuses in docs/ideas/economy-map.md and the module docs.

## Next (paused 30.11 by the owner; resume on his word)
1. Install the committed, not installed: d436f8a (witness slots, victim tellers), 41bedb5 (Thrasher mount unlinked,
   Necron mask mesh). Installed now: 206d374 (purses, one-time data decode, hunger catch-up and all before).
2. Duplicate audit (playtest 30.11): part 1 done, job tmp audit_vanilla_20261130.md: fix (b) pact vs vanilla visit
   taxes (UC, Guild, Shek, Holy), Conductor relation deltas on top of vanilla kills, trader cash three writers; add an
   ADR line for Outlaws B1 top-up. Part 2 (ours vs ours) and part 3 (mods vs ours) stopped unfinished: rerun. Known part
   2 case: 56 Traces squads get WALLET.give on top of a fixed vendor money (one owner: the data purse).
3. 26.11 crash research stopped unfinished: rerun (job tmp crash26_20261130.md if written).
4. Owner's word needed: Dropped in Style stray Robotic_muscular_Arm meshes (job tmp visual_20261130.md); the rules
   file trap line on worker threads.
5. Next session: tools/session_report.py; signs `hook call reached Lua`, `wpn probe`, refugee_food_removed, caught_up,
   `json decode`, victim teller; combat stutter (worker handlers wait for Lua).

## Signs still unread
PAY PROBE (no pact yet), legendary_* counters, wpn FAIL. A crash on saving: first suspect UITweaks save previews.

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
