# State (the only status file)

Meitou v0.38.0 is pinned (`state/meitou_bin/v0.38.0`, upgraded from `v0.36.0` after all 19 Steam Workshop code-mod ports bumped to `>=0.37.0`);
`KMM_Meitou.dll` builds cleanly against `v0.38.0` (`238592 B`, includes 4th `contraband` black-market category in `EconomyFeature`),
`rules/engine_register.json` tracks `809 rows for Meitou v0.38.0, errors 0`, `655` active mods (`SquadAutonomy` removed; 7 new mods added:
`Brutality`, `ModSettings`, `CutEfficiencyReworkMeitou`, `MeitouWeaponDodgeGuard`, `SanitationCrew`, `RaidCommander`, `Worthwhile Hashish Smuggling`;
`realistic finances.mod` skipped due to economy/character overlap). `KMM_TexFix v3` repaired `681` DDS (`8978.9 -> 1698.0 MB`, saved `7280.9 MB`).
`rotateItems: true` enabled. Local tag `v2.1` on `4c8e4b2`; nothing is pushed (waits on owner's word).

## Runs on v0.36.0 (state/meitou_runs; `python -I -X utf8 tools/meitou/run_report.py <run>`)
| run | what | read |
|---|---|---|
| 20261219_114935_five36 | new Castaway, shipped config, 120 h, saved `kmm_test_five` | exit 0, 0 faults, 27 first calls ok; `ApplyTownVersion 1`, `town_taken 1`, `Say 15` |
| 20261219_155415_org_test3 | load `kmm_test_five`, `PARTS=violence`, 1 h | exit 0, 0 faults; `Harvest Organs` offered & chosen by Horus (Astartes Elite) |
| 20261219_160938_ten36 | load `kmm_test_five`, `testcfg_b`, actions, 120 h, saved `kmm_test_ten36` | exit 0, 0 faults, 27 first calls ok; platoons `429 -> 450`; `town_taken 3`, `Say 80` |
| 20261219_175352_v21_hub_check | new `Astartes Wanderer`, `work`, `violence`, 4 h, saved `kmm_test_v21` | exit 0, 0 faults, 0 data/DDS errors; `OrganHarvesting`/`Left Leg`/`Execute`/`Disarm` ok |
| 20261219_181102_v21_regions_v5 | `GPU=1`, 7 regions, `g_balanced_v5.json`, `KMM_TexFix v2` | exit 0, 0 faults, 0 `vram guard`; 71.3–77.0% VRAM (hub `2402 MB` / 350 chars), `ranges x1.00` |
| 20261219_181409_v21_bench_v5 | play bench 1920x1080 `TAA 0.72` (`kmm_test_v21`, `g_balanced_v5.json`) | exit 0, 0 guard hits; settle 85, idle 91, orbit 83, zoom 53, pan 91, travel 73 fps; VRAM 1705–1856 MB |
| 20261219_184336_v21_tinfist_work | `GPU=1`, Spring Tinfist screenshot + `WorkForCats` check | exit 0, 0 faults; `tinfist_spring.png` clean Skeleton Terminator render; `dxseba.workforcats` ok |
| 20261219_184651_v21_tails_sim | `Astartes Wanderer`, `testcfg_b`, `truce`, 44 h (`QUIT=600`) | 0 faults/errors; `SpawnPlatoon veterans 323 of Admag size=3`, `truce pact` faction 23 (`1500` cats) |
| 20261219_201045_v21_final_smoke | new `Astartes Wanderer`, shipped config, 72 h, saved `kmm_test_v21_3d` | exit 0, 0 faults, 22/22 first calls, 0 bad log lines; `traffic 131`, `fight 2377`, `racket 14`, `Say 9` |
| 20261219_202746_v21_final_reload | load `kmm_test_v21_3d`, `GPU=1`, 4 regions (`vram_4gb.json`) | exit 0, 0 errors, 0 `vram guard`, 0 red banners; Hub 73.4%, Shark 74.9%, Mongrel 78.0%, Ashlands 82.0% |
| 20261219_221454_v21_v38_smoke | `Meitou v0.38.0`, `Astartes Wanderer`, 1 h, 655 mods (27 C# mods) | exit 0, 43 s, 0 faults; all 19 ports + 6 new C# mods + `KMM_Meitou` + `Worthwhile Hashish` loaded cleanly |

## Features: what was seen acting (numbers in docs/modules/meitou/<feature>.md)
| feature | seen acting | not seen |
|---|---|---|
| director | patrols, caravans, scouts, campaigns (`RequestCampaign 4`), `town_taken 3` (and 1 on shipped config) | - |
| siege | `ApplyTownVersion 1` (`five36`), `SpawnPlatoon veterans 323 of Admag size=3` (`v21_tails_sim`) | - |
| survival, hunters | flight and shelter; hunts and contracts (shipped config too) | - |
| nemesis | births, bands, returns, `Defect 2`, `SpawnPlatoon 2` (shipped config `five36`) | a rival who beat the player |
| racket | rounds, refusals, goods payments, raids asked (shipped config too) | a payment in cats |
| rivals | expeditions out/back/home, `relic_carry 1` (`ten36`), `Defect 1` (`v21_final_smoke`) | - |
| rumors | 15 lines in `five36` (shipped), 9 in `v21_final_smoke`, 80 in `ten36` | - |
| economy | NPC trades, marked prices, shortages, campaign/tribute drains, player sell `3706` cats | - |
| fates | world states claimed, `rolls`, `killed 1` via actions (full chain seen on v0.35.0) | the same on shipped days |
| diplomacy | treaties opened/queued, `accept 1`, `counter 1`, `truce pact` paid (`1500` cats, d1–15) | a campaign blocked mid-march by truce |
| surgery | Disarm, Execute, Left Leg, `Harvest Organs` for self-healing Astartes (`org_test3`, `ten36`, `v21_hub_check`) | NPC maim acted (only skipped) |

## Open notes
- `ChangedRecordType`: 0 offline across all active mods (`QueenBirth.mod` `11-QueenBirthStart.mod`, backup in `backup/third_party/QueenBirth.mod`).
- `WorkForCats.ini` wages 6/60 kept locally (`backup/third_party`); `tools/meitou/upgrade_check.py` verifies pinned Meitou version, port compatibility, register, `ChangedRecordType`, `KMM_TexFix` and `meitou.user.json` in one pass.

## Next
1. Playtest on `Meitou v0.38.0` via `play_meitou.bat`; optionally evaluate scouted Meitou code mods (`Brutality`, `CutEfficiencyRework`, `SmartWorkforce`, `Mod Settings`, `Sanitation Crew`) and `EconomyFeature` black-market `Town Heat`.
2. Push `main` and tags (`v2.0`, `v2.1`) to `origin` only on the owner's explicit word.
