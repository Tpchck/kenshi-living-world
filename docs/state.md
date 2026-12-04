# State

Installed 2026-12-03: code of commit a69c98e, verify green. KMM_Native.dll 2.13.1
(drive_bias on, routine_bias armed by Town behind its lock; trace hooks behind a one-session crash lock). The owner keeps the save "Ordo Hermeticum" (Castaway start).
Third-party edit (owner, 01.12): WorkForCats.ini of workshop 3802290991, WageAtSkill0 20 -> 6, WageAtSkill100 200 -> 60;
backup backup/third_party/WorkForCats_20261201/. A Steam update restores the old values.
02.12: Traces and Fix sid shifts accepted (rules/sid_lock_accept.json, ADR 0005); corridors Dark Reavers 0.07, Red Hive 0.09.

## Session 03.12 19:18-19:59 (read 04.12): no crash, no Lua error, probes ok=47 fail=0, 5 reloads, campaign day 2.5
Confirmed in game: journal echo on screen (x2); routine bias armed -> proven, lock removed (Native bed_biased 9178); all trace hooks
reached incl. take_money; hook day edge (poll_first=1, edge_first=0: the poll saw the day before the engine edge); acted waylay with
a vanilla package on the band; assassin order 1 (sent 0); hazard cells 25; duel offers 5; nemesis born, 21 NPC names, one fell.
Defects: (1) weapon moves have never taken a weapon in any session (wpn taken 0; every FAIL is "hasItem unreadable"):
Inventory::hasItem has two overloads (GameData*,int / Item*), the binding call fails under pcall and NAT.WPN.held returns nil
without the item-list fallback (KMM_Traces.lua NAT.WPN.held). (2) session_report flags Combat Tweaks constants as [!] although
rules/streams/fix.json vanilla_combat is off (ADR 0008 amendment 2): the check must honour enabled=false.
Not seen (early game, no base, no campaigns): goal garrison/courier, ruin_empty, slave_caravan, siege_sortie, camp_end, b_built,
townsfolk, bribe, rank. Steam updated CATO V4.mod and SquadAutonomy.mod since the install.

## Built since the last install (git log --since=2026-12-01)
- 01.12 and 02.12 waves (installed 02.12 16:38, detail in git log): demand ladder, thief alarm, townsfolk, Rumors echo, wild ecology,
  wardrobe, prices, wolf patrol eats downed bodies, ruins and house loot, Traces road hazards and assassins, elite variants.
- Installed 02.12 23:48 (final pass, review fixes d28eee9 and d625590):
  02.12c: Gov hook bus, Native trace stats, elite item lines, N5 flee by data, player actor, T8 caravan columns, carrion, faction goals.
  Exit waves (ADR 0017, docs/ideas/exit-audit.md "Done 02.12"): recruit / founded camp / goal -> garrison patrol; pilgrimage and
  demobilized -> courier; lie_low gates columns, patrols, couriers; forge news -> relic champion; expedition empties the ruin;
  far robbery and road loss -> waylay band (`KMM_Traces.waylay` / request tag waylay); far justice -> law patrol; enslaved hero ->
  slaver caravan; far dig empties the ruin; siege fallback -> sortie column; Tempo slave_caravan and shelf restock on;
  Native 2.13.0 (DLL built 02.12 22:55) routine bias armed by Town behind state/probe_routine_bias.lock (lock at load -> .off);
  Gov subscribers camp_end (siege poll), b_built (base value +6, cap 60), day edge; Rumors tells settlement_founded.

## Passive signs to read next
New: `goal ... acted garrison|courier`, skipped_low, `loot_sold: acted stock price`, `relic_forge_known: ... acted champion`,
`acted ruin_empty`, `acted waylay`, `acted hunters`, `acted slave_caravan`, `acted column: fallback withdraw`, SLAVES demand, RESTOCK,
`ROUTINE bias armed|proven|DISABLED`, `hook camp_end:`, `hook b_built: ... acted base_tech`, `hook day edge`.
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
picks as min..max; exit waves: all new levers above, routine bias effect, waylay bands far from the player. Installed combat is not vanilla (third-party layer). XP curve 5/30 kept (ADR 0012). Paused: faction temper, extortionists (git stash "paused 27.11").

## Next
0. Fix the two defects of session 03.12 (above): wpn held() fallback to the item list on a failed hasItem; vanilla_combat check.
1. Read the next session (new signs too: `trace hooks skipped`, waylay_visible, siege_sortie, ruin_empty_busy, courier_noplan,
   evicted_low, garrison_dup; a lock in state/ after a session = crash there).
2. Tool: tools/session_report.py (signs above, plus hookbus day, goal ... acted, actor_rival).
3. Exit leftovers (exit-audit.md "Done 02.12"): founded town variant, convert, slaver victim town, Fates defect/wounded, cage handover.
4. Earlier queue: H2, R12/L13 probe lines, B9 T11 setFaction sign, G2-G4, N8; recruits / Astartes; checks 6, 8, X3.

## Open problems
- A test run rewrites rules/synergy_sids.json (living/synergy stream tests or test_gang_fates / test_t015_d1): revert it, never commit it.
- First-call probes: a lock file in state/ after a session = that call crashed. T-009 weapon monotony; ~400 craft-only
  pieces have no wearer in data. Pillars P1-P5 (ADR 0007): no passive sign read yet.
- Public repo: local history not pushed; push only on the playtest word. Commit only by explicit paths.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov
clock; 30.11 start, hunger, tills, wallets, rackets, nemesis birth, worker-free load (8-9 s).
