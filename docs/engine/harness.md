# Harness: the session's own test game

KenshiHarness (MeitouClient tools/KenshiHarness, GPL-3.0; docs/engine/meitou.md) is an RE_Kenshi plugin (KenshiLib 0.5.0)
with a pipe client `kh.exe`. It starts Kenshi 1.0.65 hidden and muted, presses the launcher's OK, loads a save and answers
commands from the game's own thread. Our build ships it as `KMM_Harness` (built by tools/harness/build.ps1 from a clone in
state/harness_src, installed with the other KMM_* folders, listed in mods.cfg by the generator).

## Use
Every call goes through `python -I -X utf8 tools/harness/kh.py ...` (the guard refuses kh.exe around it):
- `start [save]`: refuses while any Kenshi runs or Steam is off; copies the save to `kmm_test_<save>` and loads the copy.
  While it waits, kh.py hides the game's "Mods warning" message box (shown at every launch of our build; cause unknown, docs/state.md) and
  answers it "&Yes"; the harness itself presses only the launcher's OK.
- `stop`: ends the game; if mods.cfg changed during the run the generator rewrites it.
- `status`: which game runs and the age of the test run (a run older than an hour is stopped by the next call).
- Any other kh command: `state --json [--near=R]`, `goals <char>`, `plans <char>`, `track <char>...` / `track dump`,
  `containers`, `shot <png>`, `ui [filter]`, `click`, `key`, `type`, `speed`, `wait <s> | frames <n> | hours <h>`,
  `camera`, `select`, `order`, `standing`, `peek`. Full table: state/harness_src/tools/KenshiHarness/README.md.

## Rules of a run
- One game on the machine; never while the owner plays; never the owner's save itself.
- A loaded save runs unpaused: `speed 0` first for a fixed start.
- Game time (Observed 17.12, 673 mods, idle squad at the Castaway start): `speed 10` runs a game day in about 4.4 min, `speed 30`
  in about 75 s (`wait hours 24`); the owner allows a raised speed for test runs. A run is reaped after an hour (MAX_RUN_S).
- Our own proof sits next to the harness reading: the run's logs (RE_Kenshi_log.txt, KenshiLua, our module logs) and the
  test save read by tools/kmod.py.

## A new Castaway game by clicks (Observed 17.12 on our 673 mods, v1.2)
`start` (no save) reaches the main menu in about 40 s (the Mods warning answered). Then: `click NewGameButton`;
the start screen of QuickerGameStartSelection lies over the vanilla one, so `click RpBegin` (the vanilla BEGIN does nothing);
"Begin as Castaway?" `click ConfirmYes`; the character editor: `click CONFIRM`; "There are other characters whose appearance
haven't been changed" Yes (`click 807 591`; `ui Yes` lists it, `click Yes` refuses one match without `--nth`). The world is in
play at once: day 1 10:05, the three Castaways selected. A new game's save name is "quicksave", the owner's quicksave slot:
save the run at once under its own name and never press F5. Save: `key escape` opens the pause menu (it is not listed by `ui`;
read the shot), SAVE GAME `click 862 449`, the name box `click 680 955`, `type kmm_test_<name>`, SAVE `click 1387 833`.
Every dialog is read from a `shot` after each click: a waiting loop on `state` sees none of them.
`wait` faults ("bad pointer", the game carries on) in the menus; `ui` misses the pause menu.
- `stop` restores state/last.kmmstate when the run wrote it, removes the session locks (`probe_*.lock`) of a game it ended itself (a game already gone keeps them) and names any `probe_*.off` set during the run.
