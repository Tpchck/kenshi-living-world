---
name: stream-relics
kind: data
pillar: P4
status: on
switch: "rules/streams/relics.json: faction_balance, arms, rival_danger, soul_echo, astartes_chapters, expeditions (enabled flags)"
files:
  - "tools/streams/relics.py"
  - "rules/streams/relics.json"
  - "build/KMM_Relics/KMM_Relics.mod"
  - "tools/arms_audit.py"

depends_on: ["stream wardrobe", "stream tech", "WH mods"]
last_verified: 2026-11-23
---
# Stream relics

## Purpose
- Remnants of the Imperium (faction plus patrols in dangerous zones), an ork warband, Astartes chapters and relic expeditions exist in the world as rivals
  worth meeting.
- Danger of rival zones and relic gear tiers are balanced so a strong enemy is a path of growth, a weak one is empty.

## How it works
- Owns BIOME_GROUP, military and WH SQUAD_TEMPLATE, WEAPON, ARMOUR, CROSSBOW and WEAPON_MANUFACTURER fields of the items themselves.
- `imperial_remnants`: new FACTION from a template with `run away ratio` 0.2 / 0.4, `heals strangers`, `anti slavery`; patrols in zones.
- Tiers of gear, tier clones and T0 items moved to stream wardrobe (DECISIONS 2026-11-11); the arms normalisation plan is `tools/arms_audit.py`.
- `soul_echo`, `rival_danger`, `expeditions` write data the conductor RelicRace and Nemesis read (rivals.json, relicrace.json via tools/conductor/).

## State and switches
- Six enabled flags in rules/streams/relics.json. Nothing in the save except spawned squads that live on.

## Known defects and their root cause
- Power armour in civilised zones (21.11): not here but in pa_zone (see stream-pa_zone). Relic gear of the wardrobe sits on vanilla barmen and surgeons:
  handled by pa_zone and living guards.

## Signs in save/log
- Squads of the WH factions in their zones (kmod.py); no relic or power armour in towns of civilised factions (pa_zone.guard).

## Duplicates
- Wardrobe owns what a character wears; relics owns the factions and squads. RelicRace moves items at runtime; here they are the records.
