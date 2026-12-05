"""Shared norms for streams (owned by the integrator). The only source of money norms is rules/streams/economy.json."""
import os as _kp_os, sys as _kp_sys  # noqa: E401
_kp_sys.path.append(_kp_os.path.normpath(_kp_os.path.join(_kp_os.path.dirname(_kp_os.path.abspath(__file__)), "..")))
from paths import ROOT as KMM_ROOT  # noqa: E402  (T-002: repo root from tools/paths.py, no literal)
import json
import re

_ECON = (KMM_ROOT + r"\rules\streams\economy.json")
_mr = None


def money_norm(it, mult=1.0):
    """New money min/max for a character by its NPC class (raise only) or {} if no change is needed.
    mult: share of the norm by place (rules economy money_by_role.place; 1.0 - the full norm, as before)."""
    global _mr
    if _mr is None:
        _mr = json.load(open(_ECON, encoding="utf-8"))["money_by_role"]
    for cap in _mr.get("cap_by_name_rx", []):   # B4 N10: the hungry - a couple of coins (a decrease, the only exception to "raise only")
        if re.search(cap["rx"], it.name or "", re.I):
            want = {"money min": cap["min"], "money max": cap["max"]}
            cur = {"money min": int(it.values.get("money min", 0)), "money max": int(it.values.get("money max", 200))}
            return want if want != cur else {}
    rule = _mr.get(str(it.values.get("NPC class")))
    if not rule or it.values.get("slave", 0) or any(x.lower() in it.name.lower() for x in _mr["skip_name_contains"]):
        return {}
    cmin, cmax = int(it.values.get("money min", 0)), int(it.values.get("money max", 200))
    rmin, rmax = int(round(rule["min"] * mult)), int(round(rule["max"] * mult))
    nmin, nmax = max(cmin, rmin), max(cmax, rmax, rmin)
    return {"money min": nmin, "money max": nmax} if (nmin, nmax) != (cmin, cmax) else {}


def role_of(it):
    global _mr
    if _mr is None:
        money_norm(it)
    r = _mr.get(str(it.values.get("NPC class")))
    return r["role"] if r else None


def rival_tier(M, sq, tiers):
    """Power tier of a rival squad (RIVALS Q1, rules/streams/fix.json rivals.tiers): (weak|mid|strong, pw),
    pw = maximum combat stats among the leader/member CHARACTER (0 - stats not set)."""
    pw = max([M[r.target].values.get("combat stats", 0) or 0 for c in ("leader", "squad", "squad2")
              for r in sq.refs.get(c, []) if r.target in M and M[r.target].type_name == "CHARACTER"] or [0])
    return ("weak" if pw < tiers["weak_below"] else ("strong" if pw >= tiers["strong_from"] else "mid")), pw


