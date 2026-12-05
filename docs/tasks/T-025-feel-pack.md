---
id: T-025
status: installed 2026-11-27 13:55 (main c8ce7b9); signs wait for a session
block: playtest word 27.11: deepen and tie together the two vanilla levers, fighting and trade
decision: docs/decisions/0001, 0005, 0007
install: done as one batch
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-025. Feel pack: fighting and trade tied to what happens in the world

## Done
- News only from events: "mine opened" and "settlement founded" are not told (nothing happens in the world behind them),
  also not in the Nemesis chronicle messages.
- Lost caravan: the destination is short of that cargo for 10..14 days, price x1.3 inside the old bounds, one piece of news
  per mark; the rumour names the nearest town and the side of the road, and who is said to be behind it (nobody when the
  player was at the wreck without an ambush); the shortage news travels faster.
- Gangs: while a racket lasts, food and luxuries cost x1.1 in the town; a leader falling without an heir sends the
  replacement to a neighbour gang with news; the bounty rumour says where the outlaw was seen.
- Trade: traders speak of shortage and plenty in all eight categories; two trade cultures pay x2 for six rare technical
  items; price gradient for "empire lawless" and "empire but more worldly" (not in Flats Lagoon, it has its own culture);
  six more towns send caravans.
- Fighting: Mercenary Guild, Bounty Hunters, Manhunters, Slave Traders and Iron Company flee at 0.4 / 0.6 instead of
  never; a limb with a heavy stat penalty is priced down by its mean penalty, not below half.
- Player texts: one cleaning pass for event texts (articles, spaces, unreadable names; Cyrillic stays), herd lines,
  neutral pronouns; tools/test/test_texts.py.
- Tools: campaign vault after every session, check of changed third-party mods, health line with a trend, chronicle of the
  unseen world and install signs in tools/session_report.py.

## Open (from the reviews, not fixed)
- A caravan lost in sight gives two news ("never arrived" and "a caravan to X"); the loss is handled in two places
  (conductor and the stock model branch with to_sid, which never fires). One owner.
- The scatter news is told when the leader falls; the replacement may not be born. Tell it at birth.
- Expired shortage marks are dropped only when the town's price is read.
- [?] The rare-item premium probably raises the buying price in the same towns too.
- [?] Flee ratios in a running campaign: no such value in the save, so the data value should apply; not seen in game.

## Acceptance signs (passive)
- debug.log: "TGM town ... stock changed" with "!" (shortage) or "|R" (racket) in the signature; stat lost_short in the save.
- rumors.log: a lost caravan with "near <town>"; trader lines on med, armor, drugs, luxuries or scrap.
- chronicle.log: no raw record ids, no "of The", no "<Kind>s herds".
- A save after fights: mercenaries or slavers who broke off; limb prices in a vendor list.
