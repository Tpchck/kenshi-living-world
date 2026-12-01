# Raids on a base and hunger (data)

Rules: rules/base_raids.json. Code: tools/streams/base_raids.py (run by fix.build after turf)
Fixed sids 810000-811999 (pact offers from 811000) of KMM_Fix.mod. Test: tools/test/test_base_raids.py.
Source: docs/ideas/criminal-paths.md section 4 items 8-10 and the answers 1, 3-7 of docs/ideas/synthesis.md. Nothing aims at the player's squad;
the land and the powers' own daily chance start every raid.

## Audit (item 8, read in the merged data)
- 386 campaigns, 245 hostile. By fix.campaign_reach: territorial 119, dialogue 88, chain 75, character 1, unlocked 3; 40 templates; 51 started by nothing.
- The two named paths are live: "Empire Assault Drugbust (dialogue)" is spoken by 65 characters and 48 squad templates (lines "I'll be reporting back to
  headquarters..." and "This will be reported."), gated by "Tengu is alive"; "Swamp Stonerat Protection" is listed by Stone Rats (territorial, 0.3 a day, needs
  "Player is ally of Hounds" = 0 and "Big Al is alive"). Nothing dead there; whether they fire is for a save to say.
- 50 factions list hostile campaigns (the build report writes one line each: `base_raids_reach:<faction> hostile n, started n, territorial n, towns in <regions>`).
  A territorial campaign reaches a base within its range of that faction's towns, so the regions in the line are where it can happen. Hostile campaigns without a territorial
  start (started by a dialogue, a chain or a character instead): Astartes survivors (1), Stone Rats (2).
- Dead links mended (stay unlisted, nothing else started them): Black Dog Visit -> Black Dog; Cloud ninja standard raid -> Black Desert Ninjas; RHN Assault Enemy
  Player new -> Holy Nation Outlaws. Merchant free trader visit (62762) unlinked 01.12: vanilla traders already visit bases. Left dead on purpose: the 8 "--UNFINISHED--" and
  "UNUSED/DISCARD" records, the HN "ultimate" triggers (third-party design, chained from nothing), the Hiver Expansion and Hired Assassins sets (state-gated quests of
  other mods), "Empire hunts player" (aimed at the player alone).

## Pact switches (answer 4)
One reserved state per power ("KMM pact: <name>"; false in vanilla: ally and enemy of the faction at once): United Cities, Traders Guild, Shek Kingdom, Holy
Nation, Dust Bandits. Every territorial hostile campaign of the power needs the state at 0 (29 campaigns in all, cap 60). Inert until the runtime sets the state for
a term (the same ws_set bridge as the turf states); a silent bridge leaves vanilla raids.

Offer to an enemy (R4, rules pact.offer.enemy, sids 828800-828899): the leaders' offer is closed to an enemy of the power, so each power's
named leaders carry a second conversation (dialogue flag "for enemies", condition IS_ENEMY = 1) at a flat price of price_mult (3) times the
power's base price, same term, same paying line and script (`pact_sign`, so the shared pause and `pact_base_skip` / `pact_tax_skip` work
unchanged). Vanilla has no such deal for an enemy. Report `base_raids_offers_enemy 5`. Unproven in game: whether a hostile leader opens
the talk; the sign is a pact signed with `paid` of 3 times the price in the conductor save, and the PAY PROBE line.
One owner of the peace payment: the vanilla tax, tribute, prayer and demand visits (campaign names with tax, tribute, prayer or demand: UC TaxMan chain, Guild TaxMan, Shek Tribute, Holy Prayer, Dust "Invasion with demands") are paid to their own collector and never carry the pact state (rules pact.vanilla_visit_names); the pact buys off only retaliation, revenge and hunt campaigns (UC nobles, Eyegore, elite hunters; Shek Esata; Holy assaults), which vanilla has no payment for. Dropped by this rule: Traders Guild Visit TaxMan. Sign: the test checks that no gated campaign matches.

## Shared pause (ADR 0016 item 20, docs/ideas/demand-ladder.md)
rules/base_raids.json `ladder` (enabled, pause_days 7, pause_min_cats 500) is written to build/KMM_Conductor/base_raids.json `ladder`. Every paying line of ours
(pact, turf toll, debt repayment, Diplo counter, beggar) ends in `KC.PAY.credit`, which keeps the day of the last payment per faction
(`S.paid[fid] = { d, c, w }`). `KC.PACT.held(fid)` is true while a pact term runs or for pause_days after that payment (not for a broken or
gone power): the faction's model raids skip, and a pact power's state is set for the pause too. Report
`base_raids_ladder_pause_days 7`; save: `S.paid` in the conductor state; `pact_base_skip` rising without a pact. The turf
gangs' "KMM pause: <gang>" states (build/KMM_Conductor/turf.json `pause`) are synced the same way; the toll and Blackshifter
collector lines wait on them. A payment under `pause_min_cats` (about the lowest pact price: a 50-cat beggar gift, a 150-cat toll) lifts the wealth but writes no `S.paid`, so it buys no pause (a faction-wide week of peace is not for small change) (stream-turf.md, stream-debt.md).

