# Vanilla Kenshi 1.0.x: world and economy mechanics

Scope: unmodded game. Collected 2026-11-27 from public pages and a light read of vanilla data.

## How to read

- [guide] player guide; [forum] Steam discussion; [wiki] community wiki; [game files] fcs.def, gamedata.base, Newwworld.mod, Dialogue.mod, rebirth.mod.
- "snippet" = seen only in a search summary, the page itself was not read. Page text was read through a summarising fetcher: recheck wording before quoting.
- Guides: G1 "Roadmap for New Players and Basebuilding" (FearAndLoathing, 2018-2019; first ~100k of 120k characters read);
  G2 "The Art of Stealing" (TYLER, THE CREATOR; translated); G3 "The Ultimate Kenshi Guide" (SKEL, 2023-2025). Links at the end.
- Z = Kenshi.zone research notes: a data-oriented [wiki], used for formulas that guides do not give. Not an official source.
- "Files:" lines are checks against vanilla data. A matching value confirms the record, not the engine behaviour behind it.

## Factions and relations

Guides
- [guide G3] Holy Nation attacks skeletons and prosthetics on sight, dislikes Shek, Hivers and women; travel with a male Greenlander. [guide G1] same, only male Greenlanders are safe.
- [guide G3] Delivering bandits raises relations with the receiving faction; following trade caravans raises Trader relations.
- [forum, snippet] Most factions offer no repair path; helping one side angers its rivals. Some groups (manhunters, slavers) attack even at neutral.

Reference numbers (Z)
- Range -100..+100; ally from +50; hostile at -30 or lower (see Contradictions). War declaration sets -35; ceasefire lifts to -25.
- Harm: hit -0.05 (floor -20), knockout -2.5..-10, kill -20, caging -10, times location (home town 1.0, allied town 0.6, wilds 0.025) and victim importance (0 / 1 / 100).
- Gain: healing a downed patient +0.15 per second up to +5; quest +10; buying a slave free +4 (community figure).

Files: relation to count as enemy is per faction; Holy Nation, United Cities, Shek, Slave Traders, Traders Guild, Dust Bandits have -10; Cannibals 0 with default relation -100.
fcs.def: a faction flagged "not real" takes no crime or aggression; "coexistence" factions usually avoid attacking neutrals unprovoked; "legal system" names who enforces its crimes.

Practice: pick an enemy early and accept its price; fights in the wilds cost far less standing than fights in a home town (Z).

## Crimes, witnesses, bounties

Guides
- [guide G3] Bounty targets show a label on the name; hover to see where wanted. Deliver to a police station and put in the prisoner cage; random bandits are worth about 2000.
- [forum, snippet] Timer is visible only in the issuing faction's area; being caught again raises the sum and restarts it. Even blocking when attacked can give an assault bounty.
- [forum, snippet] No cross-faction payout; some places (the Hub) have nobody to pay or collect.

Reference numbers (Z)
- A crime counts only if an enforcer sees it. Trespass 100, looting 500, assault 500, break-in 1000, theft / jailbreak / uniform theft 2500, kidnapping / terrorism 5000, VIP assault 50000.
- Expiry 0.04 h per cat (500 = 20 h); 10000 and more never expires. Jail 0.02 h per cat (half the expiry); above 25000 is life.
- Turn-in: full alive, half dead, once per person. A correct faction hat and body uniform (disguise over 0.6) hides crimes against that faction; not for slaves.
- Recognition: police at any sum, adventurers from 1000, soldiers 2000-4000, civilians from 10000.

Files: fcs.def has "assigns bounties", "bounty amount / fuzz / chance", faction "offers bounties" (true for Holy Nation, United Cities, Shek; false for Cannibals, Dust Bandits, Slave Traders, Traders Guild); global "prison time" multiplier 1.0.

Practice: bounty hunting is widely called the easiest big money [forum, snippet]; strip the target first, its gear goes to a police chest (Z, report).
Handing over Holy Lord Phoenix makes the Holy Nation permanently hostile (Z).

## Prison, cages, slavery

Guides and forums (no full slavery guide could be read)
- [forum/guide, snippet] Escape: pick your shackles, then the cage; wear guard clothing; leave at night. Stealth, Assassination and Thievery matter. From Rebirth, sneak out by the mountain paths at night.
- [guide, snippet] Brute force: shackles break with effective strength above 3 x hardness 20. Lockpicking is trained on your own and neighbours' shackles.
- [guide, snippet] "Simple Guide to Slaver Mechanism": ways out include alliances bought through the Traders Guild; carrying shackled characters into a slave shop can make the shop attack.
- [forum, snippet] Bailed NPCs may join if you did not jail them yourself; possibly patched.

