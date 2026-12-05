# Medical underworld (data)

Rules: rules/medical.json (switch `enabled`). Code: tools/streams/medical.py (run by fix.build after base_raids), plus one flag in
tools/streams/economy.py (rules/streams/economy.json thieves.fences.illegal_only, the one owner of `buys illegal`).
Fixed sids 812000-812999 of KMM_Fix.mod. Test: tools/test/test_medical.py. Concept: docs/ideas/substances.md sections 5-6.

## What it writes
- 812000 VENDOR_LIST "apothecary goods": a copy of the Guild "medical supplies" list (kits, splints, skeleton repair kits) plus Hashish (20),
  Hemp (40), Cactus Tobacco (40), Cactus Tea (60).
- 812001 SQUAD_TEMPLATE "Apothecary Trader": a copy of the shared Medical Goods Trader on that list. The town The Apothecary lists it in
  place of the shared trader; Hope and Leviathons Watch keep the shared one.
- 812002 ITEMS_CULTURE "Apothecary prices": trade prices only (Hashish and Hemp 250, tobacco and tea 200 percent), set as the
  town's culture. A town culture carries prices, never law: the item law stays per item in the faction cultures (stock.py `law`).
- 812003 VENDOR_LIST "flesh shop goods": a copy of the shared "medical and travel supplies" list (44862, 36 other squads keep it) plus
  Heart, Liver, Lung, Kidney (6 each) and Lurker Venom (4). The Twinblades Flesh Shop (squad 76) points at it; its flag `buys illegal`
  goes true through economy. Venom for the Flesh Shop is a design decision (playtest word 29.11), the data had no vendor for it.
- Not written: any Guild faction culture, anything on Redmans Tower, the Red Hive or the Western Hive, slave or organ trade for the Guild.

## Chains (producer -> carrier -> buyer -> law)
Hashish: processor building; Hemp: hemp farms; both banned by 9 and 7 cultures, bought by the Apothecary Trader. Organs: KMM_Cut
(docs/modules/runtime/cut.md) into the cutter's bag, bought by the Flesh Shop, banned by 5 cultures. Venom: Swamp Lurker death item,
banned by 4 cultures. Cactus Tobacco and Tea: no producer building in the data (loot and bar lists only), banned by none.

## Passive signs
- The Apothecary town lists "Apothecary Trader" and carries the culture "Apothecary prices"; the trader stocks Hashish, Hemp, tobacco, tea.
- Flesh Broker: `buys illegal` true, organs and venom in his stock. A cut victim's organ reaches his bag after a sale (carriers are slow
  until travelling squads are proven to arrive).
- Build report counters:- Flesh Shop also lists severed limbs and Refuse of mods that have a base value (`limbs` in rules/medical.json; counter medical_flesh_shop_limbs); the
  limbs of value 0 have no price lever and stay out.
 medical_apothecary_trader, medical_apothecary_culture, medical_apothecary_goods, medical_flesh_shop_goods,
  fences_illegal_only.
