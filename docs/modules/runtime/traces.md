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

## Weapons in hand (playtest word 28.11; ADR 0013 stage 4)
- `NAT.WPN` (guard `weapon_pass`): loaded NPCs outside the player faction within `wpn_radius` 8000 are looked at in turn; the primary weapon is the best one
  carried. Runs on its own, not tied to a fight. `loot_equip` now dresses armour only. Switch: params.traces `wpn_enabled`.
- Left alone: player characters, the player faction, anyone not read as `isWithThePlayer == false`, trader squads and records with no squad key, porters of an
  active KMM_Town job (`KMM_Town.carrying`), characters in combat, with `weaponInHands` set, down, unconscious or dead (read live), slaves, chained, animals,
  wearers of an off-world piece. No near-player exclusion: the one of the loot tracking protects only the loot economy, not the player.
- Comparison of item instances: `Weapon.category`, `level_0_100`, `combatWeight`, `modAttack`, `Sword.cutDamage/bluntDamage/modDefence` (made values, maker
  included) against the class skill, strength and dexterity. Fallbacks: record score x grade, then record score alone (also grade when the damage read does not
  change between two grades of one record). Needed gain: same class 1.1, other class 1.35 with its skill not more than 15 behind and the weight within
  strength + 10, crossbow 1.2 (crossbow for crossbow only).
- Slots: primary is `back`; `hip` when `back` holds a crossbow. The old weapon goes to the free hip slot if it fits (up to 7 x 1), else to `main`; no room there:
  no move (checked for the hip path too). Move: both removed, then added by section; `equipItem` is not used; every add after a removal asks `hasItem` first (a non-boolean answer is read as a count, else looked up in the item list: found = held, never "not held"; `wpn probe hasItem: raw answer type` logs it once)
  and an unreadable answer counts as held (a second reference to one item corrupts the heap). Empty hands need `canUseWeapon ~= false`. Empty hands with unarmed above the weapon skill (20+): kept empty.
- Restrictions: only records in gear_scores.json (flags known), never off-world, Whistler lock, over-cap items stay in the bag inside civil walls;
  `AI:canUseWeapon` vetoes only when it accepts the weapon in use.
- Budget: every 6 s, up to 40 nearby records and 4 inventories per pass, one change per pass; per character 120 s between looks, 600 s after a change, 1800 s
  after a failure, no room or a veto; three failures in a row pause the pass 1800 s.
- Probes (state/probe_*.lock): `wpn_state`, `wpn_items`, `wpn_stats`, `wpn_can`, `wpn_room`, `wpn_move`, `wpn_restore`, `wpn_drop`. None of these calls is confirmed in game.
- gear_scores.json: written by tools/conductor/gen_gear_scores.py from data/catalog.json (deterministic; refreshed 28.11 from the catalog of 27.11). Not a build
  stage: the catalog itself is made by hand (tools/catalog.py). Weapons outside the catalog are compared when in hand but never taken.
- Test: build/KMM_Conductor/_dev/test_weapons.py.
- Signs (debug.log): `wpn read (first): ...` (readings are not `?`, slot is back/hip), `wpn ok: <who> takes ... into back, over ...; old -> hip|main`,
  `wpn FAIL: ...`, every 10 min `wpn: looked N, taken N, failed N, ...; skipped: reason=N, ...` (reasons met before the look, such as trader or porter, count every pass); a save shows the higher grade in `back`.
- Equipped weapons: the list of one character is getAllItems plus `getPrimaryWeapon()` and `getSecondaryWeapon()` (Inventory, documented; marked equipped, duplicates by id and slot skipped). Cause of the 30.11 "no weapon" 90 % was inferred, not proven. Animals are counted `animal` before the look and are no longer part of "looked". Signs: `wpn probe no weapon: getNumItems=.. getAllItems=.. weapons(base)=.. added by equipped read=..` (first 3 unarmed-looking NPCs) and `wpn probe equipped read: ...` (first 3 where the equipped read added a weapon); first moves may show `wpn FAIL: take old`.

## Pressure at the walls (T-007 step 2, ADR 0004; review fixes)
- War columns and siege besiegers (tag `siege_besiegers`; the storm still walks in) run the vanilla package 5201 (patrol around the spawn point, signal 6, unloaded PATROL_SHORTRANGE),
  no targetTown, persistent. Columns have their own pool `col` (column_persist_max 6) and wait for a free place instead of becoming temporary; the other modules keep the `ext` pool.
- `NAT.gate_point(town, ...)`: the centre comes from the target town itself (`getPosition()` under the probe, else town_info by name), cached per town name in `NAT.GATE`.
  The engine is asked (`getRadius`, `hasGates`, `getPositionOutsideTownGates(gate_dist 600)`) only for a town whose centre is within unseen_max + radius + 1000 of a player
  character; the probe `town_gate` writes its lock around EVERY engine call. Gate vector accepted only at 0.5r..r+3000 from the centre, else the radius point
  (centre + r + gate_margin toward the attacker). Radius goes into town_info.r (`KC.town_walls_r`: town_info.r, else params.walls_r_type by TownType, else walls_r).
  Log, once per town and session: `gate <town> ok d=<distance to centre> radius=<r>` or `gate <town> FAIL <why>; radius point r=...`.
