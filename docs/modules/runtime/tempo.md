---
name: Tempo
kind: runtime
pillar: infra
status: on
switch: "rules/features.json runtime_off \"tempo\"; rules/conductor_params.json params.tempo (run_rate, jog_rate, walk_rate, rest_rate, hunger_*)"
files:
  - "build/KMM_Tempo/scripts/init/kmm_tempo.lua"
  - "logs/tempo.log"

depends_on: ["KMM_Gov", "KMM_Conductor", "KMM_Stock"]
last_verified: 2026-11-23
---
# Tempo

## Purpose
- Running has a price for the player: fatigue builds on a run, falls on walk and rest, and slows the character a little (at most 15 %).
- NPC squads walk in towns instead of running. The NPC hunger parts are off (code defaults `npc_hunger`, `npc_feed`,
  `slave_hunger`, `npc_starve` = false): vanilla hunger and the town stores own NPC food.
- Optional and off by default (`till = false`, `restock = false`): trader cash by town wealth and the vanilla restock pace. Trader cash belongs to the vanilla
  income (shoppingecon, FixShoppingWages), Tempo cash stays off (T-010 18).

## How it works
- Player: fatigue 0..1 per character; run builds (faster with weight and wounds), jog is near neutral, walk and rest relieve. Effect:
  `CharStats` `moveSpeed` times `1 - slow_max * smooth_step(fatigue above threshold)`, hard cap `slow_max <= 0.15`. Fatigue spends vanilla hunger
  (`MedicalSystem.hunger`); direction by `hunger_dir` (calibrated), nothing spent below `hunger_floor`. Time is game time (`getTimeStamp_inGameHours`).
- NPC: `Platoon.speedOverride` (RW, MoveSpeed): town -> WALK, outside the vanilla speed; combat, wounded and player squads are not touched.
  Data from `KMM_Gov.snapshot` (no snapshot, the NPC part skips the tick).
- CASH (R3, off): trader cash goes to a target by town wealth (population, unrest, food, siege, goods, faction prosperity).
  SHELVES (U4, off): shifts the vanilla restock label of town traders.

## State and switches
- Session state; calibration keys in params.tempo (23.11: `run_rate` 0.06/h, `rest_rate` -0.25/h, `grouped_moving`, `hunger_scale_obs`).
- Switch `runtime_off` entry `tempo`. Every function disables itself on error (reason in logs/tempo.log).

## Known defects and their root cause
- Fatigue was 1.00 every day (calibrated on a Kenshi day that is shorter than assumed) and the hunger drain never fired: fixed in d6999f6 (T-001 B).
- `HUNGER day N` line was written with the part off: fixed (T-001 C).
- Throttled by Gov (`tempo: throttle` 13 times in the 22.11 session): timer noise, fixed in d6999f6.

## Signs in save/log
- tempo.log `day N: max_fatigue=.. min_speed_mult=.. run_h=.. rest_h=.. npc_set=..`; `HUNGER day N: visited= drained= ...` with drained > 0;
  slow_share < 1.00 expected after 23.11 install.

## Duplicates
- Vanilla hunger and the shoppingecon / vanilla restock run the same economy loop; Tempo only nudges them. Hunger of NPC is vanilla; Tempo drains, does not
  eat.
- T-010 (4): hunger from running of the player's squad has one owner, the Metabolic Traversal plugin (vanilla below it): `params.tempo.hunger_extra` is 0, Tempo
  keeps fatigue and the slowdown. A value above 0 brings the old own drain back.