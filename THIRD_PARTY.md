# Third-party material

This repository is unaffiliated with Lo-Fi Games or with any mod author. Nothing below is distributed in it, except the derived data and the symbol list named in sections 2 and 3. The `.gitignore` keeps fetched code, builds and `.mod` files out of git.

## 1. Kenshi and Workshop mods: not distributed

- The game (Kenshi 1.0.65, Steam) belongs to Lo-Fi Games. No game file is included.
- The Workshop mods that the build merges (about 650 of them in the installed v1 load order) belong to their authors. No `.mod`, mesh, texture, sound, dll or script of any of them is included. The build reads the user's own subscribed copies and never edits them; the one recorded exception is a local edit of one Workshop ini (wages of a cat-work mod), kept with a backup (docs/state.md).
- Derived data that is included, as references to what the merge reads: record names, record ids (sids), stats and mod names in `rules/` (for example `rules/installed_manifest.json`, `rules/excluded_mods.json`, `rules/streams/*.json`) and in `docs/generated/` and `docs/*.md` (for example the mod map and lore notes). The generated mod map and registry in `docs/generated/` carry short mod descriptions for orientation. If an author objects to a name or a paraphrase being listed, open an issue and it will be removed.
- Workshop ids appear only as pointers to the author's page.
- Further derived files: `rules/lore/text_en.json` (English text for dialogue lines of Workshop mods, keyed by record id, used to replace untranslated lines); `build/KMM_Conductor/wardrobe_tiers.json`, `gear_scores.json`, `base_raids.json` (generated tables of item and squad records, tracked so the offline tests run before a build); `build/KMM_Conductor/_dev/fixtures/state_real.txt` (a world-state dump of the runtime from a real game, a test fixture; it holds faction and mod names, no personal data).
- `config/dust_laptop/*.ini` are this project's own settings for the Dust shader mod (a lighter preset), in the format of that mod's ini files; Dust itself is not included.

## 2. Code fetched separately (not in the repository)

| Component | Role here | Licence (checked against the copy used) | Where it comes from |
|---|---|---|---|
| KenshiLib | C++ headers and symbol export of Kenshi's structures; the plugin `KMM_Native` is built against it | GPL-3.0 (its README: plugins built on it must also be GPL-3.0; it bundles third-party parts with their own licences) | GitHub project of its author, fetched into `tools/ref/KenshiLib/` (git-ignored) |
| RE_Kenshi | Plugin framework and mod loader that the plugin and the whole runtime sit on (0.3.5 used) | GPL-3.0 (LICENSE of the source copy `tools/ref/RE_Kenshi/`) | Workshop mod and GitHub project, fetched into `tools/ref/RE_Kenshi/` (git-ignored) |
| KenshiLua | Lua runtime inside the game (Workshop id 3817000612); our Lua modules run on it | GPL-3.0 (LICENSE in the Workshop folder); its `licenses/` folder lists bundled LuaJIT (MIT), Lua (MIT), MinHook (BSD-2-Clause), MyGUI (MIT), Ogre (MIT) and KenshiLib (GPL-3.0) | Workshop item; the user subscribes to it, the repository holds no copy |
| Meitou (MeitouClient) | Open reimplementation of the Kenshi engine the build is moving to; the code mod `KMM_Meitou` is compiled against the assemblies of a pinned Meitou release and runs inside it | GPL-3.0 or later, with an additional permission for NVIDIA DLSS libraries only (LICENSE and LICENSE-EXCEPTION.md of the source copy) | GitHub project of its author; releases unpacked into `state/meitou_bin/` and the source fetched into `state/harness_src/` (both git-ignored) |
| Boost 1.60.0 | Headers for parts of the plugin (`salvage.cpp`, `snapread.cpp`) | Boost Software License 1.0 | boost.org, unpacked into `tools/cpp/deps/boost_1_60_0/` (git-ignored) |
| KenshiLib examples and an alternative KenshiLib fork | Reference reading only (`tools/ref/`, git-ignored) | GPL-3.0 | GitHub |
| kenshi-mod-tools | Reference reading for the `.mod` file format (`tools/ref/kenshi-mod-files/`, git-ignored); `tools/kmod.py` is an own implementation checked against the game's data | no licence file in the copy used; not copied into the repository | GitHub |
| Python packages | Pillow (image handling), numpy | as published by the packages (requirements.txt) | PyPI |

## 3. `tools/cpp/lib/KenshiLib.def`

A list of 10 131 exported symbol names (mangled C++ names, names only, no code) of `KenshiLib.dll`, the library that RE_Kenshi ships with the game. `tools/cpp/lib/mk.bat` turns it into an import library (`KenshiLib.lib`, git-ignored) so that the plugin links without the original build tree. Source and generation method: the list matches the export table of the user's installed `KenshiLib.dll` (a random sample of 200 names was all found in the DLL on 2026-12-05); how the list was first produced is not recorded in the repository. Licence: the names are the interface of KenshiLib, which is GPL-3.0; the file sits under `tools/cpp/` and is covered by `tools/cpp/LICENSE` (GPL-3.0). Rebuild it from your own `KenshiLib.dll` if you prefer not to rely on it.

## 4. What this means for the licence of the repository

- Files authored here (Python tools, Lua runtime, rules, documents) are MIT (LICENSE).
- Exception: `tools/cpp/**` (the native plugin source, `kmm_native`, its build scripts and `KenshiLib.def`) is licensed under GPL-3.0; the full text is `tools/cpp/LICENSE`, copied verbatim from KenshiLib. Reason: the plugin is written against KenshiLib's headers and links its exports, and KenshiLib's README says plugins built on it "must also be released under the GPLv3". A built `KMM_Native.dll` must be distributed with its source and that licence text.
- Exception: `meitou/**` (the C# code mod `KMM_Meitou`) is licensed under GPL-3.0; the full text is `meitou/LICENSE`, copied verbatim from Meitou. Reason: the mod is compiled against Meitou's assemblies and runs in its process, patching and extending its code.
- The Lua modules run inside KenshiLua and call its API; they do not include its code and stay MIT.
