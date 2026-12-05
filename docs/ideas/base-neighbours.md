> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Base neighbours: hungry callers, guests, culture judgement (concept, no code, 30.11)

Status: decided by ADR 0016 (docs/ideas/synthesis.md section 4 items 5-7, H8); written, not built. Sources: bases-progression
BP12-BP16, cross-synergy XS15 and XS17, ecology-world EC B8 (beasts at fields: a different loop, not here), factions-world
FW13, hunger-world. Nothing here scales to the base's size (ADR 0012) and nothing takes a possibility from the player.
Facts marked [data] were read in the vanilla chain (gamedata.base, rebirth, Newwworld, Dialogue) with tools/kmod.py on 30.11;
the full merged chain of the build was NOT loaded, so a mod's later change to the same record is unchecked.

## Shared base of the three
- The engine rolls base campaigns every 6 game hours, only for loaded player outposts with people in them; the raid
  frequency and size options are the owner's and stay [doc vanilla/ref/economy-base.md "What draws raids and visits"].
- A campaign is vanilla data: key (0 assault, 3 trader visit), is hostile, territorial trigger (chance a day, range near and
  far, repeat limit), world state, announcement, squads to use, AI packages per phase, "lock / unlock campaign" on a dialogue line.
- Owners: stream base_raids (rules/base_raids.json, reserved states, fixed sids), Conductor (food_def, one writer of the
  states), GangFate (raid_push), the hunger-world feeding in Stock/Tempo. One state writer per reaction.

## 5. Starving neighbours come for the base's food and stop when fed
- Vanilla lever [data]: campaign "BASE- Non aggressive take food/ stuff": hostile, 20 forces, no trigger of its own (a template),
  AI "Loot food then run away (non violent)" in the pt2 and victory phases, retreat "Normal Raid Retreat [passive]". Inherited
  by three records only (Shek Visit Tribute x3, a tribute with a state of its own). AI task LOOT_FOOD_AND_STUFF has 5
  packages ("Looting food from base (desperate)"); vanilla guide: raiders take base food [doc gameplay-pipeline 3].
  "Food Raid - Empire Farmer Bandit": 8 forces, 0.1 a day, 1-3 km, needs Yabuta alive and Boss Simion alive.
- Already ours: states "KMM hunger: <region>" (7 regions, false in vanilla) gate Starving bandit mobs; Conductor f.food_def
  is the faction's food deficit; GangFate raises the horde's food_def from the land (raid_push).
- Smallest data-first build: one reserved state "KMM hungry: <faction>" for the few factions that already loot food (Starving
  Bandits, Dust Bandits, Cannibals; check each lists LOOTING packages), and one campaign per faction that inherits the
  template, territorial 1-3 km, chance a day small, world state = that state. The Conductor sets the state when f.food_def is over
  the famine line and clears it when the stores are back (the same numbers the HUNGER day line reads). Fed by the player
  = the base's stock sold or given to the faction's towns through trade (Stock food level), not a new dialogue.
- Player notices: raiders that take food and leave without a kill ("non violent"), only while a neighbour is hungry; they stop
  after a trade or a good harvest around them.
- Passive sign: campaign instance in WAR_SAVESTATE after a `famine` event of the same faction; module line with the state set
  and cleared; base_raids report counters (hungry states, campaigns).
- Unsupported / unproven: that a "non violent" looter really leaves the squad alone (AI name only); that an outpost's food
  is what the engine checks for a target (it checks loaded outposts with people); a lock on the campaign by a dialogue
  gift; that one state write reaches the world state at runtime (ws_set on our states is itself unproven in game).

## 6. Traders and guests visit the base, and a visit can end in a fight
- Vanilla lever [data]: key 3 TRADER_VISIT template "Base- trader visit AI" (12 forces, pt1 "Military Assemble", retreat
  "Casual Raid Retreat [passive]"); 5 records inherit it: "Merchant visit" (Traders Guild, 0.2 a day, 6-11 km, 4 forces,
  state "Player is enemy of Traders Guild" with its value unread), "Merchant Hive visit" x2 (Western Hive), "Merchant Animals
  nomad" (Nomads), "crab champion" (chance 0). "Merchant free trader visit": is hostile TRUE, 1.0 a day, 4-8 km, 4 forces,
  listed by no faction (base_raids mended the link to Free Traders): this is the vanilla visit that can end in blood.
  "Hounds base visit", "Hound Visits Ally" (key 0) are friendly or tribute calls. Vanilla: 25 non-hostile visits [BP15].
- Already ours: base_raids mended 4 dead links (Black Dog Visit, Cloud ninja raid, RHN Assault, Merchant free trader visit);
  GangFate has "Crabavan Visit", "Drug Merchant Visit" (key 3) in its own records.
