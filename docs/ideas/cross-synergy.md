> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Ideas: cross-synergy (brainstorm of 29.11, playtest word)

Front: links between mechanics that already exist, so that one thing in the world changes another and the player can read
the chain from what he meets. Single systems (combat, economy, factions, NPC life, ecology, bases, law, lore, races) have
their own files; here only the connections count. Nothing is built. Read of: docs/concept.md, ADR 0003, 0006, 0008-0013, the
refused list, docs/vanilla/map.md (section 13 and 14), gameplay-pipeline.md ("how the mechanics feed each other" and "where the
chain breaks"), docs/vanilla/check/our-changes-vs-map.md, npc-connections.md, docs/engine/npc-control.md, the module files and
the LINKS2 block of KMM_Conductor_Econ.lua.

Tags: [data] a vanilla record or data stream does it; [doc] read in the files or docs, not seen in game; [guess] my inference,
needs a check in the data before it is a task. Effort S/M/L, value 1-5. "Proven" follows docs/engine/npc-control.md: a lever is
proven only where a save or log shows it; a proven assignment is not a proven behaviour.

## Shared rules for every chain
- One chain, one event in the conductor chronicle with its own text; Rumors already carries chronicle lines to bars, so each
  chain has a spoken face for free. Each chain also needs one thing the player can meet without reading anything: an empty
  shelf, a wreck, a column, a gang, a corpse line (the audit of 24.11 found 1 of 18 world events reached the player; a chain
  with no meetable herald is not worth building).
- Frequency: a cap of live squads, a cooldown per town and per chain, and the existing player-region weight
  (`player_region`, event_mult 4). No chain is meant to fire every day; "per game month" is the aimed scale.
- Same law for all: no squad exists for the player; what a chain spawns is persistent and runs vanilla packages (concept rules 1, 2).
- A chain reads vanilla or model state and pulls a lever; it never changes the player's settings or his squad's own numbers.
  Where a chain can touch the player's side, the risk line says ASK ALONE.

## What already links (do not rebuild; read from conductor docs and LINKS2)
- Stock glut -> raid for the surplus and a town price discount; shortage -> trade treaty or caravan; sack -> unrest in the loser's
  other towns; contraband bust or run -> relation drop with the Holy Nation branches, source becomes a raid target;
  retreat or surrender of a squad (Self) -> small loss of strength and morale of its faction; chaos pick by cause (war, famine,
  excess, intrigue).
- Hunger of a faction (model) -> famine event -> unrest in its towns -> revolt; a town whose food stays low sends refugees to a
  fed friendly town (`famine_refugees`); Traces draws them on the road.
- Siege -> store cut x0.4, caravans turned back, extra food and medicine loss; lost caravan -> price x1.3 for 10-14 days;
  racket -> x1.1; a passed herd -> cheaper meat and hides.
- Boss dead -> revenge and ladder campaigns, remnants, survivors in bars; Nemesis, Outlaws, Fates, Veterans, RecruitRace.
- Missing as a LINK (the parts exist, nothing connects them): famine -> roads; herds -> hunger; refugees -> hunters; beasts ->
  trade routes; war -> prices outside the besieged town; battle -> medicine and limbs; bounty line -> the hunter on the same road.

---

## 1. Hunger turns into starving gangs on the roads [data][doc]
- Trigger (readable): `famine` event (faction hunger above 0.45), `stock_shortage` with category food, or town food level under
  0.35 for 6 days (the same numbers the refugee code uses).
- Effects: Traces requests a persistent squad of the "Starving" / "Hungry" bandit templates (money 0-15, malnourished, C16 and
  C17 already exist) near the roads of the starving town; they take the "KMM hold the road" package (R7, a vanilla looting patrol
  with Hold position; hold and release work in game). Caravans of that town lose cargo more often (ROADS `road_lost`). Closes the
  loop of ADR 0010: hunger -> starving and looters on the roads -> fights -> loot -> food. Reverse: when the town's food level
  recovers, no new gangs; living gangs stay (no despawn lever), so the cap is what bounds it.
- Player sees: ragged gangs on the roads around a hungry town, not around fed ones; the town's shelves thin, bread dear; bar talk
  "the granaries of X are empty"; [guess] a starving gang takes food and leaves a beaten traveller alive (what the looting package
  takes first is not checked).
- Frequency: one gang per famine onset, then at most one per 10 game days per town, at most 3 live; only inside the player-region radius
  (otherwise the model keeps the number only).
- Risk: low; weak foes, no new package. Defeat of the player's squad by such a gang follows the same law as any other
  defeat; no change to the player's side.
- Passive sign: Starving-named platoons in the save near a town with a famine line in chronicle.log; stock.log shortage line.
- Gate: 1 ok (map section 5, npc-behaviour "starving squads"), 2 ok (feeds the hunger-to-fight loop, GP 2 and 4), 3 not there
  (no vanilla link town hunger -> roads), 4 ok, 5 NPC side, 6 own system, 7 Traces request (proven spawn). PASS.
- Effort S-M. Value 5.

## 2. The herd cycle feeds or starves factions [doc][guess]
- Trigger: `herd_hunt` and `herd_move` (Herds, a 30-day cycle through four points); a faction whose territory the herd missed for
  a whole cycle.
- Effects: model only. Half is there [doc]: Herds raises the food on the shelves of passed towns, and faction hunger is
  (consumption - production) / consumption plus 0.35 of the store deficit `food_def` (Conductor World), so a herd already
  eases hunger a little. Missing: the other side, a cycle with no herd over a faction (a small deficit step). With it,
  famine follows the animals too, and drives chain 1 and the famine -> unrest -> refugee chain.
- Player sees: after a herd passes, a town's bread and meat cheapen and its roads clear; where it never comes, the opposite.
  Hunters on the herd route (already spawned) now have a reason.
- Frequency: once per herd cycle per region; nothing new spawns by itself.
- Risk: low. No herd term of its own in the hunger code; whether the shelf rise is large enough to move `food_def` is unread.
- Passive sign: stock.log food level of a town before and after `herd_hunt`; chronicle famine onset near a herd gap.
- Gate: 1 ok (hunger map 5, beasts keep biomes M14), 2 ok, 3 ok, 4 ok, 5 NPC, 6 ok, 7 model. PASS.
- Effort S. Value 3 (but it is the cheap way to make chain 1 breathe).

## 3. Famine travels along the refugee road [doc]
- Trigger: `famine_refugees` arrival at a fed town (the number is moved from source to destination by `KC.relocate`).
- Effects: the cascade already exists in the model: food demand in Stock follows `pop / pop0` (clamped 0.3-1.6), a
  destination must have food 0.8 or more and under 1.3 of its first population, and a town that later starves becomes a
  source. Missing is only the link the player can read: remember who arrived, and let the next famine line and the bar talk
  name the cause. No new demand term.
- Player sees: a refugee column heads for a town and a month later that town's shelves thin; bar talk follows the road
  ("Hunger followed them to Y").
- Frequency: at most one cascade step per town per 30 days.
- Risk: low; model. A cascade can spread without end: the existing floor `min_share` 0.25 of the first population stops it.
- Passive sign: chronicle sequence famine (A) then famine_refugees A->B then famine (B) inside 40 days.
- Gate: PASS (map 5, 14; loop food -> squad size). Text on an existing mechanic, so low rank (ADR 0008). Effort S. Value 2.

## 4. Refugees are prey; people become goods [doc][guess]
- Trigger: a refugee group (famine, town captured, revolt: `REFUGEE_FROM` in Traces) on a road with a slaver, cannibal or bandit
  faction within reach.
- Effects: the hunter squad takes the refugee squad as prey (Traces `prey` already picks the weakest loaded NPC squad hostile to
  the hunter and skips animals); outcome by the engine's own fight. A won fight leaves the refugees carried or chained by the
  hunters' own tasks (slaver packages: capture, cage, carry); in the model, `slave_raid` raises the slavers' strength and
  Anti-Slavers' grudge. Famine-struck towns of slaving cultures also see a slave caravan (`trade_for`) buying.
- Player sees: a refugee column on the road, later its wreck or a cage in a slaver camp; a rescue he may choose, or not. The
  poor are goods in this world (ADR 0009 "people are goods").
- Frequency: at most one hunt per refugee group, 25-30 %, never in the first game days (the player's start must not show it
  to a Castaway at the gate); cooldown per hunter faction 20 days.
- Risk: the attack of a spawned hunter on a target is a proven assignment, but "attack not observed" (npc-control 1.2); the fight
  is between NPCs, the player may walk into it (his own choice). No ASK ALONE. Unverified part: whether captured refugees stay
  alive in the save.
- Passive sign: save: refugee-named platoon with members "chained/carried", or a slaver platoon with extra captives;
  chronicle `slave_raid` after a `famine_refugees` line.
- Gate: 1 ok (map 4 and 8 "who finds you", NB), 2 ok, 3 ok, 4 ok (not surrender or mercy), 5 NPC, 6 ok, 7 Traces. PASS after one
  proof that a hunter on a target attacks.
- Effort M. Value 4.

## 5. A beast plague closes the road [doc][guess]
- Trigger: `herd_pred` (predators follow the herd) or `predator_nest` on a road section that a caravan route uses (ROADS).
- Effects: the section is marked closed in the model for 8-14 days: caravans turned back (the same ROADS mechanism as a siege),
  the towns that depend on that route lose a category of goods (Stock shortage), prices follow by the existing shortage and
  caravan-lost links. Near the player: the predator pack sits on the road (biome spawn plus an existing nest; no new spawn is
  needed, only wreck and bodies of the lost caravan via Traces).
- Player sees: an empty stall category (no metal, no medicine) for two weeks, a caravan wreck with beasts on a known route, bar
  talk "the road to Z is closed", a gap the player's own carriers can use or die in.
- Frequency: one closure at a time per region, 8-14 days, cooldown 30 days per section.
- Risk: low; the player's carriers on that road are in danger like anyone else (same law). No settings touched.
- Passive sign: chronicle `caravan_lost` plus `herd_pred` on the same section; stock.log shortage on both ends.
- Gate: 1 ok (beasts hunt weak, NB), 2 ok (trade), 3 ok, 4 ok, 5 NPC, 6 ok, 7 model plus Traces. PASS.
- Effort M. Value 4.

## 6. The escort arms race on roads [guess]
- Trigger: two or more `caravan_lost` on the same route inside 30 days.
- Effects: the route's caravans from then on get a guard squad of the origin town (tier up by the town's wealth tier) for 40
  days; a nest on that section now meets a stronger caravan, the nest fight gets a chronicle result (`predator_cleared` or
  `waylay_repelled`, both exist). The loser side's strength drops (nest) or the route closes (chain 5).
