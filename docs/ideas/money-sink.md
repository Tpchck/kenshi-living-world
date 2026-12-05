> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Late money sink (row E14)

Playtest 30.11, ADR 0016. Goal: a rich late squad has something costly and repeatable to spend cats on, so money does not
pile up after the houses (economy-map 4.7) are bought. Owner stream: tech (research); prices follow the economy scale.

## What the data supports
- RESEARCH has `repeats`, `repeat mult`, `money`, `cost` (goods), `improve buildings` with `power increase`,
  `power capacity increase` and `production mult`. 26 researches in the merge repeat (2 to 6 times): generators,
  batteries, mines, Soul Crystal batteries, weapon grades. 490 of 1300 carry money, mostly 500 to 6500; the top end is
  50000 to 190000 (single steps).
- Proven shapes in the merge: Battery Bank capacity and power (repeats 4 to 6), generator power (repeats 2),
  crafting benches and Mounted Crossbow production mult 1.05 to 1.15 (no repeats).
- Storage, beds and walls: no research field improves them (no capacity, comfort or hit-point value on RESEARCH). They are
  unsupported; nothing is invented for them. Wall defence is reached through the Mounted Crossbow turrets.

## Added (additions only, sids 827000-827099 of KMM_Tech.mod)
Five repeatable researches, each requiring its donor (the research whose `improve buildings` list it copies), level 6:
Reserve Battery Banks (30000, x8), High-Draw Battery Banks (40000, x8), Heavy Generator Tuning (50000, x6), Mounted
Crossbow Refit (60000, x6), Archive Standards (80000, x5). Goods: 3 to 6 Ancient Science Books plus Engineering Research,
a Power Core, steel bars or an AI Core. Scale: the relic tree asks 10000 to 250000, the named-bounty class is 20000 to
100000; a step is 20000 to 100000 cats and 15000 to 30000 in goods, a full run about 1.5 million.

## Unproven
- Whether `repeat mult` multiplies the money and goods of a later repeat, and whether `production mult` compounds per
  repeat (existing researches use the same fields; no save read yet).
- The effect of 1.05 production on Mounted Crossbow and research benches.
Passive sign: the five records in a save (kmod.py, RESEARCH 827000-827004) and a repeat counter above 1 on one of them.
Check: tools/test/test_money_sink.py. Stream: docs/modules/data/stream-tech.md.
