---
name: Siege
kind: runtime
pillar: P1
status: on
switch: "rules/features.json runtime_off \"siege\""
files:
  - "build/KMM_Conductor/scripts/init/KMM_Siege.lua"
  - "logs/siege.log"

depends_on: ["KMM_Conductor", "KMM_Stock", "KMM_Traces"]
last_verified: 2026-11-23
---
# Siege

## Purpose
- Part of the conductor's attacks on a town become a 3 to 7 day siege: attackers and defenders visible near the player, the town store runs low.
- A siege ends in an assault (town changes owner) or a retreat.

## How it works
- Q4: the siege is an engine campaign. Start through `C.camp()` (`FactionWarMgr:triggerCampaign`, only near the player), bound to the new
  `CampaignInstance` in the attacker's `warMgr.activeCampaigns`; outcome by `currentPhase` (VICTORY 3 town fell, RETREATING 2 lifted, ASSAULT_2_HAPPY 4
  buy-off).
- Far world: slot `S.ext.siege`; Stock fields `s.siege` / `s.cut` (production x0.4, market and caravans shut), extra loss of food and medicine.
- Caravans heading to the besieged town are turned back (ROADS `tr`). An owner change edits the model like `act("capture")` plus event `town_captured`.
- Limits: at most 2 sieges, town cooldown 30 days, one siege per attacker, player towns and capitals are not stormed.
- Campaign unavailable: fallback roll (marker `fallback roll`). While the engine campaign is alive Traces places no squads of its own.
- camp_end hook (exit wave 4): an engine campaign end makes the next tick read the campaign list at once, so bound sieges settle by the engine outcome; the hook carries no campaign id, so an unbound fired siege keeps its fallback roll. `hook camp_end:` line counts calls (`acted outcome`).

## State and switches
- `S.ext.siege` in the conductor save. Switch `runtime_off` entry `siege`. Load gate: no work while `KMM_Gov.busy()`.

## Known defects and their root cause
- Marked "remove" in wave 3 (ARCH 19.11) as a duplicate of the vanilla campaign; ADR 0001 reverses it: the module decides, the campaign executes.
- No `setPersistentSquad` in this file: squads come only through Traces requests, which make them persistent.

## At the walls (T-007 step 2)
- Besieger squads are requested (only while the player is within T.window of the town, separately from the defenders: `s.visa`) with `gate = true`: Traces spawns them near the gate point of the besieged town with the vanilla patrol package 5201 and no target town; they fight only what the engine
  brings to them. Storm squads are counted on their own side (`s.keys.s`). The storm request stays as before (walks into the town: the breakthrough).

## Signs in save/log
- logs/siege.log (not yet present in the repo logs): `storm`, `lifted`, `owner changed`, `campaign stalled`, `campaign not started`.
- Save: `CampaignInstance` of the attacker with the defender as enemy; town owner change in GAMESTATE_TOWN.

## Duplicates
- Vanilla military campaigns aim only at the player's town; war between NPC factions shows only through relations and raids. Siege is the NPC-vs-NPC case.

## Fallback roll on the ground (exit wave 3)
Fallback withdraw: defender strength x0.97 and a `siege_sortie` event (a = besieger, b = defender; Traces COLUMN_OF "b" = the defender column; Rumors mute it, siege_lifted tells the outcome; log `acted column`, stat `fb_repelled`). Fallback storm already ends in town_captured (garrison, refugees). Damaged gate: no lever.

## Damaged gate (exit)
A siege that reached the storm phase (walls broken) and then ended (storm, sacked, withdraw, lift) cuts the town's stock: `s.cut` (caravans out)
for `gate_days` (5) and `s.siege` (market tight) for half of it. Sign in logs/siege.log: `acted gate_damaged`; counter `ext.siege.gates`.
Town variants (LINKN) are owner-based only, no damaged-gate variant exists in the data, so none is used.
