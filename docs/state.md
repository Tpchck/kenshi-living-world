# State

Installed 2026-11-28 22:05: code of commit 51b2588. mods.cfg 667. Snapshot before:
backup/releases/20261128_220556_pre_install; campaign copy backup/saves/20261127_045827_pre_install. No session since
26.11 (CRASH 23:03:35 in a Platoon method about 1 s after a second in-session reload; SquadAutonomy: a stale-registry
reading fits it, docs/engine/plugin-levers.md section 4 item 4, unproven). Signs need a new Castaway game.

## Written since the install, not built, not seen in game
- Criminal world (ADR 0013): road hunters, street checks, posters, NPC organ and limb cuts, player limb cut (C++), law
  patrols search NPC carriers of banned goods, covered face hides a wanted leader (docs/ideas/face-cover.md).
- Start: three primarchs (Horus, Angron, Perturabo), bounties 30000-50000, every skill set per brother 35-55.
- Hunger (docs/ideas/hunger-world.md): NPC hunger and feeding on, death by hunger with brakes, food blocs (UC with the
  Slave Traders, the Holy Nation) in the caravan plan; the drive probes and a log-only Tasker::score hook (bias off).
- World cycle (docs/ideas/world-cycle.md): regenerating residents (524 templates), hunger deaths in the one population
  model, thin towns refill; offline two-year run: world pop 0.95-1.00 of base, no steady fall.
- Debt: bank and Blackshifter loans, refusal bounty and collectors, a messenger at the end of the term.
- Wave A data, drug road and wars, medical underworld, faction fates (ADR 0014/0015), pacts, relic expeditions with finds.
- Mods added 29.11: Dark Hive x Hives Expanded patch, Skeleton Frame Cover, Titans of the Old Empire (docs/ideas/titans.md,
  lore-checked; starts hidden by fix.py); Personalities Expanded rename followed.
- Engine facts from the squad-autonomy plugin: docs/engine/plugin-levers.md (Steam shift is per region, not +0x4B0).

- Later 29.11: Gastronome Tweaks and six Gastronome patches, Gusoku (ronin clans; scrap legs and boots for poor bandits),
  straw mino cape with its neck patch, UITweaks plugin; NPC routine probes and log-only bed score hooks (bias off);
  starving drifters, refugees and beggars plead, starving bandits demand (rules/living.json beggars).

## Next
1. Hunger and routine follow-ups once the probes speak; the build map page (out/buildmap) is a snapshot of 29.11.
2. Riding mod 3787280895: enable as is in the final pass, its own batch; the captive reader already reads a rider awake.
3. NPC borrowers need a proven money read; weather waiting has no data lever (criminal-paths.md).
4. Final pass on the word, then the first session: tools/session_report.py.

## Final pass must check
Compile KMM_Native (limb menu, drive hook, bed hooks; first call of Tasker::score by name); build KMM_Vram first
(shrink.py) or mods_cfg reports boots_n; bar_caps, pa_zone, visitor_strength over the new squads; guard_bars after
race_unlink; the about 25 shared-runner tests not run since the path fix; test_castaway_bounty built-mod check (stale
build until then); the generator writes the launcher registry for the new mods. SquadAutonomy's flag can refuse our
weapon move into an equipped slot: our fallback puts it in the main grid (no crash); watch "wpn FAIL". Run lo.py then
tools/catalog.py in main before the build (Gusoku rows in data/catalog.json). KMM_Native is 2.10.0 (bed score hooks).
A crash on saving: first suspect UITweaks save previews (MCM SavePreviews, the player's own setting).

## Unproven in game
amputate, NPC kill and first-aid orders, weapon moves, arrest by road hunters, dialogues and tolls between NPCs,
TAKE_MONEY on a short wallet, world state "run lua script", ws_set on our states, debt bounty and messenger campaigns,
flesh shop buying, regenerates refill speed, hunger pace measure, town_mood population read, the drive probe bindings,
the Tasker::score hook, NPC carrier search conditions, worn-hat read on NPC leaders, giant titan movement. Signs: docs/modules.
Installed combat is not vanilla (third-party layer): 5 attack slots, Toughness resistance +-0.85, carry person 80, kit
drain 36, base block 85. XP curve 5/30 kept (ADR 0012). Paused: faction temper, extortionists (git stash "paused 27.11").

## Open problems
- First-call probes: a lock file in state/ after a session = that call crashed. affectRelations overload: the
  before/after line in debug.log decides.
- Third-party price mod moved vanilla building costs to 10-20 (level at the price audit). One store holds 1,000,000.
  T-009 weapon monotony; the buyer in the south; cartel names.
- One or two farmless towns with thin caravans rest just under half of base at the hunger brake (cycle run).
- Public repo: local history not pushed; clean-up rehearsed on a copy. Push only on the playtest word.
- Another session may work in this repo: commit only by explicit paths.

## Pillar checklist (ADR 0007)
No passive or random sign read yet for P1-P5.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov
clock.
