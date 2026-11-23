---
topic: current state of the build (the only status file)
updated: 2026-11-23 06:10
rule: the part above the marker is generated (tools/state_md.py); edit only below it; rewrite, do not append
---
# State

<!-- generated: begin (tools/state_md.py writes this part: modules on/off, installed commit, last session signs) -->
Installed 2026-11-23 06:06: commit 14984df (Tests: shared Lua harness tools/test/lua_harness.py; 67 copied boilerp). mods.cfg 669. KMM_Native 2.7.0 (source).
Snapshot before install: backup/releases/20261123_060553_pre_install.
Runtime modules (23 KMM_Gov names): all on (`rules/features.json` runtime_off). Build switches off: none.
Last analysed session (report 2026-11-23 00:38): 2026-11-22 21:56:08 .. 2026-11-22 23:22:37 (before the last install). Verdict: критичного в логах нет. Lua errors: нет. Crash watch: чисто. Probe: ok=17 fail=0 absent=2 off=12.
Signs seen (13, text as in the report):
- самопроверка: проход завершён (итог ok/fail/absent — раздел «Самопроверка») — 2
- побеждённый лежит: перехват ядра зарегистрирован при загрузке — 1
- побеждённый лежит: сколько раз ядро спросило (calls>0 и asks>0 — окно работает) — 5
- окно после нокаута: побеждённый не встаёт (связать/обыскать/добить) — 7
- поединок: лидерам-конкурентам добавлена реплика вызова — 4
- нагрузка: сводка снимка NPC (сборки/с, стоимость, переиспользование) — 17
- нагрузка по модулям: средняя/пик мс и доля троттлинга — 17
- диалоги: перехват условий ядра работает (реплики по состоянию мира) — 1
- диалоги: флаги мира для города игрока (голод/осада/беспорядки/соперник) — 22
- диалоги: счётчики перехвата условий (calls/cond6/reserved) — 10
- диалоги: ядро спросило зарезервированный код условия мира — 3
- Р-мост: самопроверка прошла, состояния мира KMM отвечают из ядра — 1
- Р-мост: чтение силы фракций видит отряды игрока — 1
<!-- generated: end -->

## Tasks
| id | what | status |
|---|---|---|
| T-001 | package 1: modules fixed at the cause, ten back on | installed 23.11 01:03, signs pending |
| T-002 | repo hygiene (line endings, one switch source, generated apart, dead code, entry point) | installed 23.11 06:06 (14984df); tooling only, no game sign needed |
| T-003 | package 2: deleted modules back with fixes; the hunted world (includes the Elite fix for test_ws_scope) | ready, next |

## Signs to check in the next normal session
| item | sign |
|---|---|
| T-001 A KO hold | debug.log `KO release … native=N via=native`, N > 0; downed NPC stays down for the window |
| T-001 B tempo | tempo.log slow share < 1.00 per day; `HUNGER calibrated full≈3`; no `HUNGER day` with npc_hunger off |
| T-001 D Gov | `modules: … ; clock qpc`, no averages ~1e17, fewer throttle lines |
| T-001 E flee | `flee: … by data 0.40` / `by rule 0.50` |
| T-001 G conductor state | `state saved N parts tag=… name=… currentGame=…`, after a load `loaded via index (N parts)`, `name check … match` (or `lag`: then fix the name source) |
| T-001 H RelicRace / Stock | probe ruin_containers storage > 0; relicrace `free containers N>0`; stock.log `slow quantum` rare |
| T-001 review fixes | `KO release … why=world`; no `no module` while the plugin is alive |
| Castaway start (new game only) | 6 in Flats Lagoon (19462, 47373), skills in template ranges, UC bounty 10–30k |
| power armour out of civilization | no new platoons in power armour in UC/HN/Shek towns |
| kmod REMOVED | kenshi_info.log `does not exist` ≈ 58, of KMM_* only KMM_Cleanup (2) |
| revenge calibration | `Vengeance for …` / `… manhunt` less than once a week |

## Open problems
- Not confirmable offline (T-001): SaveManager.name lag at save time; RelicRace containers=0 root (isAContainer vs StorageBuilding); Stock peak pass.
- Conductor world snapshot (rules/conductor_world.json, 19.11 data) is behind the game data: a fresh gen_conductor run changes 271/159
  relations and +59 places (Reactive World). Refresh = separate task with a save decision (saved S.F follows the faction set).
- NORMAL.dds `Unsupported FourCC` from workshop 2810262017. FallDamage ~19k lines in RE_Kenshi_log.
- Balance at day 8 (22.11 save): player squad (atk+def)/2 = 16 against Dust Bandits 20, Tech Hunters 39, Cyber Punks 66; outside the walls does not feel dangerous (playtest 22.11) — T-003 part 2.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, KMM_Vram, data bridge; Reactive World and CATO.