Reference numbers (Z)
- Shackles: 20 kg, movement x0.8, stealth x0.6, combat skills -15. Lockpick chance 0.9 if lock <= skill, else 0.9 / 2^((lock - skill)/10); captivity -10 skill; under 5% is not attempted.
- Becomes "escaped slave": about 354 m from the owner outside town, owner squad gone 45 s or down, picking seen, suspicious behaviour. Then escaped 12 h, former slave 96 h, free.
- Slave price = (Strength + Melee Attack + Dexterity) x race coefficient, 1000..20000; sale to slavers = half, 200..2500; ransom of your own = double.
- Leaving jail early = escape (+2500). Bail clears the bounty; cost unconfirmed (said to be twice the bounty). Freeing slaves in town = terrorism 5000.
- Player prisoner cages need research; prisoners must be fed or they starve.

Files: Prisoner and Hive shackles lock level 20, Faulty shackles 5. fcs.def: characters have an initial slave state; factions set slave clothing and whether conscripted slaves get weapons; AI packages have separate "Slave AI Goals".

Practice: players use captivity to train lockpicking, stealth and toughness; they suffer from guards re-shackling and hunger. [guide G1] Miners outside walls get enslaved; keep prisoners only as sparring partners, they eat (Shek the most).

## Cannibals

- [forum, snippet] Only organic characters are taken; skeletons are mobbed but not caged. Eating order depends on cage position and time held; hopping cages was said to reset the timer (may be patched).
- [guide G3] Expect them in Arm of Okran and Bast.
- (Z) Captives are bandaged to keep them fresh; they are killed periodically only once cages are full, so there is time to rescue. Cannibals retreat after about 30% losses.
- (Z) Raids: standard 15%/day (full within 2.2 km, none past 4 km, 5-day cooldown), scrawny 15% (4 days), Canhead 20% (5 days), swarm 25%; raiding party 6-25.

Files: confirmed lock level 21 for cannibal cages, doors and containers, random 15; run-away ratio 0.3; roaming population 100. Raid records have chance per day 0.15 / 0.15 / 0.20 / 0.25 and "repeat limit" 5 / 4 / 5 / 3 (Z reads repeat limit as cooldown days).

## Lockpicking, stealth, theft, assassination

Guides
- [guide G2] Have Stealth and Thievery 20+, better 30+, before robbing shops. Light armour (heavy is noisy), stealth coat, no worn backpack while working; carry a second bag in inventory.
- [guide G2] Watch the eye icon (blue hidden, yellow spotted, red seen). Steal at night, pause to inspect containers. Shop method: close the door, knock the keeper out from behind, then pick the body up: the wake timer is said to freeze while carried.
- [guide G2] Stealth training: sneak through crowds in safe towns. Lockpicking: chests and cages in lonely buildings or at night. Steal and return an item repeatedly for XP.
- [guide G3] Mind NPC facing and hearing; do not sell stolen goods in the town of the theft. Training-method ceilings: Assassination 9, Thievery 10, Lockpicking 20, Stealth 20+ (sneak while mining).
- [wiki, snippet] Knockout odds fall with target Toughness and Assassination (weighted double), Thievery or Defence. A successful pick gives 5x the XP of a failure.

Selling stolen goods (Z): half price; caught chance at an ordinary trader 60% at Thievery 0, 43% at 20, 26% at 40, 9% at 60, 0% at 70+; much worse if the owner belongs to the trader's faction.
Shinobi Thieves cost 10000 and give a fence [guide G1, G3; Z]. Z mentions a "laundering through a container" trick as unconfirmed.

Files: lock levels are per faction (Holy Nation doors 25, containers 30, cages 35; United Cities doors 30, containers and cages 40; Shek 40 +/-20; Slave Traders and Traders Guild 55 +/-20), plus a per-building "lock level bonus". Not found: an assassination or theft chance formula.

Practice: theft is called the most profitable path once a thief is trained [forum, snippet]; popular targets are the Black Desert City weapon house, Armour King and robotics shops [guide G2, G3].

## World states and falling towns

No full player guide on this was readable; the base is Z, forums and one article.
- (Z) A state is a set of conditions on named characters ("is", "is not") or on the player's alliance or enmity; all must hold. Death and imprisonment mostly count the same; some states accept only one of them.
- (Z) Each town picks its replacement version when its zone loads; the candidate with most conditions wins. Failed states also drop waiting raids and remove wild squads from spawn tables.
- (Z) Releasing a captured leader rolls most effects back after a reload. [forum, snippet] A developer said states generally do not revert; some flip between alternatives.
- [forum, snippet] Blister Hill falls over only when all main Holy Nation leaders are gone. [article, snippet] Phoenix, Seta and Valtena effects are linked.
- (Z) Going after a secondary leader while the main ones live brings escalating attack waves. Recruiting a named character does not remove them from the ledger.

