---
status: proposed (playtest direction 28.11; stages marked pending wait for their research file)
---
# 0013. The criminal world: bounties, robbery, circulation of goods

## Direction (playtest word 28.11)
Bounty hunters come alive: they react to the wanted, the player and NPCs, at least on the roads, later track them. Bounty
tiers; a stronger hunting squad takes a stronger prize alive and hands it to a law post that is not hostile to it. Bandits
and slavers hand in a prize worth the walk; otherwise anything: harvest, strip, take the cats. Robbers take almost all cats
and the gear worth more than their own, sell it, wear it where it does not make a faction masquerade, use the best weapon
they hold. A robber with someone's goods is not washed away by respawn.

Recognition (playtest word 28.11): wanted posters, the player's characters too, sold in bars and where hunters are; not
everyone recognises a wanted face, not at once, perhaps never; a covered head hinders; small criminals mostly pass,
legends (by their bounty) are known. Searches beyond the town gate, rare and sensible, of NPCs too; a search or a face
check raises the chance of being known. Underworld economy: drugs, turf and market wars tied to trade.

## Rules for every stage
- Every event has a sensible frequency: caps and cooldowns, no spam.
- One law for the player and NPCs; no squad exists only for the player; the reaction grows with the bounty, not with the
  player's strength. The strength of a hunting squad only decides whether it dares (the same for any prey).
- Refused things stay refused: surrender and mercy actions, killer events, logic over the player's orders.
- Data first, then proven runtime levers, the plugin last. One stage, one install, its own passive signs.
- What can kill or maim a character of the player's squad is asked plainly before it is switched on.
- One price of a head (audit of duplicates, playtest 30.11). The vanilla bounty for a witnessed crime stays the base;
  Outlaws B1 only tops it up to its own price (weights of law, unique and trader victims, recidivism), never adds a
  second sum: it waits for the vanilla bounty, adds `price - vanilla` floored at 0 and capped (`b1_add_max`), and adds
  nothing when no vanilla bounty appears. Crimes priced 0 (smuggling, fencing, farm eating) get no top-up. Numbers live in
  docs/modules/runtime/outlaws.md B1.

## Facts so far
- Bounty (docs/vanilla/ref/bounty-hunting.md, bounty-data.md): road hunters only attack, only above 35000 (a leader at
  4000-35000 with a 50% line), only a target typed adventurer; no road squad has the hunt or cage tasks; delivery of a
  bounty prisoner does not exist; nobody tracks. Town gate and police packages hold hunt + cage.
- Harvesting (ref/harvesting.md): two plugins on the right-click menu of a knocked-out target; the victim dies, nothing is
  removed from the body. Any non-animal flesh race gives one random of four organs, the same for every race. NPCs cannot use
  the plugins; their own cage, kill, eat and peel tasks give no organs; no dialogue action harvests. Levers for NPCs: data
  (cage building product, death items) or runtime (item creation seen in game; amputate and NPC kill orders unproven).
  Defects: robot persons get two "Salvage Parts" entries with different loot; the plugin works on own characters; the Crab
  race is flagged robot by the vanilla files and gets robot loot.
- Squad control (docs/engine/npc-control.md): proven in game are package replacement (kept in saves), contract jobs, spawn
  with a target town, nearest and home town, single-character walk orders, off-screen travel of the vanilla town-to-town
  package, the persistent-squad flag (survival mixed: 4 lost in minutes, cause unknown). Never seen: arrival of a squad we
  sent, retargeting a travelling squad, the hunt goal, native campaigns. So a robber staying in the world and a walk to a
  stall are buildable; delivering a captive to police and tracking across the map are not yet.
- Gear (ref/gear-circulation.md): the rusty-weapon case comes from our own equip pass (score ignores grade and maker,
  same weapon class only, never near the player, only right after a rise in item count, stale score table). No vanilla
  task re-equips or sells. Disguise = hat and body pieces of a faction; many factions (hives, mercenaries, starving
  bandits, nomads) have no uniform. Most squads are already persistent; moving an item to a trader is proven for loaded
  characters only.
- Robbery (ref/robbery.md): vanilla takes no cats; the build's third-party "Money theft" mod takes fixed tiers up to
  100000 from the player only (smaller from big squads and high town level, nothing above 50 members), through a looting
  line with 60 to 80 chance. No item filter for looted goods in data. NPC robbing NPC of cats: none. Whether a taken sum
  above the wallet empties it is unverified.

Underworld economy (ref/underworld-economy.md): law on drugs is per item per faction culture; gang land changes only by
boss world states; smuggler squads exist but carry nothing from a producer to a buyer; our model bans a whole drug
category for the Holy Nation only and misfiles producers; contraband catches, drug busts and town takeovers were never
seen in play. KMM town states for Shark, Rot and gang villages are the ready hook for turf.
Recognition (ref/recognition.md): the engine rule alone decides who knows a face (police any bounty, adventurers 1000,
soldiers 2000-4000, civilians 10000, slaves never; takes time; disguise, allies and being carried block it). No data
field hides a face: a covered head needs runtime or the plugin and changes how the player's squad is treated, so it is
asked on its own. Gate searches look for contraband only; our patrol search fires only on contraband carriers. Posters
(135, ours 37, sold by 49 shops) have no effect on recognition.

## Tiers (proposal)
Thresholds the data already uses: low below 4000, normal 4000 to 25000, high above 25000. Castaway start: leader 20000
(normal), veteran 3000 and four at 1500 (low).

