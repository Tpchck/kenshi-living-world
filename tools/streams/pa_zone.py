"""Power armour lives outside civilization (playtest 21.11: a Drifters squad in terminator armour started a fight with the
guards of a United Cities town and razed it; another squad of Khorne cultists sat in the next town). Rules: rules/streams/
fix.json "pa_zone"; step of the fix stream, after living (its survivor squads) and before the guards.

A squad is a power-armour squad when its faction is not civilized and a member (leader, squad, squad2, squad3, choosefrom
list) wears power armour: an item with a power armour name (rules/living.json survivors.power_rx) or of an arms power armour
set (pa_sets, tools/arms_audit.py), with weight in its slot group (clothing v1 by catalog group; weapons and crossbows v2 over
the whole list) at least wear_share_min. The whole RELIC tier counts only for KMM squads (living: guard_bars, the survivors'
veterans). Civilized squads and squads with no faction (in a town they take its faction) are at home: the leaders wear relic
sets on purpose (Holy Lord Phoenix, Tengu). ADR 0004 (T-006 step 3): bars and town staff of every faction, civilized
included, wear nothing above the place cap - no RELIC, no power armour (tools/streams/bar_caps.py, the next fix step).

  towns    no power-armour squad of another faction in any squad list of a town of a civilized faction (town_types:
           outpost, town, village, slave camp, military, prison) or in a civilized faction's FACTION bar squads;
  biomes   none in the homeless spawns of a biome that holds such a town; in the other (remote) biomes their total weight
           is at most max(1, floor(biome_share_max x the rest of the biome's weight)): rare, a few squads at most.
Towns of other factions (40k camps, nests) keep their own squads. The lever is removing the ref or lowering its weight
(third-party and earlier KMM layers); refs this stream adds itself must already obey; guard() fails the build otherwise.
"""
import collections
import json
import math
import os
import re

import kmod
from kmod import Ref

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MEMBERS = ("leader", "squad", "squad2", "squad3", "choosefrom list")
GEAR = ("clothing", "weapons", "crossbows")


def load_rules():
    return json.load(open(os.path.join(ROOT, "rules", "streams", "fix.json"), encoding="utf-8")).get("pa_zone") or {}


def _live(refs):
    return [r for r in refs if (r.v0, r.v1, r.v2) != kmod.DELETED_REF]


