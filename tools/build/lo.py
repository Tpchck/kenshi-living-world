"""Final load order: the official LO of collection 2839009285 (only the collection mods actually downloaded)
-> WH layer (original, then EN). Writes out/final_lo.json."""
import json, os, sys
OUT = os.path.join(os.path.dirname(__file__), "out")
LO_IN = os.path.join(os.path.dirname(__file__), "..", "..", "rules", "lo")   # tracked inputs: collection list and the official load order
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import paths as _kp  # noqa: E402
W = _kp.WORKSHOP.replace("\\", "/") + "/"
COLL = "2839009285"
# WH layer from docs/history.md (Chaos Demons postponed until RE_Kenshi). Order: Imperium -> orcs -> necrons -> Mark-X.
WH = [("3785967794", "Imperial Forces"), ("3787053769", "Imperial Forces EN"),
      ("2204309112", "Death Korps"), ("2614426282", "Steel Legion Armoury"),
      ("3835702545", "Waaagh! (OrcRaceReview - base of the orc race)"), ("3836356922", "Waaagh! EN"),
      ("3595693319", "40K Necrons"), ("3596387634", "40K Necrons EN"),
      ("3475091710", "40k Mark-X"), ("3596387397", "40k Mark-X EN")]
# Extra mods after the WH layer (audit 2026-11-11): wave 1 WARDROBE + cult ones (docs/CULTS.md).
# Deathstroke 2206047200 excluded: its own default body masks instead of Community Part Map.
EXTRA = [("3186440323", "Hell Bringer"), ("3183230127", "Hell Stalker"), ("3193127902", "Hell Buster"), ("3178870697", "Hell Hound"),
         ("3192272492", "Hell Pathfinder"), ("3174666919", "Hell Survivor"), ("3344149018", "Machinist armor"), ("3416362194", "Metro2033"),
         ("2980909939", "Got Gear?"), ("1897538943", "Mercenary Full Plate"), ("2982809131", "Saxon armour"), ("2456515727", "Bounty Hunter Armor"),
         ("2547875991", "Rusty Raiders"), ("3809464398", "TRASH"), ("2294747201", "Old Empire Enforcers"), ("1944912625", "Druid Helm"),
         ("2799955117", "Weapon - Grausam"), ("2044880405", "Weapon - BusterJitte"),
         ("1762149693", "Throes of Obedience"), ("3467763726", "Complex AI - Anti-Assassinate"), ("3550526654", "Settled Nomads Expanded V2"),
         ("2800302311", "KPM: Performance Particles"), ("1845960491", "Weapons look metallic"), ("3400528309", "Pretty Stuff"),
         ("3263005742", "Dropped in Style"),
         ("3821854793", "Chaos Demons"), ("3821856574", "Chaos Demons EN"), ("766462696", "Racial Diversity"),
         ("3653182101", "Populated Cities Redux"),   # audit 2026-11-12: +16 records, 9 TOWN/8 FACTION append references, 0 overwrites of the base
         # Crafting Redux (TECH audit 2026-11-12, docs/modules/data/stream-tech.md): without CraftingReduxPlus (25 "MISSING MOD" stubs over the base armour)
         ("3585383286", "Armor Crafting Redux - Core"), ("3585385588", "Armor Crafting Redux - Research Fix"), ("3585385029", "Armor Crafting Redux - OMO"),
         ("3585385287", "Armor Crafting Redux - EVA"), ("3585386517", "Weapon Smithing Redux - Core"), ("3585386805", "Weapon Smithing Redux - Edge"),
         ("3589917614", "Robotics Crafting Redux: Core"), ("2760310007", "Robotics Crafting Redux: Plus"),
         # firearms/accessories (audit 2026-11-12, WARDROBE v3): inventory sections plugin (Nexus 1838, local) -> framework -> guns -> clothing
         ("local:Extra Inventory Sections Plugin.mod", "Extra Inventory Sections (Nexus 1838)"),
         ("3606059222", "Cat-Lon's Gun Framework"),
         # override audit 29.11: both musket mods carry the same four records (Flintlock 149, Musket 78, Cartridges 82, material 80); the framework is the system
         # the other firearms follow, so its numbers load last: the standalone mod goes before Muskets for Gun Framework
         ("3387751018", "A Standalone Musket Mod"), ("3606978260", "Muskets for Gun Framework"), ("2360832398", "The Shoddy Firearms Mod"),
         ("2180975180", "Muskets of Kenshi"), ("3239840151", "Katanas and Firelocks CN"),
         ("3262178905", "Katanas and Firelocks EN"), ("3832765442", "Black Powder (RE_KENSHI)"),
         ("1942123109", "Poncho"), ("3778343242", "Barbarian's cloak and sack"), ("3698596380", "HTT Cloaks ReKenshi NECK"),
         # 2026-11-29 playtest: Straw Cape Mino (2 capes, 9 characters, 2 vendor lists, clothing bench) and its Extra Inventory Sections patch (neck slot), after the plugin and the base
         ("3827822822", "Straw Cape Mino"), ("3827828948", "Straw Cape Mino - Extra Inventory Sections PATCH"),
         # 2026-11-13 owner's subscriptions: Towns Expansion after CATO (its 14 zones shared with CATO win entirely - 6 TE towns), Mech-Husk (an animal race + the AnimalArmor plugin)
         ("3012631009", "Towns Expansion"), ("3820786403", "Mech-Husk Subjects"),
         # 2026-11-29 playtest subscriptions: a Dark Hive / Hives Expanded patch (after both parents, which sit in the base LO) and
         # Skeleton Frame Cover (rebirth only; 2 armours, 1 research, 1 craft building, 2 vendor lists); audit: no overwrites of base records
         ("1910886039", "Dark Hive - Hiver Expansion patch"), ("1437125060", "Skeleton Frame Cover"),
         # 2026-11-29 playtest subscriptions: Gastronome Tweaks (English texts) after the three Gastronome mods, then the Gastronome patches (storage, animal
         # death items) after their animal parents, then Gusoku Armour (12 armours, new records only; one change to the vanilla armour plate bench)
         ("3644144167", "Gastronome Tweaks"), ("3412991795", "Better Storage System - Gastronom"), ("3651977106", "gastronom Great Beak Things"),
         ("3651986466", "gastronom More Dogs"), ("3652004148", "gastronom Radiant Animal"), ("3652007636", "gastronom Symbiosis"),
         ("3652013960", "gastronom TIHYD_Zoo"), ("1626304568", "Gusoku Armour"),
         # 2026-11-29 Titans Of The Old Empire (docs/ideas/titans.md): races, 4 biome spawns, bar hire; adds refs only (change 1), before Reactive World
         # (which also adds refs to Floodlands); its 2 starts and test records are hidden by tools/streams/fix.py (REMOVED)
         ("3260271439", "Titans Of The Old Empire"),
         # 2026-11-21 Reactive World (Shidan): world states and town overrides, late as the author asks, after every mod that edits
         # the world, before KMM_*; its FASTR and CATO patches right after it. Off as a whole: one line "Reactive World.mod" in rules/excluded_mods.json
         ("1358096888", "Reactive World"), ("3402165999", "FASTR + Reactive World Patch", "Reactive World.mod"),
         ("3436658018", "CATO + Reactive World Patch", "Reactive World.mod"),   # third field: patch goes off with its parent
          ("3795714050", "Formations"),
          ("3812150876", "UITweaks")]   # RE_Kenshi plugin: formation, rally point; no data (playtest 2026-11-16); UITweaks: RE_Kenshi plugin, 0 records (playtest 2026-11-29), its UITweaks.ini is not written
