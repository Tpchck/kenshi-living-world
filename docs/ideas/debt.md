# Debt: loans, collectors and default (idea, 29.11)

Playtest word 29.11: the loan from the bank in the Traders Guild's main city sends a man after you for the money, and
collectors do find you sometimes; develop that borrowing system and spread it to everyone it fits by lore.

Marks: [data] = merged records of the installed load order read with tools/kmod.py (vanilla four + base + WH layer of
tools/build/out/final_lo.json); [lore] = an in-game line quoted from data; [z] = kenshi.zone via
docs/vanilla/ref/factions-extra.md. Nothing here was seen in a save yet.

## 1. How the game does it now

### 1.1 Vanilla: a cut loan, no collector [data]
- Dialogue.mod holds a loan chain: 62175 "Need a loan? We offer a twenty percent interest rate for repayment within
  seven days." -> 62176 / 62177 (10,000 / 25,000) -> 62181 / 62178 "Please repay 12,000 / 30,000 Cats within the week"
  with DA_GIVE_MONEY 10,000 / 25,000 (DIALOG_ACTION 62182 / 62179, action 9) -> "Pleasure doing business."
- No record of any file in the load order (vanilla or mod) references 62175: the chain is unreachable cut content. It has
  no repayment, no term, no campaign, no state. The vanilla game has no loan.

### 1.2 What the player met: the Central Imperial Bank (third-party "social lives (UC).mod") [data]
- Faction "Imperial Bank" (315-social lives (UC).mod): Traders Guild colour, legal system United Cities, trade culture
  empire; allies Traders Guild, UC, Police (100). The vanilla squad template "bank" (56132-rebirth.mod, residents of
  Trader's Edge, the Guild's capital, and of Clownsteady) is given the bank faction and the leader "Administrator"
  (153) with dialogue "Bank Trader 1 (Boss)" (10); a cashier (154, dialogue 14) pays deposit interest.
- Ledger = the player's relation with the bank faction ("credit rating" [lore] 34). Loan lines (163): 5,000 / 10,000 /
  20,000 Cats, DA_GIVE_MONEY and `change relations` bank -5 / -10 / -20; offered only above -24 / -19 / -9.
  Below -24: "your social rating is too low".
- Repayment (54 -> 57, needs relation < 0): with a Guild "Membership Pack" (59239-Dialogue.mod) 5,000 / 10,000 / 20,000
  for +5 / +10 / +20; without it 25% on top (6,250 / 12,500 / 25,000). Relation 0: "no outstanding debts".
- There is no term and no growth: the debt never rises with time (whether faction relation drifts back by itself: not
  known [?]).
- Collector: squad "The bank bouncer" (435; leader "The Debtor Hunter" 436, combat 50, jitte, plate jacket) is in the
  United Cities `bar squads` list, so it sits in UC bars and walks town patrols (AI "Guard town - Bank mod" 780, law
  enforcer). Dialogue package 563:
  - EV_I_SEE_NEUTRAL_SQUAD (583): target is the player, in a non-player town, relation < 0 -> "You there, hold up"
    + DA_TALK_TO_LEADER; ignored: "I will get you eventually". A line of "The Central Imperial Bank.mod" (787) adds:
    the player is enemy of the Traders Guild or ally of Anti-Slavers / Rebel Farmers -> DA_ARREST_TARGET.
  - EV_PLAYER_TALK_TO_ME (437, repetition 3): one band per debt: -5 a reminder; -10 fine 500; -15 fine 1,000; -20 fine
    1,500; -25 fine 2,000. Pay (DA_TAKE_MONEY, "fines do not touch the debt"); cannot pay: let go or "shake you"
    (DA_ARREST_TARGET); refuse: DA_ARREST_TARGET (a fight); a Membership Pack sends him away. The bands are exact
    (-5, -10, -15 is between -14 and -15: never true for whole numbers, -20, -25); any other value meets no talk.
- Default: only a bouncer who happens to see you in a UC town. No bounty, no campaign, no world state, no hunters in the
  field, nothing for an NPC. "Collectors do find you sometimes" = the bar squad rolling into the bar you are in.

### 1.3 Other debt in data [data]
- Blackshifters (48743-Dialogue.mod, Hive ronin of Shark and Mud Town, leader Big Darkbrow): [lore] 48730 "they handle
  the town's money... loansharking, gambling"; 49281-49284 a collector's scene "that lil' gamblin' debt you owe us... Plus
  interest" / "Know what happens when people don't repay Big Darkbrow his Cats?" / "breakin' m' legs"; [lore]
  1481-social lives (United Cities).mod "Big Darkbrow was killed. Numerous debtors sighed with relief." [z] "lend money,
  collect debts; neutral unless owed money; no roaming squads, no extortion". Casino dealers (48352, squad "blsh casino
  guy" 50639 in Shark and Mud Town) take bets from the player and NPCs; no loan line exists. State "Big Darkbrow is
  alive" 1533716-__world reactios swamp.mod.
- NPC debt collection already runs: "Gang fights swamper" (49278, package "Swamper Gang Member" 48719, EV_I_SEE_NEUTRAL_SQUAD,
  target not the player, in a town): a Blackshifter stops a Vagrant ("that lil' gamblin' debt... Plus interest") and beats him
  (ATTACK_CHASE_FOREVER, "Cripples earn good money begging anyway"); Twinblades do the same. Borrower and ledger are implied by
  the target's faction, not kept.
- Ronin and slaves who owe a casino or a master (19948, 41247: 3,000 Cats; the recruit pays the debt): NPC debt as
  flavour, paid only by the player.
