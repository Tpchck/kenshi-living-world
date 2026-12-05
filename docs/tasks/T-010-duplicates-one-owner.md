---
id: T-010
status: installed 2026-11-26 12:39 (main 0055824), signs pending (docs/state.md)
block: playtest 24.11 "general duplicate check: NPC, factions, loot, research, buildings, situations, dialogues, role mechanics"
decision: docs/decisions/0001 (one loop, one owner), concept rule 4
install: after review
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-010. Duplicates: one owner per thing the player sees

## Audit 25.11, part 1: NPCs, factions, squads, races, uniques (merged view, 150 057 records)
- Faction families split across mods (no merge where Reactive World chains need own sids; rename and give relations):
  - Dust bandits: "Dust Raiders" twice (Bandit Variety 5003620 canonical; Reactive World 1531924 renamed); RW dust
    factions get the BV relation set (now 3-5 relations, default -10).
  - Cannibals: 15 RW tribes with 0 relations (default -100: they fight each other and Canhead Exiles): one relation block
    for the cannibal family.
  - Astartes loyalists 10 factions: 4 TEXT TEXTURE ones that never spawn folded into 1034.
  - Skeletons 5 (Floodlands empty -> 42088), BV Ronin clans 5 stubs -> one Ronin faction, Poachers 2 (align relations).
- Stub copies with a vanilla name (0 towns): The Holy Nation (cook_set, 15 dialogues), HN Outlaws (Band of Exiles, 2 squads,
  5 dialogues), Drifters, Second Empire x3, Outlaw (CanyonKillerBounty), Old Machines (HTDEnforcers), Gunsmiths: retarget
  their squads/dialogues to the real faction; Diplo/Behavior skip same-name stubs.
- Characters: Shek Retainer copy without race and weapons in 33 towns (Power Station Occupation) -> 43074; Samurai
  Conscript BV copy -> rebirth 54292; Scavenger -> Minor Faction Overhaul 27; Mercenary Captain RW copy under-geared.
- Lore uniques twice: "Four-Teeth" Milton (Mud Town and the Hub: keep the Hub), Goat Man (Cornelius and BV Tower of Goats:
  one), Rust (rename one); White Wolves and Gutters names (rename).
- Our own: KMM_Fix aftermath squads (identical marauder/drifter copies per dead boss stack spawn weight in shared biomes:
  one per region or a cap); about 60 KMM records with no remaining reason (Elite orphans 5/12/101-103/111-113, Levi Ronin
  Elite = source, Traces Crystal Relics = Soulbody Brewing Spider, survivors-of-boss member copies, 3 identical
  Terminators in one squad, orphan STATS/squads).
- ACP races: 1 586 unused placeholder races, 475 208 race-list refs (load time, memory): KMM_Cleanup step after a test.
- Note: build KMM_Traces sids 600-900 differ from the installed ones (1 408 vs 1 414 records): the next install changes
  their meaning in the running save (accepted, ADR 0005; signs from a new game).

## Audit 25.11, part 2: items, research, buildings (merged view, installed mods.cfg order)
- Items: 10 072 records, 4 419 live. Armour clones solved (3 025 clone extras, 6 live). Live ITEM clone extras 335 are
  books/notes with own text (exclude from clone logic). Real clusters:
  - gunpowder weapons and ammo across 6-7 mods (Flintlock, Musket, Flintlock Pistol, Blunderbuss; ~6 ammo lines);
  - 14 KMM_Wardrobe slot copies with the vanilla name (Square Goggles, Drifter Goggles (neck), eyepatches, bandanas,
    scarves): rename with a slot suffix;
  - Wrench x2, String of Cats x2, Garru Backpack x2, Lasgun x2, Oodachi x2, Dried Grand Fish x2, Dried "Meat" x2:
    canonical = record with more refs, move vendor/research/crafting refs, never delete records;
  - recolour families outside the wardrobe (backpacks, Strips of fabric, horn wraps, Plate Jacket, Combat Armor, Soulbody
    drinks): count each family as one entry in economy vendor fills too.
  - dedup_canonical: rerun (+2 clone groups, +1 family) and extend to WEAPON/CROSSBOW and same-name rules.
- Research: 1 258 records, 1 224 reachable. KMM_Tech relic path vs WH40k Imperial Forces / TEXT TEXTURE / DKoK techs:
  ~300 double unlocks, two Relics paths (29 techs) -> one owner: KMM_Tech keeps the unlocks, matching enable refs removed
  from the mod techs (empty techs hidden by the dead-research step). Crafting Redux: 44 techs add nothing over vanilla ->
  hidden (blueprint only), Redux anchors used by KMM_Tech stay. Same-name techs (Gunsmithing, Tachi x2, Outpost Type V) ->
  one each. Research categories 31 (incl. Chinese and lowercase) -> category map like build.json (~15).
