---
topic: current state of the build (the only status file)
updated: 2026-11-24 15:30
rule: the part above the marker is generated (tools/state_md.py); edit only below it; rewrite, do not append
---
# State

<!-- generated: begin (tools/state_md.py writes this part: modules on/off, installed commit, last session signs) -->
Installed 2026-11-24 09:48: commit 8b2fc3b (T-003 shelter sign: skips counted and logged by reason). mods.cfg 671. KMM_Native 2.7.0 (source).
Snapshot before install: backup/releases/20261124_094758_pre_install.
Runtime modules (34 KMM_Gov names): all on (`rules/features.json` runtime_off). Build switches off: none.
Last analysed session (report 2026-11-24 14:02): 2026-11-24 10:26:07 .. 2026-11-24 11:41:13. Verdict: критичного в логах нет. Lua errors: нет. Crash watch: чисто. Probe: ok=46 fail=0 absent=0 off=0.
Signs seen (61, text as in the report):
- самопроверка: проход завершён (итог ok/fail/absent — раздел «Самопроверка») — 2
- побеждённый лежит: перехват ядра зарегистрирован при загрузке — 1
- побеждённый лежит: сколько раз ядро спросило (calls>0 и asks>0 — окно работает) — 1
- темп: отряд игрока лёг — враждебные встречи ждут — 2
- побеждённый: персонаж игрока лёг — кто победил (соперник из этого или нет) — 9
- окно после нокаута: побеждённый не встаёт (связать/обыскать/добить) — 3
- T-001 D: KMM_Gov меряет таймером QPC плагина (не os.clock 1 мс) — 11
- T-001 E: бегство по правилу Lua flee_loss_share (у фракции нет значения) — 2
- T-001 G: дирижёр записал состояние частями (name= должно совпасть с папкой сейва) — 35
- T-001 H: квант склада дольше 8 мс — какой проход (scan/traders/sales) — 12
- T-003 укрытие: отряд после бегства ищет город (-> город (тип, дистанция) = только targetTown, пакет свой; has  — 4
- T-003 укрытие: пропуски по причине (все not a shelter template — шаблон отряда читается неверно) — 1
- поединок: лидерам-конкурентам добавлена реплика вызова — 2
- процветание: проба notifySquadDefeated ok/FAIL — 1
- процветание: разгром отряда снизил процветание фракции в ядре — 7
- свидетели: колбэк ядра подключён — 1
- свидетели: дело игрока seen/unseen (без свидетеля — нет слуха и памяти) — 2
- перехват пленника: читается ли isCarryingSomething (сколько NPC проверено) — 1
- перехват пленника: охотник несёт разыскиваемого — слух — 2
- отряды Traces: ванильный пакет ИИ поставлен (ядро ведёт к цели) — 5
- … 41 more in logs/session_last.txt
<!-- generated: end -->

## Course (24.11)
- ADR 0004: P5 "the town is a shelter under pressure" and concept rule 6 "gear by place and role" (concept v2).
- ADR 0005: save compatibility is the lowest priority until the build is finished; signs come from a new game.
- Owner's choice 24.11: A (course) + B (no relics in bars) + C (quiet towns) + gear by lore with balance control.
  Waiting for the owner's choice: D (runtime spawn gear by place), E (elite gate guards), F (sieges at the walls).

## Tasks
| id | what | status |
|---|---|---|
| T-001 | package 1: modules fixed at the cause, ten back on | installed 23.11; A contradicted (T-008), B D found, E G H partly |
| T-002 | repo hygiene | installed 23.11 06:06 (14984df); tooling only |
| T-003 | package 2: deleted modules back; the hunted world | installed 24.11 09:48 (8b2fc3b); hunters_near, porter give-back, rumors found; Ore no effect (T-008) |
| T-004 | one registry for persistent squads (five owners, Nemesis "own" release bug) | ready, after T-006/T-007 |
| T-006 | gear by place and role: one scale, gear map, no relics in bars, relics moved to remote zones, lore profiles | ready |
| T-007 | quiet towns: in-town fight measure, columns/sieges/racket outside the walls, visitor strength, neighbours, guards | ready, after T-006 step 2 |
| T-008 | repair: KO hold native=0, Ore nodes=0 | ready |

## Session 24.11 10:26-11:41 (new game, Castaway, save "Ordo Hermeticum"): signs
| item | result |
|---|---|
| crash / Lua / probe | none / none / ok=46 fail=0 |
| T-001 A KO hold | contradicted: `KO release ... asks=0 native=0 via=native (override calls=221)` -> T-008 |
| T-001 B tempo | found: `HUNGER calibrated ... full=3.0`, slow share 0.00, no `HUNGER day` |
| T-001 D / E | D found (11 lines, clock qpc); E only `by rule 0.50` x2 (no data value for those factions) |
| T-001 G / H | G `state saved 160 parts`, name = folder; load not seen (new game). H probe storage=207 > 0, isAContainer=0 root open; stock `slow quantum` 12 in 75 min |
| T-003 shelter | only `has none (no town in reach)` x4 (Black Dog_0), one skip `not a shelter template` (Free Traders, right): sample too small |
| T-003 hunters | probe hunters_near 2-3; CAPTURED_NPC package on 5 squads in the save; no `deed: captured npc` this session |
| T-003 ambush / elite | no `hold ... registered` (no nest near); no `elite gate` line (player weak) |
| T-003 rumors / town | rumors moved once (new world), one rumor told; porters 39 walked, 5 back to the crate |
| Castaway | squad 9 (6 start + recruits, not checked); UC bounty on 6: 24-31k (three just above 30k) |
| power armour | kenshi_info `does not exist` 59, of KMM_* only KMM_Cleanup |

## Open problems
- T-008: KO hold answered without the hook; Ore chain breaks before the node.
- RelicRace containers: isAContainer=0 while storage=207 (root not fixed; check in T-008 step 2).
- Conductor world snapshot (rules/conductor_world.json, 19.11) behind the game data (271/159 relations, +59 places);
  refresh is now a plain task (ADR 0005), not yet written.
- NORMAL.dds `Unsupported FourCC` from workshop 2810262017; FallDamage ~19k lines in RE_Kenshi_log; SquadAutonomy
  `Save: Cannot open file` x2 (third-party plugin).
- Flaky under parallel verify: test_links2 need_cat, test_u1_native, test_nemesis; not reproduced alone.
- No log line marks a fight inside the walls (T-007 step 1).

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO; T-001 B tempo, D Gov clock.
