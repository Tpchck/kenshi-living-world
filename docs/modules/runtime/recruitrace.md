---
name: RecruitRace
kind: runtime
pillar: P4
status: on
switch: "rules/features.json runtime_off \"recruitrace\""
files:
  - "build/KMM_Conductor/scripts/init/KMM_RecruitRace.lua"
  - "docs/core/RECRUIT_RACE.md"
  - "logs/recruitrace.log"

depends_on: ["KMM_Gov", "KMM_Conductor", "KMM_Probe"]
last_verified: 2026-11-23
---
# RecruitRace

## Purpose
- A rival takes the recruit before the player does: the best bar recruit gets a race timer; when it ends Drifters or a rival faction walk off with him.
- The recruit is later met in the world as a member of that squad.

## How it works
- Player in a town, a bar recruit nearby (squad of a "Recruits list ..." template, not unique, not slave, not player). Best by
  `CharStats:getOverallSkillLevel_0_100`; the recruit says a grim hint (`say`). Poll per `tick_s` from `KMM_Gov.snapshot`.
- Hire by the player (notify `PlayerInterface::recruit`) cancels the race (bus `recruit_kept`).
- Timer end: `Faction:createNewEmptyActivePlatoon(template, permanent, pos)` -> `Character:setFaction` -> `Platoon:setPersistentSquad(true)` ->
  `Blackboard:replaceAIPackage("Wandering from town to town")`; bus `recruit_taken`. A mercenary watch buys guards (`setContractJob`).
- Probe of `setFaction`: first transfer under a crash guard (state/probe_rr_*.lock/.off); crash -> `state/recruitrace.off` forever; unconfirmed
  faction after `confirm_n` ticks -> off until restart. The squad is temporary until the faction is confirmed.
- Slave race seller: a loaded trader or slaver who owns the slave; else, for a slave seen caged (`KMM_Gov.captive`), the faction of the town
  he is caged in (`TownBase:getFaction`, probe `rr_cage_town`; never the player's). The rival squad is not of that town faction. Rumour only.
  Older scan lines printing "owner hand ?" had that text fixed in the format: they never showed what the owner was.

## State and switches
- `S.ext.recruitrace` in the conductor save; one race at a time, at most one loss per game week, `persist_max` taken records; the squads are in the Traces registry (pool recruit, cap 6: a full pool makes the race wait and releases the oldest taken recruit).
  Switch `runtime_off` entry `recruitrace`.

## Known defects and their root cause
- Marked off 19.11 with no bug of its own. Review batch34 / batch5 items are folded in (pointers not kept, orphans released, no direct field write).
- Race waits for an unloaded recruit instead of lapsing (44459e8).

## Mod uniques (T11)
A rival may also claim a mod unique standing in a bar (any squad template, loaded within near_r): the names come from the recruits stream
(`build/KMM_Conductor/recruit_uniques.json`: reachable mod uniques with a join action or the guild hire dialogue, vanilla uniques stay out).
Same lever (`setFaction`), same guards and limits as a bar recruit; no new engine call. Unproven in game.

## Signs in save/log
- recruitrace.log: `rival uniques loaded: N names` (once), `rival eyes unique <name> (skill N) in <town>: <fid>` at the race start, `rival took unique <name> by <fid> at <town>` when the transfer is confirmed.- recruitrace.log: `recruit hook ok`, `slave rumor ...`; debug.log `[KMM_RecruitRace] lever ...`. Save: a Drifters platoon holding a former bar recruit.
- `slave rumor <name> (skill N, seller <fid>[ by the cage's town]): ...`. Without one, once per launch: `slave scan: N slaves near, none fits
  (owner loaded a, unmatched b, none c, player's d; sold by the cage's town e, not caged f, town faction unread g; skill below 8: h;
  unmatched owner: hand <string>, character of <fid>, trader <bool> | no character)`: it names the gate that still closes the race.

## Duplicates
- Vanilla recruit bars and stream living `bars` (gang survivors) supply recruits; the race only decides who loses one.