- Player sees: caravans with escorts after robberies, and bigger ambush squads on busy roads; hired mercenaries walking with
  traders (vanilla mercenaries do escort, map 14).
- Frequency: one escalation per route per 40 days.
- Risk: [guess] the escort must walk the caravan's route; Traces can set a target town on spawn (proven), "walk beside" is not.
  A guard squad walking the same target town with the same speed is the fallback. Medium chance it drifts apart.
- Passive sign: save: guard platoon and caravan platoon with the same target town; chronicle repeated `waylay_repelled`.
- Gate: PASS after research of how the vanilla trade caravan defines its guards (data: caravan squad templates). Effort M. Value 3.

## 7. The war ring: shortage around a war, glut after it [doc][guess]
- Trigger: `siege_started`, `attack_repelled`, `base_raid` and campaigns in the model; war end (`siege_lifted`, `town_captured`).
- Effects: during a war, Stock moves weapons, armour and medicine out of the neighbours too, in a ring of the two nearest towns
  (today only the besieged town loses its store); at the end the winner sells or loses spoil: a one-off glut of weapons and armour in
  the neighbour's fence and smuggler stock (the `loot_sold` and `black_market` events exist), cheaper for 10 days.
- Player sees: during a siege, nearby towns sell fewer swords and dearer medkits; after it, used battlefield gear at the fence
  for less, so a trader reads the war and earns on it (breaks of GP 8: trade thin).
