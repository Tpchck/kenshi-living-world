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

## State and switches
- Session state. Switch: none for Gov itself; `runtime_off` entries are read here for all modules.

## Known defects and their root cause
- Timer `os.clock` with 1 ms step: the average sank into subnormal numbers (printed ~1e17) and throttling reacted to noise: fixed in d6999f6 (T-001 D).
  Review fix 9d47cca: Gov snapshot measured by the same timer.
- Crash 2 s after importing a save: ticks ran during the import: closed by the load gate in 4fc52b9.

## Signs in save/log
- debug.log `[KMM_Gov] modules: ...; clock qpc`, `summary`, `throttle N/N (avg ... ms > ... ms)` (fewer than the 49 of 22.11), `load gate: closed (save
  loaded)`.
- debug.log `[KMM_Gov] probe: captive read (first): dead=.. inSomething=..(type, prison N) carried=.. kidnapped=.. isChained=.. chainedMode=..`
  once per launch; `ERR` in a field = that read does not work. A caged, carried or chained man in a `fate:` line confirms the flags.

## Duplicates
- None.
