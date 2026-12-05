> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Law and rank: cage deaths, guard bribes, mob justice, snitches, ransom, service rank (batch 2b)

Rows L12, L13 and W14 of the synthesis second pass (docs/ideas/synthesis.md; sources law-crime.md items 10, 11, 14, 16, 19;
cages-and-beasts.md for what L12 already built). Decision basis: playtest word 30.11 (ADR 0016). Fixed sids 819100-819299 of
KMM_Fix.mod (819000-819099 are the `wardens` row; nothing in rules/, tools/ or docs/ uses 8191xx or 8192xx).
Everything below was read in the merged data of the build (kmod, 30.11); "[?]" marks what no data or earlier sign proves.
Status in one line: L12 kill BLOCKED, L12 beating optional; L13 bribe, mob, snitch go (small); ransom last and behind a probe;
W14 cannot start before the rank-line read, which is done below: no line raises the two powers' rank, so the raise is new.

## Decisions after the lore check (they override the sections below)
- Dropped: guard bribes (the Holy Nation offers 52700, 52826, 52733 and the Shek offers 9553, 9560 exist in vanilla and their
  guards refuse with a seizure and a bounty, 9566 and 52879: the refusal is lore; the Empire bribes already, its malnourished gate
  1533542 included; slaver camps have no town gate), L12 kill and beating, snitches, thieves' guild cover, ransom.
- Built, row `mob`: package "KMM witness of a theft" (sid 819100) holding only the vanilla vigilante thief dialogue 16200 on
  event 43 (its lines raise the crime alarm and arrest). It goes to the "(malnourished)" squad copies of __world reactions
  Slavers.mod that are civilians, shop and bar staff, storehouse or farm (name filter) and have no dialogue squad of their own;
  Shinobi Thieves squads and every squad that already has a package are skipped. Towns of those copies in the data: Bark,
  Brink, Clownsteady, Heft, Heng, Sho-Battai, Stoat, Trader's Edge. Manhunter Base is not among them and there is no poor swamp
  variant in the data: neither is touched. No Holy Nation or Shek part. A leader without a leader dialogue gets it as well.
- Built, row `rank`: a new build mechanic, not a lore fact. DA_INCREASE_FACTION_RANK +1 (one own effect record, 819240) is added to
  every reply line that holds DA_PAY_BOUNTY and is reached from Police Sergeant, Police Chief, Levi Police Station Tower or
  Inquisitor homestation stay (the lines are shared by those roots). Read and lowered since 01.12 (stream-living.md: `rank` lower and
  pass, `street.rank_pass`). No Shek rank (it has none in the data).
- Unproven: the cap. The data has no cap field; the engine is expected to stop at the faction's `num ranks` (Holy Nation 5,
  so "Hero of Light" would stay out of reach; United Cities 8). The shared lines also serve the Police faction and Levi Ronin
  (1 rank each): what +1 does there is unknown. Also unseen: that action 35 lands on the speaker's faction from a Holy or
  police speaker, and the arrest between NPCs for mob.
- Signs: a thief caged in a poor United Cities town; `playerRank` of the Holy Nation or United Cities above start in a save
  after a hand-in; counters `liv_mob_squads`, `liv_rank_lines`.

## L12 Holy cages kill after a delay; keepers beat captives

### The delay gate: read, none exists
- Task records (AI_TASK) hold four fields only: `classification`, `ending`, `enum`, `targeting` (476 records). Package
  records (AI_PACKAGE) hold the signal function, the unloaded function, `clears existing jobs`, the goal lists (each goal an
  hour from, hour to, weight) and `inherits from`; `start time` / `end time` appear on one package. No field of either record,
  no condition and no world-state link counts days in a cage. The weight is a draw per decision, the hour window is a
  clock hour: neither measures how long somebody sat in the cage.
- The kill task is vanilla: 2721 "Cannibal kill random prisoner when full" (enum 135, "kill a random cage occupant"), held by
  Cannibals at home 2677, lab 50606, wizard 50607, skinbandits THRONE 66542 and four mod packages (Work, Protect, Capture 97076;
  patrol town 24hr + capture 97078; both at weight 200 in Dialogue.mod). Its name says "when full": the engine's own gate of
  the task [?], not a field. The eating task 97900 (enum 282, the "measured rate" copy) is the only pace-aware cage task.
- Result: the delay cannot be had from data. KILL on a Holy package would take a captive at the first decision, the
  player's rescue targets included, which closes the rescue (the condition set in the batch note). L12 kill is BLOCKED, as
  cages-and-beasts.md already says; this doc does not reopen it. A runtime delay (Lua remembering when a captive entered a
  cage) is a different mechanic and needs the owner's word and a probe.
