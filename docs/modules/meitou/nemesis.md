---
name: nemesis
kind: meitou feature
pillar: P4
status: Verified on Meitou v0.55.1 (w12_v0551_48h: exit=0, stderr=0 B, 0 faults, ready fromSave=False; w12_v0551_reload: exit=0, 0 faults, ready fromSave=True). Births, bands, returns, and rank growth observed on v0.35.0 (20261219_004056_ten_days: 3 rivals born; 20261219_052821_batch2: 4 rivals born, ranks 2-3).
files:
  - meitou/KMM_Meitou/Features/Nemesis/NemesisFeature.cs
  - meitou/KMM_Meitou/config/nemesis.json
replaces: Lua Nemesis rival core and named hunter; the talk layer, debtors, NPC brain, company and appraisal are dropped (A3 audit)
---
# nemesis

Concept: docs/concept.md P4. An enemy who beat the player's squad, or lost to it and lived, is a real character that lives on between meetings.
Gap: the engine keeps his squad out of sight, but nothing in it remembers the player. He is never copied: he stays in his own platoon.

Implements `KmmStateSystem<NemesisState>, ITickSystem, IModSaveData, ICombatHitObserver, IKnockoutObserver, ICharacterDeathObserver, IWorldReady, IStateHashed`.

## Chain (decision -> lever -> what the player sees)
- **Born**: a hostile non-player, non-animal leader (or fighter with MeleeAttack/MeleeDefence/Toughness/Strength average >= `min_combat_score` 25) who
  (`beat`) knocked out or killed a player-faction character, (`spared`) was knocked out by the player and woke, or (`fled`) took `fled_min_hits` (3) player
  blows and stood `fled_settle_hours` (1.0) later; rolled via `Kmm.Roll` against `p_beat` (0.5), `p_spared` (0.35), `p_fled` (0.2), capped at `max_rivals` (6), cooldown `birth_cooldown_hours` (6), one rival per squad.
  Tags character via `CharacterTags.Set(id, modId, "rival:<hexLastingId>")` and platoon via `Platoon.ModTags["<mod>.rival"]`.
- **Epithet**: assigned deterministically on birth (`"the Stalker"` for hunters; `"the Bloodied"` / `"the Unbroken"` for `beat`; `"the Scarred"` / `"the Vengeful"` for `spared`; `"the Relentless"` for `fled`) and upgraded at `Rank >= 4` to `"the Dread"` or `"the Butcher"`.
- **Meeting & Rematch Barks**: any blow or knockout between the rival and the player's side (cooldown `meeting_cooldown_hours` 2) raises `Meetings` and `Rank` (up to `rank_max` 6). When the rival is loaded and alive, `DialogueSystem.Say` (`OnlyWhenFree = false, Logged = true`) delivers a rank- and birth-kind-specific rematch bark referencing his meetings and epithet.
- **Grow**: when loaded, `CharacterStats.Gain` adds `grow_xp` (6) per rank step to `Strength`, `Toughness`, `MeleeAttack`, `MeleeDefence`.
- **Return**: after `return_days` (`[2, 5]`, halved for hunters in `hunter_factions` or `hunter_share` 0.25), `HoldPlatoon` + `SendPlatoon` tracks the player leader; when loaded, `StartContract` (`2957-gamedata.base`, `contract_hours` 6, `AnyRange = true`) engages. Escort platoons (`SpawnPlatoon`, up to `min(escort_max 2, escort_per_rank 1 * rank)`, tagged `escort:<id>`) follow for `hunt_hours` (8) or `hunter_hunt_hours` (16).
- **UI & 3D Tags**: publishes `NemesisFeature.RivalDossierRow[]` (`ReadDossier()`) to `Chronicle` (`DOSSIER` tab, map markers, scout alerts), `Rumors` (`AskLocalIntelCommand`), and `kmm threats`, plus 3D overhead tags via `KmmNameTags.PublishNemesis` (`ForceVisible`, red name, `"NEMESIS · RANK <n>[ · <Epithet>][ · HUNTING]"`).
- **Events**: publishes `KmmEvents` `"rival"` (`A` = lasting id, `Text` = `beat`/`spared`/`fled` at birth, then `"return"` with `Value` = rank, or `"death"`).

## Squads of three tiers
- `roam`: travelling platoon; stays in its platoon (`ModTags` + hold/send).
- `wild`: sector/nest wild platoon (`Platoon.Wild`); tagged and held/sent the same way.
- `squad`: sector squad with no platoon; while loaded and standing out of combat, `SpawnPlatoon` creates a band at `band_ring` (`[1500, 2300]`) and `PopulationSystem.Defect` moves the same character into it (out and back within one serial step), converting him to `roam`. On reload (`fromSave = true`), unjoined pre-save bands (`_oldBands`) are despawned cleanly via `DropBands` before spawning a fresh band.

## Reload & Hashing
`IWorldReady.Ready` clears observer inboxes (`_inbox`, `_meetings`, `_riDied`, `_hits`, `_ko`), resets daily counters, rebuilds `_platoonOf` from `Platoon.ModTags`, and refreshes dossier and 3D tags. `IStateHashed.Hash` covers `RollCounter`, `LastDay`, `LastBirth`, and all `Rivals` entries (including `Epithet`).

## Passive signs
Logs: `nemesis ready fromSave=... rivals=... live=... platoons_tagged=...`, `nemesis decision born|meeting|return ...`, `nemesis acted CharacterTags.Set+...|DialogueSystem.Say|SendPlatoon|HoldPlatoon release|SpawnPlatoon|Stats.Gain|Defect`, daily `nemesis day N: ...`.
