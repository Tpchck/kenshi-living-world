"""T10 (IF12): one short English line on the tooltip of faction gear, who makes and who wears the piece.
Rules: rules/streams/elite.json "item_text" (switch `enabled`). Runs inside the ELITE stream (elite.build).
Source: data/catalog.json (tools/catalog.py): `lore_group` "culture:<faction>" = the culture makes the piece (profile "makes" of the
wardrobe map), `worn_by` = characters of the build that wear it, counted per faction. The vanilla text is kept, the line is appended.
Only ARMOUR, WEAPON and CROSSBOW of the types list, with at least `min_wearers` wearers in the build; the line names at most `max_factions`
factions that hold at least `min_share` of the wearers, never the generic ones (`generic_rx`). A description that is not plain ASCII is left
to the fix stream's English pass (counter item_text_skip_foreign). The catalog is a snapshot of the mods on disk: after a later
wardrobe change the line may lag until `python tools/catalog.py` is run.
Counters: item_text_lines, item_text_made, item_text_worn, item_text_skip_foreign / _skip_have / _skip_few / _skip_missing."""
import json
import os
import re
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_root = os.path.normpath(os.path.join(_here, "..", ".."))
sys.path.insert(0, os.path.join(_root, "tools"))
from paths import ROOT  # noqa: E402


def _names(fs):
    fs = list(fs)
    return fs[0] if len(fs) == 1 else ", ".join(fs[:-1]) + " and " + fs[-1]


def line_for(c, R, generic, skip):
    """The appended sentence(s) for a catalog row, or None."""
    wb = {f: n for f, n in (c.get("worn_by") or {}).items() if f.isascii() and not skip.search(f)}
    tot = sum(wb.values())
    parts = []
    lg = c.get("lore_group") or ""
    if lg.startswith("culture:") and lg[8:].isascii():
        parts.append("Craft of %s." % (("the " + lg[12:]) if lg[8:].startswith("The ") else lg[8:]))
    pick = [f for f, n in sorted(wb.items(), key=lambda kv: (-kv[1], kv[0]))
            if not generic.search(f) and n >= R["min_share"] * tot][:R["max_factions"]]
    if tot >= R["min_wearers"] and pick:
        parts.append("Worn by %s." % _names(pick))
    return " ".join(parts) or None


def apply(ctx, s, R):
    if not R.get("enabled"):
        return
    M = ctx.M
    cat = json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]
    generic = re.compile(R["generic_rx"], re.I)
    skip = re.compile(R["skip_rx"], re.I)
    types = set(R["types"])
    for c in cat:
        if c["type"] not in types:
            continue
        it = M.get(c["sid"])
        if it is None or it.type_name != c["type"] or not ctx.in_game(c["sid"]) or it.values.get("REMOVED"):
            s.report["item_text_skip_missing"] += 1
            continue
        ln = line_for(c, R, generic, skip)
        if not ln:
            s.report["item_text_skip_few"] += 1
            continue
        old = str(it.values.get("description") or "")
        if ("Worn by " in old) or ("Craft of " in old):
            s.report["item_text_skip_have"] += 1
            continue
        if not old.isascii():
            s.report["item_text_skip_foreign"] += 1
            continue
        new = (old.rstrip() + " " + ln) if old.strip() else ln
        if s.change(c["sid"], values={"description": new}) is not None:
            s.report["item_text_lines"] += 1
            s.report["item_text_made"] += ln.startswith("Craft")
            s.report["item_text_worn"] += "Worn by" in ln