_EX = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "rules", "excluded_mods.json"), encoding="utf-8"))
# base mod -> base mod it must follow. megakick_anim_fix carries only the frame fields of two martial-arts techniques; Great Anims and MCA Battle Fury
# overwrote them, Sensible Martial Arts (later) still owns power, min skill and speed
PLACE_AFTER = {"megakick_anim_fix.mod": "Great Anims_Rebalance.mod"}
EXCLUDED = _EX["mods"]   # excluded by audit/bugs


def build():
    scan = {}   # live Workshop scan (the workshop_scan.json cache went stale after subscriptions)
    for d in sorted(os.listdir(W)):
        fs = sorted(f for f in os.listdir(W + d) if f.endswith(".mod")) if os.path.isdir(W + d) else []
        if fs:
            scan[d] = fs
    json.dump({"by_id": scan}, open(os.path.join(OUT, "workshop_scan.json"), "w", encoding="utf-8"), ensure_ascii=False)
    coll = [c["publishedfileid"] for c in json.load(open(os.path.join(LO_IN, f"coll_{COLL}.json")))["response"]["collectiondetails"][0]["children"]]
    lo = json.load(open(os.path.join(LO_IN, "lo_official.json"), encoding="utf-8"))
    by_file = {f: i for i, fs in scan.items() for f in fs}
    collset = set(coll)
    base, skipped, view = [], [], []
    VIEW_ONLY = set(_EX.get("view_only", {}))
    for line in lo:
        if not line.endswith(".mod"):
            skipped.append((line, "not a mod (a heading in the author's text)")); continue
        wid = by_file.get(line)
        if wid is None:
            skipped.append((line, "not in Workshop (Nexus/not subscribed)")); continue
        if wid not in collset:
            skipped.append((line, f"{wid} is not in the collection")); continue
        if line in EXCLUDED:
            skipped.append((line, "excluded: " + EXCLUDED[line][:80]))
            if line in VIEW_ONLY:   # out of the game, kept in the streams' view at its place (tools/build/kmm_build.py Ctx)
                view.append({"file": line, "id": wid, "path": W + wid + "/" + line, "view_only": True})
            continue
        base.append({"file": line, "id": wid, "path": W + wid + "/" + line})
        view.append(base[-1])
    for f, anchor in PLACE_AFTER.items():   # a base mod moved to sit right after another base mod (override audit 29.11)
        mv = [b for b in base if b["file"] == f]
        if mv and any(b["file"] == anchor for b in base):
            base.remove(mv[0])
            base.insert([b["file"] for b in base].index(anchor) + 1, mv[0])
            view[:] = [v for v in view if v["file"] != f]
            view.insert([v["file"] for v in view].index(anchor) + 1, mv[0])
    in_lo = {b["id"] for b in base}
    coll_not_in_lo = [c for c in coll if c in scan and c not in in_lo]
    wh = [{"file": scan[i][0], "id": i, "title": t, "path": W + i + "/" + scan[i][0]} for i, t in WH]
    LOC = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "rules", "local_mods.json"), encoding="utf-8"))["mods"]
    GM = _kp.GAME.replace("\\", "/") + "/mods/"
    extra = [dict(({"file": i[6:], "id": i, "title": e[1], "path": GM + LOC[i[6:]] + "/" + i[6:]} if i.startswith("local:") else
                   {"file": scan[i][0], "id": i, "title": e[1], "path": W + i + "/" + scan[i][0]}), parent=e[2] if len(e) > 2 else None)
             for e in EXTRA for i in [e[0]]]
    assert not [x["file"] for x in wh if x["file"] in EXCLUDED], "excluded mod in WH"
    off = lambda x: x["file"] in EXCLUDED or x["parent"] in EXCLUDED   # noqa: E731
    skipped += [(x["file"], "excluded: " + EXCLUDED.get(x["file"], EXCLUDED.get(x["parent"], ""))[:80]) for x in extra if off(x)]
    extra = [{k: v for k, v in x.items() if k != "parent"} for x in extra if not off(x)]   # EXTRA: excluded_mods switches a mod (and its patches) off
    res = {"base": base, "base_view": view, "wh": wh, "extra": extra, "skipped_lo_lines": skipped,
           "collection_missing_on_disk": [c for c in coll if c not in scan],
           "collection_not_in_lo": coll_not_in_lo,
           "unused_subs": sorted(set(scan) - collset - {i for i, _ in WH} - {e[0] for e in EXTRA})}
    json.dump(res, open(os.path.join(OUT, "final_lo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res


if __name__ == "__main__":
    r = build()
    print("base", len(r["base"]), "wh", len(r["wh"]), "skipped", r["skipped_lo_lines"],
          "coll missing", r["collection_missing_on_disk"], "coll not in LO", r["collection_not_in_lo"], "unused", r["unused_subs"])
