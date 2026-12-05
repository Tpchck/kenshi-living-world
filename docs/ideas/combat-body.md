> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Ideas: combat, wounds, body, medicine, gear, ranged, stealth, training

Brainstorm front of 29.11 (playtest word: grow in all directions). Nothing here is built or verified in a game.

Tags: [data] read from the game files on 29.11 (tools/kmod.py; "vanilla" = the four core files, "merged" = the build chain
as tools/build/kmm_build.Ctx loads it, without the late world mods and the new KMM output); [doc] stated in a project
document; [guess] not checked. BC = docs/vanilla/ref/body-combat.md, NC = docs/vanilla/check/npc-connections.md,
CTL = docs/engine/npc-control.md. Counts are of records, not of squads met in play.
Gate = the steps of docs/decisions/0011 and the working order built on it: 1 described, 2 placed in a loop, 3 not already
in the game, 4 not refused, 5 whose side, 6 own system, 7 engine. Only open or notable steps are named; step 4 was checked
against docs/decisions/README.md for every item.
Not repeated here: guards and raiders picking up their fallen, road rescue, civilian alarm, loot swaps (NC items 1-5),
cutting of organs and limbs (ADR 0013 stage 5, runtime Cut).

## A. Wounds and medicine

### 1. Splints: join the job and the kit
- Loop / notices: fight, broken leg, splint, the man walks home. Beaten squads leave limping instead of crawling; splint
  kits turn up on the bodies of squads that use them.
- Exists: vanilla has no AI_TASK record with SPLINT_JOB, and sources say NPCs do not splint (BC §8). Merged:
  948 squad templates directly list a package with SPLINT_JOB, 376 have a member with a splint kit, only 146 have both [data]. The
  start kit already gives the player's veterans a splint kit [doc].
- Lever: data (a splint kit on members of squads that already hold the job, through the medkits helper of the wardrobe
  stream). That NPCs then splint is unproven [guess].
- Risk: low. NPC side; the player loots more splint kits. Sign: save, a splint amount on a non-player body part, or a
  lower charge count on an NPC's splint kit.
- Gate: 1 open (do NPCs use the job at all). Effort S. Value 4.

### 2. Medicine by rank and place
- Loop: wound, who owns a kit, who bleeds out or is captured. A starving mob has nothing; hired professionals and
  garrisons carry good kits; a kit becomes a prize worth a fight.
- Exists: merged characters with a fixed kit: basic 725, standard 317, advanced 292, skeleton repair 296 plus 190
  authentic [data]. The advanced kit is the only one without a practical skill ceiling (BC §8) and is nearly as common as
  the standard. Concept rule 6 asks a tier for strong items; patrols of big factions already got kits (C9) [doc].
- Lever: data (the same medkits helper: lower the tier or remove kits by faction temper and place).
- Risk: fewer kits can raise NPC deaths and thin the rescue loop; player loot changes. Sign: save, kits in NPC
  inventories by faction; the "fate:" lines shift between robbed, carried and dead.
- Gate: 5 NPC side; 1 open for the effect on deaths (read the fate log first). Effort S-M. Value 4.

### 3. Blood brings scavengers, and travellers keep away from it
- Loop: fight, blood, beasts arrive; the fallen must be carried off soon or are eaten. A battlefield stays dangerous after
  the fight, which gives rescue and retreat a reason.
- Exists: SQUAD_TEMPLATE "blood smell mult" (fcs.def: attraction to blood and death, about 4 is very strong, negative
  avoids dangerous zones). Merged: 274 templates above zero, 18 below (wild goats, bulls, pack beasts), but only 94 of the
  274 list a package with HUNTING_BLOODSMELL directly; dens, nests and some wolf and spider squads do not [data].
  Predator scoring of blood is read in headers only [doc docs/engine/squads-ai.md].
- Lever: data (give chosen land scavengers the smell package or the number; negative values to caravan animals and
  refugee squads). Never the addSmell call (known crash).
