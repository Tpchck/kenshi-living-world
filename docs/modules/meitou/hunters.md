---
name: hunters
kind: meitou feature
pillar: P2
status: written, compiled against Meitou v0.33.0; not yet run headless
files:
  - meitou/KMM_Meitou/Features/Hunters/HuntersFeature.cs
  - meitou/KMM_Meitou/config/hunters.json
replaces: Predators (ambush core), Herds' pack-after-prey role (docs/ideas/meitou-design.md row hunters)
---
# hunters

Concept: docs/concept.md P2, final.md C6. Outside the walls the weak are prey by one rule for every squad, the player's included.

## Chain (decision -> lever -> what the player sees)
- Decision: once per game hour the census scores every squad near a road (wounded, alone, loaded, rich) and pairs the weakest with a hunter.
- Lever (existing hunter squad of a hunter faction in reach): `PopulationSystem.HoldPlatoon(world, id, modId, true)` (PopulationRoaming.cs:1862)
  then `SendPlatoon(world, id, modId, point)` (:1893) for a stand-in, or the command `StartContract(squad, package, hours, target){AnyRange}`
  (Ai/AiSystem.cs:52) for a loaded squad, package `2957-gamedata.base` "Assault target squad". Hold released after `hunt_hours` or when the prey is gone.
- Lever (no hunter in reach, weakest prey, region cap free, roll passed): `SpawnPlatoon` on a ring round the prey's nearest road point
  (:1665, `RoadNetwork.NearestRoad` Towns/RoadNetwork.cs:370); the platoon is persistent, tagged `ModTags[modId]="hunter"`, then driven as above.
- Seen: a slaver, cannibal, bounty or bandit squad (or a beast pack outside civilized regions) walks the road to a lone, wounded or loaded squad and fights it;
  the engine's off-screen fight settles it far away, the loaded squad fights in sight.

## Rules
- Prey: loaded squads (health = blood % of the characters, load = `Inventory.ContentWeight`, purse `Squad.Money`) and unloaded stand-ins (size, purse).
  Not prey: town residents, wildlife, our own hunters, anyone inside a town (`TownAt`), nor off the roads (`road_reach`). Player squads are scored by the same code.
- Hunter must not be an ally of the prey faction (`FactionRelations.IsAlly`).
- Region cap: `max(1, floor(danger * cap_per_danger))` hunter platoons per BIOME_GROUP (`BiomeGroupAt`), `global_cap` overall; `danger` = the build's `homeless_amount` of the
  region (data/regions.json via tools/regions.py), times `civilized_factor` in civilized regions; spawn chance `danger * spawn_chance_per_danger` per attempt.
- Beast packs: class `beast`, spawned only in non-civilized regions, same path (the pack-after-prey role of Herds).
- No spawn for the player alone: a spawn needs a scored prey of any faction; no scaling by wealth or damage.
- Determinism: rolls by `Kmm.Roll`; census sorted by id. State saved: roll counter and last day; assignments are not saved, a named hold found after a load is released.

## Cost
Per game hour: one pass over `world.Squads` and `world.Platoons`, one `NearestRoad` and one `TownAt` per candidate; at most `max_assign_per_hour` (3) assigns
and the spawn attempts that follow them. Nothing at load but one pass over the platoons that releases a stale hold.

## Passive sign
Log (kmm_meitou.log): `hunters first HoldPlatoon|SendPlatoon|StartContract|SpawnPlatoon ok|failed`, `hunters acted SendPlatoon|StartContract|SpawnPlatoon ...` per action,
`hunters day <n>: census prey prey_player assigned_existing assigned_spawned spawned denied_cap denied_chance contracts released failed live` per game day.
Save: platoons with the mod tag `hunter`, a hold owned by the mod id while hunting.

## Unproven (to read in a headless run)
- Whether `SpawnPlatoon` finds a walkable point on the ring (reports -1 otherwise, `first SpawnPlatoon failed`) and whether the template/faction ids of config/hunters.json
  (5337, 18919, 3939) spawn what their names say in the merged data.
- Class `native`: the region's own raiders, a weighted draw from the BIOME_GROUP `homeless spawns` (three men and more, world state holds, faction hostile to the
  prey), so cannibals hunt on the cannibals' land and each gang on its own. In this build the vanilla Cannibals (518) are the Canhead Exiles, one tribe of many; 16855 is the Cannibal Hunters.
- Whether a held stand-in meets the prey (key changes when a stand-in loads: the hold then ends as "prey gone"), whether `StartContract` on a held loaded squad fights as expected,
  and whether non-hostile prey is attacked off screen (the engine's fight needs hostility).
- Thresholds (`prey_min_score` etc.) are untuned.
