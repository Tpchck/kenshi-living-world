---
name: Veterans
kind: runtime
pillar: P3
status: written (T-003)
switch: "rules/features.json runtime_off: veterans"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Veterans.lua"
  - "tools/streams/traces.py (veteran gates, bar rows)"
  - "build/KMM_Conductor/_dev/test_veterans.py"

depends_on: ["KMM_Conductor", "KMM_Traces"]
last_verified: 2026-11-23
---
# Veterans

Source: parent of a4f55e1 (190 lines).

## Purpose
- Survivors of the conductor's battles stay in a town as veterans; sitting in a bar, some are maimed.

## How it works
- Far world: `S.ext.veterans`, at most `pool_max` 6 records per town, aging (`max_age` 45 days), leave chance 0.04 per day. Added by events
  (raid, attack_repelled, town_captured, siege_lifted, siege_progress) by chance table (`cfg.chance`; `fate_wounded` is not in it: a wounded hero never becomes a bar veteran).
- Visible: `KMM_Traces.request` 1 squad of 1 to 2 men of the host faction with tag `veteran`; events `veteran_settled`, `veteran_seen`.
- Maimed: no runtime `amputate`; a squad template with a negative limb value in the FCS CHARACTER (e.g. -150) gives a man without a limb; templates in
  traces.json `factions[fid].veteran`.
- Recruiting: no safe way (`Player:recruit` without dialogue changes squad ownership), not done.
- A battle without a town (every model `raid`, most `attack_repelled`) was dropped, so almost no battle reached a pool. Its survivors now
  go to a bar town held by the beaten side (`b`), else by `a` (`M.home_town`).

## State and switches
- `S.ext.veterans`. Planned switch with T-003.

## Known defects and their root cause
- Since 98fb998 data puts "KMM <faction> Veterans" squads into the bar squads of 75 towns at 25 % (stream traces). The module and the data would spawn twice, resolved: traces.json gates each data squad by its own state "KMM veterans in <town>" (false by data, opened only by this module through ws_set), so one owner decides.
  T-003 rule: the module decides who enters from real events, the data rows execute, one owner.
- `Vector3` from Lua can be passed as `{x=,y=,z=}` (note from the header: the old "cannot create" claim was wrong).

## Signs in save/log
- Past: logs/veterans.log. Planned: veteran squads in the bars of towns where a real battle happened (kmod.py bar squads).
- logs/veterans.log `settled <town> (<sid>) after raid, pool N`, then `gate open`; the module summary of KMM_Gov names the rejects
  (`field battle, no bar town of either side`, `chance roll`, `no bar state in this town`).

## Duplicates
- Data: stream traces writes the bar rows and the maimed templates; stream living `bars` handles gang survivors. Do not run a second spawn.

## C3 merge (docs/final.md C3, audit 04.12)
Named survivors in a bar, per source (code read, no change made):
- Veterans (runtime): writes only `S.ext.veterans` pools (KMM_Veterans.lua `M.add` l.95, aging `M.daily` l.156) and opens/closes the own world state
  of a town through `KMM_Native.ws_set` (`M.sync` l.173). It spawns nothing and names nobody. Reader: the engine (bar squad gate), KMM_Gov summary.
- Fates (runtime): no bar write at all (grep: no bar, ws_set or town bar squads in KMM_Fates.lua). A hero is a model entry in `S.ext.fates`; his squad
  is made by `KMM_Traces.request` (keep=true) near his own town, leader renamed (l.5, l.16). Readers: Nemesis `remember`, Outlaws `add_bounty`.
- Stream living `bars/survivors` (tools/streams/living.py `_bars` l.712, `guard_bars` l.854): "Survivors of <boss>" squads from the dead boss's crew, added to
  `bar squads` of the 2-3 nearest towns (chance by tier), fixed at build; not tied to a runtime event.
- Stream traces `veteran_gates` (tools/streams/traces.py l.281): one "veterans of <town>" squad per bar town, gated by the state Veterans opens.
Doubles: no two writers put the same fall's survivor in a bar (living = the boss's own fall at build time, traces = runtime battle pools, Fates = none).
Only a town can hold both rows (two independent `bar squads` refs, each with its own chance): two squads in one bar, different men, no same person.
Proposal: ownership by API, nothing to move. Bar squads = data (living survivors, traces veterans; Veterans is the gate of the second, not a spawner).
A live named hero = Fates alone (`S.ext.fates`); Nemesis/Outlaws read it by their public calls. Bar survivors stay unnamed squads: a registry
entry for them would invent a person; a "far hero in the registry" is a design choice (see Stage 2 list in the report), not made here.
