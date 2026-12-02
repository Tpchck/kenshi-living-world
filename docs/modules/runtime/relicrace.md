---
name: RelicRace
kind: runtime
pillar: P3
status: on
switch: "rules/features.json runtime_off \"relicrace\""
files:
  - "build/KMM_Conductor/scripts/init/KMM_RelicRace.lua"
  - "build/KMM_Conductor/relicrace.json"
  - "tools/conductor/gen_relicrace.py"
  - "logs/relicrace.log"

depends_on: ["KMM_Conductor", "KMM_Traces", "KMM_Gov", "KMM_Probe"]
last_verified: 2026-11-23
---
# RelicRace

## Purpose
- Strong factions send an expedition to a relic lair every few weeks; the player may meet the column or take the prize from its champion.
- After a success a champion squad carries a real relic item in the inventory and worn (kill him, take it).
- Seekers (rivals.json) and expedition squads at loaded ruins carry the best stacks from ruin crates to their leader.

## How it works
- Far world: N days on the road, success chance by relic tier and faction strength. Slot `S.ext.relicrace`.
- Ruin loot (X4): `removeItemDontDestroy_returnsItem` plus `addItem` into the leader; limits `site_cap` per ruin per `ruin_win` days, `session_max`.
  Probe `ruinloot probe ok/FAIL` and crash guard state/probe_rl_*.
- Champion: `createItem` + `addItem` + `equipItem`; at most 1 per faction, 4 in the world, 2 expeditions at once.
- Visible expedition squad through `KMM_Traces.request`.

## State and switches
- Switch `runtime_off` entry `relicrace`. Self-disables until restart on error (logs/relicrace.log).

## Known defects and their root cause
- `containers=0` over 2424 buildings: crate buildings are storage or production buildings and `Inventory::isAContainer` is not true for them.
  Fixed in d6999f6 / 9d47cca (T-001 H): crate = `isAContainer` or StorageBuilding, never a production machine. Not confirmed in game; probe `ruin_containers`.
- No `setPersistentSquad` in the file: squads go through Traces.

## Signs in save/log
- relicrace.log `ruinloot site ...: free containers N` with N > 0; session_report markers "ruins: seekers carried loot".
- Save: a leader with a relic item worn (kmod.py).
- probe.log `ruin_containers ... free_containers=N ... rule=relicrace held=H player=P rule_err=E`: the probe now asks the module's own
  ownership rule (`ruin_rule`), so it agrees with `ruinloot site` lines.

## Duplicates
- Streams relics (`expeditions`) and tech make relics reachable by research. Ruin loot moves existing stacks between owners; the champion relic is a new item (`createItem`).
- Lair loot and the champion prize are disjoint sets (fix.json treasure.edge_lairs `items` vs `prize`), so a relic has one source. The far-world lair is not loaded, so the runtime cannot take the real item; no save read shows a champion yet (relicrace.log has no win). A fix needs a data side decision (stream owner).

## Far result on the ground (exit wave 3)
Far success marks the ruin dug by the faction only when the site is in the RelicRace data and no other faction has a live dig there (stats `ruin_empty_nosite`, `ruin_empty_busy`; `acted ruin_empty` only when marked; the loot pass falls through to the live-looter branch when the dig has no receiver; forge_champion honours `R.fcd` and starts from a random site). Crates are carried off when loaded, dug_ttl). Levers for other modules: `M.empty_ruin(site_sid, fid)`, `M.forge_champion(fid)` (`acted champion`; stats `ruin_emptied`, `forged`). Far failure: no lever, news only.
