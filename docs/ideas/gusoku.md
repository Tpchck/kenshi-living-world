> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Gusoku armour set (GusokuArmorV1.0.mod, workshop 1626304568)

Status: concept for a lore check. Nothing is placed yet. Playtest word: "it must be built in point by point".

## What the data says (read with tools/kmod.py; stat_score is the formula of tools/catalog.py)
- 12 ARMOUR, material type 3 (same as the Samurai set), class Heavy, slots 5 body, 9 boots, 3 helmet, 6 legs. New sids
  1535101-1535126 of the mod. Colours: Orange, Untarnished, Rusted. Orange and Untarnished have identical stats.
- Research: MK1 (level 4, cost Iron Plates 5, Leather 3, Steel Bars 3, Ancient Science Book 2) enables Orange and Rusted.
  MK2 (needs MK1, same materials, Book x5 from nodes_otto1.mod) enables Untarnished. All twelve are in the armour plate bench's list.
- The mod's own texts (the only lore there is): MK1 "old and cryptic schematics found in ancient science books ... a unique
  looking armour set that nobody else in the world seems to have"; Orange "made by your faction"; Untarnished "favoured by
  most mercenaries unwilling to associate themselves with a faction"; Rusted "made using old rusty leftover alloys and
  scrap fragments".
- Weight: more weight and a worse fight than the Samurai set: dodge x0.5, attack -6, damage x0.87, dexterity x0.85 on the
  body; the legs and boots are mild. So it is heavy gear that costs speed, not a free upgrade.

| piece | Gusoku score | vanilla neighbour (score) | vanilla neighbour worn by |
| body Orange/Untarnished | 16.7 | Samurai Armour 13.6 (arms T4, catalog T1) | United Cities 192, Shek Kingdom 51, Traders Guild 38, Slave Traders 38, Levi Ronin 17 |
| body Rusted | 16.0 | same | same |
| helmet Orange/Untarn. / Rusted | 6.7 / 5.0 | Samurai Helmet 4.3 (T4) | United Cities 120, Traders Guild 35 |
| legs 11.3 / 10.6 | | Samurai Legplates 11.0 (T4) | UC 172, Shek 116, Traders 46, Slave Traders 37, Levi Ronin 36 |
| boots 3.5 / 3.0 | | Samurai Boots 3.5 (T4) | UC 236, Tech Hunters 94, Traders 65, Shek 51, Slave Traders 39 |

So the set stands exactly in the Samurai class (a little above on the body and helmet): arms T4, the tier of the best
town guard gear, below relics. Wearers of the vanilla Samurai pieces (catalog): United Cities and its allies (Traders
Guild, Slave Traders), Shek Kingdom, the seven ronin clans (Inaba, Levi, Nagata, Sanda, Tengu, Yoshinaga), Sysus Bandits,
and on legs and boots also Drifters, Dust Bandits, Dust Hunters, Dust Raiders, Skeleton Bandits, Starving Bandits.
Shops that sell Samurai pieces: Levi Armor, Levi Armorer, Enforcer Armor, armor vendor UC, armor vendor mongrel,
armor vendor ronin/shek, armor vendor ronin/tech hunter, armour king, best armour vendor UC, Shem armour list.

## Placement (after the lore check, 29.11)
- Tiers (catalog.py, run in the worker tree after lo.py): Orange and Untarnished body, helmet T2, legs T2, boots T1, arms T4
  (legs T5); Rusted body, helmet, boots T1, legs T2, arms T4. The numbers above are the stat scores, not a tier of ours.
- Untarnished: the six ronin clans that wear Samurai pieces (Levi Ronin confirmed on body and legs; Inaba, Nagata, Sanda, Tengu,
  Yoshinaga in the wearers lists of body, helmet, legs, boots). Catalog origin culture:Levi Ronin (set_rules row of
  catalog_lore.json). Not Mercenary Guild, Bounty Hunters or Iron Company: no data.
- Rusted: selfmade by the catalog name rule; placed only on legs and boots, only for Dust Bandits, Skeleton Bandits, Starving
  Bandits (they wear Samurai legs and boots); never Stone Rats, never body or helmet.
- Orange: craft and research only, on no NPC and in no shop pool. Tenka Gusoku Guard keeps its vanilla slots.
- Shops: no shop list is edited. Vendor stock follows the owner's pool (wardrobe vendors rule), so the ronin/shek vendor gets
  them only if its owner is a ronin faction: unproven.
- Code: rules/streams/wardrobe.json own_mesh_ok_mods (one mod name, reason in _own_mesh_ok_doc), gusoku_gate, rare_items cap 6;
  tools/streams/wardrobe.py reads them. The wardrobe stream test (test_wardrobe_trophy) passes; the stream itself is only
  exercised by the full build.

## Unproven
Whether the gated pieces appear in the built wardrobe (needs the build); the ronin/shek vendor stock; felt effect of the body
penalties on NPC fighters. The catalog.json is an ignored build input: it must be rerun in the main checkout (lo.py, then
catalog.py) before the build, since the wardrobe reads the main-checkout path.
