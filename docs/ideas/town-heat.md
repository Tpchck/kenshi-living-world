> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# A robbed town stays wary (concept, L18, 30.11)

Status: decided by ADR 0016; built in the same pass (Deeds, Town, Probe). Lore: none needed. Owner modules: Deeds hears crimes,
Town is the single writer of heat. Pillar: a world that remembers what the player did (concept.md, criminal world).

## Mechanic
- A crime of the player that the engine reports as witnessed (`BountyManager::notifyCrimeWitnessed`, the handler is a worker-thread handler
  and only queues) heats the town the player stands in. Outside a town: no heat.
- Heat is a number per town, stored in the conductor's town slot, decaying by game days (0.25 a day). Weights per crime: stealing 1.5,
  murder 2.0, lockpicking, looting, uniform theft 1.0, assault 0.5 (full table in modules/runtime/town.md). Cap 4. Hot from 1.0.
- While hot, the town's resident traders that buy stolen goods in data stop buying them (`Platoon._iBuyStolenGoods` false). When the heat is
  gone, the player leaves, or a save was made in between, the data value is written back. A flag that is false in data is never touched.
- The fence is a part of the town, so a hot town is a place where a thief cannot sell: the player must carry the loot to a cold town or a
  fence that the world keeps outside the law. No ban of the player's possibilities: the loot still exists and sells elsewhere.

## Facts and limits
- [engine docs] `_iBuyStolenGoods` is RW from Lua; its write on a platoon has no in-game trace yet: first call under the shared crash lock
  (`KMM_Gov.probe_call("stolen_flag")`) and the probe `fence_flag` in probe.log. The flip is on by the lead's word before that sign is read.
- Unproven: that the engine reads the flag at sale time (not cached); which of platoon and platoon.me carries the field (both tried).
- `Item::_NV_notifyTheftFrom` is registered as a log-only sign in Deeds (`w_theft`); it does not feed heat.
- Not done: patrol or street dialogue gated by heat (no data support read), heat from NPC-on-NPC theft, heat of towns the player left.

## Cost
- Nothing at load. Per crime: one queue slot and one town lookup. Per town cycle with a hot town: at most 6 flag reads. No data stream.
