# Testing and reading a session

All commands run from the repository root as `python -I -X utf8 <script>`. None of them launches the game; the game folders are only read.

## Tests

| What | Command | Notes |
|---|---|---|
| Everything before an install | `tools/verify_all.py` | Checks the environment against your own recorded hashes (`--init-env` records them once), runs the tests of a fixed list of globs (`TEST_GLOBS` in `tools/verify_all.py`: `build/*/_dev/test_*.py`, `build/KMM_Rumors/tools/test_rumors_world.py`, `tools/cpp/kmm_native/test_adapter.py` and `test_salvage.py`, `tools/conductor/test_*.py`, `tools/test/test_*.py`, and nine named files of `tools/streams/`: `test_synergy`, `test_build_menu`, `test_culture`, `test_rename_auto`, `test_ws_scope`, `test_races`, `test_living`, `test_economy`, `test_elite_trophy`) in parallel (each from its own folder, logs redirected into a temporary folder; growth of the live `logs/` is a failure), Lua lint, the mod order and module checks, a no-write build, a negative test that must stop the build, and a four-day save replay. Last line: `OK`, `OK, warnings: N` or `FAIL (N)`; exit code 0 only at OK. Outside the gate: `tools/streams/test_start_content.py` (run it by hand; `affected_tests.py` does find it); the save replay runs as its own step. Takes seconds to a few minutes. |
| Tests that name the files you changed | `tools/affected_tests.py --run` | Finds every test that names a changed file by base name or lives in the `_dev` folder of a changed module (other modules' tests too). It scans only `tools/test/*.py`, `tools/streams/test_*.py` and `build/*/_dev/test_*.py`: tests elsewhere (`tools/conductor/`, `tools/cpp/kmm_native/`, `build/KMM_Rumors/tools/`) are not found by it. `--base REF` compares with a commit (use `HEAD~1` once your change is committed), `-j N` sets parallelism. Prints failures and a total. Run it once before you hand a change over. |
| One test | `tools/test/log_sandbox.py <test.py>` for tests that touch logs, else `<test.py>` directly | Test locations: `tools/test/`, `tools/streams/test_*.py` (data streams), `build/KMM_*/_dev/test_*.py` (module tests), `tools/cpp/kmm_native/test_*.py`, `tools/conductor/`. |
| Lua style and engine-call audit | `tools/build/lua_lint.py`, `tools/api_audit.py` | Run on every `.lua` edit. The linter forbids top-level `io.open`/`os.*` outside the allowed places and unguarded handlers. |
| A data stream on the real merged data | the stream's own test (`tools/streams/test_<name>.py`, with `--full` where offered) | A stream change must run once on real data, not only compile. |
| Save replay | `tools/test/save_replay.py --days N` | Replays the Lua modules over a real save on engine stubs. |

Rules for tests: a test writes only to a temporary folder, never into `rules/` or `build/` (a test run can rewrite `rules/synergy_sids.json`: after a run, check `git status` and revert that file unless the installed build carries the new sids, see "Open problems" in [docs/state.md](state.md)); an assert checks a real effect, never `... or True`; a test stub gets every new engine method you call, or the call sits in `pcall`; a handler that moved to a worker-thread queue needs its test to call the drain.

## Reading a session

After playing, run `tools/session_report.py` (prints and writes `logs/session_last.txt`). It reads read-only the logs and the newest save, and reports for every game launch since the last report: its time window, health (logs, crashes, modules switched off), the Probe self-check (fail or absent calls, summary, comparison with the previous session), and the signs of each mechanic. Useful options: `--since "YYYY-MM-DD HH:MM"` (launches from that time), `--since install` (every launch after the last install), `--no-offsets` (do not record log sizes, to parse the same session again).

Markers in the report:

| Marker | Meaning |
|---|---|
| `[+]` | confirmed: the sign was found |
| `[!]` | broken: an explicit failure line in a log |
| `[0]` | lines exist, but the value is zero everywhere |
| `[ ]` | no lines found |
| `≈` (approx. sign) | a log without time stamps was counted whole (printed next to the count) |

Burst lines (5 or more identical lines per second, typical of offline tests) are not counted. Log sizes at the last report are kept in `logs/session_offsets.json` so untimed logs are cut at the previous report.

Files you will meet (all under the repository's `logs/`, git-ignored, plus the game's own logs):

| File | Written by | Content |
|---|---|---|
| `logs/debug.log` | the Lua runtime | module lines, `load gate` and epoch lines, throttle and summary lines of KMM_Gov, `acted <lever>` signs |
| `logs/probe.log` | KMM_Probe | `PROBE <name> ok/fail/absent/off ...` and one summary line per pass |
| `logs/chronicle*` | Rumors and the model | the world's event chronicle (untimed) |
| `logs/crash_keep/`, `logs/exit_keep/` | the native plugin | copies of the game logs at a caught crash and at exit |
| `kenshi.log`, `kenshi_info.log`, `KenshiLua.log` | the game and KenshiLua | engine messages, record warnings, Lua errors |
| `logs/session_last.txt` | session_report | the last report |

A save can also be read directly: `tools/save_report.py` (NPC clothing of a fresh save), `tools/save_diff.py` and the reader in `tools/kmod.py` show squads, relations, bounties and worn items. Proof of a mechanic belongs in the save or in a vanilla log, not only in our own log line (concept rule 5). A decision line without an `acted <lever>` line means its exit did not fire (ADR 0017).
