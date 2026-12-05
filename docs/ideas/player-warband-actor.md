> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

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

## Open before code (answered 02.12)
- Decisions that take a faction actor as input: `KC.choose_action` (raid, trade, alliance targets: power ratio `KC.power`,
  relation, ambition weight `utility.weights`, the shyness of the weak `avoid_ratio`), the alliance and vassal step of
  `KC.act` (power ratio), the bus spread (fear, opportunism by `weak_ratio`) and CORESYNC. All of them already skip
  `f.player` as a target, except an alliance with a friendly player.
- The player is already a model faction: `factions[player_faction]` of conductor.json (`player = true`, static strength
  10). No engine call addresses it as an NPC faction, and this stays so: the actor only mirrors the measured strength into
  `F[player].strength`, so the existing ratios see the real warband, and keeps the rest in `S.actor` (conductor save).
  The rivalry pick is a new read of the same inputs (`KC.ACT.rival`), not a new planner path; its answer is a journal event
  that an existing lever consumes.
- Measure, bands, decay: numbers live in `KC.ACT.DEF` (KMM_Conductor_Runtime.lua; override `params.actor`), described
  in docs/modules/runtime/conductor.md "ACTOR". Strength = members x (0.5 + mean skill / 50) x (1 + 0.25 x gear tier),
  read once a game day from `KMM_Nemesis.worth` (the existing player-squad read, cached). Gear tier = carried item value
  per member against fixed cat thresholds: a scale of this build, not a game value, unproven against real saves.
  Notoriety: Deeds of the player (weight by kind, unseen deeds a quarter), leaders killed or taken by the player, and
  knockouts by a player character from the native trace queue (G3, drained by KMM_Gov); decay per game day.
- Signs: `actor player: strength S band B notoriety N (...)` once per game day; `actor player: first decision rival by
  <fid>` once per save; then `assassin order: <fid> (rival_squad)` in the Traces log.

## Built (02.12)
- Rivalry: a hostile faction near the player, strong enough or wronged, marks the warband (`actor_rival`, journal);
  KMM_Traces turns it into an assassin order `rival_squad` aimed at the player (same sends, cooldowns and caps).
- Rivals grow with it: Nemesis growth pace `grow_days` shortens with the band (KMM_Nemesis `grow_band_*`).

## Next
- Elite picks read the band (chance x band in kmm_elite try_spawn and the wes gate).
- Fear and pact with the roles swapped: the base_raids ladder offers tribute from a weak neighbour (data dialogues).
- Hire: recruits mercenary contracts offered to a strong neutral squad (KMM_RecruitRace and its stream).
- Outlaws racket aimed at a notorious warband.
