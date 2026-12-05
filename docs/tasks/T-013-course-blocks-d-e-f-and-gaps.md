---
id: T-013
status: installed 2026-11-26 12:39 (main 0055824), signs pending (docs/state.md)
block: playtest 24.11 blocks D (runtime spawn gear by place), E (elite gate guards), F (sieges at the walls) + review
  concept-gap review 24.11
decision: docs/decisions/0004 (P5, rule 6), 0005, 0001
install: after review (a second review of runtime steps)
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-013. Course blocks D, E, F and the concept gaps

## Steps (one commit each; verify_all green)
1. D. Runtime-spawned squads (Traces, Siege, Outlaws, Nemesis, Fates, RecruitRace, Veterans) take gear by place: a squad
   spawned or standing inside a civilised town radius (KC.town_walls_r) gets the town cap of T-006 (no RELIC/T5/PA);
   remote spawns keep their own. Data first: the runtime picks the template variant already capped by T-006 (bar/staff
   clones) instead of re-equipping; only where no variant exists, the T-006 loot re-equip cap (NAT.GEAR) applies.
   Build check: every runtime template list (traces.json, outlaws.json, nemesis, fates) has a capped variant for town use.
2. E. Elite gate guards. Big towns of civilised factions (types 2/5/6/7 of UC, HN, Shek, Traders Guild, Tech Hunters)
   get one elite gate squad (UC samurai, HN paladins, Shek Kral's Chosen, TG/TH mercenaries) placed at the gate as a
   town resident squad with vanilla gate-guard package (search vanilla AI packages for gate guard / guard area); gear
   T4 with rusted relic chance by faction profile (T-006 step 5), stats like T-007 step 6 guards x1.12. Reuse KMM_Elite
   (elite.py) gate code if present; no added load beyond one squad per town.
3. F. Sieges at the walls. Siege module (KMM_Siege.lua) after T-007: besiegers patrol at the walls; storm only after a
   breakthrough condition (defenders down or town prosperity below a line); siege duration and lift by supply (Stock);
   one log line per phase `siege <town> phase=<camp|press|storm|lift>`. Player's own town (base): vanilla raid settings
   only, no Conductor base_raid inside an NPC town (fallback bug: base_raid can target a point inside an NPC town -> it
   picks the player's base only, else nothing).
4. Progression by place: shop tier ceilings by town type (outposts T0-T2, towns T0-T3, capitals T0-T4; RELIC never in
   shops, only remote loot); relic crafting research not reachable from a town house (research gate by building in a
   player outpost outside town radius, or blueprint only from remote loot); relic buyers (one trader type per WH zone /
   Tech Hunters HQ buys relics at a premium).
5. Gaps: Castaway start bounty (UC 24-31k each, ~165k total) brought to the castaway lore (escaped convicts: one leader
   wanted, others small); reader for the P4 sign in session_report (player squad vs rivals met per day); performance:
   Stock and Traces throttles reported per session (quantum > 8 ms counts), any pass above 16 ms split.

## Acceptance
- verify_all green; build checks fail on planted violations (runtime list without capped variant, shop above ceiling).
- New game: no RELIC/PA in runtime squads inside towns (save via kmod.py); `siege <town> phase=` lines; elite gate squads
  in the save at big towns; Castaway bounty one leader high, the rest low.
