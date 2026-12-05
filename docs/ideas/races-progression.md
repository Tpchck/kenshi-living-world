> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Races and character progression: ideas (brainstorm of 29.11, playtest word)

Tags: [data] read through the build's loader (tools/build `Ctx`: the merged source chain, KMM streams not applied, not
re-checked in build/KMM_*.mod; counts that follow reference chains are upper or lower bounds), [doc] from the repo's
docs, [guess] not checked. Nothing here is built. Gate = the six steps before the engine (described, placed, not already
there, not refused, whose side, own system) plus the engine step; "open" names what is missing. Any idea that puts a name,
motive or relation into the game needs the lore check first.

## Facts this front starts from
- [data] 1966 RACE records. Rare links: `personality` 2 races, `natural armour` 5, `backpacks` 35, `special food` 113,
  `limb replacement` 197, `AI Goals` 362. `buy value` is the default 100 on 1743.
- [data] 2173 CHARACTER records: `wages` above zero on 552, `unique` 618, `starting health` 51, `robot limbs` 427,
  `personality` 758, `unique replacement spawn` 36, `death triggers` 1 (Oni).
- [data] 444 unique characters sit in placed squads and carry dialogue with a join action somewhere in its tree. Combat
  ((attack + defence) / 2 of the STATS link, else `combat stats`): 164 below 15, 54 at 15-29, 70 at 30-49, 61 at 50-69,
  95 at 70 or more (27 of the 95 from vanilla files). In 184 no take-money action was found, 78 of those at 50 or more.
- [data] 157 NEW_GAME_STARTOFF records; the Castaway is the only one shown [doc, modules/data/stream-castaway.md].
- [data] Dialogue action 27 (merge with similar squads) and 45 (choose recruiting) are used by no DIALOG_ACTION.
- [doc] Joined members draw no wages and have no morale or loyalty; bar hires do not refresh (vanilla/ref/economy-base.md,
  "Recruitment", "Squad limits").

## Peers, rivals, veterans

### R1. Peer warbands: other nobodies who started like the player
- Loop / notice: P1, P4. Small weak bands in rags walk the same bars, ruins and corpse fields, fight, lose people, and the
  survivors are met again better armed.
- Exists: concept ("one squad among many"); stream `rivals` clones prospector squads with off-screen long patrol and adds a
  bar (rules/streams/fix.json `rivals`); [data] the hidden starts carry ready squad make-ups (races, kit, relations).
- Lever: data (squad templates cloned from existing drifter/scavenger squads with start-like make-up, homeless biome
  weights, bar link). Persistence and growth: Traces registry (flag proven, survival mixed [doc, engine/npc-control.md]).
- Risk: save growth with persistent squads; must be fixed biome weights, never a spawn tied to the player. NPC side.
- Sign: kmod: the same named band present in two saves days apart, in another place, with changed members or gear.
- Gate: passes 1-6 (extends `rivals`, do not add a second owner); engine open: survival of persistent squads. [data][doc]
- Effort M. Value 5.

### R2. Beaten bands go home to refit
- Loop: P1, P3. A broken squad walks to a town, sits, treats wounds, picks up its leader and comes out again instead of
  wandering on with one cripple.
- Exists: [doc] vanilla AI package RETREAT_AND_REFRESH (squad not intact, go home, medic, pick up leader) is used by no
  SQUAD_TEMPLATE (engine/squads-ai.md); [data] one dialogue contract uses "Retreat and refresh" (crab raiders).
- Lever: data (add the package to named, veteran and elite templates). No script.
- Risk: a package that never leads back leaves the squad parked; overlaps the retreat item of
  check/npc-connections.md (one owner). NPC side.
- Sign: a damaged named squad in a bar or its home town in a save.
- Gate: open 1 (what a beaten squad does next is not described, map open list) and engine (package effect unseen). [doc]
- Effort S. Value 4.

### R3. Survivors of off-screen fights grow
- Loop: P4. A rival that won fights out of sight is measurably stronger when met.
- Exists: Nemesis `pg` record and outlaw names (modules/runtime/nemesis.md); Veterans pool; vanilla growth only while loaded
  [doc map: NPCs follow the same growth rules]; off-screen growth [guess: none].
