---
date: 2026-11-24
status: accepted (playtest 24.11: "in towns at least a bit safer than in the wastes")
supersedes: "survivors in bars wrecking a town is interesting, keep it" (19.11); pa_zone.py header "third-party RELIC on vanilla barmen is accepted"
---
# 0004. The town is a shelter under pressure; gear lives by place and role

## Context
Playtest 24.11: the player plays from a base, which starts as a house bought in a faction town. Outside the walls the
world already feels deadly (hunger, hunters, beasts, wars). Inside towns it should feel safer: fewer brawls, slightly
stronger guards, no overpowered visitors fighting the guards, no relic gear on squads sitting in bars. Strong gear must
have a reason to be where it is: power armour on Drifters makes sense only far from towns, at rare stations and in
dangerous zones. Pressure on NPC towns comes from outside the walls; fights inside only after a breakthrough.

Code check 24.11 (T-006, T-007 context): Traces war columns and Siege squads walk to the town centre; the Outlaws racket
package 5504 carries "attack enemies and neutrals" into towns; 388 of 1027 bar characters are shared with guards,
residents and campaigns; relic armour on bar characters holds 201 of 720 worn refs counted by gear_guard.

## Decision
- New pillar P5 in docs/concept.md: the town is a shelter under pressure. Inside: order; at the walls: pressure.
- New concept rule: gear by place and role. Every strong item has a lore reason for its carrier and place; the stronger
  the item, the farther from towns or the higher in rank its carrier (elite, unique, remote zones).
- Bars and town staff (barmen, surgeons) carry no RELIC, no T5 (arms scale), no power armour. The removed relics move to
  lore-fitting carriers in remote zones; they do not leave the world.
- Hostile squads ordered by our modules stop outside the walls (gate point from the engine, else the town radius) and
  patrol there; they enter only by vanilla fighting (breakthrough).
- One tier scale for rules and checks: the arms scale (tools/arms_audit.py).

## Consequences
T-006 (gear by place and role) and T-007 (quiet towns). The build fails on relic gear in bars, on a foreign visitor
stronger than the town's guards, and on faction gear shares outside their profile corridor.
