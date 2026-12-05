> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Ideas, front: factions, wars, territory, leaders, world states (29.11, playtest word)

Marks: [data] read on 29.11 from the merged third-party game data (the stream view: without the KMM streams and the late
mods) or from our built .mod files where said; [log] from the logs of the last session; [doc] from the named document;
[guess] inference, not checked. Nothing here is built. Gate = the seven steps of docs/decisions/0011 (1 described,
2 placed, 3 not already there, 4 not refused, 5 whose side, 6 own system, 7 engine); "open" names the unanswered steps.
Effort S/M/L, value 1-5. Not proposed because refused: alliance campaigns, tribute campaigns for every faction, an heir to
a dead boss, scaling, squads for the player only, surrender or mercy actions.

## What the data holds
- 294 FACTION records, 379 live FACTION_CAMPAIGN records. Links on campaigns: world state 221, loss trigger 128,
  trigger player ally 65, special leader 54, faction override 56, victory trigger 41, specific target NPC 2. [data]
- 32 live campaigns are referenced by no record at all (no faction list, chain link, dialogue line, character or template
  that inherits them); none of our built mods references them. 37 more have no way to start and are only inherited from
  (some are plain templates). [data]
- Dialogue starts campaigns through 164 line links; lines lock a territorial campaign 13 times and unlock one 7 times.
  The character field "death triggers" (an assault that starts when this character dies) is used by one character. [data]
- 36 factions with 8 or more squad templates list no campaign, among them Holy Nation Outlaws (16 town records), Empire
  Peasants (27), Tech Hunters (17). [data]
- Towns: 363 town records carry "override town" links; 647 of those links change the owner. The commonest swaps are United
  Cities to Empire Peasants, Holy Nation to United Cities, back, and Holy Nation to the Shek Kingdom. [data]
- Our own takeover states: 233 town-owner pairs for 105 towns (rules/ws_own_ids.json). Of 224 own town variants in
  KMM_Elite.mod, 208 bring residents, 96 bar squads, 38 roaming squads, 14 a trade culture, 9 trade prices. No squad
  template outside those variants reads our takeover states. [data]
- Faction ranks exist on 14 faction records (United Cities 8 up and 6 down, Holy Nation 5 and 6, Shinobi Thieves 4 and 3).
  The rank condition is used 63 times, the "raise rank" action by 13 action records. [data]
- The war lever the runtime counts on, triggerCampaign, has no game trace; none of 33 saves holds an active or requested
  campaign, vanilla ones included. [doc: engine/npc-control.md 1.4] The kept debug.log has no campaign line; the war
  journal kept in logs (last written 26.11) has 17 "raid ... applied" and 13 "treaty signed" lines. [log] What of them reached the engine is not
  read. [guess: mostly model numbers, per modules/runtime/conductor.md "known defects"]

## A. Wars that can be seen

### 1. War bands on the border (data-made front lines)
- Loop and notice: P1, P2. Where two NPC powers are at war, each sends war bands into the land between them. The player
  walks into other people's battles and their leftovers (loot, wounded, prisoners).
- Exists: hostile squads fight on sight; biome homeless spawns with weights, squad "world state" gates (121 vanilla
  templates) [doc: engine/world.md]; bridge states answered from the live core [doc: modules/runtime/bridge.md].
- Lever: data. Copies of each side's own patrol templates, added to the shared border biomes, gated by a reserved state.
  First version needs no runtime: a fixed list of standing vanilla wars (Holy Nation against Shek and United Cities,
  Reavers, Berserkers). Second version: ws_set from the live relation.
- Risk: spawn share (homeless spawns are weighted by sum, so war bands push bandits down); performance; the ws hook is
  logged installed, its effect not confirmed. No player side.
- Passive sign: squads of both new templates in saves in one biome; wounded or dead of one with the other as last
  defeater.
- Gate: 1-6 pass (concept P1; 0009 same law for everyone). Open: 3 (count how often the two already meet today), 7.
- Effort M. Value 5.

### 2. A conquest moves the border (territory follows the banner)
- Loop and notice: P1, P3. After a town changes hands, the new owner's patrols walk the roads around it, his guards,
  law, shop goods and bar crowd are in it; the old owner is no longer on those roads as before.
