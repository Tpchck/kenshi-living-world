> Historic design note (pre-freeze, v1 frozen 2026-12-05): kept as the record of why; nothing here is a promise. Current status: docs/state.md and docs/final.md.

# Engine and API capabilities the build does not use (front of 29.11)

A catalogue, so that ideas from the gameplay fronts can be checked for buildability. Nothing here is built. Every "use" is a
candidate: it still has to pass the gate of docs/decisions/0011 (described in docs/vanilla/, placed in the gameplay pipeline).
Uses that touch how the player's own squad fights, heals, carries or wears gear are asked alone.

Marks. Proof: PROVEN = a trace in our logs or saves; BOUND = in the KenshiLua docs (workshop 3817000612), never run by us;
DATA = in an FCS schema and counted in the records; UNBOUND = headers only, needs the plugin. Risk: low (read, data), mid
(engine write, hot hook, widget), high (constructor override, pointer write, untraced native address). Effort: S (a day or
less), M (several days), L (new subsystem). A listed callback is not a proof that it fires: KenshiLua skips notifications
raised on worker threads, and overrides there keep the engine value.

Data counts: vanilla plus the third-party layer of the load order folded with tools/kmod.py (145 492 records; KMM_* streams
not applied; records flagged REMOVED kept). A zero means no record fills the key, not that the engine reads it.

## (a) KenshiLua

