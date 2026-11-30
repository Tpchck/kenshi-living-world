# State

Installed 2026-11-28 22:05: code of commit 51b2588. mods.cfg 667. Snapshot before:
backup/releases/20261128_220556_pre_install; campaign copy backup/saves/20261127_045827_pre_install. No session since
26.11 (CRASH 23:03:35 in a Platoon method about 1 s after a second in-session reload; Squad Autonomy stale registry fits,
docs/engine/plugin-levers.md section 4 item 4, unproven). Signs need a new Castaway game.

## Written since the install, not built, not seen in game
- Criminal world (ADR 0013): road hunters, street checks, posters, NPC organ and limb cuts, player limb cut (C++), law
  patrols search NPC carriers of banned goods, covered face hides a wanted leader; debt with collectors and messengers.
- Start: three primarchs (Horus, Angron, Perturabo), bounties 30000-50000, skills 35-55 per brother.
- Hunger and world cycle: NPC hunger, feeding, death by hunger with brakes, food blocs; regenerating residents; offline
  two-year run keeps world pop 0.95-1.00. Beggars and starving bandits on the roads (rules/living.json beggars).
- NPC drive and routine: probes and log-only hooks on Tasker::score and bed scores (biases off), marks cleared on load.
- Mods 29.11: Dark Hive patch, Skeleton Frame Cover, Titans (hidden starts and races), Gastronome Tweaks + 6 patches,
  Gusoku (ronin clans, scrap for bandits), straw mino cape + neck patch, UITweaks plugin.
- Pre-final audit 29-30.11 (reports: out/audit_20261130/): mods adapted to each other (gun framework owns muskets,
  mega kick frames, 213 soft owner_restore rows, generic NPCs unnamed, soul-race towns removed, nomad dog merchants
  back); mod food, drink, medicine in stores and feeding, flesh shop and butcher take mod parts, 15 blueprints sold,
  hands slot bracers; runtime review fixes (native adapter, marks_clear, help ripple only for the player with a saved
  cap, live-goal task durations, hook log ring). Map for the lead: docs/generated/MODMAP.md, tools/modmap.py who.

## Next
1. In work: world batch (Conductor towns and factions, Traces tiers, herds by species, diplo contradictions, Relics and
   Atlas spawn cuts); full build dry run in a worker tree (compile KMM_Native 2.10.0, kmm_build --write all, verify_all,
   error triage, the 25 shared-runner tests); riding plugin 3787280895 research for a world fit.
2. Final pass on the word: short rebuild in main, verify, install with the game closed; then the first session:
   tools/session_report.py.

## Final pass must check
lo.py then tools/catalog.py before the build; KMM_Vram first (shrink.py). A baseline two-stream run showed 55 non-save
errors (KMM_Fix 41, KMM_Town 11, KMM_Elite 3) and 8 PROFILE GAP lines: the dry run decides. Counters: owner_restore
_soft_skip, tk_named, spawn_restore, race_unlink town removal, slot_count:*, blueprints_placed. Watch "wpn FAIL"
(Squad Autonomy flag vs our weapon move). A crash on saving: first suspect UITweaks save previews (MCM SavePreviews).

## Unproven in game
amputate, NPC kill and first-aid orders, weapon moves, arrest by road hunters, dialogues and tolls between NPCs,
TAKE_MONEY on a short wallet, world state "run lua script", ws_set on our states, debt campaigns, flesh shop buying,
regenerates refill speed, hunger pace measure, town_mood read, drive and routine hooks and bindings, live-goal task data,
NPC carrier search, worn-hat read, giant titan movement, REMOVED towns, beggar replies. Signs: docs/modules.
Installed combat is not vanilla (third-party layer): 5 attack slots, Toughness resistance +-0.85, carry person 80, kit
drain 36, base block 85. XP curve 5/30 kept (ADR 0012). Paused: faction temper, extortionists (git stash "paused 27.11").

## Open problems
- First-call probes: a lock file in state/ after a session = that call crashed.
- Price mod moved vanilla building costs to 10-20; one store holds 1,000,000; T-009 weapon monotony.
- Vanilla-mesh recolours (Vanguard, Wolf colours, Clown Rags) stay out by the 13.11 own-mesh rule; ~400 craft-only
  pieces have no wearer in data.
- Public repo: local history not pushed; push only on the playtest word. Commit only by explicit paths.

## Pillar checklist (ADR 0007)
No passive or random sign read yet for P1-P5.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov
clock.
