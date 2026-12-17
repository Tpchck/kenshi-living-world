# Final: Kenshi 2026

The one target and the one backlog (playtest word 04.12: "one supervisor leads the whole development by a written,
concrete final: colour in the sketch, invent nothing"; "no reinventing the wheel, we make Kenshi 2026"). Work outside
this file is not done. Plans in docs/ideas/ (synthesis, roadmap, exit-audit) are reference only.

## The finished game
Vanilla Kenshi with ~670 mods merged into one world, boiling with life from the first day (ADR 0018): every faction,
gang, daemon pack, Necron tomb, hive and horde of the merged mods lives and acts at once; no acts, no quiet start, no
return to calm; the world can end in any state while people keep being born. The player is one squad among many and
becomes a criminal to someone on every growth path. The best of what exists does the work: vanilla mechanics, the
merged mods' own records, our modules only where nothing exists, each loop with one owner and a result the player can
see in the world.

## Vision (owner 04.12)
"Take Kenshi's original inspirations: Mad Max, the aesthetic of Japanese westerns, cyberpunk, Edgerunners, grimdark
futurism, deserts, jungles, beasts, weather, decay, and so on, and deepen them, develop them." Every touch and every
system is read against these roots: does it make the world more of a road-warrior wasteland, a samurai western, a
decaying high-tech ruin, a land of beasts and weather. The merged mods are chosen and placed by the same measure.
"Let them interweave with each other, lie down together and live in harmony": the roots are not separate zones or
themes; a samurai town trades with a cyber ruin, a raider column crosses a beast land in a storm, one place carries
several roots at once.
"More emotion in the game, more harshness, more absurdity, cruelty, black humour, mockery, humiliation... GRIMDARK!"
(owner 04.12): the cruel, absurd and darkly funny content the merged mods already carry is turned up, not toned down.
"Gather all the mods, all the stories into one, you understand? I allowed you to do anything with the mods. Vector and
goal: turn everything into one world, into total madness like King's Dark Tower" (owner 04.12). The ~670 mods are not
neighbours on one map but one world where their stories bleed into each other: worlds that leaked in, things that
"came from nowhere", every faction tied to others by its own data. Third-party records may be edited for it (backup).
"But the main thing: everything is connected" (owner 04.12): no mod, faction or place stands alone.
"No fixed scenario: the essence of the game is a sandbox"; adaptation and survival; "the world alive for the player by
observation and immersion, and mechanics that force the player to survive, look for better gear, earn"; "add nothing
new" (owner 04.12). The measure for the items already in the sketch: the pressure comes from the world (land, beasts,
people, scarcity, rivals) and is read by watching it; no new piece is added for it, and nothing is charged from the
player's squad by itself (decisions/README.md, refused).

## The arc of a run (playtest word 04.12)
"The player appears with three men. The start looks fairly easy even in the Vale of Stobe: they loot, nice gear, much
food, medicine and repair kits, plus loot to sell from fights with animals and NPCs. After a couple of days the first
impression breaks: the world slowly wakes up with madness, absurdity, cruelty and drive: Waaaghs, raids, invasions,
attacks, wars, hunts. The world speeds up little by little. Be aware of sensible mechanics: if NPCs clear all the ruins
with expeditions, nothing is left for the player, as the game itself has no respawns. That is fine."
1. Days 0-2: easy pickings (already so in game, owner 04.12). Beasts and weak NPCs near the start carry food, medicine, repair kits and sellable goods
   (their own inventory data); the world's actors already exist but have not struck.
2. From about day 2: the world wakes. Every actor acts; nothing waits for an act or a calendar after that.
3. Speed-up by consequence, one way: a raid begets revenge, a fallen chief a succession fight, a famine refugees and
   bandits. No ramp model, no return to calm.
4. Finite world: what is taken is gone. Ruins, relics, uniques and recruits that NPCs take are not respawned for the
   player; the player competes for them. Only people are born again (regenerating residents, spawns).

Owner 04.12: "the project needs one wide designer's eye that leads the player through the whole project, engagingly".
One lead designer owns this arc from the first hour to the open end: every item of the sketch is placed on the player's
path (where and when it is met, what it changes), and an item with no place on the path waits.

## Done
An item is done when it is in the installed build and its module's daily counter line shows it fired in the owner's
session without an error. One counter line per module per game day (acts, visible acts, failures) replaces new per-item
signs; the signs already written stay readable.

## Sketch
Status: done = confirmed in game; built = installed, unseen; work = being written; open = not started.

