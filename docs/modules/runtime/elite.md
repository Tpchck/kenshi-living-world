---
name: Elite
kind: runtime
pillar: P4
status: written (T-003)
switch: "rules/features.json runtime_off \"elite\"; rules/streams/elite.json native_special.enabled (data gate)"
files:
  - "build/KMM_Elite/scripts/init/kmm_elite.lua"
  - "build/KMM_Elite/scripts/kmm_elite_data.lua (generated)"
  - "tools/streams/elite.py"
  - "tools/streams/test_ws_scope.py (verify_all gate)"

depends_on: ["KMM_Conductor", "KMM_Gov", "stream elite"]
last_verified: 2026-11-23
---
# Elite

## Purpose
- A rich, informed faction keeps an elite squad at its town: Phoenix Seraphs (Holy Nation), Tenka Gusoku Guard (United Cities) and others from the stream.
- Meeting one is a mark of a strong rival: the player grows by surviving it.

## How it works
- Tick of `GameWorld::charsUpdate` (guarded, under Gov). Gate (review 2 R8, no calendar): the player's squad has grown to the faction's ordinary
  heavy soldier, average (melee attack + defence) / 2 of the player characters >= `player_vs_base` 0.6 x `base_cs` (combat stats of the base
  fighter: Holy Nation 50, United Cities 58; CharStats `__meleeAttack` (two underscores) and `_meleeDefence`, review 3 S4; once per session
  per faction `elite gate <name>: player level N (source), need M (…) -> open|below`), the player has characters, a faction town within
  `radius_max`, the faction alive, the player is its enemy (engine `FactionRelations:isEnemy`, conductor `rel <= enemy_rel` when the call is
  missing), `wealth >= wealth_mult * wealth0`, `know >= know_min` when the field exists, faction cooldown, live squad limit.
- Spawn: squad template from kmm_elite_data.lua (faction -> template) near the faction town; event `elite_seen` on the conductor bus.
- Native path (plugin alive): the faction's UNIQUE_SQUAD_TEMPLATE in `special squads` waits behind its own lock WORLD_EVENT_STATE, false by its
  data (`NPC is` AND `NPC is NOT` of own_ws.false_npc). The module opens it with `KMM_Native.ws_set` for `gate_open_days`, then closes it; the
  engine spawns and respawns the squad. The override is not saved: after a load the lock is closed. No plugin: the Lua spawn, same gate.
  With the plugin the module only reports: the shelf is spent and `elite_seen` emitted when a platoon with the unique template is first seen (Gov snapshot,
  then the faction's active platoons); a gate that closes with no squad seen logs `no squad seen` and costs nothing.
- Stream elite also makes `personal_guard` and `own_ws` town-variant states (LINKN). Rumors "player is enemy of <faction>" (KMM_Fix, living.py)
  read their own pure "player enemy" state, not the elite lock.

## State and switches
- Session state `last_spawn[fid]`, `open_day[fid]`; both dropped when an earlier save is loaded (day lower). Switch `runtime_off` entry `elite`; data gates `native_special`, `personal_guard`, `own_ws` in rules/streams/elite.json.

## Known defects and their root cause
- Two gates for one squad (19.11 variant "B": data lock "player enemy", Lua opened the same lock by wealth): without the plugin the elite came
  out on enmity alone, with it on wealth alone; the lock was also read by the KMM_Fix rumor dialogues. T-003: one gate, the module decides both
  halves; the lock keeps its sid, type and name (save). test_ws_scope checks it with the other own states and is in the verify_all gate.
- Wealth comes from the conductor model (class S).

## Signs in save/log
- debug.log `[KMM_Elite]` spawn lines; save: an elite squad template alive near a faction town (kmod.py).

## Duplicates
- Vanilla special squads (FACTION `special squads`) run the same loop by data. Module decides (wealth, enmity, the player's growth), data executes (template and gate).

## Relic find feeds the know gate (30.11)
`know >= know_min` counts `params.elite.relic_know` (0.5, rules/conductor_params.json) extra while RelicRace holds a champion for the faction (S.ext.relicrace.champ). Sign: gate line `knowledge below need ... + relic 0.50`, counter `relic_know`. The wealth gate and the enemy gate are unchanged.

## C5 merge (final.md C5)
- The two gates: (a) data, the lock WORLD_EVENT_STATE of the faction's UNIQUE_SQUAD_TEMPLATE in `special squads`, written by tools/streams/elite.py `native_special` (elite.py:247-273, rules/streams/elite.json `native_special`, `own_ws.false_npc`); (b) runtime, `eligible` in kmm_elite.lua (player level, wealth, enmity, know, cooldown) which opens the lock with `KMM_Native.ws_set` (kmm_elite.lua:347-437) or spawns by Lua without the plugin.
- Which is the gate: the module. The vanilla field cannot do it: a WORLD_EVENT_STATE reads only NPC/faction/relation conditions, with no wealth model, no combat level of the player's squad, no cooldown. The data lock is the executor (a switch the engine reads to spawn and respawn the squad), the module's `eligible` is the only decision. T-003 already made it so: the lock is false by its own data and no longer reads "player enemy" (that enmity is now an input inside `eligible`, `FactionRelations:isEnemy`). Writers of state: the stream writes the lock once at build, the module flips it at runtime; no state has two deciders. Nothing to relocate; architecture.md:36 was stale and now points here.
- Left, not code: none. The lock cannot be dropped (the engine spawn runs behind it); the doubled loop is the vanilla respawn plus the module's gate, by design.
