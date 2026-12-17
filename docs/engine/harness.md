# Harness: the session's own test game

KenshiHarness (MeitouClient tools/KenshiHarness, GPL-3.0; docs/engine/meitou.md) is an RE_Kenshi plugin (KenshiLib 0.5.0)
with a pipe client `kh.exe`. It starts Kenshi 1.0.65 hidden and muted, presses the launcher's OK, loads a save and answers
commands from the game's own thread. Our build ships it as `KMM_Harness` (built by tools/harness/build.ps1 from a clone in
state/harness_src, installed with the other KMM_* folders, listed in mods.cfg by the generator).

## Use
Every call goes through `python -I -X utf8 tools/harness/kh.py ...` (the guard refuses kh.exe around it):
- `start [save]`: refuses while any Kenshi runs or Steam is off; copies the save to `kmm_test_<save>` and loads the copy.
- `stop`: ends the game; if mods.cfg changed during the run the generator rewrites it.
- `status`: which game runs and the age of the test run (a run older than an hour is stopped by the next call).
- Any other kh command: `state --json [--near=R]`, `goals <char>`, `plans <char>`, `track <char>...` / `track dump`,
  `containers`, `shot <png>`, `ui [filter]`, `click`, `key`, `type`, `speed`, `wait <s> | frames <n> | hours <h>`,
  `camera`, `select`, `order`, `standing`, `peek`. Full table: state/harness_src/tools/KenshiHarness/README.md.

## Rules of a run
- One game on the machine; never while the owner plays; never the owner's save itself.
- A loaded save runs unpaused: `speed 0` first for a fixed start.
- Our own proof sits next to the harness reading: the run's logs (RE_Kenshi_log.txt, KenshiLua, our module logs) and the
  test save read by tools/kmod.py.
