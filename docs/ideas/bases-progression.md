> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Front: bases, settlements, research, jobs, raids, long game (brainstorm, playtest word 29.11)

Nothing here is built or tested. Tags: [data] counted in the merged records, [doc] stated in project docs or sources,
[guess] unverified. "Gate" is docs/decisions/0011; the step named is the one still open. Effort S/M/L, value 1-5.
"ASK ALONE" = touches the player's side (base, raids on it, money, own squad); asked as its own question, never auto-built.

Method: counts read on 29.11 from the build context (third-party chain plus build/KMM_*.mod), records marked removed
skipped, deleted references skipped. They say what the records hold, not what a session shows. Building placement inside
towns lives in the level files, not in these records, and was NOT read: nothing below claims what a town looks like.

## What the data shows [data]

| fact | number |
|---|---|
| research records (vanilla 181) | 1,258 |
| research cost units: ancient science book / engineering research / AI core | 354 / 161 / 118 (vanilla 83 / 19 / 32) |
| the same artefacts placed at world start (ARTIFACTS record, unchanged) | 160 / 30 / 37 |
| squads that sell or carry them (book / engineering / core) | 57 / 20 / 15, many restocking every 16-24 h |
| town variants reached through "override town" | 497; names with "destroy" 78, "ruin" 19, "rebuil" 17, "prosper" 16 |
| TOWN records with roaming squads of their own: outpost / town / village / military / slave camp | 19 of 110 / 22 of 171 / 26 of 136 / 7 of 55 / 20 of 37 |
| TOWN records with a "debris building" list | 140 |
| hostile raid campaigns on player bases attached to a faction | 141, from 49 factions; 130 carry a world-state link; 99 ask no population and no town level |
| of these 141: without a victory trigger / without a loss trigger | 121 / 44 |
| friendly or tax visit campaigns to player bases | 25 |
| factions that fill their own buildings through "item spawns HQ / armoury / treasure / resident" | 6 / 4 / 2 / 8 of about 317 faction records |
| factions with "buildings replacements" (170 BUILDINGS_SWAP records) | 76 |
| item cultures with "happy buildings" / "illegal buildings" | 1 / 4 (three Empire records, Holy Nation) |

Do NPC settlements grow, are they visibly built? In the data there is no growth timer and no construction: a town changes
only by switching to another authored variant through world states ([doc] docs/engine/world.md, "Town variants"). No call
that places a building at runtime is proven in docs/engine/world.md. So "growth" can only mean choosing among authored
variants, or changing who lives, trades and walks there.

## NPC settlements

### 1. Town fortunes: the authored variants as a ladder
- Loop / notices: trade, siege and boss loops feed it; a town the player knows is later rebuilt, prosperous or ruined, with
  different shops, guards and bar.
- Exists: variants above [data]; KMM town states made by tools/streams/ws_own.py and set by `KMM_Native.ws_set` on owner
  change [doc conductor.md, LINKN]; vanilla states follow named leaders only [doc map 9].
- Lever: data (states as conditions on variants that already exist) + that setter. Hook install seen in log; effect on a
  town not confirmed.
- Risk: variant loads with the zone; bought houses may be lost on a change [doc map 9] (player towns excluded, else ASK
  ALONE). Shared states also gate campaigns and dialogue: use own states only.
- Sign: `replacementTown` of a town changes in a save after a logged owner change or siege.
- Gate: step 7, first confirm one existing KMM town state flips a variant. Do not stack before that. Effort M-L. Value 5.

### 2. A sacked place stays sacked, then is picked over
- Loop / notices: war -> ruin -> scavengers -> goods back into trade. After a lost siege the player finds broken streets,
  squatters and something to take.
- Exists: 78 "destroy" variants, 140 "debris building" lists, `loot spawn` lists, Siege VICTORY phase [data][doc siege.md];
  vanilla income from others' fights [doc map 6].
- Lever: data + idea 1's setter. `loot spawn` is generated once per first population [doc, ?].
- Risk: removing shops starves a region: temporary state, with a way back. Save: new game for new data.
- Sign: ruin variant active in a save with non-military squads inside.
- Gate: step 1 (when the engine recomputes a variant is unknown). Effort M. Value 4.