Files: 152 WORLD_EVENT_STATE records (matches Z); dialogue lines can require a state; characters have "death triggers" and "imprisonment triggers" pointing to campaigns.

Practice: save before removing a leader; player property in a replaced town may be lost (sources disagree).

## Raids, campaigns, taxes

Guides
- [guide G1] Early raids: pull them with the fastest runner onto town guards; evacuate rather than defend a small outpost. Shek come for tribute; refusing leads to war.
- [forum, snippet] Any placed building makes "your outpost" raidable; strength follows faction relations more than base size. Leave before arrival and return days later. Hired mercenaries (about 8000 a week) can hold the base.
- (Z) Types: tax, suppression, retaliation (escalates), location raids (cannibals, skin bandits, fogmen, slavers), roaming squads. Rolled every 6 world hours, only against loaded outposts with your people; attackers rout below 20% strength.
- (Z, community) First United Cities tax visit asks 3000 with 3 days; Traders Guild membership (100000, or 75000 with an outpost) removes it.

Files: 180 FACTION_CAMPAIGN records; campaign counts United Cities 16, Holy Nation 12, Shek 10; the tax visit has chance per day 0.5. fcs.def: dialogue can trigger, lock or unlock a campaign (delay in hours and % chance); faction "biomes" matter for assaults on a player base.

## Recruitment

- [guide G3] Bars are the main source. Priced: Beep 2400, Izumi 2500, Bard and Pia 3000, Soman 3500, Knife, Jewel, Reva 6000 (Reva refuses male Greenlander recruiters), Griffin 9000. Free: Hamut (if you oppose slavery), Miu, Crumblejon, Digna, Doctor Chung, Red, Riddly, Burn, Sadneil.
- [guide G1] Hobbs is free in the Hub; most hires cost 6000, some 3000; Squin bars stay open and restock daily; some Shek dislike human recruiters.
- [guide, snippet] Hired skeletons appear in dangerous regions (Shark, Mud, Deadlands waystations) at about 3000-6000. [forum, snippet] Bars refill after days, up to a week.

Practice: take cheap and free recruits early; each one needs food and a job. G1's early squad was about 10.
Files: not checked (prices live in dialogue actions).

## Trade and prices

Guides
- [guide G1] Copper is worth twice iron; sell where the town multiplier is above 100%. Vendors have limited cash: use several towns.
- [guide G1] Hashish from the Swamp: Shek 350%, Holy Nation 400%, Clownsteady and Drifter's Last 500%, Slavers 600%, United Cities towns 1200%; one test got only about 5x and was slow. Grog runs and Fog Prince heads (about 6000) also listed.
- [guide G3] Sell robotics at Black Desert City (about 500%); thief fences pay less but accept stolen goods. [forum, snippet] Repair kits and heart protectors are favoured compact goods.

Reference (Z): trade goods sell at full price, loot and stolen goods x0.5, gear x0.25; each town rolls about +/-30% per good; trader cash about 0.25 x stock value (3000..25000); restock mostly every 24 h and not while stock remains.

Files
- Confirmed: trade price mult 0.6, food 0.5, loot 0.5, loot GEAR 0.25, player-made weapons and armour 0.25, "trade profit margins" 0.3, weapons 0.4, armour 0.6. fcs.def defaults differ (loot 0.4, gear 0.15); the data values apply.
- Hashish by culture confirmed: empire 1200, slavers 600, empire SW 500, holy 400, shek 350, swamper 100. Blood rum: empire and slavers 400.
- Values: Copper 300, Raw Iron 150, Building Materials 150, Iron Plates 250. Copper x0.6 = 180 (Z base price).

## Mining and farming

- [guide G1] First mine copper near Squin or iron inside the Hub walls; research ore storage; put storage next to the vein; Labouring changes speed only. Sneaking miners train stealth.
- [guide G3] Shift + right-click the node and the storage to queue jobs; jobs run top-down; the Jobs toggle must be on.
- [guide G1] About 1200 nutrition per cycle feeds 30 Greenlanders (about 40 bread or 17 dustwiches). XL cactus farm: about 25 h per 64. Wheat on arid land runs at 60%. Start with dried meat, upgrade farms gradually, stock seed crops.
- [guide G3] Check ground water and fertility before settling. (Z) Fertility sets yield, region sets which crops live; ore yield drops to zero over 1500 units from a node; off-screen output is much lower.

## Buildings and defence

