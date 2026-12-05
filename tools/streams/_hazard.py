"""Hazard lands (docs/ideas/hazard-lands.md): the one home of the native/passer audit used by the wardrobe stream (templates adapted)
and the economy stream (shops given the natives' kit). Merged base view in, plain dicts out; nothing is written here."""
import collections
import json
import re

import kmod
from kmod import Ref

HZ = {1: "dust", 2: "acid", 3: "burn", 4: "gas"}
HARM = ("acid", "burn", "gas")
NEED = 0.6                      # protection (amount x chance) that counts as adapted; the audit threshold
GUARD_CLASS = (1, 2)            # NPC class: law enforcement, military = who stands outside the walls (gate guards, patrols)
SLAVE_RX = re.compile(r"slave|prisoner|captive", re.I)
_DEL = getattr(kmod, "DELETED_REF", None)


def live(M, refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != _DEL and r.target in M]


def weather_hz(M, w):
    out = {}
    at = w.values.get("affect type")
    if at in HZ:
        out[HZ[at]] = float(w.values.get("affect strength") or 0)
    for r in live(M, w.refs.get("effects", [])):
        e = M[r.target]
        a = e.values.get("affect type")
        if a in HZ and r.v0 > 0 and e.values.get("type") != 7:   # type 7 = lightning strike
            out[HZ[a]] = max(out.get(HZ[a], 0), float(e.values.get("effect strength max") or 0))
    return out


def lands(M):
    """BIOME_GROUP name -> (hazards {name: strength}, item); only lands with a hurting hazard (dust is a debuff)."""
    out = {}
    for b in (it for it in M.values() if it.type_name == "BIOME_GROUP"):
        hz = collections.defaultdict(float)
        for rs in live(M, b.refs.get("seasons", [])):
            se = M[rs.target]
            lim = float(se.values.get("weather strength limit max", 1) or 0)
            for rw in live(M, se.refs.get("weathers", [])):
                for k, v in weather_hz(M, M[rw.target]).items():
                    hz[k] = max(hz[k], v * (lim if k in ("dust", "acid") else 1))
        hz = {k: v for k, v in hz.items() if k in HARM and v > 0}
        if hz:
            out[b.name] = (hz, b)
    return out


def clothing(M, sid, delta=None):
    """Effective clothing refs {target: Ref} of a character: the base view plus a stream's own pending change (delta = ModBuilder.items)."""
    cur = {r.target: r for r in live(M, M[sid].refs.get("clothing", []))}
    d = (delta or {}).get(sid)
    if d is not None:
        for r in d.refs.get("clothing", []):
            if (r.v0, r.v1, r.v2) == _DEL:
                cur.pop(r.target, None)
            elif r.target in M:
                cur[r.target] = r
    return cur


def races_of(M, ch, sq):
    rs = live(M, ch.refs.get("race", []))
    if rs:
        return rs
    for src in (ch, sq):
        for fr in live(M, src.refs.get("faction", [])):
            f = M[fr.target]
            for c in ("races", "race"):
                if live(M, f.refs.get(c, [])):
                    return live(M, f.refs.get(c, []))
    return []


def immune(M, ch, sq):
    """Hazards every race of the character's race list is immune to (weather immunity0..5)."""
    out = None
    for r in races_of(M, ch, sq):
        s = {HZ[v] for k, v in M[r.target].values.items() if k.startswith("weather immunity") and v in HZ}
        out = s if out is None else (out & s)
    return out or set()


def prot_of(M, item, h):
    """Protection amount of an item against hazard h (0 if it does not list h)."""
    amt = float(item.values.get("weather protection amount") or 0)
    if amt <= 0:
        return 0.0
    return amt if any(k.startswith("weather protection") and k != "weather protection amount" and HZ.get(v) == h
                      for k, v in item.values.items()) else 0.0


def protection(M, cl):
    p = collections.defaultdict(float)
    for t, r in cl.items():
        if r.v0 < 0:
            continue
        it = M[t]
        for h in HARM:
            a = prot_of(M, it, h)
            if a:
                p[h] += a * min(1.0, (r.v1 / 100.0 if r.v1 else 1.0))
    return p


def fit(M, ch, sq, h, delta=None):
    return (ch.type_name == "ANIMAL_CHARACTER" or h in immune(M, ch, sq) or protection(M, clothing(M, ch.sid, delta)).get(h, 0) >= NEED)


