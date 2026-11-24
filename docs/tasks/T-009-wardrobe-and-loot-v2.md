---
id: T-009
status: ready (after T-006; continues its step 5)
block: playtest 24.11 "a catalog of all items, a conscious wardrobe down to the smallest detail, loot groups per faction, frequent items from saves against the lore"
decision: docs/decisions/0004 (rule 6), 0005, 0001
install: after architect review of each step commit
---
# T-009. Wardrobe and loot v2: lore catalog, faction loot groups, frequencies from saves

## Goal
Every item in the world has a known origin and lore group; every faction has a loot group (what its people wear and
carry, what its dead drop, what its shops sell, what its lairs and ruins hold), drawn from that group by role and place.
A repeatable report from saves shows how often items really appear and flags what clashes with the lore.

## Facts (architect's review 24.11: 32 saves, 16 worlds, 11 761 NPCs; catalog of 24.11)
- Catalog covers ARMOUR, WEAPON, CROSSBOW and backpacks only (tools/catalog.py:152-156). ITEM/MAP_ITEM (1790 in
  data/items_audit.json: books, food, trade goods, drugs, blueprints, limbs ...), LIMB_REPLACEMENT and ARTIFACTS have no
  origin, culture or tier.
- Origin: 732 items (30 %) `generic`; 427 of them are sold in shops, `sold_in` is never used to derive an origin. 649
  `culture:` items are worn by several factions (culture = majority wearer). 968 items match no style. 542 items are neither
  worn nor sold.
- No "faction loot group" exists. Lairs, edge lairs, ruins and treasure pick by value or place type only
  (tools/streams/fix.py:196-261, 558-656); wardrobe pools (wardrobe.py:295-307, data/wardrobe_tiers.json: armour only,
  own + trade) are separate from shops (stock.py:81-122 picks weapons by global stat_score) and from loot.
- Lore-free decisions: faction wealth set for 11 factions only (wardrobe.json:57-165); crossbows and backpacks from the
  whole catalog (wardrobe.py:857, 889-905); firearms any allowed gun (879); trophy pool without coherence filter (298-301);
  relations made symmetric with setdefault (223-228), so one-sided hostility makes a trophy source both ways.
- Saves: the main factions fit their lore (UC samurai/peasant, HN Hessian and holy plate, Hivers Stickman, ninjas in rags,
  WH gear inside WH factions; WH leak on vanilla factions 6.4 % in the 15.11 build -> 0.3 % now). Clashes:
  catalog-excluded 2333.mod Machinists exoskeletons (missing skeleton) worn in 12 of 16 worlds (UC 352, Tech Hunters 321);
  Hub HN Outlaw civilians in Swamper Turtle armour and Azuchi Ronin T5; monotony: Starving Bandits Iron Club 90 %,
  Manhunters Spiked Club 98 %, Grayflayers one sabre 100 %, Syndicate Leather Hive Vest 98 %, Fallen Gang Unholy Plate 87 %.
  The saves cover only the Hub/Border Zone, Flats Lagoon, Bast/Stoat, Heng/Heft: Shek heartland, swamps, Black Desert,
  Ashlands, Vain, Arach, Leviathan coast never loaded.
- gear_reach sees only ARMOUR and WEAPON (gear_reach.py:41): crossbows, backpacks, belts, necks are a blind spot.
- Scripts that read saves already exist (scratchpad of 24.11: w1_collect.py, w3_res.py, w7_analyze.py over kmod.read).

## Steps (one commit each; verify_all green)
1. Save frequency tool. tools/gear_freq.py (from the 24.11 scripts, kmod.read): per save and over all saves, worn and
   carried items per faction and squad, tier mix on the arms scale, top items per slot, monotony (share of the top item per
   slot), clash flags against the lore groups of step 2, regions covered. Output data/gear_freq.json + a text summary;
   session_report gets one line with the clash count of the newest save.
2. Lore catalog. data/catalog.json extended to every item type (ITEM, MAP_ITEM, LIMB_REPLACEMENT, ARTIFACTS, CONTAINER):
   `origin` also from shops (sold_in: the culture of the shop owners), mod families and set names; `lore_group` (culture,
   or tech / relic / savage / selfmade / civilian / trade good) from rules/streams/catalog_lore.json (rules first, regex last,
   every rule with `_why`); `unreachable` reason for items neither worn, sold nor looted. Report the groups still unknown.
3. Faction loot groups. rules/streams/loot.json: per culture (the T-006 step 5 profiles) the item groups it makes, wears,
   trades and loots, by role and place; one table feeds wardrobe pools (all slots incl. crossbows, backpacks, belts, necks,
   inventory belongings), trader VENDOR_LIST of that faction's shops, the inventory of its dead (CHARACTER inventory), and
   the lairs, ruins and treasure owned by or near that faction (fix.py treasure/ruins pick by owner group, value bands
   kept). Trophy pool gets the coherence filter; relations not made symmetric; crossbows/firearms by the faction's tech.
4. Fix the clashes the tool reports: excluded items never worn (wardrobe drops refs to catalog_excluded items, or the mesh
   is fixed if the file is only misnamed); Hub HN Outlaw civilians to their profile; monotony below 0.6 per slot for factions
   with >= 20 NPCs by adding own-culture variants (not foreign ones); gear_reach covers crossbows, backpacks, belts, necks.
5. Balance corridor over the whole world: build check that each faction's shares (gear map) and the save frequencies of
   the newest save agree within the profile corridor; differences listed with the cause (data vs engine spawn).

## Out of scope
Shop tier ceilings by town type and relic crafting (block "progression by place", not chosen yet).

## Files
tools/catalog.py, tools/gear_freq.py (new), tools/gear_reach.py, tools/streams/{wardrobe,fix,economy,stock,_shared}.py,
rules/streams/{wardrobe,catalog_lore,loot}.json, data/catalog.json, tools/session_report.py, docs/modules/data/
stream-wardrobe.md, stream-economy.md (loot sources), stream-fix.md (lairs, ruins).

## Acceptance
- verify_all green; each new check fails on a planted violation; gear_freq on the 24.11 saves reproduces the 24.11 review
  numbers (within 1 %).
- New game (gear_freq on the owner's save): no catalog-excluded item worn; no clash flag on the main factions; monotony
  < 0.6 per slot; loot of a faction's dead and shops from its loot group.
