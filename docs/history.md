---
topic: where removed history lives
last_verified: 2026-11-23
---
# History index
Old plans, reviews, journals and audits are not kept in the tree: they mixed history with current facts.
Read any of them with `git show <commit>:<path>`. Current facts: docs/state.md, docs/concept.md, docs/decisions/,
docs/engine/, docs/modules/, docs/tasks/.

## Removed 2026-11-23 (last version in 93cefba)
| path | what it was |
|---|---|
| docs/journal/* | work journals per topic: dedup, merge, diplomacy dialogue, links, native plugin, performance, roads, wardrobe share |
| docs/brainstorm/B1..B4 | 15.11 brainstorm: visibility, progression, verification, coherence |
| docs/core/REVIEW_*.md (the folder docs/core was dissolved 05.12: ASTARTES.md became docs/LORE_ASTARTES.md, MODULES.md became docs/MOD_SET.md), docs/FRESH_REVIEW_20261115.md | reviews of batches 3–7 and of the vanilla course, 15–16.11 |
| docs/core/DEADCODE.md, docs/JUNK_AUDIT.md | dead code and junk audits, 15.11 and earlier (superseded by T-002 step 8) |
| docs/core/BACKLOG.md, docs/DESIGN.md | 15.11 backlog and the first design concept (superseded by docs/concept.md) |
| docs/RESEARCH_*.md | research notes: belongings, player flow, web sources |
| docs/SLOTS_PLAN.md, docs/PALETTE.md, docs/VASSALS.md | proposals never applied: small gear slots, recolour cleanup, vassal alliances |
| docs/BRAINSTORM_ATMOSPHERE.md, docs/PLAYER_SITUATIONS.md | atmosphere brainstorm and player situation list |
| docs/CHECKLIST.md | pre-build checklist (now the build-install procedure and verify_all) |
| docs/streams/WARDROBE_V3_PROGRESS.md | wardrobe v3 progress log |

## Earlier
- docs/archive/ (untracked, local only): decisions before 14.11, handoffs, engine manual drafts.
- Course changes 15.11–22.11 (module removal waves and their reversal): docs/decisions/0001, git log of docs/core/ARCH.md.

## Removed 2026-12-05
| path | what it was |
|---|---|
| docs/generated/LORE_MAP.md | snapshot of the vanilla lore map of 11.11 (replaced by `tools/world_ref.py` on 26.11) |
| docs/generated/WARDROBE.md | wardrobe reconnaissance of 11.11 (built into the wardrobe stream; see docs/modules/data/stream-wardrobe.md) |