- Risk: more beast attacks on a downed player squad (world behaviour, to be said openly). The number may already work
  without the package [guess]. Sign: save, a beast platoon with a smell package next to a site of fresh bodies.
- Gate: 1 open (not described in docs/vanilla/), 3 open. Effort S. Value 4.

### 4. Measure the window between falling and dying before touching rescue
- Loop: the survival chain (map §4). The player notices nothing by itself; it decides whether items 1-3 and NC 1-3 can
  matter at all.
- Exists: installed bleed and clot constants are third-party (immediate loss 0.35, clot 0.00525); ADR 0010 states that men
  die before anyone carries them, which no session has shown [doc]. KMM_Self already logs "fate:" lines.
- Lever: passive only: read the "fate:" outcomes and compare saves (dead against unconscious bodies, blood values). No new
  logs. Changing the constants moves combat feel: ASK ALONE.
- Risk: none. Sign: the fate lines themselves. Gate: 1 open by definition. Effort S. Value 3.

### 5. Keepers who beat their captives
- Loop: defeat, cage, harm and Toughness growth, escape or sale. A cannibal or slaver cage is worse than a police cell.
- Exists: task BEAT_CAGE_OCCUPANT is used by no vanilla task record and by one merged package ("bugmaster"); event
  SCREAMING_TORTURE has 155 package links [data]; being tortured gives XP (BC §11).
- Lever: data (the existing task into warden packages of chosen factions). Seen in one mod package only [guess it works].
- Risk: reaches the player's captured fighters (NPC behaviour toward the player's squad, name it plainly); a beating may
  kill. Sign: save, a warden with the task as current job; fresh wounds on a caged non-player.
- Gate: 1 and 7 open. Effort S. Value 3.

## B. Body, limbs, prosthetics

### 6. The maimed come back with metal
- Loop: lost limb, price, prosthetic, a changed fighter. An NPC maimed in the world is met again with a limb that fits his
  side: economy legs on bandits, lifter arms on workers, skeleton limbs on rich guards.
- Exists: CHARACTER "robot limbs" on 423 merged characters; 273 LIMB_REPLACEMENT records; "starting health" (born injured
  or maimed) on 51 characters [data]. Cut now creates stumps on NPCs [doc modules/runtime/cut.md]; Veterans uses maimed
  bar men through a negative start value [doc]. `setRobotLimbItem` is bound [doc engine/characters.md, headers only].
- Lever: data first (veteran and survivor templates with a stump or a graded prosthetic by faction); later runtime
  fitting on a remembered loaded NPC (unproven, needs a probe).
- Risk: data none; a runtime limb write may crash. NPC side; the player can take or buy such limbs.
- Sign: save, a non-player character with a replaced limb in a bar or veteran squad. Gate: 7 open for the runtime part.
  Effort S (data), L (runtime). Value 4.

### 7. A limb market that follows the knife
- Loop: fights and cutting, severed and worn limbs, sale, refit. Places that cut people also trade used metal limbs.
- Exists: severed limb items drop (BC §9); organ items go into the cutter's bag (Cut); race refs "severed limbs" on 114
  merged races [data]; limb price falls with its stat penalty (C7) [doc].
- Lever: data (low-grade limbs in vendor lists of cartel and black-market sellers). Mostly the economy front's loop; kept
  here as the body end of item 6.
- Risk: low. Sign: save, shop inventory. Gate: 3 open (current limb vendors were not listed). Effort S. Value 2.

## C. Armour and weapons

### 8. No free lunch in armour
- Loop: gear is a trade-off (map §3: heavy costs speed, running, stealth). The player starts choosing again.
- Exists: 629 of 7396 merged ARMOUR records raise three or more of attack, defence, unarmed, perception, combat speed,
  damage, dexterity, dodge, athletics, ranged or assassination and lower none; 170 of them are in the clothing list of some
  character (examples: assassin and inquisitor uniforms, a "Tactical Combat PDA") [data]. The count does not separate
  pieces meant as rare elite gear, and does not look at coverage, weight or price.
- Lever: data (one rule in the wardrobe or relics stream: a bonus budget by tier, or a paired penalty below relic rank).
  Third-party files stay untouched.
