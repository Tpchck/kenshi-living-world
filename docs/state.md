Installed 2026-12-17 18:36 (v1.3): 673 mods, verify_all OK (1 warning: the MEGA header edit of that hour, since undone), build +
verify + install 13 min 39 s (18:23:01-18:36:40). KMM_Native.dll 2.13.1 unchanged. Snapshot of the previous install:
backup/releases/20261217_183632_pre_install. The 17.12 Workshop update renumbered sequential sids (rules/sid_lock_accept.json):
the owner starts a new game on this install.
The freeze of 05.12 ended 17.12 with the move to Meitou (decision 0019). Third-party edit (01.12): WorkForCats.ini wages 6/60 (backup/third_party).

## Summary of v1
~670 mods merged offline into one game (KMM_Merged, KMM_Fix and the streams); the Lua runtime under KMM_Gov; KMM_Native.dll;
docs/final.md: all 33 rows installed or built, 23 confirmed in game (sessions 05-06.12, harness run 17.12).
`backup/`, `logs/` and `state/` are local folders, not in the repository (git-ignored).
Rollback: rollback.bat (tools/release.py rollback); safe_mode.bat turns every KMM_* off except KMM_Merged.mod.

## Move to Meitou (decision 0019, from 18.12)
The owner's game stays on v1.3 (original engine) until the switch. Target: the build as a layer on Meitou (pinned v0.33.0
in state/meitou_bin; SDK .NET 11 in state/dotnet11). Design: docs/ideas/meitou-design.md. Audits and research: state/meitou_audit.
- Proven (headless Meitou runs, logs in state/meitou_runs): 673 mods load in order; a 935 s new Castaway game without a crash;
  KMM_Meitou (meitou/KMM_Meitou, tools/meitou/build_mod.py) loads, finds its features, ticks; our 8 Lua mods are turned off
  under Meitou by replacesScripts (0 Lua lines in the run log).
- Wave 1 (running 18.12 night): features director, economy, survival, fates, hunters, diplomacy, each in C:/wt-m-<id>.
- Wave 2: siege, racket, nemesis, rivals, rumors, surgery. Wave 3: Meitou mods.cfg (ports, dropped plugin mods), the build
  installs KMM_Meitou. Wave 4: review, graphics preset for this machine (90-100 fps p95), the owner's launch set-up, old
  layers out of the tree.
- Open for the owner: the player's fatigue and slowdown (old Tempo) is not ported; taking it away needs his word.
- Repo: README and architecture lead with the move; tag v1.3-original (local); nothing pushed.

## Release v1.3 (17.12, original engine)
Harness on our 673 mods (docs/engine/harness.md); a harness run of 8 game days: no crash, Lua errors 0, self-check 47/47,
R2 weapons proved. "Mods warning" at launch: cause unknown (details: git log of docs/engine/harness.md). Left from the opus
review: N1 the harness plugin unmutes Kenshi in the mixer; N2 its pipe is open in the owner's sessions.

## Unproven in game
Rows of docs/final.md not seen in an idle 8-day run: A1, A4, B7 (stock ran, no shortage shown), B9, C1 (no till or restock
event), C4, C6 pack path, F2, F3, F5, F6, G1. The successor spawn of a D2 twin; C8 ripple; ws_set on our states; far spawn;
XP curve 5/30 (ADR 0012). The on-load state kept across the epoch (no save was loaded in the run).

## Open problems
- Merc hire 0/62, slave trade 0/62 (conditions); Traces spike 165 ms; T-009; ~400 craft-only pieces without a wearer.
- SquadAutonomy.dll (updated 17.12, "Cannot open config file" at start) and KenshiHarness.dll are the first suspects of a crash.
- Per-module daily counter lines (acts, visible acts, failures) of final.md "Done" do not exist in the logs.

## Next
1. The move to Meitou (section above): wave 1 acceptance, a headless run per feature that reads its first-call and acted
   lines; then waves 2-4. The full-scale rework of playtest 15.12 is this move (decision 0019).
2. The Meitou graphics preset for this machine (playtest 17.12 and 18.12): each setting's cost, then 90-100 fps p95 in a 240 s
   run on our mods with no agent or build running (state/meitou_tools/run_meitou.ps1), once the code mod carries its load.

## Layers confirmed in game
Build, plugin, atmosphere, Formations, load gate, R1 world state, KMM_Vram, data bridge; Reactive World and CATO; tempo, Gov clock;
start, hunger, tills, wallets, rackets, nemesis birth, worker-free load; journal echo, routine bias, trace hooks; R2 weapons by
handle; the harness.
