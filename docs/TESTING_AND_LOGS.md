# Testing and reading a run

All Python commands run from the repository root as `python -I -X utf8 <script>`. The proof of a feature is a headless run of the game; the
offline tests prove only the data and the tools.

## Offline
| What | Command | Notes |
|---|---|---|
| Everything before an install | `tools/verify_all.py` | environment, installed manifest, the test pool (`TEST_GLOBS` in the file), zone and module checks, the mod order, a no-write build and a negative test that must stop it. Last line `OK`, `OK, warnings: N` or `FAIL (N)`; a failed test leaves logs/verify_fail_<test>.log |
| Tests that name the files you changed | `tools/affected_tests.py --run` | `--base REF` compares with a commit, `-j N` sets parallelism |
| One test | the test file itself | tools/test/, tools/streams/test_*.py |
| The code mod compiles | `tools/meitou/build_mod.py` | against the pinned release in state/meitou_bin |

Rules for tests: a test writes only to a temporary folder, never into rules/ or build/; an assert checks a real effect, never `... or True`;
a stream change is run once on the real merged data, not only compiled.

## In the game
`HOURS=48 SAVE=kmm_test_x QUIT=1800 tools/meitou/run.sh <name>` starts a new Wasteland Drifter game without graphics, runs n game hours as fast as the
machine can, saves and quits; `LOAD=kmm_test_x` starts from such a save. All switches are in the head of the script. One run at a time, never
while another game runs.

| File of a run (state/meitou_runs/<stamp>_<name>/) | Content |
|---|---|
| mods.cfg, mods.txt | the load order of this run |
| kmm_meitou.log | the code mod: first calls, `acted <lever>` lines, one counters line per feature per game day |
| stdout.txt, stderr.txt | the engine's own output |

`tools/meitou/run_report.py [run folder]` prints a run on one page. A run passes with exit 0, no faults, every first call ok and the acted
lines of the feature; the fact itself is then looked up in the engine's log or the save (concept rule 5). A result under `TESTCFG` (short
cadences) proves the chain, not the pace.

Saves: `tools/kmod.py`, `tools/save_report.py` and `tools/save_diff.py` read squads, relations, bounties and worn items.
