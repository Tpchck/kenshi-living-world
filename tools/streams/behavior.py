"""E BEHAVIOR stream: flee thresholds of bandit factions by lore tier (rules/streams/behavior.json).
Values only go up; coexistence is untouched. A name from the rules that is not among the weak factions is an error.
Rebuild seed (rules/world_seed.json): starting faction relations jitter within lore - strong enmity/friendship
(|v| ≥ lock_abs) is untouched, the rest get ±jitter for a share of pairs; the sign does not change.
T-003 (P1, hunting world): shelter - roaming non-combat squads get the vanilla retreat package (shelter)."""
import collections
import json
import os
import random
import re
import zlib

import kmod
from paths import write_json  # noqa: E402  (T-015: whole-file JSON writes)
from kmod import F32, Ref


_CULTURE = None
CULTURE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rules", "culture.json")


def culture():
    """rules/culture.json (B4 I12): explicit archetypes/ambitions/relations of factions and twin alignment. No file - empty."""
    global _CULTURE
    if _CULTURE is None:
        try:
            _CULTURE = json.load(open(CULTURE_PATH, encoding="utf-8"))
        except FileNotFoundError:
            _CULTURE = {}
    return _CULTURE


def archetype_of(f, origin, wr):
    """Faction archetype for world_relations (None - does not take part). origin - name of the source mod.
    Order: rules/culture.json factions[name].archetype > override_by_name > archetype_by_name > regex > ftype."""
    n = f.name
    spec = culture().get("factions", {}).get(n) or {}
    ca = spec.get("archetype")
    if ca and (spec.get("group") != "one_world" or (wr.get("one_world") or {}).get("enabled", True)):
        return ca
    if n in wr["override_by_name"]:
        return wr["override_by_name"][n]
    for a, names in wr["archetype_by_name"].items():
        if n in names:
            return a
    for a, rx in wr["archetype_regex"]:
        if re.search(rx, n):
            return a
    if f.values.get("not real"):
        return None
    return wr["type_fallback"].get(str(f.values.get("fundamental type", 4)), "settler")


def town_neighbours(M, t, wide=True):
    """T-007 step 5: factions living in town t by data: TOWN owner; shops and barmen (residents / default resident with is trader);
    bar regulars (bar squads) and roaming residents (roaming squads) - no trader filter. Prisoners in cages and invaders
    (residents without is trader) are not neighbours. wide=False - the old narrow rule (shops and barmen only): used by the relation matrix,
    otherwise roaming raiders in town lists would stop being enemies (the "X is weak" bridges of KMM_Fix would vanish). One source of the rule for the relation matrix (cohab_pairs) and for the conductor generator."""
    own = {x.target for x in t.refs.get("faction", [])}
    facs = set(own)
    for cat in ("residents", "default resident", "bar squads", "roaming squads"):
        for x in t.refs.get(cat, []):
            sq = M.get(x.target)
            if sq is None or (cat == "roaming squads" and not wide):
                continue
            if (cat in ("residents", "default resident") or not wide) and not sq.values.get("is trader"):
                continue
            facs.update({y.target for y in sq.refs.get("faction", [])} or own)
    return facs


def cohab_keep(v, nv, cohab_pair):
    """T-007 step 5: seed jitter does not push town neighbours below 0: a pair with v >= 0 stays >= 0, and 0 stays 0."""
    if not cohab_pair or v < 0:
        return nv
    return v if v == 0 else max(nv, 0)


def cohab_pairs(ctx, wide=False):
    """2026-11-14 Mongrel bug: pairs of factions living in one town by data (town_neighbours). The matrix does not add enmity for them:
    otherwise guards, shops and bars would fight each other."""
    out = set()
    for t in ctx.all("TOWN"):
        if not ctx.in_game(t.sid):
            continue
        facs = town_neighbours(ctx.M, t, wide)
        for a in facs:
            for b in facs:
                if a != b:
                    out.add((a, b))
    return out


def _sg(v):
    return (v > 0) - (v < 0)


def _is_van(ctx, sid):
    import _shared
    return _shared.is_vanilla(ctx, sid)


def vanilla_view(ctx):
    """T-011 B5: what the vanilla files (first loader: ctx.van) say about relations. exp[a][b] = explicit relation of a to b;
    dflt[a] = default relation of a (only vanilla factions are keys). Cached on ctx."""
    V = getattr(ctx, "_van_rel", None)
    if V is None:
        fac = {}
        for _, m, _ in ctx.van:
            if m is not None:
                kmod.apply(fac, kmod.ModFile(items=[i for i in m.items if i.type_name == "FACTION"]))
        V = ctx._van_rel = vanilla_tables(fac.values())
    return V


def vanilla_tables(factions):
    exp, dflt = collections.defaultdict(dict), {}
    for f in factions:
        d = f.values.get("default relation", 0)
        dflt[f.sid] = d if isinstance(d, (int, float)) else 0
        for r in f.refs.get("relations", []):
            if isinstance(r.v0, int) and (r.v0, r.v1, r.v2) != kmod.DELETED_REF:
                exp[f.sid][r.target] = r.v0
    return {"exp": exp, "dflt": dflt}


def stance(V, p, q):
    """Vanilla attitude of p to q as (value, kind): explicit p->q, else explicit q->p (the pair is authored once), else the
    default relation of p when p is a vanilla faction (kind 'default'). None when vanilla says nothing."""
    e = V["exp"]
    if q in e.get(p, ()):
        return e[p][q], "explicit"
    if p in e.get(q, ()):
        return e[q][p], "explicit"
    if p in V["dflt"]:
        return V["dflt"][p], "default"
    return None


def guard(V, x, y, m, is_exc):
    """T-011 B5: never flip the sign of a vanilla stance. Returns the value to write for the pair (x, y): m itself, 0 when the
    flipped stance is mild (|stance| < 30), None (leave the pair) when it is strong. The default stance of a vanilla faction
    toward a mod newcomer yields to an explicit exception (the lore list decides), not to the matrix."""
    if not m:
        return m
    worst = 0
    for p, q in ((x, y), (y, x)):
        st = stance(V, p, q)
        if st is None or st[0] == 0 or _sg(st[0]) == _sg(m):
            continue
        if st[1] == "default" and is_exc and not (p in V["dflt"] and q in V["dflt"]):
            continue
        worst = max(worst, abs(st[0]))
    if not worst:
        return m
    return 0 if worst < 30 else None


