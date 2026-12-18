"""War campaigns of the landed factions (rules/war.json, docs/modules/data/stream-war.md).

The great powers have no plain war campaign in the data (the Holy Nation only a recruit-mod one, the United Cities only tax visits behind world
states, ...), so the director cannot send them against each other's towns. For every landed faction that holds enough settlements, has roaming
military templates, has a hostile landed faction and lacks a usable assault (hostile, not aimed at characters, no world state), one
FACTION_CAMPAIGN "KMM war: <faction>" is written under a fixed sid. It is asked for by id only (chance per day 0, not territorial, no faction lists
it, no announcement: an unloaded platoon never says one and the campaign would wait for it forever).
The ids go to build/KMM_Conductor/war.json: {faction: {"sid", "name", "forces", "squads"}}."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT, write_json  # noqa: E402
import json
import os

from kmod import F32, Ref

ROOT = KMM_ROOT
RULES = os.path.join(ROOT, "rules", "war.json")
OUT = os.path.join(ROOT, "build", "KMM_Conductor", "war.json")
PHASE_PACKAGES = ("pt1 AI leader", "pt1 AI others", "pt2 AI leader", "pt2 AI others", "retreat AI leader", "retreat AI others",
                  "victory AI leader", "victory AI others")


def men(t):
    """Characters of a template, as FactionTemplates.Men: the leader, the squad lists (at least one each), the random ones."""
    n = 1 if t.refs.get("leader") else 0
    for cat in ("squad", "squad2"):
        n += sum(max(int(r.v0), 1) for r in t.refs.get(cat, []))
    return n + int(t.values.get("num random chars") or 0)


def roamers(ctx):
    """Squads the data itself sends out: BIOME_GROUP `homeless spawns`, TOWN `roaming squads` (FactionTemplates.cs _roams): gangs carry no military flag."""
    out = set()
    for it in ctx.M.values():
        cat = {"BIOME_GROUP": "homeless spawns", "TOWN": "roaming squads"}.get(it.type_name) if it is not None else None
        out.update(r.target for r in it.refs.get(cat, []) if cat == "roaming squads" or r.v0 > 0) if cat else None
    return out


def military(ctx, fid, town_sids, min_men, roams):
    """The faction's patrols of min_men and more (FactionTemplates.Of): its own lists, those of the towns it owns, the templates naming it;
    plain (no building, not unique), not traders, roaming military or sent out by the data (roamers)."""
    M = ctx.M
    ids = set()
    f = M[fid]
    for cat in ("residents", "squads", "squad default", "special squads"):
        ids.update(r.target for r in f.refs.get(cat, []))
    for t in town_sids:
        tr = M.get(t)
        if tr is not None:
            for cat in ("residents", "roaming squads", "default resident"):
                ids.update(r.target for r in tr.refs.get(cat, []))
    for it in M.values():
        if it.type_name == "SQUAD_TEMPLATE" and any(r.target == fid for r in it.refs.get("faction", [])):
            ids.add(it.sid)
    out = []
    for i in sorted(ids):
        t = M.get(i)
        if t is None or t.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(i):
            continue
        if t.refs.get("building") or t.refs.get("buildings") or t.values.get("is trader") or not (t.values.get("roaming military") or i in roams):
            continue
        out.append(t)
    big = [t for t in out if men(t) >= min_men]
    return [t.sid for t in big]


def effective_states(M, c, seen=None):
    """World states of a campaign with its ancestors' (the later record wins)."""
    seen = seen or set()
    st = {}
    for r in c.refs.get("inherits from", []):
        p = M.get(r.target)
        if p is not None and p.type_name == "FACTION_CAMPAIGN" and p.sid not in seen:
            st.update(effective_states(M, p, seen | {c.sid}))
    for r in c.refs.get("world state", []):
        st[r.target] = r.v0
    return st


