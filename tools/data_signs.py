r"""Data signs from saves (read only): passive signs of the data work, one line each (seen / not seen / cannot read),
and growth of the player's squad and the rival squads against the earliest save of the same campaign.

python -I -X utf8 tools\data_signs.py [save name]      default: the newest save

Signs come from the wave A table of docs/ideas/synthesis.md and the "Passive sign" text of docs/modules/data.
A new sign is one row of ROWS. Records are matched by sid, "A-B@file.mod" is a range of sids. A save made before a
record was built cannot hold it: "not seen" is the expected answer there."""
import collections
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kmod  # noqa: E402
import save_diff  # noqa: E402
import save_report  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAYER = "204-gamedata.base"
IN_CAGE = 2   # Character::inSomething IN_PRISON (docs/engine/characters.md)
FIX = "@KMM_Fix.mod"

# (id, kind, records, what is read). Kinds are the functions k_<kind> below; "none" holds the reason instead of records.
ROWS = [
    ("A01", "town", ("Okran's Fist", "Rebirth", "Meridin", "Watchtower", "Bad Teeth"), "override town after a fallen seat"),
    ("A02", "squad", ["7276-Band of Exiles.mod"], "Ilya and Kimura squad"),
    ("A03", "zone", (["797000-797005" + FIX], ["faction:Slave Traders"]), "anti-slaver patrol and slavers in one zone"),
    ("A04", "zone", (["797100-797100" + FIX, "797102-797102" + FIX], ["797101-797101" + FIX, "797103-797103" + FIX]),
     "both war bands in one zone (last defeater is not read)"),
    ("A05", "squad", ["797200-797299" + FIX], "squads gated by a fallen leader"),
    ("A06", "none", "no rows or record names of this work in the build", "peer bands in two places"),
    ("A07", "wanted", ["1536636-Bounties Galore.mod", "1536772-Bounties Galore.mod"], "Galore target wanted, carried or caged"),
    ("A07 poster", "item", ["799100-799101" + FIX], "added wanted poster"),
    ("A08", "caged", ["95766-rebirth.mod", "799000-799000" + FIX], "bountied captain in a cage"),
    ("A09", "none", "limbs from this work look the same in a save as older ones", "veterans with limbs in bars"),
    ("A10", "none", "needs a fallen boss and two saves after it", "no new trader squads of a fallen boss"),
    ("A11", "item", ["161-TEXT TEXTURE.mod", "1610-TEXT TEXTURE.mod", "3110-TEXT TEXTURE.mod"],
     "restored blueprint (a save made before the work may hold one from an older carrier)"),
    ("A12", "none", "the places are chosen at build time; only the build report names them", "squads far from their home fort"),
    ("A13", "none", "vanilla herd templates count too; the added regions are in the build only", "returned herds"),
    ("A14", "money", ["800000-800001" + FIX], "road tax collectors with cats, away from towns"),
    ("A15", "none", "shop shelves are not tied to a town by this reader", "metal in mine town restock"),
    ("A16", "squad_in", (["1532651-__world reactions.mod", "1412-gamedata.base"], ("Bast", "Arm of Okran")),
     "inquisitors in the Bast or Arm of Okran"),
    ("A17", "item", ["5007812-Oni.mod", "5007813-Oni.mod"], "Oni heads"),
    ("A18", "none", "the sign is in the build report", "campaign reachability audit"),
    ("A19", "none", "no record names yet", "successor town squads"),
    ("road hunters", "package", ["793000-793099" + FIX], "squad on a road hunters package"),
    ("road captive", "captive", None, "bountied captive carried or caged away from towns, bandaged"),
]


def matcher(records):
    exact, ranges = set(), []
    for r in records:
        m = re.match(r"(\d+)-(\d+)@(.+)$", r)
        if m:
            ranges.append((int(m.group(1)), int(m.group(2)), m.group(3)))
        else:
            exact.add(r)

    def hit(sid):
        sid = str(sid or "")
        if sid in exact:
            return True
        n, _, f = sid.partition("-")
        return n.isdigit() and any(a <= int(n) <= b and f == mod for a, b, mod in ranges)
    return hit


