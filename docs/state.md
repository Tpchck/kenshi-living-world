# State (the only status file)

Meitou v0.36.0 is pinned (state/meitou_bin/v0.36.0; older v0.33.0 and v0.35.0 removed); local annotated tag `v2.0` is on `cbba6f7`, with
post-v2.0 GTX 1650 visual/VRAM/FPS lock-in on top: `650` active mods (`8` redundant/broken mods trimmed ~2.87 GB, incl. `Better Night Sky and
Planet Textures.mod` `-138.6 MB` permanent VRAM), `rules/engine_register.json` `803 rows, errors 0`, `KMM_TexFix v2` (`459` DDS repaired,
`5101.5 -> 823.3 MB`, saved `4278.2 MB`, preserved by `kmm_build.py` on install), legacy `rollback.bat`/`safe_mode.bat` removed, active preset
`logs/gfx_tune/g_balanced_v5.json` (`TAA 0.72`, FG on, `meitouMainMenu: true`). Nothing is pushed; publication waits on the owner's word.

## Runs on v0.36.0 (state/meitou_runs; `python -I -X utf8 tools/meitou/run_report.py <run>`)
| run | what | read |
|---|---|---|
| 20261219_114935_five36 | new Castaway game, shipped config, 120 h, saved as kmm_test_five | exit 0, 0 faults, 27 first calls ok, 2527 s; `ApplyTownVersion 1`, `town_taken 1`, `Say 15` |
| 20261219_155415_org_test3 | load kmm_test_five, `PARTS=violence`, 1 h | exit 0, 0 faults; `Harvest Organs` offered & chosen by Horus (Astartes Elite) |
| 20261219_160543_gfx_b2_beauty_75 | play bench 1720x1080, KMM_TexFix v1, `b2_beauty_75` | exit 0, 0 guard hits; idle 85, orbit 81, zoom 63, pan 97, travel 96 fps; VRAM peak 2507 MB |
| 20261219_160938_ten36 | load kmm_test_five, testcfg_b, actions, 120 h, AFTER=veterans, saved as kmm_test_ten36 | exit 0, 0 faults, 27 first calls ok, 2106 s; platoons steady 429 -> 450; `town_taken 3`, `Say 80` |
| 20261219_175352_v21_hub_check | new `Astartes Wanderer`, `work`, `violence`, 4 h, saved as `kmm_test_v21` | exit 0, 0 faults, 0 data/DDS errors; `OrganHarvesting`/`Left Leg`/`Execute`/`Disarm` ok |
| 20261219_181102_v21_regions_v5 | `GPU=1`, 7 regions, `g_balanced_v5.json`, `KMM_TexFix v2` | exit 0, 0 faults, 0 `vram guard`; 71.3–77.0% VRAM (hub 2402 MB / 350 chars), `ranges x1.00` |
| 20261219_181409_v21_bench_v5 | play bench 1920x1080 `TAA 0.72` (`kmm_test_v21`, `g_balanced_v5.json`) | exit 0, 0 guard hits; settle 85, idle 91, orbit 83, zoom 53, pan 91, travel 73 fps; VRAM 1705–1856 MB |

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
| surgery | Disarm, Execute, Left Leg, `Harvest Organs` for self-healing Astartes (`org_test3`, `ten36`, `v21_hub_check`) | NPC maim acted (only skipped) |

## Open notes
- Trimmed 8 mods (~2.87 GB): `rules/meitou.json` drop (`Compressed Textures Project`, `KPM_LEM`, `KPM_Performance_Particles`, `Kenshi Community Loading Screens`, `Better Night Sky and Planet Textures`) and `rules/excluded_mods.json` (`Tribal Hiver Face Paint`, `RadiantFacesHN`, `DarkHiveBirthing`); `GotGear_V1.mod` kept (locked RELIC `Riot Armour`).
- `ChangedRecordType 1` fixed locally in `QueenBirth.mod` (`11-test.mod` -> `11-QueenBirthStart.mod`, backup in `backup/third_party/QueenBirth.mod`); 0 type changes offline across 655 mods and live logs.
- `Astartes Wanderer` (lone Astartes Elite, stats 1, naked, 1000 cats, The Hub, `790104-KMM_Fix.mod`) verified live in `v21_hub_check`.
- `WorkForCats.ini` wages 6/60 kept locally (`backup/third_party`); `tools/conductor/` still mixes retired files and live `kmm_build.py` generators.
- In `v21_regions_v5`, Shark and Mongrel briefly flashed the HUD low-VRAM banner during instant cross-map `tp` before settling at 71.3% and 76.3% (`0` `vram guard` lines in `log.txt`, `ranges x1.00`).

## Next (post-v2.1)
1. Remaining gameplay tails: verify `veterans` bar spawn cause, paid `work` on an NPC workbench, racket cash payment, and Tinfist relic armour render.
2. Separate live generators from retired `tools/conductor/`; then Point 4 packaging (hardware profiles, first-run script, README) and push to `origin` on the owner's word.
