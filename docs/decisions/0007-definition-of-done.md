---
date: 2026-11-27
status: proposed (numbers N=3 and 30 days are a proposal; the owner may change them)
supersedes: none (ADR 0005 stays in force until the build is ready; it is lifted by the ADR named in Consequences)
---
# 0007. When the build counts as ready

## Context
Until now "done" was set per task (docs/state.md: written, in build, installed, confirmed in game). Nothing says when the
whole build is finished, so every audit adds scope and the save is broken again and again (ADR 0005).

## Decision
The build is ready when all four hold:
1. Stability: 3 ordinary sessions in a row, at least 60 minutes of real time each and at least 30 game days in total,
   with no new crashDump, no Lua error from a KMM module and at least one in-session world load among them.
2. Pillar signs (docs/concept.md P1-P5), read passively from logs and saves:
   - passive signs are visible in any ordinary game; each must be seen in every one of the 3 sessions;
   - random signs are counted when they happen; each pillar needs at least one random sign seen once over the 3 sessions.
   The owner never starts a game to provoke a random sign. A sign still missing after the window is judged by the owner.
3. No defect that breaks the save: the save loads, saves again, and no module rewrites state in a way a later load rejects.
4. Every module is on (`runtime_off` empty) and every task of the freeze list is at least installed.

Signs per pillar (the columns repeat in docs/state.md, "Pillar checklist"):
| Pillar | Passive | Random |
|---|---|---|
| P1 | squads sit in towns, outposts and ruins; caravans on roads; stalls restocked, prices follow shortage | NPC-vs-NPC fight or capture away from the player |
| P2 | hunter squads near roads (biome data) | NPC captured or carried by hunters; ambush on a hot road |
| P3 | bar talk and chronicle lines (Rumors); boss blueprints and WANTED posters in the data | a boss dies and survivors, marauders or a revenge campaign follow |
| P4 | named NPCs with rank and persistent squad in the save (Nemesis); elite guards at rich towns | a defeated rival meets the player again; combat skills rise after strong fights |
| P5 | bars and town staff wear no RELIC, T5 or power armour; guards at gates | a raid or siege at the walls; a fight inside only after a breakthrough |

Restart window: there is one last window in which everything that breaks the save is collected and installed together
(a new Castaway game starts after it). After the window the campaign is protected: a change that breaks the save
waits for the end of the campaign or is rewritten as compatible.

After readiness, in this order: content freeze (fixes only); a new ADR that returns save compatibility (it lifts
ADR 0005); cleaning of the public repository history (merge messages with tool branch names and review lines);
publication, and only on the owner's word.

## Consequences
docs/state.md carries the pillar checklist; a session report fills it. The task list stops growing at the freeze.