class World:
    """One save: platoons and towns from quick.save, characters and items from platoon files."""

    def __init__(self, save_dir, town_coords=()):
        s = save_diff.Save(save_dir)
        self.dir, self.name = s.dir, os.path.basename(os.path.normpath(s.dir))
        self.plat, self.town, self.coords = s.plat, s.town, list(town_coords)
        self.chars, self.items, self.unread = [], [], 0
        for path in glob.glob(os.path.join(glob.escape(self.dir), "platoon", "*.platoon")):
            key = os.path.splitext(os.path.basename(path))[0]
            try:
                m = kmod.read(path, strict=False)
            except Exception:
                self.unread += 1
                continue
            by = m.by_sid()
            self.items += [(key, i.values.get("base data sid")) for i in m.items if i.type_name == "INVENTORY_ITEM_STATE"]
            for col in (i for i in m.items if i.type_name == "INSTANCE_COLLECTION"):
                for inst in col.instances:
                    part = {by[x].type_name: by[x] for x in inst.states if x in by}
                    ch = part.get("GAMESTATE_CHARACTER")
                    if ch is not None:
                        self.chars.append(Char(key, inst.target, ch, part.get("MEDICAL_STATE"), part.get("STATS")))

    def faction(self, key):
        p = self.plat.get(key)
        return p.values.get("faction stringID") if p else None

    def zone(self, key):
        p = self.plat.get(key)
        return str(p.values.get("map area name") or "") if p else ""

    def away(self, key):
        """True / False: outside every town radius; None when there are no town coordinates or no position."""
        p = self.plat.get(key)
        pos = p.values.get("position") if p else None
        if not self.coords or not pos:
            return None
        return all((pos[0] - x) ** 2 + (pos[2] - z) ** 2 > r * r for x, z, r, _ in self.coords)

    def squads(self, records):
        factions = {r[8:] for r in records if r.startswith("faction:")}
        hit = matcher([r for r in records if not r.startswith("faction:")])
        return [k for k, p in self.plat.items() if hit(p.values.get("squad template"))
                or (p.values.get("faction name") in factions and not p.values.get("is resident"))]

    def carried(self):
        return {(c.v.get("carryingS"), c.v.get("carryingCS")) for c in self.chars if c.v.get("carrying")}


class Char:
    def __init__(self, platoon, template, ch, med, stats):
        self.platoon, self.template, self.v = platoon, template, ch.values
        self.med = med.values if med else {}
        self.stats = stats.values if stats else {}
        self.name = str(self.v.get("name") or "?")
        self.id = (self.v.get("handleS"), self.v.get("handleCS"))
        self.bounty = max((self.v.get(f"amount{i}") or 0 for i in range(3)), default=0)
        self.caged = self.v.get("in something") == IN_CAGE

    def bandaged(self):
        return any((self.med.get(f"bandage{i}") or 0) > 0 for i in range(7))


def _found(found, tail=""):
    if not found:
        return "not seen", tail
    return "seen", f"x{len(found)}, e.g. {found[0]}"


def k_squad(w, rec):
    return _found([f"{k} ({w.zone(k) or '?'})" for k in w.squads(rec)])


def k_squad_in(w, rec):
    squads, zones = rec
    have = w.squads(squads)
    got = [f"{k} ({w.zone(k)})" for k in have if any(z.lower() in w.zone(k).lower() for z in zones)]
    return _found(got, f"{len(have)} such squads elsewhere" if have else "")


def k_zone(w, rec):
    a, b = ({w.zone(k): k for k in w.squads(side) if w.zone(k)} for side in rec)
    return _found([f"{z}: {a[z]} + {b[z]}" for z in sorted(set(a) & set(b))], f"squads: {len(a)} and {len(b)} zones")


def k_package(w, rec):
    hit = matcher(rec)
    return _found([k for k, p in w.plat.items() if hit(p.values.get("currentPackage"))])


def k_money(w, rec):
    rich = [k for k in w.squads(rec) if (w.plat[k].values.get("money") or 0) > 0]
    if rich and not w.coords:
        return "cannot read", f"x{len(rich)} with cats, but no town coordinates (data/runtime/conductor_world.json)"
    return _found([f"{k} c.{w.plat[k].values.get('money')}" for k in rich if w.away(k)], f"with cats: {len(rich)}")


def k_item(w, rec):
    hit = matcher(rec)
    return _found([k for k, sid in w.items if hit(sid)])


def k_town(w, names):
    got = [f"{save_diff.town_name(t)} -> {t.values.get('replacementTown')}" for t in w.town.values()
           if t.values.get("replacementTown") and save_diff.town_name(t).startswith(tuple(names))]
    return _found(got)


def k_wanted(w, rec):
    hit, carried = matcher(rec), w.carried()
    there = [c for c in w.chars if hit(c.template)]
    got = [f"{c.name} c.{c.bounty}{' caged' if c.caged else ''}{' carried' if c.id in carried else ''}"
           for c in there if c.bounty or c.caged or c.id in carried]
    return _found(got, f"such characters: {len(there)}")


def k_caged(w, rec):
    hit = matcher(rec)
    there = [c for c in w.chars if hit(c.template) and c.bounty]
    return _found([f"{c.name} c.{c.bounty} in {c.platoon}" for c in there if c.caged], f"bountied, free: {len(there)}")


def k_captive(w, _rec):
    carried = w.carried()
    held = [c for c in w.chars if c.bounty and (c.caged or c.id in carried) and w.faction(c.platoon) != PLAYER]
    if held and not w.coords:
        return "cannot read", f"x{len(held)} held, but no town coordinates (data/runtime/conductor_world.json)"
    return _found([f"{c.name} in {c.platoon}" for c in held if w.away(c.platoon) and c.bandaged()], f"held anywhere: {len(held)}")


def sign_lines(w, rows=ROWS):
    out = []
    for rid, kind, rec, what in rows:
        if kind == "none":
            state, why = "cannot read", rec
        else:
            try:
                state, why = globals()["k_" + kind](w, rec)
            except Exception as e:
                state, why = "cannot read", f"{type(e).__name__}: {e}"
        out.append(f"{rid} {what}: {state}" + (f" ({why})" if why else ""))
    return out


