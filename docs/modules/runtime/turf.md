# Turf (drug market wars; KC.TF in KMM_Conductor_World.lua)

## Purpose
ADR 0013 stage 8 (playtest word 28.11): gangs that sell drugs fight over the markets that pay for it. World side only.

## How it works
- Data: build/KMM_Conductor/turf.json (stream turf). Records live in the conductor save, `S.turf.m[market]` = holder, war
  (a challenger, b holder, clash count, wins), quiet day; `S.turf.next_war`.
- World step, phase "turf" after "flows": holder income, then one clash of the running war, or perhaps a new war.
- Start: from day 2 (`first_day`), one war in the world, 20 days after the last one, 40 days per market, chance 0.35 per world step
  among the contenders that can challenge (not allied, not cohabiting by the conductor's rule, power at least 0.6 of the
  holder's; poor or hungry ones weigh double, so does a holder without a chief). The first clash waits one step.
- Clash: the conductor's own raid (`KC.act`), attacker alternates. Two wins take or keep the market; after 30 days without
  them the holder stays. The loser pays a quarter of its purse and 5 % of its strength.
- A clash never takes two town neighbours below -20 (all pairs of these gangs share a town in the data).
- A gang that is gone or dead in the model loses the market to the strongest contender; a gang without a chief has its
  states closed and fights nobody.
- Who takes money: `KC.TF.taker(town)` / `takers()` (holder that can collect) is read by KMM_Outlaws, which marks the holder's town
  like a racket town (dearer food and metal, one price path) and keeps rival racketeers out (docs/modules/runtime/outlaws.md).
- Black market at a turf town: no drug deals in a war (the stock model keys on the whole category `drugs`: Hashish and Garru Dust alike; the texts of the events still say hashish), else the holder is the only seller.
- Stock (owner of stores and prices): `turf_war` takes a quarter of the town's drug store and sets the lost-caravan price
  mark for 12 days; `turf_won` lifts the mark; a holder adds supply daily; in a war the town's own output is halved. The
  raid itself moves goods between the two gangs' hubs as before.
- Reserved states are set through KMM_Native.ws_set, only on a difference, again after a load (check every 20 s).

## C7 merge (Turf beside the Outlaws racket)
One record, one writer, by API. Checked in code, no state has two writers:
- Turf side (KC.TF, KMM_Conductor_World.lua:675-695) only answers: `KC.TF.taker(town)` / `KC.TF.takers()`; it writes no field of `S.stock.towns`.
- Outlaws owns the racket record: `racket`, `racket_by`, `racket_g`, `racket_turf` are written only in KMM_Outlaws.lua (`racket_mark` for an outlaw's
  racket, `turf_marks` for the holder's take, `racket_unmark` keeps a turf mark until it runs out); KMM_Stock only reads them and clears an expired mark.
- Who may take money in a turf town is decided in `M.racket_taker` (holder or its ally works it, a rival racketeer is kept out); a war, headless or
  vanished holder gives free ground. Price path: KMM_Stock `tgm.racket`, one path for both.
- The holder's own food-route block (KMM_Conductor_Econ.lua:184) reads `KC.TF.taker` too, as a read.
No double found, no redirect needed. Switch: params.outlaws `racket_turf`.

## State and switches
rules/turf.json `enabled`. No plugin: the records and prices run, no turf squad spawns.

## Known defects and open points
- Never run in game: ws_set on these states, the sight dialogue between two NPC factions, the attack order from it, what
  that attack does to faction relations.
- Closed by ADR 0015: Grayflayers, Blackshifters and Stone Rats have a fate (rules/gang_fates.json), so a fallen boss
  closes their states and their hold follows the fate (headless fights nobody, vanished loses the market, a new boss
  fights again).
- Fights between crews that the engine runs do not feed the record; the conductor's clash decides.
- The drug category of the stock model holds drink too, so a war also cuts and marks drink in that town.

## Signs in save/log
chronicle.log `turf_war`, `turf_won`, `raid` / `attack_repelled` between the two; debug.log `turf: n world state(s) set`
(`ws_set refused` = squads stay off); in a save `turf` in the conductor slot and platoons "... runners (Flats Lagoon)",
"... turf crew (Shark)"; TGM lines with a higher `drugs` price in that town during a war.

## Duplicates
None: the fight is the conductor raid, the price path is KMM_Stock, gang fates stay with KMM_GangFate. The outlaw racket
(KMM_Outlaws) is wanted gangs taxing towns, not this trade.