- Lever: runtime on the next load of a persistent squad: `xpStat_eventBased` or a bounded skill write per recorded win
  [doc: bound; meaning of `amount` unmeasured; written fields persist]. Off-screen outcomes must come from engine reads
  (members lost, `lastGuyWhoDefeatedMe`), not from a model roll.
- Risk: runaway stats; cap per week and per squad. Growth follows the rival's wins, never the player's strength.
- Sign: kmod: a rival's combat skills higher than its template after its recorded wins.
- Gate: passes 1-6; engine open (first-call probe, before/after on one NPC). [doc][guess]
- Effort M. Value 4.

### R4. Remnants join each other
- Loop: P3. Two broken bands of one faction become one; the world stops filling with lone limpers.
- Exists: [data] dialogue action 27 has zero uses; remnant squads by boss state (check/our-changes-vs-map.md C21).
- Lever: data (monologue between allied squads with the action, gated on being outnumbered or few).
- Risk: the action's behaviour is unknown; a merge could move a unique or the speaker into the wrong squad. Must exclude
  the player faction. NPC side.
- Sign: a squad in a save holding members of two templates.
- Gate: open 1 and engine (never used, never seen). [data][guess]
- Effort M. Value 2.

### R5. Rank shows on the body: metal limbs on old hands
- Loop: P3, P4, tone (bodies replaced by metal). Veterans and gang leaders carry a prosthetic; the better the rank, the
  better the grade; the limb is loot and prey for the harvest rules (ADR 0013 stage 5).
- Exists: [data] `robot limbs` on 427 characters; veteran templates with a negative limb value (modules/runtime/veterans.md).
- Lever: data on veteran and remnant clones.
- Risk: low; economy of looted limbs (cap by place and rank, ADR 0004). NPC side.
- Sign: kmod: veterans in bars wearing limbs.
- Gate: passes. [data][doc]
- Effort S. Value 3.

### R6. The saved remember: debts, not only grudges
- Loop: P3, P4. Someone the player's squad bandaged or freed is met again: a greeting, a short escort, a cheaper price to join.
- Exists: Nemesis keeps memory for enemies only; native long memory through `KMM_Native.remember_lt`; engine tags FREED_ME and
  MY_LIFESAVER [doc, items-trade-dialogue-saves.md]; [data] vanilla "You saved my life!" gives a 3 h bodyguard (189 speakers)
  and ends there; Deeds already sees first aid and rescue.
- Lever: runtime (Deeds event -> memory on an existing persistent character) plus data lines gated on the tag.
- Risk: the tag condition link to dialogue is unverified; no new squad may be made for the player. Offers to the player's
  squad (a joiner) are player side: ASK ALONE for the join; the memory and talk are NPC side.
- Sign: kmod: an NPC memory tag toward a player character; debug.log line from the deed.
- Gate: passes 1-4, 6; 5 ASK ALONE for recruiting; engine open (condition link). [data][doc]
- Effort M. Value 4.

## Recruits and hiring

### R7. Free Astartes should be earned
- Loop: P4, P5. The strongest people in the world are not picked up like stray hands.
- Exists: [data] 16 unique Astartes join-capable characters in placed squads, all 70+ combat, 15 with no take-money action;
  their dialogue is gated on "is imprisoned", "in locked cage" and a tag, so most are free for opening a cage; 14 sit in
  town squad lists. ADR 0006: the WH layer is rare and remote.
- Lever: data: first read how guarded each cage is; then guard strength by place, or a condition on the join line. Nothing
  scales to the player.
- Risk: changes whom the player can recruit: ASK ALONE. Astartes strength itself stays (refused: weakening).
- Sign: kmod: guards present at those camps; the recruit still caged until they are beaten.
- Gate: open 1 (camps not described in docs/vanilla) and 5 ASK ALONE. [data]
- Effort S-M. Value 4.

### R8. One recruit ladder: price and condition by rank
- Loop: money sink and growth through risk (ADR 0010 "strong recruits for sale beat rank and place").
- Exists: [data] the 444 spread above; [doc] vanilla prices are unrelated to skill; price is the static take-money value on
  the line; bar caps already cut gear, not people (tools/streams/bar_caps.py).
- Lever: data stream: audit table (recruit, skill, price, place, condition), then a rule for mod recruits only; vanilla
  uniques left as they are.