- Smallest data-first build: per BP15, audit first. List which of the 25 are alive (faction lists it, state reachable), mend
  the dead links, keep their vanilla numbers. A visit ends in a fight only through what the data already says: the visitor's
  faction is hostile to the player (relations after our Deeds, Bridge, Cut), or the campaign is flagged hostile.
- Player notices: strangers with goods walk to the base; some wares are sold there; sometimes the caller is an enemy.
- Passive sign: a TRADER_VISIT or visit instance at a base in a save; the build report line of visits alive and mended.
- Unsupported: XS17's idea that Conductor travellers choose the player's base as a destination (a player base is not a
  TownBase of the model; no proven call); a squad that shops at the base's own store; a per-visit "ends in a fight" roll
  (no such field in the campaign record); the amount of goods a guest brings (squad template wares not read).

## 7. Cultures condemn buildings they ban at home
- Vanilla lever [data]: ITEMS_CULTURE "illegal buildings" (3 records read here: empire 6, "empire but more worldly" 6, holy 6; BP16 counts 4 with
  a third Empire one). Empire: hemp chain (Hemp Farm S/M/L, Hemp Processor, Hydroponic Hemp, Biofuel Distillery).
  Holy: Robotics Bench, Skeleton Repair Bed, Electrical Workbench, Research Bench IV, V, VI. Dialogue event
  I_SEE_ILLEGAL_PLAYER_BUILDING exists in the engine enum (68; marked "not currently used" in the code notes). Empire has a
  line "UC extortion rogue sees illegal building" that triggers campaign "Empire Assault Drugbust (dialogue)" (20 forces, Tengu
  alive; 65 speakers, 48 templates). Holy has no such line; "HN Visit Inspection" is UNFINISHED (20 forces).
- Already ours: the Empire chain is live (base_raids audit); law flags per item are in the law model (own-modules-audit R2).
  criminal-paths states that Kaizo cut the Holy list (benches and the bed legal on Holy land): the build's merged state was
  NOT re-read here; confirm before a task, and the restoring is an edit of our own record (no mod is touched).
- Smallest data-first build: (a) restore the Holy list in the merged culture where Kaizo emptied it; (b) for Holy one line
  "sees illegal building" on Holy patrol packages with a small relation action (a Diplo-style DIALOG_ACTION, cap
  and one per base per time); (c) the visit: a Holy tribute-style call (reuse "HN Visit Prayer", 0.5 a day, 8 forces) gets its
  chance lifted only when a banned building stands within range, if a world state for that can be set by the runtime.
  Other cultures: nothing is forbidden in their lists, so nothing is added (no invented tastes). The one "happy buildings"
  culture (Human Skins) may give a small relation plus on its own building list: same line mechanism, later.
- Player notices: Holy guards remark on a research bench or a robot bed and the relation sinks; their prayer visit comes
  more often; Empire guards keep the drug-raid answer to hemp.
- Passive sign: the dialogue line fired in debug.log; Holy relation in the save after such a building stands; Holy prayer
  visit instance count against the base.
- Unsupported / unproven: what the engine itself does with "illegal buildings" (inspection, relation, nothing: [guess]);
  that the event 68 fires at all; a way to read "this building stands near this patrol" in Lua (no proven call).

## Lore check 30.11 (merged chain, 106,849 items): corrections that win over the text above
- 5: the template "BASE- Non aggressive take food/ stuff" is not found by name in the merged chain; the loot packages exist
  (AI_PACKAGE 2667 "Loot food then run away", 64228 non violent; AI_TASK 2590). Starving Bandits (1305) have no food
  campaign; Cannibals have 18943 "BASE- standard cannibal raid", Dust Bandits 16854 (invasion). The famine trigger and the
  stop when fed are our build decision (ADR 0016 item 5), not vanilla lore: built only from our own state, marked as ours.
- 6: "Merchant free trader visit" (62762) carries no "is hostile" key in the merged values: not hostile as far as the data
  says. A visit ends in a fight only by the visitor's faction relation; no per-visit roll exists.
- 7: Holy "illegal buildings" in the merged chain (ITEMS_CULTURE 51785-rebirth.mod) are Sailback Generator and Racking
  Researcher IV, V, VI, not the benches named above. Empire: the record is "Empire peasants illegal buildings"
  (1535209-Books+.mod, the hemp chain). Only these two cultures ban buildings. Human Skins "happy buildings": Skinning
  Station, Peeler Machine (71-Brotherhood of Flesh.mod). No Holy "sees illegal building" line exists; event 68 is untraced.

01.12: items 5-7 not built: vanilla base visits and raids cover them (owner's word).
