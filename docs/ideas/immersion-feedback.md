> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Front: immersion and feedback (how the player learns that the world lives)

Brainstorm, 29.11 (playtest word: grow in all directions). Nothing here is built. Texts and looks are about 5 % of the
game (ADR 0008), so the order favours showing real NPC and world behaviour over new prose.
Tags: [data] read in the game data or build rules; [doc] stated in repository docs; [guess] not checked.
"Own side": none of the items below changes how the player's squad fights, heals, carries or wears gear unless said.
Gate = docs/decisions/0011 and the gate in CONTRIBUTING.md section 1 (described, placed, not already there, not refused, whose side,
own system, engine last).

## What is there now
- Channels: `Character:say` (the call returned ok in game; bubble on screen unconfirmed), journal
  `ManagementScreen:addMessage` ("addMessage ok" in logs; whether the line is visible on screen is unconfirmed),
  `showPlayerAMessage_withLog` (effect unknown) [doc: engine/items-trade-dialogue-saves.md sections 8, 9].
- Rumors, session of 26.11: `VISIBILITY day=2 events=19 shown=2 ready=3 pct=66.7`, `loot_carried:0/4`, `outlaw_new:1/10`
  [data: logs/rumors.log]. chronicle.log (932 lines): outlaw_new 223, deed 151, loot_carried 120, player_raid 70 [data].
- The rumour text found inside `quick.save` sits in the conductor state table: a save does not prove that a journal line
  reached the screen [data: bytes around the match]. Vanilla dialogue lines run by the engine are the surest channel.
- Already built: Traces squads and wrecked caravans, 900 poster wall, campaign announcements in synergy, bar survivors,
  maimed veterans, rival nicknames, wardrobe identity / coherence / disguise / palette passes [doc].

## Limits of the data levers
- Map markers: `fcs.def` lists no map-mark field on FACTION_CAMPAIGN; `markOnMap` is known only as a code field of the
  campaign [data: fcs.def; doc: engine/squads-ai.md]. Town discovery calls may be irreversible and are unproven. A radar
  of NPC squads is not proposed: it makes the player the centre.