# ---- growth ----
SKILLS = (("combat", ("attack", "defence", "dodge")), ("strength", ("strength",)), ("toughness", ("toughness2",)))


def mean(chars, keys):
    vals = [c.stats[k] for c in chars for k in keys if isinstance(c.stats.get(k), (int, float))]
    return sum(vals) / len(vals) if vals else None


def player(w):
    return [c for c in w.chars if w.faction(c.platoon) == PLAYER or c.platoon.startswith("Nameless")]


def campaign(chars):
    """handleCS of the player's characters stays the same through one campaign."""
    return {c.id[1] for c in chars if c.id[1] is not None}


def earlier_save(w, root=None):
    """Oldest save of the same campaign written before this one (the widest window), or None."""
    root = root or save_report.SAVES
    mine, now = campaign(player(w)), os.path.getmtime(os.path.join(w.dir, "quick.save"))
    older = []
    for d in glob.glob(os.path.join(glob.escape(root), "*")):
        q = os.path.join(d, "quick.save")
        if os.path.basename(d) != "KMM_SMOKE" and os.path.isfile(q) and os.path.getmtime(q) < now:
            older.append((os.path.getmtime(q), d))
    for _, d in sorted(older):
        ids = set()
        for p in glob.glob(os.path.join(glob.escape(d), "platoon", "Nameless*.platoon")):
            try:
                ids |= {i.values.get("handleCS") for i in kmod.read(p, strict=False).items if i.type_name == "GAMESTATE_CHARACTER"}
            except Exception:
                pass
        if mine & ids:
            return d
    return None


def rival_names():
    try:
        r = json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8"))["rivals"]
        return {k: re.sub(r"\s*\([^)]*[^ -~][^)]*\)", "", v) for k, v in {**r["prospectors"], **r["wanderers"]}.items()}
    except (OSError, KeyError, ValueError):
        return {}


def _growth(label, new, old):
    """One line; skills are compared over the characters present in both saves."""
    before = {c.id: c for c in old}
    both = [c for c in new if c.id in before]
    parts = []
    for title, keys in SKILLS:
        a, b = mean([before[c.id] for c in both], keys), mean(both, keys)
        if a is not None and b is not None:
            parts.append(f"{title} {a:.1f} -> {b:.1f} ({b - a:+.1f})")
    if not parts:
        return f"  {label}: cannot read (no common fighters with stats; now {len(new)}, before {len(old)})"
    return f"  {label}: fighters {len(old)} -> {len(new)}, same {len(both)}: " + ", ".join(parts)


def growth_lines(w, old, rivals, cap=8):
    out = [_growth("player squad", player(w), player(old))]
    groups = []
    for sid, label in rivals.items():
        now, was = ([c for k in x.squads([sid]) for c in x.chars if c.platoon == k] for x in (w, old))
        same = len({c.id for c in now} & {c.id for c in was})
        if now:
            groups.append((same, label, now, was))
    groups.sort(key=lambda g: (-g[0], g[1]))
    common = [g for g in groups if g[0]]
    out += [_growth("rival " + g[1], g[2], g[3]) for g in common[:cap]]
    out.append(f"  rival squad kinds in the newest save: {len(groups)}, with fighters also in the earlier one: {len(common)}")
    return out


def report(save_dir=None, town_coords=(), root=None):
    d = save_dir or save_report.latest_save()
    if not d:
        return ["data signs: cannot read (no save)"]
    try:
        w = World(d, town_coords)
    except Exception as e:
        return [f"data signs: cannot read ({os.path.basename(d)}: {type(e).__name__}: {e})"]
    out = [f"save {w.name}: squads {len(w.plat)}, towns {len(w.town)}, characters {len(w.chars)}"
           + (f", unreadable platoon files {w.unread}" if w.unread else "")]
    out += sign_lines(w)
    try:
        prev = earlier_save(w, root)
        if not prev:
            out.append("growth: cannot read (no earlier save of this campaign)")
        else:
            old = World(prev)
            out.append(f"growth {old.name} -> {w.name}:")
            out += growth_lines(w, old, rival_names())
    except Exception as e:
        out.append(f"growth: cannot read ({type(e).__name__}: {e})")
    return out


def _load_town_coords():
    """[(x, z, radius, name)] of the towns of data/runtime/conductor_world.json; [] when it is not built."""
    try:
        data = json.load(open(os.path.join(ROOT, "data", "runtime", "conductor_world.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [(float(t["x"]), float(t["z"]), float(t.get("r") or 1500.0), str(t.get("name") or ""))
            for t in (data.get("town_info") or {}).values() if isinstance(t, dict) and t.get("x") is not None and t.get("z") is not None]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    d = os.path.join(save_report.SAVES, sys.argv[1]) if len(sys.argv) > 1 else None
    print("\n".join(report(d, _load_town_coords())))


if __name__ == "__main__":
    main()