class Restore(dict):
    """{x: {y: value}} of tp_restore; .soft = pairs restored to a default (vanilla says nothing explicit): the matrix treats them as
    pairs without a relation and may add the lore value on top."""
    soft = frozenset()


def tp_restore(factions, V, R):
    """T-011 B7: relations a third-party patch (Law and Order, CrunkTweak, MEGA) pushed away from vanilla go back in our layer.
    {x: {y: value}} for (1) a vanilla pair whose current explicit relation flips the vanilla stance, (2) a pair named in
    R['pairs'] ([a, b] or [a, '*'], either direction) whose current value is extreme (>= R['extreme']), (3) a pair named in
    R['explicit_pairs'] that has an explicit vanilla value and now holds another one. The value is the vanilla stance, else the
    default relation of x."""
    out = Restore()
    soft = set()
    ext = R.get("extreme", 60)
    pairs = [(a, b) for a, b in R.get("pairs", [])]
    expl = [(a, b) for a, b in R.get("explicit_pairs", [])]
    fac = {f.sid: f for f in factions}

    def named(a, b, lst=pairs):
        for p, q in lst:
            if (a == p and q in ("*", b)) or (b == p and q in ("*", a)):
                return True
        return False

    for x, f in sorted(fac.items()):
        dflt = f.values.get("default relation", 0)
        dflt = dflt if isinstance(dflt, (int, float)) else 0
        for r in f.refs.get("relations", []):
            if not isinstance(r.v0, int) or r.target == x or r.target not in fac or (r.v0, r.v1, r.v2) == kmod.DELETED_REF:
                continue
            st = stance(V, x, r.target)
            flip = (st is not None and st[0] != 0 and r.v0 != 0 and _sg(st[0]) != _sg(r.v0) and x in V["dflt"] and r.target in V["dflt"])
            exp_hit = st is not None and st[1] == "explicit" and st[0] != r.v0 and named(f.name, fac[r.target].name, expl)
            if flip or exp_hit or (abs(r.v0) >= ext and named(f.name, fac[r.target].name)):
                want = st[0] if st is not None else dflt
                if want != r.v0:
                    out.setdefault(x, {})[r.target] = want
                    if st is None or st[1] == "default":
                        soft.add((x, r.target))
    out.soft = soft
    return out


def plan_world_relations(factions, origin, used, wr, cohab=frozenset(), cult=None, van=None, restore=None, exact=None):
    """factions: list of FACTION records (in game); origin: sid->mod; used: set of sids of used factions.
    cult - rules/culture.json (None - the file is read): vs_archetype/vs_name as exceptions, only_vs - without the matrix.
    van - vanilla_view (T-011 B5): the sign of the vanilla position is not flipped (guard); restore - tp_restore (B7): values that
    stand in the record instead of editing the third side; exact - set of (x, y) that receive pairs written exactly as in restore.
    The matrix archetype is taken from wr['relation_split'] {archetype: [names]} (savage split: cannibals / Shek vagabonds / bandits), otherwise
    as archetype_of; the split affects only the matrix (clothing and balance read the old archetype).
    Returns ({sid: {target_sid: value}}, statistics). Only additions and fixes of contradictions."""
    arch = {}
    split = {n: a for a, names in (wr.get("relation_split") or {}).items() if not a.startswith("_") for n in names}
    for f in factions:
        if f.sid in used:
            a = split.get(f.name) or archetype_of(f, origin, wr)
            if a and a not in wr["skip_archetypes"] and f.values.get("fundamental type", 4) != 0:
                arch[f.sid] = a
    restore = restore or {}
    soft_restore = getattr(restore, "soft", frozenset())
    core = set(wr["core_origins"])
    mat = {}
    for k, v in wr["matrix"].items():
        a, b = k.split("|")
        mat[(a, b)] = mat[(b, a)] = v
    byname = collections.defaultdict(list)
    for f in factions:
        byname[f.name].append(f.sid)
    exc = {}
    force = set()  # exceptions with a 4th element "force": set exactly, even if the sign matches
    ow = wr.get("one_world") or {}   # F6 switch: enabled=false drops the culture archetypes of group one_world and its pairs
    one_world = [e for e in (ow.get("exceptions") or []) if ow.get("enabled", True)]
    for a, b, v, *fl in list(wr["exceptions"]) + one_world:
        for x in byname.get(a, []):
            for y in byname.get(b, []):
                if x != y:
                    exc[(x, y)] = exc[(y, x)] = v
                    if fl and fl[0] == "force":
                        force.add((x, y))
                        force.add((y, x))
    fac = {f.sid: f for f in factions}
    # culture passport: exceptions by archetype/name for a given faction (explicit exceptions of behavior.json take precedence)
    cf = (culture() if cult is None else cult).get("factions", {})
    only_vs = set()
    for x in sorted(arch):
        spec = cf.get(fac[x].name)
        if not spec:
            continue
        if spec.get("only_vs"):
            only_vs.add(x)
        for y in sorted(arch):
            if y == x or (x, y) in exc:
                continue
            v = (spec.get("vs_name") or {}).get(fac[y].name)
            if v is None:
                v = (spec.get("vs_archetype") or {}).get(arch[y])
            if v is not None:
                exc[(x, y)] = exc[(y, x)] = v
    plan = collections.defaultdict(dict)
    st = collections.Counter()
    delta = wr["min_delta"]

    def apply(x, y, m, is_exc):
        fx = fac[x]
        if (x, y) in cohab and m < 0 and not is_exc:   # town neighbours: no enmity added by the matrix
            st["cohab_skip"] += 1
            st[f"cohab_skip:{fx.name} -> {fac[y].name} ({m})"] += 1
            return None
        if (x, y) in cohab and m <= -40 and is_exc:
            st["cohab_hostile_exception"] += 1
        explicit = {r.target: r.v0 for r in fx.refs.get("relations", []) if isinstance(r.v0, int)}
        explicit.update(restore.get(x, {}))   # B7: the third party's value is already replaced by the vanilla one
        if (x, y) in soft_restore:
            explicit.pop(y, None)
        dflt = fx.values.get("default relation", 0)
        dflt = dflt if isinstance(dflt, (int, float)) else 0
        if y not in explicit:
            if is_exc or abs(m - dflt) >= delta:
                plan[x][y] = m
                return "added"
            return None
        v = explicit[y]
        both_core = origin.get(x, "") in core and origin.get(y, "") in core
        if is_exc:
            if (x, y) in force and v != m:
                plan[x][y] = m
                return "fixed"
            if (v > 0) != (m > 0) and v != m and (v != 0 or m != 0):
                plan[x][y] = m
                return "fixed"
        elif not both_core and ((m <= -40 and v > -10) or (m >= 40 and v <= -40)):
            plan[x][y] = m
            return "fixed"
        return None

    sids = sorted(arch)
    for i, x in enumerate(sids):
        for y in sids[i + 1:]:
            e = exc.get((x, y))
            if e is None and (x in only_vs or y in only_vs):
                continue
            m = e if e is not None else mat.get((arch[x], arch[y]))
            if m is None:
                continue
            if van is not None:
                g = guard(van, x, y, m, e is not None)
                if g != m:
                    st["guard_skip" if g is None else "guard_zero"] += 1
                    st[f"guard:{fac[x].name} | {fac[y].name} ({m})"] += 1
                    if g is None:
                        continue
                    m = g
            for p, q in ((x, y), (y, x)):
                r = apply(p, q, m, e is not None)
                if r:
                    st[f"{r}:{min(arch[p], arch[q])}|{max(arch[p], arch[q])}"] += 1
                    st[r] += 1
    for x, ys in sorted(restore.items()):
        for y, v in sorted(ys.items()):
            if y not in plan.get(x, {}):
                plan[x][y] = v
                st["tp_restored"] += 1
                if exact is not None:
                    exact.add((x, y))
            elif plan[x][y] == v and exact is not None:
                exact.add((x, y))
    st["participants"] = len(arch)
    if ow.get("enabled", True):
        st["one_world_archetypes"] = sum(1 for x in arch if (cf.get(fac[x].name) or {}).get("group") == "one_world")
        st["one_world_pairs"] = sum(1 for a, b, *_ in one_world for x in byname.get(a, []) for y in byname.get(b, [])
                                    if y in plan.get(x, {}) or x in plan.get(y, {}))
    return plan, st, arch


