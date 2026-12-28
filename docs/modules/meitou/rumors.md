---
name: rumors
kind: meitou feature
pillar: P3
status: Verified on Meitou v0.55.1 (w12_v0551_48h: exit=0, stderr=0 B, 0 faults, day 1 noted=6 kept=6, day 2 noted=20 kept=26; w12_v0551_reload: exit=0, 0 faults; w9_soak_72h: 9 Say lines across towns, day 2 noted=20 told=3 kept=25 said=3, day 3 noted=15 told=3 kept=40 said=6).
files:
  - meitou/KMM_Meitou/Features/Rumors/RumorsFeature.cs
  - meitou/KMM_Meitou/config/rumors.json
replaces: Rumors (chronicle file, war gate, town small talk, journal double channel)
---
# rumors

Concept: docs/concept.md P3. People talk about real world events nearby; each line is backed by a real event and its actual actors.

Implements `KmmStateSystem<State>, ITickSystem, IModSaveData, IRaidObserver, ICharacterDeathObserver, IWorldReady, IStateHashed`.

## Ambient Rumors (`SlowWorld`)
- **Decision**: every `check_hours` (0.5 game h), reads `KmmEvents` via cursor and drains `IRaidObserver` / `ICharacterDeathObserver` queues into `State.Events` (up to `keep_events` 40). Rolls `chance` (0.35), enforces `max_per_day` (3) and `gap_hours` (3), and selects the nearest free non-animal NPC within `talk_radius` (700) who has not spoken yet (`keep_speakers` 512).
- **Lever**: `DialogueSystem.Say(world, who, text, new SpeechOptions { OnlyWhenFree = true, Logged = true })`.
- **Event & Pool Mapping**:
  - `town_taken` and `town_override`: route to `town_abandoned` when `IsNoFaction(Att)` (uninhabited/abandoned), avoiding `"No Faction"` text; `town_taken` templates in `rumors.json` use `%ATT%` and `%TOWN%` (unused `%DEF%` removed so all forms resolve).
  - `racket_refused`: voiced via `racket_refused` pool (`%ATT%`, `%TOWN%`).
  - `caravan_arrived` and `caravan_lost`: placed at destination site `e.B`, using `Att`, `Town`, and mapped cargo `Cat` (`cats` table).
  - `rival`: `"beat"` routes to `rival`; `"return"` routes to `rival_return`.
  - Also voices `campaign`, `boss_down` (`boss_down_title` / `boss_down_named`), `unique_down` / `unique_down_alone` (excluding `FatesFeature.HeadOf`), `gang_fate` (`fate_headless`, `fate_restored`, `fate_extinct`, `fate_captive`), `raid` (`raid_won` / `raid_repelled`), `siege_end` (`held` -> `raid_repelled`, `sacked` -> `town_sacked`), `tribute`, `shortage`, `heat`, `bounty_paid`, `rel_hostile`, `rel_allied`, `warband_renown` (`warband_<tier>`), `war_started`, `standing_trusted`, `standing_outlaw`, `coalition_formed`, `supply_cut`, `maimed`, `outpost_founded`, `outpost_public`, `outpost_tier`, `outpost_lost`, `building_ruined`, `expedition` (`expedition_<outcome>`), `paid`, `pact`, `hunter_dispatched`, `power_armour_donned`, `armour_shattered`.
- **Propagation & Cooldowns**: placed events travel at `news_speed_per_day` (18000, cap `max_delay_days` 7); unplaced events wait `unplaced_delay_days` (1). Max age `max_age_days` (20), max `max_tellings` (2) per event, `form_cooldown_days` (4) per `pool#form@faction`.

## Interactive Local Intel (`AskLocalIntelCommand` in `Inputs`)
- Triggered by the interactive NPC dialogue option (`ChronicleFeature`).
- `BuildLocalIntelLine` gathers live snapshots and speaks immediately via `DialogueSystem.Say(..., OnlyWhenFree = false, Logged = true)`:
  - **Crises first**: active sieges (`SiegeFeature.ReadIntel()`), hunting nemeses (`NemesisFeature.ReadDossier()`), en-route extortion bands (`RacketFeature.ReadIntel()`), and rival relic expeditions/champions (`RivalsFeature.ReadDossier()`).
  - **Ambient fallback**: market heat/shortage alerts (`EconomyFeature.ReadIntel()`), faction fates (`FatesFeature.ReadFates()`), active wars (`world.Players.Wars.All`), and tracked road caravans (`DirectorFeature.ReadCaravans()`).
- Appends compass bearings (`BearingText`: `" nearby"` `<1800`, or `" (<not far|about a day's march|far> <8-way direction>)"`) and picks lines deterministically via `Kmm.Roll` + rotating `_intelAsk`.

## Reload & Hashing
`IWorldReady.Ready` resets `_cursor`, `_lastCheck`, `_day`, counters, `_intelAsk`, `_cand`, and `_pending`. `IStateHashed.Hash` covers `LastTold`, `Day`, `TodayTold`, `Events`, `Said`, and `Forms`.

## Passive signs
Logs: `rumors first IRaidObserver.RaidEnded|ICharacterDeathObserver.Died of a unique|DialogueSystem.Say|AskLocalIntel ok`, `rumors acted Say <name> (town|road) kind=<k> age=<d>d: <text>`, daily `rumors day <n>: noted=... told=... no_speaker=... no_line=... unvoiced=... failed=... kept=... said=...`.