- Buildings: 1 579 menu entries in 55 categories; ~165 extra working entries: research bench 21 (tiers as variants of one
  entry per family), food storage 9-10 per food (fold at >= 80 % list overlap), STORAGE - Old 62 entries / 359 buildings
  ("(old)" folds into its twin), stone mines 11, generators 9, water 12, flour 6, plates/bars, stoves, looms, drills,
  SC hydroponics vs camping planters, lockers. Only `building group`/`category` and research `enable buildings` change.
  Check first (engine-lookup): a group does not show unresearched variants.

## Audit 25.11, part 3: situations, dialogues, role mechanics (top, by what the player sees)
1. Bounty hunters on the player from 5 sources (vanilla, living law row, Traces bounty_hunt, Outlaws manhunt, Nemesis
   naming + second event): Traces decides (counts vanilla and living hunters near the player first), Outlaws manhunt only on
   its criminals, Nemesis adds fields to the Traces event (KMM_Traces.lua:940-965, 1091-1120; KMM_Nemesis.lua:1249-1271).
2. Revenge for a dead boss twice (synergy revenge/hunt campaigns + Nemesis avenger 30 %): data owns it; Nemesis skips the
   avenger when the synergy revenge world state exists (KMM_Nemesis.lua:1327-1384; synergy.py:5-10).
3. Raids on the player's base: Conductor ignores campaign `tech` set by "No raids for small bases" (35 campaigns) and counts
   only its own raids (KMM_Conductor_Sync.lua:70-103, 175-204): pick tech <= player's, count vanilla campaigns at the player.
4. Player hunger from running in three layers (Tempo hunger_extra, Metabolic Traversal plugin, vanilla): the plugin owns it;
   Tempo player hunger drain off, fatigue kept (kmm_tempo.lua:195-206; conductor_params.json:345).
5. Body salvage: KMM_Native salvage/butcher and the rebuilt HarvestOrgans DLL hook the same context menu: one owner per body
   type (HarvestOrgans people, Native robots/animals).
6. Greeting lines stacked: 78 vanilla dialogue packages get "I see a neutral squad" lines from KMM_Fix (1 837) and another mod;
   world-reaction lines diluted (rumors VISIBILITY 5.6 %): gated KMM_Fix lines first, no ungated filler where Talkative
   Kenshi already fills.
7. Bridge ripple feeds Deeds as fake player deeds (kmm_bridge.lua:104-114, KMM_Deeds.lua:376): Deeds skips Bridge calls,
   or ripple removed in favour of the Conductor ally obligations.
8. Three wanted-men registries adding engine bounties (Outlaws, Fates, Nemesis): Outlaws is the one list; others call it.
9. "You again" in three layers (synergy recognition, Nemesis, vanilla): Nemesis only for its rival, one line.
10. Town talk about the same deed (Nemesis town talk, Rumors): Rumors decides what is told.
11. One raid -> Traces column + Siege besiegers + capture column/garrison/refugees: Traces skips while Siege holds the town.
12. Bounty values: "More Bountys" and "Bounties" edit the same 13 characters: one source.
13. Starting relations, three writers (Law and Order mod, KMM_Behavior seed, Conductor first absolute write): runtime
    writes only changes (needs a probe; own step).
14. "Not lowering relation by battle" vs synergy importance raise on 28 characters: one policy.
15. Join after a lost fight: living bars line vs RecruitPrisoners on 232 leaders: living only for those not prisoners.
16. Squad persistence vs PersistentPrisoners plugin: T-004; never release a squad with members in a player cage.
17. Trader shelves: Stock adds items over vanilla restock: Stock changes restock instead of adding.
18. Trader cash claimed by tempo.md and stock.md, run by FixShoppingWages: docs fixed, Tempo cash stays off.
19-25. Two events per hunter spawn; capture news vs Reactive World towns; queen-dead world state defined twice
    (Hiver_Expansion vs Reactive World); "wanted posters" text without posters; two weak-gang measures (Bridge vs model);
    Elite double gate (done in T-003); biome dialogues edited by 4-6 mods (accept).

## Steps (one commit each; verify_all green; second review on runtime steps)
1. Situations 1-5, 7 (after T-007 is merged: same Lua files). 2. Situations 6, 8-12, 14-19, 21-23. 3. Research (one relic
path, Redux 44 hidden, same-name techs, category map). 4. Build menu folds (engine-lookup first: unresearched variants of a
group hidden). 5. Items (gunpowder cluster, slot-copy renames, same-name pairs, dedup_canonical extended). 6. NPC/factions
of part 1 (stubs retargeted, Shek Retainer, Conscript, Scavenger, Milton, Goat Man, KMM orphans, aftermath cap) together
with T-011 C/D. 7. Relations 13 and capture news 20 with probes. ACP races cleanup last, after a test of armour race refs.
Examples in the owner's words are examples: the implementer decides the details by the concept and the facts.
