---
name: stream-diplo
kind: data
pillar: P1
status: on
switch: "rules/streams/diplo.json (astartes_orders.enabled; rel_effects, CLOSED_KINDS)"
files:
  - "tools/streams/diplo.py"
  - "tools/streams/_diplo_check.py"
  - "tools/streams/_diplo_dlg_check.py"
  - "rules/streams/diplo.json"
  - "build/KMM_Diplo/KMM_Diplo.mod"

depends_on: ["runtime Diplo"]
last_verified: 2026-11-23
---
# Stream diplo

## Purpose
- Data of the player's diplomacy by dialogue (runtime Diplo decides, the data speaks).

## How it works
- New records: DIALOGUE "KMM Diplomacy" (PLAYER_TALK_TO_ME), open only when the speaker carries the Envoy's Seal ("target has item"), a tree of DIALOGUE_LINE
  (greeting -> submenus treaties / tribute -> farewell; player offers: non-aggression, trade, alliance, tribute demand), DIALOG_ACTION (conditions
  `DC_PLAYERMONEY`, actions
  `DA_TAKE_MONEY`, `DA_GIVE_MONEY`, `DA_AFFECT_RELATIONS` with sums in data), ITEM seal and tokens.
- Faction answers (agree / counter-demand in 2 tiers / refuse) are chosen by tokens Lua gives; fallback "not today".
- Wave 3 (19.11): oath, demand of submission, vassal tribute payment and treaty break were removed from the parent lines (`CLOSED_KINDS`; records stay for the
  save), letters are no longer given.
- Writes build/KMM_Diplo/scripts/kmm_diplo_data.lua (faction strength, neighbours from rules/conductor_world.json).
- World lines (S4): guard monologues (chance 30, event 3) sit only in the packages Empire Gate Guard 9660, Indie faction guard 42081 and Shop Guard 14354. The four law patrol packages (9831, 15760, 5210, 41685) belong to living law, street and carriers on the same event: the engine pick among several dialogues of one event is undocumented, so a flavour line must never crowd out a search. One owner per patrol package. Sign: the `world_packages` counter holds 4 fewer packages.

## State and switches
- Rules; `astartes_orders`. Records keep their sid for the save.

## Known defects and their root cause
- ARCH.md still names the decision "by the conductor model"; the runtime reads vanilla relations (see runtime Diplo).

## Signs in save/log
- DIPLO_WORLD / DIPLO_COND lines in debug.log; relation deltas in the save.

## Duplicates
- Third-party diplomacy (Social Lives, Strategic Ambiguity) is a different dialogue; this one is open only with the seal.
