"""Faction loot groups (T-009 step 3): one table that says which items a culture makes, wears, trades, loots and leaves behind.

rules/streams/loot.json `groups` holds the per-culture extras; the base of each group comes from the lore profiles
(rules/streams/wardrobe.json `profiles`: factions, makes, loots) and from rules/streams/catalog_lore.json
`faction_culture_map` (the lore group of each faction's people). Gear (ARMOUR, WEAPON, CROSSBOW, backpacks) is judged by the
catalog `origin`; pocket items (ITEM) and lair loot by the catalog `lore_group`.

Used by tools/streams/wardrobe.py (trophy pool, crossbows, firearms, backpacks, pockets, shop lists) and
tools/streams/loot_lairs.py (treasure of lairs by the owner of the lair).
"""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402
import json
import os

ROOT = KMM_ROOT
_CACHE = {}


def _load(name):
    return json.load(open(os.path.join(ROOT, "rules", "streams", name + ".json"), encoding="utf-8"))


def rules():
    if "rules" not in _CACHE:
        _CACHE["rules"] = _load("loot")
    return _CACHE["rules"]


def build(loot=None, prof=None, lore=None):
    """-> {"culture_of": {faction: cid}, "groups": {cid: {...}}}. Arguments are for tests; default reads the rule files."""
    loot = loot if loot is not None else rules()
    prof = prof if prof is not None else (_load("wardrobe").get("profiles") or {})
    lore = lore if lore is not None else _load("catalog_lore")
    fmap = {f: v["lore_group"] for f, v in (lore.get("faction_culture_map") or {}).items()}
    always = set(loot.get("always_lore_groups") or [])
    gen = set(loot.get("always_origins") or ["generic", "selfmade"])
    out, culture_of = {}, {}
    for cid, p in sorted((prof.get("cultures") or {}).items()):
        x = (loot.get("groups") or {}).get(cid) or {}
        facs = list(p.get("factions") or [])
        own = {"culture:" + f for f in facs} | set(p.get("makes") or [])
        loots = set(p.get("loots") or []) | set(x.get("loot_origins") or [])
        trade = own | loots | set(x.get("trade_origins") or [])
        lg = {fmap[f] for f in facs if f in fmap} | set(x.get("lore_groups") or []) | always
        out[cid] = {"factions": facs, "make": own, "loot": loots, "trade": trade, "gen": gen, "lore_groups": lg,
                    "tech": bool(x.get("tech")), "firearms": x.get("firearms", True), "shop": x.get("shop", True),
                    "dead": set(x.get("dead_lore_groups") or []) | lg, "lair": set(x.get("lair_lore_groups") or []) | lg,
                    "_why": x.get("_why")}
        for f in facs:
            culture_of[f] = cid
    return {"culture_of": culture_of, "groups": out}


def table():
    if "table" not in _CACHE:
        _CACHE["table"] = build()
    return _CACHE["table"]


def culture_of(fname, tbl=None):
    return (tbl or table())["culture_of"].get(fname)


def gear_ok(x, cid, kind="trade", tbl=None):
    """May a catalog gear row x (origin) belong to the culture's group? kind: make | trade | trophy | loot. generic and selfmade pass
    (their style is judged by the wardrobe pools); everything else must come from a listed origin."""
    g = (tbl or table())["groups"].get(cid)
    if g is None:
        return True
    o = x.get("origin")
    if o in g["gen"]:
        return True
    if kind == "make":
        return o in g["make"]
    if kind == "loot":
        return o in g["loot"]
    if kind == "trophy":
        return o in g["make"] or o in g["loot"]
    return o in g["trade"]


def lore_ok(lore_group, cid, kind="dead", tbl=None):
    """May a pocket or lair item of this lore group belong to the culture? kind: dead | lair | any. Unknown lore group: no."""
    g = (tbl or table())["groups"].get(cid)
    if g is None:
        return True
    return lore_group in (g["dead"] if kind == "dead" else g["lair"] if kind == "lair" else g["lore_groups"])


def check(tbl=None, prof=None):
    """Build errors of the table: a group without factions is dead; a group naming a lore
    group nobody knows is a typo."""
    tbl = tbl or table()
    lore = _load("catalog_lore")
    known = {"chaos", "xenos"} | {v["lore_group"] for v in (lore.get("faction_culture_map") or {}).values()}
    for v in (lore.get("mod_families") or {}).values():
        known.add(v["lore_group"])
    for v in (lore.get("type_group_defaults") or {}).values():
        known.add(v["lore_group"])
    for v in (lore.get("set_rules") or []):
        known.add(v["lore_group"])
    for v in (lore.get("mod_fallbacks") or {}).values():
        known.add(v["lore_group"])
    err = []
    for cid, g in sorted(tbl["groups"].items()):
        bad = sorted((g["lore_groups"] | g["dead"] | g["lair"]) - known)
        if bad:
            err.append("LOOT GROUP: %s names unknown lore groups %s (rules/streams/catalog_lore.json)" % (cid, bad))
        if not g["factions"]:
            err.append("LOOT GROUP: %s has no factions" % cid)
    return err
