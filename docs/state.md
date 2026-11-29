# State

Installed 2026-11-28 22:05: code of commit 51b2588. mods.cfg 667. Snapshot before:
backup/releases/20261128_220556_pre_install; campaign copy backup/saves/20261127_045827_pre_install. No session since
26.11 (CRASH 23:03:35 in a Platoon method about 1 s after a second in-session reload; SquadAutonomy was updated that
morning: first suspect). No sign of this or of earlier installs read yet. Signs need a new Castaway game.

## Written since the install, not built, not seen in game
- Criminal world (ADR 0013): primarch start, robbers take cats, best carried weapon, road hunters arrest by tier, street
  checks, 900 posters, NPC organ and limb cuts; player verb "cut one limb off" (C++ not compiled, kmm_native 2.8.0).
- World data: wave A whole (docs/ideas/synthesis.md), contraband per item, Astartes as wary humans, drug road for all
  drugs (toll, runners, fence cash), drug market wars, liberators attack captive carriers, hunger robbers, medical
  underworld (Apothecary grey, flesh shop black; the Guild stays a clinic), debt (a refused bank debt: bounty and
  collectors; Blackshifter loans; docs/ideas/debt.md).
- Fates of every organised faction by level (ADR 0014, 0015, lore-checked); splinter rule.
- Runtime: module reporting, data signs in the report, honest herd and war news, one taker for racket and turf, wary
  robbed shops, pacts bought against base raids, repairs R4, R7, R9, R10, R12; one salvage entry per downed robot.
- Course: always a criminal to someone, the land presses, minimum care (concept rule 7), freedom over bans. Open
  questions decided (synthesis.md). Working rules made cheaper on 29.11.

## Next
1. NPC hunger (docs/ideas/hunger-world.md): the code is in Tempo, switched off in 410f9dc after it ran in game. Batch 1:
   npc_hunger, npc_feed, slave_hunger, no deaths. Batch 2: deaths with brakes. Batch 3: food monopoly (lore check of the
   owners first). The hunger option stays the playtest's own setting.
2. Debt: end-of-term messenger, NPC borrowers (runtime owner), other lenders after a lore check.
3. Rest of docs/ideas/criminal-paths.md (road search by item, relic hunters, weather), covered face, NPC routine ideas
   (synthesis.md), wave B per proof. Delivery and tracking wait for proof that sent squads arrive.
4. Riding mod 3787280895 (playtest wants it; on disk, not enabled): enable as is through the generator in the final pass,
   its own batch, after our captive reader ignores a rider carried by an animal and the carrier checks (liberators) are
   looked at. It mounts through the vanilla bodyguard order on an animal; built for RE_Kenshi 0.3.4 (installed 0.3.5);
   only the player's people ride.
5. Final pass on the word, then the first session: tools/session_report.py.

## Final pass must check
bar_caps, pa_zone, visitor_strength over the new squads; guard_bars after race_unlink; compile KMM_Native (new MyGUI
calls, limb menu); build KMM_Vram first (shrink.py) or mods_cfg reports boots_n; two third-party mods updated 29.11:
SquadAutonomy, and Personalities EXPANDED renamed "Personalities Expanded.mod" (fix the registry names or the install
drops it); test_stock and conductor _dev tests hardcode the main checkout path; SquadAutonomy hooks inventory adds and
per-character updates near our weapon pass (hunger-world.md section 6).

## Unproven in game
amputate, NPC kill and first-aid orders, weapon moves, arrest by road hunters, dialogues and tolls between NPCs,
TAKE_MONEY on a short wallet, world state "run lua script" (faction falls), ws_set on our states (turf, fates, pacts),
debt bounty owner and recovery campaign, flesh shop buying. Signs: docs/modules.
Installed combat is not vanilla (third-party layer): 5 attack slots, Toughness resistance +-0.85, carry person 80, kit
drain 36, base block 85. XP curve 5/30 kept (ADR 0012). Paused: faction temper, extortionists (git stash "paused 27.11").

## Open problems
- First-call probes: a lock file in state/ after a session = that call crashed. affectRelations overload: the
  before/after line in debug.log decides.
- Third-party price mod moved vanilla building costs to 10-20 (level at the price audit). One store holds 1,000,000.
  T-009 weapon monotony; the buyer in the south; cartel names.
- Public repo: local history not pushed; clean-up rehearsed on a copy. Push only on the playtest word.
- Another session may work in this repo: commit only by explicit paths.

## Pillar checklist (ADR 0007)
No passive or random sign read yet for P1-P5.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov
clock.
