---
name: stream-living
kind: data
pillar: P3
status: on
switch: "rules/living.json: medicine, rumors, aftermath, bars, law, road_hunters, street, prices, slavery, frontline, bridge (enabled flags)"
files:
  - "tools/streams/living.py"
  - "tools/streams/street.py"
  - "tools/streams/frontline.py"
  - "rules/living.json"
  - "build/KMM_Native/scripts/kmm_bridge_data.lua (generated)"

depends_on: ["stream synergy", "rules/synergy_sids.json"]
last_verified: 2026-11-23
---
# Stream living

Part of the fix stream, right after synergy. Each row has its own switch and counters `liv_<row>_*`. Nothing in the save, nothing spawns from Lua.

## Purpose
- Vanilla mechanics made deeper by data only: the world helps strangers, talks about real events, changes after a boss dies, searches for contraband, prices
  by region, abolitionists react.

## How it works
- Wave A: `medicine` (FACTION `heals strangers` for listed factions, lines `EV_HEALING_OTHER_START` / `_FINISHED`); `rumors` (shopkeepers and barmen talk
  about a dead revenge boss or "Player is enemy of ...");
  `aftermath` (marauders and drifters spawn in biomes where the boss's faction roams, gated by his state; 278 of 754 vanilla spawns are gated this way);
  `bars` (gang survivors by tier T1-T4,
  up to 4 squads in TOWN bar squads of the 3 nearest towns; recruit 8-5 %, seasoned 5 %, veterans 3-2 %, returners 3 % only T4; may ask to join via
  `EV_GET_UP_PEACE`, `DC_IS_RECRUITABLE`,
  `DA_JOIN_SQUAD_WITH_EDIT`).
- Wave B: `law` (patrols search for contraband by `DC_HAS_ILLEGAL_ITEM`; bounty hunters roam big factions' biomes), `prices` (ITEMS_CULTURE trade prices by
  production), `slavery`
  (territorial Anti-Slavers assault on the ally of Slave Traders). The row `raids` (bigger raid copies for big bases) was removed on the playtest word
  28.11 (docs/decisions/0012); its sid registry keys stay so the numbers are not reused.
- `road_hunters` (docs/decisions/0013, stage 1): the road bounty hunter squads 5337 and 95749 get own copies of their road packages (patrol and town-to-town signals only) with the law add-on goals
  (no hunt task 12587: the line alone decides, as vanilla law road patrols; 1531905 urgent cage, 2791 bed at a weight under the cage, 3391 set down, 1360 medic) and an own leader dialogue package: event bounty spotted, any target type, arrest
  action; bounty below 4000 for 10 % of leaders, 4000-25000 45 %, above 25000 85 % (permanent chance); no added endless chase; not in non-player towns, not while hired; one week between uses (repetition limit 4 = DR_LONG_1WEEK); the vanilla lines 18435 / 18322 on the shared package 10183 still run their endless chase on adventurer targets; fixed sids from 793000; allies, slaves, prisoners and the downed are skipped. Records of the same
  templates in bar lists change with them. Not seen in game: the arrest action without the hunt task, the line between NPCs, where the carrier walks, what a carrier
  does when no cage is found, an arrest and set-down loop (3391 puts a woken captive down; no condition tells a carried target apart), whether the
  captive is bandaged (data cannot order it; task types 170 and 25 have no record in the game). Runtime lever if not: a first aid order (25) to the carrier with
  the captive as subject, unproven (docs/engine/npc-control.md). Sign: a carried or caged bountied character with bandaged wounds in a save. Signs: a
  bountied character carried or caged far from towns in a save; a hunter squad holding a "KMM road hunters" package.
- `street` (ADR 0013 stage 7, playtest word 28.11; tools/streams/street.py): rare random checks by the four law patrol packages inside
  non-player towns, fixed sids 795000-795999 of KMM_Fix.mod. Face check by `DC_BOUNTY_AMOUNT_ACTUAL` tiers (500-4000 chance 10,
  4000-25000 chance 35, above 25000 chance 85: arrest, crime alarm), the vanilla gate search tree for the player target (the
  innocent searched too, contraband by the engine's per-item check), NPC targets get the face check and a flavour line only.
  Dialogue chance 5 (NPC 3), repeat one week, one at a time. The `law` carriers dialogues now fire on roads only
  (`law.roads_only`). Counters `liv_street_dialogues`, `liv_street_records`, `liv_street_missing`; test tools/test/test_street.py.
- `frontline` (playtest word 29.11; tools/streams/frontline.py, data only, fixed sids 797000-797999 of KMM_Fix.mod): state-gated biome spawns.
  `antislaver`: 6 Anti-Slaver patrol copies where a master's slave caravan walks, while Tinfist and that master live. `wars`: 4 war bands (Holy
  Nation and Shek in Okran's Gulf and the Border Zone, Holy Nation and United Cities in Skimsands) while both leaders live. `fall`: 5 freed-slave
  squads after a slave master falls, a starving column in the Great Desert after Longen, 3 wild packs of local species on Holy land after the Holy
  Lord. `inquisitors`: 5 more biome entries for the two roaming inquisitor templates under their own states (the player meets them in those biomes
  too, as anyone). Caps per group and in total (`total_cap`); counters `liv_frontline_<group>_*`; test tools/test/test_frontline.py. Passive signs,
  new game: an anti-slaver platoon and a caravan in one zone; both war bands' templates in one biome, wounded of one with the other as last
  defeater; after a leader's state turns, the gated platoons in a save; inquisitor platoons in the Bast or Arm of Okran.
- `bridge`: reserved WORLD_EVENT_STATE records answered by runtime Bridge; writes kmm_bridge_data.lua.

## State and switches
- One enabled flag per row (`road_hunters`, `street` have their own). Records keep sids (registry key prefix `liv:`); survivors records 710803-710818 rewritten in place.

## Known defects and their root cause
- Terminator armour among returners reached other factions' bars (19.11): guard_bars in verify_all fails the build on RELIC, power armour or a forbidden race
  in a KMM squad of another faction's bar (996e688). Since T-006 step 3 the gear of bar squads is checked by the gear map
  (tools/gear_map.py place caps); guard_bars keeps the race and returner checks.
- `heals strangers` effect is unconfirmed in game (ARCH.md "?").

## Signs in save/log
- A patrol leader checking a passer-by in a town (chance 5 percent, one week repeat), arrest of a bountied target after an "I know that face" line (agrees with bounty entries in the save); survivor squads in bars after a boss dies; a stranger healed by a faction member (deeds.log FIRST_AID between factions); a hostile reaction line.

## Duplicates
- Runtime Rumors (planned) and Bridge overlap rows `rumors` and `bridge`: data states are the owner, runtime only answers reserved states.
