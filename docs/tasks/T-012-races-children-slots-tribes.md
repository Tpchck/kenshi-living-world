---
id: T-012
status: installed 2026-11-26 12:39 (main 0055824), signs pending (docs/state.md)
block: playtest 25.11 "children still visible (young Shek); races checked for duplicates and bugs; every kept race gets every
  slot that fits its body, mod slots included; monsters by lore without clothes; dynamics between the cannibal tribes"
decision: docs/decisions/0001, 0005; concept P1, rule 6
install: after review (a second review of step 5 if it touches Lua)
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-012. Races: no children, no broken copies, every fitting slot open, cannibal tribes alive

## Facts (races audit 25.11, merged view; caches race_rev/race_files/race_rows.pkl in a scratch folder)
- Children: only Young Shek `10-Young_Shek.mod` (workshop 2995392324): playable, in RACE_GROUP Shek 42902-rebirth, 16
  characters (6 own: Young Shek Warrior, Young Berserker, 3 hire recruits, Sword for hire -> 5 Shek Patrol squads, Berserker
  squad, recruit lists of Admag, Squin, the Hub, Last Stand, Great Fortress, Bastion; 10 mixed race lists: vanilla Slaves
  5258, Southern hive 96355/57/59, KMM_Traces clones 904/906/908/910/912/913). race_unlink regex
  `\b(child|juvenile|hatchling|kid)\b` misses "Young", "Teen", "Juvenille". Other child races have no spawn user.
- Races: 1 965 records, 348 used (103 humanoid, 245 animals). Bugs: 0 animation files on Steel Legion Screamer MkI
  (playable, Skeleton group), Thrasher/Thrasher Servile, Enforcer Sergeant/Constable (TestAnimal.mod, 3 in saves), Rusty
  Raiders Dead Skeleton / "Human" / skeleton debug, Lizard Bird; gigantic=False on every mod hive and human variant (vanilla
  True: they vanish at range); 1 head on Kaizo cannibals and Cyborg hives. Copy: Green Hive Prince (Strangers and Freaks,
  1 character) = Hive Prince 5346. Debug/prop races used by Rusty Raiders characters.
- Slots: RACE has only `no hats` / `no shirts` / `no shoes`; body, legs, belt always open; fit follows the body mesh
  (items rigged on the standard skeleton), not the race record. ARMOUR `races` / `races exclude` decide per item.
  Extra Inventory Sections plugin adds eyes/neck/gloves sections for every inventory; reachable NECK 34, EYES 9 (KMM_Wardrobe
  only), GLOVES 0. KMM_Wardrobe slots_ext gives eyes/neck only to `human_male\.mesh$` (Shek, Hive get 0).
- Gaps for 38 mod races sharing a vanilla body: 599 allow refs (77 items list the base, not the mod race) and 2 922
  exclude refs (207 items exclude the base, not the mod race: clipping gear). Cause in fix.py race_link: edits only records
  with a vanilla sid suffix, and decides "vanilla race" by suffix: Greenlander 17-gamedata.quack, Shek 5276-chareditor,
  Hive Prince 5346-stick_people, Skeleton 17946-stick_people, Deadhive Prince 18915-small_changes_otto, Alpha Fishman
  1532526-Newwworld Plus are missed (Shek has no base; Dark Hive Prince based on South Hive Prince).
- Monsters wearing clothes today: Fishman, Alpha Fishman (499 hats, 474 body), Mist Ghoul/Fiend/Horror/Mother (301-521
  hats), Lizard Bird (509 hats), Thrashers (body/legs/belt).
- Cannibals: 15 Reactive World tribes (1533535-47, 1533640 Grand Wizard's Horde, 1533643 Meat Lord's Horde, 4998980 Blind
  Eyed Kin) + 1533721 Cannibal Remnants: default -100, no explicit relations, unseen by KMM streams (late mod). RW
  succession by world states: chief dead while a warlord lives -> village goes to his horde; both dead -> Remnants;
  takeovers of Bastion, Fort Simion, Drin, Sho-Battai, Okran's Fist. Bloc 2: Canhead Exiles 518 + Bandit Variety tribes
  5000113/14/15, mutually +12..+20.

