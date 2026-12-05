"""T-009 step 2: lore catalog rules (rules/streams/catalog_lore.json) and tools/catalog.py classification helpers."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import collections
import json
import os
import sys

sys.path.insert(0, os.path.join(KMM_ROOT, "tools"))
import catalog  # noqa: E402


def test_every_rule_has_why():
    raw = json.load(open(catalog.LORE_RULES_PATH, encoding="utf-8"))
    for key in ("wh_mixed_chaos_rx", "selfmade_rx", "neutral_traders"):
        assert raw[key].get("_why"), f"{key} missing _why"
    for section in ("mod_families", "faction_culture_map", "type_group_defaults", "mod_fallbacks"):
        for k, v in raw[section].items():
            assert v.get("_why"), f"{section}.{k} missing _why"
    for idx, r in enumerate(raw["set_rules"]):
        assert r.get("_why"), f"set_rules[{idx}] missing _why"


def test_origin_and_lore_group_precedence():
    rules = catalog.load_lore_rules()

    # 1. Shop owner derives origin when item is unworn (prefer specific faction over neutral trader)
    org = catalog.derive_origin(
        "Mysterious Vase", "ITEM", "some_mod.mod",
        worn_fac=collections.Counter(),
        sold_fac=collections.Counter({"Drifters": 5, "Swampers": 2}),
        rules=rules,
    )
    assert org == "culture:Swampers", org
    lg = catalog.derive_lore_group("1-test.mod", "Mysterious Vase", "ITEM", "item:misc", "some_mod.mod", org, "T1", rules)
    assert lg == "culture:Swampers", lg

    # 2. Mod family overrides generic/shop
    org_wh = catalog.derive_origin("Bolter", "CROSSBOW", "wh40k_imperial_forces.mod", collections.Counter({"United Cities": 1}), collections.Counter(), rules)
    assert org_wh == "imperial", org_wh
    lg_wh = catalog.derive_lore_group("2-wh.mod", "Bolter", "CROSSBOW", "crossbow", "wh40k_imperial_forces.mod", org_wh, "RELIC", rules)
    assert lg_wh == "imperial", lg_wh

    # 3. WH mixed split by chaos_rx
    assert catalog.derive_origin("Khorne Berserker Helm", "ARMOUR", "TEXT TEXTURE.mod", collections.Counter(), collections.Counter(), rules) == "chaos"
    assert catalog.derive_origin("Ultramarine MkX Helm", "ARMOUR", "TEXT TEXTURE.mod", collections.Counter(), collections.Counter(), rules) == "imperial"

    # 4. Set rule (regex) runs when unworn, unsold, and mod not in mod_families
    org_set = catalog.derive_origin("Samurai Tea Bowl", "ITEM", "unknown_mod.mod", collections.Counter(), collections.Counter(), rules)
    assert org_set == "culture:United Cities", org_set
    lg_set = catalog.derive_lore_group("3-u.mod", "Samurai Tea Bowl", "ITEM", "item:misc", "unknown_mod.mod", org_set, "T0", rules)
    assert lg_set == "culture:United Cities", lg_set

    # 5. Type/group default for non-gear items (LIMB_REPLACEMENT -> tech, ARTIFACTS -> relic, item:food -> civilian)
    assert catalog.derive_lore_group("4-l.mod", "KLR Arm", "LIMB_REPLACEMENT", "limb", "unknown_mod.mod", "generic", "T2", rules) == "tech"
    assert catalog.derive_lore_group("5-a.mod", "Old Cache", "ARTIFACTS", "artifact", "unknown_mod.mod", "generic", "T3", rules) == "relic"
    assert catalog.derive_lore_group("6-f.mod", "Ration Pack", "ITEM", "item:food", "unknown_mod.mod", "generic", "T1", rules) == "civilian"

    # 6. Completely unknown mod/item without matching rule -> unknown
    lg_unk = catalog.derive_lore_group("7-x.mod", "Zzzqxx", "ARMOUR", "armour:body", "totally_unknown.mod", "generic", "T1", rules)
    assert lg_unk == "unknown", lg_unk


def test_unreachable_reasons():
    assert catalog.unreachable_reason("ARMOUR", "armour:body", True, False, False, False, set()) is None
    assert catalog.unreachable_reason("ITEM", "item:food", False, True, True, False, set()) is None
    assert catalog.unreachable_reason("ITEM", "item:trade", False, False, False, True, set()) is None
    assert catalog.unreachable_reason("ARTIFACTS", "artifact", False, False, False, False, set()) is None
    assert catalog.unreachable_reason("ITEM", "item:token", False, False, False, False, set()) == "token_or_debug"
    assert catalog.unreachable_reason("ITEM", "item:misc", False, False, True, False, set()) == "unreferenced_vendor_list"
    assert catalog.unreachable_reason("ITEM", "item:misc", False, False, False, False, {"RESEARCH", "BUILDING_FUNCTIONALITY"}) == "craft_or_research_only"
    assert catalog.unreachable_reason("ITEM", "item:misc", False, False, False, False, {"DIALOGUE_LINE"}) == "quest_or_dialogue_only"
    assert catalog.unreachable_reason("ITEM", "item:misc", False, False, False, False, set()) == "unreferenced"


def test_catalog_on_disk_extended():
    cat = json.load(open(os.path.join(KMM_ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]
    types = {x["type"] for x in cat}
    for req in ("ARMOUR", "WEAPON", "CROSSBOW", "CONTAINER", "ITEM", "MAP_ITEM", "LIMB_REPLACEMENT", "ARTIFACTS"):
        assert req in types, f"missing type {req} in data/catalog.json (have {sorted(types)})"
    assert all(x.get("lore_group") for x in cat), "catalog item missing lore_group"
    assert not any(x.get("arms") == "RELIC" and x.get("arms_by") != "plan" for x in cat), "non-plan RELIC in catalog"


if __name__ == "__main__":
    test_every_rule_has_why()
    test_origin_and_lore_group_precedence()
    test_unreachable_reasons()
    test_catalog_on_disk_extended()
    print("OK")
