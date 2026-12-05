---
name: stream-rw_world
kind: data
pillar: infra
status: on
switch: "rules/streams/fix.json reactive_world.enabled; rules/excluded_mods.json (whole-mod switch)"
files:
  - "tools/streams/rw_world.py"
  - "tools/build/lo.py (EXTRA)"
  - "rules/streams/fix.json"

depends_on: ["Reactive World (workshop 1358096888)", "FASTR + RW patch", "CATO + RW patch"]
last_verified: 2026-11-23
---
# Stream rw_world

Part of the fix stream. Reactive World (Shidan) loads late (tools/build/lo.py EXTRA), its FASTR and CATO patches right after it.

## Purpose
- Reactive World is the one owner of the records it changes: towns that react to world states and override tables, without a second copy of our own.

## How it works
- Owned towns: a TOWN where RW sets `override town` refs is owned by RW. Overrides that strip_from mods (Kaizo) add there leave the town; the KMM_Elite LINKN
  variants are not linked to it.
- Explicit deletions: a deletion of a BIOME_GROUP `homeless spawns` / nests ref stays only if RW puts a replacement conditioned by world state in the same
  biome and list, else the ref
  comes back with the earlier value (the world must not empty). CHARACTER weapons / clothing: deletion stays only if the slot keeps an item. Other types: RW's
  deletion stays.
- Late mods stay out of the streams' view (ctx.late), so sequential KMM sids do not shift.

## State and switches
- Section flag `reactive_world.enabled`; the whole mod is switched by rules/excluded_mods.json.

## Known defects and their root cause
- Realpolitik, Living World, UWE, Genesis and others were rejected (ARCH.md "external overhauls" 21.11): incompatibility or content, not simulation.

## Signs in save/log
- Towns with RW overrides carry no KMM town variants (kmod.py); no empty biome.

## Duplicates
- Synergy and living read RW states rather than inventing copies ("town captured" feeds rumours and bars). One owner per record.
