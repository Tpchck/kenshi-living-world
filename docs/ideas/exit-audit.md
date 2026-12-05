> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Exit audit (ADR 0017), 02.12

Rule: a model decision must end in an engine lever the player can see. Number, journal or log only = NONE.
Status: WIRED = lever fires and is visible; PARTLY = lever fires only in a part of the cases (usually only near the player,
or only for some outcomes); NONE = no lever. (U) = lever is in docs/state.md "Unproven in game".
Effort: S small edit in one file, M one module, L new lever or probe. Paths are under build/KMM_Conductor/scripts/init unless a
full path is shown. Line numbers read 02.12 from the tree at main.
Scope notes: Probe (read only by design), Scenario (not returned), Ore (retired) have no decisions. Build-time facts are
read from docs/modules/*.md; the line numbers come from the code.
Shared reading: Traces is the main materializer. A Conductor event reaches the world only when KMM_Traces maps it
(COLUMN_OF / REFUGEE_FROM / CARAVAN_OF / GARRISON_OF, Traces:1445-1451, on_event 1463) or when another module reads it.
Events nobody reads are listed under Conductor as NONE.

## Conductor (Base, Econ, Sync, World, Runtime, KMM_Conductor.lua)
| Decision (what, based on what) | Exit lever | State | Player sees | Gap: nearest lever, effort |
|---|---|---|---|---|
| act raid: faction picks target by power ratio, ambition (Econ:1497) | `triggerCampaign` Sync:120 via CA.try Sync:367 (near player, p_raid 0.15); else Traces war column COLUMN_OF Traces:1449; far: wealth/strength + add_rel (Econ:1497-1517) -> `setRelation` Sync:634 | PARTLY | war column or engine campaign near the player; far world only a relation drop and a news line | triggerCampaign on an unloaded zone is unknown (Sync:375): probe it, else a queued Traces column when the player nears. M |
| act capture: town change by power, overstretch (Econ:1518) | capture_town KMM_Conductor.lua:147 -> LINKN `KMM_Native.ws_set` World:1851 (town variant) | WIRED (U: ws_set on our states, REMOVED towns) | town flags, garrison and owner change | - |
| capture_free: free town taken (Econ:1547) | F.towns + event town_captured; same LINKN World:1851 | WIRED (U) | owner of the town | - |
| trade / treaty by trust (Econ:1554) | KC.sign -> relation flags `setNoLongerEnemies` Sync:449, `setRelation` Sync:634-649; Traces "vcaravan" on treaty_signed trade Traces:2654 | WIRED | relation of the pair, trade caravan near the player | - |
| alliance: type by relation, vassal by power ratio (Econ:1557) | relation write Sync:634; allied squads to player `createRandomSquad` Sync:1232 | WIRED | relation, allied squad | - |
| trade_for / raid_surplus / waylay / trade_route (Econ:608,627,659,784; World:1416) | KC.ship moves store goods (shelf write kmm_stock.lua:324); waylay -> Traces visible ambush Traces:2897 | WIRED | shelves and prices of the two towns, ambush on the road | - |
| raid_base on the player's base (Econ:1567) | `triggerCampaign` Sync:280 (CA.base_try); fallback Traces base_raid squads | WIRED (U: base_raids_offers_enemy only for the pact) | raiders at the base | - |
| expedition into ruins (Econ:1587) | Traces column (COLUMN_OF ruin_expedition Traces:1449); scrap is a number on the faction | PARTLY | walking column near the player; no ruin crate emptied | RelicRace ruin loot lever (removeItemDontDestroy, KMM_RelicRace.lua:7) for loaded ruins. M |
| recruit: faction pays wealth for strength (Econ:1602) | none: `f.wealth/strength` only | NONE | nothing (strength shows only through raid odds) | emit `recruited` and map it in Traces GARRISON_OF (Traces:1446, a garrison squad exists). S |
| hide / lie_low: weak or wronged faction ducks (Econ:1604) | f.low_until read only by Traces assassin gate Traces:1855,1915 and World:1199 | PARTLY | assassins wait; patrols and columns still walk | gate Traces request/enqueue on `C.low(fid)` (Conductor.lua:176). S |
| pilgrimage (World:1381) | wealth -3, add_rel +2 (relation write Sync:634), event | NONE | nothing | Traces courier kind (Traces:1502) walks to the stronghold. S |
| found / settlement_founded (World:1419-1440) | `KC.S.founded`, f.strength +6, camp_income Base:743 | NONE | nothing in the world | LINKN town variant for the ruin site (World:1851) if a variant exists, else a Traces garrison camp. M |
| ore, mines opened and exhausted (World, Econ ore) | store metal (Stock) ; mine_exhausted -> Traces REFUGEE_FROM Traces:1447 | PARTLY | refugees; mine_opened has no squad | none cheap; keep. - |
| stronghold_hire, garrison on threat (World:1537) | Traces GARRISON_OF Traces:1446 | WIRED | garrison squad | - |
| goal_milestone / goal_done (World:1323-1325) | bus only (Base:538 list); no journal | NONE | nothing | map goal_done to Traces garrison or a courier; or drop the goal event. S |
| unrest, revolt, town_rejoined (World:49-75, 1011) | F.towns + LINKN World:1851; Traces garrison and refugees | WIRED (U) | town owner flips, refugees | - |
| famine and hunger (World:421, one food number) | Stock store; Traces refugees Traces:1490; Tempo NPC hunger | WIRED | thin shelves, refugees, hungry NPCs | - |
| succession, warlord_rose, faction_split (World:453,932,975) | GangFate, Traces COLUMN_OF Traces:1449 | WIRED | columns, new faction squads | - |
| flows: slave_raid, theft, black_market, drug_bust (World:308-395) | Traces CARAVAN_OF Traces:1451; drug_bust -> kmm_stock_model | WIRED | wrecked caravan, dearer drugs | - |
| chaos_cult / chaos_incursion (World:1067) | Traces daemon squads Traces:1498 | WIRED | daemon squad | - |
| leader killed or captured while unloaded (Sync:1149) | `declareDead` Sync:1162, `setChainedMode` Sync:1166 | WIRED | leader state in the vanilla world states | - |
| ACT: warband strength, notoriety, rival pick (Runtime ACT) | actor_rival -> Traces assassin rival_squad Traces:1794; Nemesis grow_days | WIRED (U: trace_id on player character) | assassins aimed at the player | - |
| base pact term (World:856-873) | `KMM_Native.ws_set` World:869 gates territorial campaigns | WIRED (U: ws_set on our states, TAKE_MONEY short wallet) | no raid during the term | - |
| cohab floor (Sync, daily) | `setRelation` floor 0 Sync:634 | WIRED | neighbours stay at peace | - |
| gear_shift: armoury deficit lowers patrol tier (Econ:55) | Traces tier shift Traces:350-358, 716 | WIRED | rusted patrols | - |
| caravan_short: lost caravan marks a category short (Econ:400) | Stock short mark (price, shelves) | WIRED | dearer goods, empty shelf | - |
| demobilized (Base:799) | none (docs/modules/runtime/rumors.md:52: "no effect behind it") | NONE | nothing | return the mobilized column home (Traces courier reverse). M |
| loot_sold (Econ:888), relic_forge_known (Econ:966) | news only | NONE | a rumor line | loot_sold: the lever is the Stock fence price mark; relic_forge_known: RelicRace champion with a relic. S each |
Totals Conductor: WIRED 18, PARTLY 4, NONE 6.

## Traces
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| event -> war column, refugees, caravan, garrison, courier (on_event Traces:1463) | `createRandomSquad` Traces:440, `setPersistentSquad` Traces:940, AI package | WIRED | the squads | - |
| refugees get a home town | `setHomeTown` Traces:481 | WIRED | refugees settle | - |
| tier by wealth and gear | tier pick Traces:350-358 | WIRED | gear tiers | - |
| trader prices follow store (TGM) | `priceMultWhenITrade` write Traces:2575 | WIRED | shop prices | - |
| squad wallet by tier | `getOwnerships():addMoney` Traces:729 | WIRED | loot on bodies | - |
| weapon pass (better weapon in hand) | `equipItem` Traces:3340, section add Traces:3605 | WIRED (U: weapon moves) | NPC weapon swaps | - |
| road hazards, caravans wait or escort (Traces:1656) | hold or escort order on the caravan | WIRED (U) | caravan waits | - |
| assassin orders: avenge, bounty, rival (Traces:1792) | assault squad with named target | WIRED (U) | hunters with a target | - |
| town_alarm patrol (Traces:1470-1520) | patrol spawn at town | WIRED (U: town_mood read) | patrol near the town | - |
| travellers as prey (T8), carrion packs | prey and pack spawn | WIRED (U: arrest by road hunters) | wolves and hunters | - |
| famine refugees hungry | NAT.hungry Traces:1938 | WIRED | hungry refugees | - |
| hunts of the player (tag nemesis, bounty hunters) | request with HUNT goal | WIRED | hunters | - |
Totals Traces: WIRED 12, PARTLY 0, NONE 0. Hub: every other table leans on it.

## Nemesis
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| rival born from a spared bandit, gang grows (Nemesis:1137,1685) | Traces.request Nemesis:1690, `setName` Nemesis:1364 | WIRED | named gang | - |
| pursuit, hunters of a rival | Traces.request Nemesis:2206,2265 | WIRED | squads on the road | - |
| greeting line by place and deed | `who:say` Nemesis:2032 | WIRED | spoken line | - |
| avenger after a killed leader | Traces.request Nemesis:2206 | WIRED | avenger squad | - |
| NPC rival: win gives name, persistent squad, bounty | `setName` Nemesis:1287, persistent via registry, bounty via Outlaws | WIRED | named NPC squad | - |
| worth gate: rival leaves a poor squad | release + no request | WIRED | rival does not come | - |
| growth faster against a strong band (ACT band) | grow_days -> spawn size | WIRED (U) | bigger gangs | - |
Journal line (Nemesis:425 addMessage) is an echo, not counted. Totals: WIRED 7, PARTLY 0, NONE 0.

## Outlaws
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| criminal shakes down a town (racket) | stock mark -> Traces TGM price Traces:2575; gang via Traces.request Outlaws:1202 | WIRED | dearer goods, gang outside walls | - |
| price of a head (b1 weights) | `unfairAddToBounty` Outlaws:867,892,1637 | WIRED | bounty in the character window | - |
| bounty hunters manhunt | `addGoal HUNT_BOUNTIES` Outlaws:993; Traces.request Outlaws:1219 | WIRED | hunter patrol | - |
| tier T0..T3 growth | gang size and tier at spawn | WIRED | stronger gang | - |
| turf holder marks its towns (turf_marks Outlaws:641) | stock mark racket_turf Outlaws:652 | WIRED | dearer food and metal | - |
| criminal robs caravans (far) | model cargo loss only | PARTLY | wrecked caravan only if the player is near | Traces waylay kind (Traces:2897). M |
| world kills or arrests criminal (far, by bounty) | model; poster text | PARTLY | loaded: hunter patrol; far: a news line | spawn hunter with the criminal as target via Traces prey. M |
| hunter carries a wanted man (X1, Outlaws:1384,1413) | events only | PARTLY | news line | cage and handover: `Faction.myLawEnforcement` bounty hand-in already in vanilla. M |
| face cover halves justice roll (Outlaws, params.outlaws.face) | changes the roll only | PARTLY (U: worn-hat read) | fewer arrests of a masked man | - |
Totals: WIRED 5, PARTLY 4, NONE 0.

## Siege
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| start a siege (3-7 days) | `triggerCampaign` Siege:299 via CA.fire | WIRED | engine campaign | - |
| besiegers, storm, defenders | Traces.request Siege:494,500 | WIRED | armies at the wall | - |
| town alarm | `setAlarmState` Siege:200 | WIRED | alarm state | - |
| store cut, caravans turned back | Stock s.siege / s.cut | WIRED | empty shelves | - |
| outcome: owner change | LINKN World:1851 | WIRED (U) | town owner | - |
| fallback roll (no campaign, far) | model only | PARTLY | news | none cheap. - |
Totals: WIRED 5, PARTLY 1, NONE 0.

## Turf (KC.TF, World) and stream turf
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| war between sellers, clash raid | `ws_set` World:634 on "holds/fights" states; stock turf_war | WIRED (U: ws_set on our states) | rival crews, runners | - |
| holder income and taker marks | Stock racket price, Outlaws turf_marks | WIRED | dearer food and metal | - |
| loser pays a quarter of purse and 5 % strength | numbers | PARTLY | via raid odds | - |
| toll offer needs pause state 0 | data gate set by KC.PACT.sync | WIRED (U: TAKE_MONEY short wallet) | toll crew speaks or waits | - |
Totals: WIRED 3, PARTLY 1, NONE 0.

## RelicRace
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| expedition goes to a lair | Traces.request RelicRace:244 | WIRED | column | - |
| champion carries a relic | `createItem` + `addItem` + `equipItem` RelicRace:188-189 | WIRED | relic on a body | - |
| ruin loot to the leader | `removeItemDontDestroy` + `addItem` RelicRace:7,188 | WIRED | emptied crate | - |
| far expedition success or fail | numbers | PARTLY | news | - |
Totals: WIRED 3, PARTLY 1, NONE 0.

## RecruitRace
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| rival takes the best bar recruit | `setFaction` RecruitRace:347, `replaceAIPackage` RecruitRace:422, persistent | WIRED | recruit leaves with a squad | - |
| mercenary watch buys guards | `setContractJob` RecruitRace:691,698 | WIRED | guards hired | - |
| slave race seller attribution | rumor only (docs recruitrace.md) | PARTLY | news | none. - |
Totals: WIRED 2, PARTLY 1, NONE 0.

## Stock (kmm_stock.lua, kmm_stock_model.lua)
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| store level -> shelf content near the player | `createItem` + `addItem` kmm_stock.lua:322-324, `removeItemAutoDestroy` 371,400 | WIRED | shelves | - |
| store level -> trader price | Traces TGM write Traces:2575 | WIRED | prices | - |
| contraband: banned goods, confiscation, smuggle_run | shelf filter, 1.5 price | WIRED | missing goods | - |
| far towns | numbers until the player is near | PARTLY | by design | - |
Totals: WIRED 3, PARTLY 1, NONE 0.

## Diplo
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| faction answer to pact, trade, alliance, tribute | twin reply via `Dialogue::_checkCondition` kmm_diplo.lua:299 -> DA_AFFECT_RELATIONS, DA_TAKE_MONEY | WIRED (U: TAKE_MONEY short wallet) | the answer line and the relation | - |
| duel challenge outcome | dialogue flags, combat | WIRED | duel | - |
| world conditions (hostile owner, taken town) | condition intercept | WIRED | reply set | - |
Totals: WIRED 3, PARTLY 0, NONE 0.

## Elite
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| gate open: rich, informed, enemy, player strong enough | `ws_set` kmm_elite.lua:437 (lock) | WIRED (U) | elite squad at the town | - |
| no plugin: legacy spawn | `createRandomSquad` kmm_elite.lua:179 | WIRED | same | - |
Totals: WIRED 2, PARTLY 0, NONE 0.

## Tempo
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| fatigue slows runners | `CharStats.moveSpeed` kmm_tempo.lua:192 | WIRED | slower after a run | - |
| NPC walk in towns | `Platoon.speedOverride` kmm_tempo.lua:281 | WIRED | NPC walk | - |
| NPC hunger, meals, deaths with brakes | hunger write kmm_tempo.lua:215, brakes | WIRED (U: hunger pace) | hungry NPCs | - |
| trader till by town wealth | `setMoney` kmm_tempo.lua:1061 | WIRED (U: fixed vendor money) | trader cash | - |
| slave_caravan: dead slaves -> new caravan, demand mark (kmm_tempo.lua:51, 438-460) | switch false: event and mark never written | NONE | nothing | switch on and test; Traces slave_caravan already maps (Traces:1480). S |
| shelves (U4) and cash R3 | switches off | NONE | nothing | only if the owner wants them; till already covers cash. S |
Totals: WIRED 4, PARTLY 0, NONE 2.

## Self
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| weak avoids strong, flee threshold | `Blackboard:runAway` Self:296,1122,1131 (flee ratio is data) | WIRED | fleeing squad | - |
| shelter after a flight | `bb.targetTown` Self:423 | WIRED | squad walks to a town | - |
| broken gang scatters (surrender) | runAway, no shelter Self:438 | WIRED | scatter | - |
| KO window | `KMM_Native.ko_hold` Self:798, `knockoutForceTimer` Self:812 | WIRED | beaten man stays down | - |
| regroup watch | log only Self:482-511 | NONE | nothing | no lever needed; it is a check. - |
Totals: WIRED 4, PARTLY 0, NONE 1 (check only).

## Cut
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| harvest organs (poor bandit), maim, feast | order 134 `addOrder` Cut:460/469 (organ `addItem` Cut:498), `amputate` Cut:525 | WIRED (U: amputate, NPC kill orders) | organ, missing limb | - |
| treat prize (first aid order) | `addOrder` TT_AID Cut:460 | WIRED (U) | medic works | - |
| player verb "Amputate" | `amputate_call` Cut:522 | WIRED (U) | cut | - |
Totals: WIRED 3.

## Deeds
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| deed classified, seen or unseen | bus event; consumers Outlaws bounty (Outlaws:909), Nemesis lines, ACT notoriety Runtime:579 | WIRED | bounty, greeting, rival | - |
| victim re-emits as seen | bus event | WIRED | same | - |
Totals: WIRED 2.

## GangFate and stream gang_fates
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| fate roll: regency, decline, fracture, broken, restored | `ws_set` GangFate:582 -> data gates (starving, splinter, new chief squads) | WIRED (U: ws_set, "run lua script" states) | squads appear or stop | - |
| decline draws town food and medicine | Stock | WIRED | prices | - |
| fracture wakes a splinter | KC.split_from | WIRED | splinter band | - |
| hive and horde states | `ws_set` thin/swell | WIRED (U) | swelling or thin road squads | - |
Totals: WIRED 4.

## Limbs, Gov, Probe, Bridge, Native
| Module | Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|---|
| Limbs | boots with two prosthetic legs | `InventorySection:setEnabled` Limbs:67 | WIRED | boots wearable | - |
| Gov | hook bus: 34 notifications counted, event per key (Gov:1190,1335) | `emit hook_*`; subscribers: none (docs gov.md "none switched") | NONE | nothing | subscribers: camp_end -> Siege outcome, b_built -> base tech, day edge -> day timers. M |
| Gov | trace ring drain -> trace_ko (Gov:1257) | feeds ACT | WIRED (U) | rival aim | - |
| Probe | none (read only by design) | - | n/a | - | - |
| Bridge | `weak` state of a gang with many dead platoons (bridge:85) | `ws_set` | WIRED (U) | its homeless squads stop | - |
| Bridge | ripple to allies on a crime (bridge:242) | `setRelation` | WIRED (U: ally ripple timing) | allies cooler | - |
| Bridge | help cools sworn enemies | `setRelation` | WIRED (U) | relations move | - |
| Native | drive bias (food, shop goals) | `Tasker::score` hook | WIRED (U: no effect seen) | NPCs shop and eat sooner | - |
| Native | routine bias (bed, wake) | switch `routine_bias` false in rules/features.json | NONE | nothing | flip after the hook is proven; Town marks already sent. S |
| Native | KO hold, limb menu | hooks | WIRED | - | - |
Totals: Limbs W1; Gov W1 N1; Probe 0; Bridge W3; Native W2 N1.

## Town (kmm_town.lua)
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| master works, product to crate | `createItem` + `addItem` kmm_town.lua:497-508 | WIRED | goods in crate | - |
| porter carries to shop | `addOrder` move kmm_town.lua:556 | WIRED | porter walks | - |
| hungry town starves production | vanilla PRODUCTION_STARVED | WIRED (U) | idle farms | - |
| NPC routine marks (bed score) | marks to Native; hook bias off | NONE | nothing | see Native routine_bias. S |
Totals: WIRED 3, NONE 1.

## Rumors (echo by ADR 0017; counted by the exit behind the news)
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| war news only with a mark | `Character:say`, journal addMessage; gate Conductor.war_backed | WIRED | speech, journal line | - |
| road delivery, herald NPC | `say` | WIRED | speech | - |
| journal echo of first line of the day | `addMessage` | WIRED (U: on-screen echo) | screen line | - |
| news of events with no exit (mine_opened, loot_sold, relic_forge_known, goal_*, trade_route) | text only | PARTLY | news without a change in the world | fix those events in Conductor; no change here |
Totals: WIRED 3, PARTLY 1, NONE 0.

## Herds
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| herd, hunters, predators walk a route | Traces.request persist | WIRED | herd on the route | - |
| glut: meat and hide price drop | Stock shelves | WIRED | prices | - |
| model days with no real group | numbers (`stats.silent`) | PARTLY | none | by design |
Totals: WIRED 2, PARTLY 1.

## Predators
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| ambush on a hot road | Traces.request Predators:684, hold `replaceAIPackage` Predators:248,311 | WIRED | bandits hold the road | - |
| host town patrol clears it | Traces.request Predators:674 | WIRED | patrol | - |
| soul echo from deaths | persistent squad | WIRED | echo squad | - |
| far ambush: caravan loses cargo (`C.road_lost`) | numbers | PARTLY | none away from the player | Traces waylay (Traces:2897). M |
Totals: WIRED 3, PARTLY 1.

## Fates
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| hero squad near his place | Traces.request Fates:663 keep=true | WIRED | named squad | - |
| heavy deed gives a bounty | `unfairAddToBounty` via Outlaws (Fates:10) | WIRED | bounty | - |
| hero changes faction, gets wounded, enslaved, jailed, takes a gang, camp, relic, trade (Fates:445-571) | model status plus text | PARTLY | name on a squad; no cage, no limb | enslaved: slave cage lever of RecruitRace (caged slave read); defect: `setFaction` RecruitRace:347; wounded: veteran template. M |
Totals: WIRED 2, PARTLY 1.

## Veterans
| Decision | Exit lever | State | Player sees | Gap |
|---|---|---|---|---|
| veteran sits in a bar | `ws_set` Veterans:186 -> engine bar squad | WIRED (U) | veterans in bar | - |
| maimed variant | data template with negative limb | WIRED | one-armed veteran | - |
Totals: WIRED 2.

## Data streams decided by a model
| Stream | Decided by | Exit | State | Gap |
|---|---|---|---|---|
| gang_fates, turf, base_raids (pact, pause), elite own_ws, living bridge | runtime ws_set (tables above) | data gates records | WIRED (U) | one open point: written, not seen in game |
| debt (stream-debt.md) | player lines, vanilla relation | data campaigns | WIRED, unbuilt, (U) debt campaigns | not built. - |
| diplo rel_effects | Diplo | DA_AFFECT_RELATIONS | WIRED | - |
| recruits (pay by skill band, mercenary contracts) | rules | prices on lines | WIRED (U) | - |
| wanted, synergy (hunts, boards) | Outlaws and Nemesis pick names; data executes | native bounty + data campaigns | WIRED | - |
| town (townsfolk, night shift) | stream rules + Town | schedule, templates | WIRED (U: townsfolk in old saves) | - |
| wardrobe tiers by wealth | conductor wealth -> Traces tier | gear | WIRED | - |
| atlas, build, castaway, core, economy, fix, medical, pa_zone, relics, rw_world, tech, traces | plain data | - | out of scope | - |
Totals data: all listed WIRED; none NONE.

## Counts per module (WIRED / PARTLY / NONE)
Conductor 18/4/6; Traces 12/0/0; Nemesis 7/0/0; Outlaws 5/4/0; Siege 5/1/0; Turf 3/1/0; RelicRace 3/1/0; RecruitRace 2/1/0;
Stock 3/1/0; Diplo 3/0/0; Elite 2/0/0; Tempo 4/0/2; Self 4/0/1; Cut 3/0/0; Deeds 2/0/0; GangFate 4/0/0; Limbs 1/0/0;
Gov 1/0/1; Probe 0; Bridge 3/0/0; Native 2/0/1; Town 3/0/1; Rumors 3/1/0; Herds 2/1/0; Predators 3/1/0; Fates 2/1/0;
Veterans 2/0/0; data streams all WIRED. Whole build: WIRED 102, PARTLY 17, NONE 12 (Self regroup is a check, not a miss).

## Fix waves (NONE first, by what the player would notice)
Wave 1, Conductor events that end in nothing (recruit, pilgrimage, found, goal_milestone/goal_done, demobilized, loot_sold,
relic_forge_known) plus lie_low and expedition (PARTLY). Visible result: garrison on recruit, pilgrim walkers, a camp, columns
returning home, patrols that really duck. Holds: KMM_Conductor_Econ.lua, KMM_Conductor_World.lua, KMM_Conductor_Base.lua,
KMM_Traces.lua (the one Traces hub worker: GARRISON_OF, courier, low gate), rules/conductor_params.json, rules/conductor_world.json.
Wave 2, Tempo and Native switches (slave_caravan, shelves/cash, routine_bias) plus Town routine marks. Visible result: slave
caravans after starved slaves, NPCs that go to bed. Holds: build/KMM_Tempo/scripts/init/kmm_tempo.lua,
build/KMM_Town/scripts/init/kmm_town.lua, build/KMM_Native/scripts/init/KMM_Native.lua, rules/features.json,
build/KMM_Native/kmm_native.json, KMM_Native C++ source. Stays out of Conductor and Traces files.
Wave 3, far-world outcomes that PARTLY end only near the player: Outlaws far justice and caravan robbery, Predators far
road_lost, Fates status changes (enslaved, defect, wounded), RelicRace far expedition, Siege fallback roll. Visible result: a
robbed caravan or a hunter squad even when the player arrives later. Holds: KMM_Outlaws.lua, KMM_Predators.lua, KMM_Fates.lua,
KMM_RelicRace.lua, KMM_Siege.lua. Calls Traces.request only through its API; asks wave 1's builder to add
the waylay kind if missing (do not edit KMM_Traces.lua here).
Wave 4, Gov hook bus subscribers (camp_end -> Siege outcome, b_built -> player base tech, day edge for own timers). Visible
result: a faster, more truthful world model; low notice. Holds: KMM_Gov.lua, KMM_Conductor_Runtime.lua. Run after waves 1 and 3.
Wave 5, news without a world change: Rumors tells events of wave 1 only after they have an exit; adjust the told list.
Holds: build/KMM_Rumors/scripts/init/KMM_Rumors.lua. Run last.
Done 02.12 (commits 6d7e66a, efc1333, 01cdc3d, 144dc2a, bd39603): waves 1-5 written, not installed. Left NONE/PARTLY: found has no town
variant (garrison patrol only), convert and slaver victim town (no lever), mine_opened (muted), Fates defect/wounded, carried-man cage,
RelicRace far fail, Siege damaged gate, unbound siege ended by camp_end (no campaign id: keeps the fallback roll).
Done 04.12 (Conductor_World): found -> `KC.WSL.request(site, founder, "found")` switches the site's own town variant through LINKN when the table holds one
(16 of 194 sites do: sign `town_variant: <site> -> <faction> (found) acted town_variant`); the garrison patrol stays (event field `variant`). Same API
(`has_variant`, `request`, `unrequest`) is for Siege "damaged gate" later. mine_opened -> `KC.mine_crew`: a miners' squad through Traces.request tag
mine_crew, only near the player, one per owner per 20 days (`mine_open: ... acted mine_open`); far away the news stays the only trace.
convert: stays NONE on purpose. It is a relation step toward a neighbour (add_rel, add_trust): nothing is converted in the world (no town, squad or
state changes hands), so no lever exists; its effect is the relation itself, seen in rank and trade. Slaver victim town: the variant table holds only
owner -> own world state pairs (tools/streams/ws_own.py); no enslaved or emptied state of a town exists in the data, so no lever; the slave_raid already
ends in the Tempo slave_caravan and refugees. Unproven: the plugin applies a site variant for a ruin with no model owner; mine crew spawn in game.
