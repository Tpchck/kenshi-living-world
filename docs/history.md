---
topic: where removed documents live
last_verified: 2026-12-17
---
# History index
Old plans, reviews, journals and audits are not kept in the tree: they mixed history with current facts. Read them in git
(`git log --stat -- docs/<path>`). Current facts: docs/state.md, docs/concept.md, docs/decisions/, docs/engine/, docs/modules/.

| removed path | what it was | now |
|---|---|---|
| docs/journal/*, docs/brainstorm/B1..B4, docs/streams/WARDROBE_V3_PROGRESS.md | work journals, brainstorm, wardrobe progress log | none |
| docs/core/REVIEW_*.md, docs/FRESH_REVIEW_20261115.md, docs/core/DEADCODE.md, docs/JUNK_AUDIT.md | reviews and dead-code audits | none |
| docs/core/BACKLOG.md, docs/DESIGN.md | first backlog and design concept | docs/concept.md, docs/final.md |
| docs/core/ARCH.md | early architecture and course changes (module removal waves and their reversal) | docs/architecture.md, docs/decisions/0001 |
| docs/core/ASTARTES.md, docs/core/MODULES.md | (folder docs/core dissolved) | docs/LORE_ASTARTES.md, docs/MOD_SET.md |
| docs/RESEARCH_*.md, docs/BRAINSTORM_ATMOSPHERE.md, docs/PLAYER_SITUATIONS.md | research notes, atmosphere and situation lists | none |
| docs/SLOTS_PLAN.md, docs/PALETTE.md, docs/VASSALS.md | proposals never applied | none |
| docs/CHECKLIST.md | pre-build checklist | skill build-install, tools/verify_all.py |
| docs/generated/LORE_MAP.md | vanilla lore map snapshot | `tools/world_ref.py` |
| docs/generated/WARDROBE.md | wardrobe reconnaissance | docs/modules/data/stream-wardrobe.md |
