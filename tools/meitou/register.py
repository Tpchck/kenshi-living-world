"""The register of what every mod changes, against the engine and the other mods: rules/engine_register.json (docs/decisions/0020).

A row per mod of the Meitou order, per source of KMM_Merged, per mod taken out by rules/meitou.json, per feature of the code mod and per data
stream: changes, engine (none | partly | covers | setting | port), verdict (keep | port | remove), why, source. Rows with "by": "hand" were decided
one by one and are never rewritten; the others follow from the mod's place (rules/modules.json) and from data/engine_scan.json, and "write" renews them.
"check" fails when the pinned engine is not the one the register was gone through for, when a mod, a feature or a stream has no row, when a row has no
mod any more, or when a mod with the verdict remove is still in.
usage: python -I -X utf8 tools/meitou/register.py write | check
"""
import datetime, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "meitou"))
import mods_cfg  # noqa: E402

OUT = ROOT / "rules" / "engine_register.json"
WHY = {   # rules/modules.json module -> what a mod of it is for in the build
    "item.armour": "gear that tells factions, ranks and places apart; worn and sold through the wardrobe data (P4, P5)",
    "item.weapon": "arms for the wardrobe and the shops (P4)", "item.misc": "goods for trade, craft and loot (P1)",
    "econ.produce": "work, production and building for NPC towns and for a base (P1)", "econ.trade": "shops and trade squads (P1)",
    "people": "persons, recruits and their talk (P3)", "fauna": "beasts of the wild and their spoils (P2)", "race": "bodies and races of the world's peoples",
    "combat": "ways of fighting that NPCs use too (P4)", "faction.rework": "a deeper faction: ranks, towns, squads (P1)",
    "faction.new": "a power or band of its own in the world (P1)", "world.map": "places on the map (P1, P5)",
    "world.react": "consequences: world states, town overrides, hazards (P3)", "ai": "daily life and behaviour of NPCs by the engine's own packages (P1)",
    "visual": "the look of the world: meshes, textures, animation", "ui.qol": "the build menu and screens; no rule of the world changes",
    "core.fix": "a fix of another mod or of the base data, or the link between mods; values only, no logic of the engine",
    "research": "research and craft of things already in the world", "translation": "English texts of a mod of the build (in-game texts are English)",
    "start": "a race or power whose world part is used; its start is hidden by KMM_Fix", "kmm": "our data", "other": "a piece of the look of the world",
    "core.plugin": "data of a plugin mod; its plugin does not run on Meitou"}


def pinned() -> str:
    return re.search(r"meitou_bin\\(v[\d.]+)\\", (ROOT / "meitou/KMM_Meitou/KMM_Meitou.csproj").read_text(encoding="utf8")).group(1)


def parts() -> dict:
    """Our features and data streams -> the head of their document."""
    out = {}
    for kind in ("meitou", "data"):
        for p in sorted((ROOT / "docs/modules" / kind).glob("*.md")):
            if p.stem in ("regions", "README"):
                continue
            text = p.read_text(encoding="utf8")
            pillar = re.search(r"^pillar: *(.+)$", text, re.M)
            out[("feature " if kind == "meitou" else "") + p.stem.replace("stream-", "stream ")] = (p, pillar.group(1) if pillar else "")
    return out


def wanted() -> tuple:
    """mods in the game, sources of KMM_Merged, mods out by rules/meitou.json."""
    order, _, _, _ = (list(mods_cfg.generate()) + [None] * 4)[:4]
    left = json.loads((ROOT / "rules/excluded_mods.json").read_text(encoding="utf8"))["mods"]
    merged = {s["name"] for s in json.loads((ROOT / "rules/merged_manifest.json").read_text(encoding="utf8"))["sources"]}
    return set(order) - set(left), merged - set(left), set(json.loads((ROOT / "rules/meitou.json").read_text(encoding="utf8"))["drop"]), set(left)


