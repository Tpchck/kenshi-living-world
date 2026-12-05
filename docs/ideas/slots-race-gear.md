> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Equipment slots and modded races: root causes (playtest word 29.11)

Status: analysis only, nothing built. Source: the game's own merge of the installed set (vanilla core + data/mods.cfg
order, installed KMM files of 28.11 22:05, strict + REMOVED rules of tools/kmod.py), fcs.def, the section table inside
`Extra Inventory Sections.dll`, and all 178 platoon files of the newest save (26.11, older than that install).
The newer build in the tree adds the creator race list and Astartes part health; neither edits item race lists
(data/race_slots.json of 28.11 has no Astartes row).

## Short answer
Two independent causes.
1. Footprint against section size: any race. Some of our own extra-slot items are bigger than the slot.
2. Item `races` allow lists: the three Astartes races are never added to the lists that hold the Greenlander, because
   `rules/streams/fix.json` `race_link.exclude_rx` contains `astartes|marine`.

## How the engine decides
- RACE has only `no hats`, `no shirts`, `no shoes` (fcs.def). Body, legs, belt, eyes, neck and hands have no race field.
- Item records have `races` ("Only the listed races can equip this item") and `races exclude`. KenshiLib `RaceLimiter`
  keeps an include and an exclude set per item record [code].
- ARMOUR `slot` picks the section; the item's `inventory footprint width/height` must fit the section grid (confirmed
  by the save, below).
- There are no per-race or per-body mesh variants: ARMOUR has only `mesh`, `mesh female` and overlap meshes, and no
  race-keyed attachment list (RACE attachments are hairs). A missing mesh variant is not a cause of refusal.
- Weapon slots: WEAPON (447, 5 with an allow list), CROSSBOW, CONTAINER, LIMB_REPLACEMENT and ITEM lists take nothing
  from any compared race that the Greenlander has (one crossbow exclusion for the Skeleton).

## Extra sections of the plugin
The plugin adds five sections (table in the DLL: name, width, height, AttachSlot). The fourth column counts every
ARMOUR of the merged game by slot and footprint.

| section (UI) | size | accepts slot | what exists that fits |
|---|---|---|---|
| `eyes_eyes` (EYES, row 1) | 3x1 | EYES 4 | 6 of 10 eyes items (the 2x1 ones) |
| `eyes_belts` (EYES, row 2) | 3x1 | BELT 14 | 23 belt items of height 1 (goggles); the 790 of 2x2 do not fit |
| `eyes_hats` (EYES, row 3) | 3x1 | HAT 3 | 3 goggles of 3x1 that no character or shop list refs, 3 hair attachments; 3x3 hats do not fit |
| `neck` | 2x2 | NECK 11 | 33 of 34 |
| `gloves` (HANDS) | 2x2 | GLOVES 10 | nothing: no ARMOUR has slot 10 |

Save evidence (sections of INVENTORY_ITEM_STATE): `neck` 48 items, all slot 11 2x2; `eyes_eyes` 20, all slot 4 2x1;
`eyes_belts` 15, all slot 14 2x1; `belt` 133, all 2x2; `gloves` and `eyes_hats` empty. `main` (loose inventory) holds
29 `Swamper's Tooth Necklace` (`24-KMM_Wardrobe.mod`, neck, 4x6) and 12 `Drifter Goggles (forehead)`
(`10-KMM_Wardrobe.mod`, eyes, 2x2); neither is in a worn section anywhere in the save.

## Cause 1: our slot clones keep the source footprint (all races)
`tools/streams/wardrobe.py` `slots_ext` clones a record and changes only `slot` and `races`.

| clone | record | slot | footprint | section | source |
|---|---|---|---|---|---|
| Drifter Goggles (forehead) | 10-KMM_Wardrobe.mod | eyes | 2x2 | 3x1 | belt item 2x2 |
| Veteran's Eyepatch (Eyes) | 11-KMM_Wardrobe.mod | eyes | 2x2 | 3x1 | belt item 2x2 |
| Wanderer's Eyepatch (Eyes) | 12-KMM_Wardrobe.mod | eyes | 2x2 | 3x1 | belt item 2x2 |
| Blindfold (Eyes) | 13-KMM_Wardrobe.mod | eyes | 2x2 | 3x1 | belt item 2x2 |
| Swamper's Tooth Necklace | 24-KMM_Wardrobe.mod | neck | 4x6 | 2x2 | body item 4x6 |

- These slots can never be filled with these five items. The sources were taken out of our NPC pools, so NPCs that
  should wear them carry them loose.
- `rules/streams/wardrobe.json` `_gloves_doc` (13.11) removed the GLOVES clones because nothing reached the `gloves`
  section. The Cannibal and Swamper bracers are 4x6 or 4x4 body items, so footprint is the likely reason there too.
- The same rule outside the plugin: `Construct Field Plate` x3 (KillerRobot.mod, in use) and two dog armours are 5x4,
  while no vanilla body item is wider than 4. Five belt records are bigger than 2x2 (none referenced by a character or
  shop list). `Imperial Blessing (Head)` is a 4x4 hat, vanilla hats reach 4x3; the head section's height is not known.

