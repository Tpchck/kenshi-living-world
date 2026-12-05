"""Faction fates, data side (docs/decisions/0015, gang profile 0014; rules/gang_fates.json). Run by fix.build() right after
living, before every step that checks or dresses squads. The runtime (KMM_GangFate) only rolls the fate of a faction and
sets its reserved world states; everything the player meets is made here.

Levels (rules "level"): gang and order (a gang or an order in "gangs"), state ("states"), hive ("hives"), horde ("hordes").
Per gang or order (block of 50 fixed sids of KMM_Fix.mod, block(n) + slot):
  states     chief down / chief free (vanilla "NPC is [NOT]" conditions; only the rare down and dead states run a Lua script:
             each run costs the main thread about 0.55 s, playtest 30.11 load freezes), the engine tells the runtime,
             led, gone, starving, slaughtered, splinter, joined, second (reserved: never true for vanilla, ws_set answers),
             "successor k is down".
  gates      own spawned squads: gone off; the ruled and broken ones: starving off; the broken ones also led off. An order's
             town residents are never gated (its towns follow vanilla overrides).
             own campaigns: a raid that needs the chief down waits for a successor (led); every other one needs the chief
             free; all need the gang not gone. Dialogue lines of our own that start such a campaign are gated the same way.
  successor  two heads: named lieutenants of the data first (their own squads stay), else new unique characters with their
             squads; copies of the road squads and of the raids under led.
  fates      starving squads in poor gear, half-size splinter bands (also next door), a fighting squad of the enemy on the
             land of a slaughtered gang, the host's squad on the land of a gang that joined it.
Per state: down / free per named leader, reserved "broken" that gates our own (KMM) campaigns of the state.
Per hive: down / free / dead of the queen; our own campaigns of the hive need the queen not down.
Per horde: reserved "thin" (the weaker half of its road squads off) and "swell" (copies of its heaviest road squads).
Squads led by another named character stay as they are. Deterministic: sorted iteration, no random, no registry sid."""
import collections
import json
import math
import os
import re

import kmod
from kmod import F32, FilePath, Ref

import synergy as SY
import living
import _shared

RULES = os.path.join(SY.ROOT, "rules", "gang_fates.json")
OUT = os.path.join(SY.ROOT, "build", "KMM_Conductor", "gang_fates.json")
CONDUCTOR_WORLD = os.path.join(SY.ROOT, "rules", "conductor_world.json")
LUA_SCRIPT_TYPE = 322   # itemType.LUA_SCRIPT (KenshiLua fcs.def), as tools/streams/diplo.py writes it
SCRIPT_DIR = "./mods/KMM_Conductor/scripts/worldstate/"
BLOCK, GANGS_MAX, COMMON = 50, 19, 990
SECOND_FIRST, SECOND_MAX = 20, 60   # blocks 20..59 live in sid_base2 .. sid_base2+1999 (0015)
LEVELS = ("gang", "order", "state", "hive", "horde")
CHILD_RX = re.compile(r"(^|[^a-z])child([^a-z]|$)", re.I)
CIVIL_RX = re.compile(r"farmer|family|courier|civilian|peasant|slave|child|refugee|pilgrim|trader|caravan|merchant|porter|worker", re.I)
STATES = ("down", "free", "led", "gone", "starving", "slaughtered", "splinter", "joined", "second")   # slots 0..8
RESERVED = STATES[2:]
HEIR_DOWN, HEIR_CHAR, HEIR_SQUAD, ROAM, STARVE = (9, 10), (11, 12), (13, 14), (15, 16), (17, 18)
POOR, SPLINTER, RIVAL, JOINED = tuple(range(19, 25)), (25, 26), 27, 28
REV_LINE, REV_DLG, HUNT_LINE, HUNT_DLG = 29, 30, 31, 32
CAMPS = tuple(range(33, 50))
MEMBERS = ("squad", "squad2", "leader")
PEOPLE = ("housemates", "slaves", "prisoners")
TOWN_LISTS = ("residents", "bar squads", "roaming squads")
CHAIN = ("loss trigger", "victory trigger")
EV_SEE_ENEMY_PLAYER = 66


class World:
    """The world as this stream has it so far: context records with the pending changes of the builder."""

    def __init__(self, L):
        self.L, self.ctx, self.s = L, L.ctx, L.s
        self.squads = self._all("SQUAD_TEMPLATE")
        self.camps = self._all("FACTION_CAMPAIGN")
        self.homeless = collections.defaultdict(dict)   # squad -> {biome: weight}
        for sid, b in self._all("BIOME_GROUP").items():
            for r in SY._live(b.refs.get("homeless spawns", [])):
                if r.v0 > 0:
                    self.homeless[r.target][sid] = r.v0
        self.spawned = set(self.homeless)
        for t in self._all("TOWN").values():
            for c in TOWN_LISTS:
                self.spawned.update(r.target for r in SY._live(t.refs.get(c, [])))
        self.listers = collections.defaultdict(set)   # campaign -> factions that list it
        for f, it in self._all("FACTION").items():
            for r in SY._live(it.refs.get("campaigns", [])):
                self.listers[r.target].add(f)
        self.inherited = set()
        for c in self.camps.values():
            self.inherited.update(r.target for r in SY._live(c.refs.get("inherits from", [])))
            self.spawned.update(r.target for r in SY._live(c.refs.get("squads to use", [])))

    def _all(self, tname):
        sids = {i.sid for i in self.ctx.all(tname)} | {k for k, v in self.s.mb.items.items() if v.type_name == tname}
        out = {}
        for sid in sorted(sids, key=SY._numkey):
            it = self.s.mb.resolve(sid)
            if it is not None and it.type_name == tname and (sid not in self.ctx.M or self.ctx.in_game(sid)):
                out[sid] = it
        return out

    def rec(self, sid):
        return self.s.mb.resolve(sid)

    def faction_of(self, q):
        r = SY._live(q.refs.get("faction", []))
        return r[0].target if r else None


