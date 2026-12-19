# Third-party material

This repository is unaffiliated with Lo-Fi Games, the Meitou developers or any mod author. Nothing below is distributed in it, except the derived data named in section 1. The `.gitignore` keeps fetched code, builds and `.mod` files out of git.

## 1. Kenshi and Workshop mods: not distributed

- The game (Kenshi, Steam) belongs to Lo-Fi Games. No game file is included; Meitou reads the user's own copy.
- The Workshop mods that the build merges (about 640 of them in the load order) belong to their authors. No `.mod`, mesh, texture, sound, dll or script of any of them is included. The build reads the user's own subscribed copies and never edits them; the one recorded exception is a local edit of one Workshop ini (wages of a cat-work mod), kept with a backup (docs/state.md).
- Derived data that is included, as references to what the merge reads: record names, record ids (sids), stats and mod names in `rules/` (for example `rules/installed_manifest.json`, `rules/excluded_mods.json`, `rules/streams/*.json`) and in `docs/generated/` and `docs/*.md` (for example the mod map and lore notes). The generated mod map and registry in `docs/generated/` carry short mod descriptions for orientation. If an author objects to a name or a paraphrase being listed, open an issue and it will be removed.
- Workshop ids appear only as pointers to the author's page.
- `rules/lore/text_en.json`: English text for dialogue lines of Workshop mods, keyed by record id, used to replace untranslated lines.

## 2. Code fetched separately (not in the repository)

| Component | Role here | Licence (checked against the copy used) | Where it comes from |
|---|---|---|---|
| Meitou (MeitouClient) | The engine the build runs on; the code mod `KMM_Meitou` is compiled against the assemblies of a pinned release and runs inside it | GPL-3.0 or later, with an additional permission for NVIDIA DLSS libraries only (LICENSE and LICENSE-EXCEPTION.md of the source copy) | GitHub project of its author; releases unpacked into `state/meitou_bin/` and the source fetched into `state/harness_src/` (both git-ignored) |
| KenshiLib, RE_Kenshi, KenshiLua | Reference for the engine facts in `docs/engine/`; used by the builds up to the tag `v1.3-original`, not by the current one | GPL-3.0 | GitHub and Workshop projects of their authors; local reading copies in `tools/ref/` (git-ignored) |
| kenshi-mod-tools | Reference reading for the `.mod` file format (`tools/ref/kenshi-mod-files/`, git-ignored); `tools/kmod.py` is an own implementation checked against the game's data | no licence file in the copy used; not copied into the repository | GitHub |
| Python packages | Pillow (image handling), numpy | as published by the packages (requirements.txt) | PyPI |

## 3. What this means for the licence of the repository

- Files authored here (Python tools, rules, documents) are MIT (LICENSE).
- Exception: `meitou/**` (the C# code mod `KMM_Meitou`) is licensed under GPL-3.0; the full text is `meitou/LICENSE`, copied verbatim from Meitou. Reason: the mod is compiled against Meitou's assemblies and runs in its process, patching and extending its code.
- The native plugin source of the original-engine builds (GPL-3.0, with its own licence file) and their Lua runtime are in the git history up to the tag `v1.3-original`, under the terms stated there.
