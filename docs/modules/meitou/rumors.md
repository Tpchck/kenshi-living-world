---
name: rumors
kind: meitou feature
pillar: P3
status: Observed on v0.35.0 (20261219_004056_ten_days, 240 h): 82 lines said; 20261219_052821_batch2, shipped config, 48 h: 8 lines (a siege thrown back, a march, a pact, a chief dead)
files:
  - meitou/KMM_Meitou/Features/Rumors/RumorsFeature.cs
  - meitou/KMM_Meitou/config/rumors.json
replaces: Rumors (chronicle file, war gate, town small talk, journal double channel)
---
# rumors

Concept: docs/concept.md P3. People talk about what really happened; each line is one real event with its own names.

## Chain (decision -> lever -> what the player sees)
- Decision: every `check_hours` (0.5 game h) pick the best event that has already travelled to the player's place and a free NPC who never spoke; roll `chance`.
- Lever: `DialogueSystem.Say(world, who, text, SpeechOptions{OnlyWhenFree, Logged})` (Meitou Dialogue/DialogueSystem.Ambient.cs:866; Logged also writes the dialogue log, World.Said).
- Seen: a speech bubble over a nearby NPC (bar or road, nearest to the player first, within `talk_radius` 700) with a short line.

## Sources (engine in)
- `KmmEvents` kinds: campaign, town_taken, boss_down, gang_fate, shortage, bounty, rival (only "beat"), expedition (by outcome: out, back, empty, lost), siege_end (repelled or sacked; a taken town is told by town_taken), tribute (a town paying a gang), paid, pact (pull with a cursor, in SlowWorld).
- `IRaidObserver.RaidEnded` (Population/RaidObserver.cs:42): repelled or won; `ICharacterDeathObserver.Died` (Bodies/CharacterDeath.cs:78): a unique's death
  (`world.Uniques.RecordOf`), skipped when Fates tells it as boss_down (`FatesFeature.HeadOf`).
- Names come only from the event: faction `FactionRecord(f).Name`, town `Sites[i].Record.Name`, character `NameOf`; the player's faction is "the Nameless" (config `player_name`, the old tables' word).

## Rules
- News travels: a placed event (campaign, town_taken, shortage, expedition, raid, unique death) is heard after `distance / news_speed_per_day` (18000) days, cap 7; unplaced ones after 1 day. Max age 20 days, each event told at most twice.
- Each NPC says one line once (lasting id in the save). Per game day at most `max_per_day` 3, gap `gap_hours` 3. Form cooldown 4 days per `pool#form@faction`.
- A form with a field the event lacks (no DEF, no TOWN) is not used. Pools in config; lines taken from the old table (rumors.lua `T.en`) without commands to the player; new short forms (boss_down, bounty, paid, pact, raid_won, unique_down_alone) are plain statements of the event. No lore added.
- gang_fate picks voiced: headless/succession, restored/revived, extinct/slaughtered, captive; others are counted `unvoiced`. rival: only Text "" or "beat".

## Cost
Nothing at load. Per 0.5 game hour: one pass over characters (twice: player find, candidates) while an event waits; `KmmEvents.Read` once. No engine write but `Say` (at most 3 a day).

## Passive sign
kmm_meitou.log: `rumors first IRaidObserver.RaidEnded reached`, `first ICharacterDeathObserver.Died of a unique reached`, `first DialogueSystem.Say ok|failed`,
`rumors acted Say <name> (town|road) kind=<k> age=<d>d: <text>` per line, `rumors day <n>: noted told no_speaker no_line unvoiced failed kept said` per game day.
Save: the saved sidecar of the system (events, speakers, forms). Dialogue log of the player (Logged).

## Unproven
- `Logged` reaches the Overview's tab.
- Event field meaning of `bounty` A (a character slot is assumed; no feature publishes it yet).
- Whether a speaker is found in a quiet area (no NPC within 700 gives `no_speaker`).