- Risk: join trees are complex; a wrong edit can offer a join without payment. Player side: ASK ALONE.
- Sign: build report; in a save, a paid recruit and the money gone.
- Gate: open 5 ASK ALONE; verify first how many "no money action" cases are really free (conditions, other scripts). [data]
- Effort M. Value 4.

### R9. Recruits belong to places
- Loop: P5, M "race and relations decide which regions are open". Who sits in a bar says where one is: no Skeleton for hire
  under the Holy Nation, a town that changed owner offers the new owner's people.
- Exists: race treatment by faction (vanilla/ref/places-creatures.md section 9); town variants of captured towns (stream elite
  `own_ws`); survivors in nearby bars (living `bars`).
- Lever: data: report of race and faction of join-capable squads per TOWN record and variant, then move mismatches.
- Risk: removing a unique from its only bar loses him; keep every unique placed. NPC side, but shifts player supply.
- Sign: gear-map-style build report; bar squads in a captured town in a save.
- Gate: open: the audit (no mismatch is proven yet). [guess]
- Effort M. Value 3.

### R10. The world hires the mercenaries too
- Loop: P1, P2. Caravans, traders and towns under pressure hire idle mercenary squads; the captain in the bar is sometimes
  away; hired guards are met on the road.
- Exists: RecruitRace mercenary watch uses `setContractJob` (assignment and expiry PROVEN, log 15.11, contract in the save;
  following the employer not observed) [doc, engine/npc-control.md].
- Lever: runtime (conductor picks an employer after a real loss or raid); data dialogue between NPCs as the fallback.
- Risk: the contract package may stand still off screen; cap concurrent contracts; never pull every captain from bars.
- Sign: save: `contractjob` on a mercenary squad whose giver is an NPC; later both in one place.
- Gate: passes 1-6; engine open: following and off-screen travel. Own owner: do not duplicate RecruitRace. [doc]
- Effort M. Value 4.

### R11. Hire contracts where they are missing
- Loop: money sink; escort as a way to survive dangerous land.
- Exists: [data] "mercenary shop" contract (24/48/72) is carried by 11 characters; a steel mercenary captain has his own; a
  "bodyguard for hire" dialogue was found on no character (it may hang on a faction or squad, unchecked).
- Lever: data: attach the existing contract package to captains of factions that already field hired squads.
- Risk: a new offer to the player: ASK ALONE; contract price balance.
- Sign: a contract in the faction events list; `contractjob` in a save.
- Gate: open 3 (read vanilla coverage by region first) and 5. [data]
- Effort S. Value 2.

### R12. A flesh broker with a list
- Loop: people as goods (ADR 0009); a bar or slaver broker offers a choice of hands.
- Exists: [data] action "choose recruiting" has zero uses; [doc] it is a window action next to the slave buying ones.
- Lever: data test dialogue on one slaver or mercenary vendor.
- Risk: unknown window, possible crash; player side: ASK ALONE.
- Sign: the window opens and a member joins (save).
- Gate: open 1 (not described), 5, engine. [data][guess]
- Effort S. Value 2.

## Races

### R13. The world notices the Astartes
- Loop: P2, tone. Six giants walk the Flats Lagoon; race-gated speech and reactions treat them as what they are.
- Exists: [data] 248 dialogue lines gate on a human target race and 297 on the speaker's; none of the target lines found
  names an Astartes race (`race_link` excludes them); 191 of the human-target lines have no effect, the rest include talk
  triggers and chase attacks; one race group "Human" contains an Astartes record.
- Lever: data: decide per line family (guards, slavers, starving, religious) whether Astartes count as human, as something
  feared, or as hunted. No invented stances: lore check against faction data.
- Risk: changes how every faction treats the player's squad, including who attacks: ASK ALONE. Unknown: whether any lines
  fall through for a race that is in no list (guards silent or hostile) [guess].
- Sign: playtest sees the lines; save relations unchanged unless chosen.
- Gate: open 1, 5, lore check. [data]
- Effort M. Value 4.

### R14. Price of a body by race
- Loop: people as goods; slaver profit differs by captive.
- Exists: [data] `buy value` default 100 on most mod races; vanilla sets 50-400 and Fishman 10; value formula
  (Str + melee + Dex) x value / 100, capped 1000-20000 (vanilla/ref/places-creatures.md 9).
