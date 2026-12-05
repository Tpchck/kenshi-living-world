---
name: Town
kind: runtime
pillar: P1
status: written (T-003)
switch: "rules/features.json runtime_off: town"
files:
  - "build/KMM_Town/scripts/init/kmm_town.lua"
  - "build/KMM_Town/scripts/kmm_town_data.lua (written by tools/streams/town.py from rules/streams/town.json chain)"
  - "build/KMM_Town/KMM_Town.mod (data, stream town)"
  - "tools/streams/town.py"
  - "build/KMM_Town/_dev/test_town.py, test_u3_famine.py"

depends_on: ["KMM_Stock", "KMM_Conductor", "stream town"]
last_verified: 2026-11-23
---
# Town

Returned in T-003 from the parent of a4f55e1 (deleted 19.11). Data part (AI packages of residents) stayed alive as stream town.

## Purpose
- A town at work: master at a machine, crate, porter, shop or caravan; goods are seen in the crate, in the porter's inventory, then on the shop shelf.
- Hunger of a town shows in its loaded productions and farms (`PRODUCTION_STARVED`, U3).

## How it works
- Only in a loaded town near the player. Master = NPC whose action is machine work (`AUTO_LABOURING_MINES`, `OPERATE_*`); machine known to data
  gives store category and product; if `KMM_Stock.take` gives a unit the product is created in the machine crate, else in the master's inventory;
  no stock -> event `town_shortage`.
- Porter = the free NPC of the town nearest to the crate: the item moves from the crate to him, he gets a vanilla move order
  (`Character:addOrder(nil, MOVE_CUS_ORDERED 29, nil, false, true, trader position)`) to the nearest shopkeeper or caravan trader;
  the item goes to the trader only when he stands within `arrive_r` 600 of him (not before `carry_seconds` 40); no progress for
  30 s -> the order is repeated (twice at most); not there in `carry_max_seconds` 240 -> review 2 R4: `reThinkCurrentAIAction`, the item
  goes back to its crate (or master), else to the trader, nothing credited (review 3 N2: the very item of the job, found by the handle kept
  at pick-up, never another item of the same type); log `porter did not reach the shop in 240 s (N from it, …): the
  … item back to the crate|trader|kept`. R3: `addOrder` runs under the shared crash lock `KMM_Gov.probe_call("addOrder")`.
- `KMM_Town.carrying(hand string)`: true while that character has an active porter job; the weapon pass of KMM_Traces leaves him alone.
- Visibility: the item lies in the crate, the porter walks with it, then it lies on the shop shelf; arrival is checked every poll (2 s).
- U3: vanilla `PRODUCTION_STARVED` by the Stock shelf, smooth, with rollback on abundance.

## NPC routine (29.11, first step: read probes and marks)
- Question: when do the engine's town residents go to bed and get up, and can the build move that to the clock. Switches `routine_probe`,
  `routine_mark` (`routine_mark_s` 120 s) in the module config; every resident NPC the scan meets (never a player character or an animal) is
  handed to `KMM_Native.routine_mark`, and the game hour (days fraction x 24, as in Predators) to `routine_hour`, once per cycle. Nothing is written
  to the world; the shared TaskData durations are only read.
- Probes, once per session each, every stage under `state/probe_routine.lock` (left behind = the call crashed; the next session writes
  `state/probe_routine.off` and skips them for good): TaskData of RELAX_IN_TOWN_PACKAGE, GO_HOME_AND_GO_TO_BED, PATROL_TOWN (durationMin,
  durationFuzz, isDurationBased, endsAfterTime), `AI:scoreGoToBed` for one NPC at night (22-5 h) and one by day (9-19 h), size of
  `AITaskSytem.pathFailures` for three NPCs.
- Bias arm (02.12, `routine_bias` in Town cfg and kmm_native.json): Town arms the native bed bias once per session behind `state/probe_routine_bias.lock`; lock released 20 s after the first biased score or after 300 s; the proof step runs once per poll cycle (ro_hand_hour), the lock text carries the biased-call count (`<time> <n>`); a lock left at load blames the bias only when n > 0: then `.off` for one session (removed at the next load, then it tries again). Signs `ROUTINE bias armed|proven|off for one session|lock found with no biased call`. Calls: one native call at arm, one stats read per 10 s while armed.
- Signs: stock.log `TRADE ROUTINE probe taskdata: ...`, `ROUTINE probe scoreGoToBed night|day: hour= score=`, `ROUTINE probe pathFailures npc N: n`
  (`ERR` or `no TaskData (no TaskRepertoire global)` = that binding does not exist as written), and every 15 min `ROUTINE: residents_seen= marked= skipped= | native hook= bias=
  marks= bed_calls= up_calls= bed_marked= up_marked= bed_biased= up_biased= no_clock= read_fail=`.
