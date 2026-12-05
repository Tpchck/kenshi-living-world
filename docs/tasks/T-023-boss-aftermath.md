---
id: T-023
status: installed 2026-11-27 06:02 (main with T-018 step 6, T-022); signs wait for a session in a world where a boss falls
block: audit 27.11 block E (E8 arrival dialog, E3 remnants), the living world
decision: docs/decisions/0001, 0005
install: done with T-022
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-023. A fallen boss is remembered by the fighters and the leftovers are his own

## Done
- tools/streams/living.py row `_arrival`: a dialogue on the biomes of the boss's roaming squads, under the revenge world state;
  a fighter of the player says one or two English lines ("X's crew is scattered across A, B and C"). Switch: rules/living.json arrival.enabled.
- `_aftermath`: the remnant squads of a boss are clones of the weakest own roaming squads of his faction (not the nameless
  marauders 1307 and drifters 3950). Four bosses without a suited squad lose their records (new game, ADR 0005).
- Test: tools/streams/test_living.py (in verify_all).

## Acceptance signs
- A new game: after a boss falls, remnants of his faction appear in his biomes; a fighter of the player enters the biome and
  the arrival line is heard; the lines name the boss and real biomes.
