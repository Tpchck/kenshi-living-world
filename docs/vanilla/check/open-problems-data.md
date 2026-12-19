# Open problems checked against the data

Lua and plugin files named here belonged to the original-engine layer (readable at the tag `v1.3-original`).

Read 28.11. Game view: the four vanilla files plus the installed mods.cfg chain (667 entries, none missing), applied in
load order with the game's removal rules; "vanilla" is the four files alone. Positions: the leveldata files. Runtime: the
Lua under build/KMM_*. Nothing here was observed in a running game. No change is made; each section ends with a proposal.

## 1. Rumour direction: north is negative z

Facts. x, z of town instances (vanilla leveldata):

| place | x | z |
|---|---|---|
| Port North / Port South | 57346 / 87627 | -119231 / -89296 |
| Slave Farm / Slave Farm South | 61290 / -53379 | -31012 / 109777 |
| Western Hive | -132020 | -21316 |
| Southern Hive | 33907 | 103953 |
| Blister Hill / Stack | -37262 / -56047 | -43587 / -13188 |
| Okran's Shield | -6639 | -47391 |
| Heft | 68773 | -71497 |
| Squin / Admag | -62461 / -89275 | 16347 / 15301 |
| Skinhouse HQ / Cat-Lon's Exile | 80316 / 105520 | 82933 / 125641 |

- The places named North and South order by z with north smaller. Western Hive has negative x.
- Game text agrees: Dialogue.mod 1533000 puts Stack in the south west of the plains (smaller x, larger z than Blister
  Hill) and Okran's Shield on the eastern border (larger x). Line 95590 puts the Ashlands to the south east.
- The map groups agree (places-creatures.md section 4): Heft north-east, Squin and Admag south-west, Ashlands side
  south-east.
- conductor.json town_info holds the same numbers (checked for Port North, Port South, Squin, Admag, Heft, Blister Hill).

Verdict. KMM_Rumors.lua `direction` (lines 518-522: x positive is east, z positive is south) is correct. "Far to the
%DIR%" runs from the listener to the event, "on the %DIR% road" from the town to the event; both are the right way round.
There are four sectors only, so a north-west place is called north or west.

A different defect, in data. rules/living.json, rumours, Shek Kingdom: "If you're heading north, the Shek will be
waiting." (DIALOGUE_LINE 710755-KMM_Fix.mod). The line is said by traders anywhere. The four Shek cities are west and
south of most of the map: of 59 other cities in town_info, the nearest Shek city lies mainly north of only 6.

Proposed fix. Reword that line without a compass word. Replace the "unverified" remark in the `direction` comment with
the Port North / Port South evidence and close the open problem.

## 2. Contraband "by whole category"

Status: steps 1-6 below are written in the code (law per item from the trade culture; a category's banned share is
confiscated and smuggled, the rest trades normally; drug producers are Hounds, Swampers, Blackshifters, Grayflayers and
Drug Peddlers). Not built, not seen in game. Step 7 waits for the playtest word. The text below describes the state
before the change.

### The data row `law` is not the cause
- tools/streams/living.py `_law` builds no list of illegal goods. It copies the lines of three vanilla search dialogues
  into four patrol dialogues (710829, 710832, 710833, 710834-KMM_Fix.mod: Holy Nation paladins, city guard, police, Shek
  Hundred Guardian), adds conditions (target is the player, in talking range, not an enemy, DC_HAS_ILLEGAL_ITEM) and
  attaches them to the vanilla packages on EV_SEE_NEUTRAL. rules/living.json: chance 15, repetition limit 4.
- What counts as illegal is left to the engine and the ITEMS_CULTURE field "illegal goods" (fcs.def: "Contraband"),
  item by item. No KMM mod edits that field.

### The cause is the runtime stock model
- tools/streams/stock.py puts Grog, Bloodrum, Sake, Cactus Rum and Hashish in one category, `drugs`.
- kmm_stock_model.lua `legality(stock, faction, category)` (lines 68-85) makes the whole category illegal by two
  routes: the role `drug_ban` (tools/conductor/gen_conductor.py: The Holy Nation) and `contra.legal` in
  rules/conductor_params.json (pattern "Holy Nation", drugs = false). KC.illegal_for in KMM_Conductor_Econ.lua repeats
  the rule for the sale of robbery loot.
- The pattern also matches "Holy Nation Outlaws". That faction has no trade culture, so the data bans nothing there, and
  it holds The Hub.
- Effects in such a town: the model confiscates the category (1.2 % a day) and does not produce or trade it, only a
  smuggled trickle arrives; the price factor 1.5 applies to all five goods (inside the 1.8 limit); when stock runs low,
  restock strips these goods from shelves that held them (kmm_stock.lua, `remove_when_short`); a sale of any of the five
  by the player can raise `contraband_caught` (25 %, once a day per town; relation -4).
- The reverse error: no other faction has an illegal category, although the data bans Hashish for United Cities, Shek and
  Slave Traders, and Bloodrum for United Cities and Slave Traders. `pick_sid` (kmm_stock.lua 281-303) chooses goods by
  wealth tier alone: tiers 1 and 2 give Grog or Bloodrum, 3 Sake or Cactus Rum, 4 Hashish. It reads neither
  "illegal goods" nor "forbidden items", so a shop that already sells this category can be restocked with goods its
  culture bans.

