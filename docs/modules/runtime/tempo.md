---
name: Tempo
kind: runtime
pillar: infra
status: on
switch: "rules/features.json runtime_off \"tempo\"; rules/conductor_params.json params.tempo (run_rate, jog_rate, walk_rate, rest_rate, hunger_*)"
files:
  - "build/KMM_Tempo/scripts/init/kmm_tempo.lua"
  - "logs/tempo.log"

depends_on: ["KMM_Gov", "KMM_Conductor", "KMM_Stock"]
last_verified: 2026-11-23
---
# Tempo

## Purpose
- Running has a price for the player: fatigue builds on a run, falls on walk and rest, and slows the character a little (at most 15 %).
- NPC squads walk in towns instead of running. NPC hunger (29.11, batch 1): `npc_hunger`, `npc_feed`, `slave_hunger` on,
  `npc_starve` off (nobody dies of hunger; batch 2 adds deaths with brakes, docs/ideas/hunger-world.md).
- Till on (30.11, `till = true`), `restock` on (02.12 exit wave 2): a town trader's cash follows town wealth w (population, unrest, food, siege, goods,
  prosperity) clamped 0.08-1.5 of its base (a sacked town is nearly dry), cap 25,000. The base is the trader's first-seen cash (the fixed till of
  tools/streams/fix.py `vendor_cash_cap.till`, bounded by `till_base_lo` and 1.5 x `till_base`); a trader whose cash at first sight is above `till_max`
  (the legendary tills of fix.json `vendor_cash_cap.legendary`) and `till_legendary` (params.tempo, trader names) are never touched
  (stats `legend`). One owner chain (30.11): the data till sets the base, the vanilla restock re-rolls it, Tempo writes only when the platoon's refresh stamp (`traderInventoryRefreshTime`, the one Stock asks the vanilla refresh by) moved since its last look; first sight and an unreadable stamp write nothing. A trader is read once a game day (`R.last`); Restock's own shift right after a vanilla restamp is not a second refresh (`own_shift` counter). Sign: tempo.log `TILL probe`, `TILL town`, `TILL day` (`after_refresh`, `no_stamp` counters); setMoney on trader cash is unproven (a miss disables the block).

- Cash writers (audit 30.11): the data purse (base), the vanilla restock and shoppingecon (re-roll, `wages`), this till (after the refresh),
  and the plugin FixShoppingWages (a daily allowance for NPC buying at the player's counter, `GameWorld::dailyUpdates`, not changed, effect
  unproven): the fourth writer. Full list: docs/modules/runtime/stock.md "NPC and trader cash".

## How it works
- Player: fatigue 0..1 per character; run builds (faster with weight and wounds), jog is near neutral, walk and rest relieve. Effect:
  `CharStats` `moveSpeed` times `1 - slow_max * smooth_step(fatigue above threshold)`, hard cap `slow_max <= 0.15`. Fatigue spends vanilla hunger
  (`MedicalSystem.hunger`); direction by `hunger_dir` (calibrated), nothing spent below `hunger_floor`. Time is game time (`getTimeStamp_inGameHours`).
- NPC: `Platoon.speedOverride` (RW, MoveSpeed): town -> WALK, outside the vanilla speed; combat, wounded and player squads are not touched.
  Data from `KMM_Gov.snapshot` (no snapshot, the NPC part skips the tick).
- CASH (R3, off): trader cash goes to a target by town wealth (population, unrest, food, siege, goods, faction prosperity).
  SHELVES (U4, on since 02.12): shifts the vanilla restock label of town traders (poor town refills slower, rich faster). It does not duplicate the till: the till moves cash, shelves move time; the till writes only after the refresh stamp moved, so one owner chain. CASH (R3) is the till, already on; the old "off" line was stale. Sign: tempo.log `RESTOCK` lines.
- SLAVES (02.12, `slave_caravan` on): slaves of one owner lost to hunger (`slave_loss_min` 3 in `slave_loss_days` 3) -> conductor event `slave_caravan` and the mark `KMM_Tempo.slave_demand()`; Traces maps the event to a slavers' caravan to the owner's town, Conductor raises slave raid chance by the mark. Sign: tempo.log `SLAVES: demand ...`, traces `slave_caravan`. Cost: nothing per load; one counter per slave death, one pass per game day.

