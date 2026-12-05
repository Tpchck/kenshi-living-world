---
id: T-003
status: installed 24.11 09:48 (8b2fc3b), signs pending
block: F (package 2)
decision: docs/decisions/0001, 0003; concept: docs/concept.md
install: after review of the commits
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-003. Package 2: bring back the deleted modules with their fixes; the hunted world

## Goal
Every module deleted in `a4f55e1` (Town, Rumors, Herds, Fates, Veterans, Ore) and `44459e8` (Predators, Scenario)
comes back from the parent commit, fixed at the cause of its known defect, serving a pillar of docs/concept.md.
Then the hunted world (P1, P2): NPC squads, not only the player, are hunted and take cover.
Each item has its own switch in `rules/features.json`. Save compatible (KC.VERSION unchanged, new S.ext slots only).

## Part 1. Return the deleted modules (one commit per module)
For each: restore code, data, tests, report markers from the parent commit; re-wire what was cut (exports, Conductor
bus, Nemesis/Traces/Stock links listed in the deletion commit body); fix the defect; name its pillar in the module
header; persistent squads only (concept rule 2: `setPersistentSquad`, vanilla AI package), no spawn that lives only
next to the player.
| module | pillar | known defect → required fix |
|---|---|---|
| Town (porters) | P1 | 17.11 23:49 heap corruption from `addItem(…, true)` with destroy: keep fix `80958e1`; porters must be visible NPCs carrying items (16.11 review: "log says delivered, nobody carries") |
| Ore | P1 | `nodes=0 machines_seen=0` in every session: find why the lever finds no node (wrong building class? same root as RelicRace containers in T-001 — StorageBuilding/ProductionBuilding) |
| Rumors | P3 | `VISIBILITY events=0 shown=0`: find why no event reaches the player; lines go through vanilla dialogue (say/I_SEE) where possible |
| Herds, Predators | P2 | Predators cut 16.11 after a crash: find the crash in logs/crash history; `addSmell` is forbidden (crashes in ZoneSmell). Herds/Predators hunt any weak squad, not only the player |
| Fates | P3 | no defect recorded; its heroes must be persistent squads with vanilla AI |
| Veterans | P3 | data already puts "KMM <faction> Veterans" in 75 bars: the module decides who enters (from real events), the data rows execute — one owner, no second spawn |
| Scenario | — | it is an in-game test harness, not a mechanic; test starts for the owner are forbidden (a standing rule): do not return it as a start; move any world logic it holds that serves a pillar into the owning module and list it |
| Elite (live) | P4 | two gates for one squad (Lua wealth gate and the elite stream ws "player enemy"): one gate — the module decides (wealth and player enemy) and opens the one ws lock; the data row keeps only that ws | Also fix `tools/streams/test_ws_scope.py` (72 failures, T-002 step 7): 20 Elite town variants point to their own world states outside the ws_set LUT (locks 13-/6-KMM_Elite, read also by KMM_Fix dialogue 710911/710758); likely the conductor world snapshot lag — find the cause, then put the test into the verify_all gate |
| Siege, RelicRace (live) | P1/P3 | they spawn through Traces; make sure every squad they bring is persistent with a vanilla AI package (concept rule 2), or say why not |

## Part 2. The hunted world
1. Data, shelter: add vanilla AI package `RETREAT_AND_REFRESH` (SIG_SQUAD_NOT_INTACT → go home, medic, pick up the
   leader) with high priority to roaming non-hostile squad templates (caravans, Drifters, Nomads, bounty hunters),
   `Leads to` → `14499` "hang out in a bar". Pattern: `tools/streams/economy.py:216`, `fix.py:1276`. Check homeless
   squads without a home town (they must still go somewhere: next item).
2. Runtime, where to run: KMM_Self after `runAway()` picks the nearest town, outpost, village or ruin
   (`Faction.warMgr:getNearestTown(pos)` / `myTowns` by `townType`; if `getSharedKing()` works, `TownList:getRetreatTown`
   / `getNearestTown(pos, …, 4)`), then `bb.targetTown = town` and `bb:replaceAIPackage(14545 | 16849)`. One probe per
   unconfirmed call (write targetTown, town lookup). Log `shelter: <squad> -> <town> (<type>, <dist>)`.
3. Data, hunters: raise BIOME_GROUP `homeless spawns` weights of vanilla manhunter patrol / slave hunters
   (63476, 55017), cannibal patrol (2674), LOOTING (5201), reavers (65273) in biomes with roads and towns, inside the
   biome spawn budget (`rules/budget*`); keep `patrol approaches towns` true. Target: hunters ≈ 25–30 % of humanoid
   spawn weight (now ~15 % slavers, ~14 % cannibals by weight, ~56 % bandits).