## Stages
1. Road hunters take the wanted alive (data). Hunt and urgent cage tasks on the road hunter squads; their bounty-spotted
   lines get the arrest action, lower thresholds with a chance by tier, no target type gate. Unverified until seen: whether
   the hunt task works away from a town, whether the line fires between NPCs, where the arrester walks.
   Signs: a bountied NPC carried or caged far from towns in a save; bounty_spotted effects on the road.
2. Law patrols and slavers by their own law (data): the arrest after a won fight without the town condition for law road
   squads; slavers hand in a high prize, chain a low one.
3. Robbery: cats down to nearly zero as a rule (data first: fine tiers over the mod's own lines, no reductions, so most of
   the wallet goes even if an oversized sum does not empty it); more looting squads; better gear taken. NPC victims need
   the runtime. Built after stage 1 (both add records).
   Coverage (30.11): our line sits in 15 packages. The third-party line stays in the two civilian and shop-guard packages and is
   inherited by 77 packages (civilians, shopkeepers, bars, escorted travellers) that hold no looting line of their own; it fires
   on the same conditions as ours (downed player, over 50 cats), so no new robber appears, only its weaker table stays. An
   inherited line cannot be dropped in a child, and adding ours there would put two lines on one package: left as is.
4. Circulation (pending ref/gear-circulation.md): best weapon into the hands; trophies worn by those without a strict
   uniform, faction-marking pieces carried to a trader instead; a robber with the player's goods stays in the world.
5. Harvest and amputation (playtest word 28.11): NPCs cut organs and chosen limbs from the defeated (knocked out or in a
   coma) where the player can see it, only for a concrete reason and when conditions hold, with chance everywhere:
   - poor bandits harvest flesh victims they will not sell (death); no market condition at runtime: the trade culture of a town is
     not readable from Lua, so the squad's empty purse and the victim's low bounty stand for "not worth carrying";
   - hunters and slavers cut one limb from a prize far stronger than they are (usually a leg, rarely the weapon arm);
   - a band with a crippled member takes a victim's prosthetic and fits it;
   - cannibals and skin bandits take limbs when hungry or for skins; skeleton victims give parts to those who need them;
   - law forces never; daily caps and cooldowns; NPC victims only until the player's squad is asked about.
   Levers: MedicalSystem:amputate (bound, never run here), the NPC kill order and item creation; each under a first-call
   probe with a log line. Only loaded characters can be touched, so what happens is what can be seen.
6. Delivery and tracking: first the in-game proofs of docs/engine/npc-control.md section 8 (arrival of a travelling
   persistent squad, survival, retargeting, hunt goal), read passively from saves; then an existing hunter squad walks its
   prisoner to a law post and, later, travels toward a high bounty's last known region.

7. Recognition: posters first (many more, frozen texts, bars, factions and hunter packs); searches inside towns and of
   NPCs by data dialogue; a covered face only after the plain question.
8. Underworld economy (ref/underworld-economy.md): contraband per item is in the stock model; turf and market wars are
   written (section below); smugglers with a route are open.
Stage 7 part 2 (searches in towns, NPCs checking NPCs, face check) is written as the `street` row of rules/living.json (docs/vanilla/ref/recognition.md 3.5);
not installed; unverified: see-neutral between NPCs, the arrest of an NPC target.
Stages 7 and 8 may move before 1-6 where they only need data; the order is fixed after their research.

## Stage 8 design: turf and market wars (written, not built, not installed)
- Who: only gangs the data shows selling or carrying hashish: Grayflayers, Hounds, Stone Rats, Blackshifters. No new
  gang, boss or cartel.
- Where: the two black markets of the data where several of them already trade: Flats Lagoon (lawful for hashish, dear)
  and Shark. (18.12: the first market moves to Grayflayer Village; Flats Lagoon belongs to the Tech Hunters, so the holder's
  runners only pass through it.) Town owners do not change; the game's own boss states keep swapping Shark and the swamp villages.
- Loop: a holder earns and keeps the town stocked; from time to time a rival moves on it (rare, one war in the world); a
  war of two or three clashes over 10 to 20 days; the winner holds the trade.
- What the world shows: the holder's runners with hashish on the market's ground; during a war both sides' armed crews on
  the same ground, told by data to go for each other on sight; no deals at that black market; a higher drug price in the
  town. Two chronicle lines a war besides the raid lines of its clashes.
- What changes: each clash is the conductor's raid (strength, money, the raided hub's food and goods, so hunger), the
  loser pays a quarter of its purse; these are the numbers KMM_GangFate and the conductor already read. Supply and price
  move only inside KMM_Stock. A gang without a chief fights nobody; a gone gang loses its market.
- Town neighbours: every pair of these gangs shares a town in the data, so a trade war never makes them open enemies (the
  clashes stop at -20 in the model); the only fighting on sight is the crews' own dialogue.
- Nothing is aimed at the player. Owners: KC.TF in the conductor (who holds, who fights), KMM_Stock (stores, price),
  stream turf (rules/turf.json). Docs: docs/modules/runtime/turf.md, docs/modules/data/stream-turf.md.

## Order and gate
Research files first, then stage 1 built and reviewed. The installed build has no played session yet: behaviour stages are
built ahead, and each is installed after the signs of the one before it, unless the playtest word asks otherwise.
