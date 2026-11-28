---
name: Bridge
kind: runtime
pillar: P3
status: on
switch: "rules/living.json row bridge.enabled; rules/features.json runtime_off \"bridge\""
files:
  - "build/KMM_Native/scripts/init/kmm_bridge.lua"
  - "build/KMM_Native/scripts/kmm_bridge_data.lua (generated)"
  - "tools/streams/living.py"

depends_on: ["KMM_Native", "KMM_Gov", "stream living"]
last_verified: 2026-11-23
---
# Bridge

## Purpose
- Reserved KMM world states answer from the live core, so data (spawns, bars, dialogues, campaigns) can react to a changing world without the model.
- `weak`: a gang with many dead platoons is weak; its homeless squads stop spawning and marauders take its biomes (both by data gated by the state).
- `ripple`: the player harms a big faction and its allies feel it.

## How it works
- WORLD_EVENT_STATE records live in the data (rules/living.json row bridge); this script turns them on through `KMM_Native.ws_set` from engine facts:
  `KMM_Native.getFactionForce` (read only: dead platoons ratio of all platoons).
- Ripple: engine callback `FactionRelations::affectRelations` of a big faction; allies get the same engine call with a smaller multiplier (a delta, never
  absolute). The callback only queues it (at most 8); the next tick makes one call, the first of a session under the crash
  lock `KMM_Gov.probe_call` key `ripple_affect` (state/probe_ripple_affect.off after a crash). It adds to the vanilla
  relation loss for a crime witnessed against an ally (docs/vanilla/ref/factions-world.md), it does not replace it.
- Timers use wall clock `os.time()`, not CPU `os.clock()` (34f9101). Self-check on the first tick of a world: `ws bridge ok` (probe state set and read back)
  or `ws bridge fail` (then the bridge stays silent and every state keeps its vanilla answer).

## State and switches
- Nothing stored in the save; overrides live in plugin memory and are recomputed after every load. Switch: data row `bridge`, `runtime_off` entry `bridge`.

## Known defects and their root cause
- `bridge: throttle` once in the 22.11 session: Gov timer noise, fixed in d6999f6.
- No log of a first `ws bridge ok` line was found in the repo logs; sign still to be seen after the 23.11 install.

## Signs in save/log
- debug.log `[KMM_Bridge] ws bridge ok`, counters `weak_on`, `weak_off`, `ripple`, `ripple_fail`.
- `bridge ripple: ... (event, mult, relation b -> a)`: a below b on a harm event = the event overload, allies cool; a above
  b = the amount overload, which is a defect to fix (apply the delta by setRelation).

## Duplicates
- Vanilla world states are fixed in data; this module is the only runtime source of the reserved KMM states. The model of the conductor must not set the same
  states.
- T-010 (7): `KMM_Bridge.busy()` is true while the ripple calls the engine; KMM_Deeds reads it and counts no deeds from these calls.