class World:
    """The world as KMM_Fix sees it so far: stream view + late world mods (Reactive World) + this stream's own changes."""

    def __init__(self, ctx, s, R):
        import rw_world
        self.ctx, self.s, self.R = ctx, s, R
        self.F = rw_world.full_view(ctx)
        L = json.load(open(os.path.join(ROOT, "rules", "living.json"), encoding="utf-8"))
        self.power = re.compile(L["bars"]["survivors"]["power_rx"], re.I)
        self.share_min = float(R["wear_share_min"])
        self.civ_names = set(R["civilized_factions"])
        self.civ = {sid for sid, it in self.F.items() if it.type_name == "FACTION" and it.name in self.civ_names}
        self.types = set(R["town_types"])
        self.pa_sets = set(R["pa_sets"])
        self._wear = {}

    def base(self, sid):
        return self.F.get(sid)

    def get(self, sid):
        own, base = self.s.mb.items.get(sid), self.F.get(sid)
        if own is None:
            return base
        if base is None or own.change == kmod.CHANGE_NEW:
            return own
        m = {sid: kmod._copy(base)}
        kmod.apply(m, kmod.ModFile(items=[own]), removed=False)
        return m.get(sid)

    def sids(self, tname):
        out = [sid for sid, it in self.F.items() if it.type_name == tname]
        out += [sid for sid, it in self.s.mb.items.items() if it.change == kmod.CHANGE_NEW and it.type_name == tname]
        return sorted(sid for sid in set(out) if self.alive(sid))

    def alive(self, sid):
        it = self.get(sid)
        return it is not None and self.ctx.in_game(sid) and it.values.get("REMOVED") is not True

    # --- what counts as power armour -----------------------------------------------------------------------------------
    def tiers(self):
        t = getattr(self.ctx, "_pa_tiers", None)
        if t is None:
            import arms_audit
            t = self.ctx._pa_tiers = {sid: p.get("t1") for sid, p in arms_audit.plan(self.ctx)["plan"].items()}
            cat = json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))["items"]
            self.ctx._pa_group = {x["sid"]: x.get("group") for x in cat}
        return t

    def pa_item(self, sid, relic=False):
        """Power armour: a name matching power_rx or an arms set of pa_sets (tools/arms_audit.py); relic=True: any RELIC tier."""
        it = self.get(sid)
        if it is None:
            return False
        if relic and self.tiers().get(sid) == "RELIC":
            return True
        return bool(self.power.search(it.name or "")) or (it.type_name == "ARMOUR" and self.sets().get(sid) in self.pa_sets)

    def sets(self):
        st = getattr(self.ctx, "_pa_sets", None)
        if st is None:
            import arms_audit
            st = self.ctx._pa_sets = {sid: (p.get("info") or {}).get("set") for sid, p in arms_audit.plan(self.ctx)["plan"].items()}
        return st

    def wears(self, ch_sid, relic=False):
        """Share of power armour (relic=True: or RELIC gear) in the character's best slot group >= wear_share_min."""
        if (ch_sid, relic) in self._wear:
            return self._wear[(ch_sid, relic)]
        self.tiers()
        ch = self.get(ch_sid)
        grp = self.ctx._pa_group
        hit = False
        if ch is not None and ch.type_name == "CHARACTER":
            tot, pa = collections.Counter(), collections.Counter()
            for cat in GEAR:
                for r in _live(ch.refs.get(cat, [])):
                    w = max(r.v1, 0) if cat in ("clothing", "crossbows") else max(r.v2, 0)
                    g = (grp.get(r.target) or "clothing") if cat == "clothing" else cat
                    tot[g] += w
                    if self.pa_item(r.target, relic):
                        pa[g] += w
            hit = any(pa[g] / tot[g] >= self.share_min for g in tot if tot[g])
        self._wear[(ch_sid, relic)] = hit
        return hit

    def faction(self, sq_sid):
        q = self.get(sq_sid)
        f = _live(q.refs.get("faction", [])) if q is not None else []
        return f[0].target if f else None

    def pa_squad(self, sq_sid):
        """Power-armour squad of a faction outside civilization. A squad with no faction is not one: in a town it takes the
        town's faction (residents of civilized towns: nobles, traders, hive queens), in a biome it does not spawn."""
        q = self.get(sq_sid)
        f = self.faction(sq_sid) if q is not None else None
        if q is None or q.type_name != "SQUAD_TEMPLATE" or f is None or f in self.civ:
            return False
        return any(self.wears(r.target) for c in MEMBERS for r in _live(q.refs.get(c, [])))

    # --- where civilization is -----------------------------------------------------------------------------------------
    def zones(self):
        """-> (civ towns {sid}, civ biomes {sid: [town names]}, remote biomes [sid], region map)."""
        z = getattr(self.ctx, "_pa_zones", None)
        if z is not None:
            return z
        import sys
        d = os.path.join(ROOT, "tools", "conductor")
        if d not in sys.path:
            sys.path.insert(0, d)
        import areas
        import gear_reach
        import gen_conductor
        pos = gen_conductor.town_positions(self.ctx.lo)
        placed = gear_reach.placed_towns(self.ctx)
        rm = getattr(self.ctx, "_pa_rm", None) or areas.RegionMap(self.F)
        self.ctx._pa_rm = rm
        over = {r.target: b for b in sorted(placed) if b in pos and b in self.F
                for r in _live(self.F[b].refs.get("override town", []))}   # an override town stands where its base town is
        towns, cb = set(), collections.defaultdict(list)
        for sid in self.sids("TOWN"):
            t = self.get(sid)
            f = _live(t.refs.get("faction", []))
            if not f or f[0].target not in self.civ or t.values.get("type", 2) not in self.types:
                continue
            towns.add(sid)
            p = pos.get(sid) or pos.get(over.get(sid))
            if p is None or (sid not in placed and sid not in over):
                continue
            b = rm.at(*p)
            if b is not None:
                cb[b.sid].append(t.name)
        remote = [sid for sid in self.sids("BIOME_GROUP") if sid not in cb and (self.get(sid).name or "") != "NONE"]
        z = self.ctx._pa_zones = (towns, dict(cb), remote, rm)
        return z

    def budget(self, biome_sid, pa_weight_of):
        """Max total weight of power-armour homeless spawns in a remote biome."""
        b = self.get(biome_sid)
        rest = sum(r.v0 for r in _live(b.refs.get("homeless spawns", [])) if not pa_weight_of(r.target))
        return max(1, int(math.floor(float(self.R["biome_share_max"]) * rest)))

    def remote_near(self, pt, need=1, theirs_ok=False):
        """Remote biomes by distance from a world point (x, z), those without power-armour spawns first, each with room for
        `need` more weight: of this stream's own squads (living: the others are cut to the rest of the budget after it), or
        of all power-armour squads (theirs_ok, pa_zone.apply moving squads). -> [biome sid]."""
        import areas
        towns, cb, remote, rm = self.zones()
        cells = getattr(self.ctx, "_pa_cells", None)
        if cells is None:
            cells = collections.defaultdict(list)
            for x in range(rm.W):
                for y in range(rm.H):
                    c = rm.cell[x][y]
                    if c is not None:
                        cells[c.sid].append(((x + 0.5) * areas.PX - areas.ORIGIN, (y + 0.5) * areas.PX - areas.ORIGIN))
            self.ctx._pa_cells = cells
        out = []
        for b in remote:
            if not cells.get(b):
                continue
            hs = _live(self.get(b).refs.get("homeless spawns", []))
            theirs = any(self.pa_squad(r.target) and not self.own_ref(b, "homeless spawns", r.target) for r in hs)
            own = sum(r.v0 for r in hs if (theirs_ok or self.own_ref(b, "homeless spawns", r.target)) and self.pa_squad(r.target))
            if own + need > self.budget(b, self.pa_squad):
                continue
            d = min((p[0] - pt[0]) ** 2 + (p[1] - pt[1]) ** 2 for p in cells[b])
            out.append((theirs, d, b))
        return [b for _, _, b in sorted(out)]

    def squad_cats(self, town):
        return sorted({c for c, rs in town.refs.items() for r in _live(rs) if (self.get(r.target) or town).type_name == "SQUAD_TEMPLATE"})

    def own_ref(self, sid, cat, target):
        """True when the live ref comes from this stream (not in the base view)."""
        b = self.F.get(sid)
        return not (b is not None and any(r.target == target for r in _live(b.refs.get(cat, []))))


