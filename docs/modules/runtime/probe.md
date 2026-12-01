---
name: Probe
kind: runtime
pillar: infra
status: on
switch: "rules/features.json runtime_off (reported as `off`, not `fail`)"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Probe.lua"
  - "logs/probe.log"
  - "tools/session_report.py"

depends_on: ["KMM_Gov", "KMM_Conductor", "all KMM_* modules"]
last_verified: 2026-11-23
---
# Probe

## Purpose
- Every game session starts as a test: the engine calls the mechanics stand on are checked once, and the result goes to logs/probe.log.

## How it works
- `start_s` seconds after the player has characters, one pass over probes, then a second pass (`repeat_s`) for probes that depend on warm-up.
  Strictly read only (no spawn, createItem, addItem, addMessage, say, setRelation, field write, save write); methods like `addMessage` are only checked for
  existence.
- One line per probe: `PROBE <name> ok|fail|absent|off <value or reason>` and `PROBE summary ok=N fail=M absent=K pass=P ms=<sum> slow=<name>:<ms> off=O`.
- Per module `mod_<Name>`: absent (no global), fail (self-disabled flags), off (`runtime_off`), ok. Probes: `ruin_containers`, `nemesis_worth`,
  `squad_template`, `world_model`, `journal`, and others.
- Crash guard: lock file state/probe_kmmprobe.lock; a lock at start marks the probe as crashed and writes `state/probe_kmmprobe_<name>.off`.

## State and switches
- Nothing written to the save. No own switch.
- One exception to read-only: probe `fence_flag` rewrites the same value of `_iBuyStolenGoods` on one resident trader once, under `KMM_Gov.probe_call("stolen_flag")` (lock state/probe_stolen_flag.lock, shared with the Town fence flip): no change to the game.

## Known defects and their root cause
- Probes `nemesis_worth` and `squad_template` ignored `runtime_off`: fixed in d6999f6 (T-001 F). `absent` results appear while the conductor state is not
  loaded yet.

## Signs in save/log
- probe.log `PROBE summary ok=17 fail=0 absent=2 ...` (22.11, before the install); session_report section "Self-check" compares with the last session.
- probe.log `PROBE fence_flag ok field=platoon|me type=boolean value=... rewrite=ok` (the flag is readable and writable; a `fail` line says why; `absent` = no resident trader loaded in that pass). A lock file state/probe_stolen_flag.lock left after a session = the write crashed (the call then stays off).

## Duplicates
- tools/session_report.py and tools/health.py read the same logs offline; Probe is the only in-game check.
