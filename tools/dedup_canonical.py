"""Generator of rules/dedup_canonical.json (DEDUP-POOLS, docs/history.md).
python -I -X utf8 tools/dedup_canonical.py
Takes wardrobe catalog items (data/catalog.json: ARMOUR and CONTAINER backpacks), reads the final state of the records
of the mod chain (without KMM_*, order as in the mods.cfg generator) and builds:
  clone_groups: exact clones (same strings, numbers and references; name/description/price/icon do not matter, as in dedup_report.py);
                canon = the "cleanest" name (no brackets or colour marks), the rest are clones.
  families:     recolour families: the same name without a colour mark in brackets (Name (Black)/(Blue)/[colored]/[dyed]),
                the same catalog type and slot; members are representatives of clone groups, each with a colour.
Foreign records are not changed. The wardrobe stream counts a group/family as one item (weight 1)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), ".")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import collections
import json
import os
import re
import sys

ROOT = KMM_ROOT
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
sys.path.insert(0, os.path.join(ROOT, "tools", "build"))
import kmod  # noqa: E402
import mods_cfg as M  # noqa: E402

OUT = os.path.join(ROOT, "rules", "dedup_canonical.json")
COLORS = ("black white gray grey red blue green yellow brown purple orange pink gold golden silver tan beige cyan teal navy crimson "
          "violet maroon olive khaki cream ivory bronze copper dark light pale pure bright").split()
TAGS = ("colored coloured dyed dyeable painted alt style variant recolor recolour color colour").split()
WORDS = set(COLORS) | set(TAGS)
PURE = set(COLORS) - set("dark light pale pure bright".split())
BR = re.compile(r"\s*[\(\[]([^\)\]]*)[\)\]]")


def split_name(name):
    """(base name without colour marks, colour/mark or '')."""
    tags = []

    def sub(m):
        words = re.findall(r"[a-z]+", m.group(1).lower())
        if words and all(w in WORDS for w in words):
            tags.append(" ".join(words))
            return ""
        return m.group(0)
    base = re.sub(r"\s+", " ", BR.sub(sub, name or "").strip())
    m = re.match(r"^(.+\S)\s+([A-Za-z]+)$", base)   # "SS Armor green": the colour is the last word
    if m and m.group(2).lower() in PURE and not tags:
        base, tags = m.group(1), [m.group(2).lower()]
    else:
        m1 = re.match(r"^([A-Za-z]+)\s+(.+\S)$", base)  # "Red Soul Grog", "Black Bandana": the colour is the first word
        if m1 and m1.group(1).lower() in PURE and not tags:
            base, tags = m1.group(2), [m1.group(1).lower()]
    return base.rstrip(" -").lower(), (tags[0] if tags else "")


def clean_rank(name, pos):
    base, tag = split_name(name)
    return (bool(re.search(r"[\(\[]", name or "")), bool(tag), len(name or ""), pos)


def main():
    cat = json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]
    want = {x["sid"]: x for x in cat if x["type"] in ("ARMOUR", "CONTAINER", "WEAPON", "CROSSBOW")}
    lines = M.generate()
    paths = M.mod_paths()
    chain = [os.path.join(M.GAME, "data", c) for c in ("gamedata.base", "rebirth.mod", "Newwworld.mod", "Dialogue.mod")]
    chain += [paths[l] for l in lines if l in paths and not l.startswith("KMM_")]
    merged = kmod.load_chain(chain)
    sigs = collections.defaultdict(list)
    for pos, sid in enumerate(want):
        it = merged.get(sid)
        if it is None:
            continue
        v = it.values
        sig = (it.type_name,
               tuple(sorted((k, str(x).lower().replace("\\", "/")) for k, x in v.items()
                            if isinstance(x, str) and k not in ("description", "name", "class name") and x)),
               tuple(sorted((k, round(x, 3) if isinstance(x, float) else x) for k, x in v.items()
                            if isinstance(x, (int, float)) and not isinstance(x, bool) and k != "value" and "icon" not in k)),
               tuple(sorted((c, tuple(sorted(r.target for r in rs))) for c, rs in it.refs.items())))
        sigs[sig].append((sid, pos))
    clone_groups, canon_of = [], {}
    for lst in sigs.values():
        if len(lst) < 2:
            continue
        lst.sort(key=lambda t: clean_rank(want[t[0]]["name"], t[1]))
        canon = lst[0][0]
        clone_groups.append({"canon": canon, "name": want[canon]["name"], "clones": [t[0] for t in lst[1:]]})
        for t in lst[1:]:
            canon_of[t[0]] = canon

    # references for picking the canon among identical names (same-name rules)
    in_refs = collections.Counter()
    for it in merged.values():
        for cat_name, rs in it.refs.items():
            for r in rs:
                if r.target in want:
                    in_refs[r.target] += 1

    sn_groups = collections.defaultdict(list)
    for sid in [s for s in want if s not in canon_of and s in merged]:
        it = merged[sid]
        nm = (it.name or "").strip()
        norm = re.sub(r"[^\w]+", " ", nm.lower(), flags=re.UNICODE).strip()
        if len(norm) >= 4:
            sn_groups[(it.type_name, norm)].append(sid)

    for (t, norm), sids in sorted(sn_groups.items()):
        if len(sids) < 2:
            continue
        sids.sort(key=lambda s: (-in_refs[s], clean_rank(merged[s].name, 0)))
        canon = sids[0]
        clones = sids[1:]
        clone_groups.append({"canon": canon, "name": want[canon]["name"], "clones": clones})
        for c in clones:
            canon_of[c] = canon

    clone_groups.sort(key=lambda g: g["canon"])
    # families: entities = representatives (the clone group's canon or a single item)
    ents = [sid for sid in want if sid not in canon_of and sid in merged]
    fam = collections.defaultdict(list)
    for sid in ents:
        x = want[sid]
        base, tag = split_name(x["name"])
        if base:
            fam[(x["type"], x["group"], base)].append((sid, tag))
    families = []
    for (t, g, base), mem in sorted(fam.items()):
        if len(mem) < 2 or not any(tag for _, tag in mem):
            continue
        families.append({"key": f"{g}|{base}", "members": [{"sid": s, "color": tag} for s, tag in sorted(mem)]})
    out = {"_doc": "Generated by tools/dedup_canonical.py (do not edit by hand). clone_groups: exact clones, the wardrobe stream takes canon; "
                   "families: recolours, the stream counts a family as one item (weight 1) and picks the colour inside it.",
           "stats": {"catalog_items": len(want), "clone_groups": len(clone_groups), "clones": len(canon_of),
                     "families": len(families), "family_members": sum(len(f["members"]) for f in families)},
           "clone_groups": clone_groups, "families": families}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(out["stats"])
    big = sorted(clone_groups, key=lambda g: -len(g["clones"]))[:8]
    print("largest clone groups:", [(g["name"], len(g["clones"]) + 1) for g in big])
    print("largest families:", [(f["key"], len(f["members"])) for f in sorted(families, key=lambda f: -len(f["members"]))[:8]])


if __name__ == "__main__":
    main()
