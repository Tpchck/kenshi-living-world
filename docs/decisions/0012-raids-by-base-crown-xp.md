---
status: accepted (playtest word 28.11)
---
# 0012: no larger raids for big bases, crown cap installs, the experience curve stays

Context: our changes were set against the vanilla map (docs/vanilla/check/our-changes-vs-map.md). Three open items were
asked; the fourth (run fatigue) got no answer and stays as it is.

## 1. Raid copies for big bases are removed (playtest word)
The living row `raids` added a second, doubled copy of hostile campaigns for player bases at town level 2 with 15 or more
people. It picked the size of a raid by the player's base, which concept rule 2 and the refused item "scaling enemies to
the player" speak against. Closed path: the data copies only (the runtime picks campaigns from the generated list, so they
leave it with the rebuild). The sid registry keys stay. The vanilla field that keeps strong campaigns away from small
bases is untouched. Raid size stays the game's own option and the factions' own campaigns.

## 2. The extra cap on the Imperial Crown installs (playtest word)
Attack at most 25, defence 15, unarmed 10, multipliers at most 1.35, on top of the earlier halving.

## 3. The experience curve stays at 5 / 30 (delegated: "decide it yourself, carefully")
CONSTANTS "skill diff xp 2x bonus" 5 (vanilla 10) and "0x penalty" 30 (vanilla 25; a third-party layer in the merge sets 50).
Rate against vanilla by level gap (checked arithmetic of the two data constants, cap about x6, floor x0.1):

| foe level against own | -20 | -10 | 0 | +5 | +10 | +20 | +25 | +50 |
|---|---|---|---|---|---|---|---|---|
| vanilla 10 / 25 | 0.2 | 0.6 | 1 | 1.5 | 2 | 3 | 3.5 | 6 |
| build 5 / 30 | 0.33 | 0.67 | 1 | 2 | 3 | 5 | 6 | 6 |

Reasons to keep:
- Pillar P4 is growth by surviving stronger rivals; its sign is "the player's combat skills rise after fights with
  stronger squads". The curve is the data lever for exactly that.
- The full reward is reached at a gap of 25, a fight that can be survived; in vanilla it needs a gap of 50, which is
  mostly a beating. Extreme gaps gain nothing extra.
- A Castaway squad meets stronger foes for most of its early game, and defeat is meant to move the story on (ADR 0010).
- Weak foes still fade fast: far faster than the third-party value the merge would fall back to (50) if our row went.

Cost: in the common risky fights (gap 10 to 25) skills grow 1.5 to 1.7 times faster than vanilla, so the dangerous early
phase is shorter. Sign to watch in saves: the squad's combat skills per game day against the levels of nearby gangs. If
the squad outgrows its region early, the bonus goes back toward 10; this is a data-only change.
