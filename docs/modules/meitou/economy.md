---
name: economy
kind: meitou feature
pillar: P1
status: Observed on Meitou v0.55.1 (`KMM_Meitou 1.0.0`, API 11): `w12_v0551_48h` (48 h, exit=0, stderr=0 B, 0 faults, 41/41 first calls ok: `town_production.json` 60 towns loaded, `tribute_drain 6`, `town_override_drain 5`, `caravan_relief 5`, `campaign_drain 4`, `shortage 4`, `siege_end_drain 3`; last day: `trades=6 units=6 price_asks=8 price_marked=5 towns=21 shortages=4`); `w12_v0551_reload` (`towns stored=21` persisted); `w9_soak_72h` (`caravan_relief 15`, `tribute_drain 7`, `town_override_drain 5`, `shortage 4`, `campaign_drain 3`, `siege_end_drain 2`)
switch: "meitou/KMM_Meitou/config/features.json off [\"economy\"]; tunables meitou/KMM_Meitou/config/economy.json"
files:
  - "meitou/KMM_Meitou/Features/Economy/EconomyFeature.cs"
  - "meitou/KMM_Meitou/config/economy.json"
replaces: "Stock (store, price)"
---
# Economy (Meitou)

Gap: in Meitou a shop's price and restock do not follow local supply or crime crackdowns. Economy tracks per-town store levels across four categories and black-market town heat, adjusting prices, restock quantities, NPC workplace priorities, and Watch bribery. Tills, base restocks, and resident hunger remain the engine's.

## Tracked Categories & Baselines
- Four categories per town (`TownStore`, norm `1.0`): `food` (`normUnits` 120), `weapons` (30), `armour` (30), `contraband` (40 — drinks and medical supplies matching `hashish`, `grog`, `sake`, `rum`, `first aid`, `medkit`, `splint`, `repair kit`, `bloodrum`), scaled by `max(0.5, desiredResidents / 20)`.
- Food baseline per town: loaded from `data/town_production.json` (`60` towns with food makers in `w12_v0551_48h`), giving `0.6 + 0.7 * min(1, makers / 10)` (`defaultBase` `1.0` for others). Levels recover toward baseline by `recoverPerDay` (`0.12`, clamped `[0.0, 1.5]`).
- `Heat` (`0..1`) decays by `heatDecayPerDay` (`0.35`). Towns at `Heat >= 0.45` trigger `WATCH LOCKDOWN` intel, emit `heat`, and apply `kmm.marked_by_watch` (`Marked by the Watch`) to player characters inside (`Heat >= 0.20` shows `WATCH ALERT`).

## Native Hooks & Decisions
| Hook / Input | Engine / Mod Lever | Player / World Effect |
|---|---|---|
| `ITradeObserver.Traded` | Updates town store level (`WindowSell` adds, buys/shoppers subtract, `Buyback` reverses); publishes `big_trade` at `>= 10,000` cats | Supply rises when selling to shops and drops when buying |
| `ITradePriceFilter.Price` | Scales price by supply (`<= 2.0x` on shortage, `>= 0.45x` on glut); applies `usedGearSellMult` (`0.55`) and `ArmourDurability` on looted gear; applies `ReputationSystem` standing (`-10%` buy for Trusted Hunters; `0.50x` sell / `1.35x` buy for Notorious Outlaws at non-fences); applies outlaw-fence contraband premium (`1.25x` sell / `1.35x` buy when hot/short) or heat sell penalty; clamped `[0.05, 5.0]` with finite/overflow guards | Shortages raise prices; stolen/contraband fences charge risk premiums; scavenged gear sells at scrap value unless crafted/`forged` |
| `IStockFillFilter.Filter` | Trims shop restock units probabilistically (`keepFrac` in `[0.25, 0.85]`) when a category is short or `< 0.65` | Besieged or looted towns show thinner shop shelves |
| `ICrimeObserver.CrimeNoted` & `IGoodsTakenObserver.GoodsTaken` | Adds witnessed/booked player crime heat (`0.15`–`0.60` by `CrimeCode`) or unseen theft caution (`+0.08` capped at `0.65`) | Crime spikes Watch crackdowns and lowers merchant buyback prices |
| `IJobScoreFilter.Score` | Boosts NPC workplace score `1.35x` for farming/cooking during food shortages and smithing during arms shortages | Towns prioritize producing what they lack |
| `KmmEvents` (`ReadEvents`) | `caravan_arrived` `+0.25` to delivered category (clears shortage at `>= 0.35`); `caravan_lost` `-0.18`; `campaign` `-0.15` food+contraband; `tribute` (`"goods"`) `-0.30` all; `siege_end` (`"sacked"` `-0.80` all, else `-0.15` food+contraband); `town_override` `-0.25` all; `war_started` `-0.20` arms across belligerent towns; `bounty_paid` `-0.35` heat; `dark_surgery` `+0.12` heat; `watch_bribed` (`Value < 1000`) `-0.50` UC / `-0.15` HN / `-0.35` other heat | Living-world events drive real shortages and caravan relief |
| `CoolWatchHeatCommand` & `AskTradeTipCommand` | Standing-aware Watch bribery (`1,000` Trusted Hunter -> `-0.65` heat; `1,500` Neutral -> `-0.55` heat; `2,500` Notorious Outlaw -> `-0.40` heat) publishing `watch_bribed` (`Value = bribeCost`, skipped in `ReadEvents` at `>= 1000`); compass trade tips via `DialogueSystem.Say` | Trusted Hunters bribe the Watch cheaper and clear heat faster; bartenders point to profitable markets |

Events published (`KmmEvents`): `shortage` (`B` site, `Value` level, `Text` category), `heat` (`B` site, `Value` heat, `Text` town), `big_trade` (`A` `1` sell / `0` buy, `B` site, `Value` price, `Text` item), `watch_bribed` (`A` owner faction, `B` site, `Value` cost, `Text` NPC name).
Publishes `EconomyFeature.ReadIntel()` (`MarketIntelRow`) and `HasAnyHotTown` for HUD/rumors; saved/hashed in `EconomyState` (`IStateHashed`, reset cleanly in `Ready()`).

## Signs (`logs/kmm_meitou.log`)
- `economy data town_production.json: 60 towns with food makers`; `economy ready fromSave=... towns stored=N`.
- `first ITradeObserver|ITradePriceFilter|ICrimeObserver|IGoodsTakenObserver|IJobScoreFilter|IStockFillFilter ok: ...`.
- `acted shortage|caravan_relief|caravan_loss_drain|campaign_drain|tribute_drain|siege_end_drain|town_override_drain|war_mobilization|heat|heat_relief|watch_bribed_dialogue ...`.
- `economy day N: trades= units= price_asks= price_marked= heat_hits= stock_trimmed= towns= shortages=`.
