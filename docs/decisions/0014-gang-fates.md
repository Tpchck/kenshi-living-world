---
status: accepted (playtest word 29.11); written, not built, not installed
---
# 0014. Gang fates: what a bandit gang becomes after its chief

Generalised by 0015 (every organised faction, by level); this record stays the gang profile. Rule 3 below and the
host rule are replaced there.

## Direction (playtest word 29.11)
When something happens to the chief of a bandit gang (killed or jailed), anything can happen, without contradictions: the
gang dies out and vanishes; it is slaughtered; it weakens, starves and gets worse gear; it finds a new chief and revives;
it splinters or joins another gang. The outcome is random, depends on the gang's strength, food, money and enemies, and
changes over time.

## Rules
1. Without a chief a gang makes no organised raid on the player's base or on anyone. With a new chief raids return. A
   vanished gang never attacks from nowhere.
2. A new chief overrides the refusal "an heir to a dead boss" (27.11) for gangs.
3. United Cities, the Holy Nation, the Shek Kingdom, the Traders Guild, the Hives and other state-like powers are outside.
4. One owner: KMM_GangFate rolls and records the fate; data (tools/streams/gang_fates.py) only reacts to world states.
5. A vanished gang is vanished for good. A jailed chief who gets free takes his gang back, unless it has vanished. Joiners
   whose host vanishes later go down with it.
6. Named people other than the chief (their own squads) stay in the world.

## Gangs (18, rules/gang_fates.json)
Dust Bandits, Band of Bones, Berserkers, Black Dragon Ninjas, Sand Ninjas, Swamp Ninjas, Red Sabres, Skeleton Bandits, Skin
Bandits, Crab Raiders, Reavers, Kral's Chosen, Hounds, Yabuta Outlaws, Dust Raiders, Dark Reavers, Black Desert Ninjas, the
Gorrillo Bandits. Outside for now: gangs without one chief in the data (Starving Bandits, Bloodraiders, Greenskins, Holy
Nation Outlaws, Rusty Raiders), Grass Pirates (their chief is a script faction, not a character), rebels, guilds, cults,
cannibals and beasts.

## States
| state | what the world shows | raids |
|---|---|---|
| ruled | vanilla | vanilla |
| headless | the game's own broken squads and the remnants of ADR synergy | none |
| starving | small squads in poor gear replace the broken ones and remnants | none |
| splinter | broken bands plus half-size bands, also in neighbouring regions | none |
| revived (new chief 1 or 2) | the chief with his squad, the gang's road squads again, no broken bands | return: copies of its raids, revenge for the old chief |
| joined | the gang is gone; the host gang's bands walk its land | none of its own |
| extinct | nothing: no squad of the gang spawns | none |
| slaughtered | nothing of the gang; the squads of the enemy that did it walk its land | none |

## Transitions and odds
First roll 3 to 10 game days after the fall, then every 7 to 20 days. Weight = base (rules) times a factor of the gang:
strength s (living platoons in the engine and the model's strength), food f, money m, enemies e (stronger hostile powers),
all 0..1 (strength: the model's strength and the engine's living against dead platoons; food: the model's hunger, 0.3 with no
town left; money: the model's wealth; enemies: stronger hostile powers near, 6 = full). Factors: revived (0.3+s)(0.3+m); starving (1.2-f)(1.2-m); splinter 0.3+s; joined 1.2-s; extinct (1.5-s)(1.5-f);
slaughtered (0.2+1.6e)(1.2-s); recovery from starving 0.5+f; staying 1.

| from \ to (base) | stay | headless | revived | starving | splinter | joined | extinct | slaughtered |
|---|---|---|---|---|---|---|---|---|
| headless | 2 | - | 3 | 2 | 1.5 | 1 | 0.5 | 0.8 |
| starving | 3 | 1 | 1.5 | - | - | 1.2 | 1.5 | 1 |
| splinter | 3 | - | 2 | 1.5 | - | 1 | 0.7 | 0.8 |

A middle gang (all factors 0.5), first roll: stay 25 %, new chief 24 %, starving 12 %, splinter 15 %, joined 9 %, extinct
6 %, slaughtered 7 % (without a host the join share spreads over the rest). A new chief who falls too sends the gang back to
headless; each gang has two successors, then no more. Nobody joins a gang that has no chief. A new chief lifts the model's
strength to at least 0.6 of its start; starving, splitting and ending cut strength and wealth.

## Levers
- Data only, works without the runtime: after the chief falls the game's own "chief is alive" conditions stop the vanilla
  raids; the build adds the same condition to the gang's other campaigns (our hunts, lieutenants' revenge, third-party
  rows), and the chief's own revenge waits for a successor. Every new state is false by default, so a silent bridge means
  a gang that stays headless for good.
- Learning the fall: world states "chief is down" and "chief is free" carry `run lua script` (KenshiLua world state
  bridge): the engine's own truth, also for a death far from the player, and again after every load.
- Setting the fate: reserved states through KMM_Native.ws_set (applied by the engine, seen in probe.log for other states);
  saved in the conductor slot S.ext.gangfate, set again after every load.
- Runtime side of rule 1: the conductor starts no raid, capture, ambush or tax visit of a headless gang, a siege of it is
  neither started nor kept, and the squad registry refuses its hostile requests and columns; a vanished gang gets no squad
  at all from our modules and leaves the conductor's world.
- Squads led by another named character are left as they are; a copied squad never carries a named character.

## Not proven (read before calling it done)
- The `run lua script` reference on a world state has never run here. Without it nothing changes after a fall except the
  data part of rule 1.
- Whether a campaign started by a dialogue line or a chain asks for its world states again. Our own trigger lines are gated;
  the three third-party-free vanilla "demands" lines of the Dust Bandits are not.
- Whether the engine spawns a unique new chief from a biome spawn, and when a state change shows in already loaded places
  (squads that exist stay).
- Dust Bandits: the vanilla condition "Dust King alive" counts a jailed king as alive, so their road squads stay while he
  is held; the build adds "free" to their raids.
- Their rescue raid for a jailed Dust King now waits for a new chief (a gang without a chief raids nobody).
- Which gang takes in which (relation -10 or better, shared land first) and the new chiefs' names had no lore check.
- The Gorrillo Bandits have one road squad and no campaign in the data: their fates change spawns only.

## Signs
First, in any session: debug.log `[KMM_GangFate] data: 18 gangs` and `world state scripts heard` (every living chief
reports after a load; no kill needed). `world state scripts silent` = the bridge does not run: repair first.
debug.log `[KMM_GangFate] chief down: ...`, `fate ...: headless -> starving`; chronicle `gang_*` lines; in a save: no new
raid of a headless gang, squads named "... (starving)", "... (splinter)", "New ... chief" platoons, no platoons of a
vanished gang.
