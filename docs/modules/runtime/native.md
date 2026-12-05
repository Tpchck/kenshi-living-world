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

Plugin version 2.13.1 (`KMM_VERSION`; 2.13.1 = trace crash lock and a ring for knockouts only, see below; 2.13.0 = `routine_bias(on)` arm call, json `routine_bias` only allows it; 2.12.0 = read-only traces, see "Traces 2.12.0"; 2.11.0 = routine score buckets and the night floor; 2.8.0 = the limb verb, 2.9.0 = the drive hook, 2.10.0 = the bed score hooks, 2.10.1 = `tick(name)` and the `tick:` line of crash.txt; all source only until the next DLL compile); Lua module name `kmm_native`; Lua adapter KMM_Native.lua.

## Purpose
- Things Lua cannot do: answer a world state query, hold a knocked-out man down, read faction force, compact item tooltips, add right-click salvage and
  butcher.
- A crash catcher writes logs/crash.txt and crash.dmp for stack overflow, heap corruption and unhandled exceptions.
  From 2.10.1 crash.txt carries a line `tick: <module>`: KMM_Gov calls `kmm_native.tick(name)` before each module run and `tick("")` after it (2 plain calls per module run, no allocation); `tick: (none)` = no Lua module was running, or the DLL is older than 2.10.1 (no `tick`). Needs the DLL rebuild.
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

