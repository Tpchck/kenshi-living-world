---
name: stream-synergy
kind: data
pillar: P3
status: on
switch: "rules/synergy.json: revenge, ladder, importance, reactions, recognition, loot, posters, hunts (enabled flags)"
files:
  - "tools/streams/synergy.py"
  - "tools/streams/test_synergy.py"
  - "rules/synergy.json"
  - "rules/synergy_sids.json"
  - "rules/synergy_sids.json"

depends_on: ["stream fix", "vanilla campaigns"]
last_verified: 2026-11-23
---
# Stream synergy

Part of the fix stream (called at its end). Every part has its own switch and `s.report` counters `syn_*`. Nothing invents a mechanic: records copy what
vanilla uses.

## Purpose
- Kill a named boss and his faction seeks revenge; lose to him and a bigger follow-up comes; win and a tribute / visit follows. Gangs remember the player,
  post WANTED boards, hunt him.
- Bosses carry their own blueprints; gang leaders greet the player with recognition lines.

## How it works
- `revenge`: WORLD_EVENT_STATE "<name> is not alive (player)" (NPC is NOT + player involvement, like "Bayan is not alive (player)") and a FACTION_CAMPAIGN
  with the values of the vanilla
  revenge campaign, listed in FACTION `campaigns`. Start for a player with no base (2caad0e): the hostile reaction line of the victim faction (world state)
  carries `trigger campaign` 12-72 h at 25 %.
- `ladder`: loss trigger -> bigger campaign (120-180 h, as "Shek Assault Return"); victory trigger -> tribute / visit campaign.
- `importance`: unique leaders with `faction importance` 0 raised. `reactions`: monologues gated by the new state and "my faction" (hostile for the victim,
  grateful for his enemies).
- `loot`: a boss without blueprints carries the blueprint-only RESEARCH of his own gear (armour or weapon only, never RELIC tier, never one another NPC
  carries).
- `recognition` (wave 2): monologues in leader packages gated by `DC_MET_TARGET_BEFORE` and `DC_I_HATE_THIS_GUY` (engine sets no `LT_*` tag toward the
  player).
- `hunts` (wave 2): gangs with no campaign at characters get a "KMM hunt" campaign (target characters, own squads, vanilla player-enemy state); started by a
  monologue with `trigger campaign`,
  never at random (chance per day only works with territorial triggers, which need a player base). 29 hunts. `posters`: WANTED poster in the vendor list of a
  paying faction and on the boards.
- Touches only: FACTION `campaigns` (add), CHARACTER `faction importance` (raise) and `blueprints` (add), DIALOGUE_PACKAGE `dialogs` (add), VENDOR_LIST
  `items`, BUILDING `limit inventory`.

## State and switches
- Switches in rules/synergy.json. Chances calibrated per game week (996e688): revenge chance per day 0.05, ladder 35 %, hunt start 15 %, recognition 35 %,
  reactions 20 %.
- Records keep their sid via rules/synergy_sids.json (append only); campaign and world state records in saves are never renumbered.

## Known defects and their root cause
- Campaigns without a reachable start would be empty data: invariant `campaign_starts` in verify_all (2caad0e). Chance per day does nothing for
  non-territorial campaigns (fcs.def), hence encounter triggers.

## Signs in save/log
- Save: active campaign "... seeks revenge" after a boss died, world state "<boss> is not alive (player)" true; kmod.py FACTION.campaigns; WANTED poster items
  in bars.

## Duplicates
- Runtime Nemesis and Outlaws cover the personal rival and the model criminals; they must not start campaigns that synergy already starts for the same gang.
- T-010 (2): the build writes `build/KMM_Conductor/revenge.json` (names with a revenge world state, ours and vanilla); Nemesis makes no avenger for them.
