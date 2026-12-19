---
name: rivals
kind: meitou feature
pillar: P4
status: Observed on v0.35.0 (20261219_011636_act7): an expedition of the United Cities came home with the relic 35-Metro.mod, its leader wears it (relic_carry worn=True) once the player is near; 20261219_004056_ten_days, 240 h: 10 expeditions out, 9 home, 1 recruit race won by a rival
files:
  - meitou/KMM_Meitou/Features/Rivals/RivalsFeature.cs
  - meitou/KMM_Meitou/config/rivals.json
replaces: RecruitRace, RelicRace (state/meitou_audit/A3_rivals.md, verdict REWRITE)
---
# rivals

Concept: docs/concept.md P4, rules 6 (gear by place and role) and 8 (origin budget). The player is one squad among many that want the same
things. Two parts, each with its own switch in config/rivals.json (`expedition.enabled`, `recruit.enabled`).
Engine paths are in the Meitou source (state/harness_src/src/Meitou.Simulation).

## 1. Expeditions (RelicRace)
- Decision: every `every_days` (6 +-3, first day 3), if fewer than `max_active` (2) are out, a faction with `wealth >= min_wealth` (conductor.json), or
  with a relic role there however poor, that holds a town and has a roaming military squad sends an expedition to one of the 54 lairs of relicrace.json, starting
  from its town nearest to the lair. The lair is rolled among the nearest third to its towns, of those with a relic this faction may take when there is one.
  (Before 19.12 the rich had nothing to take outside the labs and the factions of the relics were too poor to go: no relic could ever be carried from most lairs.)
- Lever: `PopulationSystem.SpawnPlatoon` (Population/PopulationRoaming.cs:1683) of a roaming military squad template from the faction's data (works in a fresh world), at its town nearest to the lair,
  `HoldPlatoon(.., modId, true)` (:1862), `SendPlatoon(.., modId, lair point)` (:1893). On the platoon notice `Arrived` (Factions/PlatoonNotice.cs:99,
  told off screen only) the relic becomes the leader's and the platoon is sent home (a platoon that was never near the
  player has no characters in the engine, so he gets it when it first loads: `ItemFactory.Create`, a weapon by `InventoryCommands.TryEquip` in place of the
  one on his back with `CharacterRefresh.Refresh`, a backpack by `Inventory.Add`); on the second `Arrived`
  the hold is released and the platoon stays a champion. A platoon that is removed (`Removed`: lost a fight, no members) ends the expedition as `lost`.
- Seen: a column of a rich faction walks the roads out to an ancient lab or tomb and back; real off-screen fights (Meitou) can kill it on the way, a
  loaded one is met and fought in sight; its leader wears the relic weapon (a relic backpack lies in his pack): kill him, take it. The gear of the dead lies where they fell (engine).
- Bound of the relic (concept rule 8): relics come only from the build's own lists (relicrace.json `relics`, matched to the lair's group `g`); one copy
  at a time; the world holds at most `min(max_champions 4, floor(share_max * live non-player platoons))` carried relics (share_max 0.02 of budget.json);
  a relic of a mod in budget.json `wh_mods` goes only to a faction with a `relic` role in conductor.json (own faction, `own_share_min` spirit);
  with the cap full the expedition still walks and finds nothing (`exp_no_relic`, `exp_denied_budget`).
- Event: `KmmEvents` kind `expedition` (A faction index, B nearest site index or -1, Text out/back/empty/lost; empty = home without a relic).

## 2. Recruiters (RecruitRace)
- Decision: once per hour, when no race runs and fewer than `max_per_week` (1) were taken in 7 days, the best bar recruit (squad template name starts "Recruits
  list", skill = (melee attack + defence)/2 > `min_skill`) within `near_r` of a player character gets a race of 24-48 h.
- Lever: at the end `Defection.Defect(world, data, character, faction)` (Factions/Defection.cs:31) to a faction from `recruit.factions` (new own squad), then
  the command `ChangeAi(squad, "2675-gamedata.base")` (Ai/AiSystem.cs:71) "Wandering from town to town". `IRecruitObserver` (Factions/FactionChange.cs:33)
  ends the race when the player hires him first.
- Seen: a good recruit in a bar is gone in a day or two; later he walks the roads in a faction's squad.
- Races are not saved: after a load they start again.

## Tags and loads
Platoon ids change at every load: platoons are found by the tag in `ModTags[modId]` ("exp:<seq>"), never by id; only platoons with this prefix
are held, released or counted. The system names `KmmStateSystem<RivalsState>, ITickSystem, IModSaveData, IPlatoonObserver, IRecruitObserver`.

## Counters and logs
First calls: `first SpawnPlatoon|HoldPlatoon|SendPlatoon(lair)|SendPlatoon(home)|Inventory.Add(relic)|Defect ok|failed`.
Acts: `acted expedition_out|expedition_back|expedition_home|relic_carry|Defect`. Daily line `rivals day <n>:` with exp_*, race_* counters.
Load cost: nothing per record at load; one census pass per game hour (platoons once, squads twice, sites once per attempt); per tick only the
carry check over at most 6 list entries.

## Passive sign
Save: a platoon with ModTags[KMM_Meitou] "exp:<n>"; a leader with a relic item in the pack; a recruit in a squad of a rival faction.
Log: kmm_meitou.log lines above.

## Data the build must ship (tools/meitou/build_mod.py DATA)
data/runtime/relicrace.json and rules/budget.json (read through `Kmm.DataFile`; conductor.json is already shipped).

## Unproven
Whether `Arrived` fires for a platoon whose lair coordinates (conductor x,z) are in Meitou's world coordinates; `Defect` of a bar recruit in a town squad (refusals counted in `race_fail`); whether the new squad keeps
walking after unload; the `Phase` of a loaded expedition (its hold may stand it still until `max_days`); an
expedition removed off screen loses its relic with it.
