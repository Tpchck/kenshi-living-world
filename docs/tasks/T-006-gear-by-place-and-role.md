---
id: T-006
status: installed 2026-11-26 12:39 (main 0055824), signs pending (docs/state.md)
block: playtest 24.11 "B + gear by faction and squad, by lore, with balance control"
decision: docs/decisions/0004 (P5, gear by place and role), 0005 (new game), 0001
install: after review of each step commit
---

> Historic task record (closed or superseded): kept for the reasoning and acceptance signs; current status is in docs/state.md and docs/final.md.
# T-006. Gear by place and role: no relics in bars, lore profiles per faction

## Goal
Every strong item has a lore reason for its carrier and place (concept rule 6). Step by step: one tier scale, a gear map
of the whole world, bars and town staff without relics (owner's word "remove": every path closed and listed), the
removed relics moved to remote-zone carriers, then lore profiles that hold each faction's tier shares in a corridor.
One owner: stream wardrobe decides gear; living, traces, pa_zone and gear_guard read the same caps from rules.

## Facts from the review check (24.11, build of 24.11)
- Bar squad = squad in a TOWN or FACTION `bar squads` list, or with AI package `14499-gamedata.base`. Final build:
  956 such squads, 1027 characters; 388 characters are also in 1069 non-bar squads (town residents 464, biome homeless
  229, campaigns 88, ...); 230 bar squads are listed elsewhere too. Shared examples: Shop Guard 1189 (1 bar / 72 other),
  Hungry bandit 1304, Drifter 2205, Samurai 54290-rebirth, Paladin 1408. A per-character cap would leak to guards.
- Wardrobe gives a character one faction by first squad met (wardrobe.py:329-335). It already removes refs in places
  (wardrobe.py:651-660, 1053-1058, 1257 del_refs; reweight 1137-1251): the "add only" text at wardrobe.py:10 and
  docs/modules/data/stream-wardrobe.md:30 is wrong.
- Scales: catalog T0-T3 (tools/catalog.py:175-183) does not match arms T0-T5+RELIC (tools/arms_audit.py:24, 153-158):
  of 259 RELIC items only 40 are catalog T3, so `is_exotic` (wardrobe.py:434-436) misses most relics. The arms tier is
  not stored per item; living, pa_zone and gear_reach compute it with arms_audit.plan.
- gear_guard (rules/gear_guard.json, tools/gear_reach.py:146-238): RELIC armour worn 720 (floor 680), RELIC weapon 80
  (72), T5 armour 1264 (1170), T5 weapon 1117 (1070). Bar characters hold RELIC armour 201 (bar only 93), T5 armour 572.
  12 of 212 locked models (rules/gear_world_lock.json) are held only by bar characters.
- In bar characters the source mods supply about half of the top refs (RELIC armour 91 of 201): removal is required.
- `weapon level` = weighted pick of WEAPON_MANUFACTURER (fcs.def:598, 1818); wardrobe maps T0 -Expired-, T1 Catun
  Scrapmaster, T2 Edgewalkers 1070-gamedata.base, T3 Cross 52288-rebirth.mod (rules/streams/wardrobe.json:19-55). The
  weapon type keeps its arms tier whatever the maker. No ranking of the other makers exists.
- Clone helpers: kmod.ModBuilder.new(template=) (kmod.py:454-467), living._clone_squad (living.py:192-210),
  living._bars character clone with `_bad_gear` (living.py:261-267, 459-465), elite.guard_clone + set_refs/del_refs swap
  (elite.py:172-206). Stable sids: living's registry L.sid(key); sid_lock fails the build otherwise (kmm_build.py:338-340).

## Steps (one commit each, verify_all green before each commit)
1. Scale. tools/catalog.py writes `arms` (T0..T5 | RELIC, from arms_audit.plan) into data/catalog.json for every item.
   rules/streams/wardrobe.json gets `weapon_level_order` (all WEAPON_MANUFACTURER sids of the build in quality order,
   with the vanilla grade each one gives; an unlisted maker fails the build). Helpers in tools/streams/_shared.py:
   `arms_tier(sid)`, `maker_rank(sid)`.
2. Gear map. Build report build/gear_map.json and a summary line in build/kmm_build_report.json:
   faction x role x place -> worn-ref counts per arms tier, power armour count, RELIC count.
   Roles: resident, guard (is_guard, moved from atlas.py:122-125 into _shared), soldier/patrol, leader, elite, unique,
   bar, town staff (barman, surgeon, shopkeeper), traveller, remote. Places: town (town lists), road (homeless spawns of
   town biomes), wastes (other biomes), remote (pa_zone remote biomes), campaign. Commit the "as is" map as
   data/gear_map_base.json: the base for corridors and for the review.
3. Bars and town staff (closes the paths below; the task answer lists them with counts).
   - Caps `place_caps.bar` and `place_caps.town_staff` in rules/streams/wardrobe.json: arms tier <= T4, no RELIC, no power
     armour (pa_sets + power_rx), weapon level maker rank <= Edgewalkers.
   - For every bar squad and town staff squad: if a member character is used outside bars (or the squad is listed outside
     bars), clone the squad and the characters (stable sid by key "bar:<squad sid>" / "bar:<char sid>") and swap the clone
     into the bar list only; a bar-only record is edited in place. In the record: del_refs of items above the cap (base mod
     refs included), no wardrobe variant above the cap, weapon level refs above the cap removed.
   - Paths closed: wardrobe dressing of bar squads (leaders up to catalog T3); bandit relic (wardrobe.py:440, 797-801) in
     bars; unique relic sets on unique recruits sitting in bars (wardrobe.py:976-1070); Traces Veterans weapons
     (tools/streams/traces.py:176-207, inherited and unfiltered); living survivors `weapon level`; third-party RELIC on
     vanilla bar squads, barmen and surgeons; maker Cross in bars.
   - Runtime: Traces loot re-equip (KMM_Traces.lua:2010-2051) does not put on an item above `place_caps.bar` while the
     character is inside a town radius (cap and the item tier list come through build/KMM_Conductor/traces.json; pcall
     around engine calls as now).
   - living.guard_bars (living.py:510-583) becomes one check for all bar squads and town staff over the gear map; a
     violation fails the build. pa_zone.py header lines 8-10 updated (ADR 0004).
4. Relics move, they do not leave the world. Every RELIC and T5 model removed in step 3 is added (clothing or weapon
   variant, weight by tier) to a remote-zone carrier whose lore fits the item's origin: relic factions and Imperial
   Expedition Remnants (relics.py:93-122), Astartes chapters (relics.py:346-463), expeditions (relics.py:784-826), remote
   homeless squads of pa_zone; the 12 locked bar-only models the same way. rules/gear_guard.json: floors recounted from the
   new map (world totals within 5 % of today), plus `bar = 0` and `town residents without role elite/leader/unique:
   RELIC = 0`. gear_world_lock stays green.
5. Lore profiles. rules/streams/wardrobe.json `profiles`, one per culture: UC (samurai, nobles), HN (paladins), Shek,
   Tech Hunters, Traders Guild and caravans, Hivers, Nomads, Drifters, bandit cultures (Dust, Hungry, Starving, Blood
   Raiders, Reavers, cannibals), slavers and Slave Traders, WH factions (imperial, chaos, xenos), remote/relic factions.
   Each profile: what the culture makes, wears and loots (origins and styles already in data/catalog.json), the arms-tier
   ceiling and target shares per role and place, the share of plain clothing (T0-T1) for residents and travellers.
   Wardrobe adds variants and lowers weights to reach the shares; a build check holds each faction's shares in the
   profile corridor (+-0.05 per tier band) and prints the gaps. Profiles come from data (worn_by, origins, culture sets),
   not from memory; each profile row has a one-line lore reason in `_why`.

## Out of scope
Runtime spawn gear (block D), gate guards (E), sieges (F), town guard stats (T-007 step 6).

## Files
tools/catalog.py, tools/arms_audit.py, tools/gear_reach.py, tools/streams/_shared.py, tools/streams/wardrobe.py,
tools/streams/living.py, tools/streams/traces.py, tools/streams/pa_zone.py, tools/streams/atlas.py (is_guard moves),
rules/streams/wardrobe.json, rules/gear_guard.json, rules/gear_world_lock.json (only if a model is replaced),
build/KMM_Conductor/scripts/init/KMM_Traces.lua (loot re-equip cap), docs/modules/data/stream-wardrobe.md,
stream-pa_zone.md, stream-living.md.

## Acceptance
- Build: verify_all green; gear map before/after committed; each new check fails on a planted violation (unit test).
- Review after steps 3 and 4 (runtime part of step 3 with a second review).
- New game (kmod.py on the owner's save): no RELIC/T5/power armour on bar squads, barmen and surgeons; relics on remote-zone
  and elite carriers; faction shares inside the profile corridor (gear map from the save, same script).