def copy_refs(refs):
    return [Ref(r.target, r.v0, r.v1, r.v2) for r in SY._live(refs)]


def chief_need(W, ref, chief):
    """What a world state reference asks of the chief: None (not about him), "free", "alive" (jailed counts), "down" or
    "other"."""
    w = W.rec(ref.target)
    if w is None:
        return None
    kinds = set()
    for cat in ("NPC is", "NPC is NOT"):
        for r in SY._live(w.refs.get(cat, [])):
            if r.target == chief:
                if cat == "NPC is":
                    kinds.add("free" if r.v0 == 1 else "down")
                else:
                    kinds.add("down" if r.v0 == 1 else "alive")
    if not kinds:
        return None
    k = sorted(kinds)[0]
    if ref.v0 == 1:
        return k
    return {"free": "down", "alive": "down", "down": "free"}.get(k, "other")


def block(R, n):
    """First sid number of the block of faction number n (never renumber: the sids are in saves)."""
    n = int(n)
    if 0 <= n < GANGS_MAX:
        return int(R["sid_base"]) + n * BLOCK
    if SECOND_FIRST <= n < SECOND_MAX:
        return int(R["sid_base2"]) + (n - SECOND_FIRST) * BLOCK
    raise RuntimeError(f"gang_fates: bad faction number {n}")


def rel(M, a, b):
    """Lowest of the two directed relations; a pair a faction does not list takes its "default relation" (fcs.def)."""
    def one(x, y):
        if x not in M:
            return 0
        for r in SY._live(M[x].refs.get("relations", [])):
            if r.target == y:
                return r.v0
        return int(M[x].values.get("default relation") or 0)
    return min(one(a, b), one(b, a))


def child_race(W, sid):
    it = W.rec(sid)
    return it is not None and bool(CHILD_RX.search(it.name or ""))


def child_only(W, ch):
    races = SY._live(ch.refs.get("race", []))
    return bool(races) and all(child_race(W, r.target) for r in races)


class Gang:
    def __init__(self, W, R, g, level="gang"):
        self.W, self.g, self.level = W, g, g.get("level") or level
        self.n, self.name = int(g["n"]), g["name"]
        self.f, self.chief = g["faction"], g.get("chief")
        self.base = block(R, self.n)
        self.squads = {}      # sid -> "ruled" | "down" | "other" (own, spawned, not a named character's)
        self.biomes = {}      # biome -> weight of the gang
        self.camps = []       # owned campaigns
        self.data = {}

    def sid(self, slot):
        return f"{self.base + slot}-{self.W.s.mb.filename}"

    def state(self, name):
        return self.sid(STATES.index(name))


def new(W, tname, name, sid, **kw):
    if sid in W.ctx.M or sid in W.s.mb.items:
        raise RuntimeError(f"gang_fates: sid {sid} is taken")
    return W.s.new(tname, name, sid=sid, **kw)


def gate(W, sid, pairs):
    W.s.add_refs(sid, "world state", [Ref(w, v, 0, 0) for w, v in pairs])
    W.L.rep("fate", "gates", len(pairs))


def own_squads(W, G):
    for sid, q in W.squads.items():
        if sid not in W.spawned or W.faction_of(q) != G.f:
            continue
        if any(r.target != G.chief and W.rec(r.target) is not None and W.rec(r.target).values.get("unique")
               for r in SY._live(q.refs.get("leader", []))):
            W.L.rep("fate", "named_squads_kept")
            continue
        needs = {chief_need(W, r, G.chief) for r in SY._live(q.refs.get("world state", []))}
        if (G.level == "order" or G.g.get("remnant")) and sid not in W.homeless:
            G.squads[sid] = "town"   # an order's towns follow vanilla overrides: never switched off by its fate
            W.L.rep("fate", "order_town_squads" if G.level == "order" else "remnant_town_squads")
            continue
        if "down" in needs or (q.name or "").startswith("Remnants of "):
            G.squads[sid] = "down"
        elif needs & {"free", "alive"}:
            G.squads[sid] = "ruled"
        else:
            G.squads[sid] = "other"
        for b, w in W.homeless.get(sid, {}).items():
            G.biomes[b] = G.biomes.get(b, 0) + w


def own_campaigns(W, G, skip):
    def squads_of(c):
        return [W.squads.get(r.target) for r in SY._live(c.refs.get("squads to use", []))]

    def ours(sid, chained=False):
        c = W.camps.get(sid)
        if c is None or skip.search(c.name or ""):
            return False
        if W.listers.get(sid, set()) - {G.f}:
            if G.f in W.listers[sid]:
                W.L.rep("fate", "shared_campaign_skipped")
            return False
        if G.f in W.listers.get(sid, set()):
            return True
        if sid in W.inherited:
            return False
        sq = squads_of(c)
        if sq:
            return all(q is not None and W.faction_of(q) == G.f for q in sq)
        return chained

    found = [sid for sid in W.camps if ours(sid)]
    todo = list(found)
    while todo:
        c = W.camps[todo.pop(0)]
        for cat in CHAIN:
            for r in SY._live(c.refs.get(cat, [])):
                if r.target not in found and ours(r.target, chained=True):
                    found.append(r.target)
                    todo.append(r.target)
    G.camps = sorted(found, key=lambda x: (G.f not in W.listers.get(x, set()), SY._numkey(x)))


def make_states(W, G, common):
    anchor = G.f
    new(W, "WORLD_EVENT_STATE", f"KMM gang fate: {G.name} chief is down", G.state("down"), values={"notes": SY.MARK},
        refs={"NPC is NOT": [Ref(G.chief, 1, 0, 0)], "run lua script": [Ref(common["on"], 1, 0, 0), Ref(common["off"], 2, 0, 0)]})
    new(W, "WORLD_EVENT_STATE", f"KMM gang fate: {G.name} chief is free", G.state("free"), values={"notes": SY.MARK},
        refs={"NPC is": [Ref(G.chief, 1, 0, 0)]})   # no script: true for every living chief at each load (0.55 s a run); "free" comes from the down state's off script
    for name in RESERVED:
        new(W, "WORLD_EVENT_STATE", f"KMM gang fate: {G.name} {name}", G.state(name), values={"notes": SY.MARK},
            refs=living._never(W.L, anchor))


