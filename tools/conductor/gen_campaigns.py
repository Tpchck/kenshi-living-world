"""Generator of campaigns.json for KMM_Conductor (native engine campaigns FACTION_CAMPAIGN, FactionWarMgr:triggerCampaign).
Run: python -I -X utf8 tools/conductor/gen_campaigns.py   (loads Ctx, ~minutes; does not touch the game)
Data (checked against the records): FACTION_CAMPAIGN has no explicit ASSAULT/CONQUER/DEFEND type and no preparation time (minTime/maxTime
is set by the caller). It has: is hostile, target characters, territorial triggers, chance per day, range near/far, num forces, target tech level,
travel speed, refs pt1/pt2/retreat/victory AI (AI packages of the phases), squads to use, world state, inherits from, loss/victory trigger.
Owners: FACTION.campaigns -> campaigns (+ campaign.faction override).
The kind is derived from the fields:
  reinforce - is hostile = false (reinforcement/defence: name Ally/protect/defend or no visit marks);
  visit     - is hostile = false and name Visit/Merchant/Tax/Tribute/Trader/Caravan (visits, not combat);
  hunt      - hostile + target characters (hunting the player's characters: not suitable for our column);
  raid      - hostile, self-starting (chance per day > 0) on a territory/town;
  assault   - hostile, not self-starting (started by dialogue/script) - suitable for triggerCampaign at the conductor's decision.
Templates 'BASE...' without an owner go into the shared base pool."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
from paths import write_json  # noqa: E402  (T-015: whole-file JSON writes)
import collections
import json
import os
import re
import sys

sys.path.insert(0, (KMM_ROOT + r"\tools"))
sys.path.insert(0, (KMM_ROOT + r"\tools\build"))
ROOT = KMM_ROOT
OUT = os.path.join(ROOT, "build", "KMM_Conductor", "campaigns.json")


VISIT = re.compile(r"visit|merchant|tax|tribute|trader|caravan|animals|pilgrim|refugee|festival", re.I)


def kind_of(v, name=""):
    if not v.get("is hostile"):
        return "visit" if VISIT.search(name) and not re.search(r"ally|protect|defen|reinforc", name, re.I) else "reinforce"
    if v.get("target characters"):
        return "hunt"
    if (v.get("chance per day") or 0) > 0:
        return "raid"
    return "assault"


def main():
    import kmm_build
    ctx = kmm_build.Ctx()
    M = ctx.M
    camps = {r.sid: r for r in M.values() if r.type_name == "FACTION_CAMPAIGN" and ctx.in_game(r.sid)}
    owners = collections.defaultdict(set)
    for r in M.values():
        if r.type_name == "FACTION" and ctx.in_game(r.sid):
            for x in r.refs.get("campaigns", []):
                if x.target in camps:
                    owners[x.target].add(r.sid)
    for c in camps.values():
        for x in c.refs.get("faction override", []):
            owners[c.sid].add(x.target)
    fname = {f.sid: f.name for f in M.values() if f.type_name == "FACTION"}

    def ai(c, k):
        t = c.refs.get(k, [])
        return M[t[0].target].name if t and t[0].target in M else None

    items = {}
    for sid, c in camps.items():
        v = c.values
        items[sid] = {"sid": sid, "name": c.name, "display": v.get("display name") or "", "kind": kind_of(v, c.name), "hostile": bool(v.get("is hostile")),
                      "forces": int(v.get("num forces") or 0), "chance_day": round(v.get("chance per day") or 0, 3),
                      "range": [int(v.get("range near") or 0), int(v.get("range far") or 0)], "tech": int(v.get("target tech level >=") or 0),
                      "pop_min": int(v.get("target population min") or 0), "territorial": bool(v.get("territorial triggers")),
                      "speed": [v.get("travel speed loaded"), v.get("travel speed unloaded")],
                      "squads": len(c.refs.get("squads to use", [])), "ws": len(c.refs.get("world state", [])),
                      "inherits": [x.target for x in c.refs.get("inherits from", [])], "ai_pt1": ai(c, "pt1 AI leader"), "ai_pt2": ai(c, "pt2 AI leader"),
                      "ai_victory": ai(c, "victory AI leader"), "mod": ctx.origin.get(sid) if hasattr(ctx, "origin") else None,
                      "owners": sorted(owners.get(sid, ()))}
    by_fac = {}
    for sid, it in items.items():
        for fid in it["owners"]:
            e = by_fac.setdefault(fid, {"name": fname.get(fid, fid), "assault": [], "raid": [], "hunt": [], "reinforce": [], "visit": []})
            e[it["kind"]].append(sid)
    for e in by_fac.values():
        for k in ("assault", "raid", "hunt", "reinforce", "visit"):
            e[k].sort(key=lambda s: (-items[s]["forces"], s))
    war_file = os.path.join(ROOT, "build", "KMM_Conductor", "war.json")   # the war campaigns of tools/streams/war.py (records of KMM_Fix, not in this context)
    if os.path.exists(war_file):
        for fid, w in (json.load(open(war_file, encoding="utf-8")).get("factions") or {}).items():
            items[w["sid"]] = {"sid": w["sid"], "name": w["name"], "display": "", "kind": "assault", "hostile": True, "forces": w["forces"], "chance_day": 0.0,
                               "range": [0, 0], "tech": 0, "pop_min": 0, "territorial": False, "speed": [4, 1], "squads": w["squads"], "ws": 0, "inherits": [],
                               "ai_pt1": None, "ai_pt2": None, "ai_victory": None, "mod": "KMM_Fix", "owners": [fid]}
            e = by_fac.setdefault(fid, {"name": fname.get(fid, fid), "assault": [], "raid": [], "hunt": [], "reinforce": [], "visit": []})
            e["assault"].append(w["sid"])
            e["assault"].sort(key=lambda s: (-items[s]["forces"], s))
    base = {k: sorted([s for s, i in items.items() if not i["owners"] and i["kind"] == k], key=lambda s: (-items[s]["forces"], s))
            for k in ("assault", "raid", "hunt", "reinforce", "visit")}
    # campaigns have no human-set type 93: GameData.type FACTION_CAMPAIGN = 93 (NATIVE_MAP)
    out = {"_doc": "KMM_Conductor campaigns (tools/conductor/gen_campaigns.py). Do not edit by hand.", "gd_type": 93, "campaigns": items,
           "factions": by_fac, "base": base}
    write_json(OUT, out, ensure_ascii=False, indent=1)
    kinds = collections.Counter(i["kind"] for i in items.values())
    print("campaigns", len(items), dict(kinds), "owned", sum(1 for i in items.values() if i["owners"]), "factions", len(by_fac))
    print("top factions", sorted(((len(sum((e[k] for k in ("assault", "raid", "reinforce")), [])), e["name"]) for e in by_fac.values()), reverse=True)[:10])
    print("base", {k: len(v) for k, v in base.items()})


if __name__ == "__main__":
    main()
