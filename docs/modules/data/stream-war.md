# Stream war (tools/streams/war.py, rules/war.json)

## Purpose
The great powers have no plain war campaign in the data, so the director of KMM_Meitou cannot send them against each other's towns. This
step writes one campaign per landed faction that lacks a usable one. Pillar P1 (the world lives without the player).

## How it works
- Condition (conductor_world.json and the merged data): the faction holds `min_settlements` (2) or more settlements (town types outpost, town,
  village, military), has patrol templates of `min_men` (3) or more men, at least one other landed faction at relation `hostile_rel`
  (-30, the engine's hostile threshold) or lower, and no usable assault. Usable: listed by the faction or handed to it by a faction override;
  hostile, not aimed at characters, no world state (ancestors included), no dialog announcement (an unloaded platoon never says it, the
  campaign would wait forever and block the faction's war manager) and no target population min (it needs living player characters).
  So the Holy Nation's recruit campaign does not count.
- Record "KMM war: <faction>" (FACTION_CAMPAIGN, fixed sids 831000-831099): hostile, key AssaultTown, chance per day 0, not territorial, not
  aimed at characters, no world state, no announcement, no faction override, no ancestor; listed by no faction, so the engine never starts it
  and never at the player; only the director asks for it by id. The phase packages (pt1 leader and others, pt2 leader, retreat, victory) are
  copied from the vanilla assault `template` (59669-Dialogue.mod "BASE normal assault": assemble, assault the town, retreat and refresh); it
  has a pt2 package, so phase 1 starts on arrival.
- `num forces` = the faction's strength (men, conductor.json) x `force_share` (a third), between 15 and 60. `squads to use` = the faction's own
  patrols of 3 or more men (rules of meitou/KMM_Meitou/Core/FactionTemplates.cs: its own lists, those of the towns it owns, templates naming it;
  no building, not unique, not a trader; `roaming military`, or sent out by a BIOME_GROUP's `homeless spawns` or a TOWN's `roaming squads`), weight
  `squad_weight` each. On the merged data of 18.12: 15 campaigns.
- Output build/KMM_Conductor/war.json (faction -> sid, name, forces, squads); tools/conductor/gen_campaigns.py merges it into campaigns.json
  under the faction's `assault` list, where the director reads it.

## State and switches
`enabled` in rules/war.json. Test: tools/test/test_war.py.

## Known defects
Two landed factions with a war to fight have no patrol of 3 men in the data (`war_no_templates`).

## Signs
Report `war_campaigns`, `war_no_templates`; in a headless run the director log shows a war asked by id and `KMM war: ...` in the town log.
