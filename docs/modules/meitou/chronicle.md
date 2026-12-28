---
name: chronicle
kind: meitou feature
pillar: P1, P3
status: Verified on Meitou v0.55.1 (`w12_v0551_48h`, 48 h + `w12_v0551_reload`: `ICharacterDeathObserver` and `ILimbObserver` player events logged, `0` faults); 8-tab HUD panel, `ui-theme.json`, and `Kmm.IsFeatureEnabled` gating built.
switch: meitou/KMM_Meitou/config/features.json "off": ["chronicle"]
files:
  - meitou/KMM_Meitou/Features/Chronicle/ChronicleFeature.cs
  - meitou/KMM_Meitou/Core/KmmCommands.cs
  - meitou/KMM_Meitou/ui-theme.json
---
# Chronicle (`kmm.chronicle`)

Native Vulkan HUD living-world ledger (`WORLD CHRONICLE`) and custom `Grimdark Ash & Brass` UI theme (`meitou/KMM_Meitou/ui-theme.json`, `id: "grimdark-ash"`, `rustOpacity: 0.72`, `plateOpacity: 0.96`).

- Adds a compact `CHRONICLE` utility pill above the Command Dock (`MeitouUi.AddUtilityPill`) toggling a draggable native panel (`MeitouUi.AddPanel`, `610x430`, keybinding `N` via `kmm.toggle_chronicle`).
- Header displays live `WORLD PULSE` (`W:<wars> C:<coalitions> O:<outposts>` plus current settlement/biome and day/hour), quick overlay toggles (`LINES`, `MARKS`, `3D TAGS` bound to `KmmSettings`), live `WARBAND` tier & power (with `ARM <pct>%` when worn), and active warnings (`HARSH BIOME EXPOSURE`, `WEATHER ALERT` when `HarshWeatherHazards` is enabled, `ARMOUR HEAVILY BATTERED` at `>= 22%` wear).
- **8 interactive tabs** (cached tab IDs and dynamic count labels for `INTEL`, `DOSSIER`, and `JOBS`):
  - `ALL`: full reverse-chronological event feed (`MaxEntries: 120`).
  - `WAR`: live `TERRITORY & POWER` banner (top 6 factions by towns/delta/men), active wars & coalitions banner, and war/siege/combat/outpost-raid/proximity/resolve events.
  - `ECON`: shortages, caravan arrivals/losses, town heat, major trades, Watch bribes, masterwork forging, gang tribute/refusals, and rival expeditions.
  - `FAME`: live `Trusted Hunter` / `Notorious Outlaw` standings banner, bounties, relation shifts, warband renown, recruits, power armour, blueprints/maps, captivity/escapes, captures, audiences, pacts, contracts, comrade deaths, and player limb losses.
  - `OUTPOST`: live player outpost roster (`Tier`, buildings, raids defended, `PUBLIC TRADE` / `CLOSED`) and outpost lifecycle events.
  - `INTEL`: real-time market shortages and Watch lockdowns (`EconomyFeature.ReadIntel()`) plus `TRACKED CARAVANS` (up to 6 live caravans with faction, origin, destination, cargo, and squad size from `DirectorFeature.ReadCaravans()`).
  - `DOSSIER`: consolidated strategic intelligence — `STANDING & BOUNTIES`, `RECENT BATTLES` (from `GrimdarkCombatFeature.ReadBattleReports()` when `BattleDebriefs` is on), `ACTIVE PACTS & TRUCES`, `ACTIVE NEMESES` (rank, epithet, region, meeting count), `ACTIVE SIEGES`, `ACTIVE HUNTS`, `RIVAL RELIC EXPEDITIONS` (active expeditions and returning `Relic Champions`), `GANG EXTORTION` (`RacketFeature.ReadIntel()`), `TERRITORY & POWER` (top 8), and `FACTION FATES` (shifted states, days in state, and tracked leaders).
  - `JOBS`: dynamic contracts board (`ContractsFeature.ReadBoard()`) across 8 contract kinds (`relief`, `nemesis`, `siege_bounty`, `relic_intercept`, `caravan_raid`, `caravan_escort`, `racket_cleanup`, `blockade_runner`) with direct `ACCEPT` (up to 2 active) / `DROP` buttons queueing `AcceptContractCommand` / `AbandonContractCommand`.
- **Feature gating (`Kmm.IsFeatureEnabled`)**: HUD tabs, header alerts, character-panel dossier lines, right-click verbs, and dialogue replies check `Kmm.IsFeatureEnabled(...)` (`warband`, `grimdark`, `survival`, `economy`, `director`, `nemesis`, `siege`, `contracts`, `reputation`, `trauma`, `sanity`) so features disabled in `config/features.json` cleanly omit their UI elements.
- **`KmmCharacterStatusUi` (`IUiExtension`, `kmm.chronicle.status`)**:
  - Compact status badge (`ARM <pct>%`), item tooltips (`Condition`, `Player-forged`, `Ceramite plate`), town panel lines (`Market`, `Siege`, `Racket`, `Outpost`), strategic map lines & markers (contracts, sieges, hunting Nemeses, expeditions & Relic Champions, rackets, market alerts), and 3D overhead name tag overrides.
  - Standing- and outpost-aware dialogue replies (`InteractiveDialogue`): local war/siege intel (`AskLocalIntelCommand`), auto-quoted squad armour repair (`RepairSquadArmourCommand`), local contracts (`AskContractsCommand`), Watch record amnesty (`BrokerAmnestyCommand`, 4,000 cats), trade tips (`AskTradeTipCommand`), and standing-scaled Watch bribery (`CoolWatchHeatCommand`: `1,000` Trusted Hunter / `1,500` neutral / `2,500` Notorious Outlaw).
  - Character panel dossier lines (`Rank`, clickable `Armour Integrity`, `Exposure`, `Climate Gear` / `Weather Alert`, `Fatigue`, `Trauma`, `Sanity`, `Threat`, `World Fate`), right-click verbs (`Field-Patch Armour (+15%)`, `Tavern Respite (-450c, +Sanity)`, `Inspect Living World Dossier`), and player building outpost rows.
- **`ChronicleSystem`**: implements `ITickSystem`, `IItemUseObserver`, `IItemCreatedObserver` (tags player-crafted weapons/armour/crossbows `KMM_Meitou = "forged"` and logs `Level >= 75` masterworks), `ICharacterDeathObserver`, `ILimbObserver`, `IModSaveData`, `IWorldReady` (resets UI/location/cursor caches on load), and `IStateHashed`; emits hourly proximity alerts within `3500m` for hunting Nemeses, returning relic expeditions, and hostile caravans.