- Collection patterns that already run: Traders Guild taxman (2327): refusal -> DA_ASSIGN_BOUNTY 2,000 + "will be
  reported" + `trigger campaign` "Traders Guild Assault hired thug" (61789, hostile, 36-60 h); UC taxman chain and
  enforcers (factions-world.md section 7); noble revenge 61460 "Empire Assault Noble (dialogue trigger)": a
  target-characters hostile campaign started from a line, 2-100 h, finds the player without a base.
- A medic's "You think medkits are free?" and a robbed drifter's "repay me for the medkit" (4786, 8958): spot demands.

## 2. Who fits by lore and data
| lender | support | fits |
|---|---|---|
| Imperial Bank (Trader's Edge, Clownsteady) | installed loan, ledger, bouncer | yes: grow its default |
| Blackshifters (Shark, Mud Town casinos) | lore lines on loansharking and debt collection, debts end with Darkbrow | yes: second lender |
| Traders Guild | owns the bank by lore; its taxman pattern is the escalation model | through the bank only |
| Slave Traders | debt slavery: no line in data | no (lore check first) |
| Holy Nation tithes, penance | prayer day exists, no debt lines | no |
| Shek | tribute, no lending | no |
| Guild of Surgeons, medics | spot demands for kits, no credit | no |
| smugglers, fences, shopkeepers, mercenaries | no credit lines in data | no |
Only the first two are built; the rest wait for a lore-check finding.

## 3. Concept: one debt web
- Lenders lend by their nature: the bank lends large sums at a fixed surcharge to anyone with a rating; the loanshark
  lends small sums at a heavy rate to anyone in his town; debts are ledgers of the lender's own relation with the
  borrower (the vanilla lever the installed bank already uses), not a model of ours.
- Collection rises in steps, the same steps for any debtor: (1) a collector who sees the debtor in the lender's towns
  demands money; (2) refusal: the lender makes it law where it has law (bank: DA_ASSIGN_BOUNTY, a UC bounty: police,
  hunters and posters of the build take it from there) and sends hired men into the field (a target-characters hostile
  campaign, the taxman and noble revenge pattern); where it has no law (gang), the debt grows (`change relations`) and
  the gang's people fight the debtor on sight until he pays or the gang turns enemy; (3) a debtor taken alive goes where
  that side's arrests go (UC cells; bounty hunters' delivery).
- No term, no warning, no reminder: the bank's own lines are the only notice. Paying the fines does not touch the debt.
- A fallen lender: Blackshifter debts end with Big Darkbrow (the lore line above): every loan and collection line needs
  "Big Darkbrow is alive"; with a gang fate (ADR 0015) the successor may take the book (later). The bank follows its
  towns: if Trader's Edge falls to another owner, its residents and the bank go with the vanilla town override.
- NPC borrowers (gangs, towns, caravan bosses, squads) and NPC defaults: no data lever holds a per-NPC ledger; a runtime
  owner would read vanilla money and relations and pull the same levers (bounty, campaign). Not built.
- Turf: the loanshark's collectors are the gang that holds the market; when turf passes, the debt does not.
- Fences and posters: a debtor with a bank bounty is an ordinary wanted man for the build's posters and hunters.

## 4. Levers
| part | frame | status |
|---|---|---|
| loan, repayment | DA_GIVE_MONEY / DA_TAKE_MONEY v0, `change relations` on lines, DC_RELATIONS bands | proven (vanilla; installed bank) |
| collector in town | dialogue package on a squad, EV_I_SEE_NEUTRAL_SQUAD + DA_TALK_TO_LEADER, EV_PLAYER_TALK_TO_ME | proven (vanilla; installed bank) |
| debt as law | DA_ASSIGN_BOUNTY v0 on the refusal line | proven (vanilla taxman 2355 and 120 other lines) |
| hunters in the field | `trigger campaign` from a line to a hostile target-characters campaign | proven (vanilla 61460, 27 lines) |
| gang beating | DA_ATTACK_CHASE_FOREVER | proven (vanilla) |
| debt grows on refusal | `change relations` negative | proven (vanilla lever) |
| lender fell | line `world state` "Big Darkbrow is alive" | proven (vanilla gating) |
| messenger at the end of a term | campaign triggered at the loan, cancelled by repayment (`lock campaign`) | unproven: whether a lock stops a pending trigger |
| non-hostile field visit | target-characters campaign that is not hostile | unproven: no vanilla line triggers one |
| debt slavery | arrest and cage by a gang | unproven, no lore |
| NPC borrowers | runtime ledger | not built |

## 5. First version (written 29.11: tools/streams/debt.py, rules/debt.json, test tools/test/test_debt.py)
- Bank: the bouncer's four refusal answers also assign a bounty (1,000-4,000 by band) and start "Guild debt recovery
  (dialogue trigger)" (hostile, target characters, faction override Traders Guild, 3-5 Debtor Hunters, 24-72 h, repeat
  limit 2). The bank's dead -15 band is repaired (lower bound -16).
- Blackshifters: loans under the casino dealer's opening line (2,000 for -10, 5,000 for -25 relation; repaid 3,000 /
  7,500); gang squads in their towns stop a debtor and demand the money; broke or refusing: the debt grows and they beat
  him; every line needs "Big Darkbrow is alive".
- Passive signs and the unproven list: docs/modules/data/stream-debt.md.
- Next, each after a lore check or a proven lever: a messenger at the end of a term, NPC borrowers through a runtime owner
  (gangs and caravan bosses borrowing from the bank or the house, defaults paid by bounty and beating as for the player),
  a successor taking the Blackshifter book under a gang fate, debt slavery if the slavers' lore supports it.
