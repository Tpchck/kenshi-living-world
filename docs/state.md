# State (the only status file)

Safe point `meitou-safe-1` (18.12, local tag). Meitou v0.33.0 is pinned (state/meitou_bin); the build runs on Meitou only (decision 0019).
Installed 2026-12-18 19:01: 673 mods in the source order, 638 on Meitou; verify_all OK with 1 warning (MEGA - Item Integration Patch
differs from its Workshop copy). Data mods and code mod are of the same sources. Nothing is pushed; publication after the stable build.
Back to it: `git checkout meitou-safe-1`, then skill build-install.

## Proven by the two runs of the safe point
| run (state/meitou_runs) | what | read |
|---|---|---|
| 20261218_190203_safe_A | new Castaway game, 48 game hours, shipped config, saved | exit 0, 0 faults, 15 first calls ok, 275 s |
| 20261218_190643_safe_B | loads that save, 24 hours, short test cadences | exit 0, 0 faults, features and platoon tags back from the save, 166 s |

`python -I -X utf8 tools/meitou/run_report.py <run>` prints either on one page.

## Features: what was seen (cut2 = 20261218_141042_cut2, short cadences; safe_A = shipped config)
| feature | seen acting | not seen |
|---|---|---|
| director | patrols, caravans, scouts; own campaigns (cut2) | a campaign of ours on the shipped cadence within 48 h |
| siege | a town changed hands (cut2) | the same on the shipped cadence |
| survival, hunters | flight and shelter; hunts and contracts (both) | - |
| nemesis | birth and return with escorts (cut2) | the full circle; no rival in safe_A |
| racket | rounds, refusals, raids asked (both) | a payment: unloaded towns have no purses (broke 3 of 14) |
| rivals | expeditions go and come back | a relic brought home; a recruit race |
| rumors | lines said (cut2) | a line in safe_A (no speaker near) |
| economy | campaign drain | a trade, a price change, a shortage |
| fates | 312 states and 2 drug markets claimed | a fallen boss |
| diplomacy, surgery | load, hooks in place | anything: they need the player's actions |

## Open problems
- The director picks towns the data gives no version for the attacker: the siege is won and nothing changes (no_variant 2 in safe_A).
- 6 rivals of one kind were born in one fight (cut2); hunters find no band for most prey (no_hunter 516 of 536 in safe_A).
- 19 plugin mods have a Meitou port on the Workshop, none is subscribed: their functions are absent (rules/meitou.json "ports").
- Old-engine code and docs are still in the tree (Lua, tools/cpp, tools/harness, docs/modules/runtime, docs/tasks); docs/final.md statuses
  were proven on the original engine and count as unproven on Meitou.
- The source checkout state/harness_src (1c6921d) is newer than the pinned DLLs.
- Local edit kept: WorkForCats.ini wages 6/60 (backup/third_party).

## Next (one item per session, in this order)
1. Clean-up of the old layer: the JSON the code mod reads moves from build/KMM_Conductor to data/runtime (the old path
   is also named in the working rules); then Lua, plugin, harness, their tests
   and docs leave; final.md, README, architecture, ideas rewritten for Meitou; lore errors W1-W4 of state/meitou_audit/L1_lore.md. Check: data
   mods byte-identical before and after, a 24 h run. Tag `meitou-safe-2`. `git stash` 1 (paused 27.11: faction temper, extortionists, race
   rules) is read for ideas first.
2. Engine v0.35.0 with the source on the same tag, runs A and B again; `ISpawnCustomizer` and the wider `SpawnOptions` where they shorten our
   code; then the 19 ports and a run with them.
3. Each feature proven or cut: economy, fates, diplomacy and surgery by the control channel, nemesis, siege with director, rivals, racket.
4. Contents of the mods: repeats of the engine, fully covered records, pieces without a place; a list of verdicts first.
5. Stable version: a 10-day run with a reload; run.sh gets a switch for a run with graphics (now always `--no-gpu`), then graphics
   for this machine (90-100 fps p95 over 240 s), one review, play_meitou.bat, changelog, tag v2.0, one clean commit to the owner's repo.
