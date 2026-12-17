# MeitouClient: an outside source of engine facts

github.com/VlcekM/MeitouClient (site meitou.kenshi.wiki): an open-source reimplementation of the Kenshi engine in C# / .NET
with a Vulkan renderer, GPL-3.0-or-later, started 06.10.2026, daily commits (state of 17.12.2026). It runs original content and
mods (FCS data, mods.cfg order), has its own code-mod loader with Harmony, a KenshiLua runtime on MoonSharp and multiplayer
(dedicated server). Its authors work out the original game's behaviour from the 1.0.68 decompile and from the running 1.0.65
game, and write the facts down.

## What we take from it
- Facts, in our own words, with the file named as the source (GPL: no text or code is copied into this repository).
- `docs/game/*.md`: the original's AI (goals, tasks, perception), combat, economy, factions/squads/towns, formations,
  loot recovery, locks, pathfinding, dialogue. Read before a mechanics change (the project rules, "Before changing the game", step 1),
  next to docs/vanilla.
- `docs/formats/fcs-mod.md`, `save.md`, `kenshilib-1068.md`, `rekenshi.md`, `zones.md`: the .mod, save and KenshiLib layouts
  (our tools/kmod.py and the save readers).
- The FCS editor is .NET: its `GameData` class, decompiled outside the repository, is the reference for the .mod format.
- `tools/KenshiHarness`: an RE_Kenshi plugin (KenshiLib 0.5.0) plus a pipe client `kh.exe` that starts Kenshi 1.0.65 hidden
  and muted, loads a save and answers commands: state of a squad and of everyone near the camera, AI goals and plan scores
  of a character, a per-frame track of goals and orders, the GUI as text, screenshots, clicks, keys, game speed. It is how
  a program checks what the original does in a situation.

## Our build against it
- Our FCS data and mods.cfg order are the part Meitou is built to load; KMM_Native.dll and other RE_Kenshi plugins
  (SquadAutonomy, KenshiLib-based plugins) are not loaded by it.
- RE_Kenshi plugins are replaced there by C# code mods ("ports", Squad Autonomy and Work for Cats among them); a full
  RE_Kenshi layer was judged infeasible by its maintainer (issue #979).
- Its KenshiLua runtime runs `scripts/init/*.lua`; how much of the KenshiLua API it covers is not documented, so whether our
  Lua runtime runs there is not checked.
- Its docs target the Steam 1.0.68 executable; its own save data goes into side files the original ignores.