- Frequency: one war ring per siege; one glut per war end.
- Risk: low. Prices change for the player as for everyone: market, not his settings.
- Passive sign: stock.log weapons and medicine levels of the two neighbours during a siege, then a glut line after it.
- Gate: PASS (map 6, GP 7). Effort S-M. Value 3.

## 8. After the battle: wounded, medicine, limbs [guess]
- Trigger: `attack_repelled`, `siege_progress` assault, a loaded fight that left bodies (Deeds counts: attack, win, kill, capture).
- Effects: Stock takes the medicine of the nearest town down by the number of the wounded; the surgeon and limb dealer of that
  town carry more prosthetics for 20 days (items go to shops by `hasRoomForItem`, proven path); Veterans already seat maimed
  survivors in bars, so the limbs match the maimed. The player's own limb price follows the market (C7 lowers a heavy-penalty limb).
- Player sees: after a siege or a big raid the medic shop is empty and the limb stall full; maimed veterans sit in the bar;
  limbs are the war's by-product, a "bodies on a market" line of ADR 0010.
- Frequency: once per battle; cap 1 per town per 30 days.
- Risk: low; it changes what the player can buy, not his numbers. [guess] limb items in vendor lists need a data check (which
  vendor holds limbs in a given town).
- Passive sign: shop inventory read near a town 3 days after a siege (save of a shop crate), stock.log medicine drop.
- Gate: PASS (map 4, GP 4 "limbs lost -> prosthetics -> cats"). Effort M. Value 3.

