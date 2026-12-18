"""Build invariant: every FACTION_CAMPAIGN of our mods (build/KMM_*/KMM_*.mod) has a start the engine can reach.

A campaign that nothing starts is empty data (wave 2, 2026-11-18: the first gang hunts and the revenge campaigns for a player
with no base). Starts, as fcs.def describes them:
  territorial   "territorial triggers" + "chance per day" > 0 + listed in a FACTION "campaigns" (needs a player base in range);
  dialogue      a DIALOGUE_LINE "trigger campaign" whose DIALOGUE (directly or through parent lines) sits in a DIALOGUE_PACKAGE;
  death         a CHARACTER "death triggers";
  director      asked for by id from the code mod: listed for a faction in build/KMM_Conductor/campaigns.json, the list
                DirectorFeature reads (decision 0019);
  chain         "victory trigger" / "loss trigger" of another campaign that is started itself (a vanilla one counts as started).
Only our mods can point at our campaigns (their sids are ours), so only they are read.
python -I -X utf8 tools/build/campaign_starts.py  -> exit 1 and the list of campaigns without a start."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import glob
import json
import os
import sys

sys.path.insert(0, (KMM_ROOT + r"\tools"))
import kmod  # noqa: E402

ROOT = KMM_ROOT


def live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def director_lists():
    """The campaigns the code mod's director may ask for: the assault lists of the factions."""
    try:
        with open(os.path.join(ROOT, "build", "KMM_Conductor", "campaigns.json"), encoding="utf-8") as f:
            factions = json.load(f).get("factions") or {}
    except (OSError, ValueError):
        return set()
    return {c for f in factions.values() for c in f.get("assault", [])}


def main():
    items = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "build", "KMM_*", "KMM_*.mod"))):
        for it in kmod.read(f).items:
            if it.sid in items:   # a later delta of the same record: refs add up
                for k, v in it.refs.items():
                    items[it.sid].refs.setdefault(k, []).extend(v)
                items[it.sid].values.update(it.values)
            else:
                items[it.sid] = it
    tn = lambda it: kmod.type_name(it.type)   # noqa: E731
    camps = {s: it for s, it in items.items() if tn(it) == "FACTION_CAMPAIGN" and it.change == kmod.CHANGE_NEW
             and "asleep" not in (it.values.get("notes") or "")}   # asleep: kept for the save's sids, on no faction, nothing starts it
    listed = {r.target for it in items.values() if tn(it) == "FACTION" for r in live(it.refs.get("campaigns", []))}
    attached = {r.target for it in items.values() if tn(it) == "DIALOGUE_PACKAGE" for r in live(it.refs.get("dialogs", []))}
    parent = {}
    for it in items.values():
        if tn(it) in ("DIALOGUE", "DIALOGUE_LINE"):
            for r in live(it.refs.get("lines", [])):
                parent.setdefault(r.target, it.sid)

    def reached_line(sid):
        seen = 0
        while sid in parent and seen < 50:
            sid = parent[sid]
            seen += 1
        if sid in attached:
            return True
        root = items.get(sid)   # a line of the base game or of a third-party mod sits in its own attached dialogue: only our new roots need a package
        return root is None or root.change != kmod.CHANGE_NEW

    start = {}
    for s, c in camps.items():
        v = c.values
        if v.get("territorial triggers") and float(v.get("chance per day") or 0) > 0 and s in listed:
            start[s] = "territorial"
    for s, c in camps.items():   # an ally campaign (vanilla "Slave raid" format) is started by the engine's ally trigger, no line needed
        if c.refs.get("trigger player ally") and float(c.values.get("chance per day") or 0) > 0 and s in listed:
            start.setdefault(s, "ally")
    for it in items.values():
        if tn(it) == "DIALOGUE_LINE":
            for r in live(it.refs.get("trigger campaign", [])):
                if r.target in camps and r.v2 > 0 and reached_line(it.sid):
                    start.setdefault(r.target, "dialogue")
        elif tn(it) == "CHARACTER":
            for r in live(it.refs.get("death triggers", [])):
                if r.target in camps:
                    start.setdefault(r.target, "death")
    for s0, it in items.items():   # vanilla campaigns changed by our mods count as started
        if tn(it) == "FACTION_CAMPAIGN" and s0 not in camps:
            for cat in ("victory trigger", "loss trigger"):
                for r in live(it.refs.get(cat, [])):
                    if r.target in camps and r.v2 > 0:
                        start.setdefault(r.target, "chain")
    for s in director_lists():
        if s in camps:
            start.setdefault(s, "director")
    grew = True
    while grew:
        grew = False
        for s, c in camps.items():
            if s not in start:
                continue
            for cat in ("victory trigger", "loss trigger"):
                for r in live(c.refs.get(cat, [])):
                    if r.target in camps and r.target not in start and r.v2 > 0:
                        start[r.target] = "chain"
                        grew = True
    dead = sorted((c.name or s) + " [" + s + "]" for s, c in camps.items() if s not in start)
    kinds = {}
    for k in start.values():
        kinds[k] = kinds.get(k, 0) + 1
    print(f"campaign_starts: {len(camps)} KMM campaigns, started by {dict(sorted(kinds.items()))}")
    if dead:
        print(f"campaign_starts: FAIL, {len(dead)} without a start: " + "; ".join(dead[:10]))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
