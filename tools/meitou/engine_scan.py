"""What every mod changes, set against what the Meitou engine does: the machine half of the engine register (rules/engine_register.json).

For each mod of the build (the ones merged into KMM_Merged too) data/engine_scan.json gets
- covered: the mod's entry in the engine's own table (src/Meitou.Core/Content/CoveredMods.cs): built in, or an endorsed port;
- fields: how many values it still owns in the final world, per record type and field;
- vanilla: the same, counted only where the record is the game's own: an edit of a rule of the game, the place where the engine may do it already;
- unread: the fields above whose name appears nowhere in the engine's source, so the edit does nothing on Meitou;
- files: what it ships, by extension;
- effect, top: what would be different in the final world without this one mod (values and links, new records as +TYPE), the commonest kinds;
- beaten: how many of its values a later mod sets to something else, and the two mods that do it most;
- wins, shared: resource files it ships that no later mod covers by name, and all of them.
A field name the engine builds from pieces is matched by the pieces ($"damage {part}"), a numbered one by its stem.
usage: python -I -X utf8 tools/meitou/engine_scan.py [MOD ...]   (no name: all, and the summary)
"""
import collections, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in ("tools", "tools/build", "tools/meitou"):
    sys.path.insert(0, str(ROOT / p))
import kmod, mods_cfg as meitou_cfg  # noqa: E402,E401

SRC = ROOT / "state" / "harness_src" / "src"
OUT = ROOT / "data" / "engine_scan.json"
CORE = {"gamedata.base", "Newwworld.mod", "Dialogue.mod", "rebirth.mod"}
IGNORED = {"REMOVED", "DELETED"}
RESOURCES = {".mesh", ".dds", ".png", ".jpg", ".tga", ".skeleton", ".material", ".program", ".particle", ".pu", ".os", ".compositor", ".level",
             ".xml", ".phs", ".layout", ".tif", ".dat", ".bnk", ".txt", ".hlsl", ".json", ".dll"}


def literals():
    """(exact string literals, compiled patterns of the interpolated ones) of the engine's source."""
    exact, patterns = set(), set()
    for f in SRC.rglob("*.cs"):
        if "Test" in f.parts[-2]:
            continue
        text = f.read_text(encoding="utf8", errors="replace")
        for dollar, s in re.findall(r'(\$?)"((?:[^"\\\n]|\\.)*)"', text):
            if not dollar:
                exact.add(s)
            elif "{" in s:
                bits = re.split(r"\{[^{}]*\}", s)
                if sum(len(b.strip()) for b in bits) >= 3:
                    patterns.add("^" + ".+".join(re.escape(b) for b in bits) + "$")
    return exact, [re.compile(p) for p in patterns]


def covered_table():
    """Workshop id or mod name -> what the engine's table says of it."""
    text = (SRC / "Meitou.Core" / "Content" / "CoveredMods.cs").read_text(encoding="utf8")
    cut = text.index("static readonly EndorsedPort")
    out = {}
    for setting, items in re.findall(r'new\([^;]*?"([^";]*(?:settings|page))"\s*,\s*\[(.*?)\]\);', text[:cut], re.S):
        for i in re.findall(r"new\((\d{8,})", items):
            out[i] = "built in: " + setting
    for items, port, pid in re.findall(r'\[((?:new\(\d+[^\]]*?)?)\],\s*"([^"]+)",\s*(?:null|"[^"]*"),\s*(\d+)', text[cut:], re.S):
        for i in re.findall(r"new\((\d{8,})", items):
            out.setdefault(i, f"port: {port} ({pid})")   # the endorsed port stands before the alternatives
    return out


def layers():
    import ctx
    lo, van, base, wh = ctx.load()
    ids = {x["file"]: str(x["id"]) for k in ("base", "wh", "extra") for x in lo.get(k, [])}
    out = [(n, m, None) for n, m, _ in van]
    folders = meitou_cfg.folders()
    out += [(n, m, folders.get(n)) for n, m, _ in base + wh]
    order = (ROOT / "build" / "meitou_mods.cfg").read_text(encoding="utf8").split("\n")
    have = {n for n, _, _ in out}
    for n in (x.strip() for x in order):
        if n and n not in have and n != "KMM_Merged.mod" and n in folders:
            out.append((n, kmod.read(folders[n] / n, strict=False), folders[n]))
            ids.setdefault(n, folders[n].name if folders[n].name.isdigit() else "")
    return out, ids, set(order)


