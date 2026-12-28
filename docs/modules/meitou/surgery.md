---
name: surgery
kind: meitou feature
pillar: P2
status: Verified on Meitou v0.55.1 (`w12_v0551_48h`, 48 h: `InventoryCommands.SectionClosed ok`, `OrganHarvesting ok`, day 2 `maim_skipped=156`, `limbs_lost=35`, `0` faults; `w12_v0551_reload`: `IWorldReady` reload clean, `0` faults). Earlier verification: Disarm and Execute seen on v0.35.0 and v0.36.0; `20261219_155415_org_test3` Harvest Organs offered and accepted for self-healing harvester Horus via `kmm.surgery.organ.ui` + `HarvestSystem.CanCut` postfix.
files:
  - meitou/KMM_Meitou/Features/Surgery/SurgeryFeature.cs
  - meitou/KMM_Meitou/config/surgery.json
replaces: Cut (NPC maim; feast replaced by the engine's cannibal goals; harvest dropped), Limbs (boots)
---
# surgery

Concept: docs/concept.md P2; the player's possibilities only widen (gate rule 5). Who does what to a downed body:

| act | owner |
|---|---|
| the player executes, cuts limbs off | Execution (3838346946): the squad walks over and strikes, witnesses and the bounty follow |
| the player takes organs | Organ Harvesting (port 3845650967 of HarvestOrgans.mod) |
| the player takes the weapon | Disarm (3841646137) |
| slavers and cannibals maim the defeated | this feature |
| boots on two prosthetic legs | this feature |

## Chain (decision -> lever -> what the player sees)
- **NPC maim**. Decision: when a character is knocked out (`IKnockoutObserver`) and `DefeatedBy` belongs to a maimer faction in `config/surgery.json` (`slaver` 0.18, `reaver` 0.22, `skin_bandit` 0.25, `fogmen` 0.22, `cannibal` 0.20), roll the faction's chance, at most `per_day` (`5` in `config/surgery.json`), once per victim (`State.Done` lasting ids). Victims: NPCs only, never the player's faction, a unique, an animal, nor the maimer's own faction. Lever: `LimbSurgery.Amputate` with `By` = the winner; a leg (arm with `arm_share` `0.20`); the stump stays raw (`treated_stump` `false`) so it bleeds, and `maimed` is published to `KmmEvents`. Seen: a defeated NPC who walks (or crawls) later without a leg.
- **Boots**. Decision: the engine closes the boots section while neither leg is the original (`InventoryCommands.SectionClosed`). Lever: a Harmony postfix (`BootsPost`) on `InventoryCommands.SectionClosed` opens `"boots"` for a player character whose race wears shoes (`NoShoes == false`) and whose legs are each `Original` or `Replaced`. A stump or crushed leg keeps the ban. Seen: the boots slot of a two-prosthetic-legs character takes boots.
- **Organ harvesting by self-healing races**. Decision: the Organ Harvesting port forbids races with `RACE self healing` (such as Astartes Elite) from harvesting organs (`HarvestMenu.CanHarvest`, `HarvestSystem.CanCut`). Lever: when `allow_self_healing_harvester` is true in `config/surgery.json`, an `IUiExtension` (`kmm.surgery.organ.ui`, active only when the first selected character has `self healing` via `SelfHealingHarvesterCache` so normal races keep the port's row without duplicates) enqueues `Meitou.OrganHarvesting.HarvestOrder`, and a static Harmony postfix (`CanCutPost`) on `Meitou.OrganHarvesting.HarvestSystem.CanCut` permits the cut. Victims with `self healing`, robots, and animals remain excluded.
- **Dark surgery & reload safety**. `SurgerySystem` implements `IWorldReady`, clearing queued `_kos`, `_day`, daily counters (`_maimed`, `_maimSkipped`, `_limbsLost`, `_limbsBySurgery`), and first-call flags in `Ready()` on save load; `SelfHealingHarvesterCache` resets on `WorldNumber` change. When `ILimbObserver.LimbChanged` reports a `LimbCause.Surgery` loss inside a non-outlaw/bandit/cannibal/swamp/shinobi town, it publishes `dark_surgery` to `KmmEvents`.
- Not done: harvest of organs by NPCs (needs order 134 on uncaged men; dropped in A4), feast (the engine's cannibal goals eat live downed people natively).

## Cost
Nothing at load beyond system registration and two Harmony postfixes (`InventoryCommands.SectionClosed` and `Meitou.OrganHarvesting.HarvestSystem.CanCut`, skipped gracefully if `OrganHarvesting` assembly is absent). `SlowWorld` processes queued knock-outs while `IKnockoutObserver` only reads and queues.

## Passive sign
`kmm_meitou.log`:
- `surgery first Harmony patch InventoryCommands.SectionClosed ok|failed`
- `surgery first Harmony patch OrganHarvesting ok|failed`
- `acted OrganHarvesting allowed self-healing harvester ... (first)`
- `first ILimbObserver.LimbChanged lost <part> cause=<cause>`
- `acted Maim ...`
- `acted boots section opened for a player character with prosthetic legs (first)`
- daily `surgery day <n>: maimed=<n> maim_skipped=<n> limbs_lost=<n> by_surgery=<n> boots_opened=<n>` (observed on `v0.55.1` `w12_v0551_48h`: `maim_skipped=156`, `limbs_lost=35`).

## Unproven
- Whether the grid takes boots and draws them over two prosthetics (the appearance code covers one prosthetic only).

## Headless scenario
Maim path: set `KMM_TEST_CONFIG` `surgery.json` `maimers[].chance` to 1, `spawn-at ... --faction 1084-gamedata.base --aggro` slaver beside a victim, `order attack <victim>`, wait for the KO, read `acted Maim`.
The player's acts: part `violence` of `tools/meitou/drive_actions.py`.