## NPC hunger (batch 1)
- Drain: only what vanilla does not drain, at the pace seen on the player's squad (`HUNGER pace=` in tempo.log; the playtest's own hunger
  option is measured, never set or read), x2 cap for NPCs in a town with food, uncapped in the wild; before 6 samples pace 1.
- Food: own pack first, then a town meal. A meal costs `meal_share` 0.002 of the food norm, a town's meals stay under `meal_day_share` 0.03 a
  day (the Stock model already eats per resident-day: no double count, shelves keep their 0.4 reserve) and stop under `meal_store_floor`
  0.25 of norm (a known shortage: the NPC stays hungry, `town food deficit` line). Slaves: owner's ration, floor 0.33 of scale (vanilla ~100).
- Nobody falls under `nodeath_floor` 0.12 of scale while `npc_starve` is off. Uniques and traders keep their daily supply.
- Switches: params.tempo `npc_hunger`, `npc_feed`, `slave_hunger`, `pace_opt`, `npc_starve`.

## NPC hunger (batch 2: deaths with brakes, 29.11)
- `npc_starve` on. Who: town residents where the store is known and under 0.25 of norm, slaves whose owner is dead or whose town
  has no ration, the wild (no town, no floor). Never: uniques and traders (`protect_unique`), the player's squad, robots, animals.
- Wait at zero hunger: `starve_grace_h` 6 h divided by the measured pace (at most /4), times 0.5..1.5 by the store level (an empty store
  halves it), doubled for the wild (`wild_death_share`). So a hungrier option and a drier store kill sooner.
- Brakes, each counted as `brake=` in the HUNGER day line: 2 a town a day, 3 a faction a day (`death_cap_faction`), 6 in the world;
  no death in a town under 0.5 of its base population or with an unknown population (`town_pop_min`); none for a faction that would die
  out of the world: its size is the Conductor model's strength (`faction_strength_min` 10; a dead model faction is always braked), and only
  when the model has no number the Gov snapshot head count of loaded members is used (`faction_live_min` 25).
- Eating (`try_eat`): tries the food items one after another until one bite succeeds; the first all-failed pass of a session logs
  `HUNGER: eat failed on every food item (...)` with the reason. If the read-back lags, the meal gets no credit (the eaten item is never
  touched again: it may be gone).
- Sign: tempo.log `HUNGER: npc starved in <town> (faction, town|slave|wild, pace, h at zero)` and a conductor `hunger_starved` event
  with `fid`, `town_sid`. Caged prisoners are skipped (see Duplicates: cage prisoners).

## NPC eating and shopping drive (29.11, first step: read probe and marks)
- Question: does the vanilla drive (`AI:scoreShopping`, `findShop`, the food goals) fire for a hungry NPC at all, or does the build have to
  push it. Switches `drive_probe` (read probe) and `drive_mark` (hand a needy NPC to the native hook), both in `CFG`, both writing nothing to the world.
- Probe: once per session, for the first hungry (below `eat_below`) non-slave NPC seen in a town: `wantsToEatNow`, food count, `scoreShopping`,
  `findShop(justAsking)`, size of `pathFailures`, the squad's current goal. One line; every call under pcall and a lock file
  `state/probe_drive.lock` (left behind = the call crashed; the next session writes `state/probe_drive.off` and skips it for good).
- Mark: a hungry, non-slave NPC with no food in the pack and money in hand is passed to `KMM_Native.drive_mark(medical, 120 s)`.
  The mark does nothing unless the native switch `drive_bias` is on (docs/modules/runtime/native.md); the player's faction is excluded there.
- Signs: tempo.log `DRIVE probe: npc fid=.. wantsToEatNow=.. food_items=.. scoreShopping=.. findShop(justAsking)=.. pathFailures=.. goal=..`
  (a field with `ERR` means that binding does not work as written); tempo.log `DRIVE day N: hungry_seen= no_food= marked= skipped= | native hook=1
  bias=0 marks= find_shop= shopping= relax= food_home= food_one= needy_seen= player_seen= biased= read_fail=` (`native drive_stats not available` = the
  plugin was not rebuilt).
- Unproven: every binding in the probe (`getTaskSystem`, `pathFailures` iteration, `findShop(in, justAsking)` return, `currentGoal:key()`) is read from
  the plugin analysis, never run; whether vanilla NPCs buy food is exactly what the probe answers.

