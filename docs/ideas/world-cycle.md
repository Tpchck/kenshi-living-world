> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# World cycle: the land kills, the world does not die out

Playtest word (29.11): "Non-extinction must be ensured properly, it is an important task so the whole world does not die
out; there must be a kind of self-sustaining cycle." Hunger now kills (docs/ideas/hunger-world.md batches 1-2), gangs fall
(ADR 0014), factions fall by level (ADR 0015), towns are sacked. Each loss needs a way back that the world runs by itself,
with no rescue of the player and no reset to vanilla numbers: hard years and recoveries, never an empty map.

## 1. Gate (decisions/0011)
1. Described: vanilla refills its world in three ways [data: fcs.def]. Town resident squads with `regenerates` "slowly
   regenerate over time, to restore losses and prevent towns getting worn away to nothing" (SQUAD_TEMPLATE, town
   residents); bar squads spawn by count and chance (TOWN `bar squads`); roaming squads respawn from area spawns
   (`GameWorld::populateMapArea_nonPermanent`, docs/engine/world.md). Unique squads respawn by `respawnTimer`
   (FactionUniqueSquadManager). Towns change through `override town` with a world state (repopulates the town).
2. Placed: the survival loop of docs/vanilla/gameplay-pipeline.md (food, towns, roads). The player sees it as towns that
   empty in a famine and fill again, refugees on the road, prices that fall back.
3. Not already there: vanilla regenerates only flagged resident squads and knows nothing of food; the build's own models
   (Conductor town population, Stock store, Tempo hunger) each have part of a loop but are not joined.
4. Not refused. 5. NPC and world behaviour: ours. 6. Own system: the same cruel world, made to last. 7. Data first.

## 2. The loops (each loss has its own way back)
L1 Births (data). Every resident squad template of a living town carries `regenerates` true, so real bodies come back at the
   engine's own slow pace. Bar squads and roaming squads already refill by vanilla. Count first how many resident templates
   of the merged data lack the flag; uniques keep their own rule (they do not come back unless vanilla says so).
L2 Fewer mouths (runtime). A death by hunger lowers the Conductor population of its town (`hunger_starved` -> the one
   population model, KC town pop), and the store eats by that population, not by the norm: fewer mouths, the store
   recovers, the deaths stop. The Tempo brake `town_pop_min` (no deaths under 0.5 of base) then reads the same number.
L3 Growth (runtime, exists): Conductor pop grows toward its cap when the town's food holds (`grow`, logistic) and falls
   when it starves, never under `min_share` 0.25 of base; a starving town sends refugees to a fed friendly town (exists).
L4 Supply (runtime): farms keep producing in a thin town (production must not fall with population faster than mouths
   do, or the loop spirals down); a farm town sacked or taken by a gang produces for its new holder (racket), never zero.
L5 Floors that always hold: model pop >= 0.25 of base; no hunger death in a town under 0.5 of base or with unknown
   population; a faction with fewer than 25 people seen loses no one to hunger; uniques and traders never starve; a fallen
   gang or order regrows by its fate (ADR 0014/0015: regency, splinter, revival), it never vanishes from the map.
L6 The wild refills by vanilla area spawns; wild deaths only change who walks there.

## 3. Proof before it ships
An offline run of the joined loop (the real Lua of Conductor population, Stock store and the Tempo death decision, under the
test harness) over two game years for every town, at hunger pace 1 and 8, with shocks: a sacked farm town, a war cutting a
caravan road, a famine region. Pass: world population stays in a band (no steady fall), every town that falls under 0.5 of
base comes back over 0.5 within a set time once its food returns, no faction ends with fewer than its floor, deaths per day
stay under the caps. The numbers go into the module docs as the expected signs.

## 4. Signs (passive)
- Log: `HUNGER: npc starved in X` followed by the Conductor pop line of X falling, then rising days later; famine and
  refugee events (`famine_refugees`).
- Save: resident squads of a town that lost people to hunger at full size again after some days (regeneration);
  conductor state pop of a starved town back above 0.5 of base.

## 5. Open points
1. How fast `regenerates` refills a squad, and whether it needs the zone loaded [?].
2. Answered 29.11 [code]: the store eats by population: `consume` (kmm_stock_model.lua) takes food x `clamp(pop/pop0, 0.3, 1.6)` x 1 (city) or 0.6.
3. Answered 29.11 [code]: production does not depend on population (`produce`: only owner, siege, succession, buildings), so a thin town only
   eats less and its store recovers; no spiral down.

## 6. Written and proven offline 29.11 (not built, not seen in game)
- L2 joined: `KC.hunger_death` (Conductor Econ) takes `pop.hunger_death` (2) people from the town's pop on every `hunger_starved` event (one loaded NPC
  stands for several residents); model floor `min_share` 0.25 holds. The Tempo brake reads the same `town_mood` number; the death decision is two plain
  functions (`T.grace_hours`, `T.death_brake`) used by the game code and by the run.
- L3 repaired at the cause: growth was 0.04 % a day, so a town thrown under half of its base needed ~560 days to come back. Now a town under its base
  refills at `pop.recover` 1 % a day (x room to base) while food holds above `pop.recover_above` 0.6; the log carries `town pop under half X` and `back over half X`.
- Proof: `build/KMM_Conductor/_dev/test_world_cycle.py` (about 15 s): real Conductor, Stock model and Tempo death decision, 147 towns, 730 days, shocks
  day 100 (a farm town changes hands), 200-320 (caravans cut), 300 (14-town famine region at 5 % food), worst case (every town loaded, 12 residents each).
  Result (pace 1 / 8): world pop 0.96 / 0.97 of base at the end, monthly band 0.95-1.00, first 90 days 0.99 and last 90 days 0.96-0.97 (no steady fall);
  hunger deaths 470-610 in two years (about 0.7 a day in the whole world), at most 6 a day in the world and 2 in a town; 32-45 falls under half of
  base, each back over half in at most 155 days (longest 145 / 155); towns still under half at the end 2-3, none for 180 days without gain.
  Pace 8 changes only the wait at zero (the grace is under a day), so it matches pace 1 within noise.
- Left: a chronic-deficit town (no farm, caravans too thin) rests just under 0.5 at the brake; not a spiral, one or two of 147. The run does not model
  the vanilla refills (L1, L6) or real NPC meals beyond the day share; resident regeneration (point 1) stays unproven.
