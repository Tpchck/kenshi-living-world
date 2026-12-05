# Debt (data)

Rules: rules/debt.json (switch `enabled`, and one per part). Code: tools/streams/debt.py (run by fix.build after base_raids).
Fixed sids 813000-813999 of KMM_Fix.mod (conditions 1-99, effects 100-149, squad and campaign 150-199, lines 200-699, dialogues
700-799). Test: tools/test/test_debt.py. Source and concept: docs/ideas/debt.md. Status: written, not built, not seen in game.

## What it does
- Ledger: the lender's own relation with the borrower (the installed Imperial Bank pattern of "social lives (UC).mod"); a loan
  line lowers it with `change relations`, a payment line raises it, DC_RELATIONS bands read it. No term, no reminder, no hint.
- Bank (Imperial Bank, Trader's Edge and Clownsteady): the bouncer's four answers to "I won't pay" (bands -10, -15, -20, -25)
  also assign a bounty (1,000 / 2,000 / 3,000 / 4,000, DA_ASSIGN_BOUNTY, as the Traders Guild taxman does) and start "Guild debt
  recovery (dialogue trigger)" 24-72 h later (hostile, target characters, faction override Traders Guild, repeat limit 2): a
  squad of 3-5 Debtor Hunters on "Patrol map (short range)". The bank's -15 band ("< -14" and "> -15", never true) gets its
  lower bound at -16, so a debtor at -15 meets the bouncer too.
- Blackshifters (Shark, Mud Town, the Hub casino): under the casino dealer's opening line "Lend me Cats." (needs relation above
  -5): 2,000 for ledger -10, repaid 3,000; 5,000 for -25, repaid 7,500. "I've brought Darkbrow's Cats." (relation below -9) pays
  it back. Squads of the gang package "Swamper Gang Member", limited to Blackshifters, stop a debtor in a town (35 %, 3 times
  a week per speaker, DA_TALK_TO_LEADER) and demand the money when he answers: pay; broke (ledger -5 more) or refuse (-10 more):
  ATTACK_CHASE_FOREVER. Every line needs "Big Darkbrow is alive"; with him dead his debts are gone.
- NPC debtors: the vanilla scene "Gang fights swamper" (49278: Blackshifters beat Vagrants who owe gambling money, Twinblades
  the same) already runs NPC to NPC; nothing is added there.

- End of term (batch 2): every loan line starts a one-man messenger campaign (bank 168-216 h, Blackshifters 72-120 h) whose arrival
  monologue is spoken only while the debt stands; bank messenger's last line starts the recovery campaign 72-120 h later, the
  Blackshifter runner raises the debt by 5. Payment lines lock the campaign, loan lines unlock it. Lender list and evidence:
  docs/ideas/debt.md section 6.

- Shared pause (ADR 0016 item 20, docs/ideas/demand-ladder.md): the street stop and the collect talk of the Blackshifters need
  the turf state "KMM pause: Blackshifters" at 0, so they wait while the house's pause after a payment (a toll, a repayment) runs.
  Switch `loanshark.pause_gate`; report `debt_loanshark_paused_dialogues 2`. The bank is not gated.

## Passive signs (save, logs)
- Save: an active campaign "Guild debt notice (dialogue trigger)" or "Blackshifter debt runner (dialogue trigger)" some days after a loan;
  report counters debt_messengers 2, debt_bank_messenger, debt_loanshark_messenger.
- Save: relation of the player with Imperial Bank or Blackshifters below 0 without a fight with them = a loan taken.
- Save: a bounty of the bank or its legal system on a squad member after a bouncer meeting; an active campaign "Guild debt
  recovery (dialogue trigger)" of the Traders Guild; a squad "Guild debt recovery" on the map near the player.
- Save: Blackshifter relation rising back by 10 or 25 = a payment; a Blackshifter squad in combat with the player inside Shark or
  Mud Town while the relation is below -9 = a beating.

## Unproven
- Which faction owns the bounty that DA_ASSIGN_BOUNTY gives when the speaker is the Imperial Bank (its legal system is United
  Cities) [?].
- Whether a dialogue-triggered campaign with a faction override starts for a speaker whose faction holds no town (vanilla: the
  override is used by the Guild taxman's hired thugs; the speaker there is the Guild) [?].
- Whether `change relations` on a player line changes the player's relation with the named faction for every value (the bank uses
  it; the threshold where Blackshifters turn hostile is not known) [?].
- Whether the Blackshifter EV_PLAYER_TALK_TO_ME dialogue wins over the package's other talk (score bonus 30) [?].
- Messenger: whether a lock stops a delayed trigger; whether a campaign overridden to the bank or the Blackshifters starts; whether
  `trigger campaign` / `change relations` run on an announcement line [?]. Sending-squad arrival is unproven.
- Not built (no proven lever): non-hostile field visits, debt
  slavery, NPC loans with their own ledger (runtime), other lenders (lore check first).

## The house outlives its boss (30.11)
`loanshark.house_gang_n` (20): the table and collector lines are built a second time gated on the Blackshifters' reserved state `led`
(a successor leads, rules/gang_fates.json), with every text that names Darkbrow left out; the messenger texts and display name say "the
house". Sign in a save: a second set of Blackshifter lines with world state 806002-KMM_Fix.mod; report `debt_loanshark_house`.