def halve(refs, cat, swap=None):
    out = []
    for r in refs:
        t = (swap or {}).get(r.target, r.target)
        v0, v1 = r.v0, r.v1
        if cat != "leader":
            v0, v1 = (max(1, int(math.ceil(v0 / 2.0))) if v0 > 0 else v0), (int(math.ceil(v1 / 2.0)) if v1 > 0 else v1)
        same = [i for i, x in enumerate(out) if x.target == t]
        if same:
            x = out[same[0]]
            out[same[0]] = Ref(t, x.v0 + v0, x.v1 + v1, x.v2)
        else:
            out.append(Ref(t, v0, v1, r.v2))
    return out


def band(W, G, sid, name, src, states, faction=None):
    """A copy of a squad with exactly these world states."""
    q = new(W, "SQUAD_TEMPLATE", name, sid, template=src)
    q.refs["world state"] = [Ref(w, v, 0, 0) for w, v in states]
    for c in PEOPLE:
        q.refs.pop(c, None)
    for c in MEMBERS:   # a copy never doubles a named character
        if c in q.refs:
            q.refs[c] = [r for r in SY._live(q.refs[c]) if W.rec(r.target) is None or not W.rec(r.target).values.get("unique")]
            if not q.refs[c]:
                q.refs.pop(c)
    q.values.pop("is trader", None)
    if faction:
        q.refs["faction"] = [Ref(faction, 0, 0, 0)]
    return q


def place(W, squad, biomes, factor):
    for b, w in sorted(biomes.items(), key=lambda x: SY._numkey(x[0])):
        W.s.add_refs(b, "homeless spawns", [Ref(squad, max(1, int(round(w * factor))), 0, 0)])
        W.L.rep("fate", "biome_spawns")


def members(W, q):
    """The people of a squad a copy would take: named characters are left out."""
    return [r.target for c in MEMBERS for r in SY._live(q.refs.get(c, []))
            if W.rec(r.target) is not None and not W.rec(r.target).values.get("unique")]


def force(W, sid):
    q, tot = W.squads[sid], 0.0
    for c in MEMBERS:
        for r in SY._live(q.refs.get(c, [])):
            ch = W.rec(r.target)
            if ch is not None:
                tot += (1 if c == "leader" else max(r.v0, r.v1, 1)) * _shared.level(W.L.M, ch)
    return tot


def roaming(W, G, kinds):
    """Own road squads (homeless spawns, with people) of these kinds, heaviest first."""
    out = [q for q, k in G.squads.items() if k in kinds and q in W.homeless and members(W, W.squads[q])]
    return sorted(out, key=lambda q: (-sum(W.homeless[q].values()), SY._numkey(q)))


def successors(W, G, R, S):
    fighters, foreign, skip = {}, {}, re.compile(S["role_rx"] + "|" + S["exclude_rx"], re.I)
    heirs = named_heirs(W, G)
    if len(heirs) >= len(G.g["successors"][:2]):
        return heirs
    kinds = [roaming(W, G, ("ruled",)), roaming(W, G, ("other",)), roaming(W, G, ("down",))]
    sources = next((k for k in kinds if k), [])
    if not sources or not G.biomes:
        W.L.rep("fate", "no_successor")
        return heirs
    for sid in sorted(G.squads, key=SY._numkey):
        for t in members(W, W.squads[sid]):
            ch = W.rec(t)
            if ch.type_name == "CHARACTER" and not ch.values.get("is trader") and not skip.search(ch.name or "") and not child_only(W, ch):
                own = all(r.target == G.f for r in SY._live(ch.refs.get("faction", [])))
                (fighters if own else foreign)[t] = _shared.level(W.L.M, ch)
    fighters = fighters or foreign   # a gang whose people carry another default faction: the copy takes the squad's
    if not fighters:
        W.L.rep("fate", "no_successor")
        return heirs
    ranked = sorted(fighters, key=lambda t: (-fighters[t], SY._numkey(t)))
    chief = W.rec(G.chief)
    bounty = int((chief.values.get("bounty amount") or 0) * float(R["successor_bounty_share"])) or int(R["successor_bounty_default"])
    for k, title in enumerate(G.g["successors"][:2]):
        if k < len(heirs):
            continue
        vals = {"unique": True, "bounty amount": bounty, "bounty amount fuzz": 0}
        c = new(W, "CHARACTER", title, G.sid(HEIR_CHAR[k]), template=ranked[min(k, len(ranked) - 1)], values=vals)
        for cat in ("faction", "blueprints", "unique replacement spawn", "dialogue package player"):
            c.refs.pop(cat, None)
        if "race" in c.refs:   # an heir is a grown man: child races of the source are dropped
            c.refs["race"] = [r for r in SY._live(c.refs["race"]) if not child_race(W, r.target)]
            if not c.refs["race"]:
                c.refs.pop("race")
        if SY._live(chief.refs.get("bounty factions", [])):
            c.refs["bounty factions"] = copy_refs(chief.refs["bounty factions"])
        down = G.sid(HEIR_DOWN[k])
        new(W, "WORLD_EVENT_STATE", f"KMM gang fate: {title} is down", down, values={"notes": SY.MARK},
            refs={"NPC is NOT": [Ref(c.sid, 1, 0, 0)], "run lua script": [Ref(W.common["on"], 1, 0, 0)]})
        q = band(W, G, G.sid(HEIR_SQUAD[k]), f"{title}'s band", sources[0],
                 [(G.state("led"), 1), (G.state("second"), k), (down, 0), (G.state("gone"), 0)])
        q.refs["leader"] = [Ref(c.sid, 1, 0, 0)]
        place(W, q.sid, G.biomes, float(R["weights"]["successor"]) / max(1, len(sources)))
        heirs.append({"down": down, "name": title})
        W.L.rep("fate", "successors")
    return heirs