- Exists: own town variants and ws_set (LINKN, stream-elite); only 38 of 224 variants bring roaming squads and 14 a trade
  culture [data]; the biome spawns around a town do not read the takeover [data].
- Lever: data. Complete each own variant from the new owner's defaults (trade culture, prices, bar and roaming squads,
  law-carrying guard templates); add road copies of the new owner's patrols to the town's biome gated by the same state.
- Risk: a variant applies when the zone reloads; the save keeps replacementTown, so ids stay append-only; biome spawns
  cover a whole biome, not one town. Contraband and guard law change for a player who walks in (that is the world, not
  a player setting).
- Passive sign: GAMESTATE_TOWN.replacementTown is ours and the town's squads, shop stock and road squads match the owner.
- Gate: 1 pass (map 9), 2-6 pass. Open: 7 (no takeover has been seen in game yet; read one first).
- Effort M. Value 5.

### 3. Prove the war lever, or move wars onto levers that work
- Loop and notice: every war loop. Today a siege, a Conductor raid and their end (town falls) hang on a call never seen
  to run.
- Exists: Siege (engine campaign, with a fallback dice roll); data says military campaigns aim at the player's town and
  NPC-against-NPC use is unconfirmed [doc: modules/runtime/siege.md, engine/data-fcs.md 3.3].
- Lever: runtime probe already specified (engine/npc-control.md 8, row 9). If it fails against an NPC town: a siege is
  made of proven parts, a persistent squad with a gate patrol package near the town, outcome by the module, owner change
  by ws_set.
- Risk: an untraced engine call (crash lock needed).
- Passive sign: "campaign: triggerCampaign ok" and an active campaign in WAR_SAVESTATE; or besiegers' squads at a gate
  in a save.
- Gate: all pass as repair of a written module (ADR 0001). Open: 7.
- Effort S for the probe, M for the replacement. Value 5 (unblocks 4, 5, 9).

### 4. Every reported war leaves a mark in the world
- Loop and notice: P1, P3. "Red Sabres raided Swamp Ninjas and carried off goods" is true: the two are now enemies in
  the engine, the loser's town sells less, the winner's more, and the next patrols of the two fight.
- Exists: war journal and Rumors read it; setRelation works [doc: engine/world.md]; Stock moves prices and shelves.
- Lever: runtime. One rule in the Conductor: an event enters the journal only with its engine effect (relation delta,
  stock move at a named town, or a squad). Events without any effect are not told.
- Risk: low; relation drift between NPC pairs is saved. Check against the neighbour-peace floor.
- Passive sign: journal line, then kmod.py shows the pair's relation changed and the store of the named town moved.
- Gate: all pass (one loop one owner, concept rule 5). Open: 7 (first read which actions already write the engine).
- Effort S-M. Value 4.

### 5. The winners stay: visible occupation after a siege or raid
- Loop and notice: P1, P3, P5. A taken outpost is not just re-flagged: the storming band stands in it, guards the gate,
  throws out strangers, cages captives, then goes home or settles.
- Exists: a campaign record "BASE assault with occupation" that no record references [data]; squad signal "occupy
  conquered town" and TownBase occupiers in the engine; the guides describe Gorrillo Bandits,
  Grass Pirates, Yabuta Outlaws and Bloodraiders occupying places [doc: ref/factions-extra.md].
- Lever: data package with the occupation signal and the existing guard, evict and cage tasks, given to the storm squad
  by replaceAIPackage (assignment proven and kept in saves; behaviour not).
- Risk: a squad stuck in a town; engine owner and occupier disagreeing. Do not call TownBase setFaction.
- Passive sign: the storm squad inside the taken town in two saves some days apart, with the package.
- Gate: 1-6 pass. Open: 3 (which vanilla packages occupy today), 7.
- Effort M. Value 4.

### 6. Opportunists: a weakened power loses its roads
- Loop and notice: P1, P3. When a power loses towns by war (not only a named leader), its enemies and the local bandits
  come into its lands; trade roads there turn bad.
- Exists: vanilla does it for named leaders only (patrol frequency falls after the Holy Lord) [doc: ref/factions-world.md
  5]; our bridge already answers a "weak gang" state from engine facts.