def twin_groups(ctx):
    """Twins: factions in game (not KMM_*) with one name. [(canon, [twins])], canon as in fix.faction_merge:
    vanilla > more references from non-FACTION records > real."""
    van = {n for n, _, _ in ctx.van}
    creator = lambda sid: sid.split("-", 1)[1] if "-" in sid else sid  # noqa: E731
    groups = collections.defaultdict(list)
    import lorefit
    folded = lorefit.folded_factions()
    for f in ctx.all("FACTION"):
        if not creator(f.sid).startswith("KMM_") and (f.name or "").strip() and f.sid not in folded:
            groups[f.name.strip()].append(f)
    groups = {n: fs for n, fs in groups.items() if len(fs) > 1}
    if not groups:
        return []
    want = {f.sid for fs in groups.values() for f in fs}
    cnt = collections.Counter()
    for it in ctx.M.values():
        if it.type_name == "FACTION" or not ctx.in_game(it.sid):
            continue
        for xs in it.refs.values():
            for x in xs:
                if x.target in want:
                    cnt[x.target] += 1
    out = []
    for n, fs in sorted(groups.items()):
        canon = max(fs, key=lambda f: (creator(f.sid) in van, cnt[f.sid], not f.values.get("not real", False), f.sid))
        # a twin is the same people under a second record: the same fundamental type, as in fix.faction_merge. A wildlife record (type 0)
        # that shares a name with a people's faction (Gutters, White Wolves) is another faction, and keeps the matrix policy of its own
        rest = sorted((f for f in fs if f.sid != canon.sid and f.values.get("fundamental type") == canon.values.get("fundamental type")), key=lambda f: f.sid)
        if rest:
            out.append((canon, rest))
    return out


def align_twins(ctx, s, plan, TW, min_delta):
    """TWINS (B4 N4, rules/culture.json twins): twin policy = canon policy. Writes into plan (then the common path with seed
    jitter) and the twin's default relation (a FACTION value, no other writers)."""
    if not TW.get("enabled"):
        return
    M = ctx.M
    skip = set(TW.get("skip_names", []))
    facs = ctx.all("FACTION")
    expl = {f.sid: {r.target: r.v0 for r in f.refs.get("relations", []) if isinstance(r.v0, int)} for f in facs}

    def dflt(f):
        v = f.values.get("default relation", 0)
        return v if isinstance(v, (int, float)) else 0

    def rel(a, b):
        if b in plan.get(a, {}):
            return plan[a][b]
        return expl.get(a, {}).get(b)

    def put(a, b, v):
        cur = rel(a, b)
        if cur is None:
            cur = dflt(M[a])
        if cur != v and (abs(cur - v) >= min_delta or (cur > 0) != (v > 0)):
            plan.setdefault(a, {})[b] = v
            return 1
        return 0

    for canon, twins in twin_groups(ctx):
        if canon.name.strip() in skip:
            continue
        c = canon.sid
        for tw in twins:
            t = tw.sid
            n = 0
            for y in sorted(set(expl.get(c, {})) | set(plan.get(c, {}))):
                if y in (t, c) or y not in M or M[y].type_name != "FACTION" or not ctx.in_game(y):
                    continue
                n += put(t, y, rel(c, y))
            for y in sorted(set(expl.get(t, {})) - set(expl.get(c, {})) - set(plan.get(c, {}))):   # the twin's own friendship/enmity that the canon lacks
                if y not in (t, c) and y in M and M[y].type_name == "FACTION" and ctx.in_game(y):
                    n += put(t, y, dflt(canon))
            for f in facs:
                y = f.sid
                if y in (t, c):
                    continue
                v = rel(y, c)
                if v is None and rel(y, t) is not None:   # no relation to the canon, one to the twin - as to the canon: by default
                    v = dflt(f)
                if v is not None:
                    n += put(y, t, v)
            cv = TW.get("twin_canon_value", 100)
            n += put(t, c, cv) + put(c, t, cv)
            if dflt(tw) != dflt(canon):
                s.change(t, values={"default relation": canon.values.get("default relation", 0)})
                s.report["twins_default_relation"] += 1
            s.report["twins_pairs"] += n
            s.report["twins:" + canon.name.strip() + " <- " + t.split("-", 1)[-1]] = n



