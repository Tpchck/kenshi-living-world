# Paused work of 27.11 against the ADR 0011 gate

Analysis only, 28.11. Source: git stash "paused 27.11" (copy logs/paused_work_2711_evening.patch, plus the untracked
tools/test/test_race_rules.py in the stash). Nothing was applied; the stash tests were not run; nothing was seen in game.

Data marks: [van] = the four vanilla files; [inst] = the 667 lines of mods.cfg loaded with tools/kmod.py (KMM_* included);
[dry] = the paused functions of tools/streams/behavior.py run in memory on the build's stream view without the earlier KMM
streams (their effect on these counts is not checked). KMM_Self was read at HEAD (its files are being edited elsewhere).
"?" = unverified. BC, PC, NB, EB, FW, CA, GP, M are the map files named in our-changes-vs-map.md.

Timing for every verdict: the build installed on 28.11 has unread signs (docs/state.md), and unconfirmed behaviour changes
are not stacked. "Install" means a later batch, after the first session on that build.

Patch state against HEAD: it no longer applies whole. Conflicts: rules/streams/fix.json, tools/streams/living.py,
tools/streams/test_living.py, tools/test/test_vanilla_combat.py, rules/merged_manifest.json. The other seven files apply.

## Verdicts

Gate: 1 described, 2 placed (what the player notices), 3 not already there, 4 not refused, 5 whose side, 6 own system,
7 lever.

| item | 1 | 2 | 3 | 4 | 5 | 6 | 7 | verdict |
|---|---|---|---|---|---|---|---|---|
| Flee ratios per faction (retreat) | yes, in part | GP §4: bandits hold longer, then run | re-tune of an installed loop | pass | NPC | yes | field yes; two defects | INSTALL AFTER FIX |
| Slaver guard swap | yes | one barracks | NO | pass | NPC | yes | loses goals | DROP |
| Bandit patrol swap | yes | mostly arena and rare squads | NO | pass | NPC | not as built | side effects | DROP |
| Dark Reavers loot task | NO | town guards loot ? | - | pass | NPC | unclear | data ? | DROP |
| Animal-pack flee 0.65 / 0 | NO | GP §2: packs run, meat ? | partly | pass | NPC | value contradicts ADR 0010 | animals ? | DROP |
| Extortionists near the start | yes | GP §1: more demands on the first road | squads exist, only weights move | pass, close to a refused item | NPC, world | yes | weights yes | INSTALL AFTER FIX |
| Astartes Elite part health x1.5 | parts yes, race is a mod | GP §4: Elite, player and NPC, tougher | yes | pass | player; playtest word given | yes | field confirmed | INSTALL AFTER FIX (rebase) |
| Character creator race list | yes | GP §0: shorter list | yes | pass | player; playtest word given | yes | documented, empty groups ? | INSTALL AFTER FIX |
| Combat returns off + its test | - | - | in HEAD (26824be) | withdrawn | - | - | - | DROP |
| merged_manifest.json time stamp | - | - | generated file | - | - | - | - | DROP |

No item needs a question: the two player-side items have the playtest word (ADR 0008 amendment 2; ADR 0010 repeats the
Elite factor), the rest is NPC and world side. Doc lines and tests follow their item.

## Notes