def _faction_names(M, sq):
    return {M[r.target].name for r in live(M, sq.refs.get("faction", []))}


def members(M, sq, cats=("leader", "squad", "squad2")):
    return [M[x.target] for c in cats for x in live(M, sq.refs.get(c, [])) if M[x.target].type_name in ("CHARACTER", "ANIMAL_CHARACTER")]


def natives(ctx, wr):
    """Native squads of every hazard land -> {land: {"hz": {...}, "squads": {sq sid: {"need": {h}, "why": str}}}}.
    Native = the squad's faction holds a town in the land or owns the region (world_ref), or the squad spawns only in lands carrying
    the same hazard; town residents and bar squads of the land's own towns are the land's. Roamers that fail all of it are passers."""
    M = ctx.M
    L = lands(M)
    allb = {b.name: b for b in M.values() if b.type_name == "BIOME_GROUP"}
    spawn_lands = collections.defaultdict(set)         # squad sid -> every land (any hazard or none) it spawns in
    for n, b in allb.items():
        for r in live(M, b.refs.get("homeless spawns", [])):
            spawn_lands[r.target].add(n)
    towns_by_name = collections.defaultdict(list)
    for t in M.values():
        if t.type_name == "TOWN" and not t.values.get("REMOVED"):
            towns_by_name[t.name].append(t)
    out = {}
    for n, (hz, b) in sorted(L.items()):
        reg = wr["regions"].get(n, {})
        fac = set(reg.get("owners") or [])
        tl = [(k, t) for k, t in wr["towns"].items() if t.get("region") == n]
        for _, t in tl:
            fac.add(t.get("owner"))
        fac -= {None, "No Faction"}
        squads, tsids = {}, set()
        for r in live(M, b.refs.get("homeless spawns", [])):
            sq = M[r.target]
            need, why = set(), ""
            if _faction_names(M, sq) & fac:
                need, why = set(hz), "faction"
            else:
                need = {h for h in hz if all(h in L.get(x, ({},))[0] for x in spawn_lands[sq.sid])}
                why = "spawn"
            if need:
                squads[sq.sid] = {"need": need, "why": why}
        for _, t in tl:
            for tt in towns_by_name.get(t["name"], [])[:1]:
                tsids.add(tt.sid)
                for c in ("residents", "bar squads"):
                    for r in live(M, tt.refs.get(c, [])):
                        sq = M[r.target]
                        if sq.type_name == "SQUAD_TEMPLATE" and not SLAVE_RX.search(sq.name or "") and sq.sid not in squads                                 and any(m.values.get("NPC class") in GUARD_CLASS for m in members(M, sq)):
                            squads[sq.sid] = {"need": set(hz), "why": "town"}
        out[n] = {"hz": hz, "squads": squads, "biome": b.sid, "town_sids": tsids, "factions": fac, "towns": [t["name"] for _, t in tl]}
    return out


def native_members(M, sq, info):
    """The characters of a native squad that must be adapted: all non-animals; in a town's own squad only its guards and soldiers."""
    ms = [m for m in members(M, sq) if m.type_name == "CHARACTER"]
    return [m for m in ms if m.values.get("NPC class") in GUARD_CLASS] if info["why"] == "town" else ms


def town_shops(M, tname_towns):
    """Clothing VENDOR_LIST sids sold by the shop squads (residents, bar squads) of a TOWN record."""
    out = {}
    for tt in tname_towns[:1]:
        for c in ("residents", "bar squads"):
            for r in live(M, tt.refs.get(c, [])):
                for v in live(M, M[r.target].refs.get("vendors", [])):
                    vl = M[v.target]
                    if vl.type_name == "VENDOR_LIST" and live(M, vl.refs.get("clothing", [])):
                        out.setdefault(vl.sid, set()).add(r.target)
    return out


GROUP_PREF = ("armour:hat", "armour:belt", "armour:shirt", "armour:boots", "armour:legs", "armour:body")   # least costly slot to refit first
WORN_MIN = 50                   # a piece counts as worn by a template when its chance is at least this (percent)


def _races(M, ch, sq):
    return {r.target for r in races_of(M, ch, sq)}


