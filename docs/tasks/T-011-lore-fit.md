---
id: T-011
status: installed 2026-11-26 12:39 (main 0055824), signs pending (docs/state.md)
block: playtest 25.11 "our lore fitted to the factions, places and characters fixed in the game; what the player sees linked, no chaos"
decision: docs/decisions/0001, 0004, 0005; concept P1-P5
install: after review (a second review of runtime text changes)
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-011. Lore fit: what the player sees matches the vanilla world

## Audit 25.11 (merged view, 671 mods.cfg lines; placed towns 413; chronicle.log 894 events of the current save)
Passes: HN vs UC/Shek/Hives/Skeletons/HN Outlaws/Flotsam/Mongrel -100; UC vs Anti-Slavers -100; Anti-Slavers vs Slave
Traders -100; HN-Shek not at peace; vanilla uniques (Tinfist, Esata, Seto, Bayan, Phoenix, Tengu, Valtena, Seta, Longen,
Cat-Lon, Beep, Moll) present once in their place; no CJK left in faction/town/character names.

### A. Runtime text (ours)
1. Raw sids in rumours/chronicle ("A band of 5007288-Soulbody.mod hauls plunder", 9 events): name fallback tostring(fid)
   in KMM_Conductor_Base.lua:255, KMM_Nemesis.lua:2135, KMM_RecruitRace.lua:153, KMM_Outlaws.lua:1079, kmm_diplo.lua:102;
   105 squad-owning factions are outside the 138-faction model. Fix: engine/FCS faction name, else "a band" or no event;
   Rumors cleanName drops sid patterns.
2. Russian event texts in KMM_RelicRace.lua (166, 201, 207, 243, 255, 297, 613, 636, 649, 657): English.
3. Grammar: hunt lines singular verb on plural names (~26 of 29); "the The" risk (31 templates x 6 names starting with
   "The"); broken quotes in 6 Milton revenge lines; "Cannibals" in our texts vs "Canhead Exiles" in game.
4. 733 squad templates named "KMM ..." (188 placed as bar squads, e.g. "KMM The Holy Nation Veterans of Blister Hill"):
   names without "KMM" ("Holy Nation veterans", "Survivors of X").

### B. Relations (ours first)
5. KMM_Behavior archetype matrix (rules/streams/behavior.json world_relations) flips 66 vanilla signs: "savage" cluster
   (Canhead Exiles, Fogmen, Fishmen, Berserkers, Kral's Chosen, Reavers, Crab Raiders, Skin Bandits, Band of Bones) now
   mutually +14..+28 (vanilla -100); traders vs Second Empire / Southern Hive / Anti-Slavers positive; Machinists with Old
   Machines and Skeleton Legion +60; Skeleton Legion vs Skeleton/Skin Bandits negative; Shek vs Kral's Chosen -70.
   Fix: split archetypes (cannibal / monster / Shek fringe / ...); never flip the sign of an explicit vanilla pair.
6. Conductor vassal seeds against lore (conductor_world.json vassals.seed): HN <- Preacher Cult, Shek <- Berserkers,
   Shek <- Kral's Chosen: removed or made hostile.
7. Third-party overrides fixed in our layer: Law and Order (Shinobi Thieves +100 with 57 factions; TG/MG/TH -> HN +100;
   Shek-Berserkers 0), CrunkTweak UC<->Skeletons +100, MEGA Machinists -> HN +100 (asymmetric with our -80). Total 117 flips.

### C. Places
8. Foreign-universe sites in vanilla heartlands: Collector's Nest (Chaos marines) in Okran's Gulf; Gork's Throne
   (Greenskins) in Skinner's Roam; model camps Daemons (Border Zone near the Hub), Grey Knight and Black Sanctuary (Swamp).
   Order spawns against docs/LORE.md table (Dark Angels, Black Templars, Ultramarines); Necrons 21.6 % of Sonorous Dark
   (cap 2 %). Fix: re-home to the WH zones of the order table, spawn weights fitted.
9. Duplicate place names: 40 groups, 97 extra instances (Lost Library x10, Lost Armoury x9, Hive Village x8, Ravaged Hamlet
   x8, Cannibal Village x6, Waystation x4, two White Eyebrow Towers); Post-Ancient Workshop placed twice on one spot.
   Fix: region suffix names, one workshop instance.
10. Near vanilla: Perdition 1.5k from Ruined Control Tower; Butcher's Feeding Ground 1.8k from First Village; Skyscrap
    (Syndicate) 4.1k from the Hub. Squin overrides from KMM_Elite share names with world-reactions ones.

### D. Characters
11. Our KMM_Cleanup: Chaos Astartes "Midnight Lord - Karl" recruitable in the Hub bar (rules/cleanup.json from 3198-TEXT
    TEXTURE); the Hub has 44 bar-squad entries; Grey Knight / Black Shield characters left in the removed Astartes outpost.
12. Debug squad "Rusty Raider Debug" in the Black Desert City bar; unplaced test squads with Phoenix, Cat-Lon, Beep.
13. Doubled HN inquisitors (Okran's Fist, Narko's Trap, Bad Teeth); same-name Razor, Goat Man, Elder, two Miltons
    (T-010); Oron and Rane the Giant also in mod bars.
14. Foreign or meme recruitables in vanilla towns: Motoko, Big Tony, John Weak, Loli, Joseph P. Notaskeleton, Zhang the Iron
    Skull, Shek Concubine in Empire Noble squads; editor-note names ("Grey Knight - Shield Terminator 2 (with Power Sword)",
    "Man-Eating Shark - Terminator 03"); 11 odd faction names (Hatred of intelligence, Man-eating shark, Researchers,
    hermit, Space Necromancer - Sora Dynasty, World Devourer War Gang, Crystal Enemys, The Gorrillo Bandits, Catun vassal
    named like the city, Wandering Cloak Shop, "(Adeptus Astartes)" suffix); 11 CJK building descriptions.

## Region verdicts
Fit: Great Desert, Okran's Pride, Stenn, Shem, Ashlands (declared WH layer), Vain, Arach, Leviathan Coast, Bast/Sinkuun
(RW cannibal hordes). Clash: Okran's Gulf, Skinner's Roam, Sonorous Dark (Necrons), Border Zone exceptions (Karl, Daemons,
Rebel Base to Trade Ninjas), Swamp (WH camps, two towers), Fishman Island name.

## Steps (one commit each; verify_all green; second review on step 1)
1. A1-A4 runtime text and names (Lua name fallback to the FCS name or no event, cleanName drops sids, RelicRace English,
   grammar by plural/article, squad templates without "KMM"), D11-12 (Karl out of the Hub bar to a chaos site, debug squad
   out, orphans of the removed outpost).
2. B5-B7 relations, together with T-012 step 5 (one task: diplo/behavior/conductor seed), after T-007 step 5 is merged.
3. C8-C10 places and D13-14 characters, with T-010 step 6.
Order rationale: A (runtime text) and D11-12 first (ours, small, visible), then B (relations,
with the cannibal tribe dynamics of the race audit), then C and D13-14 (renames, re-homing). Overlaps with T-010 (stub
factions, Milton, Goat Man) are done once, in whichever task runs first.