def _edit(ctx, s, W, sid, cat, put=None, drop=None):
    """Replace or delete refs of one category (an earlier pending ref to the same target is replaced, not stacked)."""
    targets = {r.target for r in (put or [])} | set(drop or [])
    it = s.mb.items.get(sid)
    if it is None:
        if sid in ctx.M:
            it = s.change(sid)
            if it is None:
                return False
        else:   # a record only the late world mods have
            src = W.get(sid)
            it = kmod.Item(src.type, 0, src.name, sid, kmod.CHANGE_CHANGED | (1 << 4))
            s.mb.items[sid] = it
    lst = [r for r in it.refs.get(cat, []) if r.target not in targets]
    if it.change == kmod.CHANGE_NEW:
        lst += list(put or [])
    else:
        lst += list(put or []) + [Ref(t, *kmod.DELETED_REF) for t in (drop or [])]
    it.refs[cat] = lst
    return True


def _scan(W):
    """-> list of (kind, holder sid, category, squad sid, weight) for every power-armour placement in civilization, and
    {remote biome: [(squad, weight, own)]}."""
    towns, cb, remote, _ = W.zones()
    bad = []
    for t in sorted(towns):
        town = W.get(t)
        for cat in W.squad_cats(town):
            for r in _live(town.refs.get(cat, [])):
                if W.pa_squad(r.target):
                    bad.append(("town", t, cat, r.target, r.v0))
    for f in sorted(W.civ):
        for r in _live((W.get(f) or kmod.Item(0, 0, "", f, 0)).refs.get("bar squads", [])):
            if W.pa_squad(r.target):
                bad.append(("faction", f, "bar squads", r.target, r.v0))
    for b in sorted(cb):
        for r in _live(W.get(b).refs.get("homeless spawns", [])):
            if W.pa_squad(r.target):
                bad.append(("civ biome", b, "homeless spawns", r.target, r.v0))
    far = {}
    for b in remote:
        pa = [(r.target, r.v0, W.own_ref(b, "homeless spawns", r.target)) for r in _live(W.get(b).refs.get("homeless spawns", []))
              if W.pa_squad(r.target)]
        if pa:
            far[b] = pa
    return bad, far