- Lever: bridge state "power has lost N towns" (count of our applied takeover states) plus data biome spawns of raider
  templates gated by it.
- Risk: stacking with vanilla fall states; caps per biome needed.
- Passive sign: debug.log state-on line and the gated templates present in saves.
- Gate: 1-6 pass. Open: 7; depends on takeovers happening (idea 3).
- Effort M. Value 3.

## B. Leaders, succession, splits

### 7. A crisis you can see (succession without an heir)
- Loop and notice: P3. When a head of a faction dies or is caged, for some weeks the faction pulls in: fewer road
  patrols, nervous gate guards, bar talk of who gives orders, quarrels at its edges. No new boss is invented.
- Exists: Conductor succession crisis (45-120 days, strength -15%, activity x0.4), one such line in the kept
  journal [log]; vanilla "leader dead" states change towns only for named leaders.
- Lever: bridge state "faction X in crisis"; data lines for guards and barmen; gated splinter spawns. Replaces nothing
  vanilla does.
- Risk: low. Must not duplicate vanilla fall states or boss aftermath (one owner: skip factions vanilla already covers).
- Passive sign: crisis journal line plus gated lines or squads in the save.
- Gate: 1-2 pass, 4 pass (no heir). Open: 3 for the great powers, 7.
- Effort M. Value 3.

### 8. Splinters that exist on the ground
- Loop and notice: P3, P4. A split or a warlord means a new band with its own men camping in the old faction's land,
  hostile to it, not only a number going to -50.
- Exists: Conductor shards (up to 6 sleeping factions woken, start relation -50 to the parent); vanilla splinters of the
  Shek are the model [doc: ref/factions-world.md 3]. The activation code
  moves model strength, wealth, model towns and a relation; it creates no squad (Conductor World, KC.activate).
- Lever: data: each shard's own squad templates (or copies of the parent's weakest roaming squads, as in aftermath) in
  the parent's biomes, gated by a reserved state per shard.
- Risk: lore (each shard needs a lore-check); spawn share.
- Passive sign: shard activation line, then its squads in a save, fighting the parent.
- Gate: 1-2, 4, 6 pass. Open: 3 (whether a dormant faction already has biome spawns in the data), 7.
- Effort M. Value 4.

### 9. Wire the vendettas that sit dead in the data
- Loop and notice: P1, P3. A power sends a party after a named enemy of another power: an assassination or a rescue that
  the player can meet on the road, join, or profit from.
- Exists: field "specific target NPC" ("for assassination or rescue", only if the character exists) [data: fcs.def]; two
  records use it, both listed by no faction, e.g. a Holy Nation assault on Esata gated by "player is ally of Shek". [data]
- Lever: data: list such campaigns on a faction; new ones for a few vanilla blood feuds, with special leader and loss
  trigger.
- Risk: whether the engine lets a campaign walk at an NPC is unknown; the data note says military campaigns aim at the
  player's town [doc]. If it only works with the player nearby or as ally, say so and keep it narrow. The Esata record
  reaches the player's allies by design.
- Passive sign: WAR_SAVESTATE campaign with an NPC target.
- Gate: 1 open (no guide describes NPC-targeted campaigns), 2, 4-6 pass. Open: 1, 7.
- Effort S. Value 3.

### 10. Death triggers: killing a chief starts something at once
- Loop and notice: P3, P4. Gang chiefs that today die with no answer get one: their people march (once, with a delay),
  whoever killed them.
- Exists: boss revenge in synergy fires on "not alive (player)" and is capped at 60 campaigns; NPC-made deaths get no
  campaign from it [doc: modules/data/stream-synergy.md, rules/synergy.json]. "death triggers" is a plain data field
  used once [data]. 128 unique characters have faction importance 5 or more; 57 of them are read by no town variant
  and no campaign (mostly third-party bosses) [data].
- Lever: data only.
- Risk: whom a death-triggered assault targets when an NPC killed the chief is unknown; if it always goes for the
  player's squad it breaks "one law" and must not ship. Must not double synergy revenge or Nemesis.
