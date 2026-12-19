# NPC gear circulation and memory: weapons, armour, value, persistence, selling

Lua and plugin files named here belonged to the original-engine layer (readable at the tag `v1.3-original`).

Read 2026-11-28 for Kenshi 1.0.65 and the merged build. Facts only; no design.

## Tags and sources
- [code] KenshiLib header (tools/ref) or KenshiLua binding (workshop 3817000612, docs): the call exists, never seen
  working.
- [game] a line in a log under logs/. [save] read from local save files with tools/kmod.py. [data] records of the merged
  world (vanilla core plus the 667 mods of mods.cfg, REMOVED records dropped) or vanilla core where said. [?]
  unverified.
- Source tags in brackets such as [weapons] or [prison-escape] are those of the other files in this folder.
- Save counts cover the 33 local saves that have platoon files. The same characters repeat across saves of one campaign,
  so the counts show what occurs, not how often per character. Player-squad characters are left out of NPC counts.

## 1. Weapons

### Slots
- Two weapon slots, saved as sections `hip` and `back` [save]; loose weapons lie in `main`. "The top weapon of the
  primary slot is used; the secondary takes only short weapons" [weapons] (body-combat.md section 2).
- Footprint of every weapon seen in a slot: `hip` up to 7 x 1, `back` up to 10 x 2 [save + data].
- Spawn: CHARACTER `weapons` gives each weapon a slot (val1: 0 hip, 1 back) and an absolute chance; `weapon level`
  (WEAPON_MANUFACTURER list) sets the grade; `crossbows` is a separate list [fcs.def].
- Grade is per item, not per record: saved fields `level` (0..100) and `company sid`. 203 of 263 weapon records seen in
  saves occur at two or more levels (Katana from 5 to 100) [save]. A rusty spawn weapon and a good one can be the same
  record.

### What NPCs actually carry [save]
- 38,563 NPC records, 30,128 with a weapon in a slot. 2,345 non-trader records also carry a weapon outside the slots.
- 2,139 of those had the hip slot empty, but only 5 had a hip-sized weapon in `main`: a weapon that fits a free slot is
  almost always in it. Whether spawn or pickup puts it there is not shown [?].
- 280 of the 2,345 carry a weapon 20 or more levels above the best weapon in their slots (level is grade, not damage).

### What the game itself does
- Engine functions: `AI::rateWeapon(item)` 0x996530 and `AI::canUseWeapon(item)` 0x997A20 (virtual), `AI::findWeapon`
  0x999A20, `AI::findSomeoneToLoot(wantAWeapon)` 0x999660 [code]. When the engine calls them, and whether it ever
  compares a carried weapon with an equipped one, is not visible in headers [?]. The playtest word says it does not: an
  NPC picks up a sword and keeps fighting with the rusty spawn sabre.
- Task types `EQUIP_WEAPON` 6, `FIND_WEAPON` 8, `GET_RE_EQUIPPED` 145 and `LOOT_TO_REPLACE_MISSING_WEAPON` 178 have no
  AI_TASK record in vanilla core or in the merged set [data]. combat-and-ai.md names a task "loot to find weapon"; no
  AI_TASK record with that name was found.
- Tasks that do have records [data]:

| task (type) | vanilla packages | merged packages naming it |
|---|---|---|
| Don't be unarmed (`NOT_BE_UNARMED` 42) | 17 | 45 |
| Looting corpses and food (`LOOT_THE_DEAD` 177) | 12 | 40 |
| Looting weapons (new) (`STRIP_TARGETS_WEAPONS` 181, Kaizo) | 0 | 5; 25 with inheriting packages, used by 680 squad templates |

- Player descriptions: a disarmed NPC takes a weapon from a downed one (combat-and-ai.md, excerpt); guards stripped in
  their sleep do not pick the weapon back up [prison-escape].

### Third-party mods and settings
- No mod, plugin setting or ini key found that makes NPCs re-equip a better carried weapon. Checked: Kaizo (only the
  looting task above), SquadAutonomy and PersistentPrisoners (record content or DLL strings), "NPCs Equip Robot Limbs"
  (data: limbs at spawn only), RE_Kenshi.ini and settings.cfg (no equip or loot key). The other plugin DLLs were not
  read [?].

