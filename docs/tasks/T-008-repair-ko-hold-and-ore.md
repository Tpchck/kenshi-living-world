---
id: T-008
status: written (KO step 4 waits for the in-game hook_calls/hook_miss numbers; DLL rebuild needed for the miss counter)
block: repair from session 24.11 (docs/decisions/0001)
decision: docs/decisions/0001, 0005
install: after architect review with the reviewer agent (runtime and native)
---
# T-008. Repair: KO hold answered without the native hook; Ore finds no node

## Evidence (session 24.11 10:26-11:41, new game)
- KO hold (T-001 A): debug.log 10:56:32 `KO release: Mercenary Police why=timeout held=28s asks=0 native=0 via=native
  (override calls=221 ...)`. Hook registered at load (10:26:14, `MedicalSystem::canGetUpWakeUp hook installed (ko_hold)`),
  the window was taken (`via=native key=...`), but the hook answered 0 times for this hold while its call counter grew.
  Earlier sessions: `calls>0 and asks>0` seen 5 times (22.11). The line says `via=native` while nothing native held.
- Ore (T-003): `v3 active ... nodes in state=0`; chain `task_other=1745 idle=1007 nodes=0 machines_seen=0` after two
  game days. The chain character -> task -> building -> node breaks before the node; workers run tasks 31 and 29.

## Steps
1. KO hold: read how KMM_Self (KMM_Self.lua:497-560) counts `native` and `asks` and how KMM_Native answers
   canGetUpWakeUp for a key (the key of the held character vs the character the engine asks about: miss_me/miss_key).
   Find why 221 calls gave 0 answers for this hold (key mismatch, character pointer vs handle, hold registered after the
   engine stopped asking, player-made KO). Fix at the cause; `via=` must name the path that really held.
2. Ore: follow one worker in the log through the chain; find which link reads nothing (task enum 31/29 map, building
   class of the mine, node lookup). Same root as RelicRace containers (isAContainer=0, storage=207) is possible: check.
   Fix at the cause; the chain line shows nodes > 0.

## Acceptance
- verify_all green; reviewer pass.
- New game: debug.log `KO hold ... via=... timer=<before>-><after>` and `KO release ... native=N via=... hook_calls=C hook_miss=M near=D`
  (reading in docs/modules/runtime/native.md: native=N with N > 0 for holds that lasted; N = 0 with miss > 0 and a small near = pointer mismatch; calls flat = not asked); ore.log `nodes in state=N`,
  N > 0, `machines_seen > 0`.

## Progress
- KO (commit e477ff9): the cause is not provable offline. `via=native` was set when ko_hold returned true, and the hook calls were never read, so
  "the engine did not ask" and "the engine asked about another pointer" looked the same (asks=0). Now the `KO release:` line carries
  `hook_calls=` and `hook_miss=` (miss = hook asked during a hold about a pointer not held, new DLL counter), `via=` names what really held
  (`native`, `native-idle`, `native+timer`, `timer`), and the core lever knockoutForceTimer is pulled beside the plugin hold, so the hold does not
  depend on the unproven pointer. The DLL (kmm_native.cpp, g_koMiss) needs a rebuild with tools/cpp/kmm_native/build.bat; Lua alone works with the
  old DLL (hook_miss then shows `0`/`-`). Next, from the owner's log: calls grow and miss grows with asks=0 = pointer mismatch (key by character);
  calls flat = the engine did not ask.
- Ore (commit 666ba14): the 24.11 chain was not broken. Tasks 31/29 are follow/move orders, a Castaway start has no drill. Fixed the real weakness: foreign
  task types were inspected 3 times per session in total; now per character and time (`diag_char_s`). CHAIN adds `workers=` and `at_node=`.
- Ore acceptance (`nodes in state=N`, N > 0, `machines_seen > 0`) needs the owner mining at an ore node or owning a drill; it cannot appear otherwise.