## Vanilla payments (E11, rules `vanilla_pay`)
The vanilla lines where the player pays a faction collector carry our pay script (a "run lua script" on the line; the same
`payscript.py` kind "faction" as the turf toll), so the cats reach `KC.PAY.credit` and a payment of `pause_min_cats` or more arms the shared
pause. 13 dialogues are listed (UC tax visit and extortion, Taxman 3rd, Traders Guild taxman, Dust tax collector and negotiate, Stone Rats and
Black Dog extortion); the walk takes every line of the tree whose effects take money: 42 lines, 31 scripts (one per faction and sum), fixed sids
828200-828299, no load cost beyond the script items. The Shek tribute talk has no money line in the merged data (the player yields), so it
is not listed. A line says the cats leave only if the wallet holds them (TAKE_MONEY on a short wallet is unproven); a refused line (no cats)
credits the faction all the same. Unproven in game: "run lua script" on a vanilla line (it shares the PAY PROBE). Report:
`base_raids_vanpay_lines 42`, `base_raids_vanpay_scripts 31`; log `pay: <faction> took N cats (script)`; counters `pay_cats`, `pay_n`.

## Hunger (item 10)
Seven regions with 3 or more placed towns and no farm-named town (Skinner's Roam, The Great Desert, Stenn Desert, Ashlands, Bonefields, Okran's Gulf, Border
Zone): "KMM hunger: <region>" (reserved, false in vanilla) gates a copy of the Starving bandit mob in the region's homeless spawns (weights 3-8, at most 3 % of
the biome's total). Without the runtime nothing spawns. Output for the runtime: build/KMM_Conductor/base_raids.json (states, squads, pact states).

## Fences by place (item 9)
Where the culture does not ban Hashish (tiers free and deep) a shop that buys illegal goods buys stolen ones too: 3 shops (2 free, 1 deep); flags only grow.
Report: `fence_stolen_added_<tier>`, `fence_stolen_added_town:<town>`.

## Pact offer (answer 4, data and runtime)
rules/base_raids.json pact.offer: one conversation "KMM pact offer: <power>" per power (sids 811000 + 100 per power in key order), said by the
power's named leaders (rules/gang_fates.json: a state's leaders, a gang's chief; 13 characters). The leader names a price in cats and a term
in days (uc 3000/14, guild 2000/14, shek 1500/14, holy 1000/14, dust 500/7; those are the prices for a small purse: a purse of 1k/5k/20k/50k/100k is asked a tenth of it when that is more, rules pact.offer.bands and band_share, one greeting and paying line per band); the player's paying line needs that much money, takes it
(DA_TAKE_MONEY) and runs the band's script (kmm_pay_pact_<key>_<cats>.lua, written by tools/streams/payscript.py -> KMM_Conductor.pay_script -> pact_sign); "Not now" ends it. Offered to anyone who is not
its enemy; no hint that it exists. The runtime sets and clears the state (docs/modules/runtime/conductor.md). Price and term are written to
build/KMM_Conductor/base_raids.json. Never seen in game.

## Land, chief, outcome (ADR 0016 answers 1-3; rules land.max_far 20000)
Read in the merged data, nothing doubled. The engine measures a territorial campaign's range near/far from its own faction's towns, so the land
decides who raids a base: 71 ordinary hostile territorial campaigns (range far 20 km or less) and 26 wider ones, all 26 gated by a world state (event
revenge, rescue, kidnap after Phoenix, hive wars). A wider one with no state would have its range far cut to max_far (counter `land_wide_ungated`, 0 now).
Gang raids (40 campaigns of the 18 gangs) are gated on the chief by gang_fates (ADR 0014): needs "chief is free" and "not gone", the revenge for a dead
chief waits for the successor ("led"). Outcome: winners carry goods and prisoners, the beaten return by the vanilla phase packages and the victory/loss
chains; the pact gate, the relinks and the gang gates only add world states, the test checks that no outcome field (victory/loss trigger, squads to use,
ally trigger) is written by this stream.

## Runtime items (no data lever)
- Wary robbed shop (item 9): done in Stock (docs/modules/runtime/stock.md, "Wary robbed town").
- Pact (answer 4): done, see above.
- Hunger (answer 5, item 10): measure a region's food (Stock food level, farm output) and set or clear "KMM hunger: <region>"; no vanilla state says it.
- Outcome of a raid persists (answer 3): a counter by faction and base written when a raid campaign ends; lever: campaign victory/loss triggers are vanilla,
  the record of them is the runtime's (reserved states per faction, or its own save table).
- Raiders of the base's own land (answer 1), outcome (answer 3) and the gang chief (answer 2): see "Land, chief, outcome" below; nothing new is written.
- Cultures judge forbidden buildings (answer 7): only the Empire has the "sees illegal building" line chain (plus one third-party line); one per culture is new
  dialogue content, a lore-check and a campaign each, left for its own batch.

## Passive signs
- In the build report: `base_raids_relinked 4`, `base_raids_pact_campaigns`, `base_raids_hunger_regions 7`, `base_raids_land_raids`, `base_raids_land_wide_event`, `base_raids_land_wide_ungated` (0), `base_raids_gang_raids` and `_gated` (the second counts in the real build, after gang_fates), 50 `base_raids_reach` lines, `fence_stolen_added_*`.
- Report: `base_raids_offers 5`, `base_raids_offer_leaders 13`; Gov line `pact` (signed, active, expired, broken, void, set, refused).
- In a save: a Black Dog or Black Desert Ninjas raid or visit squad near a base; Starving bandit mobs in the seven regions only while the runtime has set the
  hunger state; campaign instances of listed factions in WAR_SAVESTATE.

Note (29.11): the hunger part of this stream is switched off (rules/base_raids.json hunger.enabled=false): hunger robbers and the
stolen-goods flags have one owner each (living.json frontline.hunger, fence_cash.stolen, commit fd130d5). Read the hunger and fence
lines above as the unused alternative.
