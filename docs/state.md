# State

Installed 2026-12-02 15:00: code of commit d90cb91 (manifests bb69b80), verify green. KMM_Native.dll 2.11.0
(drive_bias on, routine_bias off). The owner keeps the save "Ordo Hermeticum" (Castaway start).
Third-party edit (owner, 01.12): WorkForCats.ini of workshop 3802290991, WageAtSkill0 20 -> 6, WageAtSkill100 200 -> 60;
backup backup/third_party/WorkForCats_20261201/. A Steam update restores the old values.
Final pass 02.12: sid shifts of Traces (clones) and Fix (street check dialogues, bar/resident copies) accepted through
rules/sid_lock_accept.json (ADR 0005). Profile gaps: Dark Reavers corridor 0.07 (crossbow roles of soldier templates count in
the map, not in the clothing shaping), Red Hive corridor 0.09 (small sample, shaping draws move with the five new wealth rows).

## Built in the 01.12 wave (git log --since=2026-12-01)
- Demand ladder: one shared pause per payment, turf and street collectors wait it out, debt repayment without the pause,
  pact leaders also offer a pact to an enemy at triple price; tax, tribute and extortion pay lines carry the pay script.
- Living: thief alarm of poor United Cities towns, police and Inquisitor hand-ins raise the rank by one; guards for sale take
  the vanilla bribe; rank lowered by a gate bounty; traders tell where lore papers lie; face check needs a perceived bounty.
- Town: townsfolk (own vanilla civilian templates up to six places), night-shift addon (map wanderers left to the rivals
  pass), a real fence keeps buying while the town is hot, spawn points on land by a heightmap mask.
- Rumors: first journal line of a day also on screen; fates of met heroes weigh double. Self: engine flees at the faction ratio.
- Behavior: blood_hunt on the aggressive animal patrol; seven brain items. Fix: hunter factions hostile to wild beasts,
  Astartes bonus weapons. Cyber: robot squads carry Skeleton repair kits and limbs as loot.
- Relics: wild ecology (older beasts of remote biomes, milder second season). Tech: late money sink (five researches).
- Recruits: pay by skill band, mercenary contracts, coverage. Wardrobe: crossbows for guards and soldiers of crossbow
  factions, wealth rows for five mod factions, signature pieces (Bounty Hunters, Machinists). Vram: 4K copies at 2048.
- Native 2.11.0: drive bias on, bed score buckets, night floor behind the routine switch (off). Tests: poisoned-handle replay.
- 02.12: prices for Cult, Machinist and ashland; one aggressive wolf patrol eats knocked-out bodies (K6, the player's too);
  six unused wild squads in remote biomes of their kin (K5); ruins loot x1.5, at least two picks (`ruin_loot_*`).
  Not installed yet: town container loot (batch E, squad `vendors fill total amount`). T7 closed (no own piece left).

## Passive signs to read next
town_folk_*, liv_bribe_*, liv_rank_*, journal echo ok / FAILED, war_held, cyber_robot_*, wild_age_*, night_skip_wanderer, liv_ko_eat_*, wild_unused_*, ruin_loot_*,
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
1. Read the next session: tools/session_report.py (signs above).
2. H2: no town of the 12 `item spawns` factions in any save yet. R12 waits for a CHOOSE_RECRUITING probe. B9: T11 waits for the setFaction sign.
   G2, G3, G4, N8 later.
3. Earlier: batches 1 recruits / Astartes (fix hub + RecruitRace), checks 6 poisoned-handle replay,
   8 mesh check, the 6 known `or true` asserts, Diplo X3 rec trace, flaky test_nemesis "mk nil".
4. Open: Dropped in Style stray Robotic_muscular_Arm meshes; a cap for roaming vendor restock.

## Open problems
- First-call probes: a lock file in state/ after a session = that call crashed. T-009 weapon monotony; ~400 craft-only
  pieces have no wearer in data. Pillars P1-P5 (ADR 0007): no passive sign read yet.
- Public repo: local history not pushed; push only on the playtest word. Commit only by explicit paths.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov
clock; 30.11 start, hunger, tills, wallets, rackets, nemesis birth, worker-free load (8-9 s).
