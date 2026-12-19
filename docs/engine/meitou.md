# Meitou: the engine of the build

github.com/VlcekM/MeitouClient (site meitou.kenshi.wiki): an open-source reimplementation of the Kenshi engine in C# / .NET with a Vulkan
renderer, GPL-3.0-or-later, started 06.10.2026, daily commits (state of 17.12.2026). It runs the original content and mods (FCS data,
mods.cfg order) and has its own code-mod loader with Harmony. Decision 0019 makes it the only engine of this build.

## Where its facts are
- Its repository, `docs/` (locally state/harness_src/docs, index README.md): `game/*.md` the original's mechanics with Verified marks,
  `simulation.md` what Meitou does beyond them (the off-screen tier), `modding.md` the code-mod API, `formats/*.md` the .mod and save layouts.
- Guides for code mods: its wiki (locally state/meitou_wiki).
- The source is the last word: read the tag of the pinned release (docs/state.md), since the docs move with the main branch.
- What it already does and the build must not repeat: docs/ideas/meitou-design.md, first section.

## How the build sits on it
- Data mods and mods.cfg order load as they are; mods that do nothing there are dropped by rules/meitou.json with the reason.
- RE_Kenshi plugins and KenshiLua scripts are not used: the build has one code mod, KMM_Meitou, compiled against the pinned release.
- A plugin mod works there only through a C# port; the ports known are listed in rules/meitou.json, `ports`.

## Our rules towards it
- Facts are taken in our own words with the file named as the source; no text or code is copied into the MIT part of this repository.
- Its repository is read only for us: no issues, pull requests, comments or forks.
- The pin moves on purpose, after both runs of a safe point pass on the new release.
