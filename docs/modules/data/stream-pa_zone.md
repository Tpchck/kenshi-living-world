---
name: stream-pa_zone
kind: data
pillar: P2
status: on
switch: "rules/streams/fix.json pa_zone.enabled"
files:
  - "tools/streams/pa_zone.py"
  - "rules/streams/fix.json"
  - "rules/living.json (survivors.power_rx)"
  - "tools/arms_audit.py"

depends_on: ["stream living", "stream wardrobe"]
last_verified: 2026-11-23
---
# Stream pa_zone

Part of the fix stream, after living and before the guards.

## Purpose
- Power armour lives outside civilisation: squads of non-civilised factions in power armour stay out of towns and biomes of 13 civilised factions (playtest
  21.11: Drifters in terminator armour razed a UC town).

## How it works
- A squad is a power-armour squad when its faction is not civilised and a member (leader, squad, squad2, squad3, choosefrom list) wears power armour (name by
  `survivors.power_rx` or an arms power
  armour set) with weight in its slot group at least `wear_share_min`. RELIC tier counts only for KMM squads. Civilised squads and squads with no faction are
  at home.
- Towns: no such squad of another faction in squad lists of towns of civilised factions or their FACTION bar squads. Biomes: none in homeless spawns of a
  biome with such a town; in the 41 remote biomes
  total weight at most max(1, 0.2 % of the rest); a squad left with no spawn moves to the nearest remote biome at weight 1. `pa_zone.guard` fails the build on
  a violation.

## State and switches
- `pa_zone.enabled`. Spawned squads in a save stay: Drifters_11/12/40/44/79 in the old save live on (STATUS).

## Known defects and their root cause
- Terminators in bars and towns: root was the wardrobe giving relic and power gear to roaming factions; fixed by the zone rule (ef8cd80).

## Signs in save/log
- No new platoons with power armour in towns of UC / HN / Shek (STATUS signs); build report pa_zone counters.

## Duplicates
- Living `bars` guard (guard_bars) covers the survivors' race and returners; pa_zone covers the whole squad lists; gear of bar, staff
  and town resident squads is capped by bar_caps and checked by the gear map. All fail the build on violation.
