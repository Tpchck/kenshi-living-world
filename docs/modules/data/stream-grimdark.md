---
name: stream-grimdark
kind: data
pillar: P4
status: written
switch: "rules/streams/grimdark.json: enabled"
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
