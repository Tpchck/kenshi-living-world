---
status: accepted (playtest word 19.12)
---
# 0020. The mod set is settled: a register with a verdict for every mod

Playtest word 19.12: "first compare ALL mods with the engine", "a strict register of the changes made by mods", and "finish the
work on files, checks, conflicts, duplicates, overlaps, conflicts with lore and concept, so that the config is a justified
constant at least as of today, and the question of a mod's worth is not raised again".

## Rule
1. rules/engine_register.json is the register: one row per mod in the game, per small mod inside KMM_Merged, per mod taken out, per
   feature of the code mod and per data stream. A row says what it changes, whether the engine does it (none, partly, covers,
   setting, port), the verdict (keep, port, remove), why, what of it is left in the final world, and the source.
2. The set is a constant as of 19.12.2026 for Meitou v0.36.0. A row is opened again only by a new engine release, a Workshop update that
   changes the mod, a new mod, or a fault seen in a run. Taste, doubt and "is it needed" are not reasons.
3. A mod goes when the engine does its work, when later mods cover all of it, or when nobody in the world can meet what it adds.
   Jokes and easter eggs stay (docs/final.md). A patch for a mod of the build stays while its parent does.
4. `tools/meitou/engine_scan.py` counts the effect, `tools/meitou/register.py write` renews the rows that follow from it, rows "by": "hand" stay.
   `register.py check` runs in tools/verify_all.py and stops on an unreviewed engine, a mod without a row or a removed mod still in.

## Taken out on 19.12
- At once, from the Meitou order (rules/meitou.json): BetterBuildingPreview, Heightmap Fix, SCAR's pathfinding fix, Metal Framework.
- With the next data build (rules/excluded_mods.json): ten mods that only add starts, hidden by KMM_Fix and met by nobody (0018 point 5 moved what
  was worth it into the world); four Gastronome patches whose every record is covered later.

## Limits of the count
It reads data and file names, not the game: what a kept mod looks like is not proven by a row. The verdicts of the class rows
rest on the mod's module, purpose and its share in the final world; the 83 rows by hand were read one by one.