## State and switches
- Session state; calibration keys in params.tempo (23.11: `run_rate` 0.06/h, `rest_rate` -0.25/h, `grouped_moving`, `hunger_scale_obs`).
- Switch `runtime_off` entry `tempo`. Every function disables itself on error (reason in logs/tempo.log).

## Known defects and their root cause
- Fatigue was 1.00 every day (calibrated on a Kenshi day that is shorter than assumed) and the hunger drain never fired: fixed in d6999f6 (T-001 B).
- `HUNGER day N` line was written with the part off: fixed (T-001 C).
- Throttled by Gov (`tempo: throttle` 13 times in the 22.11 session): timer noise, fixed in d6999f6.

## Signs in save/log
- tempo.log `HUNGER day N: ... meals_short= meals_capped= floored= drain_h= pace=` (pace unmeasured or x of native; meals_capped > 0 in big towns is the ration, meals_short > 0 only where the store is under 0.25).
- tempo.log `day N: max_fatigue=.. min_speed_mult=.. run_h=.. rest_h=.. npc_set=..`; `HUNGER day N: visited= drained= ...` with drained > 0;
  slow_share < 1.00 expected after 23.11 install.

## Duplicates
- Vanilla hunger and the shoppingecon / vanilla restock run the same economy loop; Tempo only nudges them. Hunger of NPC is vanilla; Tempo drains, does not
  eat.
- T-010 (4): hunger from running of the player's squad has one owner, the Metabolic Traversal plugin (vanilla below it): `params.tempo.hunger_extra` is 0, Tempo
  keeps fatigue and the slowdown. A value above 0 brings back the old own drain.
- Pace and Metabolic Traversal (audit 30.11): the plugin hooks only `CharStats::calculateHungerMult` (import strings; its config holds idle rate, movement
  penalty and curve; no scope read, no log line beyond "config loaded"), so its scope (player squad or all) is unproven. Tempo counts it once either
  way: both the pace measurement (`measure_pace`) and the NPC drain divide or multiply by the same `calculateHungerMult()` the plugin changes, so a
  plugin effect on a character is inside `mult`, never inside `pace`. No code change.
- Cage prisoners (audit 30.11): PersistentPrisoners (option "Allow starvation", default ON; with OFF it feeds cage prisoners toward Minimum Nu 100;
  no PersistentPrisoners.ini was found, so the default holds; player squad hunger stays native) keeps people in the player's cages. Tempo drains
  every character `KMM_Gov.captive` reads as caged like anyone (`skip_caged`, re-read every `cage_recheck_h` 2 game hours; unreadable = not caged) but
  never gives it a meal (no try_eat, town meal, slave ration or supply): captives starve unless their keeper feeds them (docs/vanilla/gameplay-pipeline.md,
  world-and-economy.md). Sign: tempo.log `HUNGER day N` ends with `caged_unfed=` (visits of caged characters).

## World cycle (29.11)
- A hunger death in a town lowers the Conductor pop (`KC.hunger_death`) and the brake `town_pop_min` reads the same number, so deaths stop by themselves:
  fewer mouths, the store recovers. Expected: deaths per day under the caps, none in a town under half of base; see docs/ideas/world-cycle.md section 6.

## Famine refugees start hungry (30.11, cohesion link 3)
`T.start_hungry(platoon_key, share)`: Traces registers the platoon of a famine refugee column; each member's first hunger read sets its
food to `refugee_fed` (0.2 of the 300 scale: under the guide's "starving" line at 100, over the no-death floor 0.12; the DC_STARVING cut
itself is not readable from data or Lua [?]). Famine refugees carry no food: on that first read their carried food items are removed (`removeItemAutoDestroy`, first failure turns it off for the session, log `refugee food strip failed`). Sign: tempo.log `start_hungry` in the HUNGER stats, `refugee_food_removed=` in the HUNGER day line; "KMM beg" lines from refugee platoons.

## Hunger catch-up for unseen NPCs (30.11, not seen in game)
Concept: docs/ideas/hunger-world.md section 7. Values in cfg: `catchup_max_h`, `catchup_min_h`, `catchup_floor`, `catchup_max_bites`, `away_cap`.
Session-only memory (lost on reload). Sign: tempo.log `HUNGER day N` line ends with `caught_up= catchup_h= catchup_ate=`; later `ate=` and
`HUNGER: npc starved ... wild` deaths and beggars from roaming squads that were far away for a day or more.