- Sound: AMBIENT_SOUND records name an emitter of the game's sound banks and attach to BUILDING, MAP_FEATURES,
  FOLIAGE_MESH and RACE [data: fcs.def; 30 records in the build streams' view]. No data field found that adds new sound
  or music; the banks are `.bnk` files [guess: not editable without outside tools].
- Loading tips and tutorials: no tip field found in `fcs.def`; no TUTORIAL record in gamedata.base, Newwworld.mod,
  Dialogue.mod or rebirth.mod; `data/gui/tuts` holds images [data]. No data lever known.
- Item text: `description` on items, shown in tooltips [data: fcs.def]. In the build streams' view, without text:
  WEAPON 92 of 448, ITEM 147 of 1375, ARMOUR 5609 of 7396 (counts include variants and records the game drops) [data].
- Look: FACTION `color` (clothing colour scheme), CHARACTER `color` override, FACTION `buildings replacements`
  (76 of 294 FACTION records have one), TOWN `override town` by world state (363 of 936 TOWN records have one). 88 of the
  149 FACTION records not flagged "not real" carry no colour scheme [data, streams' view; whether a scheme would be
  visible on their current items is not checked].
- Campaigns: 113 of 118 KMM_Fix campaigns named "KMM..." have a `dialog announcement` [data].
- Not proposed now: graves, memorials or burnt places placed at run time (no proven call to create or remove buildings);
  banners as new meshes (new art).

## Note on ADR 0008
ADR 0008 allows news and text work only as a bug fix. Items below that only add text are marked "hold (ADR 0008)" until an
ADR changes that; items that show real behaviour or repair a channel that does not reach the player pass.

## Ideas

### 1. Every visible act has one cue from its actor, at that moment
- Player sees: the one who acts says one short line as it happens: a hunter lifting a prize, a robber taking cats, a gang
  arriving to take its cut, a column halting at the wall, a besieger closing in. Cut already does this for harvest.
- Lever: runtime `Character:say`, already used by Cut, Traces, Nemesis, RecruitRace [doc: call ok; bubble unconfirmed].
  One shared helper with a per-actor cooldown and a distance check; each module's act calls it.
- Risk: spam; a line from a dead or unloaded character (resolve by handle first). Own side: no.
- Passive sign: in debug.log one cue line per act kind next to that module's existing act line.
- Gate: pass (shows existing behaviour, adds none). Bubble visibility is the open fact. Effort S. Value 5.

### 2. Fill the thin state barks in vanilla dialogue
- Player sees: passing NPCs react to what is physically true, in the places where the world is still mute: a body on the
  road, a bounty spotted, an escaped slave recognised.
- Already covered (count in the build streams' view, DIALOGUE records referenced by packages per event): neutral squad
  seen 712, animal squad seen 53, my squad won 38, escaped ex-slave 22, body seen (ragdoll) 9, bounty spotted 8. State
  conditions are already used: carrying a live bounty 76 uses, a dead one 63, carrying someone to enslave 10, outnumbered
  129, nearly knocked out 84, robot limbs 181 [data].
- Lever: data. Only the thin events: DIALOGUE lines on EV_I_SEE_RAGDOLL and EV_BOUNTY_SPOTTED with state conditions
  [data: fcs_enums.def; doc: KenshiLua EnumsReference]. The wide event needs no more lines.
- Risk: packages that no squad near the player carries count as covered but are never heard (not checked per package);
  which events fire between NPCs is unverified; low chance and a long repeat limit. Own side: speech only.
- Passive sign: build report counter of added lines; on screen only. No save sign for a monologue [guess].
- Gate: mostly stopped at "already there"; passes only for packages shown to lack the two thin events. Effort M. Value 2.

### 3. The journal picks what concerns the player and folds repeats
- Player sees: a few lines a day about places he has been, factions he has fought or traded with and squads near him, each
  with place and compass side; repeated "hauling plunder" events become one line.
- Lever: runtime: ranking in Rumors before the day cap, folding at the source in Conductor (chronicle.log shows the same
  loot_carried text several times in one game day) [data].
- Risk: a tight filter silences the world; keep one slot for a big far event. Own side: no.
- Passive sign: the VISIBILITY line (`types=` shown over total rises for loot_carried and outlaw_new); repeated texts in
  chronicle.log drop.
- Gate: pass as a bug fix. Does not prove the screen (idea 4). Effort S. Value 4.

### 4. Prove and keep one journal channel
- Player sees: journal lines that really appear in the message tab.
- Lever: runtime. Look in the bindings for a read-back of the message list after `addMessage`; if there is one, log it
  once. If not, send one line a day also through `showPlayerAMessage_withLog`, so a later playtest word can tell the two
  apart [guess].
- Risk: a read-back of an engine list is an untraced call: first-call probe. Own side: no.
- Passive sign: one debug.log read-back line.
- Gate: pass (repair of a channel other items depend on). Effort S. Value 4.

### 5. What became of those you met
- Player sees: days after a fight, one line: the squad you beat reached a town, was robbed on the road, was caged, died,
  or its leader now leads another band. Only squads the player's squad touched.
- Lever: runtime. The rout and fate records ("rout:", "fate:" lines) give the facts [doc: state]; Rumors delivers with
  place and side.
- Risk: telling a fate the engine did not execute; use only outcomes read from the engine. A squad leader change is not a
  death. Own side: no.
- Passive sign: a told id of a fate event in rumors.log next to the matching "fate:" line.
- Gate: pass after the "fate:" lines are seen in a session. Effort S. Value 5.

### 6. Why a faction turned
- Player sees: when a faction crosses into or out of hostility, one line with the last witnessed deed behind it ("seen
  attacking their patrol near X"). The faction window shows numbers, not causes.
- Lever: runtime: relation reads of the Conductor sync; the cause from the Deeds record.
- Risk: a wrong cause when relations move by vanilla events; say nothing without a backed deed. Own side: no.
- Passive sign: a journal line in rumors.log beside the "bridge ripple: ... relation b -> a" line.
- Gate: pass; first check what the vanilla message log already announces on such a change [guess]. Effort S. Value 3.

### 7. Names that carry history
- Player sees: on a marked NPC a name that says what happened (lost an arm, robbed you, escaped). A permanent trace read
  on every hover.
- Lever: runtime `Character:setName` (used by Traces, Outlaws, Nemesis, Fates [doc]; persistence in the save to be checked
  with kmod.py).
- Risk: Fates treats a changed leader name as the end of a hero and Nemesis matches by faction and name: one place that
  does the renaming is needed. Skip unique characters and the player's squad.
- Passive sign: kmod.py shows the new name on the same character in a later save.
- Gate: pass if one naming helper replaces the separate calls (one loop, one owner). Effort S. Value 4.

### 8. A rival is known by sight
- Player sees: a gang leader who beat or robbed someone keeps wielding or wearing the taken piece; the same man comes back
  with it and can be beaten to get it back.
- Lever: runtime: the weapon-in-hand pass (written, unconfirmed) and ADR 0013 stage 4; armour only for factions without a
  strict uniform.
- Risk: moving items is proven for loaded characters only; a second reference to one item corrupts memory. Own side: what
  robbers take from the player's squad belongs to the robbery stage and is asked there.
- Passive sign: kmod.py: the taken item on the persistent squad's leader in a later save.
- Gate: pass inside ADR 0013 stage 4, no separate system. Effort M. Value 4.

### 9. Readable factions: one signature per faction, leaders distinct
- Player sees: at a distance who is coming: factions met near the start share a colour or piece among most members, the
  leader looks different from the rank and file, town guards match the faction that holds the town.
- Lever: data: the wardrobe `identity`, `coherence`, `disguise`, `palette` passes exist; add FACTION `color` where
  missing. First step is a read-only measure with kmod.py: per NPC squad in a save, the share of members wearing the most
  common head or body piece of their faction.
- Risk: less variety against T-009 (weapon monotony); disguise and recognition rules read uniforms. Hives, mercenaries,
  starving bandits and nomads have no uniform and stay mixed.
- Passive sign: that share per faction from saves before and after.
- Gate: pass after the measure names the factions that fail. Effort M. Value 4.

### 10. A town that changed hands looks changed
- Player sees: after a boss falls or a town is taken: guards in other colours, other bar squads and stalls, and where data
  allows other building parts.
- Lever: data: TOWN `override town`, FACTION `buildings replacements`, `default resident`, `bar squads`; the plugin
  world-state override drives our variants (hook installed, effect unconfirmed [doc]).
- Risk: change applies on zone reload; player buildings in a swapped town may be lost [doc: vanilla pipeline section 13];
  some records need a new game.
- Passive sign: town residents and holding faction in a save after the state turns.
- Gate: pass as an audit of existing variants (which differ in nothing visible). Effort M. Value 4.

### 11. Aftermath with living actors
- Player sees: near a recent real fight, not only a wreck and bodies: scavengers walking to it, survivors limping to the
  nearest town, beasts drawn in.
- Lever: data and runtime: `KMM_Traces.request` with a vanilla looting or go-to-town package, persistent from the existing
  pools; wrecked caravans already exist [doc].
- Risk: pool caps; vanilla NPC looting leaves ruin containers [doc, unverified]; a squad made only to be seen would break
  concept rule 2, so scavengers come from a nearby faction base, spawn out of sight and live on. Own side: no.
- Passive sign: a debug.log native spawn line with an event id; the squad found away from the site in a later save.
- Gate: hold until a session shows sent squads arriving (arrival was never seen [doc]). Effort M. Value 4.

### 12. "Worn by" on faction gear
- Player sees: the tooltip of a signature helmet, coat or weapon says which factions wear it, so loot teaches who is who
  and what a disguise would claim.
- Lever: data: one generated sentence appended to `description`, from the CHARACTER records of the build; faction marker
  items first, not every armour record.
- Risk: wrong after a later wardrobe change unless generated at the end of the build. Own side: text only.
- Passive sign: build report counter.
- Gate: hold (ADR 0008, text only). Effort S. Value 3.

### 13. Camps heard and seen before they are reached
- Player sees: gang and nomad camps with fire light and crackle where the layout has none.
- Lever: data: the existing campfire BUILDING with its AMBIENT_SOUND emitter ("Campfire" record in rebirth.mod [data]) in
  nest layouts.
- Risk: layout instance edits are the least safe data edit; saves keep towns. Current coverage not measured [guess].
- Passive sign: kmod.py: the fire building in the camp's town records.
- Gate: hold until a count shows camps without fire. Effort M. Value 2.

### 14. Campaign warnings that name the cause
- Player sees: before every revenge, hunt or follow-up army, an announcement naming who comes and why.
- Lever: data: `dialog announcement`, `display name`, `is hostile`; 5 of 118 KMM campaigns lack an announcement (check
  which are silent on purpose) [data].
- Risk: small. Own side: no.
- Passive sign: build counter 118 of 118, or a listed reason.
- Gate: pass only for the missing ones, as a bug fix. Effort S. Value 2.

### 15. Found maps point at rivals
- Player sees: a gang boss or relic expedition carries a map item that opens a related place, a reason to travel there.
- Lever: data: SQUAD_TEMPLATE `special map items` MAP_ITEM [data: fcs.def; how vanilla hands them out is not read].
- Risk: map items are not described in docs/vanilla/; reveals are permanent.
- Passive sign: kmod.py: the map item in the squad's building or inventory.
- Gate: stops at "described" until researched. Effort M. Value 2.

### 16. The start text states the rules of this world
- Player sees: the new-game description says in a few lines what differs and cannot be guessed (road hunters take the
  wanted alive, the beaten can be cut for organs, faces can be recognised).
- Lever: data: NEW_GAME_STARTOFF `description` (Castaway has one) [data].
- Risk: promising unconfirmed behaviour; only confirmed mechanics may be listed.
- Passive sign: build output.
- Gate: hold (ADR 0008; none of these is confirmed yet). Effort S. Value 2.

## Top 5
1. Idea 1, one cue per module act: makes behaviour already written readable at the moment it happens.
2. Idea 5, what became of those you met: consequences (P3, P4) reach the player from engine facts.
3. Ideas 3 and 4 together, a journal that reaches the screen and concerns the player: repairs the weak channel.
4. Idea 9, readable factions: who is coming is seen without any text; starts with a read-only measure of a save.
5. Idea 10, a town that changed hands looks changed: an audit of town variants already built.

## Order and cheap first reads
- Before building: uniform share from a save (idea 9); bindings search for a message read-back (idea 4); town variants
  that differ in nothing visible (idea 10); which packages lack the thin bark events (idea 2).
- Runtime items (1, 3, 5, 6, 7) wait for the first session on the installed build (no stacking of unconfirmed behaviour).