- Lever: data: give mod races the value of their vanilla base (the race-link tables already know it).
- Risk: player's captive sales change (economy, mild). Sign: sale price in a save.
- Gate: open: which formula the engine uses (marked unverified in the ref). [data][doc]
- Effort S. Value 2.

### R15. People with characters
- Loop: P3. Rescued, bought and robbed people answer differently: thanks, flight, betrayal.
- Exists: [data] 66 PERSONALITY records, linked on 758 of 2173 characters; the personality condition is among the most used
  (4769 condition records); race-level `personality` is used by two races only.
- Lever: data: weighted personality on templates (or on races as the bulk lever) for those without one.
- Risk: overriding a default the engine already assigns (unknown). Mostly talk, so low priority. NPC side.
- Sign: save: traits on spawned NPCs.
- Gate: closed 02.12: a character without a link carries a rolled tag in saves (163 of 163), see vanilla/ref/npc-behaviour.md. Vanilla; no data change. [save]
- Effort S. Value 2.

## Growth

### R16. Read growth from saves
- Loop: infra for P4; ADR 0012 names the sign (squad combat skills per game day against nearby gangs) and the P4 sign is
  unread.
- Exists: tools/save_report.py, tools/session_report.py, kmod.
- Lever: a block in the session report from the saves on disk. No game change.
- Risk: none to the game. Sign: the report prints skills per day for the squad and region.
- Gate: passes (a tool; only as its own task). [doc]
- Effort S. Value 4.

### R17. Training yards against risk
- Loop: ADR 0010 "training buildings beat risk": growth should come from fights.
- Exists: [data] 42 training-named buildings, output rate 10-32, including strength, dexterity and defence stations from a
  third-party mod; vanilla dummies stop at 16, turret and thief boxes at 31 (vanilla/progression-and-races.md 8).
- Lever: data caps or research cost on the added stations.
- Risk: the player's base and own squad: ASK ALONE. Sign: save: skills stop at the cap.
- Gate: open 5 ASK ALONE; confirm those stations are buildable in game. [data]
- Effort S. Value 3.

### R18. Deaths of the famous move something
- Loop: P3. A mercenary captain, a famous wanderer or an elite commander dies and a state, talk or patrol changes.
- Exists: [data] `death triggers` used by one character; boss states, aftermath and arrival rows cover leaders (C21);
  Fates owns model heroes.
- Lever: data trigger or world state on a short list of non-boss uniques.
- Risk: trigger behaviour unchecked; must not become an heir to a dead boss (refused) or duplicate aftermath. NPC side.
- Sign: the state in a save after the death.
- Gate: open 1, engine (what a death trigger references), lore check. [data][guess]
- Effort S. Value 3.

### R19. Services survive their keeper
- Loop: P1. The only man who sells hire contracts in a camp dies; in time another stands there.
- Exists: [data] `unique replacement spawn` on 36 characters.
- Lever: data on service roles only (captains, bar fixtures), never leaders (heirs refused).
- Risk: revives roles world states expect dead. Sign: save: a replacement in the same squad.
- Gate: open 3 (does the engine already refill these squads) and 1. [data][guess]
- Effort S. Value 2.

## Checked and set aside
- Wages, morale, loyalty, desertion for the player's squad: vanilla has none, no safe lever is known (direct ownership
  changes from Lua are rejected as unsafe [doc]), and it is the player's own squad. Only on the playtest word.
- Hunger, healing, limb decay by race: game settings (refused for balance). `special food` lists hold records named "test"
  [data]; whether that does anything is unchecked.
- Heir to a dead boss, scaling or spawns for the player, surrender or mercy: refused (decisions/README.md).
- Character-creator race list and the Astartes part health: already decided and built (ADR 0008 amendment 2).
- Rivals taking bar recruits: RecruitRace exists; its squad transfer has never run (engine/npc-control.md), so prove it
  before extending.

## Rank
1. R1 peer warbands (5, M): the missing half of "one squad among many".
2. R10 the world hires mercenaries (4, M): proven assignment lever, visible NPC behaviour.
3. R2 beaten bands refit (4, S): an unused vanilla package, data only.
4. R3 rivals grow from their wins (4, M): makes Nemesis and veterans a growth loop.
5. R7 earned Astartes (4, S-M, ask alone): the cheapest large power gift in the world.
Then R6, R16 (read the P4 sign before tuning growth), R8, R13.
