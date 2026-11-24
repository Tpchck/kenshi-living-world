---
name: stream-elite
kind: data
pillar: P4
status: on
switch: "rules/streams/elite.json: personal_guard, native_special, own_ws (enabled flags); rules/elite_trophy.json enabled"
files:
  - "tools/streams/elite.py"
  - "tools/streams/ws_own.py"
  - "tools/streams/elite_trophy.py"
  - "rules/streams/elite.json"
  - "rules/elite_trophy.json"
  - "rules/ws_own_ids.json"
  - "rules/elite_trophy_sids.json"
  - "rules/elite_trophy_sids.json"
  - "build/KMM_Elite/KMM_Elite.mod"
  - "build/KMM_Elite/scripts/kmm_elite_data.lua (generated)"

depends_on: ["runtime Elite", "runtime Conductor LINKN", "tools/arms_audit.py", "tools/gear_reach.py"]
last_verified: 2026-11-23
---
# Stream elite

## Purpose
- Rich factions hold elite mini-units; owner change of a town is a real engine town variant; best gear stays on strong squads, in lairs and ruins, not in
  shops.

## How it works
- Elite units: per unit 3 CHARACTER (fighter, veteran, commander: clone of the faction's base fighter with full gear from the catalog) and a SQUAD_TEMPLATE
  (1 commander + 2-3 fighters + 1-2 veterans). Special squads gated by the vanilla "player enemy" world state (`native_special`). Writes kmm_elite_data.lua.
- `ws_own.py` (LINKN): per pair "model town -> new owner" an own WORLD_EVENT_STATE "KMM town <town> -> <owner>" (always false by itself: contradiction on a
  vanilla unique
  `rules.false_npc`, true only through `KMM_Native.ws_set`) and a TOWN variant = clone of the best existing variant with `world state` = our state; the base
  town gets an
  "override town" link (add only). Sids come from rules/ws_own_ids.json (append only: the save keeps the variant in GAMESTATE_TOWN.replacementTown).
- `elite_trophy.py` (last step of fix): for each VENDOR_LIST that a trader squad sells from and that holds top-tier items a copy "<name> (shop)" without them;
  trader squads
  point at the copy; lair, ruin and loot containers keep the full list. Item leaves shops only while the world holds it (worn by spawned squads, lairs, ruins,
  placed).
  Registry rules/elite_trophy_sids.json (append only).

## State and switches
- Flags in rules/streams/elite.json; rules/elite_trophy.json `enabled` is true now (its docstring says "false by default": stale). A trader already in a save
  keeps rolled stock.

## Known defects and their root cause
- Before LINKN the conductor flipped 45 shared states ("Tengu is alive") that vanilla and Kaizo read: side effects. Fixed by own states per pair.
- Rw_world removes the LINKN variants from towns owned by Reactive World (one owner per record).

## Signs in save/log
- `KMM_Native.stats()` overrides > 0 after a town change; Elite squad near a rich faction town; fewer top-tier items in shops (not checked in game).

## Duplicates
- Runtime Elite spawns the same squads by wealth; stream elite opens them by world state. See runtime Elite.
