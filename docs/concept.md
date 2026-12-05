---
status: accepted v4 (2026-11-29, rule 7 minimum care); v3 (2026-11-25, tone: docs/decisions/0006); v2 2026-11-24 (P5 and rule 6: docs/decisions/0004); v1 2026-11-23
changes: only through an ADR in docs/decisions/
---
# Concept: a living Kenshi where the player is one squad among many

Everything the player sees is the real game world: engine state, not a show staged next to the player.

Tone (docs/decisions/0006): warbands in one world where post-apocalypse and cyberpunk are woven together; the player's
squad is one warband among many (start: docs/LORE_CASTAWAY.md).

## Pillars
Every runtime module and data stream serves at least one pillar. A part that serves none is revised, not switched off.

| # | Pillar | Means in play | Parts that serve it |
|---|---|---|---|
| P1 | The world lives without the player | factions trade, hunt, take cover and meet each other out of the player's sight | Conductor, Siege, Stock, Traces (persistent squads only), Self (shelter) |
| P2 | Outside the walls is dangerous for everyone | slavers, cannibals, bounty hunters and beasts hunt anyone weak: wounded, alone, loaded | Self, Herds, Predators, hunt data, Outlaws (also P4) |
| P3 | Consequences stay | a dead boss, a capture or a rout changes the region: survivors, marauders, revenge, prices, talk | synergy data, Deeds, Rumors, Fates, Veterans, RelicRace |
| P4 | Growth through rivals | a strong enemy remembers, comes back; the player grows by surviving him | Nemesis, Outlaws, RecruitRace, Elite |
| P5 | The town is a shelter under pressure | inside the walls: order, guards, no overpowered visitors, no relics in bars; at the walls: raids and sieges; inside fights only after a breakthrough | Siege, Traces columns, Outlaws racket, town and atlas data, wardrobe by place |

## Rules
1. A module decides with its own logic; the engine executes: vanilla AI packages and goals, campaigns, bounties,
   relations as deltas, biome spawns, dialogue conditions.
2. No spawn that exists only for the player. A squad a module creates is persistent and runs vanilla AI, so it
   lives on out of sight.
3. A module that shows a problem is fixed at its cause. A switch is an emergency stop for one session (crash,
   broken save), with a repair task in docs/state.md.
4. One loop, one owner. Where a module and data run the same loop, the module decides and the data executes.
5. Proof of work is in the save (kmod.py) or a vanilla log, not in our own log line.
6. Gear by place and role: every strong item has a lore reason for its carrier and place; the stronger the item, the
   farther from towns or the higher in rank its carrier (elite, unique, remote zones). One tier scale: arms.
7. Minimum care (playtest word 29.11: "minimum care in the game is the essence of hardcore and of the world"): the
   build holds no hand. No tutorials, warnings, safety nets, markers, hints about what to do, or rescue for a player
   who walks into trouble; the world does not wait, cushion or explain itself. What happens shows in the world (a
   changed town, a price, a body, a face on a poster); a log line or a chronicle entry reports what happened, never
   what to do. A path is not made safe, and a mistake is not undone for the player.
8. Share of the divine (origin budget; the rule is from 11.11, kept in the build as code): everything outside the
   Kenshi lore (war-themed factions, their loot, relics) is about 2 % of the world. Implemented as a global budget:
   the share of such factions in spawns and of such items in issues and trader stock stays at or below
   `share_max` (0.02) of `rules/budget.json`; the build checks it (`tools/build/budget.py`), the relic and wardrobe
   streams trim to it. Exotic gear goes mostly to its own factions (`own_share_min`). The tech stream
   (`tools/streams/tech.py`) opens the path to relics only through this budget.

## Signs per pillar (read passively from saves and logs after a playtest)
| Pillar | Sign |
|---|---|
| P1 | NPC-vs-NPC fights and captures away from the player; squads sitting in towns, outposts or ruins after a retreat |
| P2 | Hunter squads (slavers, cannibals, bounty hunters) near roads; NPCs captured or carried by them |
| P3 | Region roster changes after a boss dies: survivor squads in bars, marauders, a revenge campaign started |
| P4 | A defeated rival meets the player again; the player's combat skills rise after fights with stronger squads |
| P5 | Bars and town staff carry no RELIC/T5/power armour; hostile columns and besiegers patrol outside the walls; fewer fights inside the walls |