- Risk: changes what the player's squad wears: ASK ALONE.
- Sign: kmod on the built layer; then NPC and shop gear in a save. Gate: 5 open. Effort M. Value 4.

### 9. Crossbows with a job
- Loop: ranged pressure at gates, on caravans and in beast country; bolts as supply and loot.
- Exists: 106 merged CROSSBOW records, 254 characters list one; of 243 squad templates that carry their own faction ref,
  61 have a crossbow user (Tech Hunters 6 of 8, Mercenary Guild 5 of 7, Holy Nation 2 of 14). "race damage" (bonus against
  a race) is used by 11 records, for example a slingbow against Shek [data]. No cover; friendly fire is real (BC §5).
- Lever: data: crossbow roles by squad purpose (wall watch, caravan escort, beast hunters); "race damage" only where a
  record's own name or text already gives the reason.
- Risk: massed crossbows shred their own side and the early player; the damage option counts twice for bolts (BC §5).
- Sign: save, crossbows and bolts on the named squads. Gate: 1 open (which squads shoot in play). Effort M. Value 3.

### 10. The disarmed pick up a weapon, the robbed re-arm
- Loop: robbery and circulation of arms (ADR 0013): the winner takes the blade, the loser fights with what lies around.
- Exists: STRIP_TARGETS_WEAPONS is in 9 merged packages, "don't be unarmed" in 57; the enums LOOT_TO_REPLACE_MISSING_WEAPON
  and GET_RE_EQUIPPED have no AI_TASK record, vanilla or merged; events LOOTING_WEAPON_ONLY (46 links) and
  LOOTING_EVERYTHING (57) are filled [data].
- Lever: data: "don't be unarmed" for squads that can be stripped. A new AI_TASK on an unused enum is unproven.
- Risk: a wrong enum or targeting leaves a squad idle (data-fcs.md 3.2); crash unknown. NPC side.
- Sign: save, an NPC wearing a weapon his template cannot spawn.
- Gate: 3 open (what "don't be unarmed" already does), 7 open. Effort M. Value 3.

### 11. Maker's marks: read an army by its steel
- Loop: loot tells who armed the dead; captured blades point back to a forge.
- Exists: 10 vanilla WEAPON_MANUFACTURER records, 92 merged. "weapon level" refs go mostly to a few of them (Ancient is
  on hundreds of characters, also Unknown, Catun, Skeleton Smiths); makers named after a people or trade (Cannibal Butchers, Hive
  Artisans, Farmers) are listed by very few [data]. NPC weapon variety (B4) is already in [doc].
