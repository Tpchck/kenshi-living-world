# The player's warband as an actor of the world model (concept, 02.12)

Lead's design review of 02.12: one view over the vanilla breaks of docs/vanilla/gameplay-pipeline.md (section "Where the
chain breaks") and the pillars of docs/concept.md.

## Problem
- Vanilla breaks 2 and 4: a strong squad outgrows nearly every foe, and reputation as a strong squad draws no response;
  world reactions hang on named leaders and bounties.
- In the build the world answers the player's crimes (bounty, witnesses, Deeds, hunters, assassins on bounty 20000+),
  the player's base (base_raids ladder, pacts, tribute) and the player's roads (Traces road memory). It does not answer
  the player's strength. The Conductor models every faction by wealth, strength, territory and ambition
  (docs/modules/runtime/conductor.md:27), but the player's squad is not one of its actors. The concept's first line
  ("the player is one squad among many") holds for the map, not for the model.
- Pillar P4 ("growth through rivals") then depends on Nemesis alone.

## Design
1. The player's warband becomes a read-only actor of the Conductor model, measured from the engine and never set:
   - strength: squad size, mean combat skill, gear tier on the arms scale (the readers of tools/session_report.py R16
     and the gear map show the measure; the runtime reads the same through the existing player list read);
   - wealth: the player's money;
   - notoriety: the Deeds window (kills of leaders, wins, captures, seen crimes) with a slow decay.
2. Factions decide about it with the logic they already use for each other, through existing levers only:
   - rivalry: gangs and warbands near the player's region pick the player as a target, the same way they pick another
     faction (Traces hunters or assassins, Outlaws racket);
   - fear and pact: strong player, weak neighbour: a pact or tribute offer flows the other way (the base_raids ladder
     with the roles swapped);
   - hire: orders and merchants offer contracts to a strong neutral squad (recruits mercenary contracts);
   - rivals grow with it: the Nemesis rank and the Elite picks read the actor's strength band, so the foe keeps pace.
3. The answer scales with strength and notoriety, not with bounty alone. A strong lawful squad still draws rivals and
   offers. Every growth path makes the player matter to someone, and dangerous to someone else.

## Gate (docs/decisions/0011)
1. Described: the vanilla breaks 2 and 4 are player reports in docs/vanilla/gameplay-pipeline.md.
2. Placed: P4, with P1 (the world decides about the player as about anyone).
3. Not already there: vanilla has no faction answer to squad strength. Nemesis grows rivals from defeats only.
4. Not refused: no ADR refuses it.
5. Whose side: NPC and world behaviour only. Nothing changes how the squad fights, heals or wears gear.
6–7. Data and runtime on proven levers (the Conductor model, Traces requests, the base_raids ladder, recruits contracts).
   No plugin.

## Open before code
- Which Conductor decisions take a faction actor as input, and how to add the player as a model-only actor without
  making the engine treat it as a faction (it has none to set).
- The strength bands and the decay of notoriety. Signs: log lines `actor player: strength S band B notoriety N` once
  per game day, and the first decision aimed at the actor.
