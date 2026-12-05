> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Natural hides (CB12)

Status: concept, audit only. No code. A lore check comes first; the code follows what it supports.

## What the data says
- RACE ref `natural armour` (worn on top of everything) is held by 5 merged races, all from mods, none vanilla:
  Ironsides, Ironsides_broken, Old Knights Kenji, Old Knights Zagan (ARMOUR "Ironsides Armour") and Mech Leviathan
  ("Natural Mech Head" + "Natural Mech Body"). No vanilla race has one: vanilla beasts are tough only through
  `combat anatomy` part health (Skimmer 186 average per part, Spider 114, Crab and Bonedog 100, Beak Thing 87, goat 71) and
  take pierce in full (docs/vanilla/ref/places-creatures.md, natural weapons). So "compare with vanilla races" has no
  vanilla row; the comparison below is with the vanilla ARMOUR gear.
- Gear for scale (merged data, vanilla records): Crab Armour cut 0.1, blunt 0.1, pierce x1.2, chest and stomach 100,
  arms 90; Mercenary Plate blunt 0.1, arms 90, stomach 70; Samurai Armour blunt 0.05, arms and stomach 85; Tin Can head,
  cut 0.1, pierce x2.0. Hardness 20, material type 3 on all.
- The mod hides: Ironsides Armour cut 0.5, blunt 1.0, pierce x1.0, head and chest 100, limbs and stomach 5 (a heavy hide,
  five times the gear scale); the Mech Leviathan pieces carry coverage only (head 100, chest 100, arms and stomach 75) and
  no bonus. Each mod hide is its own ARMOUR record; the engine's treatment of `natural armour` as armour in a fight is
  unproven (needs a probe, see below).

## Who the sources call armoured
Race descriptions are empty for creatures, so the source is the `death items` of the animal templates in the game (what the
corpse gives) and the race names. Races that drop a shell, chitin or plate item and have no natural armour:
- shell (Crab Shell Shard): 15 races, 40 templates; vanilla: Crab. Mod crabs: Crab v1-4, Azure Warrior, Dwarf, Fiddler,
  Giant Friendly, Moss, Mud, Pit, Seaweed and others.
- chitin (Skimmer Chitin; Fishmen drop chitin too, but they are characters): 7 races, 18 templates; vanilla: Skimmer.
- plates (Iron Plates, Armour Plating, Copper Alloy Plates, Steel Bars): 39 races, 65 templates; vanilla: Robot Guard
  Spider, Robot Spider Worker, Crimper, Big-Bones. Mod: Iron Hound, Iron Roach, Iron Skimmer, Iron Wasp and Hornet (and
  hives), Power Spider, Blood Carrier Spider, Wheel Spider, robot spider variants.
- Not armoured by this evidence: Bones and Raw Bone Marrow drop from every meat animal (goat, bull, raptor, gorillo,
  Bonedog), so "bone" in a name (Bonedog, Bone Fiend) is a name only. The Swamp Turtle and Beak Turtle drop only bones:
  the shell is a name, not data. Left out unless the lore check says otherwise.

## Proposal (values pending the lore check)
One ARMOUR record per tier, sids 826500+ in KMM_Fix, linked by `natural armour` from the races above (one writer, fix
stream races chain); modded hides already present are not touched.
- shell (crab family): coverage as Crab Armour (chest and stomach 100, arms 90, head 100), cut 0.1, blunt 0.1, pierce x1.2.
- chitin (skimmers): lighter, coverage chest 100, stomach and arms 70, cut 0.05, blunt 0.05, pierce x1.0.
- plated robots: coverage as Mercenary Plate (chest 100, arms 90, stomach 70, head 100), cut 0.1, blunt 0.1, pierce x1.5;
  Iron-named races only where the death items name plates or bars.
All below the Ironsides hide, which stays the top.

## Risk and sign
- Moves how fights with beasts feel for the player (docs/ideas/combat-body.md item 12): the owner's word is that creature
  behaviour is ours; the player's gear is untouched.
- Unproven: whether combat reads a race `natural armour` as armour, and how part coverage applies to an animal body.
  Needs a probe: kmod on the built layer, then a fight log line. Fights are not readable passively.
- Sign: kmod shows the ref on the listed races; later a beast dying slower to blades (not readable passively).

## Lore check 01.12: not built
Not built. The check found no support in the data:
- Crab Armour is scrap metal, not shell.
- Chitin is a craft item of a mod.
- The plates group mixes humanoids, cyborgs and small salvage machines.
- The tough beasts (Big-Bones, Dreadnought Strider, Skimmers) are already tough through vanilla part health, so a hide would double it.
Vanilla part health covers armoured beasts, so the row is closed (rule 3: no second copy of a vanilla mechanic).
