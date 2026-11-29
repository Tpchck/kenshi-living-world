# Stream turf (tools/streams/turf.py, rules/turf.json)

## Purpose
ADR 0013 stage 8: what turf shows in the world.

## How it works
Run by fix after gang_fates. Fixed sids 804000-804999 of KMM_Fix.mod. Per market and contender: two reserved states
(holds, fights), runners (copy of the gang's road squad; a hashish stock list added where it has none), a war crew (copy on
the looting patrol package, at least 3 men where the source allows), and the crew's talk package with one sight dialogue per
rival ("my faction", "target faction", both gangs at war) whose line orders an attack. Markets: Flats Lagoon (Grayflayers,
Hounds, Stone Rats; biomes Flats Lagoon and The Swamp), Shark (Hounds, Blackshifters, Stone Rats; The Swamp). At most 2 of
90 spawn weight in Flats Lagoon and 14 of 720 in The Swamp at once (cap 3 %). Writes build/KMM_Conductor/turf.json.

## State and switches
rules/turf.json `enabled`. Test: tools/test/test_turf.py (data and runtime).

## Known defects and open points
- Drug Peddlers and the two swamp ninja clans (hostile in the data, shared ground, no shared town) already meet on the
  vanilla and mod spawns: no record added.
- The Hub has sellers of these gangs, but their road squads do not spawn around it: no market there.

## Signs in save/log
Build report `turf_markets 2, turf_squads 12, turf_states 12, turf_attack_dialogues 12`; in a save the platoons named
after a market.

## Duplicates
frontline `wars` (living) is the war of states; this is the war of sellers.