### A. Open world from day one (ADR 0018)
| # | piece | source | strokes left | status |
|---|---|---|---|---|
| A1 | No world acts | delete STORY (Conductor Runtime, params.story) | none | installed 04.12 |
| A2 | The world wakes at about day 2 | first event day 2, horde days 2-6, turf day 2; Traces first-hour gates kept | none | done 05.12 |
| A3 | Fallen powers return only by state | GangFate/Fates revival and succession end by world state | none | done 17.12 (harness run: Fates deaths and rises day 2, rise 4, defect 1) |
| A4 | Start-only content in the world | the mods' own records; most already live (docs/ideas/start-content.md) | Progenitor + Praetorian Guard residents of The Eternal Laboratory, Red Remnants residents of Black Scratch (stream start_content); Doctor, Talos and others: no path | installed 04.12 |
| A5 | Easy pickings near the start | as it is now (owner 04.12: the start already feels this way) | none | done |
| A7 | The waking world after day 2 | conductor tick 2 d, event every 4+-2 d, act 0.3, campaign block; chaos threshold 1.5/cd 40; siege 0.6; base raids 20 d; Warband and Stompin' Boyz weight 20; hunts 30 % | none | done 05.12 |
| A6 | Finite world | ruins, model scrap, recruits, uniques not refilled by us (wake research 04.12); RelicRace relic_cd never | shops and food restock stay (trade) | done 06.12 (RelicRace emptied 3 ruins) |

