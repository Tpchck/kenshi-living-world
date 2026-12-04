---
status: accepted (playtest word 29.11); written, not built, not installed
---
# 0015. Faction fates: one pattern for every organised faction

## Direction (playtest word 29.11)
"What we did for gangs must be done for ALL factions. The levels of organisation differ, but it is the same pattern, the
same vector." When the head falls, anything can happen without contradictions: it dies out, vanishes, is slaughtered,
weakens, starves, gets worse gear, finds a new leader, revives. This word lifts the limit "great powers stay outside" of
ADR 0014 and the refusal "heir to a dead boss" for every level. Second word (29.11): outcomes reach the player through
the environment (places, squads on the roads, supply, prices, dangers), never by direct pressure on the player.
ADR 0014 stays as the gang profile; this record generalises it.

## One pattern
blow -> state of the organisation -> rolls over game days -> outcome (what the world shows, what raids do). One owner:
KMM_GangFate (runtime) rolls and records the fate of every faction listed in rules/gang_fates.json; the stream
tools/streams/gang_fates.py makes every record the player meets; the conductor model executes (strength, money, towns,
crisis, splinters) through its own existing functions. No second machine; the vanilla and third-party world states that
already react to a leader stay as they are and come first (one owner per loop: vanilla town overrides, Reactive World,
CATO, Kaizo rows are never rewritten; our records only add what they lack).

## Census (merged data, 29.11; scratch census of 121 factions with people)
Held together by: one chief (bandits, small cults, tribes), a head with named lieutenants and towns (states and trade
networks), a queen (hives), nobody (hordes and loose civil networks). Read from the world states that the faction's own
squads, campaigns and town variants carry (NPC is / NPC is NOT).

| level | held by | factions (rules/gang_fates.json) |
|---|---|---|
| gang | one chief | the 18 of ADR 0014; Grayflayers (Big Gray), Blackshifters (Big Darkbrow), Stone Rats (Big Al), White Eyebrow Clan, Dust Lords (Lord Drek), Oni (Blue Oni), Steel Raiders (Mr. Habu), Black Dog (Black Dog Boss; his second, Black Dog Boss Secondary, is the named heir), Sailback Poachers (Poacher Kingpin), Dust Reapers (Chakkari), Twinblades (Big Fang) |
| order (clan, cult, guild, movement) | one head; named lieutenants where the data has them; may hold towns | Anti-Slavers (Tinfist; Grey, Bo), Flotsam Ninjas (Moll), Rebel Farmers (Boss Simion), Preacher Cult (The Preacher; generic successors: The High Preacher is only a resident of a conditional town variant), Cult of Fluorite (Violet), Leviathan Ronin (Jean), Final Enforcers (Wulfs), Fishmen (King Gurgler), Gnawed Bone, Blood Butcher and Charred Skull tribes (Marrow Lord, Meat Lord, Cannibal Grand Wizard), Cult of Goblin (The Goblin), Drug Peddlers (Gryf), Fogmen (the Fog King of Bounties Galore, who leads the squad "fog king throne" of the town The Fog Kings Throne; the vanilla-side state "Fog King is NOT alive" already changes that town) |
| state | a head and a chain of named leaders, many towns | Holy Nation (Phoenix; Valtena, Seta), United Cities (Tengu; Inaba, Nagata, Yoshinaga, Sanda, Tsugi, Merin, Shiro, Ohta), Shek Kingdom (Esata; Mukai, Seto, Bayan), Traders Guild (Longen alone: a thin chain, so a fallen Longen leaves it with no regent and it tends to broken), Slave Traders (Lady Kana; Grace, Grande, Haga, Ruben, Wada, the Slave Market Master: seven heads, each the leader of a Slave Traders town squad) |
| hive | a queen | Western Hive (The Queen), Southern Hive (Queen of the South) |
| horde | nobody: numbers and food | Starving Bandits, Bloodraiders, Canhead Exiles (cannibals: many local bosses, Adidan, Wendigo, Baron Samedi, the Butcher, none supreme) |
| outside | not an organisation to break | beasts and wildlife, the player, script and "not real" factions, loose civil networks whose towns already follow the nobles through vanilla overrides (Empire Peasants, Drifters, Tech Hunters, Free Traders, Nomads, Holy Nation Outlaws, Swampers, Deadcat, Mongrel and the like) |

What already lives in the world for these heads and stays the first owner: town overrides of the nobles, Phoenix,
Inquisitors, Esata, Mukai, Longen, the masters, Tinfist, Moll, the queens (docs/vanilla/ref/factions-world.md 3-5), the
third-party world reactions (Slavers, Shek, swamp, May 18), the conductor's leader-town pairs (KC.leader_fell), its
succession crisis (45-120 days, strength -15 %, activity x0.4, a chance to wake a splinter faction) and its splinters
and warlords (KC.activate).

53 factions in rules/gang_fates.json: gang 29, order 14, state 5, hive 2, horde 3. The 11 gangs added later have no
hosts (joined becomes no_host, kept); Dust Lords, Dust Reapers, White Eyebrow Clan and the Oni have plausible rivals, the
others use the fallback rival.

