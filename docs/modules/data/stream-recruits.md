---
name: stream-recruits
kind: data
pillar: P4
status: on
switch: "rules/recruits.json enabled, and audit.enabled / coverage.enabled / contracts.enabled / ladder.enabled"
files:
  - "tools/streams/recruits.py"
  - "rules/recruits.json"
  - "tools/test/test_recruits.py"
  - "docs/ideas/recruits.md"

depends_on: ["stream-fix"]
last_verified: 2026-12-01
---
# Stream recruits

Concept and numbers: docs/ideas/recruits.md. Called by fix.build after astartes (bar_caps ran before). Data only: no runtime call,
no per-state script. Fixed sids 826000-826499 in KMM_Fix.mod (band b from 826000 + (b-1) x 160). Test: tools/test/test_recruits.py
(one run on the real merged data).

## Purpose
- The strong cost what they are worth: mod unique recruits of skill 50 and more pay a band price on the lines that already ask money.
- More people can be talked into joining after a defeat; one hired captain more; an audit of who sits in bars of which owner.

## How it works
- audit (R9): join-capable characters of `bar squads` and `residents` of every placed town record, owner and race, matched against
  the race treatment table; rows to build/recruits_audit.json when the build writes. No move.
- coverage (T5): reachable non-unique, non-slave characters of NPC classes 1, 2, 3, 4, 5, 8 without a RecruitPrisoners or ThanksChumbo
  package take the most common package set of covered characters of the same race, class and faction, else race and class.
- contracts (R11): package 5463 (mercenary shop, 24/48/72 hour contract) on the `dialog leader` of Mercenary patrol (DCR) 4998350
  (a late record of Reactive World, edited like the Astartes union).
- rivals (T11): names of reachable mod unique characters (join action or the hire dialogue 5464, vanilla-file uniques left out, clones answer for their original) to build/KMM_Conductor/recruit_uniques.json for KMM_RecruitRace; counters recruits_rivals_join / hire / names.
- ladder (R8): bands 50 / 70 / 90 combat, factors 2 / 3.5 / 5, cap 100000. A band copy of the RecruitPrisoners pay branch (lines,
  dialogues, packages) has every price, PLAYERMONEY threshold and text number scaled; the character's package ref points to it.
  Free joins stay free and are counted; another mod's price is kept and counted. Vanilla uniques are left alone.
- probes (R12, L13): two first-call probes, sids 830200-830299 (switch `probes.enabled`). One player line on the Flesh Broker's opening line
  15 (Twinblades Organ Economy) with the new action record 45 CHOOSE_RECRUITING (zero uses in data; the window is not described in
  docs/vanilla); one on the vanilla slave-trader greeting 18900 with the vanilla action record 18909 CHOOSE_PRISONER_BAIL (43; the five
  legal-system desks have it, a camp slaver does not). Each line also runs a script (kmm_probe_<key>.lua, KMM_Conductor scripts/dialogue)
  that writes one PROBE line through KMM_Probe.emit. No money effect: a bail takes the window's own price. Cost: 0 calls per load or tick, one
  script run when the line is said.

## Sign
- Build counters (kmm_build_report): recruits_audit_towns / rows / mismatch, recruits_rivals_join / hire / names, recruits_t5_added, recruits_t5_donor_faction / race,
  recruits_t5_skip_no_donor, recruits_t5_skip_unique, recruits_contract_squads / late, recruits_ladder_lines / dialogues / packages,
  recruits_ladder_chars_b1..3, recruits_ladder_priced_b1..3, recruits_ladder_free_b1..3, recruits_ladder_other_price_b1..3, recruits_probe_lines / r12_recruiting / l13_bail / skip_missing.
- Probe signs: logs/probe.log lines `PROBE r12_recruiting said` / `PROBE l13_bail said` = the line was chosen and its effect ran next; the window opening and a join (R12) or a freed member and gone cats (L13) show only in the save or the owner's screen. No `said` line while the line was picked = the script did not run; a crash right after it = the effect.
  Real data run: t5_added 316 (232 faction, 84 race), ladder 144 lines, 14 dialogues, 29 packages, priced 41 / 29 / 10, contract 1.
- In a save: a recruit of skill 50 and more asks 20000-100000 (the ladder), a paid recruit and the money gone, `contractjob` on the
  patrol captain's hire, a prisoner of a mod squad that now offers the join after a defeat.

## Unproven
- The band copy of the pay branch in play; DA_TAKE_MONEY on a short wallet; the `AI contract` line of the patrol in a save.
