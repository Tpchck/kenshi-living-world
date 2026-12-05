---
name: Rumors
kind: runtime
pillar: P3
status: written (T-003)
switch: "rules/features.json runtime_off: rumors; data twin: rules/living.json row rumors"
files:
  - "build/KMM_Rumors/scripts/init/KMM_Rumors.lua"
  - "build/KMM_Rumors/scripts/kmm_rumors_towns.lua (build/KMM_Rumors/tools/gen_towns.py)"
  - "build/KMM_Rumors/_dev/test_forms.py, test_news.py, test_visibility.py, test_road.py; build/KMM_Rumors/tools/test_rumors_world.py"

depends_on: ["KMM_Conductor chronicle", "stream living"]
last_verified: 2026-11-23
---
# Rumors

Returned in T-003 from the parent of a4f55e1 (v0 with V2 to V6). Reads the conductor journal in memory (chronicle.log is the fallback).

## Purpose
- Barmen and traders speak of real events: a town fell, a caravan was robbed, a boss is dead; a journal line records what the player heard.

## How it works
- Source: chronicle.log (TSV contract of the conductor). Delivery: `Character:say(text)` for an NPC near the player; journal
  `ManagementScreen.getSingleton():addMessage(owner, msg, ML_NORMAL)` (marker `journal: addMessage ok`); small talk of the town on entry (V4).
- Delay: the news travels at `NEWS_SPEED` 18000 units per game day, cap `NEWS_MAX_DAYS` 7; big events and heralds (refugees, caravan nearby) are faster;
  distortion by narrator role (character template name) and distance.
- Heard ids are string keys only (review 3 N3/N4: a number key went through KC.ser %.6g; number keys of an earlier build become strings on
  adoption).
- Told rumours, heralds' news and the forms ledger live in the conductor state `C.state().ext.rumors` (review 2 R2: one save owner,
  saved in parts; the old sdata keys were cut at 4095 bytes). An older save: the old keys are read once at load and move in
  (`told list moved into the conductor state`); after that the old keys are written empty. Mirror: logs/rumors_told.tsv.

## T-015 L1 (visibility)
- Audit 26.11: 18 world events in the session of 24.11, 1 reached the player (VISIBILITY pct 5.6). Causes: the form key `type#form` was locked for a year
  (each type could be told 4 times a year), delivery only in towns, heralds read only inside the town check, outlaw_new 0 of 10 told.