def named_heirs(W, G):
    """Lieutenants named in the data (rules "heirs"): their own squads stay in the world; only their "is down" state is ours."""
    out = []
    for k, sid in enumerate((G.g.get("heirs") or [])[:2]):
        ch = W.rec(sid)
        if ch is None or ch.type_name != "CHARACTER" or not W.ctx.in_game(sid):
            W.L.rep("fate", "heir_missing")
            continue
        down = G.sid(HEIR_DOWN[len(out)])
        new(W, "WORLD_EVENT_STATE", f"KMM gang fate: {ch.name} is down", down, values={"notes": SY.MARK},
            refs={"NPC is NOT": [Ref(sid, 1, 0, 0)], "run lua script": [Ref(W.common["on"], 1, 0, 0)]})
        out.append({"down": down, "name": SY._clean(ch.name or ""), "named": sid})
        W.L.rep("fate", "named_heirs")
    return out


def shard_parents(gangs):
    """0015: factions of this list that the conductor wakes as splinters of a state (rules/conductor_world.json "shards"):
    {faction: [states whose fracture wakes it]}. The runtime never wakes one whose own fate is gone (joined, extinct,
    slaughtered) and never gives one a second chief by its own fate while the state's fracture holds."""
    try:
        shards = json.load(open(CONDUCTOR_WORLD, encoding="utf-8")).get("shards") or {}
    except (OSError, ValueError):
        return {}
    out = {}
    for parent, kids in sorted(shards.items()):
        for k in kids:
            if k in gangs:
                out.setdefault(k, []).append(parent)
    return out


def road_copies(W, G):
    """The ruled road squads again, under the new chief: -> {old squad: copy}."""
    weak = lambda r: (W.rec(r.target).name or "").startswith("KMM bridge:")   # noqa: E731
    cand = roaming(W, G, ("ruled",))
    plain = [q for q in cand if all(chief_need(W, r, G.chief) or weak(r) for r in SY._live(W.squads[q].refs.get("world state", [])))]
    out = {}
    for k, src in enumerate((plain + [q for q in cand if q not in plain])[:len(ROAM)]):
        kept = [(r.target, r.v0) for r in SY._live(W.squads[src].refs.get("world state", [])) if not chief_need(W, r, G.chief) and not weak(r)]
        q = band(W, G, G.sid(ROAM[k]), f"{W.squads[src].name} (new chief)", src, kept + [(G.state("led"), 1), (G.state("gone"), 0)])
        if any(r.target == G.chief for r in q.refs.get("leader", [])):
            q.refs.pop("leader")
        place(W, q.sid, W.homeless[src], 1.0)
        out[src] = q.sid
        W.L.rep("fate", "road_copies")
    return out


def poor_gear(W, c, S, max_tier):
    """Strip a copied character to what a starving man still owns."""
    tiers = living._tiers(W.L)
    for cat in living.GEAR_CATS:
        had = SY._live(c.refs.get(cat, []))
        if not had:
            continue
        keep = [] if cat == "crossbows" else [r for r in had if r.target in W.L.M and not living._bad_gear(W.L, max_tier, S, r.target)]
        if cat == "weapons" and not keep:
            order = living.TIER_ORDER
            keep = [min(had, key=lambda r: (order.index(tiers[r.target]) if tiers.get(r.target) in order else len(order), SY._numkey(r.target)))]
        W.L.rep("fate", "gear_dropped", len(had) - len(keep))
        c.refs[cat] = keep


def starving(W, G, R, S):
    cand = roaming(W, G, ("ruled", "other")) or roaming(W, G, ("down",))
    cand = sorted(cand, key=lambda q: (force(W, q), SY._numkey(q)))[:len(STARVE)]
    poor = {}
    for k, src in enumerate(cand):
        src_q = W.squads[src]
        for t in members(W, src_q):
            ch = W.rec(t)
            if t in poor or ch.type_name != "CHARACTER" or ch.values.get("unique") or len(poor) >= len(POOR):
                continue
            c = new(W, "CHARACTER", ch.name, G.sid(POOR[len(poor)]), template=t)
            c.refs.pop("blueprints", None)
            poor_gear(W, c, S, R["poor_max_tier"])
            poor[t] = c.sid
        q = band(W, G, G.sid(STARVE[k]), f"{src_q.name} (starving)", src, [(G.state("starving"), 1), (G.state("free"), 0), (G.state("gone"), 0)])
        for c in MEMBERS:
            if c in q.refs:
                q.refs[c] = halve(SY._live(q.refs[c]), c, poor)
        place(W, q.sid, W.homeless[src], float(R["weights"]["starving"]))
        W.L.rep("fate", "starving_squads")
    return bool(cand)


def neighbours(W, G, n):
    import areas
    rm = getattr(W, "_rm", None)
    if rm is None:
        rm = W._rm = areas.RegionMap(W.L.M)
    touch = collections.Counter()
    for x in range(rm.W):
        for y in range(rm.H):
            c = rm.cell[x][y]
            if c is None or c.sid not in G.biomes:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if 0 <= x + dx < rm.W and 0 <= y + dy < rm.H:
                    o = rm.cell[x + dx][y + dy]
                    if o is not None and o.sid not in G.biomes and any(o.sid in v for v in W.homeless.values()):
                        touch[o.sid] += 1
    return [b for b, _ in sorted(touch.items(), key=lambda x: (-x[1], SY._numkey(x[0])))[:n]]


