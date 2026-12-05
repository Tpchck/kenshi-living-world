---
name: Gov
kind: runtime
pillar: infra
status: on
switch: "rules/features.json runtime_off (checked through KMM_Gov.off(name)); rules/conductor_params.json params.gov (qpc, win_runs)"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Gov.lua"

depends_on: ["KMM_Native (QPC clock, snapshot reader)"]
last_verified: 2026-11-23
---
# Gov

## Purpose
- No player sees it; it keeps the frame cost of our Lua inside a budget and gives modules a shared snapshot of loaded NPC.
- It holds the load gate: modules stay silent while the engine loads or imports a save.

## How it works
- `KMM_Gov.run(name, fn, ...)` measures a call; moving average over `win_runs` 20 and peak; over budget the module runs one tick of N (2, 4, 8) and
  recovers when the mean falls below half the budget. Names in use: conductor, conductor_ws, traces, elite, self, stock, diplo, tempo, limbs, deeds,
  nemesis, outlaws, recruitrace, bridge.
- Timer: QPC of the plugin (`KMM_Native.clock_fn`, `qpc` true), else `os.clock` (1 ms step). Averages below 1e-9 s are clamped to zero.
- `KMM_Gov.snapshot(ttl)`: one walk over `getCharacterUpdateList` per window, cached fields, lazily filled; a record is returned in a later frame
  only if `ogre_unordered_set:has(ch)` still holds. Returns nil on error and callers fall back.
- `KMM_Gov.off(name)` reads params.runtime_off; `KMM_Gov.busy()` is the load gate (closed after a save load, stuck flag ignored after 180 s).
- Health registry (`h_fail`): a failing mechanic pauses 1 / 5 / 30 min and retries; forever only for `noapi` or a crash guard.
- One reader of what holds a character: `KMM_Gov.captive(ch)` -> `{dead, caged, carried, ridden, kidnapped, chained}` (nil = unreadable; a single flag
  nil = its read raised; carried while awake = `ridden`, a rider on a mount of the riding plugin, never held; unproven that the plugin seats
  through the carry state: sign `ridden=true` in the first `captive read` line of a session with a rider), one crash lock state/probe_captive. Self (fate log, KO tie), Outlaws (`b1_caught`), Cut (`lying`), Traces (held
  leader, weapon pass) and RecruitRace (caged slave) ask it; each orders the flags by its own question. `chained` = field `isChained` or `isChainedMode()`.
- HOOKBUS (02.12, G2, concept docs/ideas/engine-capabilities.md A1-A7): one count-only bus. `KMM_Gov.hookbus_register()` runs at load and
  registers 34 notifications (list HB_LIST in KMM_Gov.lua; key `day` = `GameWorld::dailyUpdates`, `reset`, `newgame`, capture and carry, KO, amputate,
  first aid, platoon life, campaign, building, research, theft look). A handler adds 1 to a counter and sets a flag (no argument read, no handle kept,
  no game change); events the reference marks "Worker threads: supported" register with `{ workerThread = true }`. The main thread drains from
  `G.run` (at most once a second, at once on `day` and `reset`) and sends one event per key to the Conductor bus: `KMM_Conductor.subscribe("hook_day", fn)`
  or `"hook_*"`, fields `type`, `n`, `hook = true` (subscribers only: no journal, chronicle, save, reaction or RECENT ring). `reset` also clears the
  snapshot cache. Not registered: `Item::_NV_notifyTheftFrom` (Deeds counts it as w_theft), `Building::_NV_hitByMeleeAttack` (not in the reference),
  all overrides (they change an answer). Switch: `KMM_Gov.cfg.hookbus = { enabled, drain_s, off = { key = true } }`.
  Subscribers (exit wave 4, 02.12): `hook_camp_end` -> KMM_Siege settles a fired siege whose campaign never bound as "ended" (no fallback
  roll) and polls bound sieges at once (`hook camp_end: ... camp_pulse polled at once`); `hook_b_built` -> Runtime adds `player_base.built_value` (6, cap 60,
  4 buildings a day) to `S.base.built_bonus` and `S.base.value` (`set_base` keeps it), which raid_base and the campaign tech cap read
  (`hook b_built: ...`, counted, decays); `hook_day` -> Runtime marks the next tick (`hook day edge: ... edge_first / poll_first`, counts only)
  and KMM_Stock polls at once (`KMM_Stock.day_edge`); the old polls stay as fallback. Calls: at most one per drain (1 s) per key, no engine
  call. The b_built notification has no owner argument: it counts while the player's base is known (an NPC building in the loaded zone also
  counts: unproven). The day edge gains under a second over the poll: its value is the measured counters. Own day timers not switched:
  kmm_bridge `W.last_day`. Hot hooks, cost unproven: `aid`, `doctor`, `steal_look`, `ap_remove`, `ap_leader`, `b_broken`.
- TRACE DRAIN (02.12, G3, docs/ideas/player-warband-actor.md): Gov is the only consumer of the plugin trace ring (`KMM_Native.trace_take`,
  docs/modules/runtime/native.md "Traces 2.12.0"). `G.run` calls `G.trace_tick` at most once a second; while the world is not loading it takes up to
  20 events; on the load gate (`G.quiet` while open) one pass drops them (stale ids). Kind 1 (knockout) not older than 60 s becomes the hook event
  `trace_ko` (`victim`, `attacker` raw ids, 0 = no attacker seen; `ranged`); other kinds are counted only. Switch and numbers:
  `KMM_Gov.cfg.trace = { enabled, max_per_pass, max_age_ms, drain_s }`; counters `KMM_Gov.trace`.

## State and switches
- Session state. Switch: none for Gov itself; `runtime_off` entries are read here for all modules.

## Known defects and their root cause
- Timer `os.clock` with 1 ms step: the average sank into subnormal numbers (printed ~1e17) and throttling reacted to noise: fixed in d6999f6 (T-001 D).
  Review fix 9d47cca: Gov snapshot measured by the same timer.
- Crash 2 s after importing a save: ticks ran during the import: closed by the load gate in 4fc52b9.

## Signs in save/log
- debug.log `[KMM_Gov] hookbus: registered N, skipped M (...)` once per launch; `[KMM_Gov] hookbus day: name=n ...` once per game day (calls per key
  since the last day edge; `quiet` = none). A key never seen after many days = the engine does not raise it on this build.
- Native trace crash lock (2.13.1): the drain removes `state/probe_native_traces.lock` after the first successful read and 120 s of play; a world reset drains up to 512 events; only knockouts enter the ring.
- debug.log `[KMM_Gov] trace drain day: taken T ko K old O other X dropped D (total ko N, fail F)` on the hookbus day edge when anything was taken;
  absent while the DLL is older than 2.12.0 or no hook fires. `fail` > 0 = trace_take raised.
- debug.log `[KMM_Gov] modules: ...; clock qpc`, `summary`, `throttle N/N (avg ... ms > ... ms)` (fewer than the 49 of 22.11), `load gate: closed (save
  loaded)`.
- debug.log `[KMM_Gov] probe: captive read (first): dead=.. inSomething=..(type, prison N) carried=.. kidnapped=.. isChained=.. chainedMode=..`
  once per launch; `ERR` in a field = that read does not work. A caged, carried or chained man in a `fate:` line confirms the flags.

## Duplicates
- None.