### 3. Strongholds that send people out and need feeding
- Loop / notices: P1/P2; patrols, haulers and relief parties walk between a faction's camp or fort and its home town; a fort
  can be seen working, and its supply can be met on the road.
- Exists: roaming squads on only 7 of 55 military places and 19 of 110 outposts [data]; vanilla town-to-town package travels
  off screen (proven) [doc 0013, npc-control].
- Lever: data (TOWN "roaming squads", existing caravan and patrol templates of the owning faction, by region).
- Risk: squad count and performance; cap per region. Some places may be empty on purpose: check owner and biome first.
- Sign: a save shows squads with that home town far from it.
- Gate: step 2 per place; step 3 (list which places already have traffic from faction campaigns or biome spawns).
  Effort S-M. Value 4.

### 4. What lies in a faction's own buildings
- Loop / notices: expedition and theft loop; a fort's armoury holds that faction's arms, a headquarters its papers, a camp
  its food, instead of the same generic chests.
- Exists: five FACTION "item spawns ..." fields, used by 2-8 factions each, all but a handful third-party camps [data].
  Concept rule 6 (gear by place and role).
- Lever: data with the build's own vendor lists. Engine fill rule and storage filters [guess], so verify on one faction.
- Risk: loot inflation; gate high tiers by rank and distance. New game or unvisited zones only.
- Sign: faction-listed items in containers of that faction's town in a save.
- Gate: step 1 (which containers each field fills is not described in docs/vanilla/). Effort M. Value 4.

### 5. Occupied towns wear the new owner's things
- Loop / notices: war results become readable: lamps, beds, turrets, banners change with the owner.
- Exists: "buildings replacements" on 76 factions, 170 swap records (for example "crossbow turrets only") [data];
  `Faction::getBuildingReplacement` [code, docs/engine/world.md].
- Lever: data for factions that take towns and have no swaps.
- Risk: when swaps apply (first population or variant change) is [guess]; if only at new game, value drops to 2. A swap of
  functional furniture can break shops or jobs: decor only first.
- Sign: building sids of a changed town differ in two saves.
- Gate: step 1. Effort S. Value 2-3.

### 6. Walls of NPC towns are held
- Loop / notices: P5; at a besieged or assaulted town the wall guns are crewed and the gate is defended, so the player
  fights at the wall, not in the bar.
- Exists: Siege gate squads [doc siege.md]; 34 turret building records [data]; town packages [doc stream-town].
- Lever: data (a turret goal on garrison packages), only where level files really place turrets (not read yet).
- Risk: harpoons also hit a hostile player squad (NPC behaviour, but lethal). Friendly fire [guess].
- Sign: guards on turret tasks in a save of a town under attack.
- Gate: step 3 (vanilla garrisons may already man them). Effort S to check, M to build. Value 2.

### 7. An emptied town is fought over
- Loop / notices: leader removed -> variant flips -> neighbours and gangs move on the weak place -> new owner or a siege.
  Answers the reported late game: a beaten faction is an empty shell, no counter-war [doc gameplay-pipeline 13].
- Exists: Siege (NPC against NPC, 2 at once, 30 day cooldown, player towns and capitals excluded), Conductor `capture`,
  roster change after a boss dies (P3 sign) [doc]. Only 5 conquer campaigns in the data [data].
- Lever: runtime: Siege and Conductor weight towns whose override variant has just changed. Same limits. Siege itself is
  not yet confirmed in game.
- Risk: campaigns gather forces from town population; a ruined owner may have none. No raise of limits.
- Sign: logs/siege.log `owner changed` on a town after its world state changed; chronicle line.
- Gate: step 7 behind a confirmed siege sign. Not a revenge heir and not an alliance campaign (both refused).
  Effort M. Value 5.

## Research and tech

