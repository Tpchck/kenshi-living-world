> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Hunger world: food as power

Status: idea, concept before code (29.11). Playtest word 29.11: make hunger a necessity; the player's hunger multiplier
(up to x8) is the playtest word's own game setting and only bites the player in vanilla; lift the NPC immunity to death
from hunger carefully so the world does not die; food monopoly.

Tags: [guide] player guides (docs/vanilla), [data] build data (rules/, merged records), [code] headers or our code,
[game] seen in a log of a real session, [?] not proven. A data line about owners and towns is a lead for the lore check
before it becomes a task.

## Gate (decisions/0011)
1. Described: hunger, eating, floors and food tasks are in docs/vanilla (body-and-survival.md 8, ref/body-combat.md 10,
   ref/economy-base.md, ref/ai-packages-data.md). Begging and the Starving Bandits' talk are described in 3.2a.
2. Placed: feeds the survival and economy loops of docs/vanilla/gameplay-pipeline.md (hunger, bars sell food, caravans,
   town guards). The player notices prices, empty shelves, hungry bands, refugees, slavers on fainted people.
3. Not already there: vanilla keeps NPCs fed by floors; the build already has most pieces (section 2). This design
   connects them; it rebuilds nothing.
4. Not refused: decisions/README refuses "hunger for balance" through the game settings. This design never touches the
   hunger option, "starvation time", "bed hunger rate", "food quality mult" or the player's own hunger.
5. Whose side: NPC hunger and world food are ours. The player's squad hunger stays vanilla plus the playtest word's
   option and the Metabolic Traversal plugin (Tempo T-010 (4)). Nothing here is asked.
6. Own system: food becomes a power that factions hold and lose, not a vanilla number restored.
7. Engine: data first where it exists, then the written Tempo runtime on proven calls; the plugin only for the floor
   itself (section 4, last).

