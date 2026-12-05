# Player guide: what is in the build and how to use it

The build is vanilla Kenshi 1.0.65 plus about 650 third-party mods merged into one game (671 mod files in the installed load order of v1, 21 of them our `KMM_*` layers; see `rules/installed_manifest.json`). On top of them sit data and a small runtime that move the vanilla mechanics: resident schedules, shop restock, prices, bounties, dialogue, campaigns. Marks: (log) = the work shows in session logs; (data) = done with FCS records and executed by the engine; no mark = in the build, not confirmed in game. Status and what is proven: [state.md](state.md).

## Town
- Residents live on schedules: work at machines and benches, storage, patrol, shopping, bar, sleep (data, KMM_Town).
- Residents buy in shops and get a daily income (mods shoppingecon and FixShoppingWages).
- A shop is restocked by the town's supply: more often in a rich town, less often in a poor, hungry or besieged one (log: `restock trader`).
- A trader's till depends on the town's wealth: in a ruined town loot cannot be sold.
- Prices depend on the town's stock: what is scarce costs more (log: `TGM write OK`).
- A hungry town: farms and production stand (the vanilla "no raw material" state).
- A craftsman's goods reach the shop through a crate and a carrier; no walking yet, a later refinement.
- What you sell to a shop adds to the town's stock.

## Road
- Faction caravans walk around their towns (mod Faction Caravans).
- The more dangerous the region, the stronger the encounters (data): from Sinkuun and Grey Desert to Ashlands, Sonorous Dark and Cheaters Run. Acid weather stands in 24 regions (strongest in Sonorous Dark), dust storms in 8; armour with protection against it is needed. Gas and heat in Ashlands, Black Desert and Venge are applied by the engine through weather effects; their strength is not analysed from data.
- Traders, vagrants and couriers arrive in towns (log: `arrival trader`, `arrival vagrant`).
- Leaders of wanted gangs carry a real bounty: the head or the prisoner can be handed in the vanilla way.
- A broken squad flees; weak bandits avoid a squad equipped clearly better than them (log: `flee`).

## Paths of growth
- Fighter. Experience comes faster in a fight against a stronger enemy: doubled already at a 5-level skill difference; against those 30 levels weaker there is almost none (data). A rival squad's leader can be challenged to a duel through conversation: a fight to knockout, no war with his faction.
- Bounty hunter. Gang leaders with a bounty, plus the mods More Bountys and Bounties Galore.
- Trader. Buy where goods are plentiful, carry them where there are none; watch the trader's till. Mod traders' tills are capped at 100 000 (in the build since 17.11; before it they reached 50 million).
- Worker and craftsman. You can hire on at an NPC bench (plugin Work for Cats) and rent housing in a town (Rent House). Mod drills and smelters (Soulbody SC, Copper Ore Drill) mine no faster than the best vanilla building of the same job (since 17.11); other mod mines keep their speed.
- Diplomat. The first character has an Envoy's Seal in the inventory. With it, leaders, diplomats and faction chiefs open the conversation "KMM Diplomacy": non-aggression, trade, alliance, oath, demand of submission or tribute, breaking a treaty (log: `Envoy's Seal given`).
- Relic seeker. The Relics research tree (data). The best gear (T5 and relics) is not sold in shops: strong squads wear it and it lies in lairs and ruins. Tech Hunters, United Cities, Holy Nation and Shek send expeditions into dangerous regions (in the build since 17.11, not confirmed in game).
- Base owner. Raids on the base come as a vanilla faction campaign.

## The world changes
- Destroying a faction's squads lowers its vanilla prosperity: the faction grows poorer and sends squads less often (log: `PROSPERITY defeated`).
- Sieges last 3-7 days; a town can change hands, capitals are not taken by assault.
- A rich faction gets an elite guard after two game years.
- Veterans of past fights sit in bars.
- If you kill a named leader (42 leaders, up to 3 per faction), the faction takes revenge with a vanilla campaign: a squad follows you across its land. If you fight it off, a squad one and a half times bigger comes in 5-7 days; if you lose, a collector comes for tribute (if the faction has one). Its people mention the dead man when they meet you, its enemies thank you. Killing and capturing leaders moves relations with the faction more (the vanilla character "importance").
- A leader's corpse drops the blueprint of his weapon or armour (124 leaders, like Dust King and Esata): defeating a rival gives technology. Relic gear never drops as a blueprint; vanilla unique blueprints stay with their owners.
- To learn about a leader with a bounty: a "WANTED: name" poster in a bar or a police station of the paying faction (36 more leaders on top of vanilla: race, gang, where seen, reward) and bar talk. There are no map markers.
- Ask "What is the word on the world?": named NPCs answer, and since 17.11 (in the build) also 14 leaders and ordinary members of 10 factions without leaders (Drifters, Empire Peasants, Nomads, Swampers, Anti-Slavers, gangs): about the world and relics.

## Squad
- Alt lines the selected squad up in a formation (plugin Formations, confirmed in game 16.11).
- On an unconscious body: Harvest Organs; on a robot: Salvage Parts (plugin, not tested in game).

## Tempo
- Running tires: speed falls by at most 15 %; walking and standing recover.
- Fatigue burns food: an exhausted squad starves faster, but not below a third of the scale (a hungry start does not spiral).
- NPCs walk in towns and move at vanilla speed outside.

## The world lives without the player
- NPCs grow on their own: one who beats NPCs of other factions earns a nickname (third victory), on the eighth his squad becomes permanent (the core's combat experience stays in the world), and an outlaw gets a vanilla bounty for killed lawmen. A fallen famed NPC passes his fame to the winner. News of it goes into the journal and rumours.
- Rivals of the player: an NPC you beat and released, who fled, or who defeated you may return with a nickname and a gang; a famed NPC becomes a rival more readily.
- Rumours carry the world's chronicle to bars and the journal; the fates of named heroes; herds migrate (hunters follow them); competitors snatch strong recruits in bars; the player's ore veins deplete.
- A besieged town raises the vanilla alarm while the player is near.
- In a new world the first hours leave traces near the start (not at a town gate).
To switch a module off in an emergency: put its name in `runtime_off` in rules/features.json and rebuild with the game closed.

## If something goes wrong
- `rollback.bat` returns the state before the last install.
- `safe_mode.bat` switches all KMM_* off and plays on clean mods.
- A crash on load with a mods.cfg of about 20 lines: the game was not started through Steam; the build restores mods.cfg.