In use: 15 event names in build/*/scripts, of a documented 721 notification and 212 override callbacks. No module creates a widget.

| id | capability | binding | proof | risk | uses | effort |
|---|---|---|---|---|---|---|
| A1 | World clock and reset edge | `GameWorld::dailyUpdates`, `resetGame`, `initialiseNewGameWorld` | BOUND | low | per-day upkeep on game days instead of own timers; drop every cached handle at the exact moment of a reload (the T-017 crash class); one-time new-game seeding | S |
| A2 | Capture, cage and carry edges | `Character::setPrisonMode(on, cage)`, `changeSlaveOwner`, `setChainedMode`, `pickupObject/getPickedUp/getDropped`, `UseableStuff::occupantHandleChangedEvent` | BOUND; `setChainedMode` registers. docs/engine still say cage state has no callback; the current docs list `setPrisonMode` | mid | prisoner ledger (who holds whom) for ransom, rescue and hand-in; a squad carrying off its wounded or a wanted man is seen; bounty delivery detected | M |
| A3 | Maiming and aid edges | `MedicalSystem::knockout`, `amputate`, `applyFirstAid`, `applyDoctoring` | BOUND (docs/engine list the last two as plugin-only; the current docs list them) | mid, may run on workers | a rival remembers who took its limb (robot limb, grudge); relation credit for aid to a faction | M |
| A4 | Squad life and mission end | `Faction::createNewEmptyActivePlatoon/destroyPlatoon`, `Platoon::declareDead/undeclareDead/taskIsComplete/_NV_notifyMissionEnded`, `ActivePlatoon::_NV_removeObject/setSquadLeader` | BOUND (`destroyPlatoon` registered); off-screen firing unknown | mid | settles T-018 "native lost" (destroyed or renumbered); an arrival signal for squads we send (missing proof, npc-control.md 4); a leader change told apart from a death | S to M |
| A5 | Campaign outcome | `CampaignInstance::changePhase/_NV_victoryEvent/_NV_lossEvent/_NV_addToCampaign`, `FactionWarMgr::triggerCampaign/endCampaign` | BOUND | low | first trace of any campaign, vanilla ones included; the winner and loser of a raid feed prices, news, gang weakness | S |
| A6 | Player base events | `Building::_NV_notifyConstructionComplete/_NV_setFaction/_NV_setBroken/_NV_hitByMeleeAttack`, `PreviewBuilding::_NV_placeFinalPreviewBuilding`, `Research::completeResearch` | BOUND | low | neighbours react to walls or a tavern; damage counted after a raid; factions that care hear of a research | M |
| A7 | Theft, fence and looting | `Item::_NV_notifyTheftFrom`, `Character::_NV_ImStealingDoYouNotice/_NV_smugglingTradeCheck`; overrides `getFencingSuccessChance`, `Platoon::iBuyStolenGoods/iBuyIllegalGoods`, `_NV_isItOkForMeToLoot` | BOUND | mid | a victim faction that follows a taken item; fences that open with trust; NPC looting allowed or refused by faction (ADR 0013) | M |
| A8 | Free script condition on any line | override `Dialogue::_checkCondition` | registration PROVEN (Diplo) | mid, hot: answer from a table | vanilla lines gated by a runtime fact about this speaker and target (grudge, price on a head); the unused DC_CAN_AFFORD_BOUNTY is a free code | M |
| A9 | Vanilla dialogue events: hear and fire | hear: override `Dialogue::sendEvent` returning nil, `Dialogue::_doActions`; fire: `Character:sendDialogEvent` (Nemesis calls it, no trace), `sendEventOverride`, `runCustomDialog`, `makeAnnouncement` | BOUND | mid | EV_I_DEFEATED_SQUAD, EV_SQUAD_BROKEN, EV_BETRAYAL as engine reports of who beat whom; war and bounty effects heard as they happen; a rival opens a vanilla talk with working effects (bounty, arrest, attack, hire) | S hear, M fire |
| A10 | World-state script bridge | LUA_SCRIPT (item type 322) referenced as `run lua script` by a WORLD_EVENT_STATE; mode 0 became true, 1 also on load, 2 became false | BOUND. The dialogue twin is in use with records our generator writes (tools/streams/diplo.py), so no FCS Extended is needed | low | edge events "unique leader died or was jailed", "player became ally or enemy" with no polling. Checked only unpaused; "town okay" is not evaluated by 1.0.65 | S |
| A11 | Interface: messages, own windows, vanilla panels | `showPlayerAMessage_withLog`, `ManagementScreen:addMessage`; `MyGUI.createWindow/createListBox/createTabControl/loadLayout`, `lib/mygui`; `DatapanelGUI`, `FactionsScreen::updateInfo`, `MapScreen` markers, `CharacterStatsWindow::addStat` | `addMessage` PROVEN; widgets and panel hooks BOUND (the library ships its own windows) | low for messages; mid for widgets (reload lifetime) | consequences in the vanilla log; wanted board with live bounties; rivals ledger; faction state on the factions screen or map marker. Shows state only, so it follows mechanics (ADR 0008) | S to L |
| A12 | Right-click verbs | `ContextMenu::showContextMenu`, `ContextMenuGUI::show`, `PlayerInterface::newPlayerTaskSelectedCharacters` | BOUND in Lua; the plugin already adds salvage entries (click effect not traced) | mid; adds a player order: asked alone | "demand toll", "turn in", "question" on a downed or caged rival without a dialogue tree | M |
| A13 | Value, stat and choice overrides | `InventoryItemBase::getValueSingle`, `Faction::chooseARace`, `Faction::getBuildingReplacement`, `UseableStuff::_NV_getCostToUse`, `CharStats::getStat/chooseAttack` | BOUND | mid; the two CharStats ones high (hot, workers, combat feel) | trophy goods worth more to some buyers; an occupying faction changes races and buildings of its new town; bed and training fees by who holds the building | M |

## (b) FCS records and fields with zero or few users

| id | key | users | probable effect (schema comment) | proof and risk | uses | effort |
|---|---|---|---|---|---|---|
| B1 | CHARACTER `imprisonment triggers` and `death triggers`; FACTION_CAMPAIGN `victory trigger`, `loss trigger`, `specific target NPC`, `special leader`, `lock/unlock campaign` | 0 and 1 of 2211; of 416 campaigns: 44, 163, 3, 53, 0 (7 lines each lock or unlock) | campaign when this character is jailed or killed; campaigns chain and hunt a named NPC | DATA; no campaign has been traced here; whether NPC-only targets work is unconfirmed; mid | rescue party for a jailed boss; avengers for a dead leader; a hunt for one named man; a feud closed by a dialogue line. Larger base raids and heirs stay refused | S |
| B2 | UNIQUE_SQUAD_TEMPLATE, FACTION `special squads` (`persistent`, `replacement time`), `missions` -> DIPLOMATIC_ASSAULTS, FACTION `assaults` | 2 templates; `special squads` 5 factions; 6 mission sets; `assaults` 1 | the engine keeps N copies of a named squad, restores them after hours, sends them on timed visits with dialogue | DATA; engine class `FactionUniqueSquadManager`; behaviour on a live save unknown; mid | collectors, inquisitors, press gangs that exist as engine squads instead of our registry (check the refused "heir" row for anything that replaces a dead boss) | M |
| B3 | Habit levers: FACTION `AI Goals` and `AI fallback`; AI_PACKAGE `Leads to`, `contract end dialog delivery`; DAY_SCHEDULE / CHARACTER `schedule`; AI_SCHEDULE | 2 and 2 of 364; 4 and 2 of 499; 3 records and 0 users; 0 records. RACE `AI Goals` 361, CHARACTER 146; 26 of 182 AI_TASK records sit in no package | goals a whole faction weighs; what to do when nothing else is possible; next package after success; hourly routine | DATA; a wrong task idles a squad; schedule keys may be dead code; low to mid. Proven alternative for routine: package hour windows | one record gives a faction a habit (rescue, loot the dead, arrest, run); errand chains: travel, loot, go home, with no runtime | S to M |
| B4 | CHARACTER `announcement dialogue`, `death items` | 4 and 121 of 2211 | the NPC speaks on his own; items appear in the inventory on death | DATA, low | criers and wanted callers; proof-of-kill tokens that a bounty or a rival can ask for | S |
| B5 | Dialogue events and hooks: EV_I_SEE_PLAYER_NICE_BUILDING, EV_SQUAD_BROKEN, EV_CROWD_TRIGGERED, EV_BAR_TALK, EV_ENTER_BIOME, EV_I_SEE_ILLEGAL_PLAYER_BUILDING; line `crowd trigger`, `interrupt` | dialogues in packages: 0, 2, 1, 1, 2, 4; lines: 158, 273 | NPC speech and effects on these events | DATA; whether the zero event ever fires is unknown; low | beaten remnants that beg or swear revenge; crowds at an execution; visitors who covet or condemn the base | S to M |
| B6 | Rare dialogue effects and conditions: DA_FREE_TARGET_SLAVE 2, DA_MATES_KILL_ME 3, DA_PLAYER_SELL_PRISONERS 3, DA_ATTACK_TOWN 4, DA_OPEN_NEAREST_GATE 6, DA_ENSLAVE_TARGETS_CARRIED_PERSON 6, DA_GIVE_TARGET_MY_SLAVES 7, DA_MERGE_WITH_SIMILAR_SQUADS 0; DC_I_SHOULD_SCREW_THIS_GUY_OVER 2, DC_FACTION_VARIABLE 11, DC_TOWN_WALLS_LOCKED_UP 12, DC_I_SHOULD_HELP_THIS_GUY 17 | of 37 181 action records | the effect or test named; the engine runs it when the line is spoken | DATA; unused ones untested; the two memory conditions need memory tags (native `remember_lt`, untraced); mid | a failed lieutenant killed by his own men; a bribed guard opens a gate; captors who hand over or enslave a carried man; broken bands that merge; betrayal or help by what was done before | M |
| B7 | ROAD `spawns`, BUILDING `spawns` and `bird attractor`, MAP_FEATURES `bird attractor` | 3, 7, 15, 4 | squads tied to a road or a building; birds drawn to a place | DATA; meaning of ROAD spawns untested; mid | toll gangs and patrols that belong to roads; carrion over slaughter sites | S |
| B8 | ITEMS_CULTURE `happy buildings`, `illegal buildings`, `illegal goods` | 1, 4, 9 of 29 | per-culture reaction to buildings and goods | DATA, vanilla lever; low | a theocracy that objects to a still or a flaying table at your base; contraband that differs by region | S |
| B9 | KenshiExtensionPlugin fields (installed; its own fcs.def, workshop 3638161797): `race groups include/exclude`, `combat techniques` on character, race or faction with `is special`, `idle stances`, `ex player faction`, `backpack inventory`, `furnace ingredients`, `stats mod`, `race damage mod` | 0 records for each | what the key says; the effect comes from that plugin | DATA, never run here; mid: our generator validates against the game schema and must learn the keys | signature moves for a faction or a named rival; a faction recognisable by stance; weapon makers that differ in penetration and bleed; dismissed squad members join a chosen faction. Combat items: asked alone | S to M |
| B10 | Probably dead keys: BIOME_GROUP `faction gen`, SQUAD_TEMPLATE `generation info` (FACTION_TEMPLATE, 4 records) | 0 | generated factions | DATA, no key string found in the exe for the first | do not build on them | - |

## (c) Plugins

KMM_Native today: world-state override, faction platoon counts, long-term memory read and write, KO hold, snapshot reader,
clock, salvage menu, tooltip compaction, crash and hang catchers. News against docs/engine/lua-and-native.md ("fires [?]"):
the override is applied to the engine's own queries: `PROBE veterans_gate ok gates=57 own=57 open=0 hits=5 unmapped=0`
(logs/probe.log; `hits` counts overrides applied inside the isTrue hook), and `ws bridge ok` is in logs/debug.log.

Installed RE_Kenshi plugins with gameplay reach, seen in the RE_Kenshi log: HarvestOrgans, KillCounter, PersistentPrisoners,
KenshiExtensionPlugin, Sparring, WorkForCats, RentHouse, Vital-Sense, Hidden-Faction-Relations. They are third-party: used,
not changed. Native rule: hooks by mangled export are the route that has run here; a fixed header address without an in-game
trace is not trusted.

| id | capability | headers or source | proof and risk | uses | effort |
|---|---|---|---|---|---|
| C1 | Plugin events into Lua | KenshiLua.h: `DispatchEvent`, native functions and modules, object marshalling (unused: our module is registered by hand) | BOUND; mid | one channel for whatever a hook sees: queue on the hot thread, dispatch on the Lua thread | M |
| C2 | Who dropped whom, crossbow shots included | hooks `Character::hitByMeleeAttack`, `Character::iShotYou`, `MedicalSystem::knockout` | UNBOUND for us; KillCounter hooks these and its hooks install (log). It stores `kills`, `kos`, `limbs` in each character's save record (its source): not yet looked up in a save with tools/kmod.py. Mid, hot | knockout credit for Deeds, Nemesis and bounties without polling; ranged hits, unseen by the runtime today; a passive after-session sign of which NPCs fight. Last-hit credit is a guess; consequences of a finishing blow stay refused | S to check saves, M hook |
| C3 | Why persistent and unloaded squads vanish or stand still | `Platoon::reCheckPersistenceOnUnload`, `setPersistentSquad`, destructor, `loadStateData`, `periodicUpdate_unloaded`; `FactionWarMgr::getMyUnloadedAI` (bound) | UNBOUND hooks; PersistentPrisoners hooks the first four (log). Read-only trace mid; forcing persistence high | closes the "survival is mixed" and "arrival never seen" gaps under robbers, hunters and rivals that stay in the world. Resolving off-screen fights ourselves would be an own world model (course point 2) | M |
| C4 | Perception, recognition, target choice | `SensoryData::canSee/canISeeThisGuy/getVisionRange/noticeThisPerson/notifyCriminalThreat` (mostly BOUND); `assessCrimes`, `chooseAttackTarget` (no callback, hooks only) | never run; reads mid, hooks high (AI threads) | a guard who knows a wanted face; alarm on one named NPC; measured sight distance (open item of the game map). Target choice by hook only after data levers fail | S read, L hooks |
| C5 | Money, occupation, slave state, town alarm | `Platoon::takeMoney/takeMoneyByForce/declareOccupiedTown`, `Faction::_spawnASquad(list, mult)`, `stateBroadcast:get/setSlaveState`, `notifyDisguiseBlown`, `TownBase::setAlarmState/setDead`, `ZoneManager::findShop` | BOUND, never traced (`setAlarmState` is called by Siege, no success line in the logs); reads low, writes mid; `setDead` and spawn internals high | toll and robbery that move real money between NPC squads; a squad that holds a taken outpost; slavers that choose by state; lockdown after a murder; porters and robbers walking to a real shop | S to M |
| C6 | Per-faction counters | `RelationData.stateVariables`, read by DC_FACTION_VARIABLE | UNBOUND; no writer identified; high until the layout is checked | grudge, debt or favour counters kept by the engine and readable by vanilla dialogue | M |

Not to be built on: forced zone activation (`ZoneManager::activateZoneMap`), constructor overrides, writing unloaded platoon
flags by offset, `addSmell`.

## (d) Our own architecture

| id | capability | what exists | proof and risk | uses | effort |
|---|---|---|---|---|---|
| D1 | Runtime fact -> reserved world state -> any data | records in the data answered by `ws_set`. Users today: bridge `weak` (gang marked weak), 57 veteran bar gates, the conductor's town-variant link | PROVEN applied (see (c)); low. Limits: own `KMM_*` sids only; memory only, re-applied after load; queries built before the hook would count as `unmapped`; the effect waits for the engine to ask again. The same data side accepts vanilla `NPC is imprisoned` for unique leaders | the widest unused lever: gate homeless spawns, bar squads, residents, town variants, campaigns, dialogue and barks by anything read from the engine: gang at war or without its town, wanted man in the area, many prisoners in a town, robbed road, dead beast pack. Feed it from vanilla state, not from the conductor's own numbers | S per state |
| D2 | One bus for engine edges | the conductor has `emit` / `subscribe`; modules register their own callbacks and poll the Gov snapshot | internal; low | register A1 to A9 once, with load gate, world epoch and handle rules in one place; modules subscribe | M |
| D3 | First-call proving harness | `KMM_Gov.probe_call` lock files, health registry, KMM_Probe lines | in use; low | prove many BOUND callbacks in one session with handlers that only count and log: no behaviour change, so nothing unconfirmed is stacked | S |
| D4 | Save slots for ledgers | `GameData.sdata` parts, `S.ext.*` | small keys PROVEN (told list read back, cut at 4095 bytes); restore of the large model state not confirmed; mid | prisoner and who-beat-whom ledgers (A2, C2) keyed by instance id | S |
| D5 | Generator reach | the stream builder writes new records, LUA_SCRIPT included | packages, states and dialogue in game; low | B1 to B5, B7, B8 are pure data streams with no runtime and no plugin; A10 needs one reference more than we already generate | S to M |

## Top 10 by gameplay value per risk

| rank | item | why |
|---|---|---|
| 1 | D1 reserved world states | applied by the engine in our own log, no engine writes, reaches spawns, bars, towns, dialogue and campaigns |
| 2 | D3 with count-only A4, A5, A1, A2 | near zero risk; turns "bound" into "proven" and answers the arrival, campaign, reload and capture questions other ideas wait on |
| 3 | B1 death and imprisonment campaign triggers | pure data, engine-run revenge and rescue; its sign is also the first campaign trace |
| 4 | A10 world-state script bridge | edge events for unique NPCs and alliances; half of the chain is already in use |
| 5 | B3 + B4 faction habits, callers, tokens | one record changes how a faction behaves; no runtime |
| 6 | A2 capture, cage and carry edges | base of the criminal world (ADR 0013): prisoners, hand-ins, rescues become visible |
| 7 | A9 vanilla dialogue events | defeat and betrayal reported by the engine; rivals act through vanilla effects |
| 8 | B6 + B5 thin dialogue effects, conditions, events | behaviour the engine already executes; data only |
| 9 | C3 squad persistence trace | removes the unknown under every long-lived NPC squad |
| 10 | C2 knockout credit with ranged hits | closes "who dropped whom" under Nemesis, Deeds and bounties; costs a hot hook |

Interface work (A11) ranks below: it shows state and changes no behaviour.

## Limits of this catalogue
- Callbacks and bindings come from the workshop docs; apart from the marked ones none has been seen to fire here.
- Field use counts a filled key or a non-empty reference list. Event use in B5 counts only DIALOGUE_PACKAGE `dialogs` references.
- Claims about third-party plugins come from their log lines, schema and shipped source, not from disassembly.
