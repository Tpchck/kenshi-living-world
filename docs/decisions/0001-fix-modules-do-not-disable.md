---
date: 2026-11-22
status: accepted
supersedes: the removal waves of 2026-11-18 and 2026-11-19 (ARCH.md history)
---
# 0001. Fix modules at the cause; do not switch them off

## Context
Playtest 22.11: switching off built modules instead of solving their problem is a critical logic error.
Git shows that no runtime module was switched off or deleted for a bug of its own. Every removal came from a
course decision ("own world", "duplicate of data"): 9f05c9b, 98fb998, a4f55e1, 410f9dc. The only proven runtime
crash (Town, 17.11 23:49) was fixed in 80958e1, and the module was deleted 33 h later anyway.

## Decision
- A module with no effect or a bad effect gets a root-cause fix.
- A switch is an emergency stop for one session (crash, broken save), with a repair task in docs/state.md.
- A module and data that run the same loop are merged: the module decides, the data executes.
- Modules off since 18–19.11 come back (package 1). Modules deleted in a4f55e1 and 44459e8 come back with fixes
  for their known defects (package 2).

## Consequences
docs/architecture.md sections on removal waves are history. Checks in the build and the reviewer ask "what is broken
and how to fix it", not "what to remove".