def row(n, v, ports, drop):
    e, b = v["effect"], v["beaten"].get("values", 0)
    got = ", ".join(f"{k} {c}" for k, c in v["top"][:3])
    seen = f"{e} values and records of the final world are its own" + (f" ({got})" if got else "")
    if v["wins"]:
        seen += f"; {v['wins']} of {v['shared']} files in use"
    if b:
        seen += f"; {b} values set anew by later mods, first {', '.join(v['beaten']['by'])}"
    r = {"changes": v["purpose"], "engine": "none", "verdict": "keep", "why": WHY.get(v["module"], ""), "seen": seen, "source": "engine_scan, modules.json " + v["module"]}
    if n in drop:
        r.update(engine="covers", verdict="remove", why=drop[n], source="rules/meitou.json drop")
    elif n in ports:
        r.update(engine="port", verdict="port", why=f"the plugin does not run; its feature comes from the port {ports[n]}, which needs the original in the order",
                 source="CoveredMods.cs, rules/meitou.json ports")
    elif n in ports.values():
        r.update(changes="the Meitou port of " + next(k for k, p in ports.items() if p == n), engine="port", verdict="keep",
                 why="the working half of a plugin mod", source="CoveredMods.cs, rules/meitou.json ports")
    elif v["where"] == "merged":
        r["source"] += "; inside KMM_Merged"
    return r


def write():
    scan = json.loads((ROOT / "data/engine_scan.json").read_text(encoding="utf8"))
    old = json.loads(OUT.read_text(encoding="utf8")) if OUT.exists() else {"rows": {}}
    rules = json.loads((ROOT / "rules/meitou.json").read_text(encoding="utf8"))
    ports = {k: mods_cfg.port_name(w) for k, w in rules["ports"].items()}
    game, merged, drop, left = wanted()
    hand = {n: r for n, r in old["rows"].items() if r.get("by") == "hand"}
    rows, bare = {}, []
    for n in sorted(game | merged | drop, key=str.lower):
        if n in hand:
            rows[n] = hand[n]
        elif n in scan:
            rows[n] = row(n, scan[n], ports, rules["drop"])
            if rows[n]["verdict"] == "keep" and (not rows[n]["why"] or not (scan[n]["effect"] or scan[n]["wins"])):
                bare.append(n)
        else:
            bare.append(n)
    for n in sorted(set(hand) & left, key=str.lower):
        rows[n] = hand[n]
    for n, (p, pillar) in parts().items():
        rows[n] = hand.get(n) or {"changes": "see the document", "engine": "none", "verdict": "keep", "why": pillar, "source": p.relative_to(ROOT).as_posix()}
    head = {"_doc": "tools/meitou/register.py: what every mod changes, whether the engine does it, the verdict; docs/decisions/0020. Rows by hand are kept, the others are rewritten. "
                    "Mods taken out before this register: rules/excluded_mods.json.",
            "reviewed": pinned(), "date": datetime.date.today().isoformat()}
    body = ",\n".join("  " + json.dumps(n, ensure_ascii=False) + ": " + json.dumps(r, ensure_ascii=False) for n, r in rows.items())
    OUT.write_text(json.dumps(head, ensure_ascii=False, indent=1)[:-2] + ',\n "rows": {\n' + body + "\n }\n}\n", encoding="utf8", newline="\n")
    print(f"register: {len(rows)} rows, {len(hand)} by hand; undecided: {bare}")
    return 1 if bare else 0


def check():
    reg = json.loads(OUT.read_text(encoding="utf8"))
    rows, (game, merged, drop, left), bad = reg["rows"], wanted(), []
    if reg["reviewed"] != pinned():
        bad.append(f"gone through for {reg['reviewed']}, the engine is {pinned()}: read its changes, run engine_scan.py, decide, write")
    need = game | merged | drop | set(parts())
    bad += [f"{n}: no row" for n in sorted(need - set(rows))]
    bad += [f"{n}: a row without a mod" for n in sorted(set(rows) - need - left)]
    bad += [f"{n}: verdict remove, still in" for n, r in rows.items() if r["verdict"] == "remove" and n not in drop | left]
    bad += [f"{n}: out, but the verdict is {r['verdict']}" for n, r in rows.items() if n in drop | left and r["verdict"] != "remove"]
    bad += [f"{n}: {k} is empty" for n, r in rows.items() for k in ("changes", "why", "source") if not r.get(k)]
    for b in bad:
        print("ERROR:", b)
    print(f"register: {len(rows)} rows for Meitou {reg['reviewed']}, errors {len(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(write() if sys.argv[1:] == ["write"] else check())
