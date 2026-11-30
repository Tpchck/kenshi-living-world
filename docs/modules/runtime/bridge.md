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
- `help`: a deed that raises a big faction with anyone (the player or not) cools its sworn enemies toward the doer by a small share (criminal-paths 4.7).

## How it works
- WORLD_EVENT_STATE records live in the data (rules/living.json row bridge); this script turns them on through `KMM_Native.ws_set` from engine facts:
  `KMM_Native.getFactionForce` (read only: dead platoons ratio of all platoons).
- Ripple: engine callback `FactionRelations::affectRelations` of a big faction; allies get the same engine call with a smaller multiplier (a delta, never
  absolute). The callback only queues it (at most 8); the next tick makes one call, the first of a session under the crash
  lock `KMM_Gov.probe_call` key `ripple_affect` (state/probe_ripple_affect.off after a crash). It adds to the vanilla
  relation loss for a crime witnessed against an ally (docs/vanilla/ref/factions-world.md), it does not replace it, but it counts that
  loss: per ally and doer the first ripple of a window (`cap_days` game days, saved with the help drops) notes the relation, and an ally
  already down by `ripple.cap_pair` (default 12) since then, by the engine's witness hit or earlier ripples, is skipped. The start relation of the allies is read when the event is queued (before the engine's hit), and one ripple is scaled down so the pair does not pass the cap (`ripple_clamped` counter).
- Help (rules/living.json bridge.ripple.help, generated into kmm_bridge_data.lua): the same callback, a second handler `on_help`. Candidates:
  a help FactionEvent id (7..11, needs a melee blow record by the doer or against the helped power, as KMM_Deeds) or points (a number
  that is not a harm id 0..6 or 12: hand-in, reward; ids 1..6 and 12 cannot be told from points and are not taken). Per pair
  (power, doer) one deed per `cooldown_s` 300. The relation of the power toward the doer is read in the callback (first read under the
  crash lock `help_rel_read`) and again at the tick; the rise is what counts (`min_rise` 1), or the nominal 3 for a help event with a
  blow record when the callback came after the change. Sworn enemies = other listed powers the helped power holds at <= `enemy_max` -50.
  Each loses `share` 0.25 of the rise toward the doer, at least 1 and at most `cap_deed` 4, never below `floor` -75, at most `cap_pair`
  12 per pair per window of `cap_days` 3 game days; the sum is kept in the saved conductor state (`ext.bridge_hdrop`), so a reload does not reset
  it. The write is `setRelation(doer, before - drop)` alone under the `ripple_affect` lock (no event-0 `affectRelations`), the result is read back.
  Rule: the ripple stays for the player as the helper (the bridge's P3 point, the player's deeds have consequences); only help by the player's
  faction is taken, relation changes between NPC factions belong to the conductor model. Master switch is `ripple.enabled`; `help.enabled` its own.
- Timers use wall clock `os.time()`, not CPU `os.clock()` (34f9101). Self-check on the first tick of a world: `ws bridge ok` (probe state set and read back)
  or `ws bridge fail` (then the bridge stays silent and every state keeps its vanilla answer).

## State and switches
- Nothing stored in the save; overrides live in plugin memory and are recomputed after every load. Switch: data row `bridge`, `runtime_off` entry `bridge`.

## Known defects and their root cause
- `bridge: throttle` once in the 22.11 session: Gov timer noise, fixed in d6999f6.
- No log of a first `ws bridge ok` line was found in the repo logs; sign still to be seen after the 23.11 install.

## Signs in save/log
- `bridge help: <enemy> turns colder to <doer> for helping <power> (rise N seen|nominal, drop cap D): setRelation, relation b -> a`
  (+ ` -> setRelation had no effect`). Stats `help`. Unproven in game: that the callback reports hand-ins and
  rewards as points, the callback timing (before or after the change), `rels:getFactionRelation` inside the callback.
- debug.log `[KMM_Bridge] ws bridge ok`, counters `weak_on`, `weak_off`, `ripple`, `ripple_fail`, `ripple_capped` (gov why: "ally already cut ... (cap_pair)").
- `bridge ripple: ... (event, mult, relation b -> a)`: a below b on a harm event = the event overload, allies cool; a above
  b = the amount overload, which is a defect to fix (apply the delta by setRelation).

## Duplicates
- Vanilla world states are fixed in data; this module is the only runtime source of the reserved KMM states. The model of the conductor must not set the same
  states.
- T-010 (7): `KMM_Bridge.busy()` is true while the ripple calls the engine; KMM_Deeds reads it and counts no deeds from these calls.