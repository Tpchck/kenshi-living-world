---
name: Nemesis
kind: runtime
pillar: P4
status: on
switch: "rules/features.json runtime_off \"nemesis\"; rules/conductor_params.json params.nemesis (N.DEF overrides)"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Nemesis.lua"
  - "logs/nemesis.log"

depends_on: ["KMM_Outlaws", "KMM_Traces", "KMM_Native", "KMM_Conductor"]
last_verified: 2026-11-23
---
# Nemesis

## Purpose
- A bandit the player beat and left alive, or who fled, can return with a nickname from that meeting, a growing gang and a grudge.
  A beast is never a rival, neither as the one hit nor as the winner; a new rival is told once, as `nemesis_born` under his
  final name (the outlaw birth under him is quiet; 30.11).
- On a new meeting the leader says a line about the place and the deed (`Character:say`); a second spare grows him ("Twice-Spared").
- A killed leader may leave an avenger; a final kill makes a rumour ("The Nameless finished ...").
- NPC rivals grow without the player: wins over other factions' NPCs give a name, a persistent squad and engine bounties.

## How it works
- Built over Outlaws (names, native bounty, spawn near the player via Traces). Nemesis adds: counting the player's hits
  (conductor hook `Character::_NV_hitByMeleeAttack` -> `KMM_Nemesis.on_player_hit`), outcome of the fight (`isDead`, `isDown`), birth of a rival
  (outlaw record with field `pg`), pursuit, lines, events.
- Long memory through `KMM_Native.remember_lt` / `memory_lt` (native LongTerm memory of the NPC about the player).
- "Worth" gate: a rival who sees a squad with nothing to take (`worth_money` 1000, `worth_gear` 2500, `worth_squad` 2, `worth_skill` 25) leaves.
- Rival squads are persistent squads with a vanilla AI package; the vanilla hunts (synergy `hunts`) are started by data, not here. An NPC nemesis of rank 2 is claimed through the Platoon (`ActivePlatoon.me`), not the ActivePlatoon; a failure reads `npc persistent FAIL <name>` in nemesis.log, success `npc persistent ok`.

## State and switches
- `S.ext.nemesis` plus field `pg` of the outlaw record (conductor save). Switch: `runtime_off` entry `nemesis`; params.nemesis keys override N.DEF.
- First error disables the module until restart; probe `nemesis_worth` reads state and respects `runtime_off`.

## Known defects and their root cause
- Switched off 19.11 as a "duplicate of data"; no bug of its own recorded (docs/decisions/0001). Back in d6999f6.
- First rival not guaranteed and failed rolls not logged: fixed in 7333d24.
- The engine sets no `LT_*` tag toward the player (0 of 90 squad memories in the 17.11 saves), so recognition by tag is not used; the module keeps
  its own memory (`pg`) and `remember_lt`.

## Signs in save/log
- logs/nemesis.log `hook call reached Lua: first_aid` / `lockpick` once each (debt hooks run with workerThread; N.debt runs only from the main-thread queue, N.wstats()); `debt_made` events as before.
- logs/nemesis.log: `nemesis_born:`, `said:`, `vanilla_ev:`, `leader_fell:` (last lines in the file date from 18.11).
- Save: outlaw records with `pg`; kmod.py shows the native memory of an NPC about the player.

## Duplicates
- Rival bounty: Nemesis never writes `o.b` itself; the daily flat `bounty_day` and the +1500 of a new meeting go through `KMM_Outlaws.add_base` (into `o.bb`, no `esc`), and Outlaws B1 is the only percent grower and decayer. Failures of that call are counted (`KMM_Nemesis.base_fail()`, the first one logged as `add_base failed`). Signs: `b1 npc grow:` lines naming a rival; an old save's `o.b` stays as is.
- Revenge and hunt campaigns: stream synergy (`revenge`, `ladder`, `hunts`, `recognition`) starts vanilla campaigns; Nemesis owns the personal rival
  and must not start a second campaign for the same gang (T-001 H lists these places).
- T-010 (1): the named hunter no longer emits its own `nemesis_hunter` event: `on_hunt` returns name, line and counts, Traces puts them into its `bounty_hunters` event.
- T-010 (2): the avenger for a dead boss is skipped when the data owns the revenge: `build/KMM_Conductor/revenge.json` (written by stream synergy: names with a
  synergy or vanilla revenge world state). Log `avenger skipped: <name> ...`; switch `params.nemesis.avenger_skip_data=false`.