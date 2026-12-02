---
status: accepted (playtest word 02.12)
---
# 0017. A model is the entry; a working, visible mechanic is the exit

Playtest word 02.12: "the behaviour models are the entry point; the exit must be a real, working, observable mechanic".

## Rule
1. Every decision of a model (Conductor, Gov, Traces, Nemesis, Self, Diplo, Outlaws, Fates, Rumors, the data streams'
   rules) ends in an engine lever that changes the world: a squad sent, a raid, a caravan, a town that changes hands, a
   price, a dialogue answer, a spawn, a package, an item on a body.
2. Each decision is written as a chain: decision -> lever -> what the player sees, and where.
3. A decision whose exit is only a number, a journal entry or a log line is not done. It is either wired to a lever or
   listed as Next with the lever it lacks. News (Rumors) is an echo of an exit, never the exit itself.
4. Signs come in two lines: the decision, and `acted <lever>` when the exit fires.
5. Course 3 (ADR 0001) holds: a module without an exit gets a root-cause fix, never a switch-off.

## Applied
- docs/ideas/exit-audit.md: every module's decisions with their exit (WIRED, PARTLY, NONE), the base of the fix waves.
- Task prompts name the chain for each decision they add.
