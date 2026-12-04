---
name: Outlaws
kind: runtime
pillar: P4
status: on
switch: "rules/features.json runtime_off \"outlaws\"; rules/conductor_params.json params.outlaws (M.DEF overrides, b1_*)"
files:
  - "build/KMM_Conductor/scripts/init/KMM_Outlaws.lua"
  - "build/KMM_Conductor/outlaws.json"
  - "tools/conductor/gen_outlaws.py"
  - "logs/outlaws.log"

depends_on: ["KMM_Conductor", "KMM_Traces", "KMM_Gov", "KMM_Native"]
last_verified: 2026-11-23
---
# Outlaws

## Purpose
- 8 to 14 wanted criminals live in the world, each in his region and its neighbours, with a gang taken from the region's homeless spawns.
- A criminal shakes down a town, robs caravans, changes gang, grows in tier T0..T3; the world kills or arrests him as his bounty grows;
  a fallen one is replaced by a new name on the posters.
- Near the player the gang appears, its leader carries the criminal's name and a native bounty; guards and bounty hunters react to it.

## How it works
- Daily step in the model (`S.ext.outlaws`, about 4 KB). Near the player `KMM_Traces.request` spawns the gang to the racket town.
- T-007: the racket gang spawns outside the walls (ring of racket_ring 500 around a point racket_d 2000 from the town centre toward the lair; Traces job field `ring`, no targetTown) and runs the vanilla patrol 5201 around its spawn point (pkg_racket; 5504 "attack enemies and neutrals" pulled it into the town). The leader keeps his engine bounty. Switch: racket_out=false (old path).
- Bounty: `Character.crimes:unfairAddToBounty(lawFaction, sum)` under a crash guard (state/probe_bounty_add.*); engine `AI:findBounty` and bounty hunters
  follow.
- S3 + T-004: the gang job asks the Traces registry for a persistent squad (`pool = "outlaws"`, cap 12), key `o.pk` finds the same squad on the next meeting
  (`KMM_Traces.find`, leader name -> `rekey`); the registry owns release, lost and held squads; marker `persistent adopt` here, the rest in debug.log (`pool outlaws used/cap`),
  `package ok/FAIL` (vanilla AI package of the mission).
- X1: a hunter carrying a wanted man alive gives events `outlaw_captive_carried`, `outlaw_captive_taken` (needs `KMM_Gov.snapshot`).
  Exit: the loaded hunter gets HUNT_BOUNTIES (`captive goal ... ok|FAIL`, unproven); if the player does not take the captive and the hunter is out of sight for `cap_track_s`, the wanted record is jailed (`handover_p` 0.85): `acted handover`, stat `cap_handover`.
- B1 (docs/engine/characters.md, bounties): price of a head by weights (`b1_w_law`, `b1_w_unique`, ...) and caps (`b1_add_max` 15000).

- Who takes money here (criminal-paths 4.5, playtest word 29.11): one record. A town that is turf of a gang that can still
  collect (`KC.TF.taker`: no war, a chief, not vanished; `KC.TF.takers()` lists them) pays that gang: `KMM_Outlaws.turf_marks`
  (daily, in `day_step`) writes the same stock mark as a racket (`racket` = last day, `racket_g` = who takes, `racket_turf`), so
  the one price path (KMM_Stock `tgm.racket`: food, metal, lux x1.1) makes food and ore dearer there; the turf toll crews of that
  holder walk the same ground (data, docs/modules/data/stream-turf.md). A racketeer of a rival gang is kept out of a held town
  (`racket skipped` line, stat `racket_held`, he picks another town); his own gang and allies (relation >= `racket_ally` 50) work it
  for the holder; a war, a headless or vanished holder (KMM_GangFate) leaves the ground free, and a racketeer whose own gang has
  no chief takes nothing. Switch `racket_turf` (rules/conductor_params.json outlaws).

- Covered face (docs/ideas/face-cover.md): the loaded named leader's worn hat is read (face_cover.json, ARMOUR hat slot whose mesh
  hides the beard); a closed head halves and a lower-face cover cuts a quarter of the daily justice roll, a region under
  manhunt searches a masked outlaw harder (x1.3). Switch params.outlaws `face`. Vanilla and `street` recognition are not touched.

## State and switches
- Conductor save slot `S.ext.outlaws`; data build/KMM_Conductor/outlaws.json. Switch `runtime_off` entry `outlaws`; the crime hook honours it.
- The native bounty call has a crash guard; failure disables it for the session.

## Known defects and their root cause
- Hire into a faction and the Fates hunter bounty were cut in a4f55e1 together with Fates; they come back with Fates (T-003).
- `world changed: live squads and adopt timers dropped` on a world switch is by design (pointers are not kept between ticks).

## Signs in save/log
- Racket record: debug.log `[KMM_Outlaws]`/outlaws.log `racket record: <gang> takes the money in <market> by its turf (food and metal dearer until day N)`
  and `racket skipped: <outlaw> in <town>: ...`; in a save `stock.towns[t].racket_g` with `racket_turf` on a market town of turf;
  TGM lines with higher food and metal in the same town; stats `turf_marks`, `racket_held`. Unproven in game: the whole path (no
  save has seen a turf holder yet), whether the town shelf prices follow the mark in the shop windows.
- Face: outlaws.log `face: <name> wears a closed head|a lower-face cover|no cover`; stats `face_read`, `face_masked`, `face_slip`
  (a roll a mask saved), `face_search` (a roll caught by suspicion), `face_fail`; save `o.fc` 0-2. Unproven in game: the worn-hat read of an NPC.
- logs/outlaws.log: `outlaw_racket`, `outlaw_new` (last lines 18.11); debug.log `[KMM_Outlaws]`: `manhunt patrol from`, `captive scan idle`.
- Save: unique leader with a bounty at the law faction; probe.log lines for outlaws.
- `b1 caught (<why>)`: the reason now comes from `KMM_Gov.captive`; when it cannot read, the bounty neither grows nor resets (stat `unread`).

## Duplicates
- NPC bounty growth has one owner: Outlaws. Nemesis rivals (`o.pg`) get their flat daily and per-meeting sums through `M.add_base(o, amt, deed)` (base `o.bb`, deed counted only for a meeting and only when the scaled amount is above 0), then B1 grows them by percent like any hunted record.
- Posters: stream synergy `posters` makes WANTED posters for bosses; Outlaws owns the 8-14 model criminals only.
- B1 check (final C7/B1): every NPC bounty sum goes through `add_bounty` (world deed, one per victim and kind per day), `add_base` (Nemesis rival: daily flat and a new meeting, never a world deed: `to_player` deeds are skipped by `on_deed`) or the Fates hero record `h.bb` (a different record, never an outlaw `o`); Traces only reads bounties. No bounty is raised twice for one deed. Recognition stays on the engine's own bounty threshold and the stream synergy `recognition` and `posters` (no new tag, no UI).
- Vanilla bounty hunters execute; Outlaws spawns no hunters of its own.

## Far outcomes leave a trace (exit wave 3)
Far caravan robbery queues a Traces `waylay` request (log `acted waylay`, stat `far_waylay` / `far_waylay_rejected`); far justice queues a law patrol with HUNT_BOUNTIES to the arrest place (`acted hunters`, `far_justice`). Switch `outlaws.far_trace = false`. Carried-man cage handover: no proven lever, not done.