def _pair_roll(a, b, lo, hi):
    """Deterministic value in [lo, hi] for a pair of names: one number for the data seed and for the conductor snapshot."""
    n = "|".join(sorted((a, b)))
    return lo + zlib.crc32(n.encode("utf-8")) % (hi - lo + 1)


def tribe_layout(M, T, prefer=None):
    """T-012 step 5: the Reactive World cannibal tribes as one table (data seed, conductor model, runtime config).
    M: the world view with the late mods on top (rw_world.full_view; FACTION and TOWN records), T: rules behavior.json 'tribes',
    prefer: set of sids chosen first when a name repeats (vanilla). None when the late factions are not there.
    {'hordes': {horde sid: [tribe sids]}, 'independents': [..], 'remnants': sid, 'bloc': [sids], 'names': {sid: name},
     'seed': [[a, b, value, why]] (a < b), 'villages': {tribe: [towns it owns]}, 'takeovers': {tribe: {horde: [towns]}},
     'remnant_towns': {tribe: [towns]}}. Seed precedence per pair: remnants -50, same horde (warlord 20..30, tribes 10..20),
     rival hordes -60, independents -30, Canhead bloc against the RW tribes -40."""
    prefer = prefer or set()
    by_name = collections.defaultdict(list)
    for sid, it in M.items():
        if it.type_name == "FACTION":
            by_name[it.name].append(sid)

    def one(name):
        c = by_name.get(name) or []
        return sorted(c, key=lambda x: (x not in prefer, x))[0] if c else None

    V = T["values"]
    hordes, names = {}, {}
    for h, tr in T["hordes"].items():
        hs = one(h)
        ts = [one(n) for n in tr]
        if not hs or not all(ts):
            return None
        hordes[hs] = ts
        names[hs] = h
        names.update(dict(zip(ts, tr)))
    ind = [one(n) for n in T["independents"]]
    rem = one(T["remnants"])
    bloc = [one(n) for n in T["canhead_bloc"]]
    if not rem or not all(ind) or not all(bloc):
        return None
    names.update(dict(zip(ind, T["independents"])))
    names[rem] = T["remnants"]
    names.update(dict(zip(bloc, T["canhead_bloc"])))
    rw = sorted(set(hordes) | {t for ts in hordes.values() for t in ts} | set(ind) | {rem})
    horde_of = {}
    for h, ts in hordes.items():
        horde_of[h] = h
        for t in ts:
            horde_of[t] = h
    seed = []

    def put(a, b, v, why):
        a, b = sorted((a, b))
        seed.append([a, b, v, why])

    for i, a in enumerate(rw):
        for b in rw[i + 1:]:
            if rem in (a, b):
                put(a, b, V["remnants"], "remnants")
            elif horde_of.get(a) and horde_of.get(a) == horde_of.get(b):
                warlord = a in hordes or b in hordes
                lo, hi = V["warlord"] if warlord else V["mates"]
                put(a, b, _pair_roll(names[a], names[b], lo, hi), "warlord" if warlord else "horde")
            elif horde_of.get(a) and horde_of.get(b):
                put(a, b, V["rival_horde"], "rival hordes")
            else:
                put(a, b, V["independent"], "independent")
    for c in bloc:
        for b in rw:
            put(c, b, V["remnants"] if b == rem else V["bloc"], "remnants" if b == rem else "rival bloc")
    # villages and takeovers: towns joined by "override town" refs form one place; its owner at the start (tribe) and the owners of
    # its variants (a horde, the remnants) say who can take it
    owner = {}
    link = collections.defaultdict(set)
    for sid, it in M.items():
        if it.type_name != "TOWN":
            continue
        fr = it.refs.get("faction", [])
        if fr:
            owner[sid] = [r.target for r in fr]   # a town can name several owner factions (Suspicious Lab: Gnawed Bone and Lost Ear)
        for r in it.refs.get("override town", []):
            if (r.v0, r.v1, r.v2) != kmod.DELETED_REF:
                link[sid].add(r.target)
                link[r.target].add(sid)
    seen, comps = set(), []
    for t in sorted(owner):
        if t in seen:
            continue
        stack, comp = [t], []
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            comp.append(x)
            stack.extend(link.get(x, ()))
        comps.append(sorted(comp))
    tribes = {t for ts in hordes.values() for t in ts} | set(ind)
    villages, components = collections.defaultdict(list), collections.defaultdict(list)
    takeovers, remnant_towns = collections.defaultdict(dict), collections.defaultdict(list)
    remnant_components = []
    for comp in comps:
        own = sorted({o for x in comp for o in owner.get(x, ()) if o in tribes})
        if any(rem in owner.get(x, ()) for x in comp):
            remnant_components.extend(comp)
        for t in own:
            villages[t] += [x for x in comp if t in owner.get(x, ())]
            components[t] += comp
            for x in comp:
                for o in owner.get(x, ()):
                    if o in hordes:
                        takeovers[t].setdefault(o, []).append(x)
                    elif o == rem:
                        remnant_towns[t].append(x)
    return {"hordes": hordes, "independents": ind, "remnants": rem, "bloc": bloc, "names": names, "seed": sorted(seed),
            "villages": {k: sorted(set(v)) for k, v in sorted(villages.items())},
            "components": {k: sorted(set(v)) for k, v in sorted(components.items())},
            "remnant_components": sorted(set(remnant_components)),
            "takeovers": {k: {h: sorted(set(v)) for h, v in sorted(d.items())} for k, d in sorted(takeovers.items())},
            "remnant_towns": {k: sorted(set(v)) for k, v in sorted(remnant_towns.items())}}