4. Signs (session_report): NPC captured by NPC, squads in shelter after retreat, hunter squads near roads.

## Progress (24.11)
- Part 1 committed: Veterans 9e1d381, Traces persistent squads 2d2ffdd, Fates 7586983, Herds efde3cb, review fixes 32709eb,
  Predators 54ea877, Rumors b2bdf3f, Town 9ae3438, Ore 251f982, Scenario not returned a0c7e1a, Elite one gate 83726e0.
- Part 2 committed: shelter data b089758 (110 squads get "KMM Retreat and refresh" 1-KMM_Behavior.mod, priority top+1, leads to
  the bar 14499; ghost ChildrenOfKenshi squads skipped), shelter runtime 2d0cfca (KMM_Self after runAway: own or nearest friendly
  town of types 1-4 within 12000, targetTown + 14545 under probe "shelter_target"), hunters data 062e423 (19 of 47 town biomes
  raised, 112 entries; hunter share over the town biomes 0.344 -> 0.372: biomes already above 0.275 keep their weights, the
  task's ~15 %/14 % counted town slaver caravans), signs 9a30585 (deeds `captured npc`, probe hunters_near, shelter_town).
- Review 2 committed 9118dbd (R1-R8, N3, N4, N6). R7 adds own AI_PACKAGE 2-KMM_Behavior.mod "KMM hold the road".
- Notes for the review: 9118dbd and 251f982 each re-indent lines moved into a new block (diff --stat differs from -w by
  those lines). test_links2 (need_cat) and test_u1_native ("wanderer marked") fail now and then under the parallel verify
  load and also on HEAD before this package; not reproduced alone.
- Review 3 committed ("T-003 review 3 fixes"): B1 shelter only for the 110 shelter templates (flee.json `shelter`, build
  output of stream behavior), skips Traces persistent squads, Predators rows and campaign squads, writes only targetTown;
  "KMM Retreat and refresh" has leader goals 1617 Go Home Town, 14547 travel to target town slow (0,24,0), 2791 …, no
  Leads to (S2). B2 forward `local sh_queue`; lua_lint rule `late_local` (catches the old line 293, clean on the tree).
  S1 fallback owner known to the model (pair present, rel >= 0) and not isEnemy. S3 no psid -> skip "no current package";
  package release never "current"; package rows kept while KMM_Traces.persistent(k) (NAT.has) holds the squad; hold
  package unloaded func 2. S4 `__meleeAttack`, `elite gate <name>: player level … -> open|below` once per faction.
  S5 `shelter walk:` line 60-120 s later (first 20). N1 world change clears SH.pend/walk; N2 give_back by the item
  handle kept at pick-up; N3/N4 heard keys strings only, number keys converted on adoption. verify_all OK (116 tests).
- Review 3 OK. Sign added 8b2fc3b: `shelter skip: <reason> …; by reason: …` (only "not a shelter template" = squadTemplate
  read wrong). Installed 24.11 09:48 (8b2fc3b), snapshot backup/releases/20261124_094758_pre_install. Next: signs in the owner's session.

## Review 2 (24.11, commits 54ea877..83726e0): fix before install
No blocker; these go in one commit "T-003 review 2 fixes" after part 2.
- R1 Predators `sq_find` / `SQ.release` (KMM_Predators.lua ~194, ~216): match by key only; the engine reuses "<Faction>_<N>".
  Store the template sid in the pred_sq row and compare it (as NAT.find does); a foreign squad is never released or cleared.
- R2 Rumors told/heard list (KMM_Rumors.lua ~1247) is read from gd.sdata, cut at 4095 bytes; the cut string skips the file
  fallback. Move it to `C.state().ext.rumors` (saved in parts by the conductor, one save owner); read the old key only once.
- R3 Town `addOrder(MOVE_CUS_ORDERED)` on NPCs (kmm_town.lua ~464) is new in game: guard it with the same crash lock as
  Predators (`probe_call` with state/probe_*.lock) through one shared helper.
- R4 Town porter timeout (kmm_town.lua ~567, arrive_r ~50): on timeout call reThinkCurrentAIAction and give the item back
  to the crate or trader stock (nothing piles up in porters' inventories); measure arrival to the shop building or
  arrive_r ≈ 600. Log the missed distance in `TRADE porter did not reach … N from it`.
- R5 `KMM_Traces.prey` (~158): skip animals and squads not hostile to the hunter (conductor rel < 0 or isEnemy).
- R6 Traces base_raid (~1018): the ore motive feeds 2 temporary squads 3.5–6 km from the player (concept rule 2). Send
  the ore raid as a vanilla campaign at the mine (CA.fire, as tax_try); the Traces path only as fallback with persist=true.
- R7 Predators road hold (~287): addSquadJob never ran in game. Hold the road with a vanilla package via replaceAIPackage
  (confirmed in game); keep addSquadJob only behind a probe that has logged `squadjob ok`.
- R8 Elite age gate (kmm_elite.lua 229, 287): min_years 2 × 360 = nothing before day 720, P4 is dormant in this campaign.
  Replace the day gate with the player's strength against the faction (conductor model, the same numbers state.md quotes),
  params in rules; keep the one gate (rich + player enemy). Clear open_day when the loaded day is lower (N1).
- Nits: N4 Nemesis chron_qi stores false, not nil; N3 comment on the craft addItem with destroy; N6 engine docs tags
  (squads-ai.md addOrder [?] until a log line; lua-and-native.md addMessage and getProductionBuilding [game]).

## Review 3 (24.11, commits b089758..9118dbd): fix before install
One commit "T-003 review 3 fixes". B1 is a blocker: it writes into the running save what a data edit cannot undo.
- B1 Shelter replaces the package of every squad that fled (KMM_Self.lua shelter, queued at ~293 and ~783): guards,
  residents, bandits, Traces and Predators squads too. 14545 "travel to target town (slow)" has signal func 0 and no
  Leads to, so it never ends, and the replacement lives in the saved Blackboard: guards that lost a brawl stand in their
  town for good, caravans stop trading. Fix, one owner (the module decides where, the data package executes):
  (a) shelter only squads of the shelter templates: stream behavior exports their sids (build output, as rivals.json);
      skip NAT.has(key), Predators pred_sq rows and campaign squads;
  (b) no replaceAIPackage in shelter: the module writes only `bb.targetTown` (under probe_call); "KMM Retreat and refresh"
      gets leader goal 14547 "travel to target town slow" (AI_TASK, as in 14545) as the fallback after Go Home Town
      (1617), so the signal package ends by itself (SIG_SQUAD_NOT_INTACT) and the squad returns to its own package,
      as vanilla Cannibal Raid Retreat does. Check the goal order of vanilla packages before choosing the slot.
- B2 (review) KMM_Self.lua:293: faction_avoid calls `sh_queue` before its `local function` at ~387 (nil global →
  error after every runAway of faction_avoid, its event lost). Forward-declare `local sh_queue` above faction_avoid.
  Gate: lua_lint gets a rule "local function called above its definition without an earlier `local NAME`".
- S1 Shelter fallback "non-hostile owner" (~343): KC.rel gives 0 for pairs the model does not know, so nearly every town
  passes. Require the pair in the model (KC.S.rel[fid][owner] ~= nil) and the engine not an enemy (isEnemy false, as
  Traces prey_hostile); a faction not in the model gets no fallback town.
- S2 Shelter data: drop `Leads to` = 14499 (vanilla never chains a retreat into a bar; a bar package at top+1 can hold a
  caravan in the bar for good). The squad reaches the bar through its own roaming package.
- S3 Predators package mode (KMM_Predators.lua ~238, ~291): with psid unread, release falls back to the current package,
  which is "KMM hold the road" itself → holds forever. In package mode hold returns "skip","no current package" when
  psid is nil, release never uses "current"; keep package-mode rows until NAT.find says dead or lost, and give the hold
  package unloaded func 2 (PATROL_SHORTRANGE) instead of 0.
- S4 Elite strength (kmm_elite.lua ~231): the field is `__meleeAttack` (two underscores, CharStats.h:141; a working
  workshop mod reads the same name), `_meleeDefence` one. Read `st.__meleeAttack`; log once per session the level, the
  source used and the need, also when below it.
- S5 Sign that the squad really walks: one line per sheltered squad 60–120 s later, `shelter walk: <squad> d0 -> d1,
  package <getCurrentAIPackageName>` (first N only).
- Nits: N1 clear SH.pend in the load path (reused platoon keys); N2 give_back takes the job's own item (by the handle kept
  at pick-up), not any item of the same type; N3+N4 Rumors heard ids: one key form through save and load (string keys,
  lookups by tostring(e.id)); KC.ser %.6g would cut ids above 999999.

## Not in this package (next tasks)
- T-004: Predators pred_sq and Traces traces_nat register the same squad twice.
- T-005 (one loop, one owner): Predators nests spawn their own bandits beside part 2 step 3 hunter weights — give the
  vanilla squads already there the package instead; Rumors owns message-log news (Nemesis chronicle through it); Rumors
  speech through KMM_Fix dialogue on reserved condition codes; Stock owns the shop supply loop (porters, restock).

## Acceptance
- verify_all green; each module has its marker in session_report and a probe where it calls the engine.
- Review pass before install.
- First playtest: no crash; signs of P1/P2 in the save (kmod.py): NPC squads in towns/ruins after retreat, NPC
  prisoners carried by hunters, returned modules' markers.