### Illegal goods by culture (main cultures)

| culture (factions) | vanilla | installed build |
|---|---|---|
| holy (Holy Nation, Holy Farmers, squatters, postwar) | 8: Hashish, Ancient Science Book, AI Core, 5 books | 21: Hashish, Ancient Science Book, AI Core, Book Of Grace, Book Of Sacrifice, Fuel Pellet, Lantern of Fright, Lurker Venom, BBQ Grilled Grand Fish, Ancient Historical Book, Garru Dust, Can of Machine Oil, Slave Brand, Red Button, Skeleton CPU Remains, Cannibal Tattoo Kit, Heart, Liver, Lung, Kidney, Moist Package |
| empire (United Cities, Traders Guild and others) | Hashish, Bloodrum, Hemp | 11: plus Lurker Venom, BBQ Grilled Grand Fish, Fish Taco Salad, Garru Dust, Heart, Lung, Liver, Kidney |
| empire but more worldly (Free Traders, ronin) | Hashish, Bloodrum, Hemp | 9: plus BBQ Grilled Grand Fish, Garru Dust, four organs |
| slavers | Hashish, Bloodrum, Hemp | 9: plus Lurker Venom, Garru Dust, four organs |
| shek | Hashish | 7: plus Lurker Venom, Garru Dust, four organs |
| empire SW override (town culture) | none | BBQ Grilled Grand Fish, Hashish, Hemp, Fish Taco Salad |
| swamper, empire lawless, skeletons | none | none |

- Of the five goods in `drugs`: Holy Nation bans only Hashish. Sake and Cactus Rum are on its "forbidden items" list
  (not spawned there), which is not contraband. Grog is on neither Holy list. Shek bans only Hashish and forbids Grog,
  Sake, Bloodrum and Hashish from spawning.
- fcs.def says a town's trade culture adds overrides "only works for the price mults". By that text the illegal list of
  "empire SW override" does nothing; legality follows the faction culture. Not checked in game.
- Kaizo.mod (third-party) takes five books out of the Holy illegal goods (Forbidden Sympathy, Cultural Groupings I and
  II, Moll's Speech, Letter To Moll) and all six vanilla illegal buildings (Research Bench IV-VI, Robotics Bench,
  Electrical Workbench, Skeleton Repair Bed). The merged illegal buildings are only Sailback Generator and Racking
  Researcher IV-VI. A player may research and build skeleton technology on Holy land without this trigger.

### What a per-item version needs
1. A build-time table from the merged ITEMS_CULTURE (the stock stream is the natural writer): faction to culture, and
   culture to illegal and forbidden item ids among the stock goods. Faction culture only, per the fcs.def note.
2. `legality` takes an item id. Remove the Holy `drugs = false` row and the `drug_ban` route, so one source remains, and
   make KC.illegal_for call the same function. The demand factors for Shek and Greenskins stay.
3. Sale detection: `counts_of` counts by category today; keep item counts for the goods that are illegal somewhere, and
   raise `contraband_caught` only for an item illegal for that faction.
4. Price: apply the 1.5 factor per item in the town price pass (KMM_Traces TGM.apply already writes item by item), not to
   the category value.
5. `pick_sid` skips ids on the faction's illegal or forbidden lists. This repairs restocking on its own.
6. Model stock stays by category (no new saved categories). A category is illegal in the model only when all its goods
   are illegal for that faction, which is none of the present cases; decide then whether smuggle runs should name goods.
7. Separately: restore the Holy illegal buildings and books from KMM_Fix if the vanilla law is wanted. It changes what
   the player may build, so it needs the playtest word.

## 3. Building cost multipliers

fcs.def: "building cost mult", default 1.0, "multiplier for the cost to buy buildings from this faction".

- Vanilla effective: 97 factions 2.0; 0.8 (Fisher); 1.0 (Mongrel, Rebel Swordsmen, Yabuta Outlaws); 1.2 (The Old
  Empire); 4.0 (Anti-Slavers). gamedata.base often has 1.0 and rebirth.mod raises it to 2.0.
- Installed (378 of 379 factions carry the field): 0.0 x2, 0.1 x1, 0.75 x1, 0.9 x1, 1.0 x125, 1.2 x5, 2.0 x138, 3.0 x1,
  5.0 x5, 7.0 x2, 7.5 x12, 8.0 x2, 10.0 x76, 15.0 x4, 20.0 x3.
- Cause: Realistic Property Prices.mod (third-party, entry 554 of 667) holds 103 faction records with only this field.
  No vanilla faction stays at 2.0. Factions that mods add keep their own value, mostly the default 1.0 or 2.0.
- Other setters: Kaizo.mod (Catun Council 5.0, Abandoned Buildings 0.1), Resort Island.mod 0.0, AnnexFishmanIsland.mod
  (Fish Isle 0.0), Town of Shem.mod 0.9, Sacred Trash.mod (Blood Wolves 3.0). KMM_Relics sets 1.2 or 10.0 on factions
  of its own. Before the price mod, Resort Island Liberation.mod set Anti-Slavers to 2.0.