def splinters(W, G, R, S):
    cand = (roaming(W, G, ("down",)) + roaming(W, G, ("ruled", "other")))[:len(SPLINTER)]
    near = neighbours(W, G, int(R["splinter_neighbours"])) if cand else []
    for k, src in enumerate(cand):
        q = band(W, G, G.sid(SPLINTER[k]), f"{W.squads[src].name} (splinter)", src,
                 [(G.state("splinter"), 1), (G.state("free"), 0), (G.state("gone"), 0)])
        for c in MEMBERS:
            if c in q.refs:
                q.refs[c] = halve(SY._live(q.refs[c]), c)
        own = W.homeless[src]
        spots = dict(own)
        heavy = any(living._bad_gear(W.L, "T4", S, r.target) for t in members(W, q) for cat in living.GEAR_CATS
                    for r in SY._live(W.rec(t).refs.get(cat, [])) if r.target in W.L.M)
        if not heavy:   # power armour stays where the data already has it
            w = max(1, sum(own.values()) // max(1, len(own)))
            spots.update({b: w for b in near})
        place(W, q.sid, spots, float(R["weights"]["splinter"]))
        W.L.rep("fate", "splinter_squads")
    return bool(cand)


def plain_squad(W, sid):
    q = W.squads[sid]
    return bool(members(W, q)) and not q.values.get("is trader")


def fighting(W, q):
    """A squad that fights: no trader, no family or courier, at least three people of whom none is a trader."""
    sq = W.squads.get(q)
    if sq is None or sq.values.get("is trader") or CIVIL_RX.search(sq.name or "") or not plain_squad(W, q):
        return False
    n = 0
    for c in MEMBERS:
        for r in SY._live(sq.refs.get(c, [])):
            ch = W.rec(r.target)
            if ch is None or ch.values.get("is trader") or child_only(W, ch):
                return False
            n += 1 if c == "leader" else max(r.v0, r.v1, 1)
    return n >= 3


def own_state(W, ref, f, gangs):
    """Does this world state reference ask that the faction's own people live (its leaders)? A state about a foreign
    character, or one that waits for a death (a revenge squad), is dropped from a copy."""
    w = W.rec(ref.target)
    if w is None:
        return False
    G = gangs.get(f)
    own = {G.chief} | set(G.g.get("heirs") or []) if G is not None else set()
    seen = False
    for cat in ("NPC is", "NPC is NOT"):
        for r in SY._live(w.refs.get(cat, [])):
            seen = True
            ch = W.rec(r.target)
            if r.target not in own and (ch is None or W.faction_of(ch) != f):
                return False
            if chief_need(W, ref, r.target) not in ("free", "alive"):
                return False
    return seen


def rival(W, G, R, gangs, others=None):
    """The enemy that fills the land of a slaughtered gang: a hostile faction of the same biomes, else scavengers."""
    found = collections.Counter()
    squads = collections.defaultdict(set)
    for q, spots in W.homeless.items():
        sq = W.squads.get(q)
        if sq is None:
            continue
        f = W.faction_of(sq)
        shared = sum(w for b, w in spots.items() if b in G.biomes)
        if f and f != G.f and f in W.L.M and shared and rel(W.L.M, G.f, f) <= -30 and fighting(W, q):
            found[f] += shared
            squads[f].add(q)
    if found:
        f = sorted(found, key=lambda x: (-found[x], SY._numkey(x)))[0]
        src = sorted(squads[f], key=lambda q: (-sum(w for b, w in W.homeless[q].items() if b in G.biomes), -force(W, q), SY._numkey(q)))[0]
        title = f"{SY._clean(W.L.M[f].name or '')} war party"
    else:
        f, src, title = None, R["rival_fallback"], f"Scavengers of the {G.name}"
        if src not in W.squads:
            W.L.rep("fate", "rival_missing")
            return False
        W.L.rep("fate", "rival_fallback")
    states = [(r.target, r.v0) for r in SY._live(W.squads[src].refs.get("world state", [])) if own_state(W, r, f, gangs)]
    states.append((G.state("slaughtered"), 1))
    if f in gangs:
        states.append((gangs[f].state("gone"), 0))
    elif f in (others or {}) and others[f].level == "hive":
        states.append((others[f].sid(HIVE_SLOTS.index("down")), 0))   # a hive without its queen sends nobody
    q = band(W, G, G.sid(RIVAL), title, src, states)
    place(W, q.sid, G.biomes, float(R["weights"]["rival"]))
    W.L.rep("fate", "rival_squads")
    return True


def join(W, G, R, gangs):
    """Another gang takes in the men of this one: its road squad walks their land."""
    hosts = []
    named = list(G.g.get("hosts") or [])
    for f, H in gangs.items():
        if H is G or H.level not in ("gang", "order"):
            continue
        r, shared = rel(W.L.M, G.f, f), len(set(H.biomes) & set(G.biomes))
        if not shared or r < int(R["hosts_min_relation"]) or (f not in named and r <= 0):
            continue   # no host beats a weak one: a host is named in the rules or a real friend on shared land
        road = [q for q in roaming(W, H, ("ruled", "other")) if plain_squad(W, q)]
        if not road and f in named:   # a named host whose road squads all carry its chief's fall: one of them, as a living band
            road = [q for q in roaming(W, H, ("down",)) if plain_squad(W, q)]
        if road:
            hosts.append(((f not in named, -shared, -r, H.n), f, road[0]))
    if not hosts or not G.biomes:
        W.L.rep("fate", "no_host")
        return None
    _, f, src = sorted(hosts)[0]
    H = gangs[f]
    states = [(r.target, r.v0) for r in SY._live(W.squads[src].refs.get("world state", []))
              if not chief_need(W, r, H.chief) and not (W.rec(r.target).name or "").startswith("KMM bridge:")]
    q = band(W, G, G.sid(JOINED), f"{H.name} with the {G.name}", src, states + [(G.state("joined"), 1), (H.state("gone"), 0)])
    if any(r.target == H.chief for r in q.refs.get("leader", [])):
        q.refs.pop("leader")
    place(W, q.sid, G.biomes, float(R["weights"]["joined"]))
    W.L.rep("fate", "joined_squads")
    return f


def campaigns(W, G, copies_of):
    """Gate the campaigns of the gang and copy the raids for a successor. -> number of copies."""
    snap = {c: {k: copy_refs(v) for k, v in W.camps[c].refs.items()} for c in G.camps}
    needs = {c: {chief_need(W, r, G.chief) for r in snap[c].get("world state", [])} for c in G.camps}
    waiting = [c for c in G.camps if "down" in needs[c]]   # revenge for the chief, a rescue: only a successor sends it
    wanted = [c for c in G.camps if c not in waiting and G.f in W.listers.get(c, set())]
    i = 0
    while i < len(wanted):
        for cat in CHAIN:
            for r in snap[wanted[i]].get(cat, []):
                if r.target in G.camps and r.target not in waiting and r.target not in wanted:
                    wanted.append(r.target)
        i += 1
    for c in list(wanted):   # a hunt of a third-party mod starts from that mod's own dialogue lines, which are not copied: a copy would never start
        cv = W.camps[c].values
        if cv.get("target characters") and not cv.get("territorial triggers") and not (W.camps[c].name or "").startswith("KMM hunt"):
            wanted.remove(c)
            W.L.rep("fate", "campaign_copy_skipped_foreign_hunt")
    if len(wanted) > len(CAMPS):
        W.L.rep("fate", "campaign_copy_overflow", len(wanted) - len(CAMPS))
        wanted = wanted[:len(CAMPS)]
    cmap = {c: G.sid(CAMPS[i]) for i, c in enumerate(wanted)}
    for c, sid in cmap.items():
        src = W.camps[c]
        q = new(W, "FACTION_CAMPAIGN", f"KMM gang fate: {src.name}", sid, template=c)
        q.refs = {k: copy_refs(v) for k, v in snap[c].items()}
        q.refs["world state"] = [r for r in q.refs.get("world state", []) if not chief_need(W, r, G.chief)] + \
            [Ref(G.state("led"), 1, 0, 0), Ref(G.state("gone"), 0, 0, 0)]
        q.refs["special leader"] = [r for r in q.refs.get("special leader", []) if r.target != G.chief]
        for cat in CHAIN:
            if cat in q.refs:
                q.refs[cat] = [Ref(cmap.get(r.target, r.target), r.v0, r.v1, r.v2) for r in q.refs[cat]]
        if "squads to use" in q.refs:
            q.refs["squads to use"] = [Ref(copies_of.get(r.target, r.target), r.v0, r.v1, r.v2) for r in q.refs["squads to use"]]
        q.refs = {k: v for k, v in q.refs.items() if v}
        if G.f in W.listers.get(c, set()):
            W.s.add_refs(G.f, "campaigns", [Ref(sid, 0, 0, 0)])
        W.L.rep("fate", "campaign_copies")
    for c in G.camps:
        if c in waiting:
            gate(W, c, [(G.state("led"), 1), (G.state("gone"), 0)])
            W.L.rep("fate", "campaigns_waiting")
        else:
            add = [] if "free" in needs[c] else [(G.state("free"), 1)]
            gate(W, c, add + [(G.state("gone"), 0)])
            W.L.rep("fate", "campaigns_gated")
    return cmap, waiting


def triggers(W, G, cmap, waiting):
    """Dialogue lines that start a campaign of the gang. Ours are gated and, for a successor, repeated; others are counted."""
    lines = {}
    for sid, it in list(W.s.mb.items.items()) + [(i.sid, i) for i in W.ctx.all("DIALOGUE_LINE") if i.sid not in W.s.mb.items]:
        if it.type_name != "DIALOGUE_LINE":
            continue
        for r in SY._live(it.refs.get("trigger campaign", [])):
            if r.target in G.camps:
                if sid in W.s.mb.items and W.s.mb.items[sid].change == kmod.CHANGE_NEW:
                    lines[sid] = r
                else:
                    W.L.rep("fate", "foreign_trigger_lines")
    dialogs = {sid: it for sid, it in W.s.mb.items.items() if it.type_name == "DIALOGUE" and it.change == kmod.CHANGE_NEW}
    done = set()
    for line_sid in sorted(lines, key=SY._numkey):
        ref = lines[line_sid]
        users = sorted((d for d, it in dialogs.items() if any(x.target == line_sid for x in it.refs.get("lines", []))), key=SY._numkey)
        if not users:
            W.L.rep("fate", "trigger_line_without_dialogue")
            continue
        line = W.s.mb.items[line_sid]
        if ref.target in waiting:   # revenge for the chief himself: the reaction stays, its trigger moves under the successor
            line.refs["trigger campaign"] = [r for r in line.refs["trigger campaign"] if r.target != ref.target]
            if not line.refs["trigger campaign"]:
                del line.refs["trigger campaign"]
            if "rev" in done:
                continue
            done.add("rev")
            trigger_copy(W, G, users, line, ref, ref.target, REV_LINE, REV_DLG, f"KMM gang fate revenge: {G.name}", keep_states=True)
        else:
            for d in users:
                W.s.add_refs(d, "world state", [Ref(G.state("free"), 1, 0, 0), Ref(G.state("gone"), 0, 0, 0)])
            W.L.rep("fate", "trigger_dialogues_gated", len(users))
            if ref.target in cmap and (W.camps[ref.target].name or "").startswith("KMM hunt") and "hunt" not in done:
                done.add("hunt")
                trigger_copy(W, G, users, line, ref, cmap[ref.target], HUNT_LINE, HUNT_DLG, f"KMM gang fate hunt: {G.name}", keep_states=False)


def trigger_copy(W, G, users, line, ref, camp, line_slot, dlg_slot, name, keep_states):
    src = W.s.mb.items[users[0]]
    ln = new(W, "DIALOGUE_LINE", "DIALOGUE_LINE", G.sid(line_slot), values=dict(line.values))
    ln.refs = {"trigger campaign": [Ref(camp, ref.v0, ref.v1, ref.v2)]}
    d = new(W, "DIALOGUE", name, G.sid(dlg_slot), values=dict(src.values))
    d.refs = {k: copy_refs(v) for k, v in src.refs.items() if k not in ("lines", "world state")}
    states = [r for r in copy_refs(src.refs.get("world state", [])) if keep_states and r.target not in (G.state("free"), G.state("gone"))]
    d.refs["world state"] = states + [Ref(G.state("led"), 1, 0, 0)]
    d.refs["lines"] = [Ref(ln.sid, 0, 0, 0)]
    packages = sorted((p for p, it in W.s.mb.items.items() if it.type_name == "DIALOGUE_PACKAGE"
                       and any(x.target in users for x in it.refs.get("dialogs", []))), key=SY._numkey)
    for p in packages:
        W.s.add_refs(p, "dialogs", [Ref(d.sid, EV_SEE_ENEMY_PLAYER, 0, 0)])
    W.L.rep("fate", "successor_triggers")


LEAD_MAX, BROKEN = 20, 45   # state: leader k has down 2k and free 2k+1; the reserved "broken" state
HIVE_SLOTS = ("down", "free", "dead")
THIN, SWELL, SWELL_COPIES = 0, 1, (2, 3)


def kmm_record(sid):
    return sid.split("-", 1)[1].startswith("KMM_") if "-" in sid else False


def our_campaigns(W, f):
    """Campaigns of our own build that the faction lists: vanilla and third-party ones keep their own conditions."""
    return [c for c in W.camps if f in W.listers.get(c, set()) and kmm_record(c)]


def state_records(W, G, common):
    """A great power: the chain of named leaders the engine reports, and one reserved state for a broken chain."""
    leaders = []
    for k, sid in enumerate((G.g.get("leaders") or [])[:LEAD_MAX]):
        ch = W.rec(sid)
        if ch is None or ch.type_name != "CHARACTER" or not W.ctx.in_game(sid):
            W.L.rep("fate", "leader_missing")
            continue
        name = SY._clean(ch.name or "")
        down, free = G.sid(2 * k), G.sid(2 * k + 1)
        new(W, "WORLD_EVENT_STATE", f"KMM faction fate: {name} is down", down, values={"notes": SY.MARK},
            refs={"NPC is NOT": [Ref(sid, 1, 0, 0)], "run lua script": [Ref(common["on"], 1, 0, 0), Ref(common["off"], 2, 0, 0)]})
        new(W, "WORLD_EVENT_STATE", f"KMM faction fate: {name} is free", free, values={"notes": SY.MARK},
            refs={"NPC is": [Ref(sid, 1, 0, 0)]})   # no script: see the chief's free state
        leaders.append({"sid": sid, "name": name, "down": down, "free": free})
        W.L.rep("fate", "state_leaders")
    broken = G.sid(BROKEN)
    new(W, "WORLD_EVENT_STATE", f"KMM faction fate: {G.name} broken", broken, values={"notes": SY.MARK}, refs=living._never(W.L, G.f))
    camps = our_campaigns(W, G.f)
    for c in camps:
        gate(W, c, [(broken, 0)])
        W.L.rep("fate", "state_campaigns_gated")
    return {"level": "state", "name": G.name, "leaders": leaders, "broken": broken, "camps": len(camps)}


def hive_records(W, G, common):
    """A hive lives by its queen: down (dead or jailed), free, dead. Our campaigns of the hive need her free (vanilla truth)."""
    q = G.chief
    st = {k: G.sid(i) for i, k in enumerate(HIVE_SLOTS)}
    new(W, "WORLD_EVENT_STATE", f"KMM faction fate: {G.name} queen is down", st["down"], values={"notes": SY.MARK},
        refs={"NPC is NOT": [Ref(q, 1, 0, 0)], "run lua script": [Ref(common["on"], 1, 0, 0), Ref(common["off"], 2, 0, 0)]})
    new(W, "WORLD_EVENT_STATE", f"KMM faction fate: {G.name} queen is free", st["free"], values={"notes": SY.MARK},
        refs={"NPC is": [Ref(q, 1, 0, 0)]})   # no script: see the chief's free state
    new(W, "WORLD_EVENT_STATE", f"KMM faction fate: {G.name} queen is dead", st["dead"], values={"notes": SY.MARK},
        refs={"NPC is": [Ref(q, 0, 0, 0)], "run lua script": [Ref(common["on"], 1, 0, 0), Ref(common["off"], 2, 0, 0)]})
    camps = our_campaigns(W, G.f)
    for c in camps:
        gate(W, c, [(st["down"], 0)])
        W.L.rep("fate", "hive_campaigns_gated")
    d = {"level": "hive", "name": G.name, "chief": q, "camps": len(camps)}
    d.update(st)
    return d


def horde_records(W, G, R):
    """A horde without a head: losses and hunger thin it (the weaker half of its road squads off), food and strength swell
    it (copies of its heaviest road squads, a capped share of their spawn weight)."""
    thin, swell = G.sid(THIN), G.sid(SWELL)
    for sid, name in ((thin, "thinned"), (swell, "swelling")):
        new(W, "WORLD_EVENT_STATE", f"KMM faction fate: {G.name} {name}", sid, values={"notes": SY.MARK}, refs=living._never(W.L, G.f))
    road = [q for q, k in G.squads.items() if k in ("ruled", "other", "down") and q in W.homeless and members(W, W.squads[q])]
    road = sorted(road, key=lambda q: (force(W, q), SY._numkey(q)))
    weak = road[:len(road) // 2]
    for q in weak:
        gate(W, q, [(thin, 0)])
        W.L.rep("fate", "horde_thin_gates")
    heavy = list(reversed(road))[:len(SWELL_COPIES)]
    for k, src in enumerate(heavy):
        states = [(r.target, r.v0) for r in SY._live(W.squads[src].refs.get("world state", []))
                  if not (W.rec(r.target).name or "").startswith("KMM bridge:")]
        q = band(W, G, G.sid(SWELL_COPIES[k]), f"{W.squads[src].name} (swelling)", src, states + [(swell, 1)])
        place(W, q.sid, W.homeless[src], float(R["weights"]["swell"]))
        W.L.rep("fate", "horde_swell_squads")
    return {"level": "horde", "name": G.name, "thin": thin, "swell": swell, "thin_ok": bool(weak), "swell_ok": bool(heavy)}


def apply(ctx, s, syn, write=None, out=None):
    R = json.load(open(RULES, encoding="utf-8"))
    path = out or OUT
    if write is None:
        write = getattr(s, "write", False) or out is not None
    if not R.get("enabled"):
        if write:
            SY.write_json(path, {"enabled": False}, indent=0)
        return None
    L = living._Ctx(ctx, s, syn)
    S = json.load(open(living.RULES, encoding="utf-8"))["bars"]["survivors"]
    never = {L.faction(n) for n in R["never"]}
    base = int(R["sid_base"])
    common = {k: f"{base + COMMON + i}-{s.mb.filename}" for i, k in enumerate(("on", "off", "probe"))}
    W = World(L)
    W.common = common
    gangs, others, numbers, seen = {}, {}, set(), set()
    lists = [("gang", g) for g in R["gangs"]] + [(lv, g) for lv, key in (("state", "states"), ("hive", "hives"), ("horde", "hordes"))
                                                for g in R.get(key) or []]
    never |= {g["faction"] for lv, g in lists if lv in ("state", "hive")}
    for lv, g in sorted(lists, key=lambda x: int(x[1]["n"])):
        n, f, chief = int(g["n"]), g["faction"], g.get("chief")
        block(R, n)
        if n in numbers or f in seen:
            raise RuntimeError(f"gang_fates: repeated faction number {n} or faction {f}")
        numbers.add(n)
        seen.add(f)
        level = g.get("level") or lv
        if level not in LEVELS:
            raise RuntimeError(f"gang_fates: {g['name']}: unknown level {level}")
        if level in ("gang", "order") and f in never:
            raise RuntimeError(f"gang_fates: {g['name']} is a great power or a hive, not a gang")
        need_chief = level in ("gang", "order", "hive")
        if f not in W.L.M or not ctx.in_game(f) or (need_chief and (chief not in W.L.M or W.L.M[chief].type_name != "CHARACTER"
                                                                   or not ctx.in_game(chief))):
            L.rep("fate", "gang_missing" if level in ("gang", "order") else level + "_missing")
            continue
        if level in ("gang", "order"):
            gangs[f] = Gang(W, R, g, level)
        else:
            others[f] = Gang(W, R, g, level)
    if not gangs:
        return None
    for tag, file in (("on", "kmm_gang_on.lua"), ("off", "kmm_gang_off.lua")):
        sid = common[tag]
        if sid in ctx.M or sid in s.mb.items:
            raise RuntimeError(f"gang_fates: sid {sid} is taken")
        s.mb.items[sid] = kmod.Item(LUA_SCRIPT_TYPE, 0, f"KMM gang fate script ({tag})", sid, kmod.CHANGE_NEW | (1 << 4),
                                    {"file": FilePath(SCRIPT_DIR + file), "description": "KMM_GangFate: a world state changed (scripts/init/KMM_GangFate.lua)"})
    new(W, "WORLD_EVENT_STATE", "KMM gang fate probe", common["probe"], values={"notes": SY.MARK},
        refs=living._never(L, next(iter(gangs))))
    skip = re.compile(R.get("skip_campaign_rx") or "$^", re.I)
    for G in list(gangs.values()) + [G for G in others.values() if G.level == "horde"]:   # read before the first new record
        own_squads(W, G)
        if G.level != "horde":
            own_campaigns(W, G, skip)
    for G in gangs.values():
        make_states(W, G, common)
    data = {}
    parents = shard_parents(gangs)
    for G in gangs.values():
        copies_of = road_copies(W, G)
        heirs = successors(W, G, R, S)
        can_starve = starving(W, G, R, S)
        can_splinter = splinters(W, G, R, S)
        can_slaughter = rival(W, G, R, gangs, others)
        host = join(W, G, R, gangs)
        cmap, waiting = campaigns(W, G, copies_of)
        triggers(W, G, cmap, waiting)
        d = {name: G.state(name) for name in STATES}
        d.update({"splinter_of": parents.get(G.f, []), "name": G.name, "chief": G.chief, "heirs": heirs, "starving_ok": can_starve, "splinter_ok": can_splinter,
                  "slaughter_ok": can_slaughter, "host": host or "", "level": G.level, "kind": G.g.get("kind") or G.level})
        data[G.f] = d
        L.rep("fate", "gangs")
    for G in sorted(others.values(), key=lambda G: G.n):
        if G.level == "state":
            data[G.f] = state_records(W, G, common)
        elif G.level == "hive":
            data[G.f] = hive_records(W, G, common)
        else:
            data[G.f] = horde_records(W, G, R)
        L.rep("fate", G.level + "s")
    for G in gangs.values():   # the gates last: the copies above were taken from the ungated squads
        for q, kind in sorted(G.squads.items(), key=lambda x: SY._numkey(x[0])):
            if kind == "town":
                continue
            pairs = [(G.state("gone"), 0)]
            if kind in ("ruled", "down"):
                pairs.append((G.state("starving"), 0))
            if kind == "down":
                pairs.append((G.state("led"), 0))
            gate(W, q, pairs)
            L.rep("fate", "squads_" + kind)
    bad = [(it.sid, r.target) for it in s.mb.items.values() for r in SY._live(it.refs.get("world state", []))
           if (W.rec(r.target) is None or W.rec(r.target).type_name != "WORLD_EVENT_STATE") and r.target not in ctx.late_items]
    if bad:
        raise RuntimeError("gang_fates: world state missing %s" % bad[:5])
    if write:
        SY.write_json(path, {"_doc": "tools/streams/gang_fates.py (rules/gang_fates.json); read by KMM_GangFate. Do not edit.",
                             "enabled": True, "probe": common["probe"], "params": R["runtime"], "gangs": data},
                      ensure_ascii=True, indent=0, sort_keys=True)
    return {"gangs": gangs, "others": others, "data": data, "common": common}
