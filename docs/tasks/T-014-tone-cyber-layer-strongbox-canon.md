---
id: T-014
status: installed 2026-11-26 12:39 (main 0055824), signs pending (docs/state.md)
block: tone (docs/decisions/0006) and the Castaway start (docs/LORE_CASTAWAY.md)
decision: docs/decisions/0006, 0004, 0005
install: with the current wave, after review
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-014. Tone in the data: cyber layer, the strongbox that draws hunters, one lore canon

## Why
Review remarks 25.11, accepted by the owner:
1. Off-world arrivals are dated "before the First Empire" (the story note, removed 04.12), yet living Astartes and Imperial remnants walk
   the world: the chronology does not hold.
2. Cyberpunk is stated in ADR 0006 but the data holds only robotic limbs and Skeletons: no market of bodies, no cartels.
3. The Castaway strongbox is a curse in the lore and plain money in the game: nothing comes for it.
4. Lore documents (docs/LORE.md 16-17.11, the story note, WH_LAYER.md, LORE_FACTIONS.md) lag behind the build.

## Steps (one commit each; targeted tests; the owner's words are a direction, details by the implementer)
1. Chronology. Falls of off-world shards recur: each story cycle's "Hunt for wreckage" phase is a new fall (the relic
   faction multiplier of that phase already exists in rules/conductor_params.json story params). Old arrivals are worn out or
   dead (Skeleton-guarded relic lairs), recent ones still fight. Fix the story note and docs/LORE.md; no mechanics change
   unless a log/news line names the fall (then one rumor line per fall, English, through the existing story act line).
2. Cyber layer in data (P1/P4, tone). Data first, vanilla levers:
   - bodies as goods: LIMB_REPLACEMENT records sold by culture (data/catalog.json type LIMB_REPLACEMENT, loot groups in
     rules/streams/loot.json): Tech Hunters, Traders Guild and the Skeleton/remote groups trade limbs; slavers and
     manhunters carry them as loot; prices by arms tier;
   - augmented warbands: a share of bandit, mercenary and hunter squad templates gets characters with robotic limbs
     (vanilla CHARACTER limb fields or existing modded augmented variants), deterministic, within T-006 place caps;
   - cartels: Traders Guild, slavers and bounty markets read as cartels in names/descriptions only where a record
     already exists (no new factions);
   - build check: limb shares per culture reported in the gear map summary.
3. The strongbox. The Castaway start (tools/streams/castaway.py, rules/streams/fix.json castaway_world) keeps a part of the
   50 000 cats as money and puts the rest into a new ITEM "Magistrate's Strongbox" (value so the total stays ~50 000);
   the item is in United Cities "illegal goods" (ITEMS_CULTURE: guards treat it as contraband). A small United Cities
   recovery squad (the guards who walked away) gets a campaign at the player's characters under the same Castaway world
   state, like the Dust Bandits raid; it ends when the strongbox is sold or lost (world state or campaign conditions the
   engine already has; if none fits, it stays a time-limited campaign). English names and texts.
4. One lore canon. docs/LORE.md becomes the single current canon (world, layers, factions as warbands, the cycle, the
   start), short; the story note keeps only the cycle mechanics; WH_LAYER.md and LORE_FACTIONS.md either fold into it or get
   a header "reference, not canon". Numbers from the current build only.

## Acceptance
- verify_all green; review pass on runtime changes (if any).
- New game: the Castaway squad holds "Magistrate's Strongbox"; a United Cities recovery squad appears with a campaign at
  the player; town guards of the United Cities treat the strongbox as contraband (vanilla search dialogue).
- Save: robotic limbs on some bandit/mercenary/hunter characters; limbs on sale at Tech Hunters/Traders Guild shops.

## Lore check 26.11 (owner: ideas only after an independent check)
An independent lore check read the Castaway start against the game data. Without support, removed: the barge, the convict
transport, the magistrate's strongbox (the start holds 50 000 cats as money again), the recovery party of UC guards, the
barge wreck and its talk, the Dust Bandit nest, raid and camp and the Hub bar rivals (left from the 21.11 start in The Hub),
"UC police in Flats Lagoon" (it is the Tech Hunters' mercenary police). Kept: the six, their bounties, the world flag.
