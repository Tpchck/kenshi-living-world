# Final: Kenshi 2026

The one target and the one backlog (playtest word 04.12: "one supervisor leads the whole development by a written,
concrete final: colour in the sketch, invent nothing"; "no reinventing the wheel, we make Kenshi 2026"). Work outside
this file is not done. Plans in docs/ideas/ (synthesis, roadmap, exit-audit) are reference only.

## The finished game
Vanilla Kenshi with ~670 mods merged into one world, boiling with life from the first day (ADR 0018): every faction,
gang, daemon pack, Necron tomb, hive and horde of the merged mods lives and acts at once; no acts, no quiet start, no
return to calm; the world can end in any state while people keep being born. The player is one squad among many and
becomes a criminal to someone on every growth path. The best of what exists does the work: vanilla mechanics, the
merged mods' own records, the Meitou engine, our features only where neither has anything, each loop with one owner and a
result the player can see in the world.

## Vision (playtest 04.12)
"Take Kenshi's original inspirations: Mad Max, the aesthetic of Japanese westerns, cyberpunk, Edgerunners, grimdark
futurism, deserts, jungles, beasts, weather, decay, and so on, and deepen them, develop them." Every touch and every
system is read against these roots: does it make the world more of a road-warrior wasteland, a samurai western, a
decaying high-tech ruin, a land of beasts and weather. The merged mods are chosen and placed by the same measure.
"Let them interweave with each other, lie down together and live in harmony": the roots are not separate zones or
themes; a samurai town trades with a cyber ruin, a raider column crosses a beast land in a storm, one place carries
several roots at once.
"More emotion in the game, more harshness, more absurdity, cruelty, black humour, mockery, humiliation... GRIMDARK!"
(playtest 04.12): the cruel, absurd and darkly funny content the merged mods already carry is turned up, not toned down.
"Gather all the mods, all the stories into one, you understand? I allowed you to do anything with the mods. Vector and
goal: turn everything into one world, into total madness like King's Dark Tower" (playtest 04.12). The ~670 mods are not
neighbours on one map but one world where their stories bleed into each other: worlds that leaked in, things that
"came from nowhere", every faction tied to others by its own data. Third-party records may be edited for it (backup).
"But the main thing: everything is connected" (playtest 04.12): no mod, faction or place stands alone.
"No fixed scenario: the essence of the game is a sandbox"; adaptation and survival; "the world alive for the player by
observation and immersion, and mechanics that force the player to survive, look for better gear, earn"; "add nothing
new" (playtest 04.12). The measure for the items already in the sketch: the pressure comes from the world (land, beasts,
people, scarcity, rivals) and is read by watching it; no new piece is added for it, and nothing is charged from the
player's squad by itself (decisions/README.md, refused).

## The arc of a run (playtest word 04.12)
"The player appears with three men. The start looks fairly easy even in the Vale of Stobe: they loot, nice gear, much
food, medicine and repair kits, plus loot to sell from fights with animals and NPCs. After a couple of days the first
impression breaks: the world slowly wakes up with madness, absurdity, cruelty and drive: Waaaghs, raids, invasions,
attacks, wars, hunts. The world speeds up little by little. Be aware of sensible mechanics: if NPCs clear all the ruins
with expeditions, nothing is left for the player, as the game itself has no respawns. That is fine."
1. Days 0-2: easy pickings (already so in game, playtest 04.12). Beasts and weak NPCs near the start carry food, medicine, repair kits and sellable goods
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
An item is done when a headless run on the shipped config shows it and the save or the engine's own log holds the fact. What was confirmed
on the original engine counts as unproven here (decision 0019). The numbers behind a status are in docs/state.md.

## Sketch
Status: seen = acted in a Meitou run on the shipped config; short = acted only on short test cadences; part = some of its chain seen;
built = installed, its effect not seen; open = not built for Meitou.

### A. Open world from day one (ADR 0018)
| # | piece | owner | strokes left | status |
|---|---|---|---|---|
| A1 | No world acts, no calendar | nobody keeps one | none | done (nothing to run) |
| A2 | People on the roads from the first days, wars soon after | director | a campaign of ours on the shipped cadence | part (patrols, caravans, scouts seen; campaigns short) |
| A3 | A power falls and rises only by the state of the world | fates | a fallen boss in a run | built |
| A4 | Start-only content lives in the world | stream start_content (Progenitor and Praetorian Guard residents of The Eternal Laboratory, Red Remnants of Black Scratch) | the squads read in a save | built |
| A5 | Easy pickings near the start | the data as it is (playtest 04.12) | none | built |
| A6 | Finite world: ruins, relics, uniques and recruits are not refilled by us | rivals take them, nobody puts them back | a relic carried home | part (expeditions go and come back) |

