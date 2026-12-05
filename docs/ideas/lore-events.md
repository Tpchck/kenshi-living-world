> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Ideas: lore, story, events, dialogue (29.11)

Nothing here is built. Tags: [data] read from the built world (third-party mods plus build/KMM_*), [doc] from a repo
document, [guess] not verified. "Placed" means reachable through the chain town, biome, campaign or building list to
squad to member; level-file character placements and campaign "special leader" refs are not counted, so every "idle"
claim gets that check before it becomes a task. Touches player side: none of the items changes how the player's squad
fights, heals or wears gear; item 9 changes what a search finds on anyone.

## Measured
- 582 ITEM records with a long description, about 190 of them in-world texts (letters, journals, scriptures, notes,
  wanted posters), carried by vendor lists, inventories, squads and buildings; 5 have no carrier [data].
- 669 unique characters, 528 placed, 141 not (test records, duplicates and campaign leaders are among them) [data].
- 5027 dialogues, 159 without lines (mostly placeholders); 277 gated by a world state [data].
- 890 world states over 217 characters; 129 characters change towns by their fate, 48 of them have no dialogue or line
  gated by any state about them [data].
- World states can only ask: character alive, dead or imprisoned, player ally or enemy, town okay. There is no famine,
  plague or season-of-war state; such events exist only as squads and town variants gated on characters [data].
- Already built, not proposed again: trader rumours, aftermath bands, arrival lines, survivor bars (stream living);
  revenge, reactions, hunts, 900 posters (stream synergy); chronicle news (KMM_Rumors); world and relic voices (Diplo).

## Ideas

### 1. Towns frozen by two inquisitors who never appear
- Player sees: Okran's Fist, Bad Teeth, Rebirth, Meridin and Watchtower can change again when their rulers fall.
- Exists [data]: the build unlinks the squads of Inquisitor Kanobus and Inquisitor Zonaras (rules/streams/lorefit.json,
  one inquisitor per town) and neither is placed. 17 town variants still require "Inquisitor Kanobus is OK" to be false
  (or Valtena and Kanobus both gone), 5 Bad Teeth variants require the same of Zonaras. All third-party variants of Bad
  Teeth and Okran's Fist carry that condition; only the separate "KMM town" variants do not.
- Lever: data, retarget the states to the inquisitors who sit there (Lycus, Tavos) or drop the condition.
- Risk: two variants may become true together; check order and overlap per town. [guess] the engine counts a never
  spawned unique as alive; confirm in a save before and after.
- Lore check: yes (who replaces whom). Gate: pass, repairs an existing loop (ADR 0001).
- Sign: after Valtena, Phoenix or Seta fall, the save holds the matching override town.
- Effort S. Value 5.

### 2. Revenge and survivors keyed to the wrong twin
- Player sees: killing a named boss has the consequences already written for him.
- Exists [data]: two Four-Teeth Miltons; the Side Quest one is unplaced, yet "Survivors of Four Teeth Milton" squads sit
  in the bar lists of Mud Town, Rot and Grayflayer Village beside the survivors of the placed (Towns Expansion) one. The
  player revenge states "Inquisitor Zonaras", "Four Teeth Milton", "Konkus" and "Iron Warrior - Collector is not alive
  (player)" point at unplaced records.
- Lever: data, stream synergy and living skip unplaced bosses or follow the placed copy.
- Risk: sid registry keys must stay. [guess] Konkus and the Collector have placed copies; match them one by one.
- Lore check: no. Gate: pass. Sign: build counter of bosses skipped as unplaced; revenge campaign in a save.
- Effort S. Value 3.

### 3. The word spreads when a town changes hands
- Player sees: barmen and traders say why a town now looks different.
- Exists [data]: 48 town-changing characters nobody mentions, for example Mani (19 town variants), The High Preacher (6),
  Old Rust (6), Violet (6), Slave Master Chago (5), Mr. Habu (5). Living row `rumors` covers only revenge bosses.
- Lever: data, world-state lines on the trade packages, text built only from the character name and the new owner that
  the override variant itself holds.
- Risk: line spam; cap per package. Talk is surface: do after item 1.
- Lore check: yes for each text. Gate: pass, feeds P3 and connects vanilla states.
- Sign: the line in a bar after the death; build counter of covered states.
- Effort M. Value 4.

### 4. Survivors tell whose they were
- Player sees: the leftovers of a broken gang speak of their dead leader, grudge or offer to serve.
- Exists [data]: all 46 "Survivors of ..." squads are gated on their boss's state but use the generic dialog squad and
  leader package "Npc TOUGH Merc Basic 1". The world state, the old faction and the home biomes are known to the build.
