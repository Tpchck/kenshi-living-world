---
name: diplomacy
kind: meitou feature
pillar: P1
status: Observed on Meitou v0.55.1 (`KMM_Meitou 1.0.0`, API 11): `w12_v0551_48h` (48 h, exit=0, stderr=0 B, 0 faults: `truce states claimed: pacts 5, toll pauses 4`, `registered: conditions 1100-1115 (kind*4+tier), 1190; effects 1200 1201 1210 1211`, idle `0` decisions in passive headless soak); pact acceptance, relation `0 -> 10`, `1500` cats paid, and `KMM pact` world-state activation observed in `v0.35.0` dialogue runs (`20261219_003615_act6`, `20261219_055402_truce2`)
files:
  - "meitou/KMM_Meitou/Features/Diplomacy/DiplomacyFeature.cs"
  - "meitou/KMM_Meitou/Features/Diplomacy/DiploSystem.cs"
  - "meitou/KMM_Meitou/Features/Diplomacy/Truces.cs"
  - "meitou/KMM_Meitou/config/diplomacy.json"
replaces: "runtime Diplo, the 87 pay/pact scripts of KMM_Conductor, kmm_diplo_line.lua"
---
# Diplomacy on Meitou

Replaces the legacy Lua diplomacy scripts with native Meitou dialogue conditions (`>= 1000`), dialogue effects (`>= 1000`), world-state truces, and lock-safe pact/toll snapshots read by other features.

## Chain (decision -> lever -> what the player sees)
- The faction's answer to a treaty or tribute ask (`Evaluate` in `DiploSystem`, seeded deterministically by speaker slot, kind, and day via `Kmm.Roll`) -> mod dialogue condition (`1100 + kind * 4 + tier`) on the twin reply line -> the line's vanilla FCS effects move relations (`DA_AFFECT_RELATIONS`) and money (`DA_TAKE_MONEY` / `DA_GIVE_MONEY`).
- A paying line is spoken -> mod dialogue effect `1200` (pay) or `1201` (pact) -> records `PaidDay[fid]` (and `PactUntil[fid]` for pacts), refreshes truces & snapshots immediately, updates `DiplomacyFeature.ReadPacts()`, and publishes `KmmEvents` `paid` / `pact` (`A` faction index, `Value` cats, `Text` `"diplomacy"`).
- Reply line is spoken -> effect `1210` (accepted, clears cooldown) or `1211` (refused, sets `RefuseCooldownDays` 10 and increments `Asked` for `PesterPenalty` 0.12).

## Codes & Data Wiring (`tools/streams/diplo.py` & `base_raids.py` / `beggars.py` / `debt.py`)
| code | kind | meaning |
|---|---|---|
| `1100 + kind*4 + tier` | condition | `kind` (`0` nonaggression, `1` trade, `2` alliance, `3` tribute), `tier` (`0` accept, `1` counter_s, `2` counter_l, `3` refuse), value `1` |
| `1190` | condition | speaker's faction is hostile to player (`relation <= hostileRel` `-40`); replaces `owner_hostile` |
| `1200` / `1201` | effect | pay / pact, `Value` = cats |
| `1210` / `1211` | effect | answer accepted / refused, `Value` = `kind` index |

## Truces & Cross-System Snapshots (`Truces.cs`, `DiploSystem.cs`)
- `Truces.Register` claims `5` pact world states (`base_raids.json`: `"KMM pact: <power>"`) and `4` toll-pause states (`turf.json`: `"KMM pause: <gang>"`). `Truces.Step` updates them hourly using shared pure helpers `Truces.HasActivePact` and `Truces.HasTollPause` (`PauseDays = 7`, `PactDays = 7` fallback when not overridden by `base_raids.json`).
- `DiploSystem` maintains immutable, lock-guarded snapshots (`_pactSnapshot`, `_paidSnapshot`, `_pauseDaysSnapshot`) refreshed hourly, on `Paid()`, and reset to empty on `Ready()`:
  - `DiploSystem.HasActivePact(int factionIdx, int/double day)`: read by `Director` (`Decide` and `RunPlans`) to prevent or cancel war plans against the player or player allies during an active pact.
  - `DiploSystem.HasTollPause(int factionIdx, double day)`: read alongside `Truces.HasTollPause` for active gang toll pauses.
- `DiplomacyFeature.ReadPacts()` exposes sorted `PactRow(Faction, DaysLeft, Kind)` snapshots for the HUD.
- Relations & strength: reads `AggroSystem.Relations` (`Get(faction, playerIndex)`); strength uses an hourly character census (`_strength`, `CensusHours = 1`) compared against `PlayerPowerPerChar` (4).

## Cost, Save & Signs
- Save & hash (`DiploState` + `IStateHashed`): `Cool`, `Asked`, `PaidDay`, `PactUntil`.
- `logs/kmm_meitou.log`:
  - `diplomacy truce states claimed: pacts 5, toll pauses 4`
  - `diplomacy registered: conditions 1100-1115 (kind*4+tier), 1190; effects 1200 1201 1210 1211`
  - `diplomacy decision faction <f> <kind> -> <tier> U=.. [why]`
  - `diplomacy acted pay|pact faction <f> cats <n> paid day <d> [until day <u>]`
  - `diplomacy acted outcome faction <f> <kind> accepted|refused`
  - `diplomacy acted truce pact|pause of <faction> begins|ends`
  - `diplomacy day <n>: decisions= accept= counter= refuse= paid= cats= pacts= outcomes= cool= pactsOpen=`
- Note: active `AddDialogueCondition` / `AddDialogueEffect` handler calls are triggered only during player dialogue (idle in passive headless soaks).
