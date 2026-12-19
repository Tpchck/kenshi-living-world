---
name: stream-traces
kind: data
pillar: P1
status: on
switch: "rules/streams/traces.json (seed, refugee_ai_from, tier_squad, refugees, max_caravans, veteran); no enabled flag"
files:
  - "tools/streams/traces.py"
  - "rules/streams/traces.json"
  - "build/KMM_Traces/KMM_Traces.mod"
  - "data/runtime/traces.json"
  - "data/wardrobe_tiers.json"

depends_on: ["stream wardrobe", "stream economy"]
last_verified: 2026-11-23
---
# Stream traces

## Purse list (30.11)
`traces.json` `purse`: sorted sids of runtime templates (tiers, refugees, veterans, caravans, town variants) whose record holds a vendor money above 0 (inherited from the model squad). The Traces wallet skips them; report counter `purse_templates`.

## Purpose
- Squad templates for the visible traces of world events (see runtime Traces) and bar rows of veterans.

## How it works
- Only new records. Per faction squads by gear tier T0..T3 (clone of the main fighter, clothes from the tier pool); refugees (T0 fighters without weapons with
  Drifter
  AI); a "wrecked caravan" (clone of a trade squad without a shop, killed by Lua right after spawn); exotic gear only for WH factions (budget 2 %).
- `veteran`: maimed templates (negative limb value); a copy per bar town in its "bar squads" with the package "hang out in a bar", on the state "KMM veterans in <town>"
  (data/runtime/veterans.json). The code mod opens it while a siege has worn the garrison (docs/modules/meitou/siege.md).
- Seen in the game: bands, veterans and weapon caravans walk as the director's traffic (`director acted traffic ... KMM_Traces.mod`,
  18 templates over all runs up to 20261219_052821_batch2); the war campaigns name bands too (stream war). Refugees not seen.
- Veteran limbs: the veteran variants in `veteran.metal_variants` ("one-armed") of a faction whose culture or warband
  group wears metal get a prosthetic on that left arm instead of the stump (cyber.json `returned`, rank
  `town_veterans`, ceiling T3 and the culture's own; report `limbs_metal:town_veterans`). Other factions and the
  "cripple" variant keep their stumps; single-fighter veterans are untouched. Switch: `returned.enabled`.
  Passive sign: veterans in bars in a save, some with a metal left arm, some without it (tools/kmod.py).
- Writes data/runtime/traces.json (template map) for KMM_Traces.

## State and switches
- Rules only. File size about 2 MB of template data.

## Known defects and their root cause
- Clones do not inherit the "NPC alive" world state of their source; Lua decides by the model (by design).
- Bar veterans: one owner, resolved (data row gated by a state that only KMM_Veterans opens); see runtime Veterans, section C3 merge.

## Signs in save/log
- Squads of template names "<faction> T<n>" or "Refugees" in the save; probe `squad_template` ok.

- A faction whose squads each have one leader and no followers (Sysus Bandits, Lost Oni, the Wolven Order) still gets tier squads: counters
  `unique_leader_band` (band made of unnamed copies of a named leader) and `tier_squads` in the build report.

## Duplicates
- Runtime Traces spawns them; vanilla biome spawns and Faction Caravans fill the world in parallel. Bar veterans overlap stream living `bars` (gang
  survivors).

## Land mask
`traces.json` key `land` ({cell 576, origin -147456, n 512, rows}: hex rows, 4 cells a digit) comes from `rules/land_mask.json`, baked by
`tools/land_mask.py` from fullmap.tif (sea = height <= 300; a cell is land at 85 % of its pixels above). Build counter `land_mask_cells`
(170087 of 262144), `land_mask_missing` when the file is absent (then every point counts as land).