Factions that hold a city in town_info:

| value | factions |
|---|---|
| 20 | United Cities, Traders Guild |
| 15 | Holy Nation, Tech Hunters |
| 10 | Shek Kingdom, Slave Traders, Southern Hive, Skeletons, Cannibal Hunters, Crab Raiders |
| 7.5 | Mongrel, Swampers |
| 5 | Holy Nation Outlaws (The Hub) |
| 3 | Blood Wolves |
| 2 | Crystal Relics, Empire Criminals, Final Enforcers, Gunsmiths, Oni |
| 1 | Adventurers Guild, Cult of Fluorite, Cyborgs, Greenskins, Guild of Surgeons, Levi Ronin, Rusty Raiders, Sora Dynasty |
| 0.9 and 0.75 | Shem Residents; Anti-Slavers (vanilla 4.0) |

- Against vanilla, most vanilla cities cost 2.5 to 10 times as much; Anti-Slavers cost less than a fifth. Against a United
  Cities house, the same multiplier base is 20 times cheaper in a mod city at 1.0.
- Which of these cities actually have buildings for sale was not checked.

Root cause. Two scales are mixed: the price mod's tiers for the vanilla factions, and untouched defaults for the rest.

Proposed fix. One rule in KMM_Fix, which loads after both (the third-party files stay as they are): a table in rules
that gives every city-holding faction a class and a value per class, vanilla and mod factions alike, and a build report
line for any city faction without a class. Whether the scale stays near the price mod's 5-20 or near vanilla's 2 decides
what the player pays for a house: ask that plainly before any change.

## 4. Vendor cash 100,000,000 and bounty 8,888,888

### Vendor cash
Rusty Raiders FACTION.mod sets all three squads above 100,000; no other layer touches the value.

| squad | cash | is trader | members | where |
|---|---|---|---|---|
| Pistonworkshop (ally) 5008500 | 100,000,000 | no | none: only a building and a vendor list | residents of Rust HQ (ally) and Rust HQ (ninja), the latter also as edited by KMM_Elite |
| rusty hq store (ally) 5008497 | 1,000,000 | no (buys illegal and stolen) | leader Oily and four more; Oily's dialogue has "I'm here to Trade." with the trade action | Rust HQ (ally); also a squad of "KMM hunt: Rusty Raiders" |
| rusty hq store (ninja) 5009299 | 1,000,000 | no (buys illegal and stolen) | three Cloud Ninja | Rust HQ (ninja) |

- Rust HQ is placed (19075, -31826); both variants are among its "override town" records.
- fix.py `vendor_cash_cap` (1367-1378) caps only squads with "is trader", so it skips all three.
- Inference, not checked in game: the 100,000,000 record has nobody to trade with and only stocks a building. The two
  store squads are the real exposure; the ally store has a trade line. Whether the engine pays from "vendor money" when
  "is trader" is off is not established.
- The cap's stated basis is wrong. The _doc and the function text call 100,000 the top vanilla value (Thieves Guild). In
  the four vanilla files the fixed values are only 250 (one squad) and 1,000 (four); the Thieves Guild value 100,000
  comes from 2PN8ShinobiTrader.mod. The economy check (row 3.4) has the vanilla numbers right.

Proposed fix. Cap every squad that has "vendor money" above the limit and a vendor list, whatever "is trader" says, and
report each one. The condition then covers all three without naming them. Correct both texts. Keeping 100,000 as the
limit or lowering it is a separate choice about how much loot one visit can absorb.

### Bounty
- TEXT TEXTURE.mod sets it on "World Eater - Case" (CHARACTER 2018): unique, bounty 8,888,888, fuzz 0, chance 100,
  bounty faction Astartes survivors only. It is the one record above 100,000; vanilla's largest is 100,000, and 155
  records in the build carry 20,000 or more.
- He leads "World Devourer Leadership Headquarters", resident of Blood Skull Altar, which is placed (-103306, -81130).
  Two test squads that no record holds also list him, and one world state reads "NPC is" on him.
- Astartes survivors have "offers bounties" off and no "legal system" list; no faction names them in its own; they hold
  no town. United Cities, for comparison, offers bounties and lists itself. So the sum may have nowhere to be paid.
  That is an inference: how the engine matches a prisoner to a paying desk was not checked.
- Since e900189 KMM_Fix caps "bounty amount" at 100,000 (`income_caps.bounty_max`, counter `bounty_capped`; docs/modules/data/stream-fix.md); the record reads 100,000 in the build. No desk of the data pays it (Astartes survivors offer none), so the number is display only. `bounty_one_source` only settles a conflict between two bounty mods.

Proposed fix. First settle whether any desk pays it (docs/engine, or a save that holds the prisoner). If one does, add a
ceiling on "bounty amount" in the fix stream (vanilla's 100,000 as the limit, every changed record reported). If none
does, the number is only display and can stay. The vendor cash limit should not be stretched to cover bounties: they are
different fields.