def _centre(W, biome_sid):
    cells = getattr(W.ctx, "_pa_cells", None)
    if cells is None:
        W.remote_near((0.0, 0.0))   # fills the cell cache
        cells = W.ctx._pa_cells
    pts = cells.get(biome_sid) or []
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)) if pts else None


def _ours(sid):
    """A record of our layers (KMM_* mods)."""
    return re.search(r"-KMM_\w+\.mod$", sid) is not None


def _yield_slot(W, edit, s, pt, remote):
    """Nearest remote biome (from a world point) where a third-party power-armour squad holding a homeless spawn in another
    biome too gives its slot up: its spawn here is dropped. -> [biome sid] or []."""
    cells = W.ctx._pa_cells
    homes = collections.Counter(r.target for bb in W.sids("BIOME_GROUP") for r in _live(W.get(bb).refs.get("homeless spawns", [])))
    near = sorted((min((p[0] - pt[0]) ** 2 + (p[1] - pt[1]) ** 2 for p in cells[b]), b) for b in remote if cells.get(b))
    for _, b in near:
        for r in _live(W.get(b).refs.get("homeless spawns", [])):
            if W.pa_squad(r.target) and not _ours(r.target) and not W.own_ref(b, "homeless spawns", r.target) and homes[r.target] > 1:
                edit(b, "homeless spawns", drop=[r.target])
                s.report["pa_zone_yielded_remote"] += 1
                return [b]
    return []


