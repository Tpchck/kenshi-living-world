# KMM_Tempo

Fatigue from running (the player) and walk/jog of NPC squads. One script: `scripts/init/kmm_tempo.lua`, config at the top of the file (`CFG`).

API fields (BindingsReference): written are `CharStats.moveSpeed` (RW), `Platoon.speedOverride` (RW, MoveSpeed), `MedicalSystem.hunger` (RW, off by default). Read are `Character:getMovementSpeed/getMovementSpeedOrders`, `Inventory:getTotalWeight`, `MedicalSystem:getMovementSpeedInjuryMultiplier`.
`travelSpeedLoaded/Unloaded` belong to CampaignInstance, not Platoon, and are not used.

## Pace x1-x5
- Fatigue is integrated over game hours (`getTotalDays()*24`, step capped at 2 h, dt = 0 on pause): at any game speed the same path gives the same fatigue.
- Real time (`os.clock`) sets only the polling rate (player 1 s, NPC 2 s, up to 16 squads per beat) and the start delay; it does not affect the effects.
- The NPC mode is a state (town: walk, road: jog, fight: vanilla), not an accumulation, so it does not depend on game speed.

## Self-disable
Each function (`player_fatigue`, `player_slow`, `player_hunger`, `npc_pace`) turns off at the first error or if the written value is not read back; the reason is in `logs/tempo.log` and `debug.log`.

Test: `python -I -X utf8 build/KMM_Tempo/_dev/test_tempo.py`. Build: `python -I -X utf8 tools/build/kmm_build.py --write tempo`.