Splinters of a state (the conductor's shards): Holy Nation wakes Holy Nation Outlaws and Flotsam Ninjas, United Cities
Rebel Swordsmen, Yabuta Outlaws and Rebel Farmers, Shek Kingdom Kral's Chosen, Slave Traders Slave Hunters and Hounds,
Traders Guild Free Traders and Trade Ninjas. Some of these have a fate of their own (Flotsam Ninjas, Yabuta Outlaws, Rebel
Farmers, Kral's Chosen, Hounds). Rule: a faction whose own fate is gone (joined, extinct, slaughtered) is never woken as
a splinter, and a woken splinter is not given a second chief by its own fate while the state's fracture holds. The stream
writes `splinter_of` (the states whose fracture wakes it) for each such faction in build/KMM_Conductor/gang_fates.json;
the runtime reads it.

## Blows (only where the engine or the model really knows it)
- Head or lieutenant killed or jailed: world states "is down" / "is free" with `run lua script` (the 0014 bridge), for
  every listed leader; hives also hear "queen is dead" (NPC is, dead) apart from "jailed".
- Heavy losses: the engine's living against dead platoons of the faction (getFactionForce, already probed) and the
  model's strength against its start.
- Towns lost: the model's towns against its start (the model's own town owners, which LINKN shows in the world).
- Hunger and money: the model's hunger and wealth (turf and market wars feed gang money and strength: read, not redone).

## Profiles
| level | states | raids in each state | never |
|---|---|---|---|
| gang | 0014: ruled, headless, starving, splinter, revived, joined, extinct, slaughtered | only ruled and revived raid | - |
| order | the gang states; a named lieutenant becomes the new head before generic heirs; kinds weigh outcomes: cult (schism, new prophet), guild (bankrupt = starving, taken over = joined), movement (crushed = slaughtered), clan | as gang | town residents are never switched off: a vanished order loses its roads, its towns follow vanilla overrides |
| state | ruled, succession (head down, chain alive: the conductor's crisis), regency (a named lieutenant holds the chain), decline (hungry garrisons: its towns' food and medicine drawn down, strength and money cut), fracture (a listed splinter faction wakes and takes provinces), broken (no named leader free or many blows: no chain of command), restored | every state but broken keeps acting, weaker (crisis activity x0.4); broken raids nobody (our records gated, the model sends nothing) | a state never vanishes from one death; absorption only through the wars and sieges that already exist, which a broken state loses |
| hive | ruled, captive (queen jailed), dead hive (queen dead) | captive and dead raid nobody of ours; vanilla rescue sieges keep their own conditions | no heir: a hive without its queen dies (vanilla Deadhive) |
| horde | normal, thinned (losses or hunger: the weaker half of its road squads off), swelling (strong and fed: copies of its road squads, capped) | as vanilla in all three | no chief, no succession |

Odds: weight = base (rules, per level) x factor from strength s, food f, money m, enemies e (0..1, as 0014); state
outcomes also count blows b (leaders down, towns lost share, heavy losses) and lieutenants alive l. First roll 3-10 days
after the blow, then every 7-20 (state 10-30, horde 14-30). State factors: regency (0.2+l)(0.3+s), decline
(1.2-f)(0.6+b), fracture (0.3+b)(1.2-s) only with a splinter listed, broken (0.1+b)(1.3-s) only with l = 0 or b >= 0.75,
restored (0.3+s) only with a leader free again, stay 1. Horde: thinned (1.2-s)(1.2-f), swelling s*f only when s > 0.8 and
f > 0.6, normal 1.

## Fixes taken from the lore check of 0014 (29.11), for every level
1. A host: a faction's "default relation" counts for every pair it does not list; a host needs a shared biome and a
   positive relation, or is named in the rules (supported pairs: Dust Bandits and Black Dragon Ninjas to Band of Bones,
   Sand Ninjas to Crab Raiders, Berserkers and Kral's Chosen to each other, Hounds to Swamp Ninjas); no host beats a weak one.
2. A successor is never copied from a child-only template, and child races are dropped from an heir's race list.
3. The enemy on a slaughtered faction's land is a fighting squad (no trader, no family, at least three fighters), with the
   foreign world states of its source dropped (only its own leaders' states kept).

## Levers
- Data (stream, fixed sids of KMM_Fix.mod): gang and order as 0014 in blocks of 50 (801000-801949 for the 18, 806000-
  807999 for the rest, never renumber); state: down/free per leader and one reserved "broken" state that gates our own
  campaigns of the state (vanilla ones keep their own conditions); hive: down, free, dead, and our campaigns gated by
  "queen down"; horde: reserved "thin" and "swell" with gated copies. Every reserved state is false by default: a silent
  bridge leaves the world vanilla.
- Runtime: KMM_GangFate records `S.ext.gangfate` (v 2), sets reserved states through KMM_Native.ws_set (existing), drives
  the conductor through KC.start_succession (now idempotent per leader, also for KC.leader_fell), KC.activate (existing
  splinters), stock_spend (existing) and strength/wealth; the conductor leaves the resolution of a crisis to the fate of a
  listed faction. Turf (KC.TF) reads quiet/gone and so follows the fate of Grayflayers, Blackshifters and Stone Rats.
- No new engine call.

## Not proven
Everything 0014 lists; whether KC.activate's model towns reach the world for a splinter of a great power (LINKN needs an
own variant per pair); stock drawdown shows in prices only through KMM_Stock; heir names had no lore check (generic).

## Signs
debug.log `[KMM_GangFate] data: N factions (gang a, order b, state c, hive d, horde e)`, `world state scripts heard`;
after a fall `chief down: ...` or `leader down: <state> (<name>)`, `fate <name>: succession -> regency`; chronicle
`gang_*` / `fate_*` lines; in a save the conductor slot `ext.gangfate`, a `succession` record on the state, platoons
"... (thinned)" absent and "... (swelling)" present for a horde.

Amendment 04.12 (playtest, no schedule): a fallen power revives only while it still holds something in world state (a town, money or a living squad); with nothing held it stays gone. The conductor's succession crisis ends by state (strength back to its level before the blow and the power fed); the 45-120 days are only the cap.
