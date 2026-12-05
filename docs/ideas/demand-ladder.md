> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# One demand ladder and a shared pause (ADR 0016 item 20, synthesis E11)

Playtest word 30.11: every extortion and toll on one ladder of sums with one shared pause. Status: built in runtime and rules,
not seen in game.

## The problem
The player is asked for cats by several of our writers, each on its own schedule. A toll paid to a gang this morning did not
stop the same gang's model raid on the base tonight; a pact bought from a power did not stop that power's ore tax collector
from another path for long; nobody else knew what was paid.

## Who asks today (file:line in this tree)
| writer | asks | rung | where the payment is recorded |
| --- | --- | --- | --- |
| Pact offer (protection) | the power's named leaders sell a quiet season | ask | tools/streams/base_raids.py:145 paying script -> KMM_Conductor_World.lua:872 `KC.PACT.sign` -> `S.pact.p[key]` and `KC.PAY.credit` |
| Turf toll crews | a holder's crew stops a carrier and names a toll by purse | ask, refusal -> fight (threat) | tools/streams/turf.py:205 (toll), :246 pay script -> `KC.PAY.credit` |
| Debt collectors | bank bouncer and messenger, Blackshifter runner and squads | ask -> beating -> recovery campaign | tools/streams/debt.py:72 repay script -> `KC.PAY.credit`; the ledger is the lender's relation (data) |
| Diplo counters | a faction names a price for a pact the player asked for | ask (player-started) | tools/streams/diplo.py:429-439 counter lines; build/KMM_Diplo/scripts/init/kmm_diplo.lua:362 `paid` -> `pay_credit` |
| Model ore tax collector (removed 01.12, R3) | a power sent a collector to the player's diggings | ask | was `CA.tax_try` (own cooldown `S.ore_tax`) |
| Model raid on the base | a power or gang raids the player's base | raid | KMM_Conductor_Econ.lua:1570 planner `raid_base`, KMM_Conductor_Sync.lua:251 `CA.base_try` |
| Vanilla territorial raids of the pact powers | the engine's own campaigns | raid | gated by the pact state "KMM pact: <power>" (stream-base-raids.md) |
| Outlaw racket | not a demand on the player: food and metal dearer in the town (KMM_Outlaws.lua:629 `racket_mark`) | - | - |

Beggars (tools/streams/beggars.py:61) also credit a faction when the player gives; that is a gift, and it pauses the same way.
Not ours and not touched: vanilla UC / Guild taxmen (paid to their own collector; the pact rule of stream-base-raids.md), Kaizo, Rusty
Raiders, City Tax Collector, Social Lives TAKE_MONEY lines.

## The ladder
- Per faction toward the player: ask (a price is named) -> threat (a refusal: the toll crew fights, the debt squad beats, the
  messenger raises the debt) -> raid (a model raid, a vanilla territorial campaign, the debt recovery campaign). Every rung is
  already written by its writer; the ladder adds no new rung.
- Sums: already one scale. Every writer that grows with the purse asks a tenth of the purse band (pact `band_share` 0.1,
  Diplo `money.share` 0.1, debt `repay_share`, turf toll by purse); nothing is changed there.
- Shared pause: one payment to a faction by any of our paying lines buys a pause of `ladder.pause_days` (rules/base_raids.json)
  from that faction's model raids, its ore tax collector and, for the five pact powers, its vanilla territorial raids. A pact
  term counts as a pause for its whole length.

## Owner and record
- Owner: `KC.PACT` of the conductor (it already owns the peace payment, stream-base-raids.md). `KC.PACT.held(fid)` stays the one
  reader every raid and tax path asks; it answers true while a pact term runs or while the shared pause after the last payment
  runs, and false when the power is broken or gone.
- Record: every paying line of ours already ends in `KC.PAY.credit(fid, cats, what)` (pact, turf toll, debt repayment, Diplo
  counter, beggar). The credit now also keeps the day of the last payment per faction (`S.paid[fid] = { d, c, w }`): the same
  payment entry, no second ledger. Debt amounts stay in the lender's relation.

- Data writers: one reserved state "KMM pause: <gang>" per turf gang (stream-turf.md), set by `KC.PACT.sync` to `held`, as the
  pact states are. The toll offer to the player and the Blackshifter street stop and collect talk need it at 0 (stream-debt.md).
  The bank is not gated: nothing but its own repayment pays it.

## Not supported (no lever yet)
- A repayment of a debt (script kind "debt", `KC.PAY.credit` kind) credits the lender's wealth but records no payment day, so it
  starts no pause: the collectors of a second loan still owed stay free to collect.
- Bank messengers and the recovery campaign, and the Blackshifter runner, are not gated (campaigns, not talk).
- NPC squads: there is no record of an NPC paying an NPC faction, so the ladder is the player's only.
- Vanilla and third-party collectors are paid in their own dialogues and are never seen by the runtime.
