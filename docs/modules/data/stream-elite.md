---
name: stream-elite
kind: data
pillar: P4
status: on
switch: "rules/streams/elite.json: gate_guards, personal_guard, native_special, own_ws (enabled flags); rules/elite_trophy.json enabled"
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
last_verified: 2026-11-25
---
# Stream elite

## Purpose
- Rich factions hold elite mini-units; owner change of a town is a real engine town variant; best gear stays on strong squads, in lairs and ruins, not in
  shops.

## How it works
- Elite units: per unit 3 CHARACTER (fighter, veteran, commander: clone of the faction's base fighter with full gear from the catalog) and a SQUAD_TEMPLATE
  (1 commander + 2-3 fighters + 1-2 veterans). Special squads gated by the vanilla "player enemy" world state (`native_special`). Writes kmm_elite_data.lua.
- Gap (map audit 01.12): the town variants Fort Yabuta (900326, Yabuta Outlaws) and Fort Simion (900328) carry a faction but no residents; noted, not built.
- `ws_own.py` fall_twins (D2): twins of spawns gated on a dead conductor-town leader, gated by an own "KMM fall" state (sids 960001-960999 from the append-only registry rules/ws_fall_ids.json: leader sid -> state, source spawn sid -> twin; new keys via `python -I -X utf8 tools/streams/ws_own.py --register-falls`, an unregistered one is skipped, counter fall_twin_unregistered; the 99-state cap is checked before a state is taken; docs/modules/runtime/conductor.md "D2 twins").
- `ws_own.py` (LINKN): per pair "model town -> new owner" an own WORLD_EVENT_STATE "KMM town <town> -> <owner>" (always false by itself: contradiction on a
  vanilla unique
  `rules.false_npc`, true only through `KMM_Native.ws_set`) and a TOWN variant = clone of the best existing variant with `world state` = our state; the base
  town gets an
  "override town" link (add only). Sids come from rules/ws_own_ids.json (append only: the save keeps the variant in GAMESTATE_TOWN.replacementTown).
- Town variants (W3/L9, `town_variants` in elite.json, `ws_own.fill_variants`, concept in docs/ideas/synthesis.md rows W3 and L9): only links to existing
  squad templates on variants that vanilla flips by its own world states (no own flip needed, no new record; sid range 830300-830399 unused). What vanilla
  already does and is not rebuilt: sacked variants use the "_ruined empty building (NO SELL)" resident (no shop stock, no bar), the owner's guards are gone
  in the Holy Nation ruins; slaver camps whose master fell become "destroyed" or a farm town of the rebels. Added: `scavengers` (variants named "destroyed"
  without roaming squads, not Deadhive, not Reactive World): roaming "Scavenger Small"; `freed` (the same, owner Slave Traders = master dead): roaming
  "UC escaped slave"; `conquered_trade_uc` (Bad Teeth, Blister Hill taken by UC): roaming Caravan; `conquered_trade_slavers` (Cult village, Fishing Village):
  roaming Slaver caravan. Counters `town_variants_<class>`, `town_variants_links`, `town_variants_skip_have|skip_origin`. Merged data: 69 sacked variants
  (6 slaver camps among them) and 2 + 2 taken variants; load cost none at runtime, 79 refs in KMM_Elite.mod. Test tools/test/test_town_variants.py.
  `patrol_uc` / `patrol_slavers` (02.12c): the two taken classes also get road patrols of the new owner, up to two patrol-named templates of that faction found among
  all its SQUAD_TEMPLATE records (Empire army patrol and Empire army small patrol; slave hunters and slaver town guard patrol; world-state copies, gates and towers
  skipped); a faction with none is counted `town_variants_patrol_skip_none` (0 in the merged data). Sacked variants keep scavengers only: nobody holds them.
- Item lines (T10, IF12; `item_text` in elite.json, tools/streams/item_text.py): ARMOUR, WEAPON and CROSSBOW of data/catalog.json get one appended line after the vanilla
  text, `Craft of <culture>.` (lore group culture:X) and `Worn by A and B.` (factions with >= 30 % of >= 4 wearers; generic wearers never named). Counters `item_text_lines`
  (1272 in the merged data), `_made`, `_worn`, `_skip_have|foreign|few|missing`. The catalog is a snapshot: after a wardrobe change run tools/catalog.py. Not done: camp fires
  (IF13: a layout edit, hold until a count shows camps without fire) and the start text (IF16: record built by the fix stream, mechanics unconfirmed).
  Sign: the tooltip of a signature coat or weapon ends in `Worn by ...`.
  Sign: scavenger or escaped-slave squads seen near a variant after its boss died (the engine picks the variant; when it does is unproven).
- `elite_trophy.py` (last step of fix): for each VENDOR_LIST that a trader squad sells from and that holds top-tier items a copy "<name> (shop)" without them;
  trader squads
  point at the copy; lair, ruin and loot containers keep the full list. Item leaves shops only while the world holds it (worn by spawned squads, lairs, ruins,
  placed).
  Registry rules/elite_trophy_sids.json (append only).

- Gate guards (T-013 step 2, `gate_guards` in elite.json): one elite gate squad per big town (type 2/5/6/7, a gate guard squad among residents or faction defaults,
  >= 12 listed squads) of UC, HN, Shek, Traders Guild, Tech Hunters: clone of the faction's own gate guard squad with a captain and 2-3 guards (clones of its
  leader and main fighter, combat x1.12 like the T-007 guards), gear at arms tier <= T4 from the catalog (what the faction wears; UC and HN start from their elite
  set) and one rusted RELIC body piece by a small chance where the catalog has a lore-fit one (UC, TG, TH; none for HN, Shek), vanilla package "Gate guard -no turrets
  -arrests" (5216). The TOWN gets one `residents` entry. Build check `gate_violations` (package, tier ceiling, one RELIC piece, one squad per town); test
  tools/test/test_gate_guards.py. Atlas `touched` ignores this entry, so the stronghold guard step still runs on those towns.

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