- Ring and line spawn points (`ring_gen`, `line_gen`): each candidate is tested against `TR.land` (baked heightmap mask, no engine call); up to 6 angles, then the try is left to the next one. Sign: fewer squads at sea; no log line. Unseen: share of rejected angles.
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

## Site spawn (final B2, 04.12)
- Decision: a world event's squad stands at the event's own site, not on a ring around the player. Lever: the proven `createRandomSquad` at a point from
  `NAT.site_pick` (ring off the site: 300..900, or walls_r+150..walls_r+700 when a typed town stands there (the walled check rejects walls_r+100), land mask, outside walls, only where `unseen_ok` holds: out of sight and within `unseen_max` of a player
  character), then vanilla AI (refugee, patrol, travel package) carries it. Kinds: refugees (the town in trouble), garrison (its town), slave_caravan and
  dead caravan (the event town), arrivals (their town), and every `ext` request with `from_x` (origin site: mine crew, relic expedition, fates hero, waylay band;
  siege and ring requests already used their own gate point). War columns already stood at the target gate.
- Outside the window the old ring/line point is kept: a spawn far from every player character is not proven in game (squads-ai.md:66, 171), so no far
  spawn and no queue-until-near was added. Switch: `traces.site_spawn` false in conductor_params (default on).
- Signs: `stats.site_spawn` (squads placed at their site), `stats.site_ring` (site outside the window, ring kept). Test: _dev/test_site_spawn.py.

## Signs in save/log
- Save: `S.tgm.po[trader id] = {v, d}` (value, last seen day; traders only, entries unseen for 30 days are dropped once a day) holds the original `priceMultWhenITrade` of each trader the price fallback touched; a value that differs from the live field after a load is the engine keeping our write, and the fallback no longer compounds it.
- `[KMM_Traces]` lines in debug.log (`TGM probe OK`, `base raid repelled`); session_report markers "trace cancelled", "herald ok=".
- kmod.py: squads named by the model in the zone with the player, `_persistentSquad` set.
- Frame spikes: the loot scan and the weapon pass now run on the other snapshot beat than the dead and lost scans (all four shared one
  frame). debug.log `[KMM_Traces] slow part <name> N ms` (8 ms or more, one line per part in 5 min; `tick` is the whole tick) names what
  still spikes, the weapon pass being `weapon_pass`; `[KMM_Gov] traces: throttle` should get rarer.

## Duplicates
- Biome spawns of mods and Faction Caravans run the same "squads in the world" loop; Traces is only for model events, not for ambient traffic.
- Veterans: stream traces also writes `factions[fid].veteran` templates and bar squads "KMM <faction> Veterans" (data owner of the bar rows).
- T-010 (1): bounty hunters on the player have one owner, Traces. Before a hunt it counts the vanilla campaign of the faction at the player and the living hunter
  squads near him (`bounty.hunters_near_r` 8000, `hunters_near_max` 1; squad template in `traces.bounty.hunter_templates` or package `manhunters patrol`); log `bounty hunt of X skipped: N living
  hunter squads already near the player`. Outlaws `manhunt` hunts only its own criminals; Nemesis names the hunter and its line joins that one `bounty_hunters` event.

## Famine refugees leave hungry (30.11)
A refugee column made for `famine` or `famine_refugees` is passed to `KMM_Tempo.start_hungry` (NAT.hungry), so the drifter package's
plea (beggars, package 3951) can speak on the road. Counter `refugees_hungry` in the Traces stats; it is unproven that the copied template keeps 3951.

## Wallet by tier (30.11)
Squads spawned here get cats on their purse (`Ownerships:addMoney`, records only, never traced in game): head 300 x members x place
(wild 0.6, caravan template 1.0) x tier step of the faction's TIER_SHIFT (0.5 .. 1.5), cap 6000. Params: `params.traces.wallet`
(`enabled`). First call under the crash lock `probe_wallet`; sign: debug.log `WALLET give <faction> +N`, `WALLET fail`, `WALLET off`.
A template with a data purse (vendor money kept from its model squad; list `purse` of traces.json, written by the traces stream) is skipped: the data purse is the one owner. Sign: Traces stats `wallet_skipped`.

## Road hazards, escorts and assassins (02.12; concept docs/ideas/roads-and-assassins.md)
- Hazard memory `S.ext.traces_road` (`hz` cells of 5000, `loss` days per faction, `asn` orders; a few hundred bytes). Weight: a beast pack (two or more
  standing of an animal faction hostile to the player faction; the animal and hostility reads are cached per faction, so about one engine read per
  faction) +1 per cell per two minutes; a lost caravan or traveller +2. Cap 6, a cell dies after 6 days, 40 cells.
- A caravan trip (`trader` job, visible `vcaravan`) whose line to the destination passes within 3500 of weight >= 4 waits a quarter day (twice), then goes
  with an escort; weight >= 2 or two losses of the faction in 8 days: escort (own tier squad of two, travel package, 60 units beside).
  Refugees and other travellers never wait. Not done: another destination.
