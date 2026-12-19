# State (the only status file)

Meitou v0.36.0 is pinned (state/meitou_bin/v0.36.0; older v0.33.0 and v0.35.0 removed); the code mod KMM_Meitou builds against it and has run
cleanly for 10 game days (new game -> save -> load -> +120 h). The mod set is settled (decision 0020): rules/engine_register.json, 805 rows, check
OK (0 errors). `build/meitou_mods.cfg` loads 658 mods including `KMM_TexFix.mod` (351 broken uncompressed/mipmapless DDS repaired, 4944 -> 794 MB)
right before `KMM_Meitou.mod`. Active settings for GTX 1650 (1720x1080) use `logs/gfx_tune/g_balanced_v3.json` (not benchmarked yet).
Nothing is pushed; publication waits on the owner's word.

## Runs on v0.36.0 (state/meitou_runs; `python -I -X utf8 tools/meitou/run_report.py <run>`)
| run | what | read |
|---|---|---|
| 20261219_114935_five36 | new Castaway game, shipped config, 120 h, saved as kmm_test_five | exit 0, 0 faults, 27 first calls ok, 2527 s; `ApplyTownVersion 1`, `town_taken 1` |
| 20261219_155415_org_test3 | load kmm_test_five, `PARTS=violence`, 1 h | exit 0, 0 faults; `Harvest Organs` offered & chosen by Horus (Astartes Elite) |
| 20261219_160543_gfx_b2_beauty_75 | play bench `settle,idle,orbit,zoom,pan,travel` 1720x1080, KMM_TexFix active | exit 0, 0 guard hits, 0 DDS errors; idle 85, orbit 81, zoom 63, pan 97, travel 96 fps; VRAM peak 2507 / end 2082 MB |
| 20261219_160938_ten36 | load kmm_test_five, testcfg_b, actions, 120 h, AFTER=veterans, saved as kmm_test_ten36 | exit 0, 0 faults, 27 first calls ok, 2106 s; platoons steady 429 -> 450; `town_taken 3`, `Say 80` |

Earlier v0.35.0 baseline runs (safe point `meitou-safe-2`): `20261219_001022_v35_A`, `20261219_001440_v35_B`, `20261219_004056_ten_days`, `20261219_011636_act7`, `20261219_045445_ports1`, `20261219_052821_batch2`, `20261219_055402_truce2`.

## Features: what was seen on v0.36.0 (numbers in docs/modules/meitou/<feature>.md)
| feature | seen acting | not seen |
|---|---|---|
| director | patrols, caravans, scouts, campaigns (`RequestCampaign 4`), `town_taken 3` (and 1 on shipped config) | - |
| siege | `ApplyTownVersion 1` on shipped config (`five36`), veteran state logged (`Black Desert City`) | veteran squad itself in the bar (`after.txt`: `veterans: []`) |
| survival, hunters | flight and shelter; hunts and contracts (shipped config too) | - |
| nemesis | births, bands, returns, `Defect 2`, `SpawnPlatoon 2` (shipped config `five36`) | a rival who beat the player |
| racket | rounds, refusals, goods payments, raids asked (shipped config too) | a payment in cats |
| rivals | expeditions out/back/home, `relic_carry 1` (`ten36`) | - |
| rumors | 15 lines in `five36` (shipped config), 80 in `ten36` | - |
| economy | NPC trades, marked prices, campaign/tribute drains (`five36`, `ten36`), player sell `3706` cats | - |
| fates | world states claimed, `rolls`, `killed 1` via actions (full chain seen on v0.35.0) | the same on shipped days |
| diplomacy | treaties opened and queued (Esata, Phoenix), `accept 1`, `counter 1`, `outcomes 2` | a campaign held back by a truce |
| surgery | Disarm, Execute, Left Leg, `Harvest Organs` for self-healing harvester Horus (`org_test3`, `ten36`) | NPC maim acted (only skipped) |

## Open notes
- `ChangedRecordType 1` fixed locally in `QueenBirth.mod` (`11-test.mod` -> `11-QueenBirthStart.mod`, backup in `backup/third_party/QueenBirth.mod`); offline scan of 662 `.mod` files reports 0 type changes. Restore backup or re-accept `sid_lock` before the next full data build (the rename shifts sequential sids downstream).
- New playable start `Astartes Wanderer` (lone Astartes Elite, stats 1, naked, 1000 cats, The Hub, fixed sids `790101..790104`) built and installed in `KMM_Fix.mod` alongside `Castaway`.
- Multi-region probe script added at `tools/meitou/region_probe.py` (7 regions, `world --near` counts + optional `PROBE_SHOTS=1` screenshots; not run yet).
- `drive_actions.py` part `work`: hit `JSONDecodeError` on a large building list JSON in `ten36`; paid job wages still unverified.
- `Compressed Textures Project.mod` (1.28 GB) remains active; review with the owner alongside other heavy/legacy mods before the next full data build.
- `tools/conductor/` still contains retired original-engine files alongside generators used by `tools/build/kmm_build.py`.
- Local edit kept: WorkForCats.ini wages 6/60 (backup/third_party).

## Next (release v2.0)
1. Final check of Meitou upstream release, create local tag `v2.0`, verify `play_meitou.bat`.
2. Prepare one clean commit on top of `origin/main` (no traces of tooling); push only on the owner's word.
3. Follow-ups after v2.0: separate live runtime generators from retired `tools/conductor/`, fix `drive_actions.py` `work` JSON read, check `veterans` bar spawn cause, and review `Compressed Textures Project.mod`.
