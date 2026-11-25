---
name: Traces
kind: runtime
pillar: P1
status: on
switch: "rules/features.json runtime_off \"traces\"; features.json key traces -> params.traces.enabled"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Traces.lua"
  - "build/KMM_Conductor/traces.json"
  - "tools/streams/traces.py"

depends_on: ["KMM_Conductor", "KMM_Gov", "KMM_Nemesis"]
last_verified: 2026-11-23
---
# Traces

## Purpose
- Events of the world model become visible near the player: refugees from a fallen or starving town, military columns, wrecked caravans with
  bodies on the road, reinforced garrisons, squads in the wealth tier of their faction.
- First game hour: a few traces from the seed state of the world, kept away from town gates.
- Hunters of a player-rival (tag `nemesis`, bounty hunters) arrive as engine squads.

## How it works
- T-003 review 2: `KMM_Traces.prey` (the weak NPC squad a hunter goes after) skips animals (`Character:isAnimal`) and squads not
  hostile to the hunter faction (conductor rel < 0 or engine `isEnemy`). R6: `base_raid` is only the fallback of the vanilla
  campaign (`base_try`: the ore raid goes to the mine as a FACTION_CAMPAIGN); its two squads are persistent in the module pool
  (`ext:base_raid`), pool full -> no raid (`base_raid … dropped at spawn`).
- Other modules call `KMM_Traces.request{...}` (Siege, RelicRace, Outlaws, Nemesis; Veterans and Fates in the planned return). Traces picks a squad
  template by faction and tier T0..T3 from traces.json (stream traces), spawns with `RootObjectFactory:createRandomSquad` out of sight
  (`spawn_min` 1800 .. `spawn_max` 3200 units), renames leaders (`Character:setName`), gives a vanilla AI package (`replaceAIPackage`) and makes
  the squad persistent (`setPersistentSquad`) so it lives on after the player leaves.
- TGM prices: writes price multipliers to nearby traders (markers `TGM probe OK`, `TGM write FAIL`).
- PACE: when the player squad is down, hostile encounters wait (`PACE: player squad down`).
- Queue limits (rules/conductor_params.json params.traces): `max_per_day` 8, `max_queue` 12, `min_gap_seconds` 75, radius 70000.

## State and switches
- Runtime state is per session (queue, cooldowns); persistent squads live in the game save. Switch: `runtime_off` entry `traces`.
- Each function disables itself on first error until restart; `herald off until restart` if no liveness character.

## Pressure at the walls (T-007 step 2, ADR 0004; review fixes)
- War columns and siege besiegers (tag `siege_besiegers`; the storm still walks in) run the vanilla package 5201 (patrol around the spawn point, signal 6, unloaded PATROL_SHORTRANGE),
  no targetTown, persistent. Columns have their own pool `col` (column_persist_max 6) and wait for a free place instead of becoming temporary; the other modules keep the `ext` pool.
- `NAT.gate_point(town, ...)`: the centre comes from the target town itself (`getPosition()` under the probe, else town_info by name), cached per town name in `NAT.GATE`.
  The engine is asked (`getRadius`, `hasGates`, `getPositionOutsideTownGates(gate_dist 600)`) only for a town whose centre is within unseen_max + radius + 1000 of a player
  character; the probe `town_gate` writes its lock around EVERY engine call. Gate vector accepted only at 0.5r..r+3000 from the centre, else the radius point
  (centre + r + gate_margin toward the attacker). Radius goes into town_info.r (`KC.town_walls_r`: town_info.r, else params.walls_r_type by TownType, else walls_r).
  Log, once per town and session: `gate <town> ok d=<distance to centre> radius=<r>` or `gate <town> FAIL <why>; radius point r=...`.
- Spawn point (`NAT.wall_pick`): odd tries a ring 300-900 at the gate point, even tries the band r+300..unseen_max around the centre at any angle (the player may stand in the town);
  never inside any town's walls. A column with no such point spawns on the line from the player toward the gate (`NAT.line_pick`) and is not dropped. Besiegers and racket gangs
  are requested only when the player is inside the window (`T.window(extra)` = unseen_max + extra); a request that still finds no point is retried 20 times, then
  `trace <kind> dropped: no unseen point at <town> (player d=...)` and the EXT budget is refunded.
