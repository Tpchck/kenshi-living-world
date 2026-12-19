# State (the only status file)

Meitou v0.36.0 is pinned (state/meitou_bin, the source checkout on the same tag); the code mod builds against it; NOT RUN on it yet, all runs below are
of v0.35.0. The newest release is always taken first, no way back is kept (0019 point 4). Last safe point `meitou-safe-2` (19.12, local tag, v0.35.0).
The mod set is settled as of 19.12 (decision 0020): rules/engine_register.json, 804 rows, check OK. Meitou gets 666 mods (build/meitou_mods.cfg).
Written, not built: 14 mods leave the load order (rules/excluded_mods.json: ten start-only mods, four Gastronome patches), Bo no longer an heir of the
Anti-Slavers, posters for freeing slaves paid by slave owners. Until the next data build `mods_cfg.py check` and verify_all report the missing
dependencies of the old KMM_* files: expected, the build writes them anew. Installed in Kenshi 2026-12-19: 668 mods, with the veterans' fix 87fd18d (not run).
Nothing is pushed; publication after the stable build.

## Runs (all on v0.35.0; the first four are of the safe point; state/meitou_runs; `python -I -X utf8 tools/meitou/run_report.py <run>` prints one on a page)
| run | what | read |
|---|---|---|
| 20261219_001022_v35_A | new Castaway game, 48 game hours, shipped config, saved | exit 0, 0 faults, 15 first calls ok |
| 20261219_001440_v35_B | loads that save, 24 hours, short test cadences | exit 0, 0 faults |
| 20261219_004056_ten_days | new game, 240 hours, short cadences, saved as kmm_test_ten | exit 0, 0 faults, 1950 s |
| 20261219_011636_act7 | the player's actions by tools/meitou/drive_actions.py, 48 hours, short fate days | exit 0, 0 faults, 28 first calls ok, 946 s |
| 20261219_045445_ports1 | the 19 ports, the actions, 48 hours, short cadences | exit 0, 0 faults, 1172 s |
| 20261219_052821_batch2 | new game, shipped config, the actions, 48 hours, saved as kmm_test_batch | exit 0, 0 faults, 1357 s |
| 20261219_055402_truce2 | the truce after its fix, 12 hours, shipped config | exit 0, 0 faults, 569 s |

The squad of a test game starves by day 3 if nothing feeds it: the action run does (DRIVE, part `stay`).

## Features: what was seen on v0.35.0 (the numbers are in the status line of docs/modules/meitou/<feature>.md)
| feature | seen acting | not seen |
|---|---|---|
| director | patrols, caravans, scouts, own campaigns | - |
| siege | verdicts, sacks, the state of veterans in the bar of Admag | a town changing hands (seen on v0.33.0 only); the veterans themselves |
| survival, hunters | flight and shelter; hunts and contracts (shipped config too) | - |
| nemesis | births, bands, returns with escorts, a rise in rank, a death (shipped config too) | a rival who beat the player |
| racket | rounds, refusals, payment in goods, raids asked (shipped config too) | a payment in cats |
| rivals | expeditions, a relic brought home and worn by its leader, a recruit race won | - |
| rumors | 82 lines in ten days; 8 in 48 h of the shipped config | - |
| economy | NPC trades, marked prices, shortages, drains, dearer goods after the player's purchase | - |
| fates | chief killed -> headless -> joined, two world states set | the same on the shipped days |
| diplomacy | treaties accepted and refused by strength, a paid truce begins | a campaign or a toll held back by it |
| surgery | amputation, butchery; the mods Disarm and Execution act | an organ taken (the test man is a self-healing Astartes: not offered to him) |

## Open problems
- A paid job: hired at a farm of Blister Hill, the pay not seen (the town is hostile to the test man and jailed him); the script now tries Heng first.
- An NPC who speaks to our man pauses the game: a script that plays actions must close the talk (drive_actions.py `unstuck`).
- Local edit kept: WorkForCats.ini wages 6/60 (backup/third_party). `git stash` 0 and 1 are old, 1 was read for ideas.

## Next (batches: checks and one run at the end of a batch)
1. Data build and install with the full check (skill build-install): the first one after the register; then `register.py write` and commit the manifests.
2. The first run on v0.36.0: a new game, the action run, about 5 days, save, load, on to 10 days. It also looks for the pay of a job, the veterans in the
   bar of a besieged town and a campaign waiting on a truce. Then the older folders of state/meitou_bin go.
3. Test runs get a data folder of their own (`MEITOU_DATA_DIR`), so that the player's settings and `continueSave` stay untouched.
4. Graphics for this machine: run.sh has the switch and BENCH (90-100 fps p95 over 240 s).
5. One review, play_meitou.bat, changelog, tag v2.0, one clean commit to the owner's repo (the push on the owner's word).