def effects(act):
    """mod -> (effect, top, beaten, wins, shared) over the active layers in load order (the docstring of the module)."""
    first, hist = {}, collections.defaultdict(list)
    for i, (_, m, _) in enumerate(act):
        for it in m.items if m else ():
            first.setdefault(it.sid, (i, it.type_name))
            for k, v in it.values.items():
                hist[it.sid, k].append((i, round(v, 5) if isinstance(v, float) else v))
            for c, refs in it.refs.items():
                for r in refs:
                    hist[it.sid, "@" + c, r.target].append((i, repr(r)))
            if it.instances:
                hist[it.sid, "#instances"].append((i, repr(it.instances)))
    gone = {k[0] for k, h in hist.items() if k[1] == "REMOVED" and h[-1][1]}
    need, beaten = [collections.Counter() for _ in act], [collections.Counter() for _ in act]
    for sid, (i, kind) in first.items():
        if sid not in gone:
            need[i]["+" + kind] += 1
    for k, h in hist.items():
        (i, v), (at, kind) = h[-1], first[k[0]]
        for j, w in h[:-1]:
            if w != v:
                beaten[j][act[i][0]] += 1
        if at != i and (k[0] not in gone or k[1] == "REMOVED") and (len(h) == 1 or h[-2][1] != v):
            need[i][kind + "." + k[1]] += 1
    ships = collections.defaultdict(list)
    for i, (_, _, d) in enumerate(act):
        for f in d.rglob("*") if d else ():
            if f.is_file() and f.suffix.lower() in RESOURCES:
                ships[f.name.lower()].append(i)
    wins, shared = collections.Counter(h[-1] for h in ships.values()), collections.Counter(i for h in ships.values() for i in set(h))
    return {n: (sum(need[i].values()), need[i].most_common(5), {"values": sum(beaten[i].values()), "by": [b for b, _ in beaten[i].most_common(2)]},
                wins[i], shared[i]) for i, (n, _, _) in enumerate(act)}


def scan():
    exact, patterns = literals()
    known = {}

    def read_by_engine(field):
        if field not in known:
            stem = re.sub(r"\s?\d+$", "", field)   # a numbered field is read in a loop: "text" + i
            known[field] = any(w in exact or w + " " in exact for w in (field, stem)) or any(p.match(field) for p in patterns)
        return known[field]

    table, (stack, ids, order) = covered_table(), layers()
    born, owner = {}, {}
    for i, (_, m, _) in enumerate(stack):
        for it in m.items if m else ():
            born.setdefault(it.sid, (i, it.type_name))
            for k, v in it.values.items():
                if k not in IGNORED:
                    owner[it.sid, k] = i
            for c, refs in it.refs.items():
                for r in refs:
                    owner[it.sid, "@" + c, r.target] = i
            if it.instances:
                owner[it.sid, "#instances"] = i
    fields = [collections.Counter() for _ in stack]
    vanilla = [collections.Counter() for _ in stack]
    for key, i in owner.items():
        at, kind = born[key[0]]
        name = f"{kind}.{key[1]}"
        fields[i][name] += 1
        if stack[at][0] in CORE:
            vanilla[i][name] += 1
    merged = {s["name"] for s in json.loads((ROOT / "rules" / "merged_manifest.json").read_text(encoding="utf8")).get("sources", [])}
    modules = json.loads((ROOT / "rules" / "modules.json").read_text(encoding="utf8"))["mods"]
    effect = effects([t for t in stack if t[0] in CORE or t[0] in order or t[0] in merged])
    out = {}
    for i, (n, m, d) in enumerate(stack):
        if n in CORE:
            continue
        e = effect.get(n, (0, [], {}, 0, 0))
        files = collections.Counter(f.suffix.lower() for f in d.rglob("*") if f.is_file()) if d else {}
        unread = {k: v for k, v in fields[i].items() if k.split(".", 1)[1][:1] != "#" and not read_by_engine(k.split(".", 1)[1].lstrip("@"))}
        row = modules.get(n, {})
        out[n] = {"id": ids.get(n, ""), "where": "merged" if n in merged else "loaded" if n in order else "dropped",
                  "module": row.get("module", ""), "purpose": row.get("purpose", ""), "covered": table.get(ids.get(n, ""), ""),
                  "records": len(m.items) if m else 0, "fields": dict(fields[i].most_common()), "vanilla": dict(vanilla[i].most_common()),
                  "unread": unread, "files": dict(files), "effect": e[0], "top": e[1], "beaten": e[2], "wins": e[3], "shared": e[4]}
    return out


def main(argv):
    if argv:
        data = json.loads(OUT.read_text(encoding="utf8"))
        for n in argv:
            print(json.dumps({n: data.get(n)}, ensure_ascii=False, indent=1))
        return 0
    data = scan()
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf8", newline="\n")
    print(f"{OUT}: {len(data)} mods:", dict(collections.Counter(r["where"] for r in data.values())))
    print("own nothing in the final world:", [n for n, r in data.items() if r["records"] and not r["fields"]])
    print("nothing the engine reads:", [n for n, r in data.items() if r["fields"] and len(r["unread"]) == len(r["fields"])])
    total = collections.Counter()
    for r in data.values():
        total.update(r["unread"])
    print("fields the engine never names:", total.most_common(120))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
