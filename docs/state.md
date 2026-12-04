# State

Installed 2026-12-04 12:53: code of commit 487784e (+ manifests 8b0e03c), verify_all OK (214 tests). KMM_Native.dll 2.13.1 unchanged
(drive_bias on, routine bias proven 03.12, trace hooks all reached). The owner keeps the save "Ordo Hermeticum" (Castaway start, day 2.5).
Dog Scarf.mod (workshop 2488646239) left the Steam subscriptions: a removed dependency of MEGA Item Integration Patch (rules/excluded_mods.json).
Third-party edit (owner, 01.12): WorkForCats.ini of workshop 3802290991 wages 6/60; backup backup/third_party/WorkForCats_20261201/.
02.12: Traces and Fix sid shifts accepted (rules/sid_lock_accept.json, ADR 0005).

## Session 03.12 (read 04.12): no crash, no Lua error, probes ok=47 fail=0
Confirmed in game: journal echo on screen; routine bias armed -> proven (bed_biased 9178); all trace hooks incl. take_money; hook day
edge (poll first); acted waylay with a vanilla package; assassin order; hazard cells; duel offers; nemesis birth and NPC names.

## Installed 04.12 (first time in game next session)
- Weapon move: hasItem fails in the binding; the item's own inventory handle (Item:getInventoryWeAreIn) answers, "out" only right after
  a removal, a stale handle stops moves for the session. Session report: combat constants not compared while vanilla_combat is off.
- Exit leftovers (ADR 0017): bounty hunters' captive closed as jailed when not intercepted (vanilla carries him to the cage); a stormed
  siege breaks the gate (caravans cut, market tight); a founded site gets its LINKN town variant (KC.WSL.request API) and mines near the
  player send a miners' crew; a live hero defects (RecruitRace setFaction lever) or runs wounded (runAway); a lost relic expedition
  waylays a caravan. Convert and slaver victim town: no lever (exit-audit.md).
- N8 desk proof: a duel answer shifts by the leader's own MANLINESS. B9/T11: rivals take mod uniques (264 names, real uniques only).
- H2: resident squads of one culture fill houses from their culture's shop list (new zones only). Cut: harvest motive x3 near a flesh
  broker town (Mud Town).

## Passive signs to read next
`wpn probe getInventoryWeAreIn matched the owner`, `wpn: ... taken N` > 0, `wpn probe: a removed item still reads held` (stale);
`acted handover`, `captive handover skipped`, `acted gate_damaged`, `town_variant: ... acted town_variant`, `mine_open: ... acted mine_open`,
`acted defect:` (locks probe_rr_platoon / probe_rr_setfaction = crash), `acted wounded:`, `acted relic_fail:`, `desk: Diplo asked ... own nerve N`
(N gives the MANLINESS scale: rescale if 0 or 1), `rival uniques loaded`, `rival eyes unique`, `rival took unique`, `cut: broker near`.
Still unseen from 02.12: goal garrison/courier, ruin_empty, slave_caravan, siege_sortie, hook camp_end / b_built, townsfolk, bribe, rank,
PROBE r12_recruiting / l13_bail, PAY PROBE. A lock file in state/ after a session = that call crashed.

## Unproven in game
All 04.12 levers above; amputate, NPC kill and first-aid orders, arrest by road hunters, dialogues and tolls between NPCs, ws_set on our
states, debt campaigns, flesh shop buying, town_mood read, NPC carrier search, titan movement, REMOVED towns, ally ripple timing, cage
eating packages, townsfolk in old saves, bribe event 9, negative rank step, second season, robot kits by repair, enemy pact offer,
wolves eating downed bodies, ruin picks, waylay bands far from the player. Installed combat is not vanilla (third-party layer).
XP curve 5/30 kept (ADR 0012). Paused: faction temper, extortionists (git stash "paused 27.11").

## Next
1. Read the next session (signs above).
2. Left by data or lore: law and street life in Reactive World successor towns (no patrol squads in data, would be invented); Surgeons
   stay a clean clinic (no organ or limb buying); X3 dormant start content stays closed (931919f).
3. Queue that waits for a sign in game: W3 own ws_set flip, L13 bail window, B8 R12 recruiting window, G3 C6, G4 panels/verbs (low),
   T10 camp fires (held).

## Open problems
- A test run may rewrite rules/synergy_sids.json: revert it unless the installed build carries the new sids (check KMM_Fix.mod).
- T-009 weapon monotony; ~400 craft-only pieces have no wearer in data. Pillars P1-P5 (ADR 0007): no passive sign read yet.
- Public repo: local history not pushed; push only on the playtest word. Commit only by explicit paths.
- 32 install snapshots in backup/releases (~0.5 GB each) are not pruned automatically.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov
clock; 30.11 start, hunger, tills, wallets, rackets, nemesis birth, worker-free load (8-9 s); 03.12: journal echo, routine bias, trace hooks.
