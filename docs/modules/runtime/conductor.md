---
name: Conductor
kind: runtime
pillar: P1
status: on
switch: "rules/features.json runtime_off entry \"conductor\" (+ params.links2 in rules/conductor_params.json; params.traces/self.enabled are derived from runtime_off)"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Conductor.lua"
  - "build/KMM_Conductor/scripts/init/KMM_Conductor_Base.lua"
  - "build/KMM_Conductor/scripts/init/KMM_Conductor_Econ.lua"
  - "build/KMM_Conductor/scripts/init/KMM_Conductor_Sync.lua"
  - "build/KMM_Conductor/scripts/init/KMM_Conductor_World.lua"
  - "build/KMM_Conductor/scripts/init/KMM_Conductor_Runtime.lua"
  - "build/KMM_Conductor/conductor.json (build output: rules/conductor_params.json + rules/conductor_world.json, tools/build/conductor_data.py)"
  - "tools/conductor/ (generators of the json data)"
  - "build/KMM_Conductor/scripts/modules/kmm_ws_lut.lua"

depends_on: ["KMM_Gov", "KMM_Native", "KMM_Traces", "KMM_Stock"]
last_verified: 2026-11-23
---
# Conductor

Six files share one namespace table `KMM_C_INT` (KC) and run as segments through `KC._BOOT` once all files are loaded:
Base, Econ, Sync, World, Runtime and the entry file KMM_Conductor.lua (config, `KMM_Conductor.*` export, event registration).

## Purpose
- Factions have wealth, strength, territory and ambition in numbers; they sign treaties, trade, raid, recruit, hide or take towns on their own.
- The player meets the result near him: refugees, columns, wrecked caravans, sieges, reinforced garrisons, price changes (shown through Traces).
- A leader who dies or is captured while his zone is not visible is declared dead or chained in the engine, so vanilla world states follow.
- Relations between factions move in the engine (`setRelation`), campaigns start in the engine (`triggerCampaign`).

