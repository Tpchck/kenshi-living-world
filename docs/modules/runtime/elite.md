---
name: Elite
kind: runtime
pillar: P4
status: on
switch: "rules/features.json runtime_off \"elite\"; rules/streams/elite.json native_special.enabled (data gate)"
files:
  - "build/KMM_Elite/scripts/init/kmm_elite.lua"
  - "build/KMM_Elite/scripts/kmm_elite_data.lua (generated)"
  - "tools/streams/elite.py"

depends_on: ["KMM_Conductor", "KMM_Gov", "stream elite"]
last_verified: 2026-11-23
---
# Elite

## Purpose
- A rich, informed faction keeps an elite squad at its town: Phoenix Seraphs (Holy Nation), Tenka Gusoku Guard (United Cities) and others from the stream.
- Meeting one is a mark of a strong rival: the player grows by surviving it.

## How it works
- Tick of `GameWorld::charsUpdate` (guarded, under Gov). Gate: `min_years` of game time passed, the player has characters, a faction town within
  `radius_max`, the faction alive, `wealth >= wealth_mult * wealth0`, `know >= know_min` when the field exists, faction cooldown, live squad limit.
- Spawn: squad template from kmm_elite_data.lua (faction -> template) near the faction town; event `elite_seen` on the conductor bus.
- Data side: special squads of the faction open on the vanilla "player enemy: <faction>" state (a4f55e1); stream elite also makes `personal_guard`
  and `own_ws` town-variant states (LINKN).

## State and switches
- Session state `last_spawn[fid]`. Switch `runtime_off` entry `elite`; data gates `native_special`, `personal_guard`, `own_ws` in rules/streams/elite.json.

## Known defects and their root cause
- ARCH.md 19.11 chose variant "B" (world state "player enemy"), the Lua gate by wealth stayed in code: two gates for one squad.
  Marker "elite: special squads gate opened by faction wealth" exists in session_report; the owner of the loop has to be chosen (docs/architecture.md).
- Wealth comes from the conductor model (class S).

## Signs in save/log
- debug.log `[KMM_Elite]` spawn lines; save: an elite squad template alive near a faction town (kmod.py).

## Duplicates
- Vanilla special squads (FACTION `special squads`) run the same loop by data. Module decides (wealth, years), data executes (template and gate).