## 9. Deserters and desperate recruits in bars [guess]
- Trigger: a faction's morale below its floor (`l2_selfhit` lowers it on each retreat), `faction_decline`, a lost war.
- Effects: Veterans-like path: a few of that faction's fighters appear in bars of neighbouring towns as recruits, with the
  home faction's gear and an engine bounty from home (law front, ADR 0013); a hungry town's bar offers lower-skill hungry hands.
  Recruit price is static data (`DA_TAKE_MONEY`), so the change is who is there, not what they cost.
- Player sees: a "deserter of the Z" in a bar, who may bring a hunter after him (the bounty), unlike the clean bar recruit.
- Frequency: at most one deserter per faction decline event and bar; cooldown 30 days.
- Risk: a recruit joins the player's squad: that is the player's own choice; a bounty hunter at the player's door is the law of
  the world. Not ASK ALONE as an event; asked alone only if the hunters' reaction is aimed at the player's squad.
- Passive sign: save: bar character with a bounty and the gear of a faction at war; chronicle `veteran_settled` with a morale line.
- Gate: PASS after a data check of how survivors reach bars today (living aftermath row, T-023). Effort M. Value 3.

## 10. Unrest and the racket feed each other [doc]
- Trigger: `f.unrest[town]` level (model; set by famine, sack, succession) against Outlaws' choice of which town to shake down.
- Effects: Outlaws picks towns by unrest level (weak order raises the racket's yield); a racket in a town adds a small unrest step
  each cycle (so a town can tip into revolt by crime alone); a town whose unrest is above 0.6 shows the racket package 5504
  (stream behavior) at its edge. The two loops (law, hunger) become one: hunger -> unrest -> racket -> price x1.1 -> hunger.
- Player sees: in famine towns the shopkeepers pay, gang marks and posters of a named criminal appear, prices tick up; a town in
  order stays clean.
- Frequency: model steps only; the racket's own cooldowns apply.
- Risk: low. Outlaws is P4 and P5-sensitive: the racket stays at the walls (ADR 0004), never inside.
- Passive sign: chronicle racket line on a town whose famine line is recent; `revolt` after a long racket.
- Gate: PASS (map 8, GP 8 and 12; ADR 0009 "own skin first"). Effort S. Value 3.

## 11. Robbery ledger: the crime line brings the hunter on the same road [doc]
- Trigger: each robbery by an Outlaws gang (`caravan_lost`, `waylay`, `theft`, racket) adds to that criminal's native bounty;
  the road hunter's line is above 35000 for an attack, 4000-35000 for a leader at a 50 % line (ADR 0013 facts).
- Effects: bounty growth is tied to the count and size of his crimes, not to time; at the hunter line a hunter squad is
  requested near the road section where he works (Traces `bounty_hunt`, assignment proven, attack not seen); the outcome goes to
  chronicle and the poster list changes (a fallen outlaw is replaced by a new name, exists).
- Player sees: a gang that grows by robbing, then a hunter column on the same road a week later, later a rumour "X's head was
  sold at Y".
- Frequency: one hunt per criminal per 20 days.
- Risk: low for NPC against NPC. ASK ALONE only if the same line is switched on for the player's wanted squad (ADR 0013 stage 1
  already routes this to the playtest word).