- Passive sign: campaign in the save after a chief's death.
- Gate: 2, 4 pass. Open: 1, 3, 5 (target), 7.
- Effort S. Value 2.

### 11. Vassals break from a broken lord
- Loop and notice: P3. When an overlord loses its head or its towns, a vassal or a client stops obeying: relations sour,
  their squads quarrel, the tie shows in bar talk.
- Exists: 14 seeded vassal ties and defence pacts, treaty trust and betrayal in the Conductor
  (rules/conductor_world.json); the ties have no engine face besides relations.
- Lever: runtime setRelation (proven) on the crisis or weak state; one journal line.
- Risk: neighbour-peace floor must win inside shared towns; relations are saved.
- Passive sign: journal line and the changed pair in the save.
- Gate: 2, 4 pass (a tie breaking is not an alliance campaign). Open: 1 (vanilla factions rarely change sides), 7.
- Effort S. Value 2.

### 12. A war of attrition shrinks the loser
- Loop and notice: P1, P3. A faction that keeps losing squads fields fewer and smaller ones for a while.
- Exists: engine prosperity per faction: a defeated squad template and a dead special character lower it, time restores
  it; "max prosperity" and "roaming population" on every faction [doc: engine/world.md Prosperity; headers only].
- Lever: read first (prosperity multiplier in a log). If it already shrinks spawns, use it and drop the model's own
  strength number; if not, bridge states with thinner spawn sets.
- Risk: unread engine objects (crash lock).
- Passive sign: a probe line per great power over several sessions.
- Gate: 3 is the question. Open: 1, 3, 7.
- Effort S to read, M to use. Value 3.

## C. The player's standing among factions

### 13. Treaties that bite: pay and the raids really stop
- Loop and notice: P3, base loop. A non-aggression or tribute deal with a gang or power locks that faction's raids on
  the player's base for the term; breaking it unlocks them. Cannibals and others who do not talk stay as they are.
- Exists: Diplo deals change only relations; raids "regardless of relation" ignore them [doc: ref/factions-world.md 7];
  dialogue lines can lock and unlock a territorial campaign (13 and 7 uses) [data].
- Lever: data: lock lines in the Diplo answers; the unlock on a later line (end of term, broken deal, hostile greeting).
- Risk: no timer unlocks a campaign by itself, so a term needs a line that is surely spoken or the lock is permanent;
  whether the lock is saved is unknown. Changes the raids the player gets: ASK ALONE.
- Passive sign: after a deal, no campaign of that faction against the base in later saves; the lock line in debug.log.
- Gate: 1, 2, 4 pass. Open: 3, 5, 7.
- Effort S-M. Value 4.

### 14. Service raises rank in the great powers
- Loop and notice: growth and law loops. Handing bounties and prisoners to the Holy Nation or the United Cities raises
  your title; guards greet by it, low ranks are searched, high ranks are waved through; misdeeds lower it.
- Exists: rank ladders with names on both powers, rank condition and raise action; of the raise lines sampled by text,
  most belong to guild joins (Shinobi Thieves, Surgeons, Deadcat) [data]. Whether any line raises the two great
  powers' rank today is not checked per speaker. [guess: little or none]
- Lever: data dialogue lines only.
- Risk: must not copy alliance benefits that +50 relation already gives. Changes how powers treat the player.
- Passive sign: playerRank of the faction above start in the save.
- Gate: 1 partly (guides name rank titles), 2 pass. Open: 3 (map what raises rank now), 7.
- Effort M. Value 3.

### 15. A reputation that travels between rivals
- Loop and notice: P3. Doing a power's work is known to its enemy: after you hand a Holy Nation wanted man to Heft or a
  noble to the rebels, the other side's officers say so and their price for peace goes up.
- Exists: leader hand-in effects are huge and fixed (-75 / +70) [doc: ref/factions-world.md 1]; small deeds change one
  relation only; Bridge ripple cools allies of a harmed faction.
- Lever: do not add relation sums; only lines gated by existing relation and alliance states, and the Diplo price.
- Risk: mostly surface; keep small.
- Passive sign: gated line in the log; Diplo decision line naming the rival.
- Gate: 2 weak (talk more than behaviour). Open: 2, 7.
- Effort S. Value 1.

