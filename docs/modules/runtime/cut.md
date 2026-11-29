---
name: Cut
kind: runtime
pillar: P2
status: written (ADR 0013 stage 5)
switch: "rules/features.json runtime_off \"cut\"; rules/conductor_params.json params.cut (over M.DEF of the module)"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Cut.lua"
  - "build/KMM_Conductor/_dev/test_cut.py"

depends_on: ["KMM_Gov", "KMM_Conductor", "KMM_Self"]
last_verified: 2026-11-28
---
# Cut

## Purpose
- NPCs cut organs and limbs from beaten NPCs for a concrete reason (ADR 0013 stage 5, playtest word 28.11).
- A hunter or slaver squad treats its prize before and while carrying him: a dead one pays half (playtest word).

## How it works
- Scan every 3 s, only squads within `see_r` 6000 of a player character that fought within 90 s. Victim: unconscious NPC person seen
  standing within 120 s, winner from `lastGuyWhoDefeatedMe`, winner's class from `KMM_Self.classify` (template, package), else
  `faction_class` (Cannibals, Fogmen, Fishmen, Cannibal Remnants, Bounty Hunters, Manhunters; Skin Bandits and Cannibal Hunters are not handled).
- Never cut: player character, player faction, `isWithThePlayer`, unique, trader, animal, skeleton race. Never cut by: law (faction list
  or `isLawEnforcement`), unique, trader, animal, the player's side. An unreadable exclusion read excludes.
- harvest: bandit squad with squad money under `poor_money` 1000, bounty at most 4000, chance 0.25. The cutter gets the engine order
  KILL_CAGE_OCCUPANT (134); on death with the cutter within 200 one organ (HarvestOrgans item) goes into his bag. The victim waking, a
  60 s timeout or a downed cutter cancels it with a move order; two orders without effect stop harvest for the session.
- maim: hunter or slaver, bounty from `maim_min_bounty` 10000, victim's overall skill at least 20 above the winner's, chance 0.5: one
  leg, with `arm_share` 0.15 the right arm. A squad member must carry a medic kit.
- feast: a squad with a member of an eating race (Cannibal and Cannibal Skav, the Deadhive races of the Fogmen, the Fishman races), that member cuts;
  chance 0.2, any one limb; no kit asked, no treatment. Skeletons never cut (Skin Bandits carry captives to their own machine in vanilla).
- Amputation only when: the game option `limbLossFrequency` is not 0, all four limbs original, blood at least 0.8 of full, not dying.
- Treatment: hunter or slaver prize with bounty from 1000, or a limb they cut: a squadmate with a kit and free hands gets
  FIRST_AID_ORDER (25) on him while he bleeds, at most 4 orders, 20 s apart.
- The cutter walks first (move order) when he is between `cut_r` 80 and `walk_r` 600; he says one line.
- Caps: one roll per defeat, once per victim (saved `ext.cut.done` and the whole-limbs rule), squad cooldown 24 game hours, 3 per game day.

## State and switches
- Saved with the conductor state: `ext.cut` (day, n, sq, done). Everything else is session memory (hands and strings), dropped on a new
  world or load-gate epoch.
- Switch: runtime_off `cut`; `harvest`, `maim`, `feast`, `treat`, `say` in params.cut.

## Known defects and their root cause
- Not tried in game: `amputate`, the kill order and the first aid order from an NPC, and the reads below. Each runs under
  `KMM_Gov.probe_call` (state/probe_cut_*).
- A stump bleeds until bandaged. If the first aid order does nothing, a cut victim can die; only the blood floor limits it.
- A pcall does not catch a crash or a hang inside an order's later execution; the probe lock covers the call itself only.
- A save made while a kill order is under way keeps the order; after loading, the victim may die and no organ is given.

## Signs in save/log
- debug.log `[KMM_Cut] loaded: ...`; `probe <key>: ok` or `FAILED (...)` (cut_victim, cut_cutter, cut_state, cut_bounty, cut_skill,
  cut_money, cut_option, cut_limbs, cut_medical, cut_medkit, cut_carry, cut_say, cut_walk_order, cut_move_order, cut_amputate,
  cut_aid_order, cut_kill_order, cut_organ).
- `amputate ok: ... limb state 1` (`unconfirmed` = the call returned, the limb is not a stump).
- `harvest order:` then `harvest ok:` (death and organ) or `harvest no effect:` / `harvest cancelled:`.
- `treat order N:`, `treat check: bleed a -> b`, then `treat ok:` or `treat no effect:`.
- `skip: <reason> (<name>) xN` at the 1st, 10th and 100th of a reason: why nothing is cut.
- Save: NPCs near law posts or in the wild with a missing leg or arm; organ items in bandit inventories.
- The held state comes from `KMM_Gov.captive` (probe `captive`, no `probe captive: ok` line of Cut's own; `cut_state` now only reads
  "unconscious"). An unread carried or caged flag counts as unreadable: nobody is cut on it.

## Duplicates
- The player's own harvest is the HarvestOrgans and KMM_Native menu entries; this module never touches the player's side.
- KMM_Self observes routs and their fates; it gives no order to the beaten.
