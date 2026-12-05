---
id: T-008
status: closed 2026-11-26 by the playtest word (T-016): the knockout window is not important, the ore module is retired
block: repair from session 24.11 (docs/decisions/0001)
decision: docs/decisions/0001, 0005
install: after review, with a second review of the runtime and native parts
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-008. Repair: KO hold answered without the native hook; Ore finds no node

## Evidence (session 24.11 10:26-11:41, new game)
- KO hold (T-001 A): debug.log 10:56:32 `KO release: Mercenary Police why=timeout held=28s asks=0 native=0 via=native
  (override calls=221 ...)`. Hook registered at load (10:26:14, `MedicalSystem::canGetUpWakeUp hook installed (ko_hold)`),
  the window was taken (`via=native key=...`), but the hook answered 0 times for this hold while its call counter grew.
  Earlier sessions: `calls>0 and asks>0` seen 5 times (22.11). The line says `via=native` while nothing native held.
- Ore (T-003): `v3 active ... nodes in state=0`; chain `task_other=1745 idle=1007 nodes=0 machines_seen=0` after two
  game days. The chain character -> task -> building -> node breaks before the node; workers run tasks 31 and 29.

## Steps
1. KO hold: read how KMM_Self (KMM_Self.lua:497-560) counts `native` and `asks` and how KMM_Native answers
   canGetUpWakeUp for a key (the key of the held character vs the character the engine asks about: miss_me/miss_key).
   Find why 221 calls gave 0 answers for this hold (key mismatch, character pointer vs handle, hold registered after the
   engine stopped asking, player-made KO). Fix at the cause; `via=` must name the path that really held.
2. Ore: follow one worker in the log through the chain; find which link reads nothing (task enum 31/29 map, building
   class of the mine, node lookup). Same root as RelicRace containers (isAContainer=0, storage=207) is possible: check.
   Fix at the cause; the chain line shows nodes > 0.

## Acceptance
- verify_all green; review pass.
- New game: debug.log `KO hold ... via=... timer=<before>-><after>` and `KO release ... native=N via=... hook_calls=C hook_miss=M near=D`
  (reading in docs/modules/runtime/native.md: native=N with N > 0 for holds that lasted; N = 0 with miss > 0 and a small near = pointer mismatch; calls flat = not asked); ore.log `nodes in state=N`,
  N > 0, `LINK ... who=npc|slave via=operators|occupant|task:*` and a `CHAIN ... mines=M linked=L ...` with `api=operators:ok` or `via=task:*`.

## Progress
- KO (commit e477ff9): the cause is not provable offline. `via=native` was set when ko_hold returned true, and the hook calls were never read, so
  "the engine did not ask" and "the engine asked about another pointer" looked the same (asks=0). Now the `KO release:` line carries
  `hook_calls=` and `hook_miss=` (miss = hook asked during a hold about a pointer not held, new DLL counter), `via=` names what really held
  (`native`, `native-idle`, `native+timer`, `timer`), and the core lever knockoutForceTimer is pulled beside the plugin hold, so the hold does not
  depend on the unproven pointer. The DLL (kmm_native.cpp, g_koMiss) needs a rebuild with tools/cpp/kmm_native/build.bat; Lua alone works with the
  old DLL (hook_miss then shows `0`/`-`). Next, from the owner's log: calls grow and miss grows with asks=0 = pointer mismatch (key by character);
  calls flat = the engine did not ask.
- Ore step 2: the playtest confirms mines loaded and mining occurred, so zero nodes was a broken task-to-building link, not missing mine data.
  `CharBody:getCurrentAction()` can be a movement Tasker (31/29); the actual work Tasker is in `Character:getOrdersReciever().orders/jobs/permajobs`.
  Ore now resolves the engine work target from those sources, prefers the ore building across task handles, and logs
  `LINK worker=... action=... task=... source=... field=... node=... class=... building_class=...`.
  The mine output lever remains `ProductionBuilding._resourceMiningLevel` (kmm_ore.lua `apply_level`); loaded mine targets contribute to `machines_seen`.
  Targeted offline tests cover movement action 29 -> permajob 87 -> Ore Mine and action 31 -> queued work Tasker 87; live confirmation remains pending.
- Ore step 2, rework (review 25.11 points B1-B4, SF1-SF3): the first pass still polled only the player's characters, so town crews, camp slaves
  and a foreign mine stayed out; stone mines were no template; KMM_Town counted town miners only on 87/152/189 while crews run the pretend
  190/221. Now KMM_Ore keeps a registry of every loaded ore or stone mine (scan of 1500 buildings around the squad, any owner; templates
  rebuilt with world resource mining 2 STONE, 69 buildings) and links workers from three sources on one per-worker clock: the mine's
  `currentOperators`/`getOccupant` and output growth, loaded NPCs from the KMM_Gov snapshot whose action is labour or pretend labour at the mine,
  and the player's job Taskers (bound `getPermajobCount/getPermajobData`, only while walking or standing, the near target wins). NPC hours drain a
  mine node by `npc_drain` and feed the nearest town vein through the new `KMM_Conductor.npc_mined`; the level is written on every node.
  KMM_Town's ORE4 mine step is removed (one owner); it keeps a miner (`KMM_Ore.is_miner`) out of its porters.
  Signs for the next session: `LINK worker=... who=player|npc|slave via=...`, `API operators ok` / `API occupant ok` / `API output ok`,
  `CHAIN ... nodes=N machines_seen=M ... api=...`. Engine reads without an in-game trace (currentOperators, getOccupant, production quantity) run
  under pcall, pause only their own source on error, and report `api=` states in CHAIN and the probe line `ore_module`.
- Ore step 2, second review (25.11, six should-fix points, commit "T-008 step 2 review fixes"): CHAIN `machines_seen` became `mines=` plus
  `linked=` (mines with a named, not output, worker) and the acceptance above needs an NPC LINK, so a scan alone no longer passes it; NPC labour
  next to a mine that resolves to no mine says once per task type what `subject`/`currentSubTarget` name, and `getUseableStuff` reports
  `API useable ok|nil`; the conductor decides how much a town crew takes (per ore_step at most the vein's yield cap, beyond the owner's need back
  into the vein, `mine_exhausted` from one helper for both draws), the crew says where; NPC hours no longer lower the node R (the town vein is
  their one depletion); the scan is four sub-spheres of at most 400 buildings, one per scan poll; KMM_Town marks labour at an ore template as a
  miner at once (`ore_kind`), `is_miner` window 0.5 h. Also: probed NPCs register a natural node they work, `ore.npc_radius` in
  conductor_params, near-mine grid, the round-robin no longer skips the entry moved by a drop, own pcall for the auto drill reads, the module
  table declared before the order hook, `[ore left]` only on the player's or unowned nodes.