- Unproven: every binding of the probes (how Lua reaches a TaskData by type is a guess with two spellings; none may exist), that `Character:isResident` means
  a town resident for a non-trader, that the hour is days fraction x 24 (day start at midnight), and the whole native side (docs/modules/runtime/native.md).

- 2.11 (01.12): a resident that is down or unconscious is never marked (`hurt_skipped` in the ROUTINE line); the native side cannot read it. The hour
  goes to `routine_hour` at the start of every poll cycle (before the player check) and once a second from the scan, so the native clock stays under its
  150 s limit while any mark lives (the old per-resident hand left a gap of ~18 % calls without a clock). A second line every 15 min,
  `ROUTINE buckets ...`, shows the score buckets (native.md).

## State and switches
- No save of its own: counters in conductor slot `S.town[sid].vis`. Switch `runtime_off: town` (KMM_Gov); guard per function.
- Town heat (L18, docs/ideas/town-heat.md): `S.town[sid].heat = { v, d }` (value and game day; decays `heat_decay_day` per day on read) and `S.town[sid].fence[key]` (originals of flipped fences). Town is the only writer; `KMM_Town.heat(sid)`, `heat_hot(sid)` read it next to the conductor's `town_mood`. Switches (town config): `heat_enabled`, `fence_flip` (both on), guard steps `heat` and `fence` in KMM_Gov health. Values: weights `heat_w` (stealing 1.5, murder 2.0, lockpicking/looting/uniform theft 1.0, assault 0.5 ...), hot at `heat_hot` 1.0, cap `heat_max` 4.0, decay 0.25 a day (one theft = 6 days to cool), a repeat of the same crime inside `heat_gap_s` 20 s is one. Fence flip: inside the town cycle only, for at most `fence_max` 6 resident traders of the scan; a trader whose `_iBuyStolenGoods` is true gets false under `KMM_Gov.probe_call("stolen_flag")`; the original true is kept and written back when the town cools, when the player leaves, or at the next scan after a load; a data value of false is never written. A real fence is skipped (counter `fence_kept`): a trader whose faction name is in `fence_factions` (Shinobi Thieves) or whose platoon also buys illegal goods (`_iBuyIllegalGoods` read in pcall, first read unproven). Load cost zero; per cycle in a cool town with nothing kept: no reads.

## Known defects and their root cause
- Heap corruption 17.11 23:49: `addItem(item, 1, false, true)` destroyed the item when a stall was full; the code then tried the next stall with the destroyed
  item ("Item already has destroy reason" x4 in kenshi_info.log). Fixed in 80958e1: add without destroy on failure, refused item goes back with drop on
  failure;
  a relic is equipped only after `addItem` succeeded. Keep this fix on return.
- 16.11 review "log says delivered, nobody carries": root cause, the porter got the item and `carry_seconds` later the item jumped to
  the shop by a timer while he stood where he was (the module gave no walk order). T-003: move order, delivery on arrival only.
- Removed with its Stock intake (made, vis_made, take, add, workshop, put_item, pick_item exports) in a4f55e1; T-003 re-wired them.
- ORE4 town miners: never counted in game (no `ore=` in stock.log 12.11-24.11): only 87/152/189 at an ore template counted, while town and
  camp crews run the pretend 190/221 and stone mines were no template. T-008 step 2: one owner, KMM_Ore counts every mine and its workers
  and draws the town vein (`npc_mined`); this module only keeps a miner out of the porters: labour at an ore template (`KMM_Ore.ore_kind`,
  table lookup) at once, a pretend crew member seen at a mine within 0.5 h (`KMM_Ore.is_miner`). The `mine` step is gone.

## Signs in save/log
- logs/stock.log `TRADE porter carried …` (walked to the trader), `TRADE porter did not reach …`, `U3 starve/restore`; probe
  `carrier_api` fails when porters were ordered 4+ times and none arrived; a porter NPC with an item in the inventory (kmod.py).
- Past lines: stock.log and debug.log `[KMM_Town]`.
- Heat: stock.log `TRADE heat <town> +1.5 (stealing) = 1.50 hot`, `fence <name>@x,z in <town> stops buying stolen goods`, `... buys stolen goods again`; stats `heat_adds heat_dup heat_wild fence_flipped fence_restored fence_fail fence_unread`. Unproven in game: the flag write itself (probe sign `PROBE fence_flag` in probe.log) and whether the engine reads the flag at sale time. A save made while a fence is flipped keeps false until the next scan of that town restores it.

## Duplicates
- Stream town gives residents schedule packages (work, bar, sleep) and shops; this module only moves goods. Vanilla trade runs in parallel.