- Lever: data, one small talk package per tier with the boss name and region; hiring stays vanilla.
- Risk: the hire lines must be kept. Lore check: yes (tone per faction). Gate: pass, P3 and P4.
- Sign: the line in a bar; a survivor in the player's squad in a save. Effort S. Value 4.

### 5. Ilya's niece: a written quest with half of its cast missing
- Player sees: an old swordsman guarding a failing woman asks for her niece; the niece sells fish on the northern coast.
- Exists [data]: Hikari is placed (Hikari Fish Shop, Fishing Village (Northern Coast)) with recruit, letter and "sees
  Ilya" dialogues. The squad "Ilya and Kimura" (7276-Band of Exiles) is listed by no record of any installed workshop
  mod, so Kimura's quest (Initiate, Progress, Complete), the letter hand-over, the state "Hikari Alive and Free" and the
  token "Quest Completed - Find Ilya's Niece" cannot start. Ilya's Journal already drops as loot.
- Lever: data, one resident or bar entry for the squad. His own lines place Hikari "beyond the UC's reach. North.
  West", so the pair belongs in a United Cities town.
- Risk: the whole chain was never run in any game; walk the dialogue records first (token source, join action).
- Lore check: yes (which town). Gate: pass: content in the data, no spawn made for the player.
- Sign: Kimura in a save; the letter in an inventory; Hikari state true. Effort S. Value 5.

### 6. Named people who wait outside the world
- Player sees: a few more named faces with their own lines.
- Exists [data]: unplaced with a dialogue and no twin found: Mosswood, Itchy (squad "The Blues"); unplaced named
  leaders without one: the four Bringers of Blood Savior, The Crimson Ronin, Sameji. Deliberately unlinked cast (Loli,
  Big Tony, the second Milton, RadiantFaces Kiana) stays out.
- Lever: data, hand-picked bar or resident entry. Risk: test records and meme content; most deserve to stay idle.
- Lore check: yes, one by one. Gate: pass only for those with a place in the lore. Sign: the character in a save.
- Effort M. Value 2.

### 7. Rumours that point at written history
- Player sees: "old papers are kept at Mongrel", then finds a diary series there and reads the story himself.
- Exists [data]: Maril's Diary I-III and Mission Graeme (Mongrel HQ special items), High Paladin Ludin's reports and the
  two priests' notes on the Hub (Hub hideout), Swamper letters (gang headquarters in Shark), Captive's Journals (cannibal
  camps), Taunt's Journal pages (Taunt's Hideout). History is told only through such things [doc: vanilla map].
- Lever: data, bar and bookshop lines whose place comes from the carrier chain in the build.
- Risk: a town variant may remove the carrier; gate on the same state. Lore check: yes. Gate: pass, gives a warband a
  reason to travel (ADR 0006).
- Sign: a series item in the player's inventory in a save. Effort S. Value 4.

