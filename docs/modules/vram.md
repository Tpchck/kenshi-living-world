# KMM_Vram (textures and particle budget)

Owner words 01.12: weapons and armour keep their quality; no 1024 shrink; 4K textures may be compressed selectively; particles
may be compressed or reduced. Built by `python -I -X utf8 tools/vram/shrink.py` (textures) and
`python -I -X utf8 tools/vram/particles.py` (particle scripts) into build/KMM_Vram; kmm_build installs the folder as is.

## Textures (tools/vram/scan.py, shrink.py)
- Selection is a header scan (128 bytes per DDS) of the enabled mods in mods.cfg order, vanilla data first, not the last
  session. Each file gets its resource group from its first folder inside the mod: character and animal go to Characters,
  particles to Particles, everything else to General. The winner is chosen per group, so a name in two groups gets a copy in
  each (the Sailback_DIF case of 30.11), written to textures/, character/textures/ or particles/textures/.
- Rule: a source of 4096 px or more on a side goes to 2048 (DXT5 with alpha, DXT1 without, full mips; uncompressed and BC7 are
  decoded first). Everything below 4096 stays, whatever its format. Never touched: icons, GUI, editor, foliage, sky, terrain,
  water (skip_rx), and paths with armour, clothing, weapon, crossbow, attachment, item or gear words (rules keep_rx).
- Particle textures: an uncompressed particle DDS goes to DXT at the same size. The 200+ PNG particle textures stay PNG: the
  codec follows the extension, and a DDS under a .png name is unproven.
- Cost: conversions are cached in build/vram_cache.json by source path, size, mtime and target; an unchanged file is not
  converted again. The first full run took 31 s (11 processes); a cached run 2 s. Output is deterministic.
- Registry: rules/vram.json no longer holds a texture list. The old append-only list of 289 names (19.11 audit, 1024 level2 caps)
  is retired and kept readable under `retired_registry`; its names have no sids. The plan is generated on every run and listed in
  logs/vram_shrink.txt (per group MB before and after, per mod, top skipped, every copy).
- Numbers of the first run on the real files (estimate from sizes, not a measured VRAM figure): 265 sources at 4096 or more; 197
  converted (3716 MB -> 896 MB), 68 kept as armour or weapon paths (2219 MB, mostly 85 MB Imperial Forces files), 4 particle
  files compressed. Left: BC7 below 4096, other formats, JPG.
- Passive sign: a copy loads at its smaller size in kenshi.log ("Loading 1 faces(PF_DXT5,2048x2048..."); tools/vram/audit.py lists
  what a session loaded.

## Particle budget (tools/vram/particles.py)
- Systems listed in rules particles.systems (True-TORNADO, Twister-Large, purpleSand-Stream-whites, sandySand-Stream,
  Ash-Flakes_Light, Ash_Flakez_Black, kenshi_weather_dust1, fogislands, Kenshi_Mist_Cloud, MoodCloudsPuffy) are written again
  under the same system name as particles/scripts/KMM_Vram_<name>.pu: visual_particle_quota x0.5 (a technique without a line gets
  250, half of the engine default 500), every emission_rate x0.5, billboards above 20 on a side x0.7. Combat effects are not listed.
  Third-party scripts are never edited. Ash-Flakes_CameraCover is a file without .pu: the engine never parses it, so it has no copy.
- Override order, from kenshi.log 30.11: the group Particles parses every .pu of every location in location order, duplicates
  included; the later one logs "template 'X' already exists; old template deleted" (True-TORNADO: vanilla at line 4510, KPM at
  7324, replaced at 7333; 99 such lines). KMM_Vram is the last mod with a Particles location, so its scripts parse last.
- Estimate on the real scripts: live particles of the 157 winners 41843 -> 33204; quota sum 169933 -> 158133 (caps).
- Passive sign: kenshi.log lines "Parsing script KMM_Vram_<system>.pu" and "Particle System template '<system>' already exists;
  old template deleted" right after it. Unproven in game: the first parse of a script from our folder, and the look of halved ash.

## Mesh fix (tools/vram/meshfix.py, rules/vram.json mesh_fix)
- Dropped in Style ships static copies Robotic_muscular_Arm_L/R.mesh in items/limbs/ (group General): skeletal flag 0, no bone
  assignments, never named by the mod (it uses *_ground.mesh). The vanilla skinned arms of the same names live in data/character/
  meshes/human (group Characters) and many robotic limb records use them. Each shrink.py run copies the vanilla files into
  KMM_Vram/items/limbs/ (General, parsed last, wins there; vanilla still wins in Characters). rules mesh_fix lists file, vanilla
  src, folder and the stray mod; other .mesh files in those folders of the output are removed.
- Scan of all enabled mods (python tools/vram/meshfix.py): 2 strays, both above; none in other mods. The scan prints "NOT IN mesh_fix"
  for a new unreferenced General stray. rules/modules.json dup_ok: KMM_Vram over Dropped in Style.
- Passive sign: kenshi.log "Mesh: Loading Robotic_muscular_Arm_L.mesh" with no unskinned draw; unproven in game (no arm loaded in
  the 30.11 log, the engine's group for limb meshes is not seen).

Test: tools/test/test_vram_scan.py (temp fixture).
