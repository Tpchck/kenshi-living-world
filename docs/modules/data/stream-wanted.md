---
name: stream-wanted
kind: data
pillar: P3
status: on
switch: "rules/wanted.json: enabled; targets, captains, carriers, twins (enabled flags)"
files:
  - "tools/streams/wanted.py"
  - "tools/test/test_wanted.py"
  - "rules/wanted.json"

depends_on: ["stream fix", "stream synergy"]
last_verified: 2026-11-29
---
# Stream wanted

Two steps of the fix stream: `apply` after living (before the steps that copy characters and squads), `follow` after the
last of them. New records take fixed sids 799000-799999; counters `wnt_*`. Not confirmed in game; signs need a new game.

## Targets (A07)
The Bounties Galore targets already have native rewards, paying factions and posters on the vendor lists and boards of
the build. Added: rewards for the Drug Peddler Caravan Boss and Salem (c.5,000, the factions that pay for a peddler
captain) and two frozen posters (Salem, Watcher's Apprentice). Salem is a shopkeeper: wanted like any other peddler.
Sign: a Bounties Galore target wanted, carried or caged in a save; one of the two posters on a shelf.

## Captains (A08)
The slaver caravan boss carries a Shek reward (c.10,000); the six Anti-Slaver patrols without a leader get an
Anti-Slaver Captain with an Empire reward (c.8,000). Unique characters and anyone a world state names are skipped.
This also reaches the player: both rewards can be handed in the vanilla way. Sign: a bountied captain caged in a town.

## Research links (A11)
Audit of research cost items and blueprints over the final world (faction default lists and level-file squads count as
spawned). Three cost blueprints lost their only carriers to the bar place cap; each goes into the loot of one ruin
(Ashland Dome I, Swamped Lab, Lost Armour Store). One blueprint a third-party patch removed on purpose stays out.
Sign: `wnt_carriers_dead` 0 in the build report; one of the three blueprints in a save after the ruin is visited.

## Unplaced twins (A17)
Where the only spawned body of a unique character is our copy (bar and staff caps), world states, dialogue lines and
campaigns follow the copy (Konkus, Razor, the Iron Warrior Collector, Sarin, Morse and others). Two revenge victims with
no body at all ("Four Teeth" Milton of the side quest, Inquisitor Zonaras) are only counted: their states never fire.
Blue Oni's Head and Oni Head become death items of their owners. Sign: `wnt_twins_followed` in the build report; a
revenge campaign or a state-gated town change after such a character dies; a head in a save after the fight.
