---
name: nemesis
kind: meitou feature
pillar: P4
status: written, compiled against Meitou v0.33.0; not yet run headless
files:
  - meitou/KMM_Meitou/Features/Nemesis/NemesisFeature.cs
  - meitou/KMM_Meitou/config/nemesis.json
replaces: Lua Nemesis rival core and named hunter (docs/modules/runtime/nemesis.md); the talk layer, debtors, NPC brain, company and appraisal are dropped (A3 audit)
---
# nemesis

Concept: docs/concept.md P4. An enemy who beat the player's squad, or lost to it and lived, is a real character that lives on between meetings.
He is never copied: he stays in his own platoon, which the engine is told to keep.

## Chain (decision -> lever -> what the player sees)
- Decision "born": a hostile non-player, non-animal leader (or a man with melee/toughness/strength average >= `min_combat_score`) who
  (beat) knocked out or killed a player-faction character, (spared) was knocked out by the player and woke, (fled) took `fled_min_hits` player
  blows and stood an hour later; roll `p_beat/p_spared/p_fled`, cap `max_rivals`, cooldown `birth_cooldown_hours`.
  Levers: observers `ICombatHitObserver`, `IKnockoutObserver` (`CharacterCold.DefeatedBy`, CharacterTable.cs:1555), `ICharacterDeathObserver`
  (Bodies/CharacterDeath.cs:53). Acts: `CharacterTags.Set(char, modId, "rival:<lastingId>")`, `Platoon.ModTags[modId]` (Factions/Platoons.cs),
  `IRemovalVeto.Keep` for `PlatoonDespawned`/`PlatoonOrphaned` (Bodies/RemovalVeto.cs:43). He keeps his name and his squad; vanilla roaming continues:
  other squads may kill him, the player may find him first.
- Decision "meeting": any blow or knockout between him and the player's side (cooldown `meeting_cooldown_hours`) raises his rank (to `rank_max`).
- Decision "grow": when his character is loaded, `CharacterStats.Gain` (Bodies/CharacterStats.cs:295) for `grow_stats`, `grow_xp` per rank step.
- Decision "return": after `return_days` (halved for a named hunter: faction in `hunter_factions` or `hunter_share` roll) `HoldPlatoon(world, id, modId, true)`
  (PopulationRoaming.cs:1862) + `SendPlatoon(world, id, modId, playerCharacter)` (:1909, follows the character by road) and, when loaded,
  `StartContract(squad, "2957-gamedata.base", hours, target){AnyRange}` (Ai/AiSystem.cs:52). Followers: `SpawnPlatoon` (:1665) of his own template and faction,
  up to `min(escort_max, escort_per_rank*rank)`, tagged `escort:<id>`, held and sent the same way. After `hunt_hours` (`hunter_hunt_hours`) or a meeting the holds
  are released and the next return is rolled.
- Seen: a named enemy walks the road to the player's squad days later with a stronger body and followers; his death or disappearance is in the log.
- Event: `KmmEvents` "rival", A = lasting id, Text birth / return / death.

## Cost
Observers: one `TryResolveNext` or two per blow (only when a blow lands). Inputs: drains three small lists. Hourly: one scan of `world.Platoons` per live rival
only while a hunt runs or the platoon cache misses; none with no rival. Daily: one `LastingIds.KeptIds()` when a rival lives. Nothing per record at load: `Ready` scans platoons once.

## Passive sign
Log `nemesis decision born|meeting|return ...`, `nemesis acted CharacterTags.Set+... | SendPlatoon | HoldPlatoon release | SpawnPlatoon escort | Stats.Gain`,
`nemesis first <call> ok|failed`, daily `nemesis day N: born_* not_eligible denied_* meetings returns escorts released deaths gone grown failed live kept_by_veto`.
Save: JSON state of the system (rivals by lasting id, rank, phase, times); the engine saves the character tag and the platoon tag.

## Unproven (no run yet)
- A tagged NPC platoon (not a mod spawn) keeps its tag over save and load, and the veto keeps it off screen; a stand-in never made is not saved.
- `Stats.Gain` amount scale (`grow_xp`) and that a stored squad keeps raised stats when made again.
- `DefeatedBy` set at a knockout by a player blow; the "beat" path through death uses `Killer`.
- `SendPlatoon` following a player character; `StartContract` with the hunters' package on a rival.
- Interaction with hunters: its first census releases every hold under this mod id once after a load, and it may take an idle bandit/bounty platoon with no hold as its own;
  the rival re-asserts hold and send each hour. A one-line skip of `ModTags[modId]` starting with `rival:`/`escort:` in `HuntersSystem.IsFree` would remove both.
- Gear by rank, bounty (`CrimeSystem.AssignBounty`) and an heir after death are not done: Next (item creation `Items.Create` + equip path unproven).