def usable_assaults(ctx):
    """{faction: [campaign]} of the faction's usable assaults: listed by the faction or handed to it by a faction override; hostile, not aimed
    at characters, no world state, and one an unloaded platoon can finish: no dialog announcement (the campaign waits for it with no limit) and
    no target population min (it needs living player characters)."""
    M = ctx.M
    camps = {k: c for k, c in M.items() if c is not None and c.type_name == "FACTION_CAMPAIGN" and ctx.in_game(k)}
    own = {}
    for k, f in M.items():
        if f is not None and f.type_name == "FACTION" and ctx.in_game(k):
            for r in f.refs.get("campaigns", []):
                if r.target in camps:
                    own.setdefault(k, set()).add(r.target)
    for k, c in camps.items():
        for r in c.refs.get("faction override", []):
            own.setdefault(r.target, set()).add(k)
    out = {}
    for fid, cs in own.items():
        for k in sorted(cs):
            c = camps[k]
            if (c.values.get("is hostile") and not c.values.get("target characters") and not effective_states(M, c)
                    and not c.refs.get("dialog announcement") and not int(c.values.get("target population min") or 0)):
                out.setdefault(fid, []).append(k)
    return out


def apply(ctx, s, R=None, out=OUT):
    R = R or json.load(open(RULES, encoding="utf-8"))
    if not R.get("enabled"):
        if out:
            write_json(out, {"_doc": "tools/streams/war.py: switched off (rules/war.json)", "enabled": False})
        return {}
    import conductor_data
    cond = conductor_data.load()
    F, TI = cond["factions"], cond["town_info"]
    pf = cond.get("player_faction")
    M = ctx.M
    tmpl = M[R["template"]]
    if tmpl.type_name != "FACTION_CAMPAIGN":
        raise RuntimeError(f"war: template {R['template']} is not a FACTION_CAMPAIGN")
    settle = set(R["settlement_types"])

    def towns(fid):
        return [t for t in F[fid].get("towns") or [] if (TI.get(t) or {}).get("type") in settle]

    landed = {fid for fid in F if fid != pf and fid in M and ctx.in_game(fid) and towns(fid)}
    have = usable_assaults(ctx)
    roams = roamers(ctx)
    base, cap = int(R["sid_base"]), int(R["max_records"])
    rows = {}
    for fid in sorted(landed):
        f = F[fid]
        if len(towns(fid)) < int(R["min_settlements"]):
            continue
        if not any(o in landed and o != fid and (f.get("rel") or {}).get(o, 0) <= R["hostile_rel"] for o in F):
            s.report["war_no_enemy"] += 1
            continue
        if have.get(fid):
            s.report["war_has_assault"] += 1
            continue
        squads = military(ctx, fid, towns(fid), int(R["min_men"]), roams)
        if not squads:
            s.report["war_no_templates"] += 1
            continue
        if len(rows) >= cap:
            raise RuntimeError("war: more factions than max_records")
        sid = f"{base + len(rows)}-{s.mb.filename}"
        if sid in M or sid in s.mb.items:
            raise RuntimeError(f"war: sid {sid} is taken")
        forces = max(int(R["min_forces"]), min(int(R["max_forces"]), int((f.get("strength") or 0) * float(R["force_share"]))))
        v = dict(tmpl.values)
        v.update({"is hostile": True, "target characters": False, "territorial triggers": False, "chance per day": F32(0.0), "key": 0,
                  "num forces": forces, "display name": ""})
        refs = {c: [Ref(r.target, r.v0, r.v1, r.v2) for r in tmpl.refs[c]] for c in PHASE_PACKAGES if tmpl.refs.get(c)}
        refs["squads to use"] = [Ref(t, int(R["squad_weight"]), 0, 0) for t in squads]
        s.new("FACTION_CAMPAIGN", R["name"].format(faction=f["name"]), sid=sid, values=v, refs=refs)
        rows[fid] = {"sid": sid, "name": R["name"].format(faction=f["name"]), "forces": forces, "squads": len(squads)}
        s.report["war_campaigns"] += 1
    if out:
        write_json(out, {"_doc": "tools/streams/war.py (rules/war.json): the war campaigns of the landed factions; gen_campaigns.py merges them into campaigns.json",
                         "enabled": True, "factions": rows}, ensure_ascii=False, indent=1)
    return rows