class Plan:
    """Native squads adapted: pieces worn by adapted natives, per land and hazard, found once in the merged base view."""

    def __init__(self, ctx, wr, cat, culture_of=None, gear_ok=None, delta=None, rules=None):
        self.ctx, self.M, self.delta = ctx, ctx.M, delta
        self.rules = rules or {}
        self.cat = {x["sid"]: x for x in cat if x.get("type") == "ARMOUR" and not x.get("race_lock")}
        self.culture_of, self.gear_ok = culture_of, gear_ok
        self.wr = wr
        self.N = natives(ctx, wr)
        self.pass_rx = re.compile(self.rules.get("passer_name_rx") or r"^\b$", re.I)
        self.pass_fac = set(self.rules.get("passer_factions") or [])
        M = self.M
        # protective pieces worn (chance >= WORN_MIN) by a fit template, by hazard: item -> {faction name: n}, item -> races
        self.by_fac = {h: collections.defaultdict(collections.Counter) for h in HARM}
        self.races = {h: collections.defaultdict(set) for h in HARM}
        for sq in (x for x in M.values() if x.type_name == "SQUAD_TEMPLATE"):
            facs = _faction_names(M, sq)
            for m in members(M, sq):
                if m.type_name != "CHARACTER":
                    continue
                cl = clothing(M, m.sid)
                for t, r in cl.items():
                    if r.v0 < 0 or r.v1 < WORN_MIN or t not in self.cat:
                        continue
                    for h in HARM:
                        if prot_of(M, M[t], h) >= NEED and fit(M, m, sq, h):
                            for f in facs:
                                self.by_fac[h][f][t] += 1
                            self.races[h][t] |= _races(M, m, sq)
        # the land's natives: items worn by adapted natives of the land, per hazard
        self.land_items = {n: {h: collections.defaultdict(collections.Counter) for h in d["hz"]} for n, d in self.N.items()}
        for n, d in self.N.items():
            for sid, info in d["squads"].items():
                if self.passer(M[sid]):
                    continue
                for m in native_members(M, M[sid], info):
                    for h in d["hz"]:
                        if h in info["need"] and fit(M, m, M[sid], h):
                            for t, r in clothing(M, m.sid).items():
                                if r.v0 >= 0 and r.v1 >= WORN_MIN and t in self.cat and prot_of(M, M[t], h) >= NEED:
                                    for f in _faction_names(M, M[sid]) or {""}:
                                        self.land_items[n][h][f][t] += 1

    def passer(self, sq):
        return bool(self.pass_rx.search(sq.name or "") or _faction_names(self.M, sq) & self.pass_fac)

    def pick(self, land, h, facs, races, shop_items=(), exclude=(), slot_ok=None):
        """Source piece for hazard h: (item sid, tier) or None. Tiers: the same faction's adapted natives of the land, the land's
        adapted natives, the same faction elsewhere, an item of the same culture sold in the land. Wearer races must share one
        with the character (a body of another race does not fit)."""
        M = self.M
        li = self.land_items[land][h]

        def ok_race(t):
            w = self.races[h].get(t)
            return not races or not w or bool(w & races)

        def best(cnt):
            c = [(n, t) for t, n in cnt.items() if ok_race(t) and t not in exclude and (slot_ok is None or slot_ok(t))]
            return min(c, key=lambda z: (GROUP_PREF.index(self.cat[z[1]]["group"]) if self.cat[z[1]]["group"] in GROUP_PREF else 9, -z[0], z[1]))[1] if c else None
        same = collections.Counter()
        for f in facs:
            same.update(li.get(f, {}))
        t = best(same)
        if t:
            return t, "land_faction"
        allc = collections.Counter()
        for cnt in li.values():
            allc.update(cnt)
        t = best(allc)
        if t:
            return t, "land"
        el = collections.Counter()
        for f in facs:
            el.update(self.by_fac[h].get(f, {}))
        t = best(el)
        if t:
            return t, "faction"
        cid = self.culture_of(next(iter(facs))) if (self.culture_of and facs) else None
        sold = collections.Counter({x: 1 for x in shop_items if x in self.cat and x not in exclude and (slot_ok is None or slot_ok(x)) and prot_of(M, M[x], h) >= NEED and
                                    (cid is None or (self.gear_ok and self.gear_ok(self.cat[x], cid, "trade")))})
        t = best(sold) if cid else None
        return (t, "culture_shop") if t else None

    def land_shop_items(self, land):
        """Clothing items sold by the shops of the land's own towns."""
        M = self.M
        byname = collections.defaultdict(list)
        for t in M.values():
            if t.type_name == "TOWN" and not t.values.get("REMOVED"):
                byname[t.name].append(t)
        out = set()
        for tn in self.N[land]["towns"]:
            for v in town_shops(M, byname.get(tn, [])):
                out |= {x.target for x in live(M, M[v].refs.get("clothing", []))}
        return out

    def cloth(self, t):
        """A catalog item that is no armour: tier T0 and armour class T0 (rags, robes, hats of cloth)."""
        x = self.cat.get(t)
        return bool(x) and x.get("tier") == "T0" and x.get("arms") in (None, "", "T0")

    def adapt(self):
        """-> (changes {key: entry}, rows [(land, squad name, char name, hazard, tier | reason)], counters).
        A non-passer native squad member whose protection (race immunity, or worn pieces with the pending delta) is below NEED gets one
        source piece per missing hazard, chance 100, into a slot that is empty or holds cloth only (never armour; with armour in every
        slot that could carry a piece the member is left: hazard_armour_left). A template that a squad outside the land's natives also
        uses is never changed itself: with rule copy_shared a copy (key "haz:<land>:<template sid>") takes the piece and only the
        land's native squads get the copy; without it the member is left (hazard_shared_left).
        entry = {"src": char sid, "copy": bool, "land": str, "add": {item: Ref}, "del": [item], "squads": {native squad sids using it}}."""
        M, rep = self.M, collections.Counter()
        changes, rows = {}, []
        users = collections.defaultdict(set)
        for sq in (x for x in M.values() if x.type_name == "SQUAD_TEMPLATE"):
            for m in members(M, sq):
                users[m.sid].add(sq.sid)
        copy_on = bool(self.rules.get("copy_shared"))
        for n, d in sorted(self.N.items()):
            shop = None
            land_sq = {sid for sid in d["squads"] if not self.passer(M[sid])}
            for sid, info in sorted(d["squads"].items()):
                sq = M[sid]
                if self.passer(sq):
                    rep["passer_squads:" + n] += 1
                    continue
                rep["native_squads:" + n] += 1
                touched = False
                for m in native_members(M, sq, info):
                    shared = not users[m.sid] <= land_sq
                    key = "haz:%s:%s" % (n, m.sid) if shared else m.sid
                    cl = clothing(M, m.sid, self.delta)
                    ch = changes.get(key)
                    if ch:
                        for g in ch["del"]:
                            cl.pop(g, None)
                        cl.update(ch["add"])
                    for h in sorted(info["need"]):
                        if h in immune(M, m, sq) or protection(M, cl).get(h, 0) >= NEED:
                            continue
                        if shared and not copy_on:
                            rows.append((n, sq.name, m.name, h, "shared"))
                            rep["shared_left"] += 1
                            break
                        if shop is None:
                            shop = self.land_shop_items(n)
                        facs, races = _faction_names(M, sq) or {""}, _races(M, m, sq)

                        def slot_ok(t, cl=cl):
                            grp = self.cat[t]["group"]
                            return all(self.cloth(x) for x in cl if x != t and x in self.cat and self.cat[x]["group"] == grp)
                        got = self.pick(n, h, facs, races, shop, slot_ok=slot_ok)
                        if got is None:
                            why = "armour" if self.pick(n, h, facs, races, shop) else "no_source"
                            rows.append((n, sq.name, m.name, h, why))
                            rep[("armour_left" if why == "armour" else "no_source")] += 1
                            continue
                        t, tier = got
                        grp = self.cat[t]["group"]
                        ch = changes.setdefault(key, {"src": m.sid, "copy": shared, "land": n, "add": {}, "del": [], "squads": set()})
                        dead = [x for x in cl if x != t and x in self.cat and self.cat[x]["group"] == grp]
                        for x in dead:
                            cl.pop(x, None)
                            ch["add"].pop(x, None)
                        ch["del"] += [x for x in dead if x not in ch["del"]]
                        r = Ref(t, 1, 100, 0)
                        cl[t] = r
                        ch["add"][t] = r
                        rows.append((n, sq.name, m.name, h, tier))
                        rep["tier:" + tier] += 1
                        touched = True
                if touched:
                    rep["squads_adapted:" + n] += 1
            for key, ch in changes.items():
                if ch["land"] == n and ch["copy"]:
                    ch["squads"] = {q for q in users[ch["src"]] if q in land_sq}
        rep["templates_adapted"] = sum(1 for c in changes.values() if not c["copy"])
        rep["copied"] = sum(1 for c in changes.values() if c["copy"])
        return changes, rows, rep

    def apply(self, s, changes, rep, reg):
        """Write the plan into stream s. A template used only by the land's natives is edited; a shared one is copied (copy_record of
        bar_caps, sid from the synergy registry, key "haz:<land>:<template sid>") and the copy is swapped into the land's native
        squads only: in place when the land alone holds the squad, else into a copy of the squad (key "haz:<land>:<squad sid>") that
        replaces the original in the land's own lists (its biome spawns and towns). The originals are never changed."""
        import bar_caps
        import pa_zone
        ctx, M = self.ctx, self.M
        W = pa_zone.World(ctx, s, pa_zone.load_rules())
        swap = collections.defaultdict(dict)       # land -> {char sid: copy sid}
        for key, ch in sorted(changes.items()):
            adds = list(ch["add"].values())
            if not ch["copy"]:
                s.change(ch["src"], set_refs={"clothing": adds}, del_refs={"clothing": ch["del"]} if ch["del"] else None)
                continue
            c = bar_caps.copy_record(ctx, s, W, ch["src"], reg.sid(key))
            gone = set(ch["del"]) | {r.target for r in adds}
            c.refs["clothing"] = [r for r in c.refs.get("clothing", []) if r.target not in gone] + adds
            if ch["src"] in getattr(ctx, "weapon_dealt", ()):
                ctx.weapon_dealt.add(c.sid)
            swap[ch["land"]][ch["src"]] = c.sid
            rep["copied_chars"] += 1
        need = {q for n in swap for q in self.N[n]["squads"]}
        held = collections.defaultdict(set)
        for sid in set(W.F) | set(s.mb.items):
            it = W.get(sid)
            if it is None:
                continue
            for cat, rs in it.refs.items():
                for r in rs:
                    if r.target in need and (r.v0, r.v1, r.v2) != _DEL:
                        held[r.target].add((sid, cat))
        for n in sorted(swap):
            d = self.N[n]
            mine = {(d["biome"], "homeless spawns")} | {(t, c) for t in d["town_sids"] for c in ("residents", "bar squads", "default resident")}
            for q in sorted(sq for sq, info in d["squads"].items() if not self.passer(M[sq])):
                src = W.get(q)
                cats = [c for c in ("leader", "squad", "squad2", "squad3") if any(r.target in swap[n] for r in live(M, src.refs.get(c, [])))]
                if not cats:
                    continue
                if held[q] <= mine:   # the land alone holds the squad: its members are swapped in place
                    for c in cats:
                        old = [r for r in live(W.F, W.get(q).refs.get(c, [])) if r.target in swap[n]]
                        for r in old:
                            s.overrides.add((q, "r:%s>%s" % (c, r.target)))
                            s.overrides.add((q, "r:%s>%s" % (c, swap[n][r.target])))
                        pa_zone._edit(ctx, s, W, q, c, put=[Ref(swap[n][r.target], r.v0, r.v1, r.v2) for r in old], drop=[r.target for r in old])
                    rep["squads_swapped"] += 1
                    continue
                nq = bar_caps.copy_record(ctx, s, W, q, reg.sid("haz:%s:%s" % (n, q)))
                for c in cats:
                    nq.refs[c] = [Ref(swap[n].get(r.target, r.target), r.v0, r.v1, r.v2) for r in nq.refs.get(c, [])]
                for h, c in sorted(held[q] & mine):
                    old = [r for r in live(W.F, W.get(h).refs.get(c, [])) if r.target == q]
                    for t in (q, nq.sid):
                        s.overrides.add((h, "r:%s>%s" % (c, t)))
                    pa_zone._edit(ctx, s, W, h, c, put=[Ref(nq.sid, r.v0, r.v1, r.v2) for r in old[:1]], drop=[q])
                    rep["list_swaps"] += 1
                rep["squads_copied"] += 1
