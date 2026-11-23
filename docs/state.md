---
topic: current state of the build (the only status file)
updated: 2026-11-23 06:00
rule: the part above the marker is generated (tools/state_md.py); edit only below it; rewrite, do not append
---
# State

<!-- generated: begin (tools/state_md.py writes this part: modules on/off, installed commit, last session signs) -->
Installed 2026-11-23 01:03: T-001 package 1 (d6999f6 + 9d47cca). mods.cfg 669. Kenshi 1.0.65 Steam, RE_Kenshi 0.3.5,
KenshiLua, KMM_Native 2.7.0. Snapshot before install: backup/releases/20261123_010329_pre_install.
Runtime modules: all on (`rules/features.json` runtime_off = []).
Last analysed session: 2026-11-22 21:56–23:30, no crash, Lua errors 0, probe 17 ok / 0 fail.
<!-- generated: end -->

## Tasks
| id | what | status |
|---|---|---|
| T-001 | package 1: modules fixed at the cause, ten back on | installed 23.11 01:03, signs pending |
| T-002 | repo hygiene (line endings, one switch source, generated apart, dead code, entry point) | in progress (step 1 done: 670e2a0, 93cefba) |
| T-003 | package 2: deleted modules back with fixes; the hunted world | ready, after T-002 |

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
