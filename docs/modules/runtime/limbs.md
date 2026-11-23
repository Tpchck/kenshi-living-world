---
name: Limbs
kind: runtime
pillar: infra
status: on
switch: "rules/features.json runtime_off \"limbs\""
files:
  - "build/KMM_Conductor/scripts/init/KMM_Limbs.lua"

depends_on: ["KMM_Gov"]
last_verified: 2026-11-23
---
# Limbs

## Purpose
- A character with two prosthetic legs can wear boots (playtest 17.11).

## How it works
- Vanilla switches off the boot section (`InventorySection` of slot `ATTACH_BOOTS`, 9) when both legs are replaced; the rule is in engine code.
- Every `tick_gap` 1.5 s for each player character with both legs present (own or prosthetic, `LimbState` 0 or 2, at least one prosthetic)
  and a race that wears shoes (`RaceData.noShoes` false), a disabled boot section gets `InventorySection:setEnabled(true)`.
  A stump or crushed leg keeps the vanilla ban. NPC are not touched.

## State and switches
- Counters in `M.stats`. Switch `runtime_off` entry `limbs`; `cfg.enabled`. A failing character is skipped until restart; all failing -> Gov registry pause.

## Known defects and their root cause
- Throttle line `limbs: throttle` twice in the 22.11 session: Gov timer noise, fixed in d6999f6.

## Signs in save/log
- debug.log `[KMM_Limbs] boots slot unlocked: <name> (total N)` (not more than once per `log_gap` 60 s per character).

## Duplicates
- None. RACE "no shoes" is left to data.
