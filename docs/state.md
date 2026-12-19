# State (the only status file)

Meitou v0.36.0 is pinned (state/meitou_bin/v0.36.0; older v0.33.0 and v0.35.0 removed); local annotated tag `v2.0` is prepared on top of the
clean 651-mod build (`rules/engine_register.json`: 803 rows, errors 0; `profiles 46/46 ok`; 87 build tests + 20 affected tests passing;
`ChangedRecordType`: 0 offline across 655 mods). Seven redundant/broken mods (~2.75 GB) were trimmed, `KMM_TexFix.mod` (351 DDS repaired,
4944 -> 794 MB, saved 4150 MB) sits right before `KMM_Meitou.mod`, `QueenBirth.mod` is fixed (`11-QueenBirthStart.mod`), and active GTX 1650
settings use `logs/gfx_tune/g_balanced_v3.json`. Nothing is pushed; publication waits on the owner's word.

## Runs on v0.36.0 (state/meitou_runs; `python -I -X utf8 tools/meitou/run_report.py <run>`)
| run | what | read |
|---|---|---|
| 20261219_114935_five36 | new Castaway game, shipped config, 120 h, saved as kmm_test_five | exit 0, 0 faults, 27 first calls ok, 2527 s; `ApplyTownVersion 1`, `town_taken 1`, `Say 15` |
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
- Trimmed 7 mods (~2.75 GB): `rules/meitou.json` drop (`Compressed Textures Project`, `KPM_LEM`, `KPM_Performance_Particles`, `Kenshi Community Loading Screens`) and `rules/excluded_mods.json` (`Tribal Hiver Face Paint`, `RadiantFacesHN`, `DarkHiveBirthing`); `GotGear_V1.mod` kept (provides locked RELIC `Riot Armour (Lower/Upper)`).
- `ChangedRecordType 1` fixed locally in `QueenBirth.mod` (`11-test.mod` -> `11-QueenBirthStart.mod`, backup in `backup/third_party/QueenBirth.mod`); 0 type changes offline across 655 mods.
- `Astartes Wanderer` (lone Astartes Elite, stats 1, naked, 1000 cats, The Hub, `790104-KMM_Fix.mod`) built and installed alongside `Castaway`.
- `kmm_build.install_built` removes `KMM_TexFix` from `Kenshi\mods` because it is not in `rules/load_order.json`; always run `tex_fix.py --install` after `kmm_build --install`.
- Local edit kept: `WorkForCats.ini` wages 6/60 (`backup/third_party`).
- `tools/conductor/` still holds retired original-engine files alongside live generators imported by `tools/build/kmm_build.py`.

## Next (post-v2.0)
1. Live check on the trimmed 651-mod set: `NEW_START="Astartes Wanderer"` (`work`, `violence`), `tools/meitou/region_probe.py` across 7 regions with `GPU=1 PROBE_SHOTS=1`, and visual review of `logs/gfx_tune/g_balanced_v3.json`.
2. Keep `KMM_TexFix` during `kmm_build.install_built`, verify `veterans` bar spawn cause, and separate live generators from retired `tools/conductor/`.
3. Push `v2.0` and `main` to `origin` only on the owner's explicit word.
