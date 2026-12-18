---
name: economy
kind: meitou feature
pillar: P1
status: written, compiles, not run in a game
switch: "meitou/KMM_Meitou/config/features.json off [\"economy\"]; tunables meitou/KMM_Meitou/config/economy.json"
files:
  - "meitou/KMM_Meitou/Features/Economy/EconomyFeature.cs"
  - "meitou/KMM_Meitou/config/economy.json"
replaces: "Stock (store, price, no shelves), Tempo (trader till, NPC hunger), Town U3 (hunger shows in production)"
---
# Economy (Meitou)

Towns run short and it shows. One system `kmm.economy` (class `EconomySystem`) implements the engine hooks below. Meitou's
towns already work and haul; this feature never materialises shelves and never runs porters or routines. The player's fatigue is
dropped for good (owner 18.12) and is not part of it.

## Chain per decision (ADR 0017)
| Decision | Engine lever (Meitou file:line, harness_src) | What the player sees |
|---|---|---|
| A town's store level per good (food, weapons, armour; 1 = norm) moves with real deals: shopper buys and the player's buys lower it, the player's sales raise it, a buy-back undoes | `ITradeObserver.Traded` (`Trading/TradeSale.cs:43`, modding.md "Sales") | none by itself; it is the input |
| Price follows the level: below 1 up to x2.0, above 1 down to x0.7, both ways of a deal | `ITradePriceFilter.Price` (`Trading/TradePriceFilter.cs:25`) | dearer food and arms in a short town, also for NPC shoppers |
| A town whose food level stays under 0.25 for 2 daily passes holds non-food production (smiths, benches idle; food keeps going) until the level is back over 0.40 | `IProductionHold.Holds` (`Production/ProductionHoldHooks.cs:21`; asked for `townwork:` sites via `Held` at `ProductionSystem.cs:1820`, `m.Site` = `townwork:` + building key) | town machines stand still |
| Town trader cash refills toward base x wealth (wealth = mean level of the three goods, 0.1-1.2), at most 25 % of base a day, scaled by wealth; legendary tills (base > 25000) are not touched | `Squad.Money` (`Factions/Squads.cs:169`) of loaded town traders (`Squad.Shop`, `Squad.Town`) | a poor town's trader runs dry and refills slowly; his cash falls natively when he buys |
| Residents of a starving town lose the free food floor (half of the squads by a deterministic roll, never traders, never the player's faction) | `CharacterCold.FedTo = -10` (`CharacterTable.cs:1398`, floor `BodySystem.cs:866`) | NPCs hunger natively, as the player does |
| A good falls under 0.35: event `shortage` (B = town site index, Value = level, Text = good) | `KmmEvents.Publish` | read by other features (rumors, director) |
Input from the director: event `campaign` (B read as the target town's site index) lowers that town's food by 0.15.

Unproven levers (Meitou source says they exist, no run yet): a hungry NPC really goes to buy food (the old Tempo probe never
answered it); `FedTo` on loaded characters only (off-screen NPCs have no hunger, simulation.md); the hold reaching `townwork:` machines
(code path read at `ProductionSystem.cs:1820`, not run); `campaign` event B as a site index (design says "town", not which id).

## Data and limits
- Food base per town: `data/town_production.json` of the mod (`Kmm.DataFile`) (shape of
  rules/town_production.json: `towns.<file>.name`, `makes.food`); base = 0.6 + 0.7 x min(1, makers / 10). The file does not exist
  in build/ today (the stream writes only rules/), so every town starts at 1.0 until a stream task copies it. Weapons and armour
  have no data: base 1.0.
- Item category: a record is food (ITEM function 3), weapon or armour by its record type; other goods are not tracked (medicine:
  no verified function number, left out).
- Trader base cash is the first value seen (saved per squad id); a trader seen already drained keeps a low base.
- Uniques are not recognised in the hunger pass (only traders and the player's faction are skipped).
- Save: JSON sidecar (`EconomyState`: towns' levels, starving flags, trader bases); `FedTo` is not saved, a pass runs at once after a load.

## Cost
Per trade: one dictionary lookup, one town lookup. Per price ask and per hold ask: a cached category lookup and one lock or two
volatile reads. Per game day: one pass over towns with a store, over loaded squads (trader cash, hunger) and one rebuild of the
building-key map (every town building). Nothing per record at load.

## Passive sign (kmm_meitou.log, per game day)
`economy day N: trades= units= price_asks= price_marked= hold_asks= held= towns= starving= shortages= trader_refills= cash_added= unfed_set= unfed_cleared=`
First calls: `economy first ITradeObserver ok`, `first ITradePriceFilter ok`, `first IProductionHold ok`, `first Squad.Money ok`,
`first CharacterCold.FedTo ok`. Acted lines: `acted shortage town ..`, `acted production_hold town .. on|off`, `trader_refills` in the daily line,
`acted fed_to town .. members ..`, `acted campaign_drain`. Proof is in the save (Squad money, hunger of residents) and Meitou's
own log; these lines only point at it.
