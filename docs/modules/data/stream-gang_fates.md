---
name: stream-gang_fates
kind: data
pillar: P3
status: written (ADR 0014, levels ADR 0015)
switch: "rules/gang_fates.json enabled"
files:
  - "tools/streams/gang_fates.py"
  - "rules/gang_fates.json"
  - "tools/test/test_gang_fates.py"

depends_on: ["stream synergy", "stream living", "KenshiLua (LUA_SCRIPT records)"]
last_verified: 2026-11-29
---
# Stream gang_fates

Part of the fix stream, right after living. Counters `liv_fate_*`. Fixed sids of KMM_Fix.mod: a block of 50 per faction by its
permanent number `n` (0..18 from 801000, 20..59 from 806000); two script records and a probe from 801990; the sid
registry is not used.

## Purpose
- Everything a player meets of a gang's fate is data gated on world states.

## How it works
- Gates on the gang's own spawned squads (gone; starving; broken ones also led) and on its campaigns: a raid that needs the
  chief down waits for a successor, every other one needs the chief free. Our dialogue triggers get the same.
- New per gang: up to two successors with their squads, road squads and raid copies under `led`, starving squads (halved,
  gear up to T1, no crossbows), half-size splinter bands (also in two neighbouring regions unless they wear heavy gear),
  an enemy squad on the land of a slaughtered gang (scavengers when no hostile faction shares the land), a host squad on
  the land of a gang that joined it. The gone, starving and led states are never true for vanilla.
- Orders (level order): as gangs, but town residents are never gated; named lieutenants ("heirs") get only a "down"
  state, their own squads stay. States: down/free per named leader, reserved "broken" on our own (KMM_*) campaigns of the
  state. Hives: down/free/dead of the queen, our campaigns need her not down. Hordes: reserved "thin" gates the weaker
  half of its road squads off, "swell" spawns copies of the two heaviest (weight x0.4).
- Lore fixes (29.11): a host needs a shared biome and a positive relation with default relations counted, or a named host
  of the rules; heirs never come from child-only templates and lose child races; the enemy of a slaughtered faction is a
  fighting squad (no trader, family, courier; three people or more) and keeps only states that ask its own leaders to
  live; a hive enemy waits for its queen.
- Writes build/KMM_Conductor/gang_fates.json for the runtime.

## State and switches
- `enabled` false: no record, the json says disabled. Records leave the mod then: only for a new game.

## Known defects and their root cause
- Three vanilla dialogue lines of the Dust Bandits start their campaign past the gates (not ours to rewrite blind).
- Campaigns shared with another faction's list are left alone (counter `shared_campaign_skipped`).
- Dust Bandits' vanilla "alive" condition counts a jailed king as alive: their road squads stay while he is held.

## Splinters of a state
`splinter_of` in the data of a gang or order lists the states whose fracture wakes it as a conductor shard
(rules/conductor_world.json). Rule (ADR 0015): a faction whose own fate is gone is never woken as a splinter, and a woken
splinter gets no second chief from its own fate while the state's fracture holds. The runtime reads the field (KMM_GangFate
`splinter_of`, `splinter_ok`, `fracture_holds`; KC.splinter_ok in the conductor), see docs/modules/runtime/gangfate.md.

## Signs in save/log
- Build report `liv_fate_gangs` 43, `liv_fate_states` 5, `liv_fate_hives` 2, `liv_fate_hordes` 3, `liv_fate_state_leaders`
  24. Save: platoons "... (starving)", "... (splinter)", "... (new chief)", "New ... Chief's
  band"; no platoon of a vanished gang spawned after its end; "... (swelling)" platoons of a horde only while it swells.

## Duplicates
- Stream living aftermath and bars keep their own records (remnants in biomes, survivors in bars); remnants stop when the
  gang starves, gets a new chief or vanishes.

- Vanilla remnant (R1, playtest 01.12): vanilla never wipes the Exile Camp or Berserker Village. Gang entries with `"remnant": true` (Band of Bones, Berserkers) keep their town residents out of the gone/starving gates, as orders do (Anti-Slavers, Flotsam; Holy Nation, UC and Shek are states and gate no squads). Their roaming squads can still fall. Sign: counter `remnant_town_squads` in the stream report.
