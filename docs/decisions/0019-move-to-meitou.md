---
status: accepted (playtest word 17.12)
---
# 0019. The build moves to the Meitou engine and becomes a layer on top of it

Playtest word 17.12: "the final goal is to move our whole build onto the Meitou client engine ... the whole build, without
tails, junk or duplicates, as a concept and a project, moves from the original game to Meitou ... Meitou updates almost
hourly ... I see our project as an extension on top of Meitou"; and "Meitou performs better than vanilla Kenshi, and its
engine can be studied better. Bring the project to full readiness; run the launch, test and fix cycle yourself."

## Facts this rests on (read 18.12)
- Meitou (github.com/VlcekM/MeitouClient, release v0.33.0 of 16.12; about 137 commits on master between 17.12 09:00 and
  18.12 00:30) loads our 673 mods in our order: "673 enabled, 673 loaded" (Observed: its log, a `--no-gpu --new-game
  Castaway` run of 935 s on a copy of our mods.cfg, 18.12; no crash, NPC fights, knockouts and deaths in its log).
- It never loads RE_Kenshi plugin DLLs (its docs/modding.md:6). KMM_Native (30 Lua exports, 22 engine hooks) has no
  counterpart; of the 40 other plugin mods of the build 19 have a Meitou port or built-in feature (CoveredMods.cs).
- Its KenshiLua host runs `scripts/init/*.lua` of a mod in one Lua state per mod, with read-only `io.open` limited to the
  mod folder and 256 KiB, 600000 instructions per call and 7 world actions; of the 205 engine calls our Lua makes it has
  20 by name (Verified by reading src/Meitou.Lua at commit 1c6921d). In the run, Conductor faulted on the budget, Town,
  Rumors and Diplo each lost a function to a missing call, Native found no plugin.
- Its code-mod API (C#, `IMod`, systems, dialogue conditions and effects, save data, Harmony; docs/modding.md) reaches the
  whole simulation, and `replacesScripts` in `meitou.json` turns off a named mod's Lua while the port is loaded.

## Rule
1. Target engine: Meitou. The data (our FCS streams and the third-party mods in our mods.cfg order) stays as it is and
   loads in Meitou unchanged.
2. Our runtime becomes one code mod, KMM_Meitou (C#, source in `meitou/`, output in `build/KMM_Meitou/`). Each Lua module
   is ported to a C# system with its own logic and config; when a module's port works, its mod goes into
   `replacesScripts`. KMM_Native's features become calls on Meitou's simulation or Harmony patches, never a DLL plugin.
3. Nothing is rebuilt that Meitou already does: a built-in feature or an endorsed port replaces our copy, and the
   third-party plugin mod it covers is dropped from mods.cfg with its port listed instead (when the port is on the
   Workshop). A plugin feature with neither stays unported until a module needs it.
4. The newest Meitou release is the base (playtest word 19.12: "no need to go back to earlier versions; when a new version
   comes out, it is updated first"): the pin (state/meitou_bin/<version>, the code mod's project and `gameVersion`) moves before
   any other work, the register of 0020 is gone through for it, faults are fixed forward, no older version is kept to go back to.
5. Test runs: Meitou headless (`--no-gpu`) on a copy of mods.cfg (`--mods-cfg`), its saves in its own folder, never while
   the owner's Kenshi or Meitou runs; a run's log and the code mod's own logs are its proof.
6. Each module is audited before its port (playtest word 18.12: "where a feature is simpler to make anew, do it on the new
   API; this is a chance to rethink whether a feature deserves to be in the project at all; Meitou itself does much with
   the game and may duplicate much of our work"): keep and port, rewrite on Meitou's API, replace by a Meitou feature, or
   drop. The verdict and its reason go into the module's doc in docs/modules/.
7. Concept first (playtest word 18.12: "what is most valuable in our project is the concepts themselves, more than the
   implementation; Meitou may let us extend Kenshi in our directions by an entirely new, more accessible and reliable
   implementation of the idea"): the design starts from docs/concept.md (pillars P1-P5) and the rows of docs/final.md,
   not from the Lua files. A module is a means, not a thing to keep; where Meitou opens a lever the original engine did
   not have (observers of raids, deaths, crimes and trade; chooser goals; campaigns; building damage; save data), the
   idea is built on it, even when no old module did it that way.
8. No crutch moves over (playtest word 18.12: "compare with the mechanics a Kenshi 2 must have as a modern project and with
   the logic of Meitou's new living-world solutions; make sure no crutches of the old project move over, neither in
   logic and concept nor in engineering"). A crutch is any part that exists because the original engine lacked a lever:
   a model of the world kept beside the engine's world (invented battles, heroes, herds, cargo), a spawn that stands in
   for an event the engine could not run, polling where an observer exists, a lock, probe or watchdog against engine
   fragility, a data edit that works around an engine bug Meitou fixed, a text that announces what the world did not do.
   Each design item names the real engine event or state it reads and the engine action it takes; an item that cannot
   is not built.
9. Only Meitou (playtest word 18.12: "I do not play the old version, I do not play at all; our build now works on Meitou only; no backups"):
   the v1.3 install is not kept working, the original-engine layers leave the tree now, an install replaces KMM_* in place without snapshots
   or save copies; git holds the history (tag v1.3-original).

## Overrides
- The working rules' "Single-player Kenshi 1.0.65 (Steam) build ... a Lua runtime (KenshiLua) and the C++ plugin KMM_Native" as the
  target: the original engine is no longer a target at all (rule 9).
- docs/final.md as the one target: its rows stay the content target; the engine they run on is Meitou.
- The freeze of 05.12 (small fixes only).
- Decision 0001 (a written module is never switched off or deleted) for the move: a module that Meitou covers or that the
  audit of rule 6 finds without worth is dropped, with its closed paths listed.

Conflict: new "rethink whether a feature deserves to be in the project" against "a module without effect gets a root-cause
fix, never a switch-off or deletion" (0001). Decided toward the playtest word: rule 6.

Conflict: new "the whole build moves to Meitou" against "Single-player Kenshi 1.0.65 build ... the C++ plugin KMM_Native"
(the working rules). Decided toward the playtest word: Meitou is the only engine.