### B. Systems the player meets: finish, do not widen
| # | system | owner | strokes left | status |
|---|---|---|---|---|
| B1 | Named rivals and wanted gangs | Nemesis + Outlaws; one bounty path (Outlaws add_bounty/add_base), no double per deed; recognition by the engine bounty threshold and synergy posters | bounty mods' own raises on the same person unchecked | done 06.12 (Outlaws born, 20 bounties queued, price raise told in a bar) |
| B2 | Squads in the world | Traces site spawn: refugees, garrison, caravans, arrivals, mine crew, relic expedition, fates hero, waylay band start at their own site when it lies in the loaded window | far spawn unproven (engine), far events still near the player | done 06.12 (arrivals, refugees, column, courier) |
| B3 | Flight, shelter, KO window | flight by data ratio only (flee_by_data); Self keeps surrender, avoid, shelter, KO window | none | done 06.12 (flee by data 22, KO hold 4, shelter Shem Residents -> Sukui) |
| B4 | Sieges of towns | Siege | none beyond signs | done 05.12 |
| B5 | One news channel | Rumors: story texts gone; model-only events (goal_milestone, relic_forge_known) muted | gate on acted when Conductor emits after the lever | done 06.12 (bar journal 15, road journal 4) |
| B6 | Player verbs | Diplo seal and duels, Cut/Native menus | none | done (duels), rest built |
| B7 | Town economy | Stock: shortage seen as empty shelves and prices | takes the merges of C1 | built |
| B9 | Ammo where its gun is sold (playtest 04.12: "little ammo, often no scatter shells") | economy.ammo_supply (ammo at least 3x its guns' weight in a list), loot shops carry their crossbows' bolts, gun thinning spares ammo | none | installed 04.12 |
| B8 | Town life | stream town + Live Streets, CitizensRedux, Social Lives, Lively Bars; plugin routine bias | owners by design, not by hash | done (routine bias) |

### C. One owner per loop (merge; code moves, nothing is switched off: ADR 0001 holds)
| # | loop | into | from | status |
|---|---|---|---|---|
| C1 | Shelves, tills, restock, NPC meals, porters | Stock is the only writer of the store (`KMM_Stock.spend`, add, made refresh the level at once); conductor stock_spend, Econ roads and Tempo meals call it; Tempo keeps till and meals as consumers | caravans now clamp at the store cap | installed 04.12 |
| C2 | Running cost | already one owner per currency (T-010): hunger from running = Metabolic Traversal plugin (Tempo hunger_extra 0); Tempo keeps fatigue and slowdown (tempo.md Duplicates) | none | done |
| C3 | Named survivors in bars | bar squads = data (living survivors, traces veteran rows gated by Veterans); a live named hero = Fates alone, Nemesis/Outlaws read it | none (no two writers; veterans.md "C3 merge") | done (ownership by API) |
| C4 | After the boss falls | GangFate owns a gang's fate and starts its succession; the conductor keeps the crisis model behind KC.start_succession and skips its own start for a faction with a GangFate record (KC.fate_owns) | none | installed 04.12 |
| C5 | Elite squads | the module decides, the vanilla special-squad lock executes (done in T-003; elite.md "C5 merge") | none | done |
| C6 | Wild and roads | Herds and Predators by API: one `Predators.beast_pack` for pack-after-prey | in-game proof of the pack path | installed 04.12 (herd hunt seen 17.12, pack path not) |
| C7 | Rackets | Outlaws alone writes the racket, Turf answers who takes (turf.md "C7 merge") | none | done (ownership by API) |
| C8 | Relations | one write path `KC.rel_delta` in Conductor Sync; Bridge help and ripple go through it, no longer booked as a vanilla hit | ripple path unproven in game | done 17.12 (harness run: RELSYNC writes delta 21-69 by day 8) |

### D. Replace by existing content
| # | piece | by | status |
|---|---|---|---|
| D1 | Town capture | existing variants reused as data: 75 towns link our clone of the best mod variant (rebirth, Kaizo, Holy Villages...), Reactive World governs its own towns; 150 towns have no variant (no lever); plugin ws_set takes only our states (conductor.md "D merge") | none without invented variants | done (checked) |
| D2 | Far outcomes that end in a number | 70 twins of the mods' leader-death spawns (28 leaders) gated by own "KMM fall <leader>" states: a far fall in the model opens the mod's own successor squads; the state closes when the death is real (sids 960001-960999 KMM_Elite) | multi-NPC states, Reactive World spawns, non-conductor leaders | done 17.12 (harness run: conductor fall_twins 1 on day 2; the successor spawn not read) |

### F. Hand-placed touches (playtest word 04.12)
"Many jokes and detailed easter eggs can stay. The Anti-Slavers can be given relics, pointedly and in detail; Tinfist,
the only one among all the factions, gets some beautifully, harmoniously chosen set of relics, maybe even power armour.
And strengthen and work through many places of the game deliberately, point by point."
Only existing items, characters and places; each pick cites its data and passes one lore check per batch.
| # | touch | source | strokes left | status |
|---|---|---|---|---|
| F1 | Tinfist: one harmonious relic set, the only such leader | salvaged black Imperial plate: Alarus Terminator Armor and Leg Armor (Black), Twin Power Fists; wardrobe named_picks | how a Skeleton renders in the plate | done 05.12 |
| F2 | Anti-Slavers: relics given pointedly | Bo: Talon Armor MkIV; Jaegar: Samidare Tachi | more named members when found | installed 04.12 |
| F3 | Named characters along the arc | wardrobe named_picks (lore-checked 04.12): Elder in Ruined Samurai Armour, General Jang in Hydraulic Knights armour, General Hat-12 in his Police Armor, Mad Cat-Lon in his Samurai Armour, the Black Butcher in Improved Blackened Chainmail, the Crone in the Death Witch's Skirt (orphan items of A_BossPlus and others get their wearers) | more by the same path when found | installed 04.12 |
| F4 | Jokes and easter eggs kept | no stream strips Tinfist's inventory (checked 04.12) | others one by one in F3 | done (checked) |
| F5 | Grimdark volume: cruelty, humiliation, black humour, absurdity | stream grimdark: victory taunts and looting barks far more often (112 dialogues); slavers grab local prisoners (14 squads), cannibal nests eat prisoners (7 squads), slaver taunts (5) and the Okranite lines (27 Holy Nation characters) of the mods on their own people | how the engine picks between two signal packages | installed 04.12 |
| F6 | One world from all stories (Dark Tower madness) | map docs/ideas/one-world.md (lore-checked); batch 1: ronin clans into the relation matrix (Empire Ronin 98 relations), Second Empire and Skeleton Legion mirror Final Enforcers; most stories already touch by data | factions with no kind or no squad in data stay listed (section 4) | installed 04.12 |

### G. Hazard lands (playtest word 04.12: "unprepared, you get it in full; only random passers-by die; the main population of those lands is adapted")
| # | piece | source | strokes left | status |
|---|---|---|---|---|
| G1 | Natives of hazard lands adapted to their land's weather, passers left as they are | stream wardrobe `hazard_lands` (tools/streams/_hazard.py): a native squad's member without protection gets the land's own piece in an empty or cloth slot, never over armour; a shared template is copied for the land's natives only (sid keys haz:, synergy registry). 5 copies: Rusty Raider, Sergeant, Ranger, Captain in The Black Desert (gas masks), the Brink tax collectors' Samurai (acid hat). Most natives were adapted in the data already (docs/ideas/hazard-lands.md) | 29 member rows with armour in the slot and 11 with no source piece left on purpose (named in the concept); the five hazard towns without protection for sale stay as they are | installed 04.12 |

### E. Final pass (owner's word)
Build, verify, one runtime review, install with the game closed; then the owner plays.

## Not in the final
New runtime modules, new idea, plan or audit documents, new audit scripts, routine ADRs, new per-item signs and probes.
Start content with no existing path (Queen Darkfinger and the cannibal exiles, Marco and Forvel, test squads, empty
Metro shells): listed in docs/ideas/start-content.md, not designed. The owner's game settings are never touched.

## Order
A (running), F (beside it) -> C1, C3, C4 (largest overlaps) -> C5-C8 -> B strokes -> D -> E. At most 3 workers, no two on one file.