## Cause 2: Astartes are not linked to any base race
Records: `401-TEXT TEXTURE.mod` Astartes (Elite), `139-TEXT TEXTURE.mod` (The Lost), `3154-TEXT TEXTURE.mod` (Special
Gene Seed). They use `human_male.mesh` and have the same three slot flags as the Greenlander (all off).
`link_bases` skips them (`exclude_rx`), so `link_lists` never writes them beside the Greenlander and `report` never
checks them: the build is green with the gap in place.

Items the Greenlander may wear and Astartes may not: 138 Elite, 138 Lost, 137 Special Gene Seed.

| slot | refused | by allow list | by exclude |
|---|---|---|---|
| hat | 87 | 87 | 0 |
| belt | 38 (37 SGS) | 37 | 1 (Elite, Lost) |
| body | 5 | 5 | 0 |
| shirt | 5 | 5 | 0 |
| legs | 3 | 3 | 0 |
| eyes, neck, boots, hands | 0 | | |

- The first differing field in every case but one is ARMOUR `races`: a long list (7 to 86 races) that names the
  Greenlander and no Astartes. The one exclusion is `Blessings to mortals` (`2970-TEXT TEXTURE.mod`), written by the
  Astartes mod itself: keep it.
- Everyday items are among them: Cap (`2167-gamedata.base`), Wool Hat (`2164-gamedata.base`), Hachigane and
  Side-Angle Hachigane (`2224-chris_r.mod`, `2223-chris_r.mod`), their colour and belt-slot variants (UWE Belt Slot
  Hats), Leather Cap, Billyro human masks, Drifter's Cap and Hat, Hooded Cape, Leather Jacket and Pants, three WH
  undergarment shirts, `Square Goggles - Neck (Belt)`. Many of the 138 are on no character or shop list.
- The earlier Astartes repair (commit 0a3b2b4, "Astartes included") covered only the eye and neck clones: their lists
  get every human-bodied race (`data+human`). That is why eyes and neck are complete today and the rest is not.
- The other half is missing too: Astartes may wear 37 items closed to the Greenlander, 34 of them from
  Hive Equipment Overhaul (hive-shaped helmets, armour and legwear, which exclude humans but not Astartes), 2 hive
  wrist bindings and `The champion's blessing` (`1878-TEXT TEXTURE.mod`, an Astartes item: keep).

## Same defect on other races
All used human-bodied and Shek-bodied races against their base:
- Flayed Man / Flayed Woman (`96800-Newwworld.mod`, `96904-Newwworld.mod`): 137 refused, the same set (hat 87, belt
  37, body 5, shirt 5, legs 3). The mod loader table counts them as vanilla, so `race_link` never touches them. They
  are in no race group; they are NPC bodies (and anyone recruited with such a body).
- Cannibal, Cannibal Skav and the four linked Cannibal copies: 6 (shirt 2, body 2, hat 1, belt 1), all allow lists.
- Young Shek (31) and Rusty Raiders Dead Greenlander (158) are removed from spawns on purpose.
- Orc (hidden from the creator): hat 87, belt 37, body 5, shirt 5, legs 3, neck 11, eyes 10. Its own mesh; fit is not
  verified, so it is not part of the repair.
- Every other human-bodied or Shek-bodied used race is within 5 items of its base.

## Creator-visible races: what can be worn, by slot
Cell = allowed (reasons for items the Greenlander has and this race has not: A allow list lacks the race, X exclude
list names it, F race flag). Counts are data rules only; footprint (cause 1) applies to all rows equally. Totals can
exceed the Greenlander's because some items are made for a race.

| races | hat | body | legs | shirt | boots | belt | eyes | neck |
|---|---|---|---|---|---|---|---|---|
| Greenlander, Scorchlander, Enforcer | 1787 | 1774 | 1672 | 392 | 496 | 740 | 10 | 34 |
| Astartes (Elite), (The Lost) | 1707 (A87) | 1776 (A5) | 1671 (A3) | 389 (A5) | 514 | 703 (A37 X1) | 10 | 34 |
| Cannibal, Cannibal Skav | 1786 (A1) | 1772 (A2) | 1672 | 390 (A2) | 496 | 739 (A1) | 10 | 34 |
| Shek | 1790 (X19 A3) | 1768 (X4 A2) | 1668 (X4) | 390 (A2) | 492 (X4) | 736 (A5 X2) | 10 | 34 |
| Hive Prince, Dark Hive Prince | 1781 (X61 A12) | 1794 (X68 A5) | 1698 (X24 A3) | 114 (X293 A5) | 0 (F) | 736 (X39 A8) | 8 (X2) | 34 |
| Hive Soldier Drone, Dark one | 557 (X1221 A25) | 1808 (X68 A5) | 1699 (X24 A3) | 114 (X293 A5) | 0 (F) | 329 (X434 A23) | 0 (X10) | 30 (X4) |
| Hive Worker Drone, Dark one | 1657-1658 (X177-178 A13) | 1776 (X69 A5) | 1698 (X24 A3) | 114 (X293 A5) | 0 (F) | 682 (X70 A23) | 7 (X3) | 34 |
| Skeleton, ILA-M, KLR-M, ST-M | 0 (F) | 1726 (X57 A5) | 1666 (X17 A3) | 0 (F) | 0 (F) | 703 (A29 X15) | 0 (A10) | 23 (A11) |
| Skeleton SL-M MKI | 0 (F) | 1733 (X47 A5) | 1666 (X17 A3) | 0 (F) | 0 (F) | 698 (A37 X12) | 0 (A10) | 23 (A11) |

