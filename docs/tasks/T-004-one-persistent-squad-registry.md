---
id: T-004
status: installed 2026-11-26 12:39 (main 0055824), signs pending (docs/state.md)
block: F follow-up
decision: docs/decisions/0001 (one loop, one owner), 0005 (no save adoption); concept rule 2
install: after review
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-004. One registry for persistent squads

## Goal
Traces NAT (KMM_Traces.lua:619-802) is the only code that calls `setPersistentSquad` for KMM squads. Today five owners
persist, release and drop orphans, each with its own cap: Traces NAT, Outlaws (KMM_Outlaws.lua:745-919), Nemesis NPC brain
(KMM_Nemesis.lua:1202-1217), RecruitRace (KMM_RecruitRace.lua:331-434) and Fates (already a Traces client: the pattern).
Predators `pred_sq` rows are hold-package rows and already read `T.persistent`: they stay.

## Traces API (extend NAT, export in the KMM_Traces table)
- Pools: own, ext, keep (Fates), outlaws, nemesis, recruit. Caps in NAT.CAP, defaults = today's module caps
  (outlaws 12, nemesis 6, recruit 6), overridable from conductor params.traces `nat_<pool>_max`. Module pools behave as
  keep (no release by age). One line per pool in the native stats: `pool <name> used/cap`.
- `request{..., pool = <name>}`; `claim(pl, fid, kind, pool)` -> key | nil, why (NAT.persist for an existing platoon);
  `release(k)` (now if loaded, else due: NAT.step releases on load, then removes the entry); `find(k)` -> platoon, loaded
  (template guard); `rekey(old, new)`; `pool_free(pool)` -> used, cap.
- A full pool refuses: request false, claim nil "cap"; no temporary squad instead.

## Clients
- Outlaws: the gang job carries `pool = "outlaws"`; `o.pk = keys[1]`; M.mat keeps only the package part; M.adopt uses
  T.find (leader-name fallback -> T.rekey); M.release -> T.release; M.lose, O.orph, M.orph_step go (NAT.step owns lost
  and orphan handling).
- Nemesis brain: N.npc_persist -> T.claim(pl, r.f, "nemesis_npc", "nemesis"), `r.pk = key`; `r.pk = "own"` stays a
  marker "not ours". Bug at KMM_Nemesis.lua:1149: `if vr.pk then setPersistentSquad(false)` also fires for "own" (town
  residents and other squads that were persistent before) -> release only through T.release(vr.pk) for a real key.
- Nemesis company / rescue / debt (KMM_Nemesis.lua ~1547, ~2023, ~2081): temporary squads 2-2.5 km from the player
  (concept rule 2) -> `persist = true` (ext pool, age out).
- RecruitRace: M.finalize -> T.claim(pl, fid, "recruit", "recruit"); a full pool -> the race does not start (check
  pool_free at race start); FIFO eviction -> T.release(old.pk); M.house and R.orph -> T.find / T.release.
- No adoption of old save entries (docs/decisions/0005): old `o.pk`, `r.pk = "kmm"`, `taken[].pk` are ignored on load.

## Acceptance signs (new game)
- grep gate in verify_all: `setPersistentSquad` only in KMM_Traces.lua.
- debug.log `pool <name> used/cap`; no `persistent FAIL cap` storms; outlaws.log / recruitrace.log / nemesis.log no
  longer print their own `persistent ok/lost/orphan/released` lines.
- Save (kmod.py): persistent KMM squads = Traces registry count; the town residents of a killed named NPC stay persistent.