- Lever: data (give existing makers to the factions their names fit, keeping each ref's model level).
- Risk: grade drift would change difficulty. Sign: save, maker on NPC weapons by faction.
- Gate: 2 weak (flavour unless the circulation loop of ADR 0013 reads it). Effort M. Value 2.

### 12. Natural hide and shells where a creature lacks them
- Loop: weapon classes have counters (map §3): a shell asks for hackers or blunt, soft hide for blades.
- Exists: RACE ref "natural armour" (worn on top of everything) is used by only 5 merged races [data].
- Lever: data. Risk: moves how fights with beasts and hive shells feel for the player: ASK ALONE.
- Sign: kmod only; fights are not readable passively [guess].
- Gate: 1 open (which creatures sources call armoured), 5 open. Effort M. Value 2.

## D. Fighting behaviour of NPCs

### 13. The rout order: a broken squad does something
- Loop: losses, rout, flight, return or revenge (P3). Today flight is a ratio plus the Self shelter walk.
- Exists: event SQUAD_BROKEN has 2 package links in the merged build against 245 for I_DEFEATED_SQUAD [data]. A
  DIALOGUE_LINE "change AI" replaces a squad package when the line is spoken (engine does this in vanilla) [doc CTL 1.5].
- Lever: data: lines on the broken event that hand over a package by temper (go home, drop to looting, make a stand).
- Risk: when the engine fires the event is not described; one loop one owner: merge with the KMM_Self shelter. A replaced
  package stays in the save (ADR 0009). Sign: save, a replacement package on a fled squad.
- Gate: 1 open, 3 open against Self. Effort M. Value 3.

### 14. Who gives up the chase
- Loop: escape by Athletics (map §13). Guards break off near their walls; hunters and fanatics do not.
- Exists: enum DEFEAT_SQUAD_LIMIT_CHASE_RANGE has no record; DEFEAT_SQUAD is in 7 merged packages; event GIVE_UP_CHASE has
  48 links [data]. No chase give-up distance is in any source read (BC §13).
- Lever: new AI_TASK on an unproven enum, in hunter and campaign packages.
- Risk: idle squads. NPC side. Sign: weak (positions in saves only). Gate: 1 and 7 open. Effort M. Value 2.

### 15. Ambushers who play dead
- Loop: looting a battlefield becomes a risk; scavenging stays profitable but not free.
- Exists: enum SLEEP_ON_FLOOR_FAKE_AMBUSH has no AI_TASK record, vanilla or merged [data].
- Lever: a new AI_TASK plus a package on one or two road gangs; the name suggests the intent, the behaviour is unknown
  [guess].
- Risk: unknown task code path (crash or idle squad). Sign: save, members with that job near a road.
- Gate: 1 open (no source describes it), 7 open: first-call proof on a single template. Effort S to try. Value 3.

### 16. Gunners back on the walls (a broken vanilla record)
- Loop / notices: gate fights and sieges (P5): walls shoot back, a breach goes for the gunner (BC §5). Gate and wall
  guards take their turrets again instead of standing under them.
- Exists: vanilla AI_TASK "Man the turrets" (5219-gamedata.base) has enum MAN_A_TURRET. In the installed chain
  "Thrasher Sultan Seller.mod" (line 173 of mods.cfg, 667 lines) writes a single field on it: enum 15, which is
  PROTECT_ALLIES; no installed KMM_*.mod writes the record back. 41 merged packages list the task, among them "Guard town
  shifts -base", "Guard town no shifts 24hr", "Wall Guards", "Shem Gate Guards", "Gate guard -turrets -arrests",
  "_Turrets_24hr", "campaign victory occupy town" [data]. The building-only gunner task (39 packages) is untouched.
  The edit carries no other change and the record keeps its name, so it reads as accidental [guess].
- Lever: data: one record in KMM_Fix returns enum MAN_A_TURRET (third-party file untouched). One owner, data only.
- Risk: low, it is the vanilla value. Garrison turrets fire at the player where he is hostile again: that is NPC
  behaviour, say it plainly. Existing saves pick up the task change on load [guess].
- Sign: save, a town guard with the turret task as current job, or "isOnTurret"-type state on a guard platoon; before the
  fix kmod shows the enum 15, after it 149.
- Gate: 1 ok (BC §5, map §10), 2 ok (P5), 3 it is the game's own mechanic that the build lost, 7 data. Effort S. Value 5.

## E. Stealth

### 17. NPC knives in the night
- Loop: sleep and a watch start to matter; a ninja gang takes one man without a battle, then carries or robs him.
- Exists: enums STEALTH_KNOCKOUT and STEALTH_KILL have no AI_TASK record; 157 merged characters have stealth stats 40+;
  events ASSASSINATION_FAILED (82 links) and ALMOST_WOKE_UP (25) are filled [data].
- Lever: a new AI_TASK (these may be player-order codes only [guess]); fallback: kidnap tasks on a night schedule.
- Risk: high: unproven task on NPCs, reaches the player's sleepers. Sign: save, an NPC with that job.
- Gate: 1 and 7 open. Effort L. Value 3.

### 18. Loud and quiet warbands
- Loop: stealth and escape: which squads can come close unseen follows their gear.
- Exists: armour "stealth mult" differs from 1.0 on 2729 of 7396 merged records (225 carry -1.0, meaning not checked);
  28 of the 243 faction squad templates of item 9 have a member with stealth stats 40+ [data].
- Lever: data (gear identity of sneaking factions: no bulky packs, quiet pieces). Worth little unless NPC stealth acts on
  its own [guess]. Gate: 1 open. Effort M. Value 1.

## F. Martial arts and training

### 19. Garrisons and hired men drill
- Loop: growth (map §2). Towns show men training between shifts; a mercenary hall shows who is worth hiring.
- Exists: 43 merged training buildings by name (dummies, turrets, lock and thief boxes, strength and dodge rigs); the
  dummy task is in one merged package only ("Meep AI"); event USING_MY_TRAINING_EQUIPMENT has 20 links [data].
- Lever: data (a day-window drill goal in off-duty packages, only where the building stands). Town layouts were not read.
  Dummies cap at low skill (BC §11), so no power creep.
- Risk: low; allied NPC may crowd the player's dummies. Sign: save, an NPC with a training job.
- Gate: 1 open (do towns hold the buildings). Effort M. Value 2.

### 20. Bare-hand warbands with a home
- Loop: unarmed fighters train the other side's blocking and give fist-guard gear a use (punching metal hurts, BC §4).
- Exists: unarmed stats 50+ on 86 merged characters [data]; the vanilla martial move set keeps its enabled moves in the
  merge, several unlock later (jump knee 55 -> 70, heavy kick 45 -> 55) [data]; known users in sources: Tinfist,
  Anti-Slavers, Fishmen, Gorillo bandits (BC §4).
- Lever: data (an unarmed detachment only where the lore already gives one; lore check first).
- Risk: low. The unlock levels are a third-party change that touches the player's unarmed fighters: ASK ALONE to move.
- Sign: save, squads with empty weapon slots and high unarmed values. Gate: lore open. Effort M. Value 2.

### 21. Trophies that prove the deed
- Loop: fight, a token on the body, proof to hand in; ties combat to the criminal world.
- Exists: CHARACTER "death items" (put into the inventory at death) is used for materials and cores; none of the ten most
  frequent is a proof item [data].
- Lever: data (named wanted men carry one unique token). Overlaps the law and economy fronts.
- Risk: appears only on death, so it pushes toward killing. Sign: save, the token in an inventory.
- Gate: 3 mostly closed: live and dead bounty turn-in already proves the deed. Effort S. Value 1.

## Findings that are not ideas
- Of all vanilla AI_TASK records, two have another enum in the merged chain: "Man the turrets" (item 16) and "Holy gather
  slaves from cages if not holy" (49573-rebirth.mod, female-or-beast rule -> export-town rule); the second belongs to the
  factions or law front and its writer and intent were not checked [data].
- RACE "extra attack slots" is above zero on about 200 merged races [data]. Sources say the total is clamped to 1-5
  (BC §1, engine-internal) and the build's base is already 5, so large beasts probably gain nothing from theirs [guess].
  The slot count is the player's own setting and nothing is proposed.
- Enums with no AI_TASK record, vanilla and merged: STEALTH_KNOCKOUT, STEALTH_KILL, SLEEP_ON_FLOOR_FAKE_AMBUSH,
  LOOT_TO_REPLACE_MISSING_WEAPON, GET_RE_EQUIPPED, SHOOT_AT_TARGET, KNOCKOUT_PRISONER, DEFEAT_SQUAD_LIMIT_CHASE_RANGE,
  QUELL_AGGRESSION [data]. An enum without a record does not show that the engine can run it as an AI goal; several may be
  order codes only.

## Rank (top 5)
1. Item 16, gunners back on the walls: a one-record repair of a vanilla mechanic that 41 guard packages have lost.
2. Item 1, splints meet the job: a measured gap (948 / 376 / 146), data only, small.
3. Item 3, blood and scavengers: gives wounds and rescue their pressure through a field the data already has.
4. Item 2, medicine by rank and place: kits become a prize and factions differ after a fight (read the fate log first).
5. Item 6, the maimed return with metal: connects Cut, Veterans, limb data and the memory of fights.
Next after these: item 8 (no free lunch in armour; needs the playtest word, asked alone).