## 1. Facts
How hunger works per character
- Scale 0-300 in the guides; the engine field `MedicalSystem.hunger` runs 0-3.0 (Tempo calibration "max seen 3.00,
  full=3.0", falls with time) [game: tempo.log 24.11, 26.11]. Below 250 a character eats from its own pack, below 200 stat
  penalties, below 100 "starving" (Strength x0.10, run speed x0.5), below 0 death; blackouts below 100 - K by Toughness
  [guide]. A bite gives at most 50 and digests about 10 h without loss [guide].
- Loss = 1 per 100 per game hour x activity multiplier / 60, divided by the hunger time option; data "starvation time"
  60 h per 100 points [guide][data]. Race rates: Greenlander 1, Scorchlander 0.9, Shek 1.25, Hive 0.5-0.6, Skeleton 0
  [data]. `CharStats::calculateHungerMult` gives the activity multiplier and is read in game [game: HUNGER probe].
- The option: `GameplayOptions.hungerTime` and `getStarvationTimeInHours` exist [code]; no Lua read of them is proven [?].
  The drain the player's characters show per game hour is readable [game: Tempo calibration], so the option can be
  measured, not read: rate seen / calculateHungerMult / native rate.
- Floors that stop starvation: slaves held near 100, non-slaves in NPC cages about 200, escaped and former slaves 115;
  none for the player's characters or the player's prisoners [guide]. Floors, blackouts and penalty multipliers are not in
  data [guide]. `Character::getMagicHungerSetting` returned 1.75 and 2.16 (of 3.0) on NPCs [game: probe 17.11]; it has no
  setter [code]; it is the likely floor value [?]. `amSomeoneWhoNeedsToEatToLive`, `wantsToEatNow`, `foodUpdate` exist
  [code], not bound or not read [?]. Free NPCs show no vanilla drain at the native pace: Tempo had to add it [game: drained
  > 0, 17.11]; sometimes the engine raised it back (vanilla_ate 36 and 56 on day 4-5, 17.11) [game], cause unknown [?].
- NPC eating in vanilla: NPCs want food below 210 [guide]; food stores and bread baskets serve hungry characters directly
  [guide]. AI tasks [data]: "get food" AQUIRE_FOOD_AT_HOMEBASE (4 packages, among them the two occupy-town packages),
  "Looting food from base (desperate)" LOOT_FOOD_AND_STUFF (5; "Loot food then run away", "Assault Town and loot food"),
  "Looting corpses and food" LOOT_THE_DEAD (14 here, 41 packages by economy-trade.md 10). Dialogue condition DC_STARVING
  in 45 records [data]: whom it reads: 3.2a.
- Data levers: AI packages and their tasks, squad templates and their items, faction squads per biome (Starving Bandits),
  town buildings (farms), vendor lists, item food value and price. Not in data: floors, eat thresholds, magic hunger.
- Runtime levers proven in game: `MedicalSystem.hunger` write on NPCs, `Character:eatItem` from the NPC's own pack, town
  meals from the Stock store, kill by blood below the point of no return (starved=2 in Heng, 17.11) [game]. Unproven:
  vanilla stat penalties and hunger KO (`isHungerKO`) on an NPC we hold low; the engine's re-raise; the option read.
- Plugin: overriding the floor (`getMagicHungerSetting`) or the death check (`pointOfNoReturn_Hunger01`, not bound in Lua)
  needs a KMM_Native hook with a Steam address and an in-game trace [code]; never needed for the first batches.

Food in the world [data: rules/town_production.json makes.food, owners from rules/conductor_world.json]
- 79 of 147 towns hold a farm or food building; 90 sell food. No food building in Heng, Admag, Catun, The Hub,
  Waystation, World's End, Black Desert City, Flats Lagoon, Spring, Port North; Rebirth has stone only.
- Slave Traders: Slave Farm 36, Slave Farm South 16, Eyesocket 16. United Cities: Stoat 39, Clownsteady 15, Brink 7,
  Heft 4, Bark 14, Sho-Battai 3 (rebirth mod). Holy Nation: Bad Teeth 48, Holy Farm 2 (the Okran's Pride and Valley farm
  sites, food 3-4, have no owner in world_ref). Swampers: Shark 18, Mud Town 4 (not the Man-eating Shark Outpost, which is
  Sharktooth Brotherhood). Shek Kingdom: Squin 1. Shem Residents: Sukui 6. Farmless towns by owner: Heng and Catun (metal
  only) UC, Admag Shek, The Hub Holy Nation Outlaws, Black Desert City Skeletons; all of them sell food. UC and the Slave
  Traders are allies; Slave Farm lies 17 km from Heng, Stoat 32 km. That Heng lives on them is not in the data.

## 2. What the build already has
- Tempo HUNGER part (build/KMM_Tempo/scripts/init/kmm_tempo.lua, lines 280-640), written and switched off on 19.11 with
  the town-wealth wave (commit 410f9dc); docs say vanilla owns NPC food (audit R8). It drains to the native pace only
  where vanilla does not, lets NPCs eat from their pack, then a town meal from the Stock store, feeds slaves while their
  master lives, keeps the wild above 0.12 of scale, protects uniques and traders (supply 2-4 meals a day), and kills by
  blood only when the source is known and empty, after 6 h at zero, at most 2 per town and 6 a day; emits
  `hunger_starved`. Ran 13-18.11: drained 61-958 a day, town meals up to 69, slave rations up to 69, 2 starved in Heng
  [game]. The 17.11 Heng starvation came from shelves draining the store to 0.05 of norm; Stock `shelf_reserve 0.4`
  fixed that cause [code].
- Stock: town stores of food and seven other categories moved by production, caravans, sieges and famine; food price
  x(1+0.6) when empty, siege x1.15, lost caravan x1.3, racket x1.1 on food [code].
- Conductor: town population grows above 0.9 food, starves below 0.3 (floor 0.25 of base), refugees on losses; FAMINE
  sends groups from a store below 0.35 for 6 days to a friendly fed town (Traces draws them); a faction short of food
  trades for it or raids a surplus (`trade_for_do`, `raid_surplus_do`) [code].
- Town: food below 0.3 of norm thins the street and buying; U3 puts loaded productions into vanilla PRODUCTION_STARVED [code].
- Siege: production x0.4, market and caravans shut, extra loss of food [code].
- Data: living.json `frontline.hunger` adds vanilla Starving Bandit squads to regions where at most a quarter of the towns
  grow food (cap 3 %); gang_fates.py thins and swells them; base_raids hunger part off (one owner). Herds raise town food.
  Third-party HungerWars adds 3 towns, 6 squads and migrants, not tied to our famine (mod-adaptation.md) [data].

## 3. Concept
One loop, one owner: NPC hunger is the Tempo HUNGER part, fed by the Stock store and the Conductor food model. It is
repaired and switched on in steps, not rebuilt. Vanilla floors stay the law for slaves and cages.

3.1 Real hunger, measured pace
- Drain: free NPCs lose hunger at the native pace times the measured option, capped at x2 for NPCs in a town with food and
  uncapped in the wild. Lever: Tempo drain [game]; the option measured from the player's squad [game path, new formula].
  A town eats per resident-day from its store, not per bite, so the store balance does not depend on the option: the
  option only decides how fast a squad away from food falls. Sign: tempo.log `HUNGER day N: drained>0` and a new
  `opt=` value.
- Floors: slaves 100, cage 200, escaped 115 kept as vanilla does; Tempo's own slave floor (0.18 of scale, 54) is raised to
  the vanilla one. Uniques, traders, recruits, bosses and the player's squad are never starved.

3.2 Soft landing: a hungry squad acts before it dies
- Eat its pack (eatItem [game]); buy a town meal (Stock store [game]); rob: Starving Bandits in food-short regions [data,
  built] and the desperate looting packages [data]; raid: a faction short of food raids a surplus [code, Conductor];
  beg: DC_STARVING lines [data, 3.2a]; migrate: famine refugees [code]. Sign: `town_meals`, `ate`, `famine_refugees`
  events, Starving Bandit squads near towns with an empty store in the save.
- Death only where the source is known and empty, the weak first: lowest health and Toughness, no money, homeless,
  former slaves; never a squad leader or a named NPC. Lever: Tempo kill by blood [game]. Sign: `HUNGER: npc starved in`.
- Brakes: per town, per faction and per world a day, no deaths in a thin town or one with an unknown store or a small faction
  head count; the values and the `brake=` counters live in docs/modules/runtime/tempo.md (NPC hunger, batch 2). The concept's
  "5 % of squads in a region in 7 days" and "stop after 3 days at the world cap" were not built.

3.2a Begging and demanding (open point 2 answered 29.11; stream `beggars`, written, not built, not seen in game)
- Facts [data, merged chain]: DC_STARVING (id 71) has a talker (`who`: 0 speaker, 1 target) like every dialogue condition; 141 condition
  records, used by 114 lines and dialogues. The Starving Bandits' package ("starving bandits", 3781) does not read it for itself: their
  talk assumes the faction is starving ("starver marks a target", "Starving mugging one line", "Starvers loot food"). Only "Starver begs
  for food" reads it, on the TARGET (not starving), target the player, in a player town: a plea ("Can you spare any Cats?"), then
  attack when ignored (Bandit Variety lines). "starver recruit begging" (Great Frontiers, 1 %) the same on the target. The vanilla beggar
  package ("civilian beggar") begs for food regardless and takes cats: player reply "Here's 50 cats" = DA_TAKE_MONEY 50 with
  DC_PLAYERMONEY. Many shops and guards read the target's starvation as a remark ("you look half starved") with no effect.
- Not in data: the dialogue actions (DA_*) have no "give item" and no "feed". Money, relations, temp ally or enemy, join squad, attack
  and go home exist. So a dialogue can sell peace for cats, never move bread; real feeding between squads stays with the runtime (Tempo
  npc_feed). A reply tree for an NPC target is unproven [?]: the vanilla beg and mug lines do run on NPC targets, the reply choices of an
  NPC are the engine's.
- Concept: a squad that is itself starving (speaker flag, so only where Tempo has drained it) begs from a fed passer-by on roads and in
  towns: drifters, flotsam refugees, wandering citizens, town beggars (the packages of those, so a famine town shows beggars at once and
  refugees from a famine town beg on the roads). Player: pay cats (relations up), take a lone one along (a recruit; hungry himself),
  refuse: a calm squad (not outnumbered) may take it by force. NPC to NPC: a plea, and now and then a fight; a fed squad is never
  pampered, the beggar does not get bread from a dialogue. Starving bandit mobs get a demand against the player: pay the demand (price: stream-living.md `beggars`) and walk
  on, or fight; the mob that is not wanted by anyone is still a mob. Pillars: the land presses, minimum care.
- Written: rules/living.json row `beggars` (switch, chances, prices, texts), tools/streams/beggars.py, fixed sids 817000-817999 of
  KMM_Fix.mod, test tools/test/test_beggars.py. Counters `liv_beg_dialogues`, `liv_beg_records`, `liv_beg_missing`. Sign in a save: dialogues
  "KMM beg: ..." and "KMM demand: ..." on the four beg packages and on "starving bandits"; in play: a hungry drifter asks, cats leave
  the wallet. Unproven [?]: the starvation level DC_STARVING reads (the engine's "starving" below 100 or its own cut), speaker 1 as the
  player's reply, DA_AFFECT_RELATIONS with a positive value between a faction and the player, JOIN_SQUAD_FAST on a refugee, the
  engine picking the attack line over the curse by score and chance. Famine refugees copy Drifter squad 3950 (package 3951, in the beg packages) and leave hungry: Traces tells Tempo (start_hungry, 0.2 of the scale).

3.3 What a shortage does to the other systems
- Prices: Stock food price rises on an empty store, a siege, a lost caravan, a racket [code]. Raids: food need drives
  faction raids on surpluses [code]. Hunger robbers swell where farms are few [data]. Siege ends by hunger: the besieged
  town's store falls x0.4 [code]. Gang and faction fates: a gang whose turf town starves loses men to hunger and to the
  horde-thinned fate [data, built]. Fences: stolen food sells in hungry towns at half price [guide]. Slavery and debt: an
  NPC that faints from hunger (hunger KO) lies where slavers take anyone knocked out [guide G5]; famine feeds the slave
  market. Unproven: hunger KO on NPCs [?], open point 3.

3.4 The food monopoly
(lore check 29.11: holders confirmed, Sho-Battai moved to UC; "the monopoly is already in the map", Heng living on the
slavers' farms, and caravan filters for Shek and Swampers were not supported and are dropped.)
- Holders: the big food blocs are United Cities with their allies the Slave Traders (UC farm towns, 68 food buildings in
  the three slaver towns) and the Holy Nation (Bad Teeth). Swampers, Shek and Shem farm for themselves only: no rule.
- Rules, only for UC with the Slave Traders and for the Holy Nation, after the Conductor ROADS destination choice is
  traced [code]: their food caravans prefer towns of friends and skip towns of factions at war with them; the closed Holy
  Nation feeds only its own towns. A rival's store then empties by the existing Stock model and its price climbs; FAMINE
  already sends refugees to a friendly fed town [code].
- A farm town taken by a gang (gang fates, turf) falls under the existing racket on its food [code]; the old holder's
  caravans stop going there. Variant towns that stay with the Slave Traders while Slave Master Grande lives are excluded.
- Granary raids are the existing desperate looting packages [data]; nothing more is added to them.
- The player is one actor: he meets the monopoly through prices, empty shelves, hungry bands, refugees and slavers;
  feeding a hungry town or cutting a caravan changes it the same way an NPC action does. No hints, no rescue.

## 4. Batches (data first, one batch with its own signs before the next)
- Batch 0, data (nothing new to write): the hunger robbers, desperate looting packages and farm towns are in the build;
  first sign to read from the next session: Starving Bandit squads in the seven food-short regions (save).
- Batch 1, smallest runtime step: Tempo `npc_hunger` and `npc_feed` on, `slave_hunger` on with the vanilla floors,
  `npc_starve` off; the option measured from the player's squad. Signs: `HUNGER day N: drained>0 town_meals>0`, Stock food
  levels in towns stay above 0.3 in fed regions (stock.log).
- Batch 2: deaths with the brake of 3.2. Signs: `npc starved in` only in towns with an empty store, under the caps.
- Batch 3: the monopoly rules (caravan destinations by relation, racket on food after a farm town changes hands).
- The HUNGER day line carries `vanilla_ate` (count of NPC visits where hunger rose against our drain); it is an aggregate, not per NPC, so the drain is not skipped for engine-fed NPCs. Read it next session before any plugin work.
- Plugin, only if batch 1 shows the engine raising NPC hunger back (vanilla_ate high, drained without effect): a native
  hook on the floor. Unproven, Steam address needed.

Batch 1 written 29.11 (not built, not seen in game): switches on, deaths off. Fixes at the cause of the 13-18.11 run: meals were
a whole unit each from the same store the model eats from per resident-day (double count, Heng drained to 0.05): now a small share,
a day cap and a floor; the death came from that drained store and is off; drain follows the measured pace of the player's squad
(`pace_opt`) instead of a fixed 72 h, so the spread of drained/day (61-958) follows who is loaded, shown as `drain_h`.
Unproven lever that would help: `Character::wantsToEatNow` / `AI::buySomething` (names only, section 6) to let an NPC buy in a shop
for money instead of the store share; no NPC money is spent in batch 1.

Batch 2 written 29.11 (not built, not seen in game): see docs/modules/runtime/tempo.md, deaths with per town, per faction, world caps, population and head-count floors, pace and store dependent wait.

Batch 3 written 29.11 (not built, not seen in game): food blocs in the ROADS caravan plan, see docs/modules/runtime/conductor.md. War is read as relation < 0 (no pair war flag exists).

## 5. Open points
1. Can the hunger option be read in Lua, or does the measured rate from the player's squad suffice at x1 and x8.
2. Answered 29.11 (3.2a): DC_STARVING reads the talker named in `who` (vanilla begs read the target); begging is a lever by money and relations only. Open: the level it reads.
3. Do vanilla stat penalties and hunger KO apply to an NPC held below 100 by Tempo.
4. Why the engine raised NPC hunger back on 17.11 (vanilla_ate): eating from a pack, a food store, or the magic floor.
5. Do travelling squads and caravans carry food in their templates, so eatItem has something to eat away from towns.

## 6. Levers from an installed third-party plugin (SquadAutonomy 3800729618, static reading 29.11)
Full facts: docs/engine/plugin-levers.md. For this concept: the plugin does not change any hunger threshold; it biases the
engine's own goal choice in `Tasker::score` (food goals AQUIRE_FOOD_AT_HOMEBASE and GRAB_ONE_FOOD x10, RELAX_IN_TOWN_PACKAGE to
0 when a shop is found), and that lever is generic (it reaches any character through its AI). The vanilla shopping chain
FIND_A_SHOP, SHOPPING, BUY_SHIT with `AI::scoreShopping`, `findShop`, `buySomething`, `boughtShitComplete` is the NPC chain by
design and its calls are bound in Lua. Order of use: Lua read probes first (does the vanilla drive fire for a hungry NPC,
open points 4 and 5), then a log-only native hook on `Tasker::score`, then a bias behind a switch. Nothing was copied.

First step written 29.11 (not built, not seen in game): the Lua read probe and the needy mark in Tempo, the log-only native hook on `Tasker::score` and
the bias behind `drive_bias` (off). Signs: docs/modules/runtime/tempo.md and native.md.

## 7. Catch-up for the unseen world (playtest 30.11)
Problem: drain, eating and death ran only for NPCs on the loaded snapshot; an NPC unseen for 200 ticks was forgotten and its
first new read only registered, so roaming squads never got hungry and beggars and wild hunger deaths almost never happened.
Rule: Tempo remembers the last game hour and hunger of a forgotten NPC (table cap `away_cap` 600, oldest dropped; session-only,
Tempo keeps no saved state, a world reload clears it). On its next read after a gap of at least 2 h it drains for the missed hours,
at most `catchup_max_h` 72 (a long trip must not starve a region at once), with the loaded drain's pace and hunger multiplier. The
pack is eaten first: when the drain would pass the eat line the NPC takes bites through try_eat (at most 8, stops when the
read-back shows no meal); only then hunger falls. Catch-up never lowers hunger below `catchup_floor` 0.32 of the scale (just under
the starving line) and never kills: death stays on the loaded path with its brakes, in sight of the player. Left out: slaves,
unique and traders, and NPCs of a town with a known store (they eat from it when loaded). Unproven: the real size of the effect.
