---
date: 2026-11-24
status: accepted (playtest 24.11: "save compatibility is the lowest priority; I will not keep playing until the build is finished")
supersedes: project rule "every change is compatible with the running save; never raise KC.VERSION"
---
# 0005. Save compatibility is the lowest priority until the build is finished

## Context
The owner will not continue a long campaign until the build is complete. Adoption steps, migration code and
"apply only to new spawns" limits cost time and add risk without serving play.

## Decision
- A change may break the running save. Signs are read from a new game (Castaway start).
- KC.VERSION may be raised when a change needs a clean state.
- Migration and adoption code is not written unless a task asks for it.
- The world seed stays fixed: build output must stay deterministic.

## Consequences
T-004 drops its adoption step. Task files state "new game" in their acceptance signs. The rule returns when the owner
starts the long campaign again (a new ADR).
