---
name: Diplo
kind: runtime
pillar: P1
status: on
switch: "rules/features.json runtime_off \"diplo\"; rules/streams/diplo.json astartes_orders.enabled (data part)"
files:
  - "build/KMM_Diplo/scripts/init/kmm_diplo.lua"
  - "build/KMM_Diplo/scripts/dialogue/kmm_diplo_line.lua"
  - "build/KMM_Diplo/scripts/kmm_diplo_data.lua (generated)"
  - "tools/streams/diplo.py"

depends_on: ["KMM_Gov", "KMM_Native", "stream diplo", "KenshiLua dialogue bridge"]
last_verified: 2026-11-23
---
# Diplo

## Purpose
- Talk to leaders, diplomats and gang bosses with an Envoy's Seal: ask for non-aggression, trade, alliance, or be asked for tribute.
- A rival-faction leader near the player can be challenged to a duel (X3) and the outcome has a clean end (win, loss, kill, timeout).

## How it works
- Dialogue "KMM Diplomacy" (data KMM_Diplo.mod) is open while the speaking player character carries the seal. Player lines run Lua through the
  KenshiLua dialogue bridge ("run lua script" -> kmm_diplo_line.lua -> `KMM_Diplo.on_line`).
- Decision of the faction (wave 3): interest from vanilla relations (`FactionRelations`, read only) and faction data (strength, neighbours in
  kmm_diplo_data.lua from rules/conductor_world.json): relation, threat of a strong hostile neighbour, common enemy, weakness against the player squad,
  the player's money, boredom. Kinds: non-aggression, trade, alliance, tribute demand.
- Outcome by the vanilla reply effect `DA_AFFECT_RELATIONS` (rules/streams/diplo.json `rel_effects`) and `DA_TAKE_MONEY` / `DA_GIVE_MONEY`;
  Lua writes nothing into relations. The faction answer is a twin reply on a reserved condition (intercept of `Dialogue::_checkCondition`,
  codes `dec_*`); with the intercept silent, item tokens on "target has item" carry the answer.
- World conditions (S4): owner hostile to the player, town taken (engine owner differs from data), `duel_open` for the duel dialogue.

## State and switches
- Cooldowns are per session only. Switch `runtime_off` entry `diplo`. KMM_Gov throttles it (`diplo: throttle` lines).

## Known defects and their root cause
- ARCH.md runtime table still says "decision by the conductor model"; the code reads vanilla relations since wave 3 (19.11).
- Throttle lines in debug.log (13 per session) came from Gov timer noise; fixed in d6999f6 (D).

## Signs in save/log
- debug.log `DIPLO_COND first call reached Lua (registered with workerThread)` once: the condition hook also answers game worker-thread calls (it reads only WV; the load gate is a flag the tick sets).
- debug.log `[KMM_Diplo] DIPLO_WORLD`, `DIPLO_COND`; session_report "dialogue bridge lines N, diplomacy decisions N".
- Save: relation deltas after a talk (kmod.py), tribute money moved.
- Demand ladder (docs/ideas/demand-ladder.md): a paid counter goes through `pay_credit`, so it starts the faction's shared pause
  (conductor `S.paid[fid]` in the save; its model raids skip with `pact_base_skip`). Diplo names a
  price only when the player asks, so it does not read the pause.
- X3 duel records hold no engine object: `rec` is { name, handle string }, the duel and the ask keep handles (traced 01.12).

## Duplicates
- Vanilla leader talk and the Kaizo / Talkative mods stay; KMM Diplomacy only appears with the seal, so it overlaps nothing.
- Against vanilla levers: none. Vanilla has no player-asked price talk with a leader (its leader dialogues are quests, hire and trade), relations move only by its own deeds, and vanilla demands (tax, tribute, extortion) are the powers' own collectors, which stay in rules/base_raids.json `vanilla_pay`; Diplo answers only when the player asks and reads vanilla relations, it writes no second model.
- The pact (stream-base-raids.md) is the other paid peace; both end in `KC.PAY.credit`, one shared pause per faction, so they do not stack.