- Passive sign: chronicle `caravan_lost` x N for one name then a hunter platoon in the save with the name as target.
- Gate: PASS; overlaps the law front (ADR 0013 stage 1), so this is a link only: robbery -> bounty -> hunter. Effort S given
  stage 1. Value 3.

## 12. A siege ends by hunger, not by a fixed count [doc][guess]
- Trigger: a running siege (3-7 days, `s.cut`) with the besieger's and the town's food levels.
- Effects: the besieger's food stock falls during the siege (an army eats); a well-fed side finishes the assault; a starving
  besieger lifts the siege (`siege_lifted`), a starving town opens its gate or falls (outcome by `currentPhase` mapping
  stays: VICTORY 3, RETREATING 2). The outcome is explained by the same food numbers that Stock and the famine code use.
- Player sees: sieges that end sensibly (the stronger or better-fed side wins), and the rumour says why ("they ran out of bread").
- Frequency: bound to the siege cap (at most 2 live, cooldown 30 days per town).
- Risk: low; model only. Fallback roll path remains for no campaign.
- Passive sign: chronicle siege lines with a food reason; stock.log food levels at both ends.
- Gate: PASS (map 14; siege outcomes in FW 7). Effort S. Value 3.

## 13. The front gradient: who walks the road depends on the nearest war [doc][guess]
- Trigger: the distance from a road point to the nearest running war, siege or raid in the model (the same `region_w` style
  function that weights the player region, applied to wars).
- Effects: Traces picks the tier T0-T3 of columns and patrols by the faction's wealth tier today; add a front term: near an
  active front the roads of both sides carry more T2-T3 squads, far from any war T0-T1. It is the state of the world, not the
  strength of the player, so ADR 0012 and the refused "scaling to the player" are not touched.
- Player sees: geography of danger: near a siege the roads carry armoured columns and the player learns a front by who walks;
  far in quiet land the roads are the ordinary beasts and bandits; the XP curve (5/30) rewards the brave who walk near the
  front and survive (P4 sign: skills rise after fights with stronger squads).
- Frequency: no new count of squads; only the tier mix changes.
- Risk: low; "stronger squad on the road" is as a vanilla spawn table would give. Does not follow the player's wealth.
- Passive sign: save: tier mix of road platoons by distance to a siege in chronicle; combat skill growth per game day (state.md).
- Gate: 1 ok, 2 ok (map 2 and 12: stronger opponents train faster; GP chain break 2), 3 ok, 4 ok, 5 NPC, 6 ok, 7 Traces data. PASS.
- Effort S-M. Value 4.

## 14. Relics move power [guess]
- Trigger: a RelicRace success (a champion squad carries a real relic) or its loss to a rival.
- Effects: the carrying faction's strength rises by a step while the champion lives and falls when he dies (the item goes to
  whoever kills him); a faction with `elite_hunger` (cannot mend relics) stops sending expeditions; a hungry or warring faction
  sends none, so the relic expeditions follow the world state instead of a clock.
- Player sees: a faction that holds a famous relic is stronger on the map; a champion squad is a real prize that rivals chase;
  the chronicle says who carries it.
- Frequency: expedition rate per faction by state, at most the current "every few weeks" rate.
- Risk: low. Read: a failed expedition already costs its faction strength; a success only names a champion; no hunger or war
  term was found in KMM_RelicRace.lua.
- Passive sign: chronicle relic lines gated by war or hunger; an NPC-held relic changes hands in the save.
- Gate: PASS after reading; relics by place (concept rule 6). Effort S. Value 2.

