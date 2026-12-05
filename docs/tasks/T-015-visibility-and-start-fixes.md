---
id: T-015
status: installed 2026-11-26 12:39 (main 0055824), signs pending (docs/state.md)
block: global audit 26.11 of the installed wave (main 90b5b9b), before the first playtest
decision: docs/decisions/0001 (fix at the cause), 0004, 0005, 0006
install: with this wave, after review of the runtime steps
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-015. The world the player sees, and the Castaway start that fails silently

## Why
Audit 26.11 (read-only: code, final world, saves 24.11 "Ordo Hermeticum" and 13 more):
- The world moves but the player hardly sees it: 24.11 session, 18 world events, 1 reached the player
  (rumors.log VISIBILITY pct=5.6).
- Castaway start: the Dust Bandit raid (711021-KMM_Fix) cannot trigger. Range 8-20 km is measured from Dust Bandit
  towns; the only placed one, Dust King Tower, is 73 km from the start. Save 24.11: flag on, 0 campaigns.
- The strongbox sells on day 1 at Flats Lagoon, 434 m from the shore (Free bank 100 000, Cyber Punks robotics 80 000).
- A Flats Lagoon bar squad sells RELIC power armour blueprints.
- Non-Latin unexplored names show on the map.
No new mechanics: each step fixes something already built at its cause.

## Steps (one commit each; targeted tests; verify_all green at the end of the wave)
L1. Rumors (build/KMM_Rumors/scripts/init/KMM_Rumors.lua):
  - the form key becomes type + form + actor, with a cooldown of a few days; the yearly lock stays for story_* only;
  - road delivery: the leader of a squad the player meets tells a nearby event on approach, and the journal gets a
    line for a near event when no speaker is around;
  - heralds speak: herald radius matched to the real arrival distance (1800-3200), or a line when the traveller is in
    the player's town.
L2. Traces / Elite / Self / RecruitRace:
  - kmm_elite.lua: pcall around the spawn; when it returns nil, return false before shelf spend, last_spawn and
    elite_seen;
  - KMM_Traces NAT.walled: walled towns cached once, squared radii, no pcall inside the loop;
  - probe_call: getName on its own key (every=false), apart from town_gate;
  - NAT.GEAR.cap_character:
    - skip equipped items;
    - run under a probe lock, after the faction change is confirmed;
  - persistent squads:
    - NAT.find rekeys by template + leader name (herds lost minutes after spawn);
    - the lost/orphan paths call setPersistentSquad(false);
  - the first-hour band:
    - takes the target-town check / gate-ring spawn that the T-007 columns use;
    - logs a line when it is dropped;
  - KMM_Self knockoutForceTimer: only the fallback when the native hook is missing;
  - first-call probe locks for NAT.held and CA.vs_player;
  - RecruitRace: the race survives the recruit's unload and resolves on the next load.
L3. Pace and Ore:
  - the world model's first tick on day 1-2, with events biased toward the player's region (the story's first quiet
    stays);
  - kmm_ore.lua:
    - writes _resourceMiningLevel and setName only on player-owned and unowned mines;
    - pcall around getObjectsWithinSphere.
D1. Castaway start and what catches the eye (tools/streams, rules/streams):
  - raid:
    - a Dust Bandit camp placed in the KMM_Fix level file under the Castaway world state, 8-20 km from Flats Lagoon
      (like the barge wreck);
    - the campaign inherits 59669 "BASE normal assault";
    - the empty announce dialogue 710549 is filled or dropped;
  - strongbox:
    - illegal goods also in the Free Traders, Tech Hunters, Machinists and Cyber Punks cultures (the fence stays the
      Thieves Guild in The Hub);
    - an item template with a box mesh instead of Armour Plating;
  - the marker faction "Castaways": not real = True, keeping the relation lever;
  - bar caps also over vendor lists of bar and staff squads (no RELIC for sale in bars);
  - "unexplored name" goes through the font/name step and names_audit;
  - tier suffixes "[T0 scavenged]" in item names become a plain word ("Scavenged Guardsman Armor");
  - talk lines about chains and shackles go (the wreck has none).
S. Serial path:
  - tests:
    - the five pytest-style files in tools/test get a __main__ runner;
    - tools/streams/test_economy.py and test_elite_trophy.py go into verify_all;
  - traces/outlaws/revenge JSON are written through a temp file and os.replace;
  - session_report:
    - a T-014 section;
    - T-007 sign `brawl ... in_town`;
    - T-013 signs in its acceptance block;
  - lore and engine docs follow the audit;
  - state.md.

## Acceptance
- verify_all green including the seven revived tests.
- Build tests:
  - a Dust Bandit raid source within range of the start;
  - the strongbox is illegal in the Flats Lagoon cultures;
  - no RELIC in bar vendor lists;
  - no non-Latin unexplored names.
- New game (Castaway):
  - a Dust Bandit campaign in the save;
  - rumors.log VISIBILITY well above 5.6 %;
  - elite_seen only with a live squad;
  - Ore `mines=` `linked=` > 0.

## Lore check 26.11 (owner: ideas only after an independent check)
An independent lore check read the Castaway start against the game data. Without support, removed: the barge, the convict
transport, the magistrate's strongbox (the start holds 50 000 cats as money again), the recovery party of UC guards, the
barge wreck and its talk, the Dust Bandit nest, raid and camp and the Hub bar rivals (left from the 21.11 start in The Hub),
"UC police in Flats Lagoon" (it is the Tech Hunters' mercenary police). Kept: the six, their bounties, the world flag.