## Steps (one commit each; verify_all green)
1. Children out. fix.json race_unlink.groups.children: races + `10-Young_Shek.mod`, race_rx
   `\b(child|juvenil+e|hatchling|kid|teen)\b|^young\b` on RACE names only; build check that no playable race, RACE_GROUP,
   FACTION races, CHARACTER race or recruit/slave list (KMM_Traces clones included: race_unlink runs after traces) holds a
   forbidden race; planted test.
2. Vanilla race by origin. race_link and race_audit decide "vanilla race" by the record's first loader (vanilla files),
   not by sid suffix; bases for the 6 odd-suffix races; one helper in _shared.
3. Broken and copy races. Green Hive Prince -> 5346 (characters retargeted); Dead Greenlander / Dead Skeleton / "Human" /
   skeleton debug out of spawn paths (race_unlink group "props"); Steel Legion Screamer MkI and Enforcer races get the
   animation files of their base (race_anim_auto) or leave playable/spawn paths if no base fits; gigantic=True on mod
   hive and human variants (as their base); extra heads from the base race for 1-head races where the mesh family matches.
4. Every fitting slot. race_link edits mod items too: a mod race with a vanilla base is added to every `races` list that
   holds the base and to every `races exclude` that holds the base (all items, vanilla and mod). Body groups: people
   (human mesh: all slots), Shek (bone mesh: all; goggles/eyes allowed, horns noted), Hive (no shoes kept; all others),
   skeletons/robots (vanilla 3 flags kept). wardrobe slots_ext human_mesh_rx extended to the Shek and Hive meshes for
   eyes/neck. Report per race: allowed per slot vs its base (must be equal +- own exclusions). Monsters: Fishman, Alpha
   Fishman, Mist ×4, Lizard Bird, Thrashers get `no hats`/`no shirts`/`no shoes` and are added to `races exclude` of open
   body/legs/belt/eyes/neck items; playtest 25.11: some monster races have their own culture gear: a monster keeps every item made for it (its race
   in `races`) or worn by its own characters; only generic people's gear is excluded; RACE no-flags only for slots with no
   own item; own CHARACTER clothing never cleared. Rules in
   rules/streams/fix.json race_slots with `_why` per group.
5. Cannibal tribes. Diplo stream reads the late RW factions too. Seed: tribes of one horde (Grand Wizard: Bone Eater,
   Blood Reaver, Rotten Foot, Lost Ear, Flesh Raiders; Meat Lord: Broken Finger, Skull Drinker, Tooth Crusher, Rotmeat, Leg
   Biter) +10..+30 to their warlord and each other, rivals between hordes -60, independents (Dune Eater, Tongue Feasters,
   Blind Eyed Kin) -30 to all, Remnants -50; Canhead bloc vs RW tribes -40 (rival bloc, not -100). Dynamics through the
   Conductor model (tribes added to the model factions): a raid between tribes lowers the pair; a horde takeover (RW world
   state "<chief> Okay" lost while the warlord lives) moves the taken tribe to the horde's side (pair +30); warlord dead ->
   his tribes drift apart (-20 a week to -60). One owner: the Conductor writes changes only, the data seed sets the start.
   Log line `tribes: <a>-<b> <old>-><new> why=<raid|takeover|warlord dead>`.

## Acceptance
- verify_all green; children and race_slots checks fail on planted violations; race report shows mod = base per slot.
- New game (save via kmod.py): no Young Shek; Shek/Hive mod races wear goggles and scarves; no Fishman/Mist in hats;
  debug.log `tribes:` lines after a tribe raid or a chief's death.
