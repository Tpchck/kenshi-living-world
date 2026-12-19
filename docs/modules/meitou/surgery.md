---
name: surgery
kind: meitou feature
pillar: P2
status: NPC maim and boots built; Disarm and Execute seen on v0.35.0 and v0.36.0; 20261219_155415_org_test3: Harvest Organs offered and accepted for self-healing harvester Horus via kmm.surgery.organ.ui + HarvestSystem.CanCut postfix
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
- NPC maim. Decision: when a character is knocked out (`IKnockoutObserver`, Bodies/Knockout.cs:15) and its `DefeatedBy` belongs to a maimer faction (config: slavers 1084, the cannibal tribes by a list of factions), roll the faction's chance,
  at most `per_day` 3, once per victim (lasting id saved). Victims: NPCs only, never the player's faction, a unique, an animal, nor the maimer's own faction. Lever: `LimbSurgery.Amputate` with `By` = the winner;
  a leg (arm with `arm_share` 0.15); the stump stays raw (`treated_stump` false) so it bleeds. Seen: a defeated NPC who walks (or crawls) later without a leg.
- Boots. Decision: the engine closes the boots section while neither leg is the original (InventoryCommands.cs:91-96, private `ClosedByLegs` :118; a mod wear rule cannot open it, modding.md:1072-1094).
  Lever: one Harmony postfix on the public `InventoryCommands.SectionClosed` (Items/InventoryCommands.cs:91) sets the result to open for a player character whose race wears shoes and whose legs are each original or prosthetic.
  A stump or crushed leg keeps the ban. Seen: the boots slot of a two-prosthetic-legs character takes boots.
- Organ harvesting by self-healing races. Decision: the Organ Harvesting port copies the original's rule forbidding races with `RACE self healing` (such as Astartes Elite) from harvesting organs (`HarvestMenu.CanHarvest`, `HarvestSystem.CanCut`).
  Lever: when `allow_self_healing_harvester` is true in `config/surgery.json`, an `IUiExtension` (`kmm.surgery.organ.ui`, active only when the first selected character is of a `self healing` race so normal races keep the port's own row without duplicates) enqueues `Meitou.OrganHarvesting.HarvestOrder`, and a static Harmony postfix on `Meitou.OrganHarvesting.HarvestSystem.CanCut` permits the cut. Victims with `self healing`, robots and animals remain excluded.
- Not done: harvest of organs by NPCs (needs order 134 on uncaged men; dropped in A4), feast (the engine's cannibal goals eat live downed people natively).

## Cost
Nothing at load but registration (one system, Harmony patches). `SlowWorld` handles queued knock-outs (the observer only reads and queues).

## Passive sign
kmm_meitou.log: `surgery first Harmony patch InventoryCommands.SectionClosed ok|failed`, `surgery first Harmony patch OrganHarvesting ok|failed`, `acted OrganHarvesting allowed self-healing harvester ...` (first only), `first ILimbObserver.LimbChanged lost <part> cause=<cause>` (also the limbs Execution takes), `acted Maim ...`,
`acted boots section opened ...` (first only), daily `surgery day <n>: maimed maim_skipped limbs_lost by_surgery boots_opened`.

## Unproven
- Whether the grid takes boots and draws them over two prosthetics (the appearance code covers one prosthetic only).

## Headless scenario
Maim path: set `KMM_TEST_CONFIG` surgery.json `maimers[].chance` to 1, `spawn-at ... --faction 1084-gamedata.base --aggro` slaver beside a victim, `order attack <victim>`, wait for the KO, read `acted Maim`.
The player's acts: part `violence` of tools/meitou/drive_actions.py.
