---
name: stream-living
kind: data
pillar: P3
status: on
switch: "rules/living.json: medicine, rumors, aftermath, bars, law, prices, slavery, bridge (enabled flags)"
files:
  - "tools/streams/living.py"
  - "rules/living.json"
  - "build/KMM_Native/scripts/kmm_bridge_data.lua (generated)"

depends_on: ["stream synergy", "rules/synergy_sids.json"]
last_verified: 2026-11-23
---
# Stream living

Part of the fix stream, right after synergy. Each row has its own switch and counters `liv_<row>_*`. Nothing in the save, nothing spawns from Lua.

## Purpose
- Vanilla mechanics made deeper by data only: the world helps strangers, talks about real events, changes after a boss dies, searches for contraband, prices
  by region, abolitionists react.

## How it works
- Wave A: `medicine` (FACTION `heals strangers` for listed factions, lines `EV_HEALING_OTHER_START` / `_FINISHED`); `rumors` (shopkeepers and barmen talk
  about a dead revenge boss or "Player is enemy of ...");
  `aftermath` (marauders and drifters spawn in biomes where the boss's faction roams, gated by his state; 278 of 754 vanilla spawns are gated this way);
  `bars` (gang survivors by tier T1-T4,
  up to 4 squads in TOWN bar squads of the 3 nearest towns; recruit 8-5 %, seasoned 5 %, veterans 3-2 %, returners 3 % only T4; may ask to join via
  `EV_GET_UP_PEACE`, `DC_IS_RECRUITABLE`,
  `DA_JOIN_SQUAD_WITH_EDIT`).
- Wave B: `law` (patrols search for contraband by `DC_HAS_ILLEGAL_ITEM`; bounty hunters roam big factions' biomes), `prices` (ITEMS_CULTURE trade prices by
  production), `slavery`
  (territorial Anti-Slavers assault on the ally of Slave Traders). The row `raids` (bigger raid copies for big bases) was removed on the playtest word
  28.11 (docs/decisions/0012); its sid registry keys stay so the numbers are not reused.
- `bridge`: reserved WORLD_EVENT_STATE records answered by runtime Bridge; writes kmm_bridge_data.lua.

## State and switches
- Eight enabled flags. Records keep sids (registry key prefix `liv:`); survivors records 710803-710818 rewritten in place.

## Known defects and their root cause
- Terminator armour among returners reached other factions' bars (19.11): guard_bars in verify_all fails the build on RELIC, power armour or a forbidden race
  in a KMM squad of another faction's bar (996e688). Since T-006 step 3 the gear of bar squads is checked by the gear map
  (tools/gear_map.py place caps); guard_bars keeps the race and returner checks.
- `heals strangers` effect is unconfirmed in game (ARCH.md "?").

## Signs in save/log
- Survivor squads in bars after a boss dies; a stranger healed by a faction member (deeds.log FIRST_AID between factions); a hostile reaction line.

## Duplicates
- Runtime Rumors (planned) and Bridge overlap rows `rumors` and `bridge`: data states are the owner, runtime only answers reserved states.