### Flee ratios (our-changes B11)
- Described: fcs.def:1051-1052 defines both fields; NB "In a fight" gives thresholds from faction pages (under 30% left, or
  five times outnumbered). Player guides read give no morale rule and how the two ratios combine is unknown (CA "Not
  found"). The values per tier are own-system numbers (ADR 0009 "own skin first", "faith and rage"; ADR 0010 temper).
- Already there: [van] 11 of 103 factions are non-zero; [inst] 94 of 379. B11 compares with vanilla ("far more squads
  break"); against the installed build the row mostly makes enemies fight longer. [dry] squad ratio 0.6 to 0.5 (poor tier) or
  0.4 (two gangs), so they run after 50-60% losses instead of 40%; relative ratio 1.0-1.5 (and 0.6 for hired fighters) to
  0.2, so they leave on odds only at five to one; United Cities 0.4/0.6 to 0.3/0.2; Police 0.3/0.3 to 0.3/0.2; Tech
  Hunters and Holy Nation Outlaws gain 0.4/0.2. Records with a non-zero squad ratio: 73 to 78.
- Defect 1: retreat_values picks factions by name only. "Gutters" also names the vanilla beast faction 51812-rebirth.mod
  (17 squad templates, beak things among them; "not real"; [van] 0/0, [inst] 0.3/0.0): the dry run writes 0.5/0.2 on it.
- Defect 2: KMM_Self honours "never" only in the loss rule. For fundamental type 8 (most of the never list), "surrender"
  (leader down, 75% lost) is tested first, and "avoid" (better-geared player) still follows a refused flee. The doc line
  "KMM_Self no longer runs it" is true only for the 0.5 fallback. Unlisted 0/0 factions still run at that fallback (two
  owners of one loop).
- Fix: pin the targets by sid (no beast record; Cannibals and Fogmen stay as intended); make avoid and surrender respect
  "never" and say which side owns unlisted 0/0 factions; state the effect against the installed values in the stream doc.
- Not built: ADR 0010 "cannibals and fogmen flee by day, not at night". The Reactive World tribes keep their own 0.3/0.3
  (they are outside the stream view). KMM_Self reads only the squad ratio; the relative one rests on the engine, no sign yet.
- Signs: debug.log "flee: ... by data X" with the new values; FACTION values by kmod.py; no beast in the changed list.

### Slaver guard swap (B12a)
- [dry] one template changes: "manhunter barracks" (54589-rebirth.mod), "Guard town" to "Guard town - slave catching".
- Already there: [inst] templates with "Capture Slaves" or a kidnap task: Slave Traders 32 of 44, Slave Hunters 4 of 5,
  Manhunters 12 of 15. NB "Travellers and hunters" describes this as vanilla.
- Loss: the replacement lacks "pickup intruder", "take intruder outside", "Shoo strangers" (leader) and "Splint", which
  the installed "Guard town" holds.

### Bandit patrol swap (B12a)
- [dry] 13 templates change, 7 are skipped: Crab Raiders 6 (five "Crab tournament" squads, which FW names as the way to
  join, and "crab raiders (broken)"), Dark Reavers scouts 3, Rebel Swordsmen world-state squads 2, Skin Bandits 2.
- Already there: [inst] "Looting corpses and food": Dust Bandits 21 of 24, Starving Bandits 37 of 39, Bloodraiders 12 of
  14, Grass Pirates 5 of 5.
- Side effects [inst]: the LOOTING twin puts two looting tasks at weight 100, lowers "Attack enemies" from 10 to 0 and
  "Protect allies" (30/20 to 10), and drops the slaves' goals "Protect squad" and "attack enemies of my slavemasters". How
  the engine ranks these weights against urgent fight tasks is not checked (?).

### Dark Reavers loot task (B12b)
- Not described: the Reavers of NB and FW are the vanilla faction; Dark Reavers come from a mod.
- The package "patrol dr town 24hr" is a town guard shift (patrol hometown, throw intruders out). [inst] it is held by
  "Reavers Town sq" and by three KMM_Traces squads, which the stream's all-users check cannot see (built later).

### Animal-pack flee (B12b)
- Not described: BC and PC give no retreat rule for dog or hyena packs.
- Wrong value for the stated intent: the field means "flee when less than this share is left" (fcs.def:1051). 0.65 runs
  a pack after about a third is down; ADR 0010 says "beast packs: half losses", which would be 0.5.
- [inst] Wolves and Mountain Dogs are already 0.5, Bone Wolves 0.3; the other 16 of the 19 are 0. KMM_Self gives animals
  no orders; engine flight of an animal squad has no sign (?).
- Return only after beast retreat is described; then decide the value.

### Extortionists near the start (B13)
- Described: Black Dog shake-down (PC §8, EB "Black Dogs"), the starving ask first (NB). [van] Flats Lagoon already lists
  "Black Dog Extortionists" at weight 1 of 16.
- [inst] weights now 2 (extortionists), 2 ("Empire slave escapees"), 0 (starving mob). The row sets 5 / 3 / 2: the three
  go from 4 of 102 to 10 of 108, counting entries gated by world states (about 3.9% to 9.3%).
- Player notices: a pitch (hire at 2,500 a day, or pay 200 for the lost time) with branches that end in a fight. Black Dog
  squad: 3-7 fighters of combat 35 with pack animals, flee ratio 0. Starving mob: leader plus up to 14, combat 5-9.
- Refused list and concept rule 2: no squad is made for the player and nothing scales with him; the weights are fixed in
  one biome. The place is picked for the only start, close to the reason of ADR 0012 without being the same thing. Whether
  these demands ever target NPCs (ADR 0009 rule 1) is not checked (?).
- Fix: rebase living.py and test_living.py (the raids row is gone); leave "Empire slave escapees" at its weight unless
  their dialogue effects show a demand or a robbery (the lines read are a fugitive's, effects not decoded); record an
  independent lore check of the starving mob and the weights against game data (none is recorded).

### Astartes Elite part health x1.5 (B2)
- Playtest word: ADR 0008 amendment 2, "1.5x health on every body part".
- Lever: RACE "combat anatomy" second value is part health as a percent of 100 (check/body-combat-check.md 7.2).
- [inst] Elite 401-TEXT TEXTURE.mod: limbs and head 200, chest and stomach 250, giving 300 and 375 (Greenlander 100). Hit
  weights stay. 55 character records name the race (34 unique), so NPC Elite get it too.
- Fix: carry only the race_part_health block and function onto HEAD (HEAD's combat switch stays) and add the untracked
  test. No other defect found. Sign: Elite part maxima in a new game.

### Character creator race list (B3)
- Playtest word: ADR 0008 amendment 2, "only fitting races". It names none, so the kept list is a design choice.
- Lever: fcs.def:1497, a race is fully playable only with `playable`, an editor limits file and a race group.
- [inst] 75 races are playable; the list leaves 22. Three of those ("----edad", Flayed Man, Flayed Woman) are in no race
  group, so by that rule 19 are offered. The map's seven are among them; Cannibal and Cannibal Skav are kept although
  vanilla does not mark Cannibal playable. The Castaway start forces no race and its character records name none.
- "Model Emily" and "Model ShenEn" exist in the build view only: [inst] has neither, so KMM_Fix would edit records the
  game does not have. "Clown" is already not playable.
- Risk: after the hide, the groups Southern Hive, Primordial Hive, Fishman, Orc and Space Necromancer have no playable
  member. How the creator shows an empty group is not checked (?). Other uses of `playable` by the engine: not checked (?).
- Fix: rebase as above; remove the two "Model" entries; settle the empty groups from the engine files or their data before
  the build. Sign: the creator list at a new game.

## Order if built
Race rules are separate from the behaviour rows and read at a new game's creator screen. Flee ratios go alone, with their
own signs; extortionists in another batch, so a changed first road is not read as a changed temper.