### 8. Ancient knowledge is bought in the wrong places (ASK ALONE)
- Status 30.11: written (stream economy `ancient_stock`), not installed.
- Loop / notices: ruins <-> research. Now AI cores and engineering research are in the vendor lists of town squads, so a
  shop run can replace an expedition.
- Exists [data]: engineering research can be sold by residents of Bark, Flats Lagoon, Hope, Harbor, Fort Hohen, Resort
  Island and others; AI cores at Resort Island, Harbor, Flats Lagoon (some are override variants, active only in their
  state). Several restock in 16 h; the vanilla empty workshop takes 2,499 h. Stock chance per restock is engine code [?].
- Lever: data: take these two items out of ordinary town lists, or return long restock to the squads that keep them.
  Ruins, bosses and named scholars keep them.
- Risk: research progress of the player changes. Check that placed plus ruin supply still covers the tree (30 placed against
  161 engineering units: cutting shops without recounting would block it).
- Sign: town trader inventories in a save carry no AI core.
- Gate: step 5 (player side), step 3 (which sellers are intended by their own mods). Effort S. Value 4.

### 9. Others hunt the same artefacts
- Loop / notices: P1/P4; tech-hunter or rival squads walk to ruins, fight what lives there, carry finds home and sell
  them; the player meets them on the way or finds the vault already tried.
- Exists: RelicRace module [doc index]; artefacts as squad "special items" (10-23 squads) [data]; 218 ruin TOWN records
  of type 4 [data]. Vanilla NPC looting does not empty ruin containers [doc world.md, ?].
- Lever: first data (roaming scavenger squads of existing factions to ruins in their biomes), then merge with RelicRace
  (one loop, one owner).
- Risk: arrival of a sent squad has never been seen [doc 0013]. No item is removed from the world without a carrier.
- Sign: a non-resident squad stands at a ruin in a save and carries a research item.
- Gate: step 7 (arrival unproven); lore-check for who goes where. Effort M. Value 4.

### 10. Boss trophies are the milestone chain: prove each link, then point to it
- Loop / notices: long-game goals without a quest: each named foe holds something no shop has; bar talk and posters say who.
- Exists [data]: research costs held only by named characters' death items (CPU of Cat-Lon, General Jang, General Hat-12,
  Rhinobot, Head of Agriculture) and 18 third-party blueprint cost items found only in CHARACTER inventories; 19
  characters drop AI cores; synergy `loot` gives boss blueprints [doc stream-tech]; poster wall and Rumors exist.
- Lever: data audit: every such carrier is used by a squad that a placed town, biome or campaign spawns. Fix dead links;
  only then add existing rumor lines about real ones.
- Risk: low (audit). Pointing lines must be true in every world state.
- Sign: audit has zero unreachable carriers; a rumor line about a carrier in the log.
- Gate: step 1 passed (vanilla map 7, 15); lore-check for any line. Effort S audit, M fix. Value 4.

### 11. A readable research ladder after the merge (ASK ALONE)
- Status 30.11: soul crystal scale written (stream build `soul_scale`); dead and doubled entries rest on the existing R2/R8/R9 steps; not installed.
- Loop / notices: base goal loop; about seven times more projects with some forty kinds of cost item (pelts, teeth,
  scraps, sect books, soul crystal) make "what next" unreadable [data].
- Exists: stream build owns order, levels and hiding; stream tech owns "Relics" [doc]. 13 non-blueprint projects enable
  nothing by themselves (some are gates, for example Heavy Foundations, Hydroponics); one is named "=Trash R" [data]. No
  project has a missing requirement [data]. Soul crystal alone asks 1,119 units [data].
- Lever: data: category tidy, remove dead entries from view (never delete records), recount soul-crystal prices.
- Risk: deleting known research may break saves [doc]; hide only.
- Gate: step 5. Effort M. Value 2-3.

## Raids and visits on the player's base (all ASK ALONE; no scaling to base size: ADR 0012)