### B. What the player meets
| # | piece | owner | strokes left | status |
|---|---|---|---|---|
| B1 | A rival who remembers | nemesis | the full circle of fight, return, fight; six rivals of one kind out of one fight | short |
| B2 | Squads that are really there | the engine's off-screen travel; director fills the roads | none | seen |
| B3 | Flight and shelter | survival, by the faction's own ratio | none | seen |
| B4 | Hunters of the weak | hunters | most prey finds no band | seen |
| B5 | Towns fall | siege, with the town's own version in the data | none | seen (`ApplyTownVersion 1` on shipped `five36`, `SpawnPlatoon veterans` in Admag) |
| B6 | Gangs live off small towns | racket | a payment out of real purses | part (rounds, refusals, raids asked) |
| B7 | Prices follow the town's store | economy | a trade, a price change, a shortage | built |
| B8 | Talk of what happened | rumors | none | seen (`Say 15` on shipped `five36`, `80` in `ten36`) |
| B9 | Pacts, tribute, debts; amputation as an order | diplomacy; Execution | truce blocking a campaign mid-march | seen (treaties, `truce pact` paid `1500` cats d1–15, `Disarm`, `Execute`, `Left Leg`, `Harvest Organs`) |
| B10 | Ammo where its gun is sold (playtest 04.12) | stream economy, ammo_supply | a shop read in a save | built |
| B11 | Town life | stream town, CitizensRedux, Social Lives, Lively Bars, the engine's own town work | residents' routine read in a run | built |

### C. One owner per loop
The table is in docs/architecture.md. Open here: repeats between the third-party mods and the engine (state.md, Next).

### D. Existing content first
| # | piece | by | status |
|---|---|---|---|
| D1 | Town capture | 75 towns link a clone of the best mod variant (rebirth, Kaizo, Holy Villages and others); Reactive World governs its own; 150 towns have no variant, none is invented | built; used by B5 |
| D2 | After a leader falls | the mods' own successor squads behind "KMM fall <leader>" states, opened by fates | built |

### F. Hand-placed touches (playtest word 04.12)
"Many jokes and detailed easter eggs can stay. The Anti-Slavers can be given relics, pointedly and in detail; Tinfist,
the only one among all the factions, gets some beautifully, harmoniously chosen set of relics, maybe even power armour.
And strengthen and work through many places of the game deliberately, point by point."
Only existing items, characters and places; each pick cites its data and passes one lore check per batch. All of it is data.
| # | touch | source | status |
|---|---|---|---|
| F1 | Tinfist: one harmonious relic set, the only such leader | salvaged black Imperial plate: Alarus Terminator Armor and Leg Armor (Black), Twin Power Fists; wardrobe named_picks | seen (`tinfist_spring.png` clean Skeleton render on Meitou) |
| F2 | Anti-Slavers: relics given pointedly | Bo: Talon Armor MkIV; Jaegar: Samidare Tachi | built |
| F3 | Named characters along the arc | wardrobe named_picks: Elder in Ruined Samurai Armour, General Jang in Hydraulic Knights armour, General Hat-12 in his Police Armor, Mad Cat-Lon in his Samurai Armour, the Black Butcher in Improved Blackened Chainmail (Crone skirt pick removed: missing mesh in source mod) | built |
| F4 | Jokes and easter eggs kept | no stream strips Tinfist's inventory | built |
| F5 | Grimdark volume: cruelty, humiliation, black humour, absurdity | stream grimdark: victory taunts and looting barks, slavers and cannibals who take local prisoners, the mods' own taunts on their own people | built |
| F6 | One world from all stories | docs/ideas/one-world.md; ronin clans in the relation matrix, Second Empire and Skeleton Legion mirror Final Enforcers | built |

### G. Hazard lands (playtest word 04.12: "unprepared, you get it in full; only random passers-by die; the main population of those lands is adapted")
| # | piece | source | status |
|---|---|---|---|
| G1 | Natives adapted to their land's weather, passers left as they are | stream wardrobe `hazard_lands` (tools/streams/_hazard.py, docs/ideas/hazard-lands.md) | built; deaths by weather not counted on Meitou |

### E. Stable version
10-day run with reload (`five36` -> `ten36`), 650-mod trim, `KMM_TexFix v2`, wardrobe cleanup, hardware presets (`rules/gfx_presets/`), live verification (`v21_hub_check`, `v21_regions_v5`, `v21_bench_v5`, `v21_tinfist_work`, `v21_tails_sim`), changelog, and local tag `v2.0` (publication waits on owner's word).

## Not in the final
New features beyond the twelve, new idea, plan or audit documents, new audit scripts, routine ADRs. Start content with no existing path
(Queen Darkfinger and the cannibal exiles, Marco and Forvel, test squads, empty Metro shells): listed in docs/ideas/start-content.md, not
designed. The player's game settings are never touched. A feature that shows no result after one fix of its cause goes (decision 0019).

## Order
The order of work is the "Next" list of docs/state.md, one item per session.