### Engine levers
| call | class and signature | state |
|---|---|---|
| `Inventory:equipItem(item)` -> boolean | 0x74B440 | [code]; used by our runtime, never seen to succeed; result with the slot occupied unknown |
| `Character:equipItem(section, item)` / `unequipItem(section, item)` | 0x5DB600 / 0x5DBB90 | [code], never called |
| `Character:drawWeapon(item, section)`, `sheatheWeapon()` | CharacterHuman 0x5DB800 | [code] |
| `Character:getCurrentWeapon()`, `getThePreferredWeapon()`, `getRangedWeapon()` | read | [code] |
| `Inventory:getPrimaryWeapon()`, `getSecondaryWeapon()`, `getSection(name)`, `hasWeaponEquipped()` | read | [code] |
| `CharacterHuman.weaponInHands`, `Character.lastUsedWeaponCategory` | fields RW | [code] |
| `Inventory:removeItemDontDestroy_returnsItem`, `addItem(item, n, dropOnFail, destroyOnFail)` | move items | [game] (KMM_Town hauling) |
| callback `Character::_NV_equipItem(self, section, item)` | observer | [code], never registered |
- `getEquippedWeapons` and `getEquippedArmour` are bound without arguments and return nothing (the list is an
  out-parameter): not usable from Lua [code].
- Saved section names, usable as `section` strings [save]: `hip`, `back`, `head`, `armour`, `shirt`, `legs`, `boots`,
  `belt`, `neck`, `backpack_attach`, `main`.

## 2. Our auto-equip (`loot_equip`, KMM_Traces.lua) and why the reported case is missed

State as read on 28.11, before the weapon pass: weapons are now handled by `NAT.WPN` (at the tag),
and `loot_equip` covers armour only.

### What it covers
Code: build/KMM_Conductor/scripts/init/KMM_Traces.lua, `loot_scan` and `try_equip` (about lines 2630-3010). No `loot_*`
override exists in conductor.json, so the code defaults apply.
- Who: loaded non-player squads within 5000 of a player character; at most 12 tracked squads, 8 members each.
- Tracking starts only when a downed or dead member of another non-player faction lies within 1500 of the squad AND more
  than 2000 from every player character.
- When: every 6 s, for 400 s after tracking starts, and only for a member whose weapon or armour unit count grew since
  the previous scan. At most 2 changes per pass, one per character per 60 s.
- What: records with a score in gear_scores.json (WEAPON, CROSSBOW, ARMOUR), one best change per call via
  `inv:equipItem`, without unequipping first. Compared within one group only (`weapon:sabre` with `weapon:sabre`,
  `armour:body` with `armour:body`). Replacement needs score >= 1.3 x worn and worn + 0.5. An empty armour slot is
  filled; a weapon with no worn weapon of its group is never taken. A character wearing any item flagged as off-world is
  skipped; race-locked and over-cap-in-town items are skipped.

### Evidence that it ever equipped anything
- None either way. Success writes no log line; the counter `gstat.equipped` is neither logged nor saved; no
  `loot_equip` error line exists in logs/. `equipItem` has no other trace (relicrace.log shows no champion given).
- The surrounding scan does run: 120 "loot carried" lines in debug.log, the last 2026-11-26 23:02:50 [game].

### Root causes, in order of weight
1. Comparison ignores grade and maker. The score is computed per base record (tools/catalog.py `stat_score`) from record
   fields; item `level` and manufacturer are not used. A better-made copy of a similar blade scores the same.
2. Same class only. A rusty sabre keeps its place against any looted katana, hacker, blunt or heavy weapon.
3. The two together, measured on the 280 NPC records above that carry a much higher-graded weapon: 9 would pass the
   thresholds, 142 fail them within the same group, 129 have no worn weapon of that group [save + gear_scores.json].
4. Fights the player can see are excluded: a victim within 2000 of any player character never starts tracking.
5. Trigger is a count increase after the first scan: loot taken before tracking began, before the second scan or after
   400 s is never considered, and a swap that keeps the count is invisible.
6. gear_scores.json is a stale hand-run output (not in the build stages): unscored in the merged world are 122 of 447
   weapon records, 32 of 107 crossbows and 5,469 of 7,397 armour records; in saves 855 of 43,820 weapon instances, 459
   of 2,373 crossbows and 8,805 of 163,327 armour instances have no score.
7. Unproven last step: with both weapon slots full, `Inventory:equipItem` may simply refuse. The code then counts a
   failure and starts the 60 s pause.

## 3. Armour, clothing and faction uniforms

### Wearing looted armour
- No AI_TASK record for re-equipping armour was found [data]. Loose armour in an NPC's main grid is rare: 38 cases in
  all non-trader records, 31 with that slot already full, 7 with it empty [save].
