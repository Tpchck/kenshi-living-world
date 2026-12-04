---
name: stream-behavior
kind: data
pillar: P2
status: on
switch: "rules/streams/behavior.json (world_relations.one_world.enabled, tiers, default_tier, world_relations, shelter.enabled, robbery.enabled, robbery.looters.enabled); rules/world_seed.json"
files:
  - "tools/streams/behavior.py"
  - "tools/streams/robbery.py"
  - "tools/test/test_robbery.py"
  - "rules/streams/behavior.json"
  - "rules/world_seed.json"
  - "build/KMM_Behavior/KMM_Behavior.mod"
  - "build/KMM_Conductor/flee.json"

depends_on: ["stream core"]
last_verified: 2026-11-23
---
# Stream behavior

## Purpose
- Weak bandits flee from strong squads and do not fight to the last man; fanatics fight on. The roads stop being a slaughter of passers-by.
- Each new game starts with slightly different faction relations inside the lore.
- T-003 (P1, the hunted world): a roaming non-hostile squad that lost men goes to shelter (home, medic, leader, then a bar).

## How it works
- `hold_road` (T-003 review 2 R7): own AI_PACKAGE `2-KMM_Behavior.mod` "KMM hold the road" = copy of the vanilla "Patrol map (short range)
  LOOTING" with the leader goal Patrol replaced by the vanilla task Hold position, signal 0, off-screen NONE. KMM_Predators gives it to an
  ambush squad (replaceAIPackage) and gives the spawn package back; the sid is fixed in the rules and checked by the build.
- FACTION `run away ratio of squad size` and `run away ratio relative to enemy` raised per tier: poor 0.6 / 1.5, gang 0.4 / 1.0, fanatic unchanged; 41 bandit
  factions
  (OT_BANDIT, real). Raise only. Name in rules that is not a weak faction is an error.
- Tier `professional` (`any_type`: any fundamental type) 0.4 / 0.6, the vanilla values of United Cities: Mercenary Guild, Bounty Hunters,
  Manhunters, Slave Traders, Iron Company (picked by their squad names). They break on losses; fanatics still never flee.
- Tier `beast` (`not_real`: animal factions by name, 18 predator packs: dogs, jackals, hounds, hyaenidae, wolves) 0.7 / 1.2: they break early; the values are a design choice, not read from data. Raise only (Bone Wolves 0.3 and Mountain Dogs 0.5 go up). Fanatic is `any_type` and also names The Holy Nation and Shek Kingdom (already 0 / 0 or 0.3 in data; listed so flee.json says `never`). Skin Bandits stay in gang (docs/vanilla/world-and-economy.md: raiders rout below 20%).
- Writes flee.json for KMM_Self.
- World seed (rules/world_seed.json): starting relations jitter inside the lore: |relation| >= `lock_abs` untouched, the rest +-`jitter` for a share of pairs,
  sign never changes.
- Shelter (T-003): own AI_PACKAGE `KMM Retreat and refresh` (1-KMM_Behavior.mod), a copy of vanilla RETREAT_AND_REFRESH (signal 5
  SIG_SQUAD_NOT_INTACT, no squad used it); review 3: no `Leads to` (S2), leader goal 14547 "travel to target town slow" (0, 24, 0) right after
  Go Home Town 1617 (B1), so a homeless squad walks to the town KMM_Self writes and the package ends by itself. The template sids go to
  build/KMM_Conductor/flee.json `shelter` (KMM_Self shelters only them). Given to 110 spawned squads (homeless spawns, town roaming
  squads) of factions with default relation >= 0 whose packages wander town to town (16) or hang out at bars (17): caravans, drifters, nomads,
  bounty hunters. Slavers (signals 10/11/24/28) are skipped (13). Priority = the squad's top package + 1; refs only added. 104 of them have no
  home town (homeless spawns): their target town comes from KMM_Self after runAway.