- Limb verb (2.8.0, playtest word 29.11, source only): on a downed (KO or coma) flesh person of any faction, own and allied included,
  the same context hook adds four entries "Amputate left arm / right arm / left leg / right leg" (marks `MARK_BASE + 3 + limb`,
  the existing button code, no new engine address). Organ cutting stays HarvestOrgans' own entry; ours never touches it, so nothing
  is offered twice (robots and animals keep their Salvage/Butcher entries and get no limb entries). The plugin has no amputate call:
  a click puts a request (limb, body position, selected character's position) into a queue of 8; `kmm_native.limb_take()` hands the
  oldest to Lua (KMM_Native.limb_take), KMM_Cut finds both characters by position, checks everything and makes the cut with the call it
  runs under the probe `cut_amputate`. The entries show only while Lua has said `kmm_native.limb_menu(true)` (KMM_Cut does it
  from the dismemberment option, re-read every 20 s); the default and an unreadable option are off. Main thread only, no lock.

## Drive hook (2.9.0, 29.11, source only, never compiled)
- `Tasker::score` is hooked by its exported name (GetProcAddress, never a header RVA). The original runs first and keeps its answer. Only six
  task types are looked at (FIND_A_SHOP 117, SHOPPING 118, BUY_SHIT 119, RELAX_IN_TOWN_PACKAGE 214, AQUIRE_FOOD_AT_HOMEBASE 243, GRAB_ONE_FOOD 244;
  numbers counted in the header enum, 214 only by that count); any other task costs one `Tasker::key` call. At most 3 log lines per type per session.
- Log-only (switch `drive_log`, default on): `drive: task= score= hunger= needy=` in the RE_Kenshi log. `needy` = Lua
  (Tempo) marked the character through `drive_mark` (hungry, no food in the pack, money). Food count and money are read by Lua, because a native
  read of an item list was not proven.
- Bias (switch `drive_bias`, ON since 01.12 (hook path traced in game, no effect seen yet), multiplier `drive_mult` 4.0 in kmm_native.json): for a marked character, for the food and shop goals only,
  only for characters Lua marked (NPCs; the player's people are never marked by Lua; the hook itself does not test the faction); no virtual call by a guessed slot. RELAX_IN_TOWN_PACKAGE is only counted.
- Lua (adapter KMM_Native.lua): `drive_mark(medical, seconds)`, `drive_stats()`, `routine_mark`, `routine_hour`, `routine_stats`, `marks_clear()`. A reload leaves raw MedicalSystem pointers stale: KMM_Gov calls `marks_clear()` when the load gate closes (empties drive and routine marks, KO holds, salvage menu handles and queues). Hook log lines go through a small ring flushed from the frame beat (hooks may run off the main thread). A bias multiplies only a positive score. `drive_stats` has no player count. The native code does not read a faction: the exclusion of the player's squad is by marking only (Tempo and Town skip `isPlayerCharacter`); no native faction read is traced in our code.
- Lua: see above. Counters appear in tempo.log `DRIVE day N`.
- Signs: RE_Kenshi log `Tasker::score hook installed (drive, bias off, x4.0)`, then up to 18 `drive:` lines; `drive: ... not found, hook skipped` = no hook.
- Unproven: the hook itself (first call in game), the enum numbers (117, 243, 244 agree with the third-party plugin), the field offsets
  (member offsets are version-proof, the vtable slot comes from the header), that the call comes on a thread where reading these objects is safe
  (inferred AI update), and whether the multiplier moves any NPC (depends on the food goals being in the NPC's package at all, a data question).

## Routine hook (2.10.0, 29.11, source only, never compiled)
- `AI::_NV_scoreGoToBed` and `AI::_NV_scoreGetOutOfBed` are hooked by their exported names (signature float(AI*, const hand&, const Vector3&), from
  KenshiLib.def); the original runs first. Does not need the drive hook (the shared character and medical getters are resolved once by either). The third-party squad plugin hooks the same two
  functions for its own squads: the hooks chain; the order is unproven.
- Log-only (switch `routine_log`, default on): `routine: goToBed|getOutOfBed score= hour= sleeping= marked=` (up to 3 lines per function per session);
  `sleeping` is StateBroadcastData +0xB4 (a three-state, doc value) through the exported `AI::getStateBroadcast`, -9 = unreadable.
- 2.13.1: (a) the trace hooks install behind `state/probe_native_traces.lock` (json `trace_lock` overrides): a lock found at start = traces skipped for this session, lock removed, next session tries again; absent = lock written, hooks installed; KMM_Gov removes it after the first successful `trace_take` read and 120 s of play. Sign: log `trace hooks skipped for this session`. (b) `TrPush` queues only knockouts (the one consumer); other kinds are counted (`<name>_calls`, `no_ring` in `trace_stats`). Source only, compiled by the lead.
- 2.13.0: json `routine_bias` true only ALLOWS the bias; it starts disarmed and Town arms it with `KMM_Native.routine_bias(true)` behind `state/probe_routine_bias.lock` (a lock left at load with biased calls counted in it = blamed, `.off` for one session; see town.md). Sign: Town log `ROUTINE bias armed` / `proven`, native `allowed=1`, `bed_biased`/`up_biased` > 0. Unproven in game. Source only, compiled by the lead.
- Bias (switch `routine_bias`, was OFF until 2.12; `routine_mult` 3.0, `routine_night_from` 22, `routine_night_to` 6 in kmm_native.json): only for a character
  Lua marked (a town resident NPC) and only while the hour from Lua is under 150 s old. At night go-to-bed x mult and get-out-of-bed / mult, by day
  the reverse. If the second hook fails the bias is switched off. No virtual call by a guessed slot.
- Lua: `routine_mark(medical, seconds)`, `routine_hour(h)`, `routine_stats()`. Counters appear in stock.log `ROUTINE:` (module Town).
- Signs: RE_Kenshi log `bed score hooks installed (routine, bias off, x3.0, night 22-6)`, then `routine:` lines; `routine: ... not found, hook skipped` = no hook.
- Unproven: the hooks themselves (first call), the argument types of the mangled names, the scale of the scores (a multiplier moves a score of 0 nowhere),
  whether the engine's own sleep goals follow the score at all, the +0xB4 offset, and what the bias does to sleep of wounded residents (the engine's score also carries first aid).

## Routine hook 2.11.0 (01.12, source, compiled; effect unproven)
- The bed scores looked boolean (day goToBed 1.0, getOutOfBed 0.0, night goToBed 0), so a multiplier was inert at night. New in 2.11: `routine_stats` carries
- The night routine itself runs on the vanilla lever: the stream town adds the addon "night shifts" (14461, GO_HOME_AND_GO_TO_BED 23-8) to resident packages with no sleep routine (docs/modules/data/stream-town.md). This hook stays a probe.
  `floor` and 60 bucket counters `bk_<band>_<fn>_<mark>_<bucket>` (band d day / n night / x no clock; fn b goToBed / u getOutOfBed; mark u / m;
  bucket z = 0, f = (0,1), o = exactly 1, g = above 1, x = negative or NaN), counted for every call (the clock is read before the mark lookup);
  Town prints them in a `ROUTINE buckets` line every 15 min (stock.log). One session shows what the engine really returns.
- Bias with `routine_floor` (kmm_native.json, default 1.0, 0 = old multiplier-only behaviour): for a marked character at night, goToBed above 0 is
  multiplied by `routine_mult` and then lifted to at least the floor; getOutOfBed is held at 0. Day: multiplier only (goToBed / mult, getOutOfBed x mult, scores above 0).
  Night means the hour window `routine_night_from`..`routine_night_to` from the Lua clock; no clock = no bias. A changed score counts in `bed_biased` / `up_biased`.
- Wounded: not readable natively; Town does not mark a resident that is down or unconscious (a mark lives up to 120 s: one that falls down inside it is still
  biased). A resident on a post (guard, trader) is marked like any other: expect it to go to bed at night. Unproven: that the engine's sleep goal follows the lifted score.
- The `Character` faction compared with the player faction pointer was not found as a traced read in our code, so the hook has no faction test.

## State and switches
- Switches in rules/features.json `native` block. Memory overrides are not saved. `RE_Kenshi.json` registers the plugin.

## Known defects and their root cause
- KenshiLib headers carry GOG addresses; Steam is shifted (about +0x4B0): a native call with no trace in the game is not trusted (CONTRIBUTING.md section 3).
- Module latched empty for the session when the plugin loaded late: fixed in 9d47cca (search retried every 5 s).
- The comment header of kmm_native.cpp still says v2.4 while `KMM_VERSION` is 2.10.0 (line 23); the 22.11 session ran 2.6.0 (before the install).

## Signs in save/log
- After a session: logs/exit_keep/1/KenshiLua.log starts at the latest launch, exit_keep/2 at the one before. Start line `kept logs: crash -> ...`.
- RE_Kenshi log: `KMM_Native: starting v2.7.0`, `crash catcher on`, `WorldEventStateQuery::isTrue hook installed`, `Lua module kmm_native registered`,
  `tooltip compaction hooks installed`, `ko_hook` lines; debug.log `KO release ... native=N`.

## Duplicates
- Other RE_Kenshi plugins share `GameWorld::mainLoop_GPUSensitiveStuff` through the multihook (each detour calls the original first).
- Body menu, one entry per body (source; takes effect with the next DLL compile). HarvestOrgans (third party, the installed
  local rebuild) offers Harvest Organs on a downed non-animal person and "Salvage Parts" on a downed non-animal robot. KMM_Native
  offers Butcher on animals and "Salvage Parts" on robots, never on the player faction. On a robot that is not an animal ours
  now steps aside when their button is really in the menu (`ForeignSlot`: their dll loaded and a button with their mark
  0x800), in either hook order (not added, or hidden on the next frame, theirs moved into its row). Without their button
  (plugin absent, hook failed, a build that skips robots) ours stays. Our robot tables serve robot animals otherwise. A robot
  person therefore yields what their entry gives (1 part, paid on their rules). Their offer on own and friendly characters
  is unchanged.
- Crab: Newwworld.mod flags the Crab race "is robot", rebirth.mod loads after it and clears the flag. In the merged data
  (late mods included, checked 29.11) no race of an animal template that squads use is a flagged flesh animal, so no
  override list exists; test_salvage.py fails if the registry flags Crab again (data/registry.json is a snapshot).

## Limb verb signs (passive, RE_Kenshi log, then debug.log; module Cut)
- `limb: menu entries on (dismemberment allowed)` after load (or `off (...)`: the option is off or unreadable, no entries).
- Opening the menu on a downed person: `limb: menu on a downed person (race ...)`; a click: `limb: request N, <limb>, body at x z`.
- Faults: `limb: no request (target no longer downed or nobody selected at click)`, `limb: no request (position unreadable)`.
- No `limb:` line at all with entries missing from the menu: an older DLL (the Lua adapter then returns false and nil), or the
  hook did not run on that menu. Menu layout with four more rows (height grow) is unseen.

## Salvage signs (passive, RE_Kenshi log; the menu has to be opened on a body in normal play)
- Robot person: `salvage: robot entry left to HarvestOrgans (race ...)` (theirs added first) or `salvage: menu robot (race ...)`
  followed by `salvage: robot entry left to HarvestOrgans (ours hidden)`. One "Salvage Parts" in the menu.
- Robot animal: `salvage: menu robot (race ...)` and no "left to HarvestOrgans" line after it.
- Crab or another flesh animal: `salvage: menu animal (race Crab...)`.
- Fault: `salvage: exception while leaving the entry to HarvestOrgans`; two "Salvage Parts" seen in game with HarvestOrgans
  installed means its mark changed (its source: `MY_ORDER`).

## Traces 2.12.0 (02.12, source, compiled in a worker tree; every hook unproven in game)
Read-only: each hook runs the original first, keeps its answer, counts and queues events. No pointer is dereferenced except `Character::getMedical` on a hit
victim and one byte of a Platoon (SEH). Switches in rules/features.json `native.*` -> kmm_native.json: `trace_ko` on, `trace_persist` on, `trace_money` on,
`trace_sense` OFF (hot AI thread). All names come from the KenshiLib exports (by name, never a header RVA); the Steam addresses are not shifted by hand.
- C2 knockout credit (`trace_ko`): `MedicalSystem::knockout`, `Character::_NV_hitByMeleeAttack`, `Character::iShotYou`. A hit keeps (victim medical -> attacker character,
  melee or ranged) in a 64-slot table; a knockout within 30 s of a hit emits event 1 with the last attacker (a guess: last hit, not a verdict). Counters `ko_credit`, `ko_nocredit`.
- C3 persistence (`trace_persist`): `Platoon::setPersistentSquad` (event 3), `_NV_reCheckPersistenceOnUnload` (event 4, value of byte +0x115 or -1), `_NV_loadStateData` (event 5),
  `_NV_periodicUpdate_unloaded` (count only).
- C4 senses (`trace_sense`): `SensoryData::canISeeThisGuy` (count, `see_yes`), `noticeThisPerson` (event 6 only when alarmed), `notifyCriminalThreat` (count).
- C5 money (`trace_money`): `Ownerships::_NV_takeMoney` (event 7, `money_sum`, `money_fail`), `_NV_takeMoneyByForce` (8), `declareOccupiedTown` (9), `TownBase::_NV_setAlarmState` (10).
- C6 counters (`RelationData.stateVariables`): NOT done: it is a std::map with no known writer; no hook, no switch.
- Lua (adapter KMM_Native.lua): `trace_id(obj)` (raw id of a medical, character, platoon or town), `trace_take()` -> {kind, a, b, v, age_ms}, `trace_stats()`.
  Ring of 512 events; a full ring drops (counter `dropped`). A consumer drains in a bounded loop on the main thread and matches ids with `trace_id`.
- Signs: RE_Kenshi log `traces installed: N hooks (...)`, then one `PROBE trace_<name> first call self=...` per hook on its first call; `trace <name>: export not found / AddHook failed`
  = that hook is absent. A crash right after a PROBE line names the hook.
- Unproven: every hook's first call, the argument layout of `iShotYou` (self is the victim, arg 1 the shooter), Platoon +0x115, `trace_id` for platoon and town handles
  (the metatable names are guessed; a miss returns nil), and the 30 s credit window.