# --- firearm geography (B4 N9/I8; knobs: rules/streams/wardrobe.json context.firearms.geo) ----------------
class GunGeo:
    """Where guns are made and how firearms thin out with distance. Workshops come from data: faction towns named by geo.hub_faction_rx
    (Iron Hearth, Dreg Gunworks) and towns whose shops hold a "weapon" list (>= hub_list_min guns in crossbows, share >= hub_list_share).
    Coordinates - rules/conductor.json town_info (+ the camp host from rules/cleanup.json, + the base for an override town)."""

    def __init__(self, ctx, geo, firearm_sids):
        import os
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.g, self.M, self.fire = geo, ctx.M, set(firearm_sids)
        ti = (__import__("sys").path.insert(0, os.path.join(root, "tools", "build")) or __import__("conductor_data").load()).get("town_info", {})
        camps = {c["camp"]: c["host"] for c in json.load(open(os.path.join(root, "rules", "cleanup.json"), encoding="utf-8")).get("camps", [])}
        self.pos = {k: (v["x"], v["z"]) for k, v in ti.items() if v.get("x") is not None}
        for camp, host in camps.items():
            if camp not in self.pos and host in self.pos:
                self.pos[camp] = self.pos[host]
        for t in ctx.M.values():     # override-town lives where its base lives
            if t.type_name == "TOWN" and t.sid not in self.pos:
                for r in t.refs.get("override town", []):
                    if r.target in self.pos:
                        self.pos[t.sid] = self.pos[r.target]
                        break
        self.towns = [t for t in ctx.all("TOWN")]
        self.hubs = {}    # sid -> (name, (x, z), why)
        rx = re.compile(geo["hub_faction_rx"], re.I)
        for t in self.towns:
            fr = t.refs.get("faction")
            if t.sid in self.pos and fr and fr[0].target in ctx.M and rx.search(ctx.M[fr[0].target].name or ""):
                self.hubs[t.sid] = (t.name, self.pos[t.sid], "faction " + ctx.M[fr[0].target].name)
        self.gun_lists = {}
        for v in ctx.all("VENDOR_LIST"):
            cb = [r.target for r in v.refs.get("crossbows", [])]
            nf = sum(1 for x in cb if x in self.fire)
            if cb and nf >= geo["hub_list_min"] and nf / len(cb) >= geo["hub_list_share"]:
                self.gun_lists[v.sid] = (v.name, nf, len(cb))
        for t in self.towns:
            if t.sid in self.pos and t.sid not in self.hubs:
                for sq in self.town_squads(t):
                    hit = [r.target for r in sq.refs.get("vendors", []) if r.target in self.gun_lists]
                    if hit:
                        self.hubs[t.sid] = (t.name, self.pos[t.sid], "shop list " + self.gun_lists[hit[0]][0])
                        break

    def town_squads(self, t):
        return [self.M[r.target] for c in ("residents", "bar squads", "roaming squads") for r in t.refs.get(c, [])
                if r.target in self.M and self.M[r.target].type_name in ("SQUAD_TEMPLATE", "UNIQUE_SQUAD_TEMPLATE")]

    def dist(self, p):
        return min((((p[0] - h[1][0]) ** 2 + (p[1] - h[1][1]) ** 2) ** 0.5 for h in self.hubs.values()), default=1e9)

    def mult(self, p):
        """Frequency multiplier of firearms at point p: near_boost at a workshop, 1.0 up to near_r, linearly down to far_mult at far_r."""
        g, d = self.g, self.dist(p)
        if d <= g["boost_r"]:
            return g["near_boost"]
        k = max(0.0, min(1.0, (g["far_r"] - d) / (g["far_r"] - g["near_r"])))
        return g["far_mult"] + (1.0 - g["far_mult"]) * k

    def maps(self):
        """(char -> [pos]) and (vendor list -> [pos]) by towns: residents/bars/roaming squads and their shops."""
        chars, lists = {}, {}
        for t in self.towns:
            p = self.pos.get(t.sid)
            if p is None:
                continue
            for sq in self.town_squads(t):
                for c in ("leader", "squad", "squad2"):
                    for r in sq.refs.get(c, []):
                        chars.setdefault(r.target, []).append(p)
                for r in sq.refs.get("vendors", []):
                    lists.setdefault(r.target, []).append(p)
        return chars, lists


# --- one tier scale (T-006 step 1, ADR 0004): arms tier per item, weapon maker rank -----------------------------------
ARMS = ("T0", "T1", "T2", "T3", "T4", "T5", "RELIC")   # tools/arms_audit.py TIERS, weakest first
_CAT = KMM_ROOT + r"\data\catalog.json"
_WARD = KMM_ROOT + r"\rules\streams\wardrobe.json"
_arms = None
_makers = None


def arms_rank(tier):
    """Index of an arms tier on the scale (T0 = 0 .. RELIC = 6); None for None or an unknown name."""
    return ARMS.index(tier) if tier in ARMS else None


def arms_tier(sid):
    """Arms tier (T0..T5 | RELIC) of an item: field `arms` of data/catalog.json (tools/catalog.py arms_scale: arms_audit.plan t1,
    or the group percentile for slots the arms scale does not grade). None: the item is not in the catalog."""
    global _arms
    if _arms is None:
        _arms = {x["sid"]: x.get("arms") for x in json.load(open(_CAT, encoding="utf-8"))["items"]}
    return _arms.get(sid)


def _maker_order():
    global _makers
    if _makers is None:
        rows = json.load(open(_WARD, encoding="utf-8"))["weapon_level_order"]
        _makers = {r["sid"]: (k, r) for k, r in enumerate(rows)}
    return _makers


def maker_rank(sid):
    """Quality rank of a WEAPON_MANUFACTURER: its index in rules/streams/wardrobe.json weapon_level_order (0 = worst).
    An unlisted maker raises KeyError (the build check maker_check names it first)."""
    return _maker_order()[sid][0]


def maker_info(sid):
    """The weapon_level_order entry of a maker (sid, name, mod, level, max, grades); KeyError if unlisted."""
    return _maker_order()[sid][1]


def maker_entry(ctx, it):
    """weapon_level_order entry of a WEAPON_MANUFACTURER record from the build view: level = mean overall level of its weapon
    models (ref val0, weighted by val1 chance), max = best model level, grades = [model name, level, chance]."""
    ms = [(ctx.M[r.target].name if r.target in ctx.M else r.target, int(r.v0), int(r.v1)) for r in it.refs.get("weapon models", [])]
    w = sum(m[2] for m in ms)
    lvl = round(sum(m[1] * m[2] for m in ms) / w, 1) if w else 0.0
    return {"sid": it.sid, "name": it.name, "mod": ctx.origin.get(it.sid, "?"), "level": lvl, "max": max([m[1] for m in ms] or [0]),
            "grades": [list(m) for m in sorted(ms, key=lambda m: (m[1], m[0]))]}


