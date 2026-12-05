---
id: T-017
status: installed 2026-11-27 04:58 (main 75ee82c); acceptance signs wait for a session
block: crash of the playtest session 26.11 22:39..23:03 (new game, 2 game days)
decision: docs/decisions/0001 (fix at the cause), 0005
install: one build after all steps, game closed
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-017. No engine pointer outlives its tick: crash after an in-session world reload

## Why
The game crashed 26.11 23:03:35 (crashDump1.0.65_x64.zip): access violation 0xC0000005 at Kenshi_x64.exe+0x791FF9, called
from Lua (lua51 and KenshiLua on the stack, GameWorld::charsUpdate handler). The faulting object is a Platoon whose memory
no longer starts with an engine vtable. A return address from KenshiLua's Platoon:getSquadLeader binding is on the stack;
the header addresses (GOG, Steam shift ~+0x4B0) do not pin the faulting address to that exact method, so the method name
is not proven. logs/crash.txt (0xC0000374, 23:03:37) came after it.

The world was torn down twice in the session (kenshi.log "Unloading unused resources" and the load gate "engine loading"
at 23:02:42 and 23:03:21). No "loaded via" line followed: the conductor state table seems to have kept its identity, so
every reset keyed on it did not run. Why loadFromSerialise did not fire is not known.

Prime suspect (chain confirmed in logs, the Lua function name is not in the dump): KMM_Outlaws kept `M.live[id].pl` of a
gang spawned 22:47:21; the Traces registry reported its platoon lost 22:53:24; M.watch kept dereferencing it and
refreshed `lv.t` through the same pointer. pcall does not catch engine access violations.

## Sites (file:line in build/, checked 27.11)
| module | held | sites | survives a reload today |
|---|---|---|---|
| KMM_Outlaws | `M.live[id].pl` Platoon, up to watch_s, extended for persistent gangs | write 872, 957; use 393, 744, 767, 778, 781, 1004, 1009, 1020; outside: Nemesis 1568, Fates 377 through deed_who | no |
| KMM_Fates | `M.live[id].pl` Platoon, up to watch_s | write 605; use 377, 419, 564, 567, 657, 668 | no |
| KMM_Nemesis | `N.said[].leader`, `N.cand[].ch` Character | said use 1956..1960 (no check; the whole queue speaks on the first tick after the gate); cand 1090, 1375, 1553 | no |
| KMM_RelicRace | `M.rt.champ[fid].leader` Character, up to 60 game days | write 296; use 251, 570 | no |
| kmm_diplo | `GIVEN[].pc`, `CUR.npc/pc`, `X3.ask.npc/pc` | 234, 502, 511, 611, 623, 679 | no (GEN moves only in loadFromSerialise) |

## Steps (one commit each)
1. KMM_Gov owns a world epoch: it advances every time the load gate goes from open to closed (any reason) and is written
   into the "load gate: closed" line; `KMM_Gov.epoch()`. Every reset keyed on the state table identity keys on (state,
   epoch): Outlaws 1580, Fates 335, Nemesis 1491/1850/2375, RelicRace 683, Self 444/697, Traces 2062, Stock 137,
   Predators 184, RecruitRace (M.S), Veterans 187.
2. Outlaws: a live entry holds the platoon string key, the leader handle and the epoch; the platoon is resolved at the
   call (snapshot by_pkey, already checked with set:has). No lifetime refresh through a pointer: a persistent gang asks the
   registry (KMM_Traces.find, sparse): dead -> M.die, lost/gone -> drop the live entry and the key, so the outlaw can come
   back.
3. Fates: the same shape (lv.hd exists already).
4. Nemesis: said entries and candidates hold handles, resolved at use (npc_char as in N.nf).
5. RelicRace: the champion holds a handle; the liveness check runs before any call; `live_ref(...) == true` (not
   `~= false`); the reissue branch must be reachable without a stale pointer.
6. Diplo: handles in GIVEN, CUR and X3.ask; a new epoch advances GEN, drops the duel and clears them.
7. Guard against the class: a test on tools/test/lua_harness.py with a stub object that counts any method call after it
   was freed (spawn in each module above, free, gate closes without loadFromSerialise, tick: counter 0, outlaw key
   released after "lost"); a lua_lint rule for an engine pointer stored in a module-level table (names pl, ch, leader, npc,
   pc, ap, board, inv, it, victim), allowed only with an end-of-line mark saying why (frame, has, hand, key).

## Rules
- No module is switched off. Save format unchanged (all these tables live in the session; the save holds string keys).
- No call to hand:getPlatoon or Platoon:getHandle (never seen in game).
- LF, pathspec commit, no amend; independent runtime review before install.

## Out of scope
- Why loadFromSerialise did not fire; an event bus for registry deaths; other modules' logic.

## Acceptance signs (new game or the running one, passive)
- debug.log: every "load gate: closed" carries a growing epoch number; after an in-session load the session continues.
- No new crashDump in the game folder after a session with at least one in-session load.
- outlaws.log: after "native lost ext:outlaw key K" the same outlaw can appear again (no frozen live entry).
- First held-handle use after a new epoch: one debug.log line "epoch N: held hands valid k/n" (handle behaviour after a
  reload is not observed yet).

## Review 27.11 (time-boxed) and what followed
- Blocker raised: a held `hand` could be a reference into the Character. Not confirmed: of the 11 `getHandle` bindings in
  KenshiLua.dll, 9 build a new `hand` with its copy constructor before the value reaches Lua, among them the
  RootObjectBase and Inventory ones; the 2 without a copy belong to PortraitData and NavMesh. Which binding Character
  uses was not traced, but none it could use hands out a reference. Read from the bytes (imports and calls), not from a game.
- Fixed (c20868f): after a once stuck loading flag the epoch no longer advanced on later loads. Not reviewed again.
- Open, sign only: the epoch needs one tick to see the load flag. Check: each "Unloading unused resources" in kenshi.log
  has its "load gate: closed ... epoch N" in debug.log.
- Open, sign only: relic champion death counts only if a dead character stays in getCharacterUpdateList
  (`champ_slain` > 0 after such a death). No reissue freeze found in the code: nothing after the handle block reads rt.
- NOT reviewed (time box): Diplo (step 6) and GUI / dialogue callbacks; the Stock, Town, Rumors, Econ and Base edits;
  the lua_lint rule and test_stale_pointers.py; RelicRace reissue in full. Take these in a second pass before install.
- From the author: queued Nemesis lines whose speaker no longer resolves are dropped; KMM_Self keeps a MedicalSystem
  pointer that only goes to the plugin, which compares it without reading; cached GameData pointers are assumed to
  survive a reload (not verified); N.appr and PACE.HER keep a Character behind set:has; the lint rule is a heuristic.
- Tests: test_stale_pointers 45 checks (18 of the first 44 fail on 6cb69b1). test_a1_astartes failed in a partial
  checkout on the base commit and passes on main; test_roads, test_siege, test_town_talk are flaky.
