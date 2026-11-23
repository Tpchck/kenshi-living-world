---
status: accepted v1 (2026-11-23, playtest: "do all six blocks")
changes: only through an ADR in docs/decisions/
---
# Concept: a living Kenshi where the player is one squad among many

Everything the player sees is the real game world: engine state, not a show staged next to the player.

## Pillars
Every runtime module and data stream serves at least one pillar. A part that serves none is revised, not switched off.

| # | Pillar | Means in play | Parts that serve it |
|---|---|---|---|
| P1 | The world lives without the player | factions trade, hunt, take cover and meet each other out of the player's sight | Conductor, Siege, Stock, Traces (persistent squads only), Self (shelter) |
| P2 | Outside the walls is dangerous for everyone | slavers, cannibals, bounty hunters and beasts hunt anyone weak: wounded, alone, loaded | Self, Herds, Predators, hunt data, Outlaws (also P4) |
| P3 | Consequences stay | a dead boss, a capture or a rout changes the region: survivors, marauders, revenge, prices, talk | synergy data, Deeds, Rumors, Fates, Veterans, RelicRace |
| P4 | Growth through rivals | a strong enemy remembers, comes back; the player grows by surviving him | Nemesis, Outlaws, RecruitRace, Elite |

## Rules
1. A module decides with its own logic; the engine executes: vanilla AI packages and goals, campaigns, bounties,
   relations as deltas, biome spawns, dialogue conditions.
2. No spawn that exists only for the player. A squad a module creates is persistent and runs vanilla AI, so it
   lives on out of sight.
3. A module that shows a problem is fixed at its cause. A switch is an emergency stop for one session (crash,
   broken save), with a repair task in docs/state.md.
4. One loop, one owner. Where a module and data run the same loop, the module decides and the data executes.
5. Proof of work is in the save (kmod.py) or a vanilla log, not in our own log line.

## Signs per pillar (read passively from saves and logs after a playtest)
| Pillar | Sign |
|---|---|
| P1 | NPC-vs-NPC fights and captures away from the player; squads sitting in towns, outposts or ruins after a retreat |
| P2 | Hunter squads (slavers, cannibals, bounty hunters) near roads; NPCs captured or carried by them |
| P3 | Region roster changes after a boss dies: survivor squads in bars, marauders, a revenge campaign started |
| P4 | A defeated rival meets the player again; the player's combat skills rise after fights with stronger squads |