(`----edad` and the Flayed pair carry `playable` but sit in no race group.)

"Slot shown, nothing goes in" by data, per race:
- every race: HANDS (no item exists); EYES row 3 and, for most items, row 2 (see the section table);
- hives: boots (flag, vanilla design); soldier drones also EYES row 1 (all 10 eyes items exclude them);
- skeletons: head, shirt, boots (flags, vanilla design); EYES row 1 and the 11 neck clones (allow lists hold only
  human, Shek and hive bodies, rule `race_slots.groups.robots`). The HTT cloaks in `neck` are open to them.
The plugin ships one fixed window layout, so its boxes are drawn for every character. Shek and hive exclusions are
mostly clipping rules of the mods and vanilla: not defects, left alone.
KMM_Limbs already handles one engine lock (boots with two prosthetic legs); it is a separate thing.

## Repairs, ranked (all data, our own streams, nothing switched off)
1. Footprint of the slot clones (wardrobe `slots_ext`). Give each group a section size in the rules (eyes 3x1, neck
   2x2, gloves 2x2) and write the clone's footprint when the source does not fit: the four eye clones become 2x1, the
   necklace 2x2. Add a build check: no ARMOUR in slot 4, 10 or 11 may exceed its section; plant a violation in a test.
   Five records change, no new sids. Risk low; the icon may look squeezed or cut (check by eye).
2. Equipment-only link for Astartes (fix `race_slots`). New rule, for example `fit_as`: `^astartes` -> Greenlander,
   applied by `link_lists` to ARMOUR and ITEM lists only, and included in `report` so the build fails if a base item
   stays closed. Do not just delete `astartes` from `exclude_rx`: that would also add Astartes to dialogue race
   conditions, race damage bonuses and race groups, which is a lore and behaviour change nobody asked for.
   Effect: about 137 allow refs per race. `marine` in the regex matches no other race today.
   - Allow side: no judgement needed apart from fit by eye.
   - Exclude side: copying the Greenlander's exclusions also takes the 34 hive-shaped items away from Astartes. That
     matches "mod race = base plus own exclusions" (T-012), but it removes something they can wear now; apply it with a
     keep list for items of the Astartes mod, and say so when reporting.
   - It widens what the player's Astartes can wear. The playtest word reports the refusal as a bug, so it is a repair.
3. The same rule for Flayed Man and Flayed Woman (`^flayed` -> Greenlander). Low value, same cost. Check that vanilla
   does not intend them to stay bare of hats: not verified.
4. Cannibals, 6 items: same rule, or leave (partly the item authors' choice). Lowest value.
5. Hands slot, a content choice and not a repair of a refusal: bring back a few bracers as GLOVES clones with a 2x2
   footprint (the likely 13.11 cause is covered by repair 1). It moves armour from the body slot to hands and changes
   what a squad can stack: ask the playtest word first. Without it the HANDS box stays empty for everybody.
6. Not recommended: opening eyes or neck to skeletons, resizing hats or belts to fit EYES rows 2 and 3, or editing the
   third-party plugin or its layout.
7. Optional, ask first: the 5x4 Construct Field Plates (third-party record; a footprint override would live in our
   layer) after seeing that they really refuse.

## What the data cannot settle: what to look at
- After repair 1, new game, save check: the five clones appear in `eyes_eyes` / `neck`, no necklace left in `main`.
  Items already in an old save are expected to take the new footprint from data on load: not verified.
- After repair 2: an Astartes takes a Cap, a Hachigane and a belt-slot hat; in the save an Astartes character has them
  in `head` / `belt`. If a listed item still refuses, note its exact name: that would point to a rule outside `races`,
  the flags and the footprint (the engine's list matching is code-level knowledge only).
- Look and clipping of the newly opened hats on the Astartes body and head (their editor limits differ from the
  human ones: `editor_data_human_R2R2R2`).
- Whether a skeleton gets a working `eyes_hats` section despite `no hats`, and the height of the vanilla head section.
- Whether NPC spawn ever fills `gloves` or `eyes_hats` (empty in this save).
- If "many items refuse" still covers items outside the 138: the names. The data shows no other blocker for Astartes.

## Risk
- Both main repairs change only ref lists and two integers per record: no new records, no sid shift, no crash lever.
  Save compatibility is the lowest priority (ADR 0005).
- Repair 2 grows KMM_Fix by a few hundred refs. It must run after the wardrobe clones exist (as `link_lists` does now)
  and its additions must stay after the placeholder unlink checks (Astartes are used races, so they are not unlinked).
- NPC Astartes can then spawn in the newly allowed hats where a template or shop already lists them.
