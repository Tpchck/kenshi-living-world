"""Build check visitor_strength (T-007 step 4, ADR 0004 P5): a foreign squad in the bar or roaming lists of a civilized town is not
stronger than that town's guard squads. strength = size x level x gear factor:
  size    members of the squad: the leader 1, the others (val0 + val1) / 2 per ref;
  level   _shared.level (the STATS record first, else the stat fields);
  gear    1 + gear_span x mean arms rank / 6 over worn clothing, weapons and crossbows (_shared.arms_tier, T0 = 0 .. RELIC = 6).
Not counted: squads of the town's own faction or of its allies (relations >= ally_min both ways), squads with no faction (they take the
town's faction, as in pa_zone). Towns: pa_zone civilized factions and town_types. Rules: rules/streams/fix.json rivals.visitor_strength.
apply() drops the violating refs from the town lists (the squad stays in the world, only that town stops hosting it), then guard() raises
RuntimeError with what is left; measure() returns the list (tools/test/test_visitor_strength.py plants a violation)."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
import json
import _shared

MEMBERS = ("leader", "squad", "squad2")
GEAR = ("clothing", "weapons", "crossbows")
VISIT = ("bar squads", "roaming squads")


class View:
    """The world as the build sees it so far (pa_zone.World: stream view + late mods + own changes) with the dict interface
    _shared.level and _shared.is_guard use (`sid in v`, `v[sid]`, `v.M`)."""

    def __init__(self, ctx, W):
        self.W, self.in_game, self.M = W, ctx.in_game, self

    def __contains__(self, sid):
        return self.W.get(sid) is not None

    def __getitem__(self, sid):
        return self.W.get(sid)

    def get(self, sid, default=None):
        v = self.W.get(sid)
        return default if v is None else v


def strength(V, R, sq_sid):
    """size x level x gear factor of a squad template."""
    q = V.get(sq_sid)
    if q is None:
        return 0.0
    total = 0.0
    for c in MEMBERS:
        for r in _shared.live_refs(q.refs.get(c, [])):
            ch = V.get(r.target)
            if ch is None or ch.type_name != "CHARACTER":
                continue
            n = 1.0 if c == "leader" else max(0.0, (max(r.v0, 0) + max(r.v1, 0)) / 2.0)
            ranks = [k for cat in GEAR for g in _shared.live_refs(ch.refs.get(cat, []))
                     for k in [_shared.arms_rank(_shared.arms_tier(g.target))] if k is not None]
            gear = 1.0 + float(R["gear_span"]) * (sum(ranks) / len(ranks) if ranks else 0.0) / (len(_shared.ARMS) - 1)
            total += n * _shared.level(V, ch) * gear
    return total


def _rel(V, a, b):
    """Lowest of the two directed FACTION relations (unset = 0)."""
    def one(x, y):
        f = V.get(x)
        for r in _shared.live_refs(f.refs.get("relations", [])) if f is not None else ():
            if r.target == y:
                return r.v0
        return 0
    return min(one(a, b), one(b, a))


def guard_strength(V, R, town):
    """-> (strength of the strongest guard squad of the town, its sid): residents (and the faction defaults without a residents
    override), bar and roaming lists. (0, None) when the town has no guard squad."""
    sh = json.load(open(_shared.KMM_ROOT + r"\rules\streams\atlas.json", encoding="utf-8"))["stronghold"]
    sq = [r.target for c in ("residents", "bar squads", "roaming squads") for r in _shared.live_refs(town.refs.get(c, []))]
    f = _shared.live_refs(town.refs.get("faction", []))
    if f and not town.values.get("residents override") and V.get(f[0].target) is not None:
        sq += [r.target for r in _shared.live_refs(V.get(f[0].target).refs.get("residents", []))]
    best, who = 0.0, None
    for sid in sq:
        q = V.get(sid)
        if q is not None and q.type_name == "SQUAD_TEMPLATE" and _shared.is_guard(V, q, sh):
            v = strength(V, R, sid)
            if v > best:
                best, who = v, sid
    return best, who


def load_rules():
    return json.load(open(_shared.KMM_ROOT + r"\rules\streams\fix.json", encoding="utf-8"))["rivals"]["visitor_strength"]


def violations(V, R, towns, faction_of, in_game=lambda sid: True):
    """-> (violations [(town, squad, visitor strength, guard strength, town sid, list name, squad sid)], stats). V = View-like world,
    towns = town sids to check, faction_of(squad sid) = the squad faction or None."""
    bad, n_vis, n_town, n_noguard = [], 0, 0, 0
    for t in sorted(towns):
        town = V.get(t)
        f = _shared.live_refs(town.refs.get("faction", []))
        if not f:
            continue
        fid = f[0].target
        g, who = guard_strength(V, R, town)
        if who is None:
            n_noguard += 1
            continue
        n_town += 1
        seen = set()
        for c in VISIT:
            for r in _shared.live_refs(town.refs.get(c, [])):
                q = V.get(r.target)
                if q is None or q.type_name != "SQUAD_TEMPLATE" or not in_game(r.target) or r.target in seen:
                    continue
                seen.add(r.target)
                vf = faction_of(r.target)
                if vf is None or vf == fid or _rel(V, vf, fid) >= int(R["ally_min"]):
                    continue
                n_vis += 1
                v = strength(V, R, r.target)
                if v > g * float(R["margin"]):
                    bad.append((town.name, q.name or r.target, round(v), round(g), t, c, r.target))
    return bad, {"towns": n_town, "towns_no_guard": n_noguard, "visitors": n_vis, "violations": len(bad)}


def measure(ctx, s, R=None):
    """violations() on the build world (pa_zone.World: civilized towns of the stream view + late mods + own changes)."""
    import pa_zone
    R = R if R is not None else load_rules()
    W = pa_zone.World(ctx, s, pa_zone.load_rules())
    return violations(View(ctx, W), R, W.zones()[0], W.faction, ctx.in_game)


def guard(ctx, s, R=None):
    bad, st = measure(ctx, s, R)
    s.report["visitor_strength_towns"] = st["towns"]
    s.report["visitor_strength_visitors"] = st["visitors"]
    s.report["visitor_strength_violations"] = st["violations"]
    if bad:
        raise RuntimeError("visitor_strength: %d foreign squads stronger than the guards of a civilized town: %s"
                           % (len(bad), "; ".join("%s: %s %d > guards %d" % b[:4] for b in bad[:12])))


def apply(ctx, s, R=None):
    """Cull the violating visitor refs from the town lists, then guard()."""
    import pa_zone
    bad, st = measure(ctx, s, R)
    W = pa_zone.World(ctx, s, pa_zone.load_rules())
    for _, _, _, _, town, cat, sq in bad:
        if pa_zone._edit(ctx, s, W, town, cat, drop=[sq]):
            s.overrides.add((town, "r:%s>%s" % (cat, sq)))   # removal wins over an earlier stream (atlas, town)
            s.report["visitor_strength_culled"] += 1
    s.report["visitor_strength_before"] = st["violations"]
    guard(ctx, s, R)
