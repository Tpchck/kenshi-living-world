# Player guide: what is in the build and how to use it

The build is Kenshi with about 630 active third-party mods joined into one game, running on the Meitou engine (how to start it: [START.md](../START.md)). Marks: (seen) = it acted in a headless run of the game; (data) = written in the game's records, the engine executes it; (built) = installed, its effect not seen yet. Where a thing was seen and how often: [state.md](state.md).

## Town
- Residents live on schedules: work at machines and benches, storage, patrol, shopping, bar, sleep (data).
- A trader's goods and money are the engine's. Prices follow what the town has: besieged or cut off, it pays more for what is scarce; arriving caravans restore stock and lost caravans drain it (seen).
- Gangs walk into small towns for money. Paid, they leave with it; refused, they come back with a raid (rounds, refusals, raids and goods payments seen; cash purse transfer not yet seen).
- What you sell to a shop counts for the town's store (seen).
- Watch bribery scales with your standing: `1,000` cats for a Trusted Hunter, `1,500` neutral, or `2,500` for a Notorious Outlaw, cooling town heat more effectively when trusted (built).
- Squad armour repair is priced by standing and location: free in public Hamlet/Stronghold outposts, half-price in private camps, `-25%` for a Trusted Hunter, and `+25%` for a Notorious Outlaw (built).

## Road
- Patrols, caravans and scouts of the factions are on the roads from the first days; they are real squads that travel, fight and come home out of your sight (seen). Non-real placeholder factions (`nofac`) no longer generate road patrols.
- The more dangerous the region, the stronger the encounters (data): from Sinkuun and Grey Desert to Ashlands, Sonorous Dark and Cheaters Run. Acid weather stands in 24 regions (strongest in Sonorous Dark), dust storms in 8; take armour that protects from it. Ashlands, Black Desert and Venge have gas and heat.
- A squad that loses too many runs and shelters; how many is too many depends on the faction (seen).
- Bands look for the weak: the wounded, the lone, the loaded, the rich. The same rule holds for you and for everyone else (seen).
- Firearms use custom ballistic audio and visuals across `104` active guns (`24` WAV samples, seen), with tracers and scorch decals.
- Public player outposts (`Hamlet` / `Stronghold`) can draw visits from nearby non-hostile trade caravans (built), and repelling raids on your outpost raises renown and peak warband power (built).

## Paths of growth
- Fighter. Experience comes faster against a stronger enemy: doubled already at a 5-level skill difference; against those 30 levels weaker there is almost none (data). Skirmishes and larger fights produce battle debriefs naming the region and primary enemy faction (seen).
- Bounty hunter. Gang leaders with a bounty, plus the mods More Bountys and Bounties Galore. A "WANTED: name" poster in a bar or a police station of the paying faction tells who, where seen and for how much (data). There are no map markers.
- Trader. Buy where goods are plentiful, carry them where there are none; watch the trader's till. Mod traders' tills are capped at 100 000 (data).
- Craftsman. Rent housing in a town (Rent House). Mod drills and smelters (Soulbody SC, Copper Ore Drill) work no faster than the best vanilla building of the same job (data).
- Diplomat. With the Envoy's Seal in the speaker's inventory, leaders, diplomats and faction chiefs open the conversation "KMM Diplomacy": treaties, tribute, breaking a treaty (`AddDialogueCondition` reached in dialogue seen; full treaty signing not yet seen in a headless run). Active truces halt matching campaign plans and mid-march sieges (built).
- Relic seeker. The Relics research tree (data). The best gear is not sold in shops: strong squads wear it and it lies in lairs and ruins. Factions send expeditions there too, and returning Relic Champions keep their prize across save reloads (expeditions, returns, and `champion=True` home state across reload seen).
- Surgeon. An unconscious body can lose a limb by your order (built).

## The world changes
- Factions make war on each other, and a town whose defenders lose can change hands, if the game's data has that town under the attacker (seen on fast test settings).
- When a gang's chief falls, the gang finds an heir, splits, starves or ends, by how well it was organised (built).
- Kill a named leader and his faction may send revenge after you; his people mention him, his enemies thank you (data).
- A leader's corpse can carry the blueprint of his weapon or armour (124 leaders, data). Relic gear never drops as a blueprint.
- An enemy who beat you, or lost to you and lived, may come back stronger and with men (seen on fast test settings). Returning Nemeses gain epithets (e.g. `the Dread`, `the Butcher`) and deliver rematch barks (built).
- People talk of what really happened: a siege, a shortage, a fallen chief, caravan arrivals/losses, and abandoned towns without a ruler (seen; `town_abandoned` phrasing built).
- Newly spawned NPCs roll randomized regional pocket items across `76` verified lore SIDs matching their biome, species, and role (`Regional Pockets` in `MOD SETTINGS`; robots carry scrap/tech, starving bandits stay poor; seen).
- Open `WORLD CHRONICLE` (`N`) for active wars, `INTEL` (market alerts and tracked caravans with destination and cargo), `DOSSIER` (territory ledger, faction fate duration, sieges, Nemeses with epithets, expeditions and Relic Champions), and `JOBS` (dynamic contracts; board generation and reload persistence seen). All `8` contract kinds are built: `relief`, `caravan_escort`, `caravan_raid`, `blockade_runner`, `racket_cleanup`, `siege_bounty`, `nemesis`, and `relic_intercept`.

## What the build does not do
It gives no rescue, charges nothing from your squad by itself, and does not touch your game settings. Optional harsh systems (`sanity`, `trauma` in `config/features.json`; `ExpeditionFatigue`, `HarshWeatherHazards` in `MOD SETTINGS`) ship turned off by default and can be toggled on at any time.
