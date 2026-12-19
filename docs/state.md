# State (the only status file)

Safe point `meitou-safe-2` (19.12, local tag). Meitou v0.35.0 is pinned (state/meitou_bin, the source checkout on the same tag); the build runs on
Meitou only (decision 0019). Installed 2026-12-19: 668 mods in Kenshi's mods.cfg, verify_all OK, 0 errors; Meitou gets 670 by rules/meitou.json
(20 dropped with reasons, the 19 ports, Execution and Disarm added); the code mod is copied in by run.sh.
Nothing is pushed; publication after the stable build. Back to it: `git checkout meitou-safe-2`, then skill build-install.

## Runs (the first four are of the safe point; state/meitou_runs; `python -I -X utf8 tools/meitou/run_report.py <run>` prints one on a page)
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
1. Stable version: a 10-day run with a reload (kmm_test_ten can be loaded), with the action run before it: it also looks for the pay of a job, the
   veterans in the bar of a besieged town and a campaign waiting on a truce.
2. run.sh gets a switch for a run with graphics (now always `--no-gpu`), then graphics for this machine (90-100 fps p95 over 240 s).
3. One review, play_meitou.bat, changelog, tag v2.0, one clean commit to the owner's repo (the push on the owner's word).
