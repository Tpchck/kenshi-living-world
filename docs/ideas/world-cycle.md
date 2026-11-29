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
2. Whether the Stock store eats by population or by norm today, and where (to be traced in KMM_Stock / Conductor CORE).
3. Whether production in Stock depends on population.