- Lore: no Holy Nation or Shek package or line in the data holds a cage-death task or an execution line [data]. "Heretics
  put to death" is therefore not backed by game data; the Holy Nation line in the data is the other way (Rebirth labour
  camp; the inquisitor jailhouse line sells bail, 49676).

### Beating
- BEAT_CAGE_OCCUPANT (enum 196): two records, "beat a random cage occupant Bugmaster" (14-Bugmaster Lab.mod) and
  "beat cage occupant" (1535292); users: package bugmaster 51373 at hours 12-13, weight 15, and one story mod package.
  No vanilla keeper holds it. Pace limiter in data: the hour window only. Whether the task runs at all is unseen.
- Keepers of the cages are camp or garrison squads (Cannibals at home, "Rebirth Cage Warden" of Kaizo), not town residents:
  the town stream does not own them, so if built it extends the `wardens` row of living, not town.py (the batch note's
  stop rule). It hits the player's caged people the same (ADR 0013).
- Position: not built. It adds a harm over eating (done, 97900) that the data cannot pace; a beating may kill. Reopen only on
  a playtest word, as a one-hour window (12-13, weight 15 as the only user does) on the `wardens` row, with a lore check.

## L13 Law at street level (five items)

### Bribe (LC11)
- The bribe is real data. Dialogue 6697 "Drug bust bribe" sits on package 9660 "Empire Gate Guard" (event 1, gate
  halt); the bribe reply 6699 / 6700 has the money child 6702 with DA_TAKE_MONEY 2000 under DC_PLAYERMONEY > 2000, and a
  second child 9479 that arrests when the guard has personality tag 1 (honorable). A guard with another tag takes the
  money; whether the 2000 buys passage is the following reply (53609 / 6708, no effect). Package 9660 is on 6 Empire
  gate templates, also "Empire Gate guard (malnourished)", Bark Harbor Gate, Tenka gate samurai: the bribe already works
  at Empire gates of the poor variant. The rest is not there: 5 other gate guard packages (Holy Nation, Shek, Dead Cat,
  slaver, Reaper) have no bribe, and the 58 gate templates without a dialogue leader nothing.
- "Bribe guard intruder shoo --DISCARD--" (42197, a monologue on squad size above 3 and 1000 cats, "Leave!") is referenced by nothing
  and is a discard of the author; "traitorous shopguard bribe" (4999621) only in an unused test package.
  "UC extortion rogue" (61129, 60587) is the opposite lever: Empire guards demand 2000 (DA_FOLLOW_WHILE_TALKING 16 with 2000)
  at an illegal building, a visit, hemp. It is vanilla on 3 packages (Empire Scout, City Guard, police).
- Plan: one own dialogue "KMM guard bribe" on the Holy Nation, Shek and slaver gate-guard packages only in the poor variants of
  their towns (the malnourished and swamp squad copies, named with the suffix; 40 templates carry it): the guard line
  with the same DA_TAKE_MONEY child, a money amount from the bounty tier of the player, none for the honorable tag 1
  (they arrest, as 9479). No new tag, no new action: all copied from 6697. A repeat limit of one week per speaker keeps the
  loop from becoming a toll. It adds a way out for the player: the lever is the player's own coin (ASK ALONE from the
  synthesis is met by the playtest word of ADR 0016 "prefer more possibilities to bans").
- Proven: the lines exist and their action values (data). Unproven: that TAKE_MONEY pays the guard off with no other
  effect, that the bribe cancels the check, and that no bounty is added.

### Mob justice (LC14)
- The vigilante dialogue package 16181 "Npc TOUGH Vigilante Law 3" holds 12 dialogues, among them thief 16200 (event
  43), assault 16182 (41), looter 16225 (42), spots bounty 16204 (44), imposter 16231 (34); 41 users in the merged
  data: Ninja Guard (9 characters), Shop Guard, Outlaw gate and barracks guards, Rebel Captain, Vigilante Chief, rebel
  farmers, Rebel Swordsmen bands, Gunworks Guard, Arc and others. So rebels and outlaws already police their own streets.