## How it works
- Part Base: JSON and serialisation, config, world state `S`, chronicle, event bus (`emit` / `subscribe`), treaties and obligations, town-leader index.
- Part Econ: CORE loop (town stock to conductor), population and knowledge, ROADS (travellers, cargo, memory of the player's roads), ROBBERY
  (ambushes, fence), LINKS2 (links between mechanics: glut, shortage, sacked, contraband, chaos, self events), choice of faction action by
  utility (`choose_action` / `act`: raid, trade, alliance, recruit, hide, capture).
- Part Sync: materialisation. `FactionRelations:setRelation`, `FactionWarMgr:triggerCampaign` (L2.camp), RELSYNC and CORESYNC (read vanilla
  relations and force back into the model), `declareDead` / `setChainedMode` for unloaded leaders, allied squads to the player via
  `RootObjectFactory:createRandomSquad`, equipment by faction wealth (`createItem`, `Inventory:addItem`, `equipItem`; data wardrobe_tiers.json).
- Part World: world step, world v2 (unrest, seed, ore, flows, succession, shards, chaos), GOALS (faction goals, strongholds), WS (world_step by phases
  under the Gov budget), LINKN (town owner change: `KMM_Native.ws_set` of the town-variant states made by tools/streams/ws_own.py). Other modules ask a variant by `KC.WSL.request(town_sid, fid, tag)`; founded sites use it. Signs: `town_variant: ... acted town_variant`, `mine_open: ... acted mine_open`.
- Part Runtime: guarded wrapper (`guarded`, failures to logs/debug.log),
  `on_tick`, `on_hit` (hook `Character::_NV_hitByMeleeAttack`), PERSIST (`on_serialise` / load of the model).
- World loaded (R1, 05.12): the event `PlayerInterface::loadFromSerialise` has not reached Lua since the KenshiLua update of 26.11
  (cause not in its release notes or CallbacksReference; the event is not listed as worker-capable). KMM_Gov keeps one shared list
  (`KMM_WorldLoaded`, `G.on_world_loaded`) and calls it once per world epoch from the first module tick after the load gate opens
  (main thread; also for epoch 0, the first world of a session, which has no gate epoch). The conductor subscriber (`KC.PST.on_epoch`) resets the model, then `adopt_last` takes `state/<currentGame>.kmmstate`,
  else `last.kmmstate`, on the first tick with player characters (prefix, party fingerprint, no future day). A module whose real event
  fires marks its epoch (`G.world_loaded_by_event`) and is skipped. GangFate reset, Bridge recheck and Probe restart use the same list.
  Signs: debug.log `load gate: world loaded: epoch N, k subscribers ran, m already loaded by the engine event`; `loaded via file:<id>
  (epoch load)` / `loaded via last-file` / `no v1 state: epoch load found no fitting file`. Test: tools/test/test_world_loaded.py.
- Data read: rules/conductor_world.json (factions, towns, shards, warlords, roles, sites, throes, vassals), flee.json, outlaws.json, rivals.json,
  campaigns.json, traces.json, wardrobe_tiers.json, relicrace.json.
- Chronicle contract: logs/chronicle.log, TAB separated, one line per event (game_day, event_id, event_type, town_sid, town_name, factions,
  leader, status, text).

## State and switches
- State `S` (about 640 KB) is stored in `gameData.sdata` in parts of 4000 bytes with an index and a save tag (`.kmmtok`); extension slots `S.ext.*`
  belong to other modules (nemesis, outlaws, siege, relicrace, recruitrace). `KC.VERSION = 4` must not be raised.
- Switch: `runtime_off` in rules/features.json (empty now). Save/load stay open under `runtime_off` (T-001 G); only ticks are skipped.
- Feature flags written by tools/build/features.py: `links2`, `traces`, `self` into conductor params; params.materialize.* flags cut single paths.
- Everything is guarded: the first error disables one function, the reason goes to logs/debug.log.

## Known defects and their root cause
- State from the save was never seen restored in game: save/load were closed under `runtime_off` from 19.11. Fixed in d6999f6 (T-001 G): always open,
  parts with index and tag. Not confirmed in game: whether `SaveManager.name` lags one save behind (17.11 quicksave written as "Horus 2").
- Model without engine counterpart (class S in docs/architecture.md): wealth, strength, treaties, roads exist only in numbers; their visible face is Traces.
  Pillar P1 needs the effects to be real engine state (relations, campaigns, town owners).
- Gov timer noise made the conductor throttle on quantisation: fixed in d6999f6 (see Gov).

## Base pact (KC.PACT, docs/ideas/synthesis.md answer 4)
- Data: build/KMM_Conductor/base_raids.json (stream base_raids): per power `key`, `faction`, `state` ("KMM pact: <power>"), `price` (cats), `days`.
  A power's named leaders carry the offer conversation (sids 811000-811999); its paying line takes the cats (DA_TAKE_MONEY) and runs
  scripts/dialogue/kmm_pay_pact_<key>_<cats>.lua (one per purse band) -> `KMM_Conductor.pay_script("pact", key, cats)` -> `pact_sign(key, cats)`.
- Payments arm the taker (economy-map 3): `KC.PAY.credit(fid, cats)` adds cats / `utility.pay_wealth_div` (100) to the model wealth, so wealth_shift lifts gear tier, elite gate and recruits. Callers: the pact scripts, the faction scripts of tools/streams/payscript.py (turf toll, debt repayment, beggars) and KMM_Diplo (paid counter and liege tribute: `pay_credit`); each credit keeps the day in `S.paid[fid]` (the shared pause, docs/ideas/demand-ladder.md). Not wired: starving-bandit demands. Sign: debug log `pay: <fid> took N cats ... wealth +x`, `PAY PROBE` at the first script call, `S.stats.pay_cats`, `pay_n`. "Run lua script" on a paying line is unproven in game.
- Thin towns refill at their owner's pace (economy-map 5): `pop.refill_wealth` poor 0.5, even 1, rich 1.3 times `recover` in KC.town_step_impl; world pop at pace 1 and 8 (test_world_cycle) 0.968 and 0.968.
- Shared pause minimum: `KC.PAY.credit` writes `S.paid[fid]` only when cats >= base_raids.json `ladder.pause_min_cats` (500); a smaller payment credits wealth alone (`pay_n` counts both). `CA.tax_pick` skips campaigns with a world state (`ws ~= 0`) like `CA.pick`.
- Ore claim and ore tax are removed (R3, 01.12; KMM_Ore retired, T-016). Closed paths: `KC.ore_claim` (World), `CA.tax_try` and `CA.tax_pick` (Sync; the `S.ore_tax` cooldown and the `ore_tax` / `ore_claim` events), the three hooks `player_mined`, `town_mined`, `npc_mined` and their functions `KC.PLAYER_MINED`, `TOWN_MINED`, `NPC_MINED`, and the `pact_tax_skip` counter. Kept: the vanilla tax and tribute visits (campaigns of the engine; the pact never gates them), `BASE_ORE` / `ore_motive` readers (return nil without a mine), the `ore_step` vein model. Left dead in other files: the `ore_claim` rumour text (Rumors) and params.ore claim/tax in rules/conductor_params.json.
- Caravan death states (R2, checked 01.12, not built): the model caravans (Guild, Slave Traders) read no world state, and none can be read from Lua. `KMM_Native.ws_get(sid)` returns only the override map of our own states (`ws_set`), nil for a vanilla state: "Longen is alive (player)" 59585, "Kana is alive (player)" 59584, Slave Master Grande/Haga/Ruben/Wada/Market Master "is alive" 1533501-1533505, "All North/South Slave Masters are not alive" 1533690/1533699 are evaluated by the engine (`WorldEventStateQuery::isTrue`, docs/engine/world.md: no registry read from Lua). The one proven way to hear such a fact is the gang-fate pattern: an own data state gated by the NPC's state that runs a script (about 0.55 s per load each, FREEZE GUARD now 151 of 160). Not spent for a rule that stops two model roads; vanilla keeps its own caravans when Longen dies, so the model keeps its roads too.
- `KC.PAY.script("debt", fid, cats)` (debt repayment lines) credits the wealth but leaves `S.paid` alone: a repaid debt starts no shared pause; the log line `pay: ... (debt)` is the sign.
- `KC.PACT.held(fid)` is the one reader (term running, or the shared pause of base_raids.json `ladder.pause_days` after the faction's last `KC.PAY.credit`, kept in `S.paid[fid]`; power not gone or broken; it only reads: no `S.pact` is made by a question; docs/ideas/demand-ladder.md). A held power plans no model raid (the planner skips raid_base) and starts none (action raid_base, also the Traces fallback; CA.base_try) and no ore tax collector ; sign: `S.stats.pact_base_skip`, `pact_tax_skip`. The leader-kill `leaders.player_rel` delta skips when the engine already cut the pair (`KC.vanilla_hit`, `rel_vanilla_skip`).
- The pact gates no vanilla tax, tribute or prayer visit (data rule pact.vanilla_visit_names): the collector of those visits is paid in its own dialogue, so one peace is never paid twice.
- `S.pact.p[key] = {since, until, paid}`; paying again lengthens the term by `days`. The reserved state is set through `KMM_Native.ws_set`
  (only on a difference; same 20 s gap and same hook as turf) while the record lives, and cleared on the term, or when the power's own
  fate says it is gone or broken (KMM_GangFate `gone` / `quiet`: no chief, a broken state). The cats are never given back: paid to a power
  already broken counts as `void` and starts nothing. Phase "pact" of the world step ends records; no new loop.
- Player base only: the states gate the power's territorial hostile campaigns (29), the ones that reach a player's buildings; nothing is
  aimed at NPC bases and nothing at the player. Price and term are the stream's rules (rules/base_raids.json pact.offer.terms).
- Counters `S.pact.n` (signed, extended, expired, broken, void, set, refused) are the KMM_Gov line `pact`. Chronicle `pact_signed`, `pact_ended`.
- Never run in game: the offer conversation reaching the leaders, the paying line's script, ws_set on these states, whether a state at 1
  stops a campaign already under way (only new starts are gated by the data). debug.log `pact: first ws_set ...`, `pact: <key> signed until day N`.

## Signs in save/log
- logs/debug.log: `state saved N parts tag=... name=... currentGame=...`, `loaded via index (N parts)`, `name check ... match`.
- logs/chronicle.log gets lines from the first game days; kmod.py shows changed faction relations and campaigns in the save.
- `[KMM_Conductor]` lines in debug.log; probe `mod_Conductor` ok (not "off").
- `[KMM_Conductor] json decode <file>: N ms, B bytes` once per data file per session (first decode; later loads come from the memo in `KC.load_json`, shared read-only tables). traces.json and outlaws.json are decoded at the end of boot, so the ms line appears at load, not in a game pass.

- World data (`gen_conductor.py`): a town taken off the map (KMM_Cleanup camp, REMOVED town, Crystal City after race_unlink) is no holding and no site;
  a faction with no town, no chapter and no placed squad stays out of the model (Death Watch, Grey Knight, The Lost Black Sanctuary); two towns that
  override each other (Fort Hohen, Harbor of Towns Expansion) are one town, the placed one. Towns of event factions ("not real") and camps stay out:
  ruins and points of interest are `sites`, the rest hold ruin dwellers. Production rows (`rules/town_production.json`) follow with stock.py --production.

## Duplicates
- Revenge, hunts and posters: data (synergy) executes, Nemesis / Outlaws decide who is wanted. One owner per loop.
- Town trade: shoppingecon, FixShoppingWages and vanilla restock (data) against the Stock model (runtime). Stock decides, data executes.
- Relations: vanilla `FactionRelations` are the truth; the model reads them back (RELSYNC) and writes deltas only.
- Relation deltas for events the engine already punishes (the player's lost caravan, a repelled or sacked base): relsync
  notes a vanilla worsening of the pair (`rs.vneg` = day and size; cleared with a new world, ignored when the day went back after
  an earlier save); `KC.vanilla_hit` (window `vanilla_win`, default 2 days) cuts our add_rel by that size (only the rest is added;
  our own writes are read back into `rs.seen`, so they never count as a drop); the memory (`wronged`, `def_bonus`) stays. Sign: `stats.rel_vanilla_skip`. The unattended base keeps its delta.
- Supply to a town in want (`player_sold`, E10, ADR 0016 item 17): a sale into a category below `def_below` warms the town
  owner by `sold_rel_need` 3 for food and medicine, `sold_rel` 1 otherwise, once a day per owner. Sign: `stats.sold_rel`.
- T-010 (3): the native base raid (`CA.base_try`) picks a campaign whose `tech` (player town level, set by "No raids for small bases") is not above the player's
  level (`Town.playerTownLevel` under pcall, else the base value estimate `player_base.tech_value`) and counts every campaign aimed at the player, vanilla
  included (`player_base.vs_player_max`); over the limit the raid is dropped, no Traces copy. Log `base raid X picks tech <= N (engine|estimate)`.
Exit wave 4: a finished building (`hook_b_built`) adds `built_value` to the base value (`hook b_built: ...`, counted; the hook gives no position, so the bonus decays by `player_base.built_decay_day` 1.5 per day). Courier plans without a route count `courier_noplan` (+ `_self`, `_townless`, `_route`).

## Pace and player region (T-015 L3)
- The world model's first step runs on day 0.25 (`first_tick_days`), then every `tick_days` (2, A7 wake); the first big event on day 2 (`first_event_after_days`),
  then every 4 +- 2 days (`interval`). All 8 sessions of 24-26.11 ended before day 13, so the old 10/5/30 timers showed nothing.
- `params.player_region` (radius 60000, `event_mult` 4, `act_mult` 2): `KC.player_xz()` (mean position of the squad, read at most every quarter-day, `KC.PPOS`)
  and `KC.region_w(x, z, mult)` (1 outside the radius, linear to `mult` at the player). `major_event` weights each town pair by it; `acts_phase` multiplies a
  faction's act chance by it (faction centre). No position (offline, no squad) = weight 1; `enabled=false` switches the bias off.

## Cohab floor (T-007 step 5)
- `KC.GL.cohab_refloor` (KMM_Conductor_Sync): once per game day every pair of `cfg.cohab` with an engine relation below 0 goes into dirty_rel; rs_write merges the drift and writes the floor 0. Log `cohab floor N pairs`.
- Neighbours never war (concept P5): `KC.cohab_peace` keeps them out of the war choice (raid, capture, raid for surplus, joint allies,
  betrayal). One debug.log line per pair per session: `war skipped (town neighbours): <a> <action> <b>`.


## Food blocs on the roads (hunger-world 3.4, 29.11, not seen in game)
- In the ROADS caravan plan (`road_plan_impl`, Econ part) food cargo follows blocs, found by faction name: United Cities with the Slave
  Traders, and the Holy Nation. Bloc food prefers towns of the bloc (route score x0.5) and friends (relation 20 or a treaty, x0.6), skips
  hostile non-bloc towns; the Holy Nation sends food only to its own towns. Any food road from or to a town whose turf a gang holds
  (`KC.TF.taker`) is skipped for the old holder, so the gang's existing racket on that food (Stock `tgm.racket`) is the only flow left.
  Swampers, Shek, Shem and other cargo: untouched. Switch `params.roads.food_blocs` (false = off).
- Signs: conductor log `food road skipped: <from> (<fid>) -> <to> (<fid>): hostile|closed|gang` once per pair; road state counters
  `food_skip_hostile`, `food_skip_closed`, `food_skip_gang` (in the save). Prices and famine refugees follow by the existing Stock model.
- Not added (no lever): a rival store is not emptied by a new rule; war is read as relation below 0 (the faction pair has no war flag).

## World cycle (29.11, not seen in game)
- A `hunger_starved` event takes `pop.hunger_death` (2) from the town pop (floor `min_share` 0.25); a town under its base refills at `pop.recover`
  0.01 a day while food holds above `pop.recover_above` 0.6 (above `grow_above` 0.9 it also grows past the base by the old logistic).
- Expected signs (offline proof, docs/ideas/world-cycle.md section 6): world pop 0.95-1.00 of base over two years, a town that falls under half is back over
  half within about 150 days, hunger deaths about 0.7 a day in the whole world at most 6, log lines `town pop under half X` then `back over half X`.

## One food number (30.11, not seen in game)
- Faction `f.hunger` (famine, unrest, revolts, GangFate) is the Stock store deficit `f.food_def` (same stores Tempo meals and refugees read); the city and
  village count is a weight only: `params.loop.food_mix` (default 1) is the store share, and a faction without a store reading keeps the count alone.
- Signs: `famine` events only for factions whose towns show Stock food under about 0.35; offline cycle run: world pop 0.958/0.959 at pace 1/8, deaths 601/539,
  towns under half at the end 3/8, test OK.

## Cohesion links 6 and 8 (30.11, not seen in game)
- `roles.drug_ban` (conductor_world.json, built by tools/conductor/gen_conductor.py) is every faction whose trade culture lists Hashish in ITEMS_CULTURE
  illegal goods (11 factions: Holy Nation, Slave Traders, Shek, the Empire cultures); `flows_step` busts hit dope owners they are hostile to. Sign: `drug_bust`
  events with United Cities, Shek or Slave Traders as `a`.
- Slave raids: chance x(1 + `flows.slave_demand_mult` 0.5 x min(1, n/10)) for a slaver with a fresh `KMM_Tempo.slave_demand()` mark (read under pcall). The mark is
  written only while Tempo `slave_caravan` is on (off by default), so the multiplier stays 1 until then. Sign: `slave_raid` from that faction within the mark's days.
  Telling them (L14): `KC.WAR.backed` lets `slave_raid` and `slaves_freed` through only with `mark = squad` (a Traces column or refugees of the raided side); the model event itself stays in chronicle.log.

## ACTOR: the player's warband (02.12, not seen in game; concept docs/ideas/player-warband-actor.md)
- `KC.ACT` (KMM_Conductor_Runtime.lua), called from `on_tick` once per game day: measures the warband from `KMM_Nemesis.worth` and mirrors the strength
  into `F[player_faction].strength`; keeps `S.actor` (strength `s`, `band`, notoriety `note`, `rv` last pick per faction, `first`) in the conductor save.
  Numbers (bands 5/15/35/70 -> band 1..5, gear tiers by carried value per member, decay 0.97 a day, deed weights, rival gate) live in `KC.ACT.DEF`;
  override `params.actor`, switch `params.actor.enabled`.
- Notoriety: `deed` events with `by_player`, `leader_killed`/`leader_captured` with `by_player`, and `trace_ko` hook events (KMM_Gov trace drain) whose attacker
  matches a player character id (`KMM_Native.trace_id`, first call under `KMM_Gov.probe_call("trace_id_pc")`, ids cached 30 s within a Gov epoch).
- Rivalry: band >= 3 or notoriety >= 20, chance a day, cooldowns: a hostile faction in the player region (no treaty, no held pact, raid weight of its ambition x
  power ratio, the weak only when wronged) emits `actor_rival` (journal); KMM_Traces turns it into an assassin order `rival_squad` aimed at the player.
  Nemesis shortens `grow_days` by the band. Read API: `KMM_Conductor.actor()`, `KMM_Conductor.actor_band()`.
- Signs: KenshiLua.log `[KMM_Conductor] actor player: strength S band B notoriety N (n .. skill .. gear tier .. money ..)` once per game day (`not measured: ..`
  = no worth read); `actor player: first decision rival by <fid>` once per save; Traces `assassin order: <fid> (rival_squad)`; a lock state/probe_trace_id_pc.lock
  after a session = trace_id on a player character crashed.

## Faction wants (02.12, not seen in game; concept docs/ideas/faction-goals.md)
- Every faction of the model has an ambition from its lore and data (`AMBITION` in gen_conductor.py); survival stays for hunted remnants, hermits,
  refugees, captives. A record with no squad, no member, no relation from any faction and only spawner residents in its towns is no actor
  (Character Spawner); the generator prints `technical record left out: <name> - <proof>`.
- GOALS names the want: `KC.GL.want_target` reads the target (town, camp, ruin, enemy faction) the goal kind points at. Cost: one read per goal set
  (a few a faction a season), nothing per tick.
- Signs: `[KMM_Conductor] goal <faction>: <want> -> <target>` once per faction and want; `goal <faction>: acted <lever> -> <target>` once per faction and
  lever (column, ambush, vcaravan, vexpedition) when an act that counts for the goal reaches a Traces lever; counters goal_logged, goal_acted.

## No acts (playtest 04.12, docs/ideas/open-world.md)
STORY (the turnover quiet -> scramble -> crisis -> ashes -> forge) is deleted with `params.story`, `act_base` and the act weights
of KC.GL.pick. The params are the base values from day one; chaos, famine unrest, shards, succession and treaties react to the
world state at once. Succession (non-fate powers): the crisis ends when the strength is back to `s0` (`succession.end_share`
0.95) and the power is fed; `succession.days` is only the cap. Passive sign: no `The age turns` event,
no `S.story` growth (the old table in a save stays unread).

## A7 wake numbers (04.12, ADR 0018)
The world speeds up by number only, on existing levers (rules/conductor_params.json): `interval` 4 +- 2 days, `utility.act_chance` 0.3, `tick_days` 2,
`chaos` crisis_threshold 1.5 / cooldown_days 40, `player_base.raid_cooldown_days` 20, and a `campaign` block (p_raid 0.3, fac_cooldown 10, world_max 6; the json
table replaces the Lua default whole, so all keys are listed, sdir falls back in code). KMM_Siege `start_chance` 0.6; KMM_RelicRace `relic_cd` 1e9 (a taken relic
is never cleared: the world's relics are finite; the champion still carries a fresh copy by createItem, no path to move the real item exists in the module).
Greenskin Warband spawn weights 20 each in rules/streams/relics.json; Da Stompin' Boyz (third-party squad) gets weight 20 in Skinner's Roam through relics.json spawn_ref_weights (was 2).
Hunt start chance 30 % (rules/synergy.json hunts.trigger.campaign_chance). Signs: more `act` / `major_event` lines per week in the Conductor log, `acted champion` once per relic.

## C8 merge: who writes faction relations (audit 04.12, docs/final.md C8)
Engine writes of ours (a read is not listed). Counted in the plugin sources of this tree.
- `KMM_Conductor_Sync.lua` `KC.GL.rs_write`: `fa.relations:setRelation(fb, nab)` and the mirror `fb...setRelation(fa, nba)` (delta write: core value
  + (model target - `S.relq`)), or the absolute pair write when the core cannot be read. Runs from the `dirty_rel` queue; it is the only
  place the model reaches the engine. First absolute write of a pair = world seed.
- `kmm_bridge.lua` `help_step`: `E.relations:setRelation(A, before - want)`, one direction, a sworn enemy of the helped power turns colder to the
  player's faction (caps `cap_deed`, `cap_pair`, `floor`). On the queue, once per help deed.
- `kmm_bridge.lua` `ripple_step`: `af.relations:affectRelations(actor, et, rmult)`, an ally of the victim hears of the player's attack (the engine's own
  formula, scaled to `cap_pair`). While it runs `KMM_Bridge.busy()` is true and Deeds ignores the echo.
- Not writers: Diplo (`kmm_diplo.lua` reads `getFactionRelation` only; its pact and envoy talk goes through `KC.PACT`, Base); the pact dialogue scripts
  (text and a payment line, no relation call); Deeds (hook reads `affectRelations`, then emits the bus event `deed`); Probe (reads).
- Model events (Base treaties and betrayals, Econ raids, robbery, caravans, fences, bases, branches; World, Siege fallback, Nemesis title and debt word, the
  Conductor API `c.add_rel`) all call `KC.add_rel` -> `KC.set_rel` -> `dirty_rel` -> `rs_write`. So the model already has one write path; the "five
  writers" are in fact two engine writers (Sync, Bridge) and the engine's own formula (callback).
Merged mods (data, not changed by us): "Not lowering relation by battle" (importance 0 on part of the characters: no engine drop for battles and capture),
"More Respect for Healing" (engine raises on healing), "Faction Relations - Law and Order" (start values, 175 pairs, see stream-behavior.md "Relation owners"),
"Strategic Ambiguity" (a dialogue; any relation change in it is the engine's own). Counts of characters per mod were not re-read from the merged data in this run.
Same pair, same event:
- Model add_rel against an engine drop of the same cause: `vanilla_hit` (window 2 days) cuts it at 5 sites (player caravan lost, base repelled, base
  unattended, caravan rel, player leader rel). Where mod "Not lowering ..." removed the engine drop, `vanilla_hit` sees none and the full add_rel stands: no
  double count and no hole. Sites without the guard have no engine twin (raids between NPC factions, contraband, fences, title/debt fame, treaties).
- Bridge help `setRelation` is one-sided and not read back into `rs.seen`: the next RELSYNC read merges it into the model as a vanilla delta (correct,
  no double) and records it in `rs.vneg`, so a Conductor add_rel on the same pair within 2 days was cut by up to `cap_deed` 4 (fixed by `rel_delta`, below).
- Bridge ripple: engine formula, merged by RELSYNC the same way; capped per pair by Bridge. No second drop by the model for the ripple.
- Found no double count that is a defect. Not mechanical, left: Bridge help writes one direction while Sync writes both (asymmetric engine pair is
  merged as a symmetric model delta; a policy, not a bug).
Done (C8 stage 2): `KC.rel_delta(a, b, dv, why, one_way, engine_fn)` in Sync is the one write path for changes made outside the model. It reads the pair
(merging a pending engine delta), writes core + dv (one_way: a>b only) or runs `engine_fn` (the ripple's affectRelations), reads the result back,
absorbs it into the model and books it into `rs.seen`: RELSYNC does not merge it again and `rs.vneg` is not set, so a model add_rel on the pair
is no longer cut by a Bridge drop. Bridge `help_step` and `ripple_step` call it through `KMM_C_INT`; they fall back to the old direct call
only when the conductor is absent, has no pair, no core read, RELSYNC off, or the call fails. Counter `stats.rel_delta` (model moved by such a write).
Unproven in game; the ripple through `engine_fn` still uses the Bridge cap logic unchanged (no number changed).
Sign: RELSYNC lines in the conductor log; `bridge help:` / `bridge ripple:` lines in the Bridge log.

## D merge: town capture and far outcomes against existing state chains (audit 04.12, docs/final.md D1, D2)
Data read from the merged set (rules/ws_own_ids.json, tools/streams/ws_own.py candidates, rw_world.owned_towns); code not changed in this run.
Why no redirect: `KMM_Native.ws_set` accepts only own sids `<n>-KMM_*.mod` (KMM_Native.lua:6, plugin whitelist; refused call = false). Every
existing variant chain (vanilla, rebirth, Kaizo, Reactive World, Side Quest) is keyed on `NPC is / NPC is NOT` states of named uniques
("Tengu is alive", "South Hive Queen Dead", "Reavers control Heng"). To flip them the model would have to override a state that campaigns,
dialogue and spawns also read (the 45-state side effects of before 16.11, ws_own.py header). So the existing chain is reused as DATA (our
TOWN variant is a clone of the best existing variant of that town and owner, `src` in rules/ws_own_ids.json) and only the gate is ours.
Pure redirect to an existing state: none found; this is a plugin whitelist fact, not a data gap.

### D1 per town (306 model towns, World.lua LINKN `KC.WSL`, LUT kmm_ws_lut.lua)
| Class | Towns | Lever today | Existing chain | Decision |
|---|---|---|---|---|
| Pair, variant linked | 75 towns, 233 registered pairs over 105 towns (30 below are unlinked) | own WS -> own clone TOWN (World:1751-1960 `ws_set`, `request` World:1466 on founding) | clone of the existing variant: rebirth 26 + Kaizo 14 + 8 both, Holy Villages 5 (+Meridin), Holy Mines 3 (Busted Wall, Pale Hill, Salvation), Leviathan Ronin 3 (Airnagard, Fluorite, Hilt), Rusty Raiders 3 (+Okran's Shield), Side Quest 2 (Gatherer Village, Settled Nomad Village), one each Towns Expansion (Skyscrap), Resort Island, Bounties Galore (Barcrest), MEGA patch (Tyr's Outpost), Settled Nomads, Dark Hive (Dark Reaver Tower), Exile Camp, Waystation Ruins | ours stays: the chain exists as data only, its states are NPC-life states we may not set |
| Pair, RW-owned | 30 towns (Southern Hive, Squin, Distant Hive Village, Mongrel, Holy Farm x2, The Hub, Holy Military Base, Holy Mines, Admag, Catun, Hive Village, Tiny Settlement, Rebel Base, Ruined Holy Outpost, Dust King Tower, Tower Of Ninjas, Berserker Village, Flotsam Safehouse, Flotsam Village, Ghost Village, Shek Ruins, Narko's Trap, Watchtower, Fort Simion, Sho-Battai, Drin, Southern Hive Village, Brink, New Kralia) | none: ws_own.py:build skips the link (`ws_own_unlinked_rw`), the LUT has no row, `has_variant` false | RW override chain (queen dead / Esata alive states) | RW governs; the model owner is not shown in the world. Already the redirect |
| RW-owned, no pair | 36 of the 66 RW towns | none | RW chain | same, nothing of ours |
| No variant at all | 150 towns (camps, waystations, ruins: no override chain names a model faction) | none: town flags only in the model | none in data | listed, no lever (would be an invented variant) |
Unproven in game: `ws_set` on our states (state.md), so every row above is still model-only until `acted town_variant` is seen.

### D2 far outcomes (exit-audit.md:18, 248-250, 305-307)
| Outcome | Existing expression | Settable? | Decision |
|---|---|---|---|
| Far capture / capture_free | rows of D1 | own WS only | as D1 |
| Far war, raid (relation drop and news line) | Traces war column near the player; engine campaigns (`triggerCampaign` Sync:120) | lever exists near the player only | far stays a relation; unknown on unloaded zone (probe in exit-audit) |
| Convert (relation step to a neighbour) | none: nothing changes hands | no | stays NONE, no state names it |
| Slaver victim town | Anti-Slaver campaigns on ws "player ally"; slave caravan templates (Tempo) | `player ally` is a shared state, refused | no lever; the slave_raid ends in Tempo slave_caravan and refugees |
| Far leader killed or captured (model) | homeless spawns / nests gated by `X dead` states | shared NPC-life states refused | BUILT (D2 twins below): twin spawn on an own fallen state |
| Far Fates statuses (defect, wounded, enslaved, jailed) | `setFaction` RecruitRace, veteran template, slave cage (Fates:445-571) | near the player only | far stays a status |
Rows that need a number or a new record: none of the far-fate or war rows; they stay as listed.
Passive sign: none new; `town_variants`, `ws_own_unlinked_rw 30`, `ws_own_pairs` counters of the elite stream report. Load cost of this change: 0 calls.

### D2 twins: far leader fall opens the mods' own successor spawns (built)
Measured on the merged data (ctx.M, late Reactive World excluded): 329 gated homeless or nest spawns; 145 need a fallen leader (v0 of the `world state`
ref flips the meaning: 185 refs ask "not"); 63 distinct leaders; 29 are conductor town leaders (`leader_sid`, 99 town pairs). GangFate leaders are not a
second source: GangFate reads the engine's own leader states, so its falls are already real.
Built: `ws_own.fall_twins` (stream elite, switch `rules/streams/elite.json` own_ws.fall_twins.enabled): a spawn with a single-NPC dead gate on a tracked
leader is cloned (same squad, same weight, same biome groups) with the gate replaced by the own state `KMM fall <leader>`. Result: 70 twin spawns, 188
biome links, 28 leaders. Sids in KMM_Elite.mod: 960001-960099 states, 960101-960999 twins, numbered by the append-only registry rules/ws_fall_ids.json (a data change never shifts a saved sid). Left alone: states that bundle
several NPCs ("All North Slave Masters are not alive", "Phoenix, Seta and Valtena are not okay"), multi-clause states, Reactive World's own spawns.
Runtime (`KC.WSL`, World.lua falls_pass, table `L` of kmm_ws_lut.lua): the state is open while the model holds the fall and the engine NPC lives
(pending far kill or capture, or a resolved capture); when the leader is really dead (materialized or real) it closes and the mods' own spawn takes over.
Switch `params.ws.fall_twins = false`. Counters: `fall_twin_spawns/links/leaders` (stream report), `ST.fall_open/fall_close` (W.stats), gstat `fall_twins`.
Load cost: 0 engine calls per load without a fall; per day at most 28 table reads, one `ws_set` per opened state.
Passive sign: `fall_twin: <leader> fell far away, twin spawns open on <sid> acted fall_twin`. Unproven in game: `ws_set` on our states (state.md); a captured
leader keeps the twin open (whether the mods' own "not ok" state also opens for a prisoner is not known, so both may spawn).
