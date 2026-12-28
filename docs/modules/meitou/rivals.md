---
name: rivals
kind: meitou feature
pillar: P4
status: Verified on Meitou v0.55.1 (w12_v0551_48h: exit=0, stderr=0 B, 0 faults, exp_start=1 expedition_out; w9_soak_72h: expedition_out=1, expedition_back=1; w9_reload: exit=0, 0 faults, acted expedition_home champion=True persisted across reload).
files:
  - meitou/KMM_Meitou/Features/Rivals/RivalsFeature.cs
  - meitou/KMM_Meitou/config/rivals.json
replaces: RecruitRace, RelicRace (state/meitou_audit/A3_rivals.md, verdict REWRITE)
---
# rivals

Concept: docs/concept.md P4, rules 6 (gear by place and role) and 8 (origin budget). Two independent parts switched in `config/rivals.json` (`expedition.enabled`, `recruit.enabled`).

Implements `KmmStateSystem<RivalsState>, ITickSystem, IModSaveData, IPlatoonObserver, IRecruitObserver, IWorldReady, IStateHashed`.

## 1. Expeditions (`RelicRace`)
- **Decision**: every `every_days` (6 +- 3 jitter, first on day 3), if active expeditions `< max_active` (2), a landed non-player faction with `wealth >= min_wealth` (900 in `conductor.json`) or a `relic` role in `conductor.json` (and no active expedition/champion) sends a `members=5` military platoon from its town nearest to a chosen lair among the nearest third of `relicrace.json` lairs (54 lairs).
- **Scout Withholding & Movement**: dispatches via `SpawnPlatoon` (`spawn_ring` `[150, 500]`), tags `ModTags[modId] = "exp:<seq>"`, withholds one resident scout from the origin town via `WithheldResidents.Withhold` (deferred safely if in parallel phase), and calls `HoldPlatoon` + `SendPlatoon` to the lair.
- **Return, Relic Equip & Champions**: on `PlatoonEvent.Arrived` (`Phase 0 -> 1`), sets `NeedCarry` if a relic was rolled and sends the platoon home. `TryCarry` creates the relic at `relic_quality` (60) once the leader is loaded or stored, equipping weapons in place of the back slot (`InventoryCommands.TryEquip` + `CharacterRefresh.Refresh`) or adding to inventory. On arrival home (`Phase 1 -> 2`, `expedition_home`), releases hold and scout, removes from `State.Exps`, and appends to `State.Champions` if carrying a relic (`champion=True`). Removed platoons (`PlatoonEvent.Removed`) or timeouts (`max_days` 25) release scouts and clean up.
- **Origin Budget**: one copy per relic; carried/active relics capped at `min(max_champions 4, floor(share_max 0.02 * live non-player platoons))`; `wh_mods` relics go only to factions with a `relic` role in `conductor.json`.
- **Dossier, DB Relic Names & 3D Tags**: `PublishDossierAndTags` resolves relic names from `pop.Data.Db?.Find(sid)?.Name`, publishes `ExpeditionDossierRow[]` (`ReadDossier()`) to `Chronicle` (`DOSSIER` tab, map markers, scout alerts), `Rumors` (`AskLocalIntelCommand`), and `kmm threats`, and publishes 3D overhead tags via `KmmNameTags.PublishRivals` (`"RELIC EXPEDITION · <fac>"`, `"RELIC CARRIER · <fac>"`, or `"RELIC CHAMPION · <relicName>"`) for loaded leaders.
- **Events**: `KmmEvents` `"expedition"` (`A` faction index, `B` site index or `-1`, `Text`: `out` / `back` / `empty` / `lost`).

## 2. Recruiters (`RecruitRace`)
- **Decision**: hourly, when no race is running and `< max_per_week` (1) recruits were taken in `week_days` (7), starts a `24-48 h` race on the highest-skill bar recruit (`template_prefix = "Recruits list"`, average MeleeAttack/MeleeDefence `> min_skill` 8) within `near_r` (4000) of the player.
- **Execution**: at deadline, defects the recruit via `Defection.Defect` to a faction in `recruit.factions` and enqueues `ChangeAi` (`"2675-gamedata.base"`, wandering). `IRecruitObserver` cancels the race if the player hires him first. Races are transient across reloads.

## Reload & Hashing
Platoons are linked across loads strictly by `ModTags[modId]` (`"exp:<seq>"`). `IWorldReady.Ready` resets hourly/daily cursors, clears transient `_races`, marks `_tagsDirty = true`, and refreshes dossier/3D tags; on the first hour after load, `Exps` and `Champions` whose tagged platoon no longer exists are pruned (and scouts released). `IStateHashed.Hash` covers `NextExpDay`, `Roll`, `ExpSeq`, `Exps`, `Champions`, and `TakenDays`.

## Data & Passive signs
Reads `conductor.json`, `relicrace.json`, and `budget.json` via `Kmm.DataFile`.
Logs: `rivals data ...`, `rivals first SpawnPlatoon|HoldPlatoon|SendPlatoon(lair)|SendPlatoon(home)|WithheldResidents|Inventory.Add(relic)|Defect ok`, `rivals acted expedition_out|expedition_back|expedition_home|relic_carry|withhold_scout|release_scout|Defect`, daily `rivals day <n>: ... champions=<n> ...`.
