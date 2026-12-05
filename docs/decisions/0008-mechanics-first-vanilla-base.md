---
status: accepted (playtest word 27.11)
---
# 0008. Mechanics and NPC behaviour first, on the vanilla base

## Context
Playtest 27.11: news, voices, dialogue, texts and looks are a small part of the game (about 5 %), and the work had focused
on them while mechanics stayed untouched. What matters: NPCs that act with sense, depth through their behaviour and their
interaction with the player, survival and growth worth playing, all in line with vanilla Kenshi because it is stable.
Reads of 27.11: many "brains" of the build's mods survive the merge but are given to no squad; the strongest distortions of
combat and behaviour come from the build, not from vanilla.

## Decision
1. Order of work: first return vanilla mechanics where the build distorts them, then give existing behaviour to squads
   through data, then own runtime only on levers proven in game, the native plugin last. No own logic on top of the
   player's orders to his squad.
2. A change is ranked by its effect on behaviour and mechanics. News and text work happens only as a bug fix.
3. Vanilla combat: vanilla toughness damage resistance, carried body weight, medkit use of a
   novice and medic training rate, vanilla chance to be hit per body part. Harsh wounds (bleeding, clotting) stay. This
   replaces the earlier "do not touch Combat Tweaks" where it breaks vanilla survival; the mod itself is not changed.
4. Astartes races keep their identity but feel wounds: about two human blood norms and healing x1.5. Warhammer races,
   items and presence stay: the player's taste.
5. Not built: surrender, mercy and the consequences of a finishing blow (the engine has no such calls or events).

Amendment (playtest word 27.11, same day): the attacker slot count stays at 5 and is the player's own setting (data and
the plugin settings file are not touched). Settings the player tunes in the game, and changes that move how combat feels
for the player's squad, are not changed without asking. Direction from the same day: a crueler, grimdark world, built
through consequences and NPC behaviour.

Amendment 2 (playtest word 27.11, evening): decision 3 and 4 are withdrawn. The aim is not a return to vanilla balance but
an own system of the build, designed as one whole (wounds, medicine, hunger, defeat and captivity, gear, growth, money,
recruitment, races). The vanilla combat returns are not installed. Astartes are not weakened: the Elite race gets 1.5x
health on every body part. The character creator offers only fitting races.

## Order and safety
Data returns to vanilla and given behaviour install after a review and a green verify_all, in separate installs (combat
first, behaviour second) so their signs can be told apart. New runtime behaviour waits for a save from the current build.