- `brains` (rules behavior.json, `brains.enabled` true since 01.12 with all eight items on: map audit found the master off since 28.11, so none reached the game; each item has its own `enabled`; none duplicates vanilla: vanilla guards have only JOB_MEDIC and FIND_AND_RESCUE_LEADER (leader only), no gate-open, skeleton-repair or assault-witness task, and the formation field is set by data only here; counters `brains_squads:<item>`, `brains_goals:<item>`): existing
  tasks and dialogs go to existing records. `guard_help`, `gate_open`, `downed_pickup`, `skeleton_repair`: SCAR and repair
  tasks to guard, patrol, caravan and trader AI packages, non-urgent, player-faction packages untouched. `civil_witness`:
  peaceful characters without a reaction to a witnessed assault (event 41) get own DIALOGUE_PACKAGE "KMM civilian witness"
  (61 listed, dialog 12566: crime alarm and run) or "KMM shopkeeper witness" (6 listed, dialog 18628: crime alarm only),
  both inheriting "npc basic human"; squads with a dialog override are out of reach of a character ref. `formation`: seven
  law, mercenary and slaver factions get squad formation 2 (military). `retreat_pickup`: the shelter package also gets
  SCAR "Find and help" in its squad goals, still without `Leads to`.
  `blood_hunt` (eighth item): vanilla HUNTING_BLOODSMELL ("Smell Hunter", weight 4, hours 0-23, leader goals, as the vanilla
  Blood Hunter packages) goes to three wild animal packages that lacked it: "animal patrol aggressive" (beak things, landbats;
  its smell-0 robots and spiders never trigger, the task is gated by each animal's `smell blood`) and the two nests that
  already eat corpses ("Creature nest agressive diurnal / nocturnal -eat corpses"). Chosen by the merged data: pure animal squads
  (no human members), animals with a smell blood threshold. Left out: nests with scared pups, the "no smell" wolf patrol
  (named so by its author), grazers, farm and house dogs, packages with human members, player squads. A grant may carry its
  own `value` [start, end, weight]. Real data: 3 packages, 108 squads (`brains_packages:blood_hunt`, `brains_squads:blood_hunt`).
  Passive sign in a save: those packages' leader goals hold the Smell Hunter task; no new records, no Lua. The witness packages are the only new records (sids
  after shelter and hold_road); once installed, switching them off needs a sid lock acceptance.

## Robbery (ADR 0013 stage 3, playtest word 28.11)
- Own DIALOGUE `791000-KMM_Behavior.mod` "KMM robbery: cats" (fixed sids 791000-791999, tools/streams/robbery.py; the sequential sids do not move).
  Player only, knocked out, in talking range, more than 50 cats. 56 fine tiers 50 .. 5,100,000 (each at most 1.25 of the one before); a reply passes
  only for its own money band, so less than a quarter of the wallet stays (up to a wallet of about 6.3 million); the same sum goes to the robber as
  money items. No reductions by squad size or town level. Chance permanent 80 / temporary 80, repetition limit 2 (6 hours), one speaker at a time,
  score bonus 100.
- Takes the place of the "Money theft" line (its package ref removed, its records untouched) in 10 of its 12 packages; also added to Shrieking
  bandits, Gorillo Bandit, NPC dk base - 1, Reaver, Skeleton bandit - BASE. `Npc CIVILIAN Basic 1` and `Npc TOUGH Shopguard Basic 1` keep the
  third-party line with its own tiers. The Shek warrior and basic mercenary packages carried that line and carry ours now.
- Looters: road squads of listed bandit factions with "Patrol map (short range)" and no loot task get "Patrol map (short range) LOOTING"
  (16 templates in the 28.11 build; tournament, prisoner and squad2 templates are skipped).
- Not established [?]: what TAKE_MONEY does and when it moves the wallet in game; whether the score bonus makes this line win over the other looting
  dialogues of a package; whether the money items reach the robber; whether the repetition limit is per speaker.
- Signs: after the player's squad is knocked down by bandits, the wallet falls to under a quarter and the robber carries Cats items of that sum in a
  save; report counters `robbery_tiers`, `robbery_packages`, `robbery_mod_line_removed`, `robbery_looting_squads`.

## Relation owners (audit 30.11)
- `third_party` (rules/streams/behavior.json) puts back, in our layer, the relations that Faction Relations - Law and Order (and two other patches)
  pushed away from vanilla: a vanilla pair with a flipped sign, the named `pairs` (Shinobi Thieves with all, Traders Guild / Mercenary Guild / Tech Hunters
  / Machinists with The Holy Nation, United Cities with Skeletons) at |value| >= 60, and `explicit_pairs` (Shek Kingdom with Berserkers). Value = the vanilla
  stance, else the default relation of the first faction (Shinobi Thieves has none: 0, the "underworld" archetype appends nothing).