- first_hour_town_r of a gate column is checked against the target town only. Switches: params.traces column_at_gate, siege_at_gate.

## One registry of persistent squads (T-004, ADR 0001 and 0005)
- `setPersistentSquad` is called only in KMM_Traces.lua (verify_all gate). Pools: own, ext, col, keep (Fates), and the module pools outlaws (12), nemesis (6), recruit (6);
  caps in `NAT.CAP`, overridable by `nat_<pool>_max` in params.traces. Module pools behave as keep: no release by age, the owner releases.
- API (exported in `KMM_Traces`): `request{pool="outlaws"}` (squad persistent at spawn, key returned in `on_spawn(pls, x, z, keys)`), `claim(pl, fid, kind, pool)` -> key | nil, why
  (existing platoon; a full pool answers `cap ...`, no temporary squad instead), `release(k)` (now when loaded and no member is caged, else due: NAT.step releases it on load),
  `find(k)` -> platoon, loaded, state (`ok`, `miss` = registered but not in the lists now, `dead`, `lost` = left the registry, `gone`), `rekey(old, new)`, `pool_free(pool)` -> used, cap,
  `free(pl)` (a platoon that never got an entry). Lost and dead entries are told to the owner by state for 48 keys (`R.G`).
- Held squads: `NAT.held` (platoon flag `imprisoned`, `ActivePlatoon:isAnyoneCaptured`, then the leader in prison/shackles/kidnapped); the first call logs every raw reading once
  (`native held read (first): ...`) as the in-game evidence of these engine reads.
- debug.log: `pool <name> used/cap` when a pool's fill changes; `native <kind> <fid>: persistent ok key K (<pool> n/cap ...)`; `native release/lost/rekey ...`.
- Owners: Outlaws (gang job `pool = "outlaws"`, `o.pk` = key, adopt by `find`, `release` on death/jail/hire), Nemesis NPC brain (`claim(.., "nemesis")`; marker `r.pk = "own"` = persistent before us, never
  released; company / rescue / debt squads ask `persist = true`, ext pool), RecruitRace (`claim(.., "recruit")` at hand-over; a full pool: the race waits and the oldest taken recruit is released),
  Fates (keep). Old save keys are not adopted.

## Known defects and their root cause
- Concept rule 2 (no spawn that exists only for the player): squads are made persistent in the spawn path (one owner, `KMM_Traces.lua`; verify_all gate);
  traces that die at once on purpose (wrecked caravan) are the only non-persistent ones.
- Hunt of the player spawned although the faction already walked on the player by a vanilla campaign: fixed in d6999f6 / 9d47cca (T-001 H):
  tag `nemesis` and bounty hunters are not spawned when a vanilla campaign already targets the player.
- Template clones do not inherit the "NPC alive" world state of their source (by design, see stream traces).

## Signs in save/log
- `[KMM_Traces]` lines in debug.log (`TGM probe OK`, `base raid repelled`); session_report markers "trace cancelled", "herald ok=".
- kmod.py: squads named by the model in the zone with the player, `_persistentSquad` set.

## Duplicates
- Biome spawns of mods and Faction Caravans run the same "squads in the world" loop; Traces is only for model events, not for ambient traffic.
- Veterans: stream traces also writes `factions[fid].veteran` templates and bar squads "KMM <faction> Veterans" (data owner of the bar rows).
- T-010 (1): bounty hunters on the player have one owner, Traces. Before a hunt it counts the vanilla campaign of the faction at the player and the living hunter
  squads near him (`bounty.hunters_near_r` 8000, `hunters_near_max` 1; squad template in `traces.bounty.hunter_templates` or package `manhunters patrol`); log `bounty hunt of X skipped: N living
  hunter squads already near the player`. Outlaws `manhunt` hunts only its own criminals; Nemesis names the hunter and its line joins the one `bounty_hunters` event.