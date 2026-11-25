"""Town guards a little stronger (T-007 step 6, ADR 0004 P5). Guard squads of big towns (types 2/5/6/7) of civilized factions
(pa_zone civilized_factions) get cloned fighters: the STATS record of each fighter (CHARACTER stats -> STATS; fcs.def: the engine
ignores `combat stats` once a STATS record is set) is cloned with its combat skills x mult (rules/streams/atlas.json guard_stats,
range 1.10-1.15), a fighter without STATS gets `combat stats` x mult. The squad template swaps the old fighter ref for the clone
(same counts), as elite.personal_guard does; no members are added. Unique, slave and KMM fighters are left alone.
Clones copy the record as the game will see it: the build view plus the late world mods (Reactive World edits stay)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
import json
import _shared
import kmod
from kmod import F32, Ref

MEMBERS = ("leader", "squad", "squad2")


def game_record(ctx, sid):
    """The record with the late world mods on top of the build view (what the game loads), a private copy."""
    it = kmod._copy(ctx.M[sid])
    d = {sid: it}
    for _, m in getattr(ctx, "late", []):
        mine = [x for x in m.items if x.sid == sid]
        if mine:
            kmod.apply(d, kmod.ModFile(items=mine), removed=False)
    return d[sid]


def scaled(values, fields, mult, cap):
    """New numeric values: every listed field above the base level 1 x mult, capped (never lowered by the cap); floats stay F32."""
    out = {}
    for k in fields:
        v = values.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 1:
            continue
        w = max(float(v), min(float(cap), float(v) * mult))
        out[k] = F32(w) if isinstance(v, float) else max(int(v), min(int(cap), int(round(v * mult))))
    return out


def guard_squads(ctx, sh, civ_names, types_):
    """Guard squad sids of big towns of civilized factions: residents, faction defaults (no residents override), bar and roaming lists."""
    M = ctx.M
    variant = {r.target for t in ctx.all("TOWN") for r in t.refs.get("override town", [])}
    out = {}
    for t in sorted(ctx.all("TOWN"), key=lambda x: x.sid):
        f = _shared.live_refs(t.refs.get("faction", []))
        if t.values.get("type") not in types_ or not f or f[0].target not in M or t.sid in variant:
            continue
        if (M[f[0].target].name or "") not in civ_names:
            continue
        sq = [r.target for c in ("residents", "bar squads", "roaming squads") for r in _shared.live_refs(t.refs.get(c, []))]
        if not t.values.get("residents override"):
            sq += [r.target for r in _shared.live_refs(M[f[0].target].refs.get("residents", []))]
        for sid in sq:
            q = M.get(sid)
            if q is not None and q.type_name == "SQUAD_TEMPLATE" and ctx.in_game(sid) and _shared.is_guard(ctx, q, sh):
                out.setdefault(sid, t.name)
    return out


def apply(ctx, s, G, sh):
    """Last step of the atlas stream (new records at the end: earlier sids stay)."""
    if not G.get("enabled"):
        return {}
    import pa_zone
    M = ctx.M
    mult = float(G["mult"])
    if not 1.10 <= mult <= 1.15:
        raise ValueError("guard_stats.mult %s outside 1.10-1.15" % mult)
    civ = set(pa_zone.load_rules()["civilized_factions"])
    squads = guard_squads(ctx, sh, civ, set(G["town_types"]))
    stats_clone, char_clone = {}, {}

    def clone_stats(sid):
        if sid not in stats_clone:
            src = game_record(ctx, sid)
            c = s.new("STATS", src.name or sid, template=sid)
            c.values = dict(src.values)
            c.values.update(scaled(src.values, G["stats_fields"], mult, G["cap"]))
            c.refs = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in v] for k, v in src.refs.items()}
            stats_clone[sid] = c.sid
            s.report["guard_stats_records"] += 1
        return stats_clone[sid]

    def clone_char(sid):
        if sid in char_clone:
            return char_clone[sid]
        src = game_record(ctx, sid)
        st = [r for r in _shared.live_refs(src.refs.get("stats", [])) if r.target in M]
        c = s.new("CHARACTER", src.name or sid, template=sid)
        c.values = dict(src.values)
        c.refs = {k: [Ref(r.target, r.v0, r.v1, r.v2) for r in v] for k, v in src.refs.items()}
        if st:
            c.refs["stats"] = [Ref(clone_stats(st[0].target), st[0].v0, st[0].v1, st[0].v2)]
        else:
            c.values.update(scaled(src.values, ("combat stats",), mult, G["cap"]))
        char_clone[sid] = c.sid
        s.report["guard_stats_characters"] += 1
        return c.sid

    done = 0
    for qs in sorted(squads):
        q = M[qs]
        sets, dels = {}, {}
        for c in MEMBERS:
            for r in _shared.live_refs(q.refs.get(c, [])):
                ch = M.get(r.target)
                if ch is None or ch.type_name != "CHARACTER" or ch.values.get("unique") or ch.values.get("slave") \
                        or ctx.origin.get(ch.sid, "").startswith("KMM"):
                    continue
                if not (_shared.live_refs(ch.refs.get("stats", [])) or (ch.values.get("combat stats") or 0) > 0):
                    continue
                sets.setdefault(c, []).append(Ref(clone_char(ch.sid), r.v0, r.v1, r.v2))
                dels.setdefault(c, []).append(r.target)
        if sets:
            s.change(qs, set_refs=sets, del_refs=dels)
            done += 1
    s.report["guard_stats_squads"] = done
    return {"squads": done, "stats": len(stats_clone), "characters": len(char_clone)}
