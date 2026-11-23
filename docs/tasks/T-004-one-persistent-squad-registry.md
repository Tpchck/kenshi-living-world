---
id: T-004
status: ready (after T-003 is installed)
block: F follow-up
decision: docs/decisions/0001 (one loop, one owner); concept rule 2
install: after architect review
---
# T-004. One registry for persistent squads

## Goal
"Persist a squad, release it, drop orphans" has four owners: Traces NAT (own/ext/keep pools), the Outlaws registry,
Nemesis and the NPC brain, each with its own cap and orphan rule. Make Traces NAT the only one: Outlaws and Nemesis
order their squads through `T.request` with persist/keep, read them back with `T.persistent(k)`, release with `T.unkeep`.

## Rules
- Save compatible: existing Outlaws `o.pk` and Nemesis entries are adopted into the Traces registry on first load
  (no second setPersistentSquad, no release of squads the save already holds); KC.VERSION unchanged.
- Key reuse guard from T-003 S6 (template sid must match) applies to every adopted entry.
- One cap per pool, printed per pool. A full pool refuses the job; no temporary fallback next to the player.
- Switch: `rules/features.json` flag for the adoption step, so a broken adoption can be stopped for one session.

## Acceptance signs
- debug.log: `adopt outlaws:<key>` / `adopt nemesis:<key>` once per entry after the first load; no `persistent FAIL cap`
  storms; Outlaws and Nemesis logs no longer print their own `persistent ok/lost/orphan` lines.
- Save (kmod.py): the number of persistent KMM squads equals the Traces registry count.