def apply(ctx, s, R=None):
    """Remove power-armour squads from civilized towns and biomes; in a remote biome over budget keep the heaviest within
    the budget. A squad that so loses every homeless spawn moves to the nearest remote biome with room (weight 1): the
    world keeps its gear, rarely and far away."""
    R = load_rules() if R is None else R
    if not R.get("enabled"):
        return None
    W = World(ctx, s, R)
    bad, far = _scan(W)

    def edit(holder, cat, **k):
        for t in [r.target for r in k.get("put", [])] + list(k.get("drop", [])):
            s.overrides.add((holder, "r:%s>%s" % (cat, t)))   # on purpose over an earlier stream (relics, atlas)
        return _edit(ctx, s, W, holder, cat, **k)

    lost = {}   # squad -> (source biome, old ref) when a homeless spawn was dropped
    for kind, holder, cat, q, _ in bad:
        if W.own_ref(holder, cat, q):
            continue   # ours: guard() reports it, the stream must not place it there
        old = next(r for r in _live(W.get(holder).refs.get(cat, [])) if r.target == q)
        if edit(holder, cat, drop=[q]):
            s.report["pa_zone_removed_" + kind.replace(" ", "_")] += 1
            if kind == "civ biome":
                lost.setdefault(q, (holder, old))
    for b, pa in sorted(far.items()):
        cap = W.budget(b, W.pa_squad)
        if sum(w for _, w, _ in pa) <= cap:
            continue
        own = [(q, w) for q, w, o in pa if o]
        # 11.12: squads of our layers (the A1 Astartes orders, placed by design in their region) keep their room before the
        # third-party ones: the TEXT TEXTURE update filled the remote room with its own power-armour squads and dropped the orders.
        rest = sorted([(q, w) for q, w, o in pa if not o], key=lambda x: (not _ours(x[0]), -x[1], x[0]))
        left = cap - sum(w for _, w in own)
        if left <= 0:
            new = {}
        elif len(rest) >= left:
            new = {q: 1 for q, _ in rest[:left]}
        else:   # every squad keeps weight >= 1, the rest of the budget by largest remainder of the old weights
            tot = float(sum(w for _, w in rest))
            extra = left - len(rest)
            share = [(q, extra * w / tot) for q, w in rest]
            new = {q: 1 + int(math.floor(x)) for q, x in share}
            for q, x in sorted(share, key=lambda y: (-(y[1] - math.floor(y[1])), y[0]))[:left - sum(new.values())]:
                new[q] += 1
        for q, w in rest:
            old = next(r for r in _live(W.get(b).refs.get("homeless spawns", [])) if r.target == q)
            if q not in new:
                edit(b, "homeless spawns", drop=[q])
                s.report["pa_zone_removed_remote"] += 1
                lost.setdefault(q, (b, old))
            elif new[q] != w:
                edit(b, "homeless spawns", put=[Ref(q, new[q], old.v1, old.v2)])
                s.report["pa_zone_lowered_remote"] += 1
    # squads left with no homeless spawn anywhere move to the nearest remote biome with room
    towns, cb, remote, _ = W.zones()
    held = {r.target for bb in W.sids("BIOME_GROUP") for r in _live(W.get(bb).refs.get("homeless spawns", []))}
    for q, (src, old) in sorted(lost.items(), key=lambda x: (not _ours(x[0]), x[0])):
        if q in held:
            continue
        c = _centre(W, src)
        dest = W.remote_near(c, need=1, theirs_ok=True) if c is not None else []
        if not dest and c is not None and _ours(q):
            # 15.12: no room anywhere (third-party squads spread over every remote biome hold each slot of weight 1): a squad of
            # our layers takes the nearest slot of a third-party squad that keeps a homeless spawn in another biome
            dest = _yield_slot(W, edit, s, c, remote)
        if not dest:
            s.report["pa_zone_dropped_no_room"] += 1
            continue
        edit(dest[0], "homeless spawns", put=[Ref(q, 1, old.v1, old.v2)])
        held.add(q)
        s.report["pa_zone_moved_remote"] += 1
    s.report["pa_zone_civ_towns"] = len(towns)
    s.report["pa_zone_civ_biomes"] = len(cb)
    s.report["pa_zone_remote_biomes"] = len(remote)
    return W


def guard(ctx, s, R=None):
    """Build invariant: no power-armour squad of a non-civilized faction in a civilized town, a civilized faction's bar list
    or a civilized biome; remote biomes hold them within their budget."""
    R = load_rules() if R is None else R
    if not R.get("enabled"):
        return
    W = World(ctx, s, R)
    bad, far = _scan(W)
    msg = ["%s %s %s: %s" % (k, (W.get(h).name if W.get(h) else h), c, (W.get(q).name or q)) for k, h, c, q, _ in bad]
    for b, pa in sorted(far.items()):
        cap = W.budget(b, W.pa_squad)
        if sum(w for _, w, _ in pa) > cap:
            msg.append("remote biome %s: weight %d over %d" % (W.get(b).name, sum(w for _, w, _ in pa), cap))
    s.report["pa_zone_guard_remote_squads"] = sum(len(v) for v in far.values())
    if msg:
        raise RuntimeError("pa_zone.guard: %d power-armour placements in civilization or over a remote budget: %s"
                           % (len(msg), "; ".join(msg[:8])))