- Only two NPCs were seen wearing a piece branded by another faction: one "Samurai Heavy" of a United Cities squad with
  Drifters boots and face plates (also carrying Drifters pants), and Emperor Tengu with a Holy Nation cloak (in two
  saves) [save]. How they got them (vanilla, a mod's spawn, our code) is not known [?].
- Our `try_equip` is the only code of ours that dresses an NPC in looted armour (limits above).

### How the brand and the disguise work
- Data holds one switch: CHARACTER `wears uniform` ("the npcs clothing is branded as a faction uniform. This reduces
  re-sale value and also means wearing it has implications") [fcs.def]. FACTION records have no uniform list or field
  (all 379 checked) [data]. The enum note for the impostor dialogue adds "only for military/police types".
- The brand is per item instance: saved field `uniform` = faction sid; engine `Gear.isUniform` (Faction),
  `isAFactionUniform()`, factory `createItem(..., Faction* flagUniform)` [save, code]. It stays with the item when it
  changes hands (the cases above).
- Disguise value (not in data; engine-internal, factions-world.md section 6 and bounty-hunting.md section 2,
  [confusable-mechanics], [bounty-crime]): hat 0.4, body uniform 0.4, legs 0.2; x0.1 when body or legs are unworn;
  effective above 0.6, so hat plus body works, body plus legs does not. Members then treat the wearer as theirs; that
  faction and its allies see through soonest (uniform theft 2,500). Slaves cannot use it. "NPCs are always 0."
- A partly matching enemy uniform is worse than none; one player was attacked because armour partly disguised him.

### Risk that bandits in looted pieces become disguised
- By the sources: none, NPC disguise is 0.
- Engine side unverified [?]: `Character::isEnemy(who, factorInDisguises)`, `wearingUniformOf(f)` and
  `sellingUniformDetectionCheck` exist [code]. The saved field `disguiseblown` is non-zero on 297 NPC and 4 player
  records of three saves (values from negative to 250); its meaning for NPCs is unknown.
- Levers [code, never used]: `Gear.isUniform` is bound read-write (clearing it would unbrand an item); reading it tells
  hats and body pieces apart before an NPC is dressed.

### Which factions brand their gear [data]
Counted: distinct CHARACTER records reachable from a faction's squad lists (and SQUAD_TEMPLATE or CHARACTER `faction`),
with `wears uniform`. These are templates, not spawn frequencies; a stray uniformed template (a defector, a captive)
puts that faction's brand on whatever it wears. No faction has a "strict uniform" beyond this switch.

| faction | vanilla core | merged |
|---|---|---|
| The Holy Nation | 11/29 | 78/132 |
| United Cities | 17/31 | 79/123 |
| Shek Kingdom | 6/23 | 26/101 |
| Traders Guild | 6/27 | 26/70 |
| Slave Traders | 10/15 | 25/31 |
| Flotsam Ninjas | 2/17 | 19/44 |
| Crab Raiders | 4/6 | 19/25 |
| Skeleton Bandits | 3/3 | 15/15 |
| Reavers | 3/4 | 13/17 |
| Manhunters | 1/1 | 12/12 |
| Kral's Chosen | 1/2 | 11/12 |
| Skin Bandits | 1/2 | 11/12 |
| Black Dragon Ninjas | 1/1 | 9/13 |
| Sand ninjas | 2/3 | 8/15 |
| Drifters | 1/74 | 34/270 |
| Tech Hunters | 2/26 | 5/108 |
| Holy Nation Outlaws | 0/2 | 4/42 |
| Dust Bandits | 0/4 | 1/30 |

- Also merged, fully or mostly branded: Rusty Raiders 38/41, Swamp Ninjas 18/18, White Eyebrow Clan 16/16, Oni 13/13,
  Greenskins 12/12, Police 9/9.
- Merged factions with no uniformed template (124 of 186), among them: Western, Southern and Dark Hive, Skeletons,
  Empire Peasants, Mercenary Guild, Fogmen, Rebel Farmers, Old Machines, Anti-Slavers, Shrieking Bandits, Cannibal
  Hunters, Nomads, Bounty Hunters, Hounds, Starving Bandits, Band of Bones, Berserkers, Bloodraiders, Black Dog.

## 4. Comparing items at runtime
All [code] unless marked; none has a trace in game logs.
- Kind: `item:isWeapon()`, `isCrossbow()`, `isArmour()`, `isGear()`; record `item:getGameData()` (stringID, type)
  [game]; `isEquipped`, `quantity` [game].
- Grade and condition: `Gear.level`, `level_0_100`, `getLevel01()`; `quality`; `manufacturerData`, `materialData`. The
  same values are in saves as `level`, `quality`, `company sid`, `material sid` [save].
- Weapons: `Weapon.category` / `getCategory()`, `is2HandedOnly()`, `combatWeight`, `bleedDamage`, `modAttack`;
  `Sword.cutDamage`, `bluntDamage`, `minCutDamage`, `modDefence`, `modIndoors`.
- Armour: `Armour.cutResistance`, `bluntResistance`, `pierceResistance`, `minCutResistance`, `cutToStun`,
  `bodypartCoverage`, combat, dodge, dexterity, stealth and athletics modifiers, `armourClassEnum`.
- The engine's own rating: `ch:getAI()` (or `ch.ai`) then `rateWeapon(item)`, `canUseWeapon(item)`. Scale and meaning of
  the number unverified. No armour counterpart was found.
- Price: `item:getValueSingle(false)`, `getValueAll`, `getAvgPrice` (grade-dependent overrides exist for Weapon and
  Armour). Used in `item_cat` as a fallback; no log shows a returned value. Value is not combat strength.

## 5. Persistence

### Engine
- `Platoon._persistentSquad`, `isPersistentSquad()` / `setPersistentSquad(on)` 0x7EAB70; `reCheckPersistenceOnUnload()`
  runs at unload: a non-persistent squad is deleted [code]. Persistent unloaded squads sit in `Faction.unloadedPlatoons`
  and move by `UnloadedPlatoonJob` (none, patrol town / short / long, go home, travel target, travel fast); their
  characters are not simulated and not readable from Lua [code].
- Replacement paths: resident squads `regenerates` ("slowly regenerate ... to restore losses"), trader inventories
  `vendors refresh time` -> `ActivePlatoon::refreshInventory`, `messageOnActivation` (refresh, decimate, delete, empty),
  unique squads' `replacement time`, CHARACTER `unique replacement spawn`, town overrides replacing residents
  [code, fcs.def]. Whether a restock removes items added from outside is untested [?].
- npc-behaviour.md reports that all NPC squads and patrols persist in the world; the saves agree for most
  squads: campaign save 208 platoon records, 180 persistent (49 resident, 131 not); two older long saves 579 of 609 and
  569 of 620 [save]. The engine sets this itself; we add few.
- Third party: PersistentPrisoners (installed) keeps captive squads using the same flag and hooks the unload check
  [DLL strings]; how it interacts with our releases is untested [?].

### Storage in the save
- Each squad: a PLATOON record in quick.save (persistent, dead, resident, char count, money, current package, template)
  and `platoon/<key>.platoon` with characters, stats, medical state, appearance and one record per item (record,
  company, material, level, quality, section, uniform, ownedby, quantity, charges) [save].
- Keys `<Faction>_<N>` are reused and renumbered by the engine [game: our rekey and "reused" handling exists for it].
- Size: campaign save (days old) 37 MB: quick.save 18.9 MB, 178 platoon files 5.5 MB; long test saves 88-163 MB with
  up to 626 platoon files. No engine limit on squads or save size is documented [?]. Our own state strings are cut at
  4095 bytes on read and are written in parts [game] (docs/engine/items-trade-dialogue-saves.md 10.2).

### Our code
- One registry in KMM_Traces (`NAT`, saved as `S.ext.traces_nat`): key, faction, template, leader name, pool. Caps: own
  4, ext 12, keep 16, col 6, outlaws 12, nemesis 6, recruit 6. own/ext/col age out after 3 days; module pools stay until
  the module releases them or the squad dies. Release waits for the squad to be loaded (`setPersistentSquad(false)`),
  gives up after 20 days, and is held while a member is caged, chained or kidnapped. A key missing 3 times frees the
  slot; a renumbered squad is searched by template and leader name.
- KMM_Outlaws asks for pool `outlaws`; KMM_Nemesis makes a rank-2 NPC's squad persistent (pool `nemesis`) so combat
  experience is not lost; Fates, Siege, Predators, Herds, RelicRace, RecruitRace order persistent squads through the
  same API. Vanilla memory of persons is separate (`rememberCharacter`, long tags) and written through the plugin.

### Evidence in game
| step | evidence |
|---|---|
| `setPersistentSquad(true)` accepted and read back | [game] "persistent ok key ..." 14 lines in debug.log, 5 in outlaws.log |
| squad survives unload | [game] "Sand Ninjas_5 ... deferred: squad unloaded" 23 min after registration; [save] same key and refugee template, persistent, 4 members, in saves 39-53 min after |
| written to a save | [save] Drifters_19 persistent in the save made 3 min after registration |
| survives reload and is found again | not shown ("persistent adopt" never logged) [?] |
| `setPersistentSquad(false)`, hold reading, release of an unloaded handle | never logged [?] |
| Nemesis persistence | "npc persistent ok" never logged [?] |
| losses | [game] "native lost ... not in faction lists 3 times" for Cannibal Hunters_0, The Gorilla Bandits_0, Garrus_0, some minutes after spawn: destroyed or renumbered, cause unknown |

### Gear after death
- Dead characters stay in the squad file with their items: 6 of 6, 33 of 33 and 153 of 153 dead records in three saves
  carry items [save]. In the two older saves most sit in living persistent squads (29 of 33, 115 of 153); in the
  campaign save 5 of 6 sit in squads flagged dead.
- Squads flagged dead are almost always stored non-persistent (one exception in 1,437 platoon records) [save]; by code
  they are then dropped at unload, gear with them [?]. Corpse lifetime runs on `bodyDecayTimer`;
  `dropGearOnDeath(vampiric)` exists; the timing of removal is not established [?]. ITEM `persistent` (delete rule at
  unload) is a field of ITEM records, not of weapons or armour [fcs.def].
- Consequence: gear stays in circulation only while it is on a living squad that is kept, in a container or shop that is
  not regenerated, or in the player's hands.

## 6. Selling to traders

### Does anything sell for NPCs
- No selling task or job found: engine task names with trade or shop are `FIND_A_SHOP`, `SHOPPING`, `BUY_SHIT`,
  `STAND_AT_SHOPKEEPER_NODE`, `OPEN_UP_SHOP_DOORS`, `WANDERING_TRADER`; AI has `buySomething(shop)` 0x99FD00,
  `findShop`, `scoreShopping`, `boughtShitComplete` and no selling counterpart; `UnloadedPlatoonJob` has no trade job
  [code, data]. CHARACTER `shopping` is a buying list [fcs.def].
- `PUT_LOOT_IN_STORAGE` (9 vanilla, 26 merged packages: guards, police, slavers and others) moves loot into storage, not
  into money [data]. Slavers deliver captives to slave shops (npc-behaviour.md); whether coins move is not shown [?].
- "Slave traders sell confiscated goods" and "Slave traders sell mined resources" are player-facing vendor data.
- SquadAutonomy (installed; updated 27.11) does sell and buy: it hooks the shopping functions and logs "has sellable
  item", "sold", "bought" [DLL strings]. It is set up per player squad; no NPC use is described or observed [?].

### Runtime levers
| step | lever | state |
|---|---|---|
| take the item | `inv:removeItemDontDestroy_returnsItem(item, n, true)` | [game] KMM_Town |
| give it to a trader | trader character `getInventory():addItem(item, n, false, false)`; a full trader refuses and the item must go back | [game] porters "delivered", "trader addItem failed" |
| never | `destroyOnFail = true` on a moved item: using the destroyed item afterwards crashed the game 17.11 | [game] |
| trader cash | `ch:getOwnerships():getMoney / setMoney` | [game] "TILL" lines with read-back 17-19.11; the module is now off (`till=false`) |
| seller cash | `ch:getOwnerships():addMoney / takeMoney` (squad money) | [code]; `Character:takeMoney(negative)` untested |
| price | `getValueSingle(false)` x the vanilla sale factors (used gear about 0.25, loot 0.5, uniforms 0.3; economy-base.md) | [code] for the call |
| shop building stock | `ShopTrader.inventory`, `updateInventory()` | [code], adding to it untested |
| force restock | `ActivePlatoon:refreshInventory(false)` | [game] under a crash guard |
- Selling is possible only while both characters are loaded; there is no way to read or move items of an unloaded squad
  from Lua.

## 7. Hard limits
- Items and characters of unloaded squads are out of reach; Lua cannot create AI tasks or packages.
- No equip call is proven in game. Any use needs its own first-call guard and a log line on success.
- Item pointers must not be kept between ticks; keep handles or record ids.
- Disguise arithmetic, restock behaviour towards foreign items, corpse removal timing and engine weapon choice are
  engine-internal and unobserved.
