---
name: stream-grimdark
kind: data
pillar: P4
status: written
switch: "rules/streams/grimdark.json: enabled (floors); packages.ai.enabled, packages.dialogue.enabled"
files:
  - "tools/streams/grimdark.py"
  - "tools/test/test_grimdark.py"
  - "rules/streams/grimdark.json"

depends_on: ["stream fix"]
last_verified: 2026-12-04
---
# Stream grimdark

One step of the fix stream, right after lorefit. Raises `chance temporary` (floor 60) and `chance permanent` (floor 100) on every
DIALOGUE that a package lists for EV_I_DEFEATED_SQUAD (15), EV_LOOTING_WEAPON_ONLY (32), EV_LOOTING_EVERYTHING (33): the victory
taunts over the downed and the looting barks of the mods. Only raised; records of KMM layers keep their values. No new record, no
new text. Reasons and the groups left alone: docs/ideas/grimdark.md.

Counters (s.report): `grimdark_dialogues`, `grimdark_ct_raised`, `grimdark_cp_raised`, `grimdark_seen_<event>`.
Merged data 04.12: 112 dialogues changed (listed 148 / 21 / 24).
Sign in game: victory and looting lines heard after most fights (log of dialogue events or the owner's session). Not confirmed.

## Unused cruel packages (second pass, `packages`)
Existing packages that no squad or character held, handed to the owners the records name (rules `packages`; chain and reasons in
docs/ideas/grimdark.md). Deltas on existing SQUAD_TEMPLATE and CHARACTER records only: no new record, no runtime, no per-load cost.
Counters: `grimdark_pkg_ai_<key>`, `grimdark_pkg_ai_skip_<why>`, `grimdark_pkg_dlg_<key>`, `grimdark_pkg_dlg_skip_<why>`, `grimdark_pkg_broken` (a package is broken on an empty spoken line, a missing dialogue, line, inherited package, or a conditions/effects ref that is missing or an empty record).
Merged data 04.12: slaver_grab 13 squads (1 already had a grab package), holy_grab 1, nest_eat 7 (40 squads with an at-home package kept
their own), pro_slave 5 characters (10 covered, 15 civilian/shop, 17 without package), okranite 27 characters, 1 package skipped as
broken. Sign in game: `acted`-free (data only); the squads in a save list the added package among their packages; slaver packages
show as the squad's current package when the engine sends its signal.
