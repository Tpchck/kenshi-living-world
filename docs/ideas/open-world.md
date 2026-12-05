> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Open world: no acts, no quiet start (stage 1: design and audit)

Playtest 04.12: "rethink the phases ... start everything at once, not cyclic, the game may end in any way";
"everything in the game happens from the very start, a grimdark sandbox"; "we invent no decisions, the best are already invented".
So: delete, do not replace. No new pressure model, no new clock.

## Design
1. Delete the STORY turnover: KMM_Conductor_Runtime.lua STORY block (lines ~11-330: story_* functions, KC.STORY.tick, the call
   KC.STORY.tick(day) in KC.advance), rules/conductor_params.json params.story (cycle, acts, seed), the hooks story_state /
   story_reset in KMM_Conductor.lua:197-198, docs/STORY.md (removed). The conductor then runs on its BASE params from day one
   (the acts only multiplied them, x0.5 to x1.8; the base was always the neutral point).
2. What already reacts to the world at once, with no act (each reads world state, none reads the act): chaos
   (crisis_threshold, incursion_chance, per-faction crisis), flows.famine_unrest (food), succession and shards
   (warlord_chance, succession.split_chance), treaties.propose_chance, utility weights (raid, trade, capture, alliance, hide),
   relic race (KMM_RelicRace), siege, gang/faction fates (ADR 0014/0015). Famine, twilight (relic wear), night (chaos heat),
   scramble (relic digging) were only a global tilt of these by a score; the mechanics stay and now act on their own state.
3. Only the act reads that would go dead, and what covers them:
   - KMM_Conductor_World.lua:1191-1230 (goal weights x1.2-1.6 by act, `act_base` danger): `act` is nil, base weights stay;
     goals keep need/weak/hunger weights that already follow the world. `act_base` (rules/conductor_params.json:1017) is deleted.
   - Rumors `story_*` types (KMM_Rumors.lua:136-142 and RU lines ~259-265): never emitted. Same talk is already covered by
     the rumor types famine, ore_crisis, mine_exhausted, chaos_incursion, relic_*, succession_*: delete the story_* texts.
   - `ore.*` act mods (ruin_raid_gain, comp_wear_focused): the ore module is retired (docs/modules/runtime/ore.md); no loss.
   - The `forge` metric reads KC.S.forge (a separate state with until_day, Econ.lua:1372/1428): untouched.
4. Ending: nothing pushes the world back to calm; a power can be gone, one can rule, a region can lie in ruin.
   Life refills through the bodies loops of docs/ideas/world-cycle.md (regenerates, pop floors L5): not story, kept.
5. Fates (ADR 0014/0015), is revival timer-driven? Partly. Revival is a weighted roll: first roll 3-10 days after the fall,
   then every 7-20 (state 10-30, horde 14-30), weight = base x factors of strength, money, food, enemies (0014); "restored"
   needs a leader free again. The cadence is a clock, the odds are world state. But revived weight (0.3+s)(0.3+m) is above
   zero for any gang, so every fallen gang eventually returns: a timer-eventual revival. Proposal, no new mechanism: keep the
   cadence as sampling, and let revival roll only while the gang still holds something in world state (a living member or
   lieutenant, a town or camp, money > 0); with none of them the gang stays extinct. The conductor's succession crisis
   (45-120 days fixed, KMM_Conductor_Base / ADR 0015) is a fixed timer: end it by world state (heir named or chain dead) with
   the days as a cap only. Both are stage 2 only if the check of the code confirms; not verified in code here.

## Audit of start delays (runtime build/KMM_*/scripts, rules/)
| file:line | delays | proposal |
|---|---|---|
| rules/conductor_params.json:15 first_tick_days 1.5 (Runtime.lua:319) | first world step on day 1.5 | 0.25 (still after the load gate) |
| rules/conductor_params.json:16 first_event_after_days 2 (Runtime.lua:320) | first big event (town capture/attack) | 0.5 |
| rules/turf.json:47 first_day 10 (World.lua:601) | turf and market wars before day 10 | 0 (war_gap, world_gap stay) |
| rules/conductor_params.json acts.quiet, cycle.first (first quiet 70-100 days; incursion x0.5, warlord x0.5) | chaos incursions, warlords, relic focus | deleted with STORY |
| rules/gang_fates.json:24 horde first_days [14,30] (GangFate.lua:506) | first fate roll of a horde in `normal` | [1,6] |
| rules/gang_fates.json:15,23 first_days [3,10] (GangFate.lua:285,409,433,534) | roll after a fall/blow | keep: it is time to settle after a blow, not a start gate |
| rules/conductor_params.json:323-344, KMM_Traces.lua:1903-1928, 2633-2666 first_hour_* | first traces near the player at +60 s, gap 420 s, wait while the player is within 8000 of a town, poor gate up to 5400 s | player's first hour: keep the town wait; shorten poor gate and gap only on the owner's word (it guards the start squad) |
| Traces hostile_gap_seconds 600, hostile_after_ko_seconds 300 | hostile traces after a hit or KO | keep (player KO protection, owner side) |
| KMM_Gov.lua:314-317, 367-375 quiet/settle_s, Runtime.lua:973; Elite alive_grace 40 s | load gate, loading | keep (load and save protection) |
| World.lua:1317, 1508 goal_gap 6 | only after a goal ends; nil at start | none (no start delay) |
| Sync.lua:99 fac_cooldown, Siege.lua x.cd, Outlaws cap_day=3 | cooldowns start empty; cap_day is a per-day cap | none |
| Fates.lua:814, Nemesis.lua:2522, Outlaws.lua:1890 `day <= 0` | guard against no clock | keep |
Not found by grep (min_day, start_day, from_day, after_days, DAY < N, first_*, grace, warm): any other gate in Lua or in
rules/ or tools/streams (campaigns, world states). The grep is not proof of absence.

## Code stage would hold
build/KMM_Conductor/scripts/init/KMM_Conductor_Runtime.lua, KMM_Conductor.lua, KMM_Conductor_World.lua (act reads),
build/KMM_Rumors/scripts/init/KMM_Rumors.lua, rules/conductor_params.json, rules/turf.json, rules/gang_fates.json,
docs/modules/runtime/conductor.md, docs/STORY.md (deleted), tests that name story (tools/test, check with affected_tests).

## Save effect (owner's save "Ordo Hermeticum", day 2.5)
S.story is in the conductor save: act, cycle, hist, k, e. With the block gone it is never read; the save keeps the unused
table and loads fine (tolerant reads). The act multipliers are not saved: params are rebuilt from base every load and
story_apply rewrote them each day, so at day 2.5 (act quiet) the world simply returns to base params at once. Rumors
story_* entries already in the journal stay as old lines. Passive sign: log line `story: removed`, no `The age turns`.

## Stage 2 done (04.12, refined by the playtest word: easy first days, then the world speeds up by its own consequences)
Done: STORY deleted (Runtime block and tick call, params.story, act_base, act weights in KC.GL.pick, Conductor.lua hooks, docs/STORY.md, test_story.py).
Delays: first_tick_days 0.25; turf first_day 2; horde first_days [2, 6]; first_event_after_days 2 and the Traces first-hour gates and
hostile gaps stay as they were. Revival by state: GangFate holds_world; conductor succession ends by strength and food
(succession.end_share 0.95), `days` is the cap. Left (Next): the unreachable `story_*` rumor texts in KMM_Rumors.lua and their
tests (test_forms, test_visibility) are not removed.
