# Stream turf (tools/streams/turf.py, rules/turf.json)

## Purpose
ADR 0013 stage 8: what turf shows in the world.

## How it works
Run by fix after gang_fates. Fixed sids 804000-804999 of KMM_Fix.mod. Per market and contender: two reserved states
(holds, fights), runners (copy of the gang's road squad; a drug stock list added where it has none: the gang's own `cargo` list in rules, else the shared one), a war crew (copy on
the looting patrol package, at least 3 men where the source allows), and the crew's talk package with one sight dialogue per
rival ("my faction", "target faction", both gangs at war) whose line orders an attack. Markets: Grayflayer Village (Grayflayers,
Hounds, Stone Rats; The Swamp; until 18.12 Flats Lagoon, a Tech Hunter town no swamp gang holds), Shark (Hounds, Blackshifters, Stone Rats; The Swamp). At most 14 of
720 spawn weight in The Swamp at once (cap 3 %). Writes data/runtime/turf.json.

## Ground toll and the road (criminal-paths 4.1, 4.2; fixed sids 808000-808999)
- Toll crew per gang and market (a copy of the gang's crew squad, on the patrol package, gated by the gang's "holds" state and
  its boss or fate): 2 weight on The Swamp per market, inside the same 3 % cap. Its leader's talk package has, outside towns
  only (toll sids n*300 + k*30 + 2 + 4 per drug), dialogues on EV_SEE_NEUTRAL with "target has item", one set per drug of `toll.items` (Hashish, Garru Dust; Lurker Venom is a poison and Hemp a raw crop, not tolled; an OR over several items is not proven): to the player (not enemy, not ally; 30 %, a week per
  speaker) a toll of 10000, 5000, 1500 or 150 cats by purse size (a tenth of a purse from 15k up; rules toll.tiers, tier_purse_mult) (TAKE_MONEY plus the same sum as money items to the crew) or the
  fight; to another squad (not ally) an attack at 25 %; to a rival gang's carrier an attack at once (higher score).
- Road: the holder's runners also spawn in Flats Lagoon, Burning Forest, Shem, Bonefields (Grayflayer Village market) and Shem, South Wetlands,
  The Hook (Shark): the data positions between the swamp and Flats Lagoon, Mourn, Smugglers Bar and Clownsteady
  (straight-line check of the region map). Their drugs are the vendor list (Smuggled Drugs / Narcotics) of the trader squad.
- Shared pause (ADR 0016 item 20, docs/ideas/demand-ladder.md): one reserved state "KMM pause: <gang>" per gang (sids 804991 + gang
  order, `turf.pause_sid`), listed in data/runtime/turf.json `pause` and set by the code mod (feature diplomacy) while the gang's
  shared pause after a payment runs. The toll offer to the player needs it at 0; NPC and rival talk does not. No script on the
  state (no load cost). Switch `toll.pause_gate`; report `turf_pause_states 4`, `turf_toll_paused_dialogues 12`; save: the gang's
  pause state true for base_raids.json `ladder.pause_days` after a toll, `S.paid[fid]` in the conductor state.
- Switches: rules/turf.json `toll.enabled`, `toll.pause_gate`, per market `toll_weight`, `road_weight`. Test: tools/test/test_turf.py.
- Signs: toll crews named "<gang> toll crew (<market>)" in a save; the player's cats lower after a pass on the swamp ground;
  runner corpses of one gang on the other's ground; Hashish and Garru Dust in packs along the road. Unproven [?]: whether a trader's
  vendor stock counts for "target has item"; whether TAKE_MONEY above a short wallet empties it (tiers avoid it); whether an
  NPC target is answered by the dialogue engine (the NPC lines are only attacks); whether the crew stops at all (leader
  only, `in combat` false).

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
