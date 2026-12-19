---
name: surgery
kind: meitou feature
pillar: P2
status: Observed on v0.35.0 (20261219_002649_act4, 20261219_003615_act6): Amputate and Butcher from the right-click menu, the engine log says "died: Butchered"
files:
  - meitou/KMM_Meitou/Features/Surgery/SurgeryFeature.cs
  - meitou/KMM_Meitou/config/surgery.json
replaces: Cut (player verb, NPC maim; feast replaced by the engine's cannibal goals; harvest dropped), Limbs (boots), Native salvage and limb menus
---
# surgery

Concept: docs/concept.md P2; the player's possibilities only widen (gate rule 5): verbs are added, nothing is taken away.

## Chain (decision -> lever -> what the player sees)
- Player verb. Decision: the player picks a row on a downed or caged character. Lever: `UiRegistration.AddCharacterMenuVerbs` (Meitou.Game/Ui/UiHost.cs:2024) queues `SurgeryCmd`;
  the system's `Inputs` calls `LimbSurgery.Amputate(world, data, patient, slot, LimbAmputation{By})` (Bodies/LimbSurgery.cs:60) or `MedicalState.Butcher()` (Bodies/MedicalState.Hits.cs:529)
  with `Deaths.Report(..., DeathSite.Butchered)` (Bodies/CharacterDeath.cs:149). Seen: four rows "Amputate <limb>" and "Butcher" in the right-click menu of another character with a selection;
  the limb comes off (stump, blood loss, dropped limb item, bleeding), the butchered body dies with its death items left on it for the engine's own loot. Refusals (surgeon down or not a player
  character, patient on his feet and not held, farther than `reach` 160, limb not original) post "Surgery refused: <why>".
- NPC maim. Decision: when a character is knocked out (`IKnockoutObserver`, Bodies/Knockout.cs:15) and its `DefeatedBy` belongs to a maimer faction (config: slavers 1084, the cannibal tribes by a list of factions), roll the faction's chance,
  at most `per_day` 3, once per victim (lasting id saved). Victims: NPCs only, never the player's faction, a unique, an animal, nor the maimer's own faction. Lever: `LimbSurgery.Amputate` with `By` = the winner;
  a leg (arm with `arm_share` 0.15); the stump stays raw (`treated_stump` false) so it bleeds. Seen: a defeated NPC who walks (or crawls) later without a leg.
- Boots. Decision: the engine closes the boots section while neither leg is the original (InventoryCommands.cs:91-96, private `ClosedByLegs` :118; a mod wear rule cannot open it, modding.md:1072-1094).
  Lever: one Harmony postfix on the public `InventoryCommands.SectionClosed` (Items/InventoryCommands.cs:91) sets the result to open for a player character whose race wears shoes and whose legs are each original or prosthetic.
  A stump or crushed leg keeps the ban. Seen: the boots slot of a two-prosthetic-legs character takes boots.
- Not done: harvest of organs by NPCs (needs order 134 on uncaged men; dropped in A4), feast (the engine's cannibal goals eat live downed people natively), the dismemberment option is not read (no mod read found: Unknown);
  `Amputate` ignores it.

## Cost
Nothing at load but registration (one system, one UI source, one Harmony patch). The menu source runs on the host thread per frame under the cursor: it builds 5 small rows when a selection exists and reads no world.
Per tick: nothing; `Inputs` loops the due commands; `SlowWorld` handles queued knock-outs (the observer only reads and queues).

## Passive sign
kmm_meitou.log: `surgery first Harmony patch InventoryCommands.SectionClosed ok|failed`, `first LimbSurgery.Amputate ok|refused`, `first MedicalState.Butcher ok`, `first ILimbObserver.LimbChanged lost <part> cause=Surgery`,
`acted Amputate|Butcher|Maim ...`, `acted boots section opened ...` (first only), `refused <why>`, daily `surgery day <n>: cut butchered refused maimed maim_skipped limbs_lost by_surgery boots_opened`.
Save: a character with a stump (limb state 1) whose loss cause is Surgery; the limb item on the ground.

## Unproven
- The menu rows on a headless client (docs say observed headless for rows, not menus in a running game) and that an own selection plus a held or downed target is accepted by `Selected[0]`.
- Whether the SectionClosed postfix applies (inlining; Harmony patches only non-inlined) and whether the grid then takes boots and draws them over two prosthetics (the appearance code covers one prosthetic only).
- Whether a butchered human body carries any death item; if the data gives none the verb kills and yields nothing new. No new records.
- `InSomething` as the captive test (Imprisoned/other held states all count).

## Headless scenario (docs/agent-playtest.md of Meitou, section 4 and the `spawn-at`, `ko`, `press`, `release`, `ui-tree` rows)
1. Start a game with KMM_Meitou; `spawn-at <x> <z> <npc record> --ko` near the lead; `observe` for both ids.
2. `select c:0.<gen>`; `press <sx> <sy> --button right` on the body; `ui-tree` to see the rows; `release` over "Amputate left leg".
3. Read: `kmm_meitou.log` lines `first LimbSurgery.Amputate ok`, `acted Amputate left leg`, and `observe`/`world` of the patient (limb stump). Maim path: set `KMM_TEST_CONFIG` surgery.json `maimers[].chance` to 1, `spawn-at ... --faction 1084-gamedata.base --aggro` slaver beside a victim, `order attack <victim>`, wait for the KO, read `acted Maim`.