### 8. A paper shown to the person it concerns
- Player sees: handing or carrying a letter changes what a named person says or pays.
- Exists [data]: 225 items already gate dialogue (letters of Alina, Victor, Big Dave, the holy priest's order); most of
  the lore series have no such line, for example the letters to Big Grim's circle and Letter From Bad Teeth.
- Lever: data, `target has item` lines with money or relation actions.
- Risk: the reaction itself is new fiction; only where the text names the person. Lore check: yes. Gate: pass if limited.
- Sign: money or relation change in a save after the talk. Effort M. Value 3.

### 9. Flotsam writings are as illegal as the forbidden books
- Player sees: a Holy Nation search that finds rebel papers ends like one that finds a forbidden book.
- Exists [data]: holy culture forbids Book Of Grace, Book Of Sacrifice, Forbidden Sympathy and two Tech Hunter note
  books; Memo From Moll, Moll's Speech, Letter To Moll and Letter From A Freedom Fighter were not seen in that list.
- Lever: data, ITEMS_CULTURE forbidden items; the street and gate searches already ask the engine per item.
- Risk: punishes picking up lore; applies to the player's carried goods too, so state it plainly.
- Lore check: yes. Gate: needs a yes on the effect on the player's squad before build. Sign: an arrest with the item.
- Effort S. Value 2.

### 10. Beast legends that lead to beasts
- Player sees: a scholar's book and a hunter's warning agree with what walks in that region.
- Exists [data]: books "Legend of the Foulhound" (names Vain), "... Mist Ghoul", "... Grievewraith" sit in the World's
  End library list; Foulhound Den spawns in Vain, grievewraith nests in about ten biomes, the Mist Ghoul exists as a
  character.
- Lever: data, arrival lines of the biome group and barman warnings. [guess] whether the Headless Ancient and the
  Forsaken Howler have a creature at all.
- Risk: third-party creatures may sit far from the book's place; use only matching ones. Lore check: yes.
- Gate: pass, P2. Sign: the arrival line. Effort S. Value 3.

### 11. Conversations waiting for items nothing gives
- Player sees: a head taken from a named enemy can be brought to someone who asked for it.
- Exists [data]: lines require "Oni Head", "Blue Oni's Head" (Oni.mod) and "CPU of Cat-Lon"; no record hands out any
  of the three (no inventory, death item, vendor or give-item ref found). The Diplo envoy tokens are given by runtime
  and are fine.
- Lever: data, `death items` on the named owner.
- Risk: [guess] the Cat-Lon item may be granted by the engine. Lore check: yes (who owns which head).
- Gate: pass, P3 and P4. Sign: the item in a save after the fight. Effort S. Value 3.

### 12. Exodus after the other powers fall
- Player sees: after the United Cities, the Shek or the Traders Guild lose their heads, hungry columns and ex-servants
  walk the neighbouring regions, as they already do after the Holy Nation.
- Exists [data]: "Holy Nation slave escapees", "Escaped holy servants" and a giant starving mob are gated on "Holy
  Nation devastated"; civil-war rebel farmers and vagrants sit in United Cities town variants; living row `aftermath`
  skips every large faction [doc].
- Lever: data, existing templates in biome lists gated on the vanilla leader states.
- Risk: crowding and frame cost; weight caps like `aftermath`. [guess] which third-party mod already covers the Shek.
- Lore check: yes. Gate: pass, P1 and P3, new mechanic none. Sign: such squads in a save after the state turns.
- Effort M. Value 4.

### 13. Arrival lines for a changed land
- Player sees: on entering a region one of the squad remarks that its masters are gone.
- Exists [data]: 71 of 73 biome groups with spawns already hold an arrival dialog; living `arrival` covers dead gang
  bosses only [doc].
- Lever: data, more state-gated lines on the Player packages. Risk: player squad voice, keep short and rare.
- Lore check: yes. Gate: pass, low weight (surface). Sign: the line. Effort S. Value 2.

### 14. Voices that know the news
- Player sees: "What is the word on the world?" answers differ once a great leader is gone.
- Exists [data]: rules/lore diplo_lore.json (88 named) and faction_voices.json answer with fixed text; vanilla leader
  states exist for all great powers.
- Lever: data, a second world answer behind the state. Risk: much text. Lore check: yes. Gate: pass, surface.
- Sign: the changed answer. Effort M. Value 2.

### 15. Captivity and slavery with each faction's own voice
- Player sees: slavers, paladins and cannibals greet, drive and release captives differently.
- Exists [data]: few dialogues serve these events in the whole build: shouting at slave workers 3, slave delivery 3,
  new slave 4, recapture 6, sentence served 6, worship 2. Events marked "not currently used" in the game's enum file are
  left out; whether they ever fire is unknown [doc: engine-capabilities B5].
- Lever: data, lines gated by `my faction`. Risk: low; vanilla may share one dialogue on purpose.
- Lore check: yes. Gate: pass (ADR 0009, a player reads a faction by what it does to the beaten); surface.
- Sign: the lines in a cage. Effort M. Value 2.

### 16. Named ruins that may hold nothing
- Player sees: a "Lost Library" holds papers, a "Police Barracks" holds a trace of who died there.
- Exists [data]: 88 placed town records have no residents, bar, roaming squads, town loot or override, mostly from
  Kenshi Aftermath: Lost Library (Shun I-VI and others), Lost Armoury, Ravaged Hamlet, Holy Farm, Police Barracks.
- Lever: data, existing lore vendor lists as ruin loot. [guess] their buildings may fill containers by themselves:
  look into a save or the level files first.
- Risk: duplicates of one-off texts. Lore check: yes. Gate: only after the emptiness is confirmed.
- Sign: lore items in those zones in a save. Effort M. Value 3.

### 17. Assaults that say why they come
- Player sees: the Holy Nation column names the death or kidnapping it avenges.
- Exists [data]: 27 reachable hostile campaigns have no dialog announcement, mostly Holy Nation assaults after the
  Phoenix or inquisitor events and Anti-Slaver triggers. [guess] several are silent trigger records by design.
- Lever: data, announcement on the campaigns that really send squads. Risk: low. Lore check: yes.
- Gate: pass after sorting triggers from marches. Sign: the announcement. Effort S. Value 2.

## Not proposed
Famine, plague or war as new world states (the engine has no such state), invented raids or camps, content of excluded
mods (their records still show in the build context), new posters.

## Rank
1. Item 1, towns frozen by absent inquisitors (repair, large effect).
2. Item 5, Ilya and Hikari quest (one entry wakes a whole written story).
3. Item 12, exodus after the other powers fall.
4. Item 4, survivors tell whose they were.
5. Item 7, rumours that point at written history.