def tribes_seed(ctx, s, T, plan, exact):
    """Seed the relations of the cannibal tribes (rules behavior.json 'tribes'): the late Reactive World factions get them in
    records of their own (Stream.late_sids), the Canhead bloc factions through the plan. Returns the layout (or None)."""
    import rw_world
    if not T.get("enabled") or not getattr(ctx, "late", None):
        s.report["tribes_off"] += 1
        return None
    F = rw_world.full_view(ctx)
    prefer = {sid for sid in ctx.M if ctx.in_game(sid) and _is_van(ctx, sid)}
    lay = tribe_layout(F, T, prefer)
    if lay is None:
        s.report["tribes_missing"] += 1
        return None
    late = {sid: [] for sid in lay["names"] if sid not in ctx.M}
    for a, b, v, why in lay["seed"]:
        for x, y in ((a, b), (b, a)):
            if x in ctx.M:
                plan.setdefault(x, {})[y] = v
                exact.add((x, y))
            else:
                late[x].append(Ref(y, v, 0, 0))
        s.report["tribes_pairs"] += 1
        s.report["tribes_pairs:" + why] += 1
    for sid, refs in sorted(late.items()):
        src = F[sid]
        it = kmod.Item(src.type, 0, src.name, sid, kmod.CHANGE_CHANGED | (1 << 4))
        it.refs["relations"] = refs
        s.mb.items[sid] = it
        s.late_sids.add(sid)
        ctx.late_items[sid] = src
        ctx.origin.setdefault(sid, sid.split("-", 1)[1])
    for sid in lay["names"]:   # the targets of the Canhead bloc written through the plan are late records too
        if sid not in ctx.M and sid not in ctx.late_items:
            ctx.late_items[sid] = F[sid]
            ctx.origin.setdefault(sid, sid.split("-", 1)[1])
    s.report["tribes_records"] = len(late)
    return lay


FLEE_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "build", "KMM_Conductor", "flee.json")
FLEE_KEYS = ("run away ratio of squad size", "run away ratio relative to enemy")