- [guide G1] No building in or beside towns. Wall the whole base, one or two entrances, walls tier 2+ so they take turrets; U-shaped killzones with an outer gate, then a second line (raiders may dig through); miners and food inside.
- [forum, snippet] Long gate corridor with turrets on both sides; turrets on inner buildings survive a breach; harpoons beat crossbows; keep gunners out of each other's line of fire; engineers repair the gate.
- (Z) Wall bonus to turret damage 0/10/20/30% for tiers II-V; shooting down up to x1.5, up x0.6; underpowered turrets fall to 20%. New walls, stairs and mounts may work only after save and reload.
- Players suffer from: pathing gaps in walls, constant raids in cannibal country, hunger and power shortages, beak things in Vain [guide G1; forum].

## Contradictions

- Hostility threshold: Z says -30; vanilla faction records give -10 "enemy classification" for the main factions. Not tested; treat -30 as unproven.
- Copper price: G1 160-175 (2018); data 300 x 0.6 = 180; older forum 185. Building materials: 150 record value vs 108 as Z's recipe-derived price.
- Escape: one guide says removing shackles makes you an escaped slave; Z says the status does not depend on that; guards still see a slave.
- World states reversible: Z mostly yes on release; developer comment (snippet) mostly no.
- Lockpicking cap: forum 30-40 on common locks vs faction locks up to 55 +/-20 in data.
- Town icon needs 8 or 10 turrets: forum posts disagree.
- Hashish markets: a Steam hashish guide (snippet) names only 400% sites as worthwhile; data allows 1200% in empire culture.

## Links

- G1 https://steamcommunity.com/sharedfiles/filedetails/?id=1576181991
- G2 https://steamcommunity.com/sharedfiles/filedetails/?id=3689499309
- G3 https://steamcommunity.com/sharedfiles/filedetails/?id=2980676167
- Slavery guide (snippet) https://steamcommunity.com/sharedfiles/filedetails/?id=2076066882 ; hashish guide https://steamcommunity.com/sharedfiles/filedetails/?id=1607627355
- Kenshi.zone: https://kenshi.zone/en/ + bounty-crime, prison-escape, cannibals, world-states, economy, faction-relations, base-building
- Forums: https://steamcommunity.com/app/233860/discussions/0/ + 1741105805754201818, 1648792158831430879, 1750147885670533499, 1741105805752806751, 1471969431595511618
- Wiki/article (snippet): https://kenshi.fandom.com/wiki/Bounty ; https://kenshi.fandom.com/wiki/Assassination ; https://www.iskmogul.com/kenshi-holy-nation-world-states/amp/

## What a faction's buildings hold (H2, read 01.12 from the merged data)
- Lever: FACTION `item spawns` bar / HQ / armoury / resident / treasure, each a VENDOR_LIST ref (v0 100 in all but two rows, the other 25). Only 12 of about 320 factions use them (Deadcat, Swampers, Trade Ninjas, Mongrel, Skeletons and Skeleton MkII races as `robot house`, Cyborgs, Big Dave's Ninjas, Victor's Hideout, Clownsteaders); the rest hold what their building types hold by default. 13 HQ, 8 resident, 7 armoury, 4 bar, 2 treasure rows.
- Save read 01.12 (zone files of the owner's saves; Flats Lagoon ~400 containers, Crumbling Labs, Free Settlement):
  - seen: containers of a town whose faction has no `item spawns` field and no town `loot spawn` are still full: a default
    fill exists; the fields override it. Only 77 of 311 Flats Lagoon containers fit inside one VENDOR_LIST; most mix lists
    (all trade goods 1013-gamedata.base, house contents 42076-rebirth.mod, robot-limb lists). Item kind does not follow the
    building (a Small Barrel holds clothes, books, blueprints and fruit).
  - seen: a ruin's own `loot spawn` lists (Crumbling Labs, KMM_Fix) fill its containers (56 of 61 rows from them).
  - inferred: a weighted draw of a few entries per container (1-28 rows, 80% stacks of 1, weight-500 entries favoured);
    ruin `loot spawn` v0/v1 read as min..max picks; "A Coin" rows match the money roll.
  - inferred: first fill once per zone (instance ids stable across saves); a refill by the engine is not shown (changes
    between saves 20 minutes apart cannot be told from looting by people).
  - not tested: none of the 12 field-using factions owns a town in any save. Adding the fields to more factions is an
    override of the default mixed fill, still unmeasured; H2 stays open until a save holds such a town.

## Not found / unclear

- Not read: Reddit (not accessible), Fandom pages (refused), Steam guides 2076066882 and 2359162973 (rate limited). Guide coverage of slavery, world states, cannibals and raids is therefore weak: reread these first.
- No reliable source: pickpocketing rules, noise radius, assassination formula, bail price, recruit price rules, tax schedules, mercenary rates, ore output rates, how engine combines faction enemy threshold with attack behaviour.
- All guides are of uncertain game version; G1 predates later patches.
