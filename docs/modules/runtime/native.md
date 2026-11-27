---
name: Native
kind: native
pillar: infra
status: on
switch: "rules/features.json native.{enabled, ws_hook, faction_force, tooltip_compact, ko_hook} -> build/KMM_Native/kmm_native.json"
files:
  - "tools/cpp/kmm_native/src/kmm_native.cpp"
  - "tools/cpp/kmm_native/src/kenshi_decl.h"
  - "tools/cpp/kmm_native/src/salvage.cpp"
  - "tools/cpp/kmm_native/src/snapread.cpp"
  - "tools/cpp/kmm_native/src/tooltip_compact.h"
  - "build/KMM_Native/KMM_Native.dll"
  - "build/KMM_Native/kmm_native.json"
  - "build/KMM_Native/scripts/init/KMM_Native.lua"
  - "rules/salvage.json"

depends_on: ["RE_Kenshi 0.3.5", "KenshiLua", "KenshiLib (headers of the GOG build)"]
last_verified: 2026-11-23
---
# Native

Plugin version 2.7.2 (`KMM_VERSION`); Lua module name `kmm_native`; Lua adapter KMM_Native.lua.

## Purpose
- Things Lua cannot do: answer a world state query, hold a knocked-out man down, read faction force, compact item tooltips, add right-click salvage and
  butcher.
- A crash catcher writes logs/crash.txt and crash.dmp for stack overflow, heap corruption and unhandled exceptions.
- 2.7.2 (T-019 step 5), kept logs: KenshiLua.log and kenshi.log are truncated by the next launch before this plugin loads
  (kenshi.log from engine start, KenshiLua.log when KenshiLua loads, mod plugins come later), so they are copied while that
  launch is alive. At a caught crash into logs/crash_keep/<time>/ (crash.txt and KenshiLua.log before the minidump,
  kenshi.log after it; never overwritten). Every 60 s from the watchdog thread into logs/exit_keep/1; at plugin start the
  previous launch's slot 1 moves to 2, 2 to 3. Nothing is copied under the loader lock. Limits: the last minute of a
  launch may be missing; a launch shorter than the first frame keeps nothing; an access violation the game handles itself
  is not caught here (its crashDump zip holds kenshi.log, KenshiLua.log then comes from the rolling copy). Untraced in game.

## How it works
- Hook `WorldEventStateQuery::isTrue` (KenshiLib::AddHook): per-stringID override from Lua (`ws_set`, `ws_get`, `ws_clear`, `ws_clear_all`);
  only sids of own mods `<n>-KMM_<Name>.mod` (not KMM_Merged) are accepted; `refused()` counts the rest. Hook never touches Lua.
- `getFactionForce(fid)`: squads, chars, active, unloaded counts, read only. `remember_lt` / `memory_lt`: LongTerm memory of an NPC about a character.
- KO hook (2.7.0): `MedicalSystem::canGetUpWakeUp` runs on a worker thread; `ko_hold(med, seconds)` / `ko_release(med)` / `ko_stats()`, SRW lock, pointer
  compare only.
- 2.7.1 (T-008): every held entry keeps its own `asks`; while a hold is live the hook records the smallest |self - med| it saw for a pointer it does not hold.
  `ko_release(med)` returns `hit, asks, near` (near -1: none); `ko_stats()` returns `{hook, calls, asks, miss, near, held}` (counters are 64-bit).
  Reading: calls grow, miss grows, asks 0, near small = the pointer given by Lua is a wrapper or interior pointer next to the real MedicalSystem;
  calls flat = the engine did not ask during the hold. Needs a DLL rebuild (tools/cpp/kmm_native/build.bat); older DLL: Lua prints `-`.
- `clock_fn()`: high-resolution QPC clock for Gov; `snap_reader()`: native read of the character update list.
- Tooltip compaction (merges per-race lines "Damage vs <race>" into at most 3 family lines); salvage parts and butcher in the context menu
  (`ContextMenu::showContextMenu`, loot tables in rules/salvage.json).
- Lua adapter: lazy `require("kmm_native")` (retry every 5 s, fallback `package.loadlib("KMM_Native.dll", "luaopen_kmm_native")`); first error disables only
  the adapter.

## State and switches
- Switches in rules/features.json `native` block. Memory overrides are not saved. `RE_Kenshi.json` registers the plugin.

## Known defects and their root cause
- KenshiLib headers carry GOG addresses; Steam is shifted (about +0x4B0): a native call with no trace in the game is not trusted (project rules).
- Module latched empty for the session when the plugin loaded late: fixed in 9d47cca (search retried every 5 s).
- The comment header of kmm_native.cpp still says v2.4 while `KMM_VERSION` is 2.7.2; the 22.11 session ran 2.6.0 (before the install).

## Signs in save/log
- After a session: logs/exit_keep/1/KenshiLua.log starts at the latest launch, exit_keep/2 at the one before. Start line `kept logs: crash -> ...`.
- RE_Kenshi log: `KMM_Native: starting v2.7.0`, `crash catcher on`, `WorldEventStateQuery::isTrue hook installed`, `Lua module kmm_native registered`,
  `tooltip compaction hooks installed`, `ko_hook` lines; debug.log `KO release ... native=N`.

## Duplicates
- Other RE_Kenshi plugins share `GameWorld::mainLoop_GPUSensitiveStuff` through the multihook (each detour calls the original first).
- T-010 (5): body salvage is already split by body type in code, no change: HarvestOrgans offers organs only for a downed non-animal, non-robot race
  (`CanHarvest`), KMM_Native salvage only for robot races (Salvage Parts) and animals (Butcher) (`ClassifySeh`); a person never gets our entry.