## 15. Hungry neighbours raid the food [doc] ASK ALONE
- Trigger: a faction with hunger over the famine line within reach of a food-rich settlement (a town store, a caravan, the
  player's base with farms).
- Effects: `raid_surplus` (today for a glut between factions) picks the same neighbour for a raid; where the target is a player
  base, the raid is the faction's own vanilla campaign, chosen and timed by the world state; the raid size stays the
  campaign's own (ADR 0012: no copies scaled to the base; the vanilla field that keeps strong campaigns from small bases stays).
- Player sees: raids that have a visible reason: the starving neighbour of the farm; they stop when the neighbour is fed (a
  trade, a herd), which is a lever for the player to pull by trade, not a scaling to him.
- Frequency: bound by campaign cooldowns and the raid option the player sets.
- Risk: touches the player's base and the raid frequency setting: ASK ALONE, with no value proposed.
- Passive sign: chronicle `raid_surplus` against a base's faction after a famine line of the raider.
- Gate: 1 ok (GP 12), 2 ok (base -> raids), 3 the raid frequency option exists, 4 ok, 5 ASK ALONE, 6 ok, 7 model. HOLD for the word.
- Effort S. Value 3.

## 16. A late money sink: wealth draws tribute and racket [doc][guess] ASK ALONE
- Trigger: the player's cash and base value read from the save (the Diplo tribute logic already reads "the player's money").
- Effects: a faction that is strong, hostile to nobody near, and with a `tribute` or `ally_help` path asks tribute in dialogue
  (exists) at a rate tied to the player's town level and the faction's strength; the racket of Outlaws may shake the player's
  town as it shakes NPC towns (same law); a taxman visit is the vanilla event (map 10).
- Player sees: money pulls attention, as in a real city: the rich pay tribute, the rich buy peace. Answers the chain break
  "money has no late sink" (GP 1) with a cost and a consequence, not with a price tag.
- Frequency: one demand per faction per 60 days; refusal leads to the existing tribute and raid ladder.
- Risk: touches money and the squad's safety: ASK ALONE, never inside a long plan. No value proposed. A demand sized by the
  player's town level or cash sits close to the refused scaling to the player and to ADR 0012: the question must say so, and
  the same rule must size the demand on NPC towns.
- Passive sign: save: tribute lines in Diplo log; relation drift after a refusal.
- Gate: 1 ok (map 6 and 10), 2 ok, 3 vanilla tax and tribute exist (use them, not a copy) (30.11: the pact never gates a vanilla tax, tribute or prayer visit; stream-base-raids.md), 4 ok, 5 ASK ALONE, 6 ok. HOLD for the word.
- Effort M. Value 3.

## 17. A base that others visit [guess] ASK ALONE
- Trigger: the player's base has a shop or a bar (vanilla town-house or built shop) and roads in reach.
- Effects: Conductor's travellers and caravans (ROADS) choose the player's town as a destination when its store has what they
  need (a trade treaty by `trade_for`); a few visitors from nearby towns stand in the base. The chain break "base is an
  automated, uneventful loop" (GP 5). [guess] a player-built base is not a `TownBase` of the model; check before a task.
- Player sees: strangers at his shop, not only residents and raiders; a reason to keep goods.
- Frequency: a visitor per 3 game days at most, cap 2 live.
- Risk: touches the base: ASK ALONE; the engine target may not accept a player outpost as a town.
- Gate: HOLD (ask, and research). Effort L. Value 3.

## 18. Weather delays the road [guess]
- Trigger: the region weather type readable from Lua (dust storm, acid, gas, rain: `affectCharactersType`; read only, not writable).
- Effects: caravans of the model arrive later in a region with a hazard; open-air traders do not appear; Rumors say "the dust
  kept the caravan back". Nothing is spawned.
- Player sees: a stall that waits for a week in bad weather. Small and explained.
- Frequency: weather's own.
- Risk: low; value small; [guess] reading weather for unloaded regions is not possible (only active regions), so the model needs
  a clock-based stand-in, which is invention: only the loaded-region read is honest.
- Gate: fails rule 1 for unloaded regions; PASS only as a read of the loaded one. Effort M. Value 2. Not recommended now.

## 19. A conquered town shows the new law [doc][guess]
- Trigger: `town_captured` (model edits the owner and `ws_set` sets the town variant states).
- Effects: the new ruler's trade culture holds in the engine (law is per faction culture, `illegal goods`); our link shows it:
  shop stock the new culture bans is swept from shelves by Stock for a few days, gate and street searches start for the banned
  goods, and a contraband line enters the chronicle ("Hashish is no longer sold in X").
- Player sees: the same town, a month later, with other goods and other guards' searches: conquest pays the winner and costs the
  town, the missing "faction victory pays back" of GP 3.
- Frequency: once per capture.
- Risk: low; the player's contraband in his pack becomes illegal in that town through vanilla law, which is the same for all
  but touches his cargo: say so when proposed.
- Passive sign: shelf inventory before and after a capture (save of a shop); chronicle line.
- Gate: PASS after the data check of culture and town variants. Effort M. Value 2.

## 20. The battlefield draws scavengers and eaters [doc][guess]
- Trigger: a fight between loaded NPC squads that leaves bodies (Deeds sees attack, kill, capture; Self logs the fate of the
  beaten), most clearly in `attack_repelled` and siege assaults.
- Effects: Traces requests a scavenger or cannibal squad (vanilla looting patrol, "Cannibal patrol" kidnap and cage) as prey
  hunters toward the site within a day, with the cooldown of ADR 0010 wave 4 "hunters to a battlefield"; beasts' own scavengers
  come by biome spawns. What lay there: the dead and the carried-off are different in the morning.
- Player sees: bodies after a fight do not stay; in the morning the road holds eaters or looters; the downed that nobody carried
  are gone, and the player learns not to leave his wounded (a truth of the game's map 4).
- Frequency: at most one scavenger squad per battle, only when bodies remain; cooldown 12 hours per site.
- Risk: the player's own downed squad would be found by the same law. ASK ALONE only when that is the player's fight; for NPC
  battles it is plain world behaviour.
- Passive sign: save: a looting or cannibal platoon at a battle site in the chronicle; carried and missing bodies.
- Gate: PASS after a proof that a hunter takes a target (see chain 4). Effort M. Value 3.

---

## Ranking (top 5)
1. Chain 1, hunger -> starving gangs (value 5, S-M, a proven spawn and hold, closes the ADR 0010 loop and gives the model's
   famine a face).
2. Chain 5, a beast plague closes the road (value 4, M, three systems at once: beasts, trade, price; it needs no new squad).
3. Chain 13, the front gradient (value 4, S-M, a tier term in Traces; the only chain that serves P4 growth without scaling).
4. Chain 4, refugees as prey, people as goods (value 4, M, after the proof that a hunter on a target attacks; also feeds 20).
5. Chain 10, unrest and the racket (value 3, S, model only: joins the hunger loop and the law loop, and gives P3 small frequent
   consequences). Other cheap links with no spawn: 2, 12 and 11.

## Pillar coverage (passive signs of docs/concept.md)
| pillar | state of its sign now | weak point | chains that add a sign |
|---|---|---|---|
| P1 world lives without the player | model rich; signs "not read"; visible only inside the player region | few events reach the player's eye (1 of 18) | 1, 5, 7, 12 give a meetable herald |
| P2 outside is dangerous | hunters, beasts, nests exist | danger has no cause that moves (hunger, war) | 1, 4, 5, 20 |
| P3 consequences stay | needs a dead boss, rare | small, frequent consequences are missing: weakest | 7, 8, 10, 11, 19 |
| P4 growth through rivals | needs a beaten rival to return | nothing pulls the player toward stronger foes except choice | 13, 9, 14 |
| P5 the town is a shelter | its sign is a negative ("fewer fights inside") | no positive sign to read; pressure at the walls rests on Siege only | 10 (racket stays at the walls), 12, 19; the sign "gate squads and hostile columns at the walls" is already the best one to read |

Weakest coverage: P3 (rare big events, no small ones) and P5 (no positive sign). Chain breaks of GP 1 to 10 answered: 1 money
sink (16, ASK), 2 combat outgrows foes (13), 3 victory pays nothing (7, 19), 4 narrow reactions (11, 13), 5 idle base (15, 17,
ASK), 6 raid noise (15, ASK), 7 theft consequences (law front), 8 thin trade (5, 7, 8 give price gaps to trade on), 9 waiting loops (none:
the build has no lever), 10 empty north-east (none: ecology and lore fronts).

## Order of proof (nothing to install now)
Before any of these becomes a task: one session of the present build must read its signs (state.md). Cheap model-only links (2,
10, 12) can be read from the chronicle once the first session exists; chains 1, 5, 13 need the first read of the
Traces and Predators signs; chains 4 and 20 wait for a proof that a spawned hunter on a target attacks; 15 to 17 wait for the
playtest word.
