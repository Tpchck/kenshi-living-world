---
name: Deeds
kind: runtime
pillar: P3
status: on
switch: "rules/features.json runtime_off \"deeds\""
files:
  - "build/KMM_Conductor/scripts/init/KMM_Deeds.lua"
  - "logs/deeds.log"

depends_on: ["KMM_Gov", "KMM_Conductor"]
last_verified: 2026-11-28
---
# Deeds

## Purpose
- The world reacts to deeds, not dice: every attack, win, kill, execution, help, first aid, rescue to bed and capture the engine sees becomes
  one event per pair of factions per game day.
- Witnessed crimes of the player are marked seen or unseen, so rumours, memory and bounties need a witness.

## How it works
- Engine callback `FactionRelations::affectRelations(self, otherFaction, eventType, multiplier)` (self = faction whose relation changes,
  other = who did it) counts into an aggregate window; every `flush_s` the window goes to `KMM_Conductor.emit` as
  `{type="deed", kind, tone="harm|help", a, b, by_player, to_player, n, w, counts, x, z, town_sid, text}`.
- `BountyManager::notifyCrimeWitnessed(self, faction, againstWho, expiryTime, crimeType)` gives witnesses; a deed against faction b inside `wit_s`
  counts as seen (`src=crime`).
- Witness search (player deeds): the nearest `wit_max` NPCs of the loaded zone within `wit_r` are asked; the downed men of the
  victim side are not candidates (they are the ones it happened to; standing friends of the victim are the best witnesses). An
  unseen deed remembers each downed victim whose engine record (`lastGuyWhoDefeatedMe`) names the player's side (hit on his feet,
  he saw the doer; plain values: handle string, deed copy, day; at most `vic_cap`). When he is up again within `vic_days` game
  days the deed is emitted once more as seen (`witness_src=victim`). Cleared on a load epoch.
- Player attacks on a faction already go as `player_raid` / `attack_on_player` (melee hit hook), so `attacked` with the player is not emitted.
- Callbacks are registered at load (T-001 H), the tick is only a fallback; silent when KMM_Gov is missing.
- The relation callback also fires for the amount overload (third argument = points), so a deed needs proof: a melee blow
  between the sides at most `hit_s` before the window (`late_s` per event id: bled out later, first aid, bed, capture), or,
  for defeat, kill, execution and capture, the engine's own `Character.lastGuyWhoDefeatedMe` of a downed or dead member of
  the victim naming the doer's faction, that winner alive and within `rec_r` (`by_record`; first read under
  `KMM_Gov.probe_call` key `deed_defeater`; the first backed deed is logged as `backed by engine record`). Help keeps the
  doer's side on `hit_s`. A new
  load-gate epoch drops the window and the blow records.

## State and switches
- Per-window counters, per-session. Switch `runtime_off` entry `deeds`. Caps of events per day for NPC and player deeds.
- Town heat feed (L18, docs/ideas/town-heat.md): the witnessed-crime handler also writes the crime name into a 16-slot ring (plain strings, worker thread); the main-thread tick drains it into `KMM_Town.heat_crime(name)`. Param `deeds.heat` (default true) off = the ring is read and dropped. A world change drops the ring. Cost: no work per load; per tick one integer compare.

## Known defects and their root cause
- Callbacks were registered from the tick and the module stayed quiet when off: fixed in d6999f6 / 9d47cca (quiet Deeds without Gov).
- Direction of `self` / `otherFaction` was marked "?" until the game log; first callback seen 19.11 (`first callback: event 1 (attacked)`).

## Signs in save/log
- Counters `stats.unbacked` against `emitted` and `by_record`.
- Worker-thread hooks (30.11): affectRelations, notifyCrimeWitnessed (Deeds, Outlaws b1) and the melee blow hook (Conductor) are registered with `workerThread = true`; the engine raises them off the main thread. deeds.log `hook call reached Lua: w_rel` / `w_crime` (once each) shows calls arriving; the Gov `mod deeds` stats line shows `w_rel`, `w_crime` and the blow queue `hit_calls hit_queued hit_drained hit_dropped hit_dup hit_gone`; Outlaws `b1_wcalls`. `hit_calls` 0 after fights = still not delivered; `hit_dropped` high = queue cap 64 too small. Unproven in game.
- deeds.log `victim teller: ... is up again and tells it`; counters `vic_mark` (remembered) and `vic_tell` (told); a `witness: ... seen src=victim` line follows.
- deeds.log: `affectRelations hook registered`, `witness: notifyCrimeWitnessed hook registered`, `first callback: event ...`; chronicle.log deed lines.
- Heat feed: stats `heat_sent` (names handed to Town), `heat_nolink` (Town missing). Theft sign, log only: deeds.log `theft: Item::_NV_notifyTheftFrom sign registered` and, when a theft reaches Lua, `hook call reached Lua: w_theft`; counter `w_theft`. Unproven in game (registration known, firing not).

## Duplicates
- Class Ch (read only). Revenge and reactions to deeds are data (synergy, `reactions`, `recognition`); Deeds only feeds the model and Nemesis.
- T-010 (7): Bridge ripple makes its own `affectRelations` calls in the player's name; Deeds skips them while `KMM_Bridge.busy()` (stats.bridge, one log line).