def export_flee(ctx, s, tier_of, rules):
    """T-001 E: flee thresholds of factions for KMM_Self (build/KMM_Conductor/flee.json). The value is the data result: the original field
    of the record, raised by the tier (as raise_values). KMM_Self reads flight by the loss share 1 - squad; a faction with no value
    (0 = field not set) holds to the end, Self has no number of its own. A tier without values (fanatic) - "fight to the end": never."""
    out = {}
    for f in sorted(ctx.all("FACTION"), key=lambda x: x.sid):
        if not ctx.in_game(f.sid) or f.values.get("not real"):
            continue
        tier = tier_of.get(f.name)
        if tier and f.values.get("fundamental type") != rules["weak_fundamental_type"] and not rules["tiers"][tier].get("any_type"):
            tier = None   # a faction of another type that only shares its name with a weak one
        if tier is None and f.values.get("fundamental type") == rules["weak_fundamental_type"]:
            tier = rules["default_tier"]
        tv = rules["tiers"][tier]["values"] if tier else {}
        sq, en = (max(float(f.values.get(k, 0) or 0), float(tv.get(k, 0) or 0)) for k in FLEE_KEYS)
        e = {"squad": round(sq, 3), "enemy": round(en, 3)}
        if tier and not tv:
            e["never"] = True
        if sq > 0 or e.get("never"):
            out[f.sid] = e
            s.report["flee_json_" + ("never" if e.get("never") else "ratio")] += 1
    json.dump({"_doc": "T-001 E (tools/streams/behavior.py export_flee): FACTION run away ratio of squad size / relative to enemy "
                       "after the BEHAVIOR stream; KMM_Self reads flight at loss >= 1 - squad, never and no faction - hold",
               "factions": out}, open(FLEE_OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)


def apply_tiers(ctx, s, rules):
    """Raises the flee ratios by tier. A tier takes weak (OT_BANDIT) factions; an `any_type` tier takes any real faction
    in game. Weak factions that no tier names get default_tier. A `not_real` tier takes the animal factions
    (flagged "not real") by name. -> {faction name: tier}."""
    weak = {f.name: f for f in ctx.all("FACTION")
            if f.values.get("fundamental type") == rules["weak_fundamental_type"] and not f.values.get("not real", False)}
    anyone = collections.defaultdict(list)
    for f in ctx.all("FACTION"):
        if ctx.in_game(f.sid) and not f.values.get("not real", False):
            anyone[f.name].append(f)
    wild = collections.defaultdict(list)   # beast tier: records flagged "not real" (animal factions), by name
    for f in ctx.all("FACTION"):
        if ctx.in_game(f.sid) and f.values.get("not real", False):
            wild[f.name].append(f)
    tier_of, extra = {}, []
    for tier, spec in rules["tiers"].items():
        for n in spec["factions"]:
            if spec.get("not_real"):
                if n not in wild:
                    raise KeyError(f"behavior: faction {n!r} of tier {tier} not found among animals (not real)")
                extra += [(f, tier) for f in sorted(wild[n], key=lambda f: f.sid)]
            elif spec.get("any_type"):
                if n not in anyone:
                    raise KeyError(f"behavior: faction {n!r} of tier {tier} not found in game")
                extra += [(f, tier) for f in sorted(anyone[n], key=lambda f: f.sid)]
            elif n not in weak:
                raise KeyError(f"behavior: faction {n!r} of tier {tier} not found among the weak (OT_BANDIT)")
            if n in tier_of:
                raise KeyError(f"behavior: faction {n!r} in two tiers ({tier_of[n]}, {tier})")
            tier_of[n] = tier
    todo = [(f, tier_of.get(n, rules["default_tier"])) for n, f in weak.items()
            if not (rules["tiers"][tier_of.get(n, rules["default_tier"])].get("any_type")
                    or rules["tiers"][tier_of.get(n, rules["default_tier"])].get("not_real"))]
    for f, tier in todo + extra:
        vals = rules["tiers"][tier]["values"]
        s.report[f"tier:{tier}"] += 1
        if vals and s.raise_values(f.sid, {k: F32(v) for k, v in vals.items()}):
            s.report[f"changed:{tier}"] += 1
    return tier_of


def build(ctx, s, rules):
    tier_of = apply_tiers(ctx, s, rules)
    export_flee(ctx, s, tier_of, rules)

    # --- one world: archetype matrix (before the seed jitter) -------------------------------------------------------
    wr = rules.get("world_relations")
    plan = {}
    exact = set()   # (x, y): pairs written as they are (vanilla values put back, tribe seeds): no jitter
    if wr:
        used = set()
        for t in ctx.M.values():
            if t.type_name in ("SQUAD_TEMPLATE", "TOWN") and ctx.in_game(t.sid):
                used.update(r.target for r in t.refs.get("faction", []))
        import lorefit   # T-010 step 6: folded stub factions own nothing, the matrix skips them
        used.difference_update(lorefit.folded_factions())
        cohab = cohab_pairs(ctx)
        s.report["world:cohab_pairs"] += len(cohab) // 2
        V = vanilla_view(ctx)
        TP = wr.get("third_party") or {}
        restore = tp_restore(ctx.all("FACTION"), V, TP) if TP.get("enabled") else {}
        plan, st, _ = plan_world_relations(ctx.all("FACTION"), ctx.origin, used, wr, cohab, van=V, restore=restore, exact=exact)
        for k, v in sorted(st.items()):
            s.report[f"world:{k}"] += v
        align_twins(ctx, s, plan, culture().get("twins") or {}, wr["min_delta"])
        tribes_seed(ctx, s, rules.get("tribes") or {}, plan, exact)

    # --- rebuild seed: starting relations within lore ------------------------------------------------------
    ws = ctx.world_seed_rules["relations"]
    cohab_seed = cohab_pairs(ctx, True)   # T-007 step 5: town neighbours do not go below 0 from jitter (number of rng calls unchanged)
    rng = random.Random(ctx.world_seed)
    for f in sorted(ctx.all("FACTION"), key=lambda x: x.sid):
        if f.values.get("not real") and f.sid not in plan:
            continue
        orig = {r.target: r for r in f.refs.get("relations", [])}
        mine = plan.get(f.sid, {})
        if not orig and not mine:
            continue
        new = []
        seen = set()
        for r in list(f.refs.get("relations", [])) + [Ref(t, v, 0, 0) for t, v in mine.items() if t not in orig]:
            seen.add(r.target)
            v = r.v0
            if r.target in mine:
                nv = mine[r.target]
                if r.target in orig:
                    s.report["world_fixed_pairs"] += 1
                else:
                    s.report["world_added_pairs"] += 1
                if v == nv and r.target in orig:
                    continue
                v = nv
                if abs(v) < ws["lock_abs"] and rng.random() <= ws["share"] and r.target in ctx.M and (f.sid, r.target) not in exact:
                    v2 = v + rng.randint(-ws["jitter"], ws["jitter"])
                    if _sg(v2) == _sg(v):   # T-011 B5: the sign (also 0) never changes by jitter
                        v = max(-100, min(100, cohab_keep(v, v2, (f.sid, r.target) in cohab_seed)))
                new.append(Ref(r.target, v, r.v1, r.v2))
                continue
            if f.values.get("not real") or not isinstance(v, int) or abs(v) >= ws["lock_abs"] or r.target not in ctx.M or rng.random() > ws["share"]:
                continue
            nv = v + rng.randint(-ws["jitter"], ws["jitter"])
            if _sg(nv) != _sg(v):   # T-011 B5: neither a sign nor a zero is changed by jitter
                nv = v // abs(v) if v else 0
            nv = cohab_keep(v, nv, (f.sid, r.target) in cohab_seed)
            if nv != v:
                new.append(Ref(r.target, nv, r.v1, r.v2))
                s.report["seed_relations_changed"] += 1
        if new:
            s.change(f.sid, set_refs={"relations": new})
    s.report["world_seed"] = ctx.world_seed
    if rules.get("shelter", {}).get("enabled"):
        shelter(ctx, s, rules["shelter"])
    if rules.get("hold_road", {}).get("enabled"):   # after shelter: its record keeps the next sid (KMM_Predators reads it)
        hold_road(ctx, s, rules["hold_road"])
    if rules.get("brains", {}).get("enabled"):   # last: its new records (witness packages) take the next sids
        brains(ctx, s, rules["brains"])
    import robbery   # ADR 0013 stage 3; fixed sids, so its place in the order moves no other record
    robbery.apply(ctx, s, rules.get("robbery") or {})


def shelter(ctx, s, R):
    """T-003 (P1): a roaming non-hostile squad that lost men goes to shelter instead of wandering on half dead.
    Own copy of vanilla RETREAT_AND_REFRESH (SIG_SQUAD_NOT_INTACT: go home, medic, pick up the leader; no squad used it).
    Review 3 B1/S2: no `Leads to` (vanilla never chains a retreat into a bar; a bar package above the squad's own would hold a
    caravan in the bar for good): the signal package ends by itself and the squad goes back to its own package. The leader
    goal "travel to target town slow" (vanilla AI_TASK 14547, as in 14545 and as "travel to target town fast" in vanilla
    Cannibal Raid Retreat) follows Go Home Town: a homeless squad walks to Blackboard.targetTown, which only KMM_Self writes.
    The picked template sids go to flee.json "shelter" (build output): KMM_Self shelters only squads of these templates.
    Given to spawned squads (homeless spawns, town roaming squads) of factions not hostile by default whose packages
    wander town to town or hang out at bars (caravans, drifters, nomads, bounty hunters); hunters (slaver signals) keep
    theirs. Priority one above the squad's highest package (fcs.def: a higher package overrides a lower one until it
    is completed). Homeless squads have no home town: KMM_Self gives the runaway a target town (next item)."""
    M = ctx.M
    src = ctx.find(*R["package"])
    walk = ctx.find(*R["walk_task"])
    home = ctx.find(*R["after_goal"])
    if src.values.get("signal func") != R["signal"]:
        raise ValueError(f"shelter: {src.sid} signal func {src.values.get('signal func')} != {R['signal']}")
    spawn, road = collections.Counter(), collections.Counter()
    for bg in ctx.all("BIOME_GROUP"):
        for r in bg.refs.get("homeless spawns", []):
            if 0 < r.v0 < 2147483647:
                spawn[r.target] += r.v0
    for t in ctx.all("TOWN"):
        for r in t.refs.get("roaming squads", []):
            road[r.target] += 1
    roam, skip = set(R["roam_signals"]), set(R["skip_signals"])

    def sig(sid):
        it = M.get(sid)
        return it.values.get("signal func") if it is not None and it.type_name == "AI_PACKAGE" else None

    pick = []
    for sid in sorted(set(spawn) | set(road)):
        q = M.get(sid)
        if q is None or q.type_name != "SQUAD_TEMPLATE" or not ctx.in_game(sid) or sid in getattr(ctx, "ghost", ()):
            continue   # ghost = records of a view-only mod out of the game (ChildrenOfKenshi): the writer cuts edits of them
        pk = q.refs.get("AI packages", [])
        sigs = {sig(r.target) for r in pk}
        fr = q.refs.get("faction", [])
        f = M.get(fr[0].target) if fr else None
        if f is None or f.values.get("default relation", 0) < R["min_default_relation"] or not (sigs & roam):
            continue
        if sigs & skip:
            s.report["shelter_skip_hunter"] += 1
            continue
        if R["signal"] in sigs:
            s.report["shelter_has_retreat"] += 1
            continue
        pick.append((q, max([r.v0 for r in pk] + [0])))
    if not pick:
        raise RuntimeError("shelter: no roaming non-hostile squad found")
    pkg = s.new("AI_PACKAGE", R["name"], template=src.sid)
    pkg.refs.pop("Leads to", None)
    goals = list(pkg.refs.get("Leader AI Goals", []))
    at = [i for i, r in enumerate(goals) if r.target == home.sid]
    if not at:
        raise RuntimeError(f"shelter: {src.name} has no leader goal {home.name}")
    if not any(r.target == walk.sid for r in goals):
        goals.insert(at[0] + 1, Ref(walk.sid, *R["walk_values"]))
    pkg.refs["Leader AI Goals"] = goals
    for q, top in pick:
        s.change(q.sid, set_refs={"AI packages": [Ref(pkg.sid, top + 1, 0, 0)]})   # fcs.def: only val0 (priority); vanilla v1 is 0 or arbitrary
        s.report["shelter_squads"] += 1
        s.report["shelter_weight"] += spawn[q.sid] + road[q.sid]
        if not road[q.sid]:
            s.report["shelter_homeless_only"] += 1
    s.report["shelter_package"] = pkg.sid
    fj = json.load(open(FLEE_OUT, encoding="utf-8"))   # export_flee ran before: one build output for KMM_Self
    fj["shelter"] = {q.sid: q.name or q.sid for q, _ in pick}
    write_json(FLEE_OUT, fj, ensure_ascii=False, indent=0, sort_keys=True)


def hold_road(ctx, s, R):
    """T-003 review 2 R7 (P2): the Predators ambush holds the road by a vanilla lever. Blackboard:addSquadJob never ran in game;
    replaceAIPackage does ("pkg ok" 15-18.11). Own AI_PACKAGE: a copy of the vanilla looting patrol (fight, protect, medic, loot
    the fallen) whose leader goal Patrol is replaced by the vanilla task Hold position; no signal, off-screen job NONE (the squad
    stays where it stands). KMM_Predators gives it to an ambush squad at spawn and gives the old package back at release; the
    record sid is fixed in the rules ("sid") and checked here, because the runtime names it."""
    src = ctx.find(*R["template"])
    hold = ctx.find(*R["hold_task"])
    drop = ctx.find(*R["replace_task"])
    pkg = s.new("AI_PACKAGE", R["name"], template=src.sid, values={"signal func": 0, "unloaded func": R.get("unloaded_func", 2), "clears existing jobs": False})
    goals = pkg.refs.get("Leader AI Goals", [])
    if not any(r.target == drop.sid for r in goals):
        raise RuntimeError(f"hold_road: {src.name} has no leader goal {drop.name}")
    pkg.refs["Leader AI Goals"] = [Ref(hold.sid, r.v0, r.v1, r.v2) if r.target == drop.sid else r for r in goals]
    if pkg.sid != R["sid"]:
        raise RuntimeError(f"hold_road: record got sid {pkg.sid}, the runtime (KMM_Predators hold_package) names {R['sid']}")
    s.report["hold_road_package"] = pkg.sid


def goals(s, M, sid, cat, seen=None):
    """Goals a package holds in one category, own and inherited, with this stream's pending changes."""
    seen = set() if seen is None else seen
    if sid in seen or (sid not in M and sid not in s.mb.items):   # a record this stream made is not in M yet
        return []
    seen.add(sid)
    it = s.mb.resolve(sid)
    out = [r for r in it.refs.get(cat, []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]
    for r in it.refs.get("inherits from", []):
        out += goals(s, M, r.target, cat, seen)
    return out


def may_be_robot(M, squad, robots):
    """True when a member of the squad template can be of a robot race: the character's races, else the squad's override,
    else the faction's."""
    fac = [M[r.target] for r in squad.refs.get("faction", []) if r.target in M]
    for cat in ("leader", "squad", "squad2", "choosefrom list"):
        for r in squad.refs.get(cat, []):
            c = M.get(r.target)
            if c is None or c.type_name != "CHARACTER":
                continue
            races = c.refs.get("race") or squad.refs.get("race override") or [x for f in fac for x in f.refs.get("races", [])]
            if any(x.target in robots for x in races):
                return True
    return False


def brains(ctx, s, R):
    """Hands tasks that already exist in the build to existing AI packages (rules behavior.json 'brains'). Items with a
    "kind" are separate levers (witness, formation, shelter_pickup); the rest are task grants, references only.
    A category is left alone when the package, own or inherited, already holds a task of the same engine type, or (squad
    categories) has no goals there at all. The value copies the package's Medic goal (hours and weight), else all day at
    weight 0, and stays under the positive weights of the fight goals."""
    M = ctx.M
    users = collections.defaultdict(list)
    for q in ctx.all("SQUAD_TEMPLATE"):
        for r in q.refs.get("AI packages", []):
            users[r.target].append(q)
    robots = {r.sid for r in ctx.all("RACE") if r.values.get("is robot") and r.values.get("playable")}
    kind = {t.sid: t.values.get("enum") for t in ctx.all("AI_TASK")}

    def depth(sid, seen=()):
        refs = M[sid].refs.get("inherits from", [])
        return max([1 + depth(r.target, seen + (sid,)) for r in refs if r.target in M and r.target not in seen] + [0])

    for item, spec in R["items"].items():
        if not spec.get("enabled"):
            continue
        if spec.get("kind") == "witness":
            civil_witness(ctx, s, spec, R["player_faction"])
            continue
        if spec.get("kind") == "formation":
            formation(ctx, s, spec)
            continue
        if spec.get("kind") == "shelter_pickup":
            sid = s.report.get("shelter_package")
            if not sid:   # shelter switched off: there is no retreating package to extend
                s.report[f"brains_skip_no_shelter:{item}"] += 1
                continue
            task = ctx.find("AI_TASK", None, spec["task"])
            for cat in spec["categories"]:
                have = goals(s, M, sid, cat)
                if any(kind.get(r.target) == task.values.get("enum") for r in have):
                    s.report[f"brains_has:{item}"] += 1
                    continue
                s.add_refs(sid, cat, [Ref(task.sid, *grant_value(R, kind, have))])
                s.report[f"brains_goals:{item}"] += 1
            continue
        got = set()
        for g in spec["grants"]:
            task = ctx.find("AI_TASK", None, g["task"])
            want = task.values.get("enum")
            pk = [ctx.find("AI_PACKAGE", None, sid).sid for sid, _ in g["packages"]]
            for sid in sorted(pk, key=lambda x: (depth(x), x)):   # a parent first: its heirs then already hold the task
                squads = users.get(sid, [])
                if any(r.target == R["player_faction"] for q in squads for r in q.refs.get("faction", [])):
                    s.report["brains_skip_player"] += 1
                    continue
                if spec.get("needs_robot_race") and not any(may_be_robot(M, q, robots) for q in squads):
                    s.report[f"brains_skip_no_robot:{item}"] += 1
                    continue
                for cat in g["categories"]:
                    have = goals(s, M, sid, cat)
                    if not have and cat != "Leader AI Goals":
                        continue
                    if any(kind.get(r.target) == want for r in have):
                        s.report[f"brains_has:{item}"] += 1
                        continue
                    s.change(sid, set_refs={cat: [Ref(task.sid, *grant_value(R, kind, have, g.get("value")))]})
                    got.add(sid)
                    s.report[f"brains_goals:{item}"] += 1
        s.report[f"brains_packages:{item}"] = len(got)
        s.report[f"brains_squads:{item}"] = len({q.sid for sid in got for q in users.get(sid, [])})


def grant_value(R, kind, have, fixed=None):
    """(start hour, end hour, weight) of a granted task among the goals `have`: the grant's own "value" when it has
    one, else the Medic goal's, else all day at weight 0, under the positive weights of the fight goals."""
    like = next((r for r in have if kind.get(r.target) == R["like_task_type"]), None)
    v0, v1, w = tuple(fixed) if fixed else (like.v0, like.v1, like.v2) if like else (0, 24, 0)
    fight = [r.v2 for r in have if kind.get(r.target) in R["fight_task_types"] and r.v2 > 0]
    if fight:
        w = max(0, min(w, min(fight) - 1))
    return v0, v1, w


def civil_witness(ctx, s, R, player):
    """Peaceful characters without a reaction to a witnessed assault (dialog event R["event"]) get an own DIALOGUE_PACKAGE
    that holds an existing dialog. fcs.def: "dialog squad" / "dialog leader" of a squad override the character's packages,
    and a faction's "dialog default" serves only characters without one; so a character listed in the rules is skipped when
    it is unique, belongs to a player or start squad, has no placed squad without an override, already reacts, or has no
    package of its own and a faction default other than base_package (which the new package inherits)."""
    M, ev = ctx.M, R["event"]
    base = ctx.find("DIALOGUE_PACKAGE", None, R["base_package"][0]).sid

    def live(it, cat):
        return [r for r in it.refs.get(cat, []) if (r.v0, r.v1, r.v2) != kmod.DELETED_REF and r.target in M]

    def reacts(sid, seen=()):
        if sid in seen:
            return False
        return any(r.v0 == ev for r in live(M[sid], "dialogs")) or any(
            reacts(r.target, seen + (sid,)) for r in live(M[sid], "inheritsFrom"))

    start = {r.target for t in ctx.all("NEW_GAME_STARTOFF") for r in live(t, "squad")}
    placed = {r.target for it in M.values() if it.type_name != "NEW_GAME_STARTOFF"
              for rs in it.refs.values() for r in rs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF}
    users = collections.defaultdict(list)
    for q in ctx.all("SQUAD_TEMPLATE"):
        for cat in ("leader", "squad", "squad2", "choosefrom list", "slaves"):
            for r in live(q, cat):
                users[r.target].append((q, cat))
    for p in R["packages"]:
        take = []
        for sid, _ in p["characters"]:
            c = ctx.find("CHARACTER", None, sid)
            us = users.get(sid, [])
            own = [r.target for r in live(c, "dialogue package")]
            free = [q for q, cat in us if not live(q, "dialog leader" if cat == "leader" else "dialog squad")]
            why = None
            if c.values.get("unique"):
                why = "unique"
            elif any(q.sid in start or any(r.target == player for r in live(q, "faction")) for q, _ in us):
                why = "player"
            elif not any(q.sid in placed for q in free):
                why = "no_free_squad"
            elif any(reacts(x) for x in own):
                why = "reacts"
            elif not own and any(d.target != base for q in free for f in live(q, "faction") for d in live(M[f.target], "dialog default")):
                why = "faction_default"
            if why:
                s.report[f"brains_witness_skip:{why}"] += 1
            else:
                take.append(c.sid)
        if not take:
            continue
        dialog = ctx.find("DIALOGUE", None, p["dialog"][0])
        pkg = s.new("DIALOGUE_PACKAGE", p["name"], refs={"dialogs": [Ref(dialog.sid, ev, 0, 0)], "inheritsFrom": [Ref(base, 0, 0, 0)]})
        for sid in take:
            s.add_refs(sid, "dialogue package", [Ref(pkg.sid, 0, 0, 0)])
        s.report[f"brains_witness:{p['name']}"] = len(take)


def formation(ctx, s, R):
    """FACTION "squad formation" of the listed factions (rules), written only where it differs."""
    for sid, _ in R["factions"]:
        f = ctx.find("FACTION", None, sid)
        if f.values.get("squad formation") != R["value"]:
            s.change(f.sid, values={"squad formation": R["value"]})
            s.report["brains_formation"] += 1