### 16. Visits between powers that you can stop or rob
- Loop and notice: P1, P2. Envoys, collectors and prayer parties walk between faction towns, not only to the player's
  base. They carry money or goods; losing one sours two factions and starts talk.
- Exists: visit campaigns aim at player bases (Holy Nation 2, United Cities 2, Shek 3, Traders Guild 1, Western Hive 3
  non-hostile or visit entries) [data]; caravans and persistent squads with a target town exist.
- Lever: data templates and town-to-town travel package (off-screen travel proven, arrival never seen); runtime spawn with
  a target town and a registry. This is a few named routes, not tribute campaigns for every faction.
- Risk: squad loss off-screen (4 of ours vanished once); overlaps Traces caravans (one owner).
- Passive sign: the keyed squad closer to its target town across two saves.
- Gate: 1 pass for visits to bases, open for NPC-to-NPC; 4 pass if kept to named routes. Open: 3, 7.
- Effort M. Value 3.

## D. World states and housekeeping

### 17. Audit the 69 dead campaigns and the factions without any
- Loop and notice: retaliation loops that were written by the base game or the mods but can never start (among them
  "Empire hunts player" after Longen and after Tengu, "Merchant free trader visit", a drug-peddler ally record, Hive
  last-assault variants). [data]
- Exists: reach = faction list, chain link, dialogue or death trigger.
- Lever: data: for each, find whether a live twin replaces it; connect only those with a lore reason and no twin. Add the
  build check "a KMM campaign must be reachable" (engine/squads-ai.md already states it as an unverified invariant).
- Risk: some are unfinished or retired on purpose (a block is named UNFINISHED); waking them can double raids on the
  player: ASK ALONE for any that targets the player.
- Passive sign: build report; campaigns of the connected ids in saves.
- Gate: 3 is the work itself. Open: 1, 5.
- Effort S. Value 3.

### 18. World states that the world notices
- Loop and notice: P3. When a town falls or a leader is gone, the road crowd changes with it: refugees from the fallen
  side, scavengers and looters where the fight was, deserters in neighbouring bars.
- Exists: vanilla motley remnants after great leaders; our boss aftermath (skips the great powers), Traces refugees.
- Lever: data: the same aftermath rule keyed on our takeover states instead of boss deaths; copies of the losing
  owner's weakest roaming squads.
- Risk: one owner with Traces refugees (merge, do not add a second refugee loop).
- Passive sign: gated templates in saves after an applied takeover state.
- Gate: 1-6 pass. Open: 3 (what Traces already spawns), 7.
- Effort S-M. Value 4.

### 19. Make the relation table of the powers a checked part of the lore
- Loop and notice: who attacks whom, on every road. The merged data give the Traders Guild an explicit +100 toward the
  Holy Nation, the Shek and the Western Hive [data], while the guides describe coexistence with the Shek and a United
  Cities alliance [doc: ref/factions-world.md 3]. Relations are per side, so such entries decide who helps whom.
- Exists: tools/world_audit.py counts links and contradictions.
- Lever: data check against the vanilla record per pair; correct only what a merge added without a reason (new game).
- Risk: relations live in the save; lore-check needed; third-party intent may be real.
- Passive sign: audit report; no NPC fights between pairs meant to coexist.
- Gate: 1 and 3 first (compare with the vanilla pair values). Open: 1, 6.
- Effort S. Value 2.

## Ranking (top 5)
1. Idea 2, a conquest moves the border: takeovers already exist and today change little around the town; data only.
2. Idea 1, war bands on the border: the most visible form of "the world fights without you", first version data only.
3. Idea 3, prove the war lever or rebuild wars on proven parts: sieges and NPC raids depend on it.
4. Idea 4, every reported war leaves a mark: cheap, removes the gap between the journal and the world.
5. Idea 13, treaties that bite (asked alone): makes diplomacy act on the raid loop with two existing data links.
Close behind: 18 (aftermath of a fallen town), 8 (splinters on the ground).

Order that does not stack unconfirmed behaviour: first read the next session for a takeover and a campaign line (idea 3
probe), then one data batch (2 or 1), then the rest.