- Plan: put the package in the `dialog squad` of the resident squads of the malnourished and starving variants and of
  the swamp-town residents (squads whose own dialogue package is the plain civilian one), through a copy of the package
  inherited from theirs (`inheritsFrom`: the same pattern as Shop Guard 14354 and Indie faction guard 42081 use), so a
  resident keeps his lines and gains the witness lines. The thief line condition (16200) is `not imprisoned`, `not KO`, `in
  range` of the target, not in combat: the same for the player. A player who steals in sight of them is hit: the batch
  note names it (the player's crimes there gain a reaction). Chain brawls: one at a time and one week repeat per line come
  from the vanilla dialogues.
- Unproven: the arrest between NPCs (the road_hunters row has the same [?]); sign: a thief caged in a lawless town.

### Snitches (LC16)
- Who snitches: "Informant" (1076, social lives UC mod) has no dialogue package; he sits in one squad of the UC that carries a Russian name in that mod (Talkers)
  bar squads. "Snitch" (Bounties Galore, 1536645) is a slave of the Rebirth cage guards with the base slave package. No vanilla
  character is a snitch. The event of an informer's look at a wanted man is 44 (bounty spotted), the same as our road_hunters
  leader line: effects CRIME_ALARM 33, optionally ASSIGN_BOUNTY.
- Plan: one own package on Informant (a record override of the character's `dialogue package`, in our layer) with the event 44
  line; bar patrons of the Empire and Holy bars cannot be chosen on data (no tag marks an informer): barmen and the Informant
  only. Chance low, repeat one week, condition bounty actual above 4000 on the target (the street tiers), speaker not in combat.
  Alarm raises the town guards; an arrest in the bar is the sign.
- Position: small and only one character in the whole data; it is a seam, not a loop. Built only as an extension to street
  (one dialogue with the tier conditions) if the lore check passes it.

### Thieves' guild cover (LC19)
- Already there. The vanilla "Territorial thug" dialogue 9851 carries `DC_FACTION_RANK < 1` on the target and the bully
  line 9852 (OI!, action 16) fires only below rank 1: a Shinobi rank (Genin 1, Chunin 2, Jonin 3, rank 0 Nobody) turns the
  bully off. Thug hunter lines (action 17) are held by Territorial Thug 7, Lucy 6, "Four Teeth" Milton 5, UC town racists
  (malnourished and strong copy) 3 each: the racist copies carry no rank condition. Item dropped for the gap that
  exists: only if W14 gives UC rank, the racists could take `RANK < 1`; that rides on W14, no extra record.

### Ransom (LC10), last and probe-gated
- Bail window: action 43 CHOOSE_PRISONER_BAIL on 5 lines: the Police Sergeant, the Inquisitor Zeno / holy jailhouse
  (49676), the Shek bounty desk, the Guild of Surgeons Prison Captain, the Levi police tower. All five factions have a
  legal system [data: eight systems; Mongrel, Flotsam Ninjas, Anti-Slavers, Shinobi Thieves, Swampers none].
  Condition 7 IMPRISONED_BY_TARGET has 35 records, used by the captives' own lines (Starving Vagrant, Mysterious Wanderer,
  Grass Pirate, Oni, Escaped Servant).
- Plan if probed: a boss talk line of living `slavery` carrying action 43 under condition 7 on a squad member
  that sits in the boss's cage. Unproven: the window lists only prisoners of a legal-system building; a cage of a camp
  (cannibals, raiders) may list none: needs one probe line on one boss, then data. BLOCKED until a probe; it is the
  last item and may stay unbuilt; its sign is a freed member with money gone in a save.
- Probe line (02.12, stream recruits, probes): action 43 on the vanilla slave-trader greeting 18900 (a camp slaver, no legal system); sign
  `PROBE l13_bail said` in logs/probe.log; what the window lists stays unproven until seen.

## W14 Service raises rank in the great powers

### Rank-line read (done)
- Titles in data (FACTION records): United Cities 8 ranks (Foreigner, Obedient, Conscript, Soldier, Corporal, Sergeant,
  Captain, General) and 6 negative (Trouble-Maker, Petty Criminal, Criminal, Notorious Criminal, Terrorist, Enemy of the
  State); The Holy Nation (also the copies of two mods) 5 ranks (Convert, Approved Trader, Initiate, Faithful, Blessed,
  Hero of Light) and 5 negative (Malcontent, Heathen, Skeleton-Lover, Skeleton in Disguise, The Devil); Shinobi Thieves 3
  (Genin, Chunin, Jonin; Nobody at 0; Traitor, Enemy negative). Shek Kingdom, Traders Guild and 295 other records have an
  empty title (`num ranks` 1): no rank. The `rank` word as guide (factions-world.md 3: "Dialogue raise faction rank adds 1")
  is a player-guide statement.
- Raise action 35 INCREASE_FACTION_RANK (value in the effect reference, 0 or 1): 13 action records, 12 lines: Shinobi
  Thief Boss (join, welcome again, and its copy in the Rent House mod), Mr. Habu (Dark Hive, 2), Dr. Rygel Zool (Eternal
  Laboratory), Sultan Shopkeep, Joseph of the Guild of Surgeons (2, spoken by the player), Bandit Variety (1, one orphan),
  the farmer of Great Frontiers. None is a Holy Nation or a United Cities speaker. So: today no line anywhere raises the
  rank of the two powers; the engine may raise it elsewhere [?] (nothing in the data says so).
- Rank condition 10 (63 records): 14 factions' own lines, Shinobi Trader 6, surgeons, Steel Raiders, Thief Boss, Territorial
  Thug and others; none on a Holy Nation or UC line. Form: who 1 (target = the player), compare equal / more / less, value in
  the reference; read against the rank of the target in the faction of the speaker [?]: four Shinobi lines imply it.
- Hand-in lines are the place to raise: DA_PAY_BOUNTY (10) has 44 effect lines: Levi Police Station Tower 15, Inquisitor
  homestation 9 ("Inquisitor homestation stay"), pilgrims 4, Holy Nation war party 3, Prison Captain 3, Bayan 5; carrying
  bounty alive / dead (conditions 4 and 5) opens "Looks like you've caught a bounty" lines of Police Sergeant, Police Chief,
  Vigilante Chief and Shek bounty desk with no rank effect. Prisoner hand-in (action 50 PLAYER_SELL_PRISONERS): Holy
  Technician 2 (Rebirth, 500 cats) and one line.

### Plan
- `rank` row of living, three parts, all data and all behind the row's switch; nothing at load beyond the record count:
  1. Raise: on the reply lines that carry PAY_BOUNTY for the Holy Nation (Inquisitor homestation stay, war party,
     pilgrims) and for the United Cities (Police Station Tower, Police Sergeant and Chief, Vigilante Chief), an added
     effect INCREASE_FACTION_RANK +1 from the shared effect records of ours (a few own DIALOG_ACTION records under
     819240+). Equally on the Rebirth hand-in (action 50). It stays one point per hand-in; the engine cap is the
     titles' number [?]. No relation sum is added: the +50 relation benefits already exist; rank is a second axis of
     standing that only our conditions read.
  2. Lower: on our own `street` arrest tier line (the face check), the same effect with a negative value [?]: whether a
     negative value goes into the negative titles is unproven, so the lowering is probe-gated and left out until
     the raise is seen in a save.
  3. Read: the street search dialogue (player target) gets the condition `rank < N` for the two powers only
     (Holy Nation Paladin and UC patrol packages; Shek and police packages keep their search). The face check
     is split from it so a wanted high-rank player is still recognised. N = the title "Faithful" for the Holy Nation
     (rank 3) and "Corporal" for the United Cities (rank 4) at start; both need to be set by the lore check. The racist
     copies of the UC town take `rank < 1` on the thug line (LC19 residue).
- Carriers: rank belongs to the player only (`playerRank` in the save; the NPC has none). The carrier search
  (NPC targets) cannot read it, so no rank change goes there: the "carrier check" of the batch note is unsupported.
- Unproven: that action 35 raises the rank of the speaker's faction when the speaker is a Holy or UC guard; that the
  rank condition reads the same faction; the cap; any hand-in line shared by several mods (a change to a shared line is
  seen in every user).
- Passive sign: `playerRank` of the Holy Nation or the UC above the start value in a save after hand-ins; a skipped
  search line in the log of the street counters.

## Sid plan (KMM_Fix.mod, fixed)
- 819100-819139 bribe dialogues, lines, conditions; 819140-819159 mob package copies; 819160-819199 snitch; 819200-819239
  ransom probe; 819240-819299 rank effects and conditions. Counters `liv_law2_*` per part (bribe, mob, snitch, ransom,
  rank_raise, rank_gate). Switches: one `enabled` per part under living rows `bribe`, `mob`, `snitch`, `ransom`, `rank`.

## Cost
- Data only; per load the stream adds a few hundred own records (about 130 dialogues, lines, conditions, effects) and edits the
  `dialog squad` link of about 80 squad templates and the effects of about 40 existing lines. No world state, no Lua,
  no per tick work.

## Questions for the lore check
- Do the Holy Nation and UC grant standing for service in the data or only in the player guides.
- The ranks at which a Holy or UC patrol lets a traveller pass without a search.
- Whether guards of the poor towns of the Holy Nation and Shek take bribes (the data has them only for UC gates).
- Whether the Rebirth labour camp and slaver camps fit a ransom.
