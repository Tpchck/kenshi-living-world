---
name: Herds
kind: runtime
pillar: P2
status: written (T-003)
switch: "rules/features.json runtime_off: herds"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Herds.lua"
  - "tools/conductor/gen_herds.py (build stage -> build/KMM_Conductor/herds.json)"
  - "build/KMM_Conductor/_dev/test_herds.py"

depends_on: ["KMM_Conductor", "KMM_Traces", "KMM_Stock"]
last_verified: 2026-11-29
---
# Herds

Source: parent of a4f55e1 (321 lines).

## Purpose
- Herds migrate through four points per cycle of about 30 game days; predators follow, then hunters. A herd or hunters that really walk
  make meat and hides cheaper at the market they reach.

## How it works
- Far world: `KMM_Conductor.state().ext.herds` (1 to 2 KB). Near the route: herd, hunters or a predator pack (after a weak NPC squad,
  `T.prey`) are ordered through `KMM_Traces.request`, persistent, at most 3 live groups.
- News only for a real group: `herd_move`, `herd_pred`, `herd_hunt` are emitted from the request's `on_spawn`, and only with a persistent
  platoon key, kept in the event as `squad`. The model's own days tell nothing: counted in `stats.silent` (Gov module line).
- Glut only for a living group: a spawned herd or hunter group is kept in `ext.herds.bands` (at most 8) with the waypoint it walks to. When
  the route gets there and `KMM_Traces.persistent(key)` is still true, shelves food / lux of the near market rise and `herd_glut` is told
  with the same `squad`. Lost, dead or released before: no price move, no news. A group spawned at the waypoint settles at once.
- Traces releases module squads after `persist_days` (3), so a group ordered early on a long leg brings no glut.
- Limitation: `Traces.request` targets a town (faction of the nearest town), not a point; a herd appears from the right side and walks by
  patrol AI. The glut follows the route's timing, not the position of the platoon.

## State and switches
- `S.ext.herds`. Data build/KMM_Conductor/herds.json (1637 lines, cut in a4f55e1). Planned switch with T-003.

## Known defects and their root cause
- Fixed 01.12 (map audit): gen_herds.py judged legs by length only, so goat herd h5 crossed 84 % sea to Forbidden Isle and leviathan h10 had a 62 km leg. A leg now needs at most 25 % sea on the fullmap.tif line (height <= 500, 36 samples) and at most 55 km (the biome fallback 75 km); new routes: every leg 15-37 km, sea share <= 0.16. Sign: herds.json legs.
- No other bug recorded. Concept P2 asks Herds and Predators to hunt any weak squad, not only the player; herds as own spawn have no vanilla migration route.
- Persistent squads only (concept rule 2): the old herd spawn through Traces was near-player only.

## Signs in save/log
- logs/herds.log: `news herd_... squad <key>: ...` for every herd line, after a `... of <id> requested` line; no `herd_` line in
  chronicle.log without it. The same key is a platoon in the save and `ev.squad` of the event in the mod state.
- debug.log `[KMM_Gov]` module line of herds: `shown=`, `silent=`, `glut=`.

- Species: twelve vanilla keyed ones plus three classes read from the animal race data (grass-eaters graze; the "dogs ... severed limbs" goals mark canine
  packs; "eating any bodies" without grass marks carrion beasts). A squad joins by its main animal and by being a biome spawn of a faction with no
  settled town, so Dune Dogs, hyenas, wolves and Tainted Garru appear in `herds.json` (`species.grazers|canines|carrion`, `animals` list) and two
  extra grazer herds follow canine packs.

## Duplicates
- Biome spawns of animal mods (Symbiosis, Lvely Gutter) and vanilla predators do the ambient part; stream relics `rival_danger` and stream behavior share the
  danger load.

## C6 merge (final.md C6)
- Who writes what: Herds writes `S.ext.herds` (route model, `bands`, glut) and orders herd, hunters and predator packs through `KMM_Traces.request` (KMM_Herds.lua:258-305, pack at 340-365: `T.prey` plus the vanilla "Assault target squad"). Predators writes `S.ext.predators` (nests, hold, soul echo) and orders bandit ambush and patrol through the same `KMM_Traces.request` and the same `T.prey` (KMM_Predators.lua:692). No state has two writers; Traces owns the spawn for both. `depends_on` Predators->Herds in predators.md is not read in code (no Herds call in KMM_Predators.lua); Herds only reads `M.smell` names in a comment.
- Doubles: the pack-after-prey ordering (prey lookup, assault package, cooldown, log) exists twice, once for animal packs (Herds) and once for bandit ambushes (Predators). The ambient part (biome spawns of Symbiosis and vanilla predators) is data, not ours.
- Done (C6): the pack-after-prey sequence (`T.prey`, "Assault target squad" package, request, log) lives once in `KMM_Predators.beast_pack(spec)` (spec: x, z, r, n, skip, job, need_prey, say; returns ok, prey handle, info). Predators' ambush calls it with `need_prey` off (no prey: it holds the road, Y4); Herds' pack role (`H.request`, role "pred") calls it with `need_prey` on (no prey: no request, `no_prey`, retry in half a day). Each caller keeps its own cooldown and bookkeeping (cooldowns differ by key). Herds' decision and glut stay in Herds; state unchanged. Predators `depends_on` no longer lists Herds (never read). Sign: unchanged log lines `pred pack ... after`, `ambush ... goes after`. Calls: no new per-load or per-tick call.
- Not done, no data: a road heat weight per herd, a Traces point target for meeting a herd on the road.