- Assassin orders: `leader_killed` by the player (the dead leader's faction avenges), a bounty at the tier-2 amount (20000), `town_captured` between
  NPC factions (the loser aims at a named loaded character of the taker, only while one is loaded within 12000 of the player). Squad 3 of the
  faction tier (+1 for a bounty), persistent in pool `ext`, package 2957, target handle re-read at spawn. 15 days or 3 sends per order, 3 days cool, chance 0.15
  per 6 game hours, none while a vanilla campaign of that faction walks on the player.
- Cost: per load nothing; beast scan every 30 s (at most 80 squads, no engine call after the first per faction); assassin step every 20 s with a
  6-game-hour throttle (one bounty read per throttle); a rival target search rebuilds the snapshot once per send.
- Params (all optional, defaults in code): `params.traces.road_hazard` (enabled, cell, cap, close_at, escort_at, escort_losses, max_waits, wait_days, line_r,
  hazard_days, loss_days, scan_seconds, scan_max, escort_size), `params.traces.assassin` (enabled, chance, check_hours, cool_days, order_days, max_sends,
  bounty_min, npc_r, size).
- Signs (debug.log): `hazard cell +w (beasts|loss)`, `caravan wait`, `caravan escort`, `assassin order`, `assassin sent: <fid> for <kind>, target <name>`;
  stats `hazard_add caravan_wait caravan_escort assassin assassin_orders assassin_notarget`; squads named "<Faction> assassins". Test: `_dev/test_road_hazard.py`.
- Outcome (`RD.ASN.follow`, inside the hazard scan, no extra loop): a sent squad is followed by its platoon key (session list of 4, dropped on a world change,
  no engine handle kept). Every 6 s: target dead or down (read by name through the character: player list, or the loaded unique of the target faction), else all
  members dead = wiped, else `outcome_seconds` (1500, `params.traces.assassin`) after it was seen = gave_up; never seen loaded within 180 s: dropped silently.
  Log `assassin outcome: <why> <result>`, stats `assassin_killed|down|wiped|gave_up`, event `assassin_done` (told by Rumors). Unproven in game.
- News: events `road_wait`, `road_escort`, `assassin_<avenge|bounty|rival>` (no target name) go to the chronicle and are told by Rumors (docs/modules/runtime/rumors.md).
- Unproven in game: the assault squad reaching its target, an escort keeping pace, `leader_killed` with by_player arriving as designed.

## Travellers as prey (T8, 02.12)
- `KMM_Traces.prey` (used by Predators ambushes and herd-trail packs) also counts a refugee column, caravan or wanderer group that Traces itself put
  on the road (the `TRV` list, same platoon key as the snapshot) as prey while it stands whole; travellers rank nearer (distance x `params.traces.trav_w`,
  default 0.25; the radius test stays real). Switch `params.traces.trav_prey` (default on). No new engine call: the pack is aimed by the proven
  `target_handle` / `assault` path of the same requests.
- Signs (debug.log): `prey: <fid> <kind> column is the pick (<n> standing)` (first 20), stat `prey_trav`; Predators/Herds lines `ambush ... goes after`, `pred pack ... after`.
  Unproven in game: that an ambush really reaches and fights a moving column (the assault order itself is still marked U).
- The fall of a faction already sends starving refugee columns (`faction_fell`, famine); the beasts of the gap come from the data row `aftermath.carrion`
  (docs/modules/data/stream-living.md).

## Exit wave 1: conductor events reach the world (02.12; ADR 0017)
- `recruited` (new, bus only), `settlement_founded`, `goal_milestone`, `goal_done` -> a garrison patrol of the faction (GARRISON_OF, player within half the radius).
  `pilgrimage` -> a courier from the capital to the stronghold owner; `demobilized` -> a courier between the faction's own towns (home).
- A faction that lies low (`C.low`) sends no column, garrison, pilgrim or courier: the on_event enqueue and the spawn gate both skip (`skipped_low`).
- Signs: debug.log `goal <faction>: acted garrison -> <event>` and `acted courier -> <town> (pilgrimage|demobilized)`; stats `exit_garrison`, `exit_courier`, `skipped_low`.
  Conductor stat `recruited`; log `loot_sold: acted stock price -> <town> <cat>` (the sold goods raise the shelf level, so the Stock glut price falls).
- API for other modules: `KMM_Traces.waylay(robber_fid, victim_fid, town_sid, id)` -> true when a visible caravan ambush is queued (player within ambush_radius of the
  town, one at a time); result comes back as `caravan_lost` / `waylay_repelled`. Tag `waylay` has one owner: with `tsid` and the player near that town the request becomes the real ambush (stat `waylay_visible`), else a travelling band (NAT.EXT waylay = travel, target town of `to_fid`, never persistent). Garrison jobs: one queued per faction (`garrison_dup`); a full queue evicts the lowest PACE class first (`evicted_low`); town_alarm and the bus-only exit events have separate ALQ caps. The generic `request{tag="waylay", fid=..., to_fid=..., from_x/z, target}` also works through the ext budget.
- Not done: no town variant for a founded site; relic_forge_known and ruin crates need KMM_RelicRace (wave 3).
