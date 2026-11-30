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
last_verified: 2026-11-29
---
# Cut

## Purpose
- The player's verb: "Amputate <limb>" for a chosen limb on a downed person, own, allied or foreign (playtest word 29.11; the menu entries are
  KMM_Native, see native.md); the same rules and the same amputate call as the NPC cuts.
- NPCs cut organs and limbs from beaten NPCs for a concrete reason (ADR 0013 stage 5, playtest word 28.11).
- A hunter or slaver squad treats its prize before and while carrying him: a dead one pays half (playtest word).

## How it works
- Scan every 3 s, only squads within `see_r` 6000 of a player character that fought within 90 s. Victim: unconscious NPC person seen
  standing within 120 s, winner from `lastGuyWhoDefeatedMe`, winner's class from `KMM_Self.classify` (template, package), else
  `faction_class` (Cannibals, Fogmen, Fishmen, Cannibal Remnants, Bounty Hunters, Manhunters; Skin Bandits and Cannibal Hunters are not handled).
- Never cut: player character, player faction, `isWithThePlayer`, unique, trader, animal, skeleton race. Never cut by: law (faction list
  or `isLawEnforcement`), unique, trader, animal, the player's side. An unreadable exclusion read excludes.
- harvest: bandit squad with squad money under `poor_money` 1000, bounty at most 4000, chance 0.25. Money is the squad purse plus Pocket Change cats carried by up to 12 members
  (`cats_items`: Cats value 1, String of Cats value 25, read through Inventory:getAllItems, stringID, quantity); a bandit rich in cats is not poor (counter `rich_cats` in the stats). The cutter gets the engine order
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

## Player verb
- Menu click (plugin) -> queue -> `player_step` in every scan (every 3 s, so up to 3 s to the first reaction). Body and orderer are found
  by position (`player_body_tol` 6 for the body among the player's characters and the snapshot rows; `player_orderer_tol` 250 for
  the selected character among the player's own, conscious, not the body). Unfound: `player cut N: body not found` or `orderer not found`.
- Refusals (debug.log `player cut refused: ...`, the orderer says a short line where one fits): dismemberment option 0 or
  unreadable, not downed (up, dead, animal, robot: skeletons keep Salvage Parts), the chosen limb is not original (state 0 only),
  no medic kit on the orderer (`player_need_kit`), blood under `blood_min` or dying or unreadable.
- Far orderer: a move order to the body (`cut_walk_order`), at most `player_walk_s` 60 s, the cut at `cut_r` 80; the checks run again
  on arrival. No day cap, no cooldown, no once-per-victim rule: those belong to the NPC cuts. A stump is not bandaged by the module.
- Own and allied characters are valid targets: the NPC rule "never cut the player's side" stays for NPC cutters only.
- The option is published to the plugin (`KMM_Native.limb_menu`) at the first scan and every `player_opt_s` 20 s; no plugin or an
  older DLL: no entries, nothing else changes. Switches: `player_cut`, `player_need_kit`; runtime_off `cut` also removes the verb.

## State and switches
- Saved with the conductor state: `ext.cut` (day, n, sq, done). Everything else is session memory (hands and strings), dropped on a new
  world or load-gate epoch.
- Switch: runtime_off `cut`; `harvest`, `maim`, `feast`, `treat`, `say` in params.cut.

## Known defects and their root cause
- Not tried in game: `amputate`, the kill order and the first aid order from an NPC, and the reads below. Each runs under
  `KMM_Gov.probe_call` (state/probe_cut_*).
- Player verb unproven in game: the menu entries (four extra rows in the context menu), the queue to Lua, finding both characters
  by position (a body carried or moved between the click and the scan is not found), `amputate` on an own downed character.
- A stump bleeds until bandaged. If the first aid order does nothing, a cut victim can die; only the blood floor limits it.
- A pcall does not catch a crash or a hang inside an order's later execution; the probe lock covers the call itself only.
- A save made while a kill order is under way keeps the order; after loading, the victim may die and no organ is given.

## Signs in save/log
- Player verb: `player cut N: <name> walks D to <name> for the <limb>` (orderer far), `amputate ok: player verb, <name> took the <limb> of
  <name> (<fid>), blood a -> b, limb state 1` (`unconfirmed` = the call returned, the limb is no stump), `player cut refused: ...`,
  `player cut N: body not found`. Save: a player character with the limb marked missing.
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
- The player's organ cutting is the HarvestOrgans entry (own characters included, kept by the playtest word); the player's limb cutting is
  the KMM_Native entries served by this module. NPC cuts never touch the player's side.
- KMM_Self observes routs and their fates; it gives no order to the beaten.