def maker_key(e):
    return (e["level"], e["max"], e["sid"])


def scale_check(ctx):
    """Build check (T-006 step 1). Errors: a WEAPON_MANUFACTURER of the build missing from weapon_level_order (the message
    prints the entry and its place), a listed maker gone from the build, a catalog item without `arms`."""
    errors = []
    order = _maker_order()
    have = {it.sid: it for it in ctx.M.values() if it.type_name == "WEAPON_MANUFACTURER"}
    rows = sorted((r for _, r in order.values()), key=lambda r: order[r["sid"]][0])
    for sid, it in sorted(have.items()):
        if sid not in order:
            e = maker_entry(ctx, it)
            after = [r["sid"] for r in rows if maker_key(r) <= maker_key(e)]
            errors.append("SCALE: weapon maker %s \"%s\" not in rules/streams/wardrobe.json weapon_level_order; add after %s: %s"
                          % (sid, it.name, after[-1] if after else "(first)", json.dumps(e, ensure_ascii=False)))
    errors += ["SCALE: weapon_level_order lists %s \"%s\", not in the build" % (sid, r["name"]) for sid, (_, r) in sorted(order.items()) if sid not in have]
    try:
        miss = [x["sid"] for x in json.load(open(_CAT, encoding="utf-8"))["items"] if x.get("arms") not in ARMS]
    except (OSError, ValueError, KeyError) as e:
        miss = ["catalog unreadable: %s" % e]
    if miss:
        errors.append("SCALE: %d catalog items without an arms tier (run python -I -X utf8 tools/catalog.py): %s" % (len(miss), miss[:5]))
    return errors

# --- town guard (T-006 step 2: moved from atlas.stronghold, one test for atlas and the gear map) ----------------------
_guard_rx = {}


def is_guard(ctx, q, sh=None):
    """A town guard squad: an AI package matching stronghold guard_ai_regex and not guard_ai_exclude, the squad name not
    matching guard_name_exclude (rules/streams/atlas.json stronghold; sh = that dict when the caller already holds it)."""
    if sh is None:
        sh = json.load(open(KMM_ROOT + r"\rules\streams\atlas.json", encoding="utf-8"))["stronghold"]
    key = (sh["guard_ai_regex"], sh["guard_ai_exclude"], sh.get("guard_name_exclude") or "$^")
    rx = _guard_rx.get(key)
    if rx is None:
        rx = _guard_rx[key] = tuple(re.compile(x, re.I) for x in key)
    g_rx, g_ex, n_ex = rx
    names = [ctx.M[r.target].name or "" for r in q.refs.get("AI packages", []) if r.target in ctx.M]
    return not n_ex.search(q.name or "") and any(g_rx.search(a) and not g_ex.search(a) for a in names)


# --- vanilla record by first loader (T-012 step 2) ---------------------------------------------------------------------
def is_vanilla(ctx, sid):
    """True when a vanilla file (ctx.van: gamedata.base, Newwworld, Dialogue, rebirth) loads the record first. The sid suffix says
    nothing: Greenlander is 17-gamedata.quack, Shek 5276-chareditor, Hive Prince 5346-stick_people, all first loaded by gamedata.base."""
    van = getattr(ctx, "_van_names", None)
    if van is None:
        van = ctx._van_names = {n for n, _, _ in ctx.van}
    return ctx.origin.get(sid) in van


# --- strength of a template (T-007 step 4: moved from living._level; STATS first) ---------------------------------------
STAT_F = ("combat stats", "ranged stats", "unarmed stats", "stealth stats", "strength")
_STATS_SKILLS = ("attack", "defence", "katana", "sabres", "hackers", "heavy weapons", "blunt", "poles", "unarmed", "bow")


def live_refs(refs):
    """Refs of a category without the deleted ones."""
    import kmod
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


def level(M, ch):
    """Strength of a template: its STATS record if it has one (fcs: CHARACTER stats -> STATS), else the stat fields."""
    st = [M[r.target] for r in live_refs(ch.refs.get("stats", [])) if r.target in M]
    vals = st[0].values if st else ch.values
    xs = [float(v) for k, v in vals.items() if isinstance(v, (int, float)) and not isinstance(v, bool)
          and (not st or k in _STATS_SKILLS) and (st or k in STAT_F)]
    return max(xs) if xs else 0.0