- Form key is now `type#form@actor` (faction, else leader, else attached faction id, else town); cooldown `FORM_COOLDOWN_DAYS` 4 (the old `story_*` yearly lock is gone with the STORY types). Keys of an earlier build (no actor) expire by the cooldown.
- Road delivery (outside towns, `ROAD_ON`): the best free NPC within `ROAD_TALK_RADIUS` 700 (a herald squad first, then role, then distance; not in a town,
  not down, not fighting, not an animal; a member stands for its squad's leader, no getSquadLeader call) tells one event not farther than `ROAD_EVENT_RADIUS`
  and not older than `ROAD_FRESH_DAYS`. Nobody around: a near event (`ROAD_JOURNAL_RADIUS`, `ROAD_JOURNAL_DAYS`) goes into the journal only. Told key `id|road`, journal-only `id|~road` (VISIBILITY `roadj=`, not in `shown`/`pct`; skipped without marking when the journal day cap or the chronicle refuses the line);
  log `told ... town=road`, with `speaker=journal` for the journal-only case; own gap `ROAD_GAP_SEC` and day cap `ROAD_MAX_DAY`.
- Heralds are scanned wherever the player is (not only inside a town); `HERALD_RADIUS` 4500 against the real arrival distance 1800-3200.

## War news only with a mark in the save
- Types: raids, repelled attacks, waylaying, slave raids and freeing, allies' help and failure, betrayal, mobilising and standing down,
  warlords and splits, siege news, `base_raid`, towns changing hands. The model event stays in the conductor journal and chronicle.log.
- `KMM_Conductor.war_backed(ev)` lets it be told (bubble, journal, Nemesis message and greeting or battle-site lines) when `ev.native` (engine
  campaign), `ev.mark = relation` (the engine relation of the pair moved after the event, set by the relation writer) or `ev.mark = squad`
  (Traces spawned a platoon for it; a siege line while its besiegers are in the persistent registry). A town changing hands needs the
  engine owner (`ws_applied`, `core_owner`) or a squad, and still passes `capture_confirmed`.
- A held event is not used up: it is told when its mark appears (a spawn near the player, a later relation write). A relation clamped at
  -100 or held at the same-town floor gets no mark. `demobilized` is told once Traces walks the column home (courier, `mark = squad`). `mine_opened` stays muted (no squad behind it). B5 (04.12): also muted `goal_milestone` (a faction number, no object) and `relic_forge_known` (emitted before the champion lever answers; the champion is told as `relic_*`); `story_*` texts and the yearly lock are removed. Kept as having an object: lie_low (patrols stay home), gear_worn (raid motive), loot_sold (stock price), trade_route (shelves).
- Not gated: fights of the player's own squad (read from the engine), base raid outcomes (read from the campaign or the spawned raiders),
  native campaign events.
- Passive signs: for a `journal event=<id>` / `told event=<id>` war line the saved event has `mark` or `native`, and kmod.py shows the moved
  relation or the platoon; rumors module line of Gov: `war_held=`.

## Feedback (wave 4a)
- T6 channel: addMessage returns without error, but no read-back of the message tab is known (docs/engine), so the call alone proves nothing.
  The first journal line of each game day also goes through `GameWorld:showPlayerAMessage_withLog` (`JOURNAL_ECHO`, one call a day, pcall; a failure
  switches the echo off). Log: `journal echo ok via=showPlayerAMessage_withLog` or `journal echo FAILED`; counters `vstat.echo`, `echo_fail`. The call is
  unproven in game (also used by Diplo); which tab or screen line the player sees stays for a playtest.
- T5 fate of those met: KMM_Fates marks a fate event `met` when the player's squad met that hero; Rumors weights it `MET_WEIGHT` 2 in the candidate score.
  One cue per act is already there (Cut, Traces heroes, Nemesis, RecruitRace `say`; war and deed news through this module); no new helper.
- L14: slave news (`slave_raid`, `slaves_freed`) passes `KC.WAR.backed` only with `ev.mark = squad`: Traces spawned the freed column (`vfreed`) or the
  refugees of the raided side. A moved relation alone no longer counts. Sign: `war_held=` rises, `no_chain` in the Gov why line.
- H10 (chronicle of standing) closed: the player's standing already reaches the world as `outlaw_pc_wanted`, `nemesis_title`, `deed` and base raid lines, all told here;
  a separate chronicle would only repeat them. W15 (rivals' reputation talk) dropped: no data behind it, the ally ripple already moves rivals' relations.

## Road and assassin news (02.12)
- Traces emits `road_wait` (a caravan trip held back by hazard weight; once per job, destination town named), `road_escort` (guards sent beside a caravan) and
  `assassin_avenge` / `assassin_bounty` / `assassin_rival` / `assassin_rival_squad` (the last: a faction marked the player's warband as a rival; when the squad is sent; `b` = the taker's faction for a rival order). Each type has four English
  forms in the text table; `road_wait` and `road_escort` are noisy types (cap 1 a day, weight 0.8 and 0.6). Assassin lines never name the target: the event
  carries no target name. No `war_backed` gate (the event is itself the spawned squad).
- Outcome: `assassin_done` (field `result` killed | down | wiped | gave_up) picks the pool `assassin_done_<result>`; only killed and down with an NPC target
  (`leader_name` on the event) use the `_named` pool and name him; a player target is always "a stranger with a price on the head" (the player is named nowhere).
- Not built: news of town variants
  after a fall (scavengers, escaped slaves, conquerors' caravans): the engine flips the variant by its own world state and no event is emitted for it.
- Signs: rumors.log `told ... kind=road_wait|road_escort|assassin_*`; Traces log lines `caravan wait`, `caravan escort`, `assassin sent`. Test `_dev/test_news.py` (section 7).

## State and switches
- Told-list in the conductor state (`ext.rumors`). Switch `runtime_off: rumors` (KMM_Gov). Language `LANG` "en". Mod KMM_Rumors in rules/load_order.json.

## Known defects and their root cause
- `VISIBILITY day=3 events=0 shown=0` (18.11, 21 lines): not a defect of the module. Rumors stood in runtime_off then (98fb998), the tick never read the
  conductor journal (chronicle.log of that session holds 40 events) and the only lines were written by the save hook. On 16–17.11, with the tick on, 18.5 %
  of the events reached the player (`told event=`, `journal: addMessage ok`). T-003: a save without a read in the session writes `VISIBILITY skipped`.
- Own text through `say` (a vanilla speech bubble) and the vanilla message log; lines in vanilla dialogue for fixed events stay with the living stream.
- T-003 re-wired the Nemesis journal check (journaled, chronicled, greet_said); the module publishes with rawset and reads the conductor with rawget.

## Signs in save/log
- rumors.log `VISIBILITY ... shown > 0`, `journal: addMessage ok`; a rumour line said by a barman with a real event text.

## Duplicates
- Stream living row `rumors` and synergy `reactions` put event-gated lines into vanilla dialogue by data. Data executes lines for fixed events, the module
  only for model events.
