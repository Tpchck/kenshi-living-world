"""T-009 step 1: tools/gear_freq.py counts worn/carried items, monotony, regions and lore clashes on synthetic saves."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import json
import os
import sys
import tempfile
import types

sys.path.insert(0, os.path.join(KMM_ROOT, "tools"))
import gear_freq  # noqa: E402
import kmod  # noqa: E402


def _make_item(iid, typ, sid, name="", values=None):
    return kmod.Item(
        type=kmod.type_code(typ),
        id=iid,
        name=name,
        sid=sid,
        save_data=0,
        values=values or {},
        refs={},
        instances=[],
    )


def _write_save(root, name, platoons_spec):
    """platoons_spec: list of (pid, faction, sq_tmpl, pos, n_chars, inv_items)."""
    sdir = os.path.join(root, name)
    pdir = os.path.join(sdir, "platoon")
    os.makedirs(pdir, exist_ok=True)

    q_items = []
    for idx, (pid, fac, sq_tmpl, pos, n_chars, inv_items) in enumerate(platoons_spec, start=1):
        q_items.append(_make_item(idx, "PLATOON", pid, pid, {
            "platoon stringID": pid,
            "faction name": fac,
            "faction stringID": "f-" + fac,
            "squad template": sq_tmpl,
            "position": kmod.Vec3(pos),
            "map area name": "",
        }))
        p_items = []
        cid = 1
        for k in range(n_chars):
            p_items.append(_make_item(cid, "GAMESTATE_CHARACTER", f"{cid}--INGAME", f"npc_{k}", {}))
            cid += 1
        for base_sid, sec, qty in inv_items:
            p_items.append(_make_item(cid, "INVENTORY_ITEM_STATE", f"{cid}--INGAME", "0", {
                "base data sid": base_sid,
                "section": sec,
                "quantity": qty,
                "in inventory": sec in ("main", "backpack_content"),
            }))
            cid += 1
        kmod.write(kmod.ModFile(ftype=kmod.FILE_DATA, header=kmod.Header(), items=p_items), os.path.join(pdir, pid + ".platoon"))

    kmod.write(kmod.ModFile(ftype=kmod.FILE_DATA, header=kmod.Header(), items=q_items), os.path.join(sdir, "quick.save"))
    return sdir


def test_gear_freq_clashes_and_monotony():
    cat = {
        "club-van.mod": {"sid": "club-van.mod", "name": "Iron Club", "type": "WEAPON", "group": "weapon:blunt", "arms": "T0", "origin": "selfmade", "lore_group": "selfmade", "mod": "gamedata.base", "worn_by": {}},
        "axe-van.mod": {"sid": "axe-van.mod", "name": "Rusty Axe", "type": "WEAPON", "group": "weapon:hacker", "arms": "T0", "origin": "selfmade", "lore_group": "selfmade", "mod": "gamedata.base", "worn_by": {}},
        "wh-bolt.mod": {"sid": "wh-bolt.mod", "name": "Bolter", "type": "CROSSBOW", "group": "crossbow", "arms": "RELIC", "origin": "imperial", "lore_group": "imperial", "mod": "wh40k_imperial_forces.mod", "worn_by": {}},
        "swamp-arm.mod": {"sid": "swamp-arm.mod", "name": "Swamper Turtle", "type": "ARMOUR", "group": "armour:body", "arms": "T2", "origin": "culture:Swampers", "lore_group": "culture:Swampers", "mod": "gamedata.base", "worn_by": {"Swampers": 10}},
        "ronin-t5.mod": {"sid": "ronin-t5.mod", "name": "Azuchi Ronin", "type": "ARMOUR", "group": "armour:body", "arms": "T5", "origin": "generic", "lore_group": "generic", "mod": "azuchi.mod", "worn_by": {}},
        "bread-van.mod": {"sid": "bread-van.mod", "name": "Dustwich", "type": "ITEM", "group": "item:food", "arms": "T0", "origin": "generic", "lore_group": "civilian", "mod": "gamedata.base", "worn_by": {}},
    }
    excl = {"exo-bad.mod": {"sid": "exo-bad.mod", "name": "Machinist Exoskeleton", "reason": "missing skeleton"}}
    wh_mods = {"wh40k_imperial_forces.mod"}
    rm = types.SimpleNamespace(at=lambda x, z: types.SimpleNamespace(name="Border Zone" if x < 0 else "Heng"))

    with tempfile.TemporaryDirectory() as tmp:
        # 20 Starving Bandits: 18 Iron Club + 2 Rusty Axe -> monotony 0.90 in weapon slot; 1 carried Dustwich x3
        sb_inv = [("club-van.mod", "back", 1)] * 18 + [("axe-van.mod", "back", 1)] * 2 + [("bread-van.mod", "main", 3)]
        # 5 Holy Nation Outlaws: 1 excluded exo, 1 WH bolter (wh_leak + high_tier_low_faction), 1 Swamper Turtle (foreign_culture), 1 T5 Azuchi (high_tier_low_faction)
        hno_inv = [
            ("exo-bad.mod", "armour", 1),
            ("wh-bolt.mod", "back", 1),
            ("swamp-arm.mod", "armour", 1),
            ("ronin-t5.mod", "armour", 1),
        ]
        # Player platoon must be ignored
        player_inv = [("wh-bolt.mod", "back", 1)]

        sdir = _write_save(tmp, "TestSave", [
            ("Starving Bandits_0", "Starving Bandits", "sq_sb", (-100.0, 0.0, 50.0), 20, sb_inv),
            ("Holy Nation Outlaws_0", "Holy Nation Outlaws", "sq_hno", (200.0, 0.0, 50.0), 5, hno_inv),
            ("Nameless_0", "Nameless", "sq_pl", (0.0, 0.0, 0.0), 3, player_inv),
        ])

        raw = gear_freq.scan_save(sdir, cat=cat, excl=excl, wh_mods=wh_mods, rm=rm)
        rep = gear_freq.finalize(raw, cat, excl)

        assert rep["npcs"] == 25, rep["npcs"]
        assert rep["regions"] == {"Border Zone": 20, "Heng": 5}, rep["regions"]
        assert "Nameless" not in rep["factions"]

        sb = rep["factions"]["Starving Bandits"]
        assert sb["slots"]["weapon"]["monotony"] == 0.9, sb["slots"]["weapon"]
        assert sb["carried_total"] == 3
        assert any(m["faction"] == "Starving Bandits" and m["slot"] == "weapon" and m["monotony"] == 0.9 for m in rep["monotony_flags"])

        hno = rep["factions"]["Holy Nation Outlaws"]
        assert hno["clashes"].get("excluded") == 1, hno["clashes"]
        assert hno["clashes"].get("wh_leak") == 1, hno["clashes"]
        assert hno["clashes"].get("foreign_culture") == 1, hno["clashes"]
        assert hno["clashes"].get("high_tier_low_faction") == 2, hno["clashes"]

        # Test latest_summary_line on temp dir with catalog files
        cpath = os.path.join(tmp, "cat.json")
        epath = os.path.join(tmp, "excl.json")
        bpath = os.path.join(tmp, "budget.json")
        json.dump({"items": list(cat.values())}, open(cpath, "w", encoding="utf-8"))
        json.dump({"items": list(excl.values())}, open(epath, "w", encoding="utf-8"))
        json.dump({"wh_mods": list(wh_mods)}, open(bpath, "w", encoding="utf-8"))
        line = gear_freq.latest_summary_line(save_root=tmp, catalog_path=cpath, excluded_path=epath, budget_path=bpath)
        assert "TestSave" in line and "clashes=5" in line, line


def test_culture_clash_uses_every_wearer():
    """T-018 step 3: a faction outside the five most frequent wearers is still a wearer (catalog `wearers`), not a clash."""
    info = {"lore_group": "culture:Swampers", "origin": "culture:Swampers",
            "worn_by": {"Swampers": 9, "Hounds": 8, "Grayflayers": 7, "Blackshifters": 6, "Stone Rats": 5}}
    assert gear_freq._culture_clash("Bar Thugs", info) == "Swampers"
    info["wearers"] = ["Bar Thugs", "Blackshifters", "Grayflayers", "Hounds", "Stone Rats", "Swampers"]
    assert gear_freq._culture_clash("Bar Thugs", info) is None


if __name__ == "__main__":
    test_gear_freq_clashes_and_monotony()
    test_culture_clash_uses_every_wearer()
    print("OK")