### 12. One land, its own raiders
- H8 status 30.11: built as an audit and a guard, no new campaign (docs/modules/data/stream-base-raids.md, "Land, chief, outcome"): the engine already measures range from the faction's own towns; BP12-BP14 hold in the data; not seen in game.
- Loop / notices: where you build decides who comes; the threat can be learned, prepared for and removed.
- Exists: 141 hostile base campaigns from 49 factions, 99 with no population or town-level condition [data]; vanilla picks
  by region and faction [doc map 10, 14]; fields "territorial triggers", range, "no-go zones" (51 factions) [data]. How
  many of the 49 reach one spot was NOT computed.
- Lever: data: count candidates per region first; then limit third-party raiders to their own biomes. Frequency and size
  stay the game's options.
- Risk: fewer raids in some places; a third-party mod's intent changes (records overridden in our stream, mod untouched).
- Sign: campaign instances aimed at the player in a save come only from factions of that region.
- Gate: step 3 (engine may already require the faction's town in range), step 5. Effort M. Value 4.

### 13. Winning and losing a raid leaves a mark
- Loop / notices: P3; a beaten raider band stays away or comes once more with a named leader; a winning one goes home with
  goods or captives, and rescue or recovery becomes the next goal.
- Exists: 121 of 141 without victory trigger, 44 without loss trigger; 18 campaigns carry "victory AI" packages [data];
  Nemesis and Outlaws own the grudge; Kaizo-style revenge chains are data [doc squads-ai.md].
- Lever: data (victory-phase packages from existing slaver or looter ones; loss chains only for a few named bands, with
  repeat limits).
- Risk: captives = player characters taken; endless revenge loops. Not tribute or alliance chains for every faction
  (refused).
- Sign: after a raid, a raider platoon walks home carrying; or one follow-up instance with a delay.
- Gate: step 5; step 1 (what a winning raid does now is not described). Effort M. Value 4.

### 14. Who killed the raiders' chief ends their raids
- Loop / notices: long-game goal "clear my land": remove a gang's named boss and its base raids stop for good.
- Exists: 130 of 141 campaigns already have a world-state link [data]; vanilla stops some raids on leader loss [doc map 9].
  Which state each link tests, and whether it names a living leader, was NOT read.
- Lever: data audit, then add the vanilla-style condition where a faction has a real unique leader who is placed.
- Risk: a wrong state silences raids at new game.
- Sign: after the boss is dead in a save, no new instance of his faction appears.
- Gate: step 3 (count what already stops). Effort S audit, M fix. Value 5.

### 15. A holding that others come to
- Loop / notices: answers "base becomes an automated, uneventful loop, few reasons for others to live there" [doc
  gameplay-pipeline]: sellers, buyers and callers visit an established base, and a visit can go wrong.
- Exists: 25 non-hostile visit campaigns (merchant, hive, animal, drug, pilgrim, ninja trader, tax) [data]; vanilla
  caravan visits [doc economy-base-check 5].
- Lever: data: check which are dead (faction not linked, state never true); fix those; no new visit kinds before that.
- Risk: it must stay the vanilla campaign mechanic, not squads invented for the player (concept rule 2). No tribute visits.
- Sign: a trader campaign instance at the player's base in a save.
- Gate: step 3 (audit first). Effort S audit. Value 3.

### 16. What a base builds, a culture judges
- Loop / notices: base choices become politics: some buildings offend the local power, a few please it.
- Exists: "illegal buildings" in Empire cultures (hemp chain) and Holy Nation (robotics bench, skeleton bed, top benches;
  the merged list names other racks); "happy buildings" in exactly one culture, Human Skins [data].
- Lever: data (ITEMS_CULTURE). What the engine does with either field (inspection line, relation, nothing) is [guess].
- Risk: new reasons for factions to turn on the player. No invented tastes: only what a culture already forbids as goods or
  speaks about in its own dialogue; lore-check.
- Sign: inspection dialogue or relation change after such a building stands.
- Gate: step 1. Effort S once known. Value 2.

## Jobs, farms, hired hands

### 17. Third-party base rules that crept in with the merge (ASK ALONE, one question per row)
- Loop / notices: the whole base loop; these decide whether upkeep matters.
- Exists [data, docs/vanilla/check/economy-base-check.md]: field growth x5 with harvest window x2 and water changed; food
  recipes and nutrition changed; dismantling returns 100 % (vanilla floor 60 %); wall V became buildable; squad caps
  256 / 50 / 20. New from this pass: auto-turret variants from a third-party mod (research levels 3-5; gate for the first:
  2 ancient books and 1 AI core). Whether they fire without a gunner was NOT verified (operator field equals the manual
  turret's).
- Lever: data override in our stream, or leave.
- Risk: all are the player's own side and feel; some may be wanted. Third-party files stay untouched.
- Sign: values in the built record.
- Gate: step 5. Effort S each. Value 3.

### 18. Hired guards cost what their lines say (check, then ASK ALONE)
- Status 30.11: written (stream economy `guard_hire`), not installed.
- Loop / notices: money sink -> base or road protection before walls exist.
- Exists [data check 11.6]: vanilla contracts of 2,000..8,000; after the merge several lines carry stacked money effects
  from third-party social mods (for example entries of 48,000 + 48,000 + 8,000). Whether the engine charges the sum, or
  the text matches, is not known.
- Lever: data fix on those dialogue lines.
- Sign: line effects equal the amount in the line's text (offline audit); money delta in a save.
- Gate: step 1 (confirm which entries apply). Effort S. Value 3.

### 19. NPC places visibly work: from porters to fields and mines
- Loop / notices: P1; the town's food comes from somewhere you can see, and a besieged or robbed town's fields and
  machines stand idle.
- Exists: Town module (work, porter, `PRODUCTION_STARVED`), stream town schedules, Stock shelves [doc]; status written, not
  confirmed in game.
- Lever: none new. Confirm the porter and starved signs first; then extend the same module to NPC farm villages and mine
  camps where level files already place machines.
- Risk: Town once caused heap corruption (fixed; keep that fix) [doc town.md].
- Sign: porter log line plus starved production in a besieged town.
- Gate: step 7, wait for a session. Effort M. Value 3.

## Long game

### 20. A chronicle of standing, read from vanilla state
- Loop / notices: the map reports few milestones late [doc play-styles 6]. The world's own record names what fell and what
  changed because of anyone (player or NPC): leader gone, town changed hands, a band's raids ended.
- Exists: chronicle.log, Deeds, Rumors, synergy posters; world states [doc].
- Lever: runtime reading only; spoken through existing bar rumors. No rewards, no ranks, no scaling.
- Risk: it is surface (ADR 0008): worth doing only after ideas 1, 7 or 14 give it real changes to report. In-game text in
  English; lore-check.
- Sign: a rumor line backed by a world-state change in the same save.
- Gate: step 2 only after 1/7/14. Effort S. Value 2.

## Not proposed
- NPCs constructing buildings or walls at runtime: no proven call. Breaking gates by script (`Building::setBroken`, code
  only): crash and save risk with no loop it adds over a siege.
- Owning a captured city: `TownBase::setFaction` on the player's side is high risk (shops, guards, save) [doc world.md].
- Raid size by base size or wealth (ADR 0012), tribute or alliance campaigns for every faction, ore depletion (refused).

## Open reads (before any of the above becomes a task)
1. Level files: which NPC towns place turrets, farms, mines, walls.
2. When the engine recomputes a town variant, and when faction building swaps and item spawns apply.
3. Per-region count of hostile base campaigns that can actually start (range, home town, state).
4. What each of the 130 raid world-state links tests.

## Top 5
1. Idea 14, a gang's raids end with its chief: cheap audit first, vanilla mechanic, a clear late-game goal. S/M, 5.
2. Idea 7, an emptied town is fought over: the missing counter-war, on modules we have; waits for a siege sign. M, 5.
3. Idea 1, town fortunes ladder: the only honest "settlements grow and fall"; first prove one variant flip. M-L, 5.
4. Idea 8, ancient knowledge out of town shops (ASK ALONE; recount supply first): restores ruin -> research. S, 4.
5. Idea 10, audit the boss-trophy research chain: milestones that already exist, dead links fixed. S/M, 4.