- Merged world: 175 Law and Order pairs; 69 live ones (the audit counted 70, one is a sentinel value) are also written by our seed and ours wins by load order:
  56 pairs 100 -> 0 (28 of them Shinobi Thieves with 28 factions, both directions), 9 pairs 100 -> -100 (Ancient Ruins with Old Machines, Second Empire,
  Second Empire Exile, Skeleton Legion, in both directions where listed; Rebel Farmers with Holy Nation Outlaws and Shinobi Thieves: default -100 of the
  first faction), 2 pairs 100 -> 50 (Anti-Slavers with Shinobi Thieves: vanilla 50), 2 pairs 0 -> -100 (Shek Kingdom with Berserkers: vanilla -100).
  Each is a documented restore or the matrix; no value contradicts the stream's intent, none changed.
- The other 106 Law and Order pairs stand alone: Law and Order is their only writer, ours does not touch them.
- Sign: the relation panel and the Conductor relation sync read these; relations live in the save, so only a new game gets them.

## State and switches
- Rules only. Relations live in the save, so a changed seed does not reach a running game.

## Known defects and their root cause
- Shelter in game [?]: whether the signal-5 package waits for SIG_SQUAD_NOT_INTACT or overrides the lower package at once (fcs.def: a higher
  package overrides until completed) is not confirmed; a sign in the save answers it (caravans still on roads, shelter squads in bars).
- Vanilla values 0 / 0 for most bandits ("never flee") caused the slaughter on roads; fixed here. Lua Self used a fixed 0.5 over this data: fixed in d6999f6
  (T-001 E).
- No second source of this field remains (the old glue_rules.json is gone).

## Signs in save/log
- debug.log `flee: ... by data 0.40`; kmod.py FACTION values after a new build.
- Shelter: save, NPC squads of the 110 templates in towns after a fight; debug.log `shelter: <squad> -> <town>`, `shelter walk:` (KMM_Self).
- Hold the road (`hold_road`, 2-KMM_Behavior.mod): review 3 S3 unloaded func 2 (PATROL_SHORTRANGE) instead of 0.

- Twins (same name, two factions) must share the fundamental type: a wildlife record named like a people's faction (Gutters, White Wolves) is another
  faction and keeps its own matrix relations; before this the 13 states held 0 toward the Lovely Gutters bandits.

## Duplicates
- Runtime Self executes the data threshold; a faction with no ratio holds (no Lua number). Vanilla retreat packages (`Normal Raid Retreat`, `Leader flees while guards
  fight`) are untouched.

## Town neighbours (T-007 step 5)
- `town_neighbours(M, town, wide)`: owner, traders (residents / default resident with `is trader`); wide also bar squads and roaming squads without the trader filter.
  The relation matrix uses the narrow rule (a wide one would stop roaming raiders from being enemies: the KMM_Fix "X is weak" bridges vanish).
  The wide rule feeds `tools/conductor/gen_conductor.py` (`cohab` list, only pairs with relation >= 0 both ways; `--cohab-only` refreshes just that list in
  rules/conductor_world.json) and the seed jitter: a cohab pair at 0 stays 0, a positive one stays >= 0 (`cohab_keep`; rng draw order unchanged).
- Runtime: KMM_Conductor re-floors cohab pairs once per game day (`cohab floor N pairs` in debug.log; pairs whose engine value is below 0 go back through rs_write).

## F6 one world (04.12)
`world_relations.one_world`: switch `enabled`, `exceptions` (Final Enforcers answered by Second Empire and Skeleton Legion, +100, the mirror of their own list). Culture entries with `group: "one_world"` (rules/culture.json: five Bandit Variety ronin clans, archetype bandit) follow the same switch. Passive sign: build report counters `world:one_world_archetypes`, `world:one_world_pairs`. Beasts and flag factions stay out (matrix skips animals/monsters; no kind in data): docs/ideas/one-world.md sections 4 and 5.
