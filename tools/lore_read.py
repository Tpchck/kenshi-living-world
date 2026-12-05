r"""Lore reader: one query, every fact of the corpus about a faction, town, region or race. Read only.

    python -I -X utf8 tools\lore_read.py TEXT          world_ref cards (owners, residents, bar, spawns, relations,
                                                       campaigns, starts) and spoken lines of matching voices (fast)
    python -I -X utf8 tools\lore_read.py TEXT --fcs    plus, from the built world (about 10 s): faction flags, ranks,
                                                       races, legal system; race description and body numbers

Cards come from data/world_ref.json (tools/world_ref.py, rebuilt by every build). Voices come from rules/lore/diplo_lore.json
and rules/lore/faction_voices.json: what named and ordinary members of a faction say about the world and the relics.
Facts only: a line that is not printed here has no support in the data.
"""
import json
import os
import sys

sys.path.append(os.path.normpath(os.path.dirname(os.path.abspath(__file__))))
from paths import ROOT  # noqa: E402
import world_ref  # noqa: E402

FACTION_KEYS = ("offers bounties", "anti slavery", "allow slaves weapons", "heals strangers", "not real", "default relation",
                "business relations", "building cost mult", "max prosperity", "roaming population", "trustworthy")
RACE_KEYS = ("playable", "is robot", "vampiric", "gigantic", "hunger rate", "heal rate", "bleed rate", "max blood",
             "strength", "dexterity", "walk speed", "swims", "self healing")


def _json(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return json.load(f)


def voices(q):
    out = []
    d = _json("rules", "lore", "diplo_lore.json")
    v = _json("rules", "lore", "faction_voices.json")
    rows = [(e["name"], e.get("mod"), "", e) for e in d["entries"]]
    rows += [(e["name"], e.get("mod"), e.get("faction", ""), e) for e in v["named"]]
    rows += [(", ".join(e["names"]), None, e["faction"], e) for e in v["generic"]]
    for who, mod, fac, e in rows:
        if q in (who + " " + fac).casefold():
            out.append(f"VOICE {who}" + (f" [{fac}]" if fac else "") + (f" ({mod})" if mod else ""))
            for k in ("hook", "world", "relics"):
                out.append(f"  {k}: {e.get(k, '-')}")
    return out


def fcs(q):
    import gear_reach
    ctx = gear_reach.build_ctx()
    name = lambda sid: (ctx.M[sid].name if sid in ctx.M else sid)
    ok = lambda it: it.name and q in it.name.casefold() and ctx.in_game(it.sid) and not it.values.get("REMOVED")
    out, seen = [], set()
    for f in [i for i in ctx.all("FACTION") if ok(i)][:6]:
        out.append(f"FCS FACTION {f.name} ({f.sid})")
        out.append("  " + ", ".join(f"{k} {f.values[k]}" for k in FACTION_KEYS if k in f.values))
        ranks = [f.values[k] for k in sorted(f.values) if k.startswith("rank") and isinstance(f.values[k], str)]
        neg = [f.values[k] for k in sorted(f.values) if k.startswith("negative rank") and isinstance(f.values[k], str)]
        out.append("  ranks: " + (" > ".join(ranks) or "-") + "; negative: " + (" > ".join(neg) or "-"))
        for cat in ("races", "legal system", "trade culture", "biomes"):
            if f.refs.get(cat):
                out.append(f"  {cat}: " + ", ".join(name(r.target) for r in f.refs[cat][:10]))
    for r in [i for i in ctx.all("RACE") if ok(i)]:
        key = (r.name, r.values.get("description"))
        if key in seen or not r.values.get("description"):
            continue
        seen.add(key)
        out.append(f"FCS RACE {r.name} ({r.sid})")
        out.append("  " + ", ".join(f"{k} {r.values[k]:.2f}" if isinstance(r.values[k], float) else f"{k} {r.values[k]}"
                                    for k in RACE_KEYS if k in r.values))
        out.append("  description: " + r.values["description"])
    return out


def main(argv):
    args = [a for a in argv if a != "--fcs"]
    if not args:
        print(__doc__)
        return
    q = " ".join(args).casefold()
    lines = world_ref.query(_json("data", "world_ref.json"), q) + voices(q)
    if "--fcs" in argv:
        lines += fcs(q)
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1:])
