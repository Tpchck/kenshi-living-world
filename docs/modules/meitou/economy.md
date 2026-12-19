---
name: economy
kind: meitou feature
pillar: P1
status: Observed on v0.35.0 (20261219_004056_ten_days, 240 h): NPC trades 1-11 a day, 16-35 prices asked a day and nearly all marked, shortages 6, drains by tribute 11, campaign 7, siege end 2; after a purchase by the player the prices of what he bought rose (20261219_045445_ports1: Dried Meat 99 -> 101, Noble's Trousers 500 -> 517)
switch: "meitou/KMM_Meitou/config/features.json off [\"economy\"]; tunables meitou/KMM_Meitou/config/economy.json"
files:
  - "meitou/KMM_Meitou/Features/Economy/EconomyFeature.cs"
  - "meitou/KMM_Meitou/config/economy.json"
replaces: "Stock (store, price)"
---
# Economy (Meitou)

Gap: in Meitou a shop's price does not follow supply. A town's store moves with its real deals and its besiegers, prices follow, and a shortage is
talked of. Tills, restock, work and hauling are the engine's; hunger of residents too.

## Chain per decision (ADR 0017)
| Decision | Engine lever (Meitou file:line, harness_src) | What the player sees |
|---|---|---|
| A town's store level per good (food, weapons, armour; 1 = norm) moves with real deals: shopper buys and the player's buys lower it, the player's sales raise it, a buy-back undoes | `ITradeObserver.Traded` (`Trading/TradeSale.cs:43`, modding.md "Sales") | none by itself; it is the input |
| Price follows the level: below 1 up to x2.0, above 1 down to x0.7, both ways of a deal | `ITradePriceFilter.Price` (`Trading/TradePriceFilter.cs:25`) | dearer food and arms in a short town, also for NPC shoppers |
| A good falls under 0.35: event `shortage` (B = town site index, Value = level, Text = good) | `KmmEvents.Publish` | read by other features (rumors, director) |
Inputs (B = the town's site index): the director's `campaign` lowers its food by `campaignFoodDrain` 0.15; racket's `tribute` paid in goods lowers every store by
`tributeDrain` 0.3; siege's `siege_end` with Text `sacked` by `sackDrain` 0.8, which is a shortage of all three until the stores mend.

## Data and limits
- Food base per town: `data/town_production.json` of the mod (`Kmm.DataFile`) (shape of
  rules/town_production.json: `towns.<file>.name`, `makes.food`); base = 0.6 + 0.7 x min(1, makers / 10). The file does not exist
  in build/ today (the stream writes only rules/), so every town starts at 1.0 until a stream task copies it. Weapons and armour
  have no data: base 1.0.
- Item category: a record is food (ITEM function 3), weapon or armour by its record type; other goods are not tracked (medicine:
  no verified function number, left out).
- Save: the towns' levels (`EconomyState`).

## Signs
`economy day N: trades units price_asks price_marked towns shortages`; `first ITradeObserver ok`, `first ITradePriceFilter ok`; `acted shortage town ..`,
`acted campaign_drain|tribute_drain|siege_end_drain